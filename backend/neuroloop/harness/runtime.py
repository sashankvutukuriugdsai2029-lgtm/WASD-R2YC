"""ResearchHarness: owns the loop. The model proposes; this code validates, runs, grades, remembers and traces.

loop:  screen question → propose hypotheses (guarded) → [design candidates → planner picks most discriminating →
       design guardrails → router runs env → statistics guardrails grade every prediction → update hypotheses →
       revise contradicted hypotheses (guarded)] × budget → conclude (claim guardrails)
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from .. import guardrails as G
from ..envs import ResearchEnvironment
from ..models.base import DecisionContext, ModelAdapter
from ..schemas import (Conclude, ExperimentDesign, ExperimentResult, GuardrailFinding, Hypothesis, TraceEvent, Trial)
from .evaluator import evaluate_prediction, holm_adjust, result_flags
from .prompts import prompt_hash

TRACE_DIR = Path(os.environ.get("NEUROLOOP_TRACE_DIR", Path(__file__).resolve().parents[2] / "traces"))


class TraceBus:
    """Append-only event log: in-memory (for SSE) + JSONL on disk (for replay/audit)."""

    def __init__(self, run_id: str):
        self.run_id = run_id
        self.events: list[TraceEvent] = []
        self.cv = threading.Condition()
        TRACE_DIR.mkdir(exist_ok=True)
        self.path = TRACE_DIR / f"{run_id}.jsonl"

    def emit(self, type_: str, payload: dict[str, Any], **kw) -> TraceEvent:
        with self.cv:
            ev = TraceEvent(run_id=self.run_id, step=len(self.events), ts=time.time(), type=type_, payload=payload, **kw)
            self.events.append(ev)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(ev.model_dump_json() + "\n")
            self.cv.notify_all()
        return ev


def plan_score(d: ExperimentDesign, hyps: list[Hypothesis], past: list[ExperimentResult]) -> tuple[float, dict]:
    """Discrimination score (EIG-lite): prefer experiments where active hypotheses disagree, that cover
    untested hypotheses, and that are not redundant with memory."""
    active = [h for h in hyps if h.status not in ("rejected", "revised")]
    var = d.intervention.var
    claims = [(h.id, p.comparator) for h in active for p in h.predictions if p.intervention_var == var]
    disagreement = len({c for _, c in claims})
    coverage = sum(1 for h in active if h.id in d.hypothesis_ids and not h.evidence)
    revised_bonus = sum(1 for h in active if h.id in d.hypothesis_ids and h.parent_id)
    redundancy = sum(1 for r in past if r.design.intervention.var == var
                     and all(abs(r.design.controls.get(k, 0) - v) < 1e-6 for k, v in d.controls.items()))
    # a conditional prediction ("at high w_EE, raising w_EI restores persistence") is a targeted test that
    # separates a revised hypothesis from its competitors: the most informative kind of experiment
    targeted = sum(1 for h in active for p in h.predictions
                   if p.intervention_var == var and p.condition
                   and all(abs(d.controls.get(k, -1e9) - v) < 1e-6 for k, v in p.condition.items()))
    cost = len(d.intervention.values) * len(d.seeds)
    score = (1.0 * disagreement + 0.8 * coverage + 1.2 * revised_bonus + 1.5 * targeted
             - 1.0 * redundancy - 0.01 * cost)
    return score, {"disagreement": disagreement, "untested_coverage": coverage, "follow_up_of_revision": revised_bonus,
                   "targeted_test": targeted, "redundancy": redundancy, "cost": cost, "score": round(score, 3)}


class ResearchHarness:
    def __init__(self, env: ResearchEnvironment, model: ModelAdapter, *, question: str, mode: str = "investigate",
                 budget: int = 6, run_id: str | None = None):
        self.env, self.model, self.question, self.mode = env, model, question, mode
        self.spec = env.spec()
        self.budget = budget
        self.run_id = run_id or uuid.uuid4().hex[:10]
        self.bus = TraceBus(self.run_id)
        self.hyps: list[Hypothesis] = []
        self.results: list[ExperimentResult] = []
        self.hashes: set[str] = set()
        self.findings: list[GuardrailFinding] = []
        self.feedback: list[str] = []
        self.trials_used = 0
        self.status = "created"
        self.conclusion: Conclude | None = None
        self._stop = threading.Event()
        self._n_hyp = 0

    # ---------------------------------------------------------------- helpers
    def stop(self, by: str = "human"):
        self._stop.set()
        self._finding("human", "human.stop", "info", f"Stop requested by {by}; the loop halts before the next step.")

    def _finding(self, layer, rule, sev, msg):
        f = GuardrailFinding(layer=layer, rule=rule, severity=sev, message=msg)
        self._findings([f])

    def _findings(self, fs: list[GuardrailFinding], context: str = ""):
        for f in fs:
            self.findings.append(f)
            self.bus.emit("guardrail", {**f.model_dump(), "context": context})
            if f.severity in ("block", "fix", "warn"):
                self.feedback.append(f"[{f.layer}/{f.rule}] {f.message}")

    def _ctx(self) -> DecisionContext:
        return DecisionContext(spec=self.spec, question=self.question, mode=self.mode, hypotheses=self.hyps,
                               experiments=self.results, experiments_left=self.budget - len(self.results),
                               last_feedback=self.feedback[-10:])

    def _ask(self, allowed: list[str]):
        ctx = self._ctx()
        d = self.model.decide(ctx, allowed)
        ph = prompt_hash(getattr(self.model, "last_prompt", "") or json.dumps(allowed))
        reason = getattr(d, "_fallback_reason", None)
        if reason:
            self.bus.emit("model_fallback", {"reason": reason, "fallback": "scripted-baseline-v1"}, model_id=self.model.model_id)
        self.bus.emit("model_decision", {"decision": d.model_dump(), "allowed": allowed}, model_id=self.model.model_id, prompt_hash=ph)
        return d

    def _new_id(self, parent: Hypothesis | None = None) -> tuple[str, str]:
        if parent is None:
            self._n_hyp += 1
            return f"H{self._n_hyp}", "1"
        depth = parent.id.count(".")
        base = parent.id
        n = sum(1 for h in self.hyps if h.parent_id == parent.id) + 1
        return f"{base}.{n}", str(depth + 2)

    def _active(self):
        return [h for h in self.hyps if h.status not in ("rejected", "revised")]

    # ---------------------------------------------------------------- loop
    def run(self) -> dict:
        self.status = "running"
        self.bus.emit("run_started", {"question": self.question, "env": self.spec.model_dump(), "model": self.model.model_id,
                                      "mode": self.mode, "budget": self.budget})
        scope = G.screen_question(self.question)
        self._findings(scope.findings, "question")
        if not scope.allowed:
            self.status = "refused"
            self.bus.emit("run_refused", {"reason": scope.reason})
            return self.summary()
        try:
            self._propose()
            inconclusive_streak = 0
            steps = 0
            while not self._stop.is_set() and len(self.results) < self.budget and steps < self.budget * 3:
                steps += 1
                d = self._ask(["design_experiments", "conclude"])
                if d.type == "conclude":
                    break
                design = self._plan(d.candidates)
                if design is None:
                    if not any(h for h in self._active() if not any(e.verdict == "supported" for e in h.evidence)):
                        break
                    continue
                result = self._run_experiment(design)
                verdicts = self._grade(result)
                inconclusive_streak = inconclusive_streak + 1 if verdicts and all(v == "inconclusive" for v in verdicts) else 0
                if inconclusive_streak >= 3:
                    self._finding("statistics", "stop.inconclusive_streak", "info", "3 inconclusive experiments in a row; stopping rather than fishing for significance.")
                    break
                if "contradicted" in verdicts and not self._stop.is_set():
                    self._revise()
                if all(len({e.prediction_index for e in h.evidence}) >= len(h.predictions) for h in self._active()):
                    break  # every active prediction has been put to a test
            self._conclude()
            self.status = "stopped" if self._stop.is_set() else "concluded"
        except Exception as e:  # surface, never hide
            self.status = "error"
            self.bus.emit("error", {"error": f"{type(e).__name__}: {e}"})
            raise
        finally:
            self.bus.emit("run_finished", {"status": self.status})
        return self.summary()

    def _propose(self):
        d = self._ask(["propose_hypotheses"])
        for h in d.hypotheses:
            hid, ver = self._new_id()
            h = h.model_copy(update={"id": hid, "version": ver, "created_by": h.created_by or self.model.model_id, "status": "proposed"})
            fs = G.check_hypothesis(h, self.spec, self.hyps)
            self._findings(fs, hid)
            if any(f.severity == "block" for f in fs):
                self.bus.emit("hypothesis_rejected", {"hypothesis": h.model_dump(), "reasons": [f.message for f in fs]})
                continue
            h.predictions_hash = G.predictions_hash(h)
            self.hyps.append(h)
            self.bus.emit("hypothesis_added", {"hypothesis": h.model_dump()})

    def _plan(self, candidates: list[ExperimentDesign]) -> ExperimentDesign | None:
        scored = []
        for c in candidates:
            fixed, fs = G.check_design(c, self.spec, past_hashes=self.hashes, past_designs=[r.design for r in self.results],
                                       trials_used=self.trials_used, experiments_left=self.budget - len(self.results))
            self._findings(fs, f"candidate sweep {c.intervention.var}")
            if fixed is None:
                continue
            s, parts = plan_score(fixed, self.hyps, self.results)
            scored.append((s, parts, fixed))
        if not scored:
            self.feedback.append("All candidate designs were blocked by guardrails; propose different experiments.")
            return None
        scored.sort(key=lambda x: -x[0])
        s, parts, best = scored[0]
        self.bus.emit("experiment_planned", {"design": best.model_dump(), "why": parts,
                                             "alternatives": [{"var": d.intervention.var, **p} for _, p, d in scored[1:]]})
        return best

    def _run_experiment(self, d: ExperimentDesign) -> ExperimentResult:
        eid = f"E{len(self.results) + 1}"
        ch = G.config_hash(self.spec.env_id, d)
        self.bus.emit("experiment_started", {"experiment_id": eid, "design": d.model_dump()}, config_hash=ch)
        configs, seeds, keep, meta = [], [], [], []
        for v in d.intervention.values:
            for s in d.seeds:
                configs.append({**d.controls, d.intervention.var: v}); seeds.append(s); keep.append(s == d.seeds[0]); meta.append((v, s))
        t0 = time.time()
        raw = self.env.simulate(configs, seeds, keep)  # ToolRouter: the only call into the environment
        trials, ts = [], {}
        for (v, s), r in zip(meta, raw):
            trials.append(Trial(value=v, seed=s, metrics=r["metrics"], valid=r["valid"], note=r["note"]))
            if r.get("trace"):
                ts[str(v)] = r["trace"]
        summary: dict[str, list] = {}
        for m in self.spec.metrics:
            col = []
            for v in d.intervention.values:
                xs = [t.metrics[m.name] for t in trials if t.value == v and t.valid]
                if not xs:
                    col.append(None)
                elif m.kind == "continuous":
                    col.append(round(sum(xs) / len(xs), 4))
                else:
                    col.append(max(set(map(str, xs)), key=lambda c: list(map(str, xs)).count(c)))
            summary[m.name] = col
        res = ExperimentResult(experiment_id=eid, config_hash=ch, design=d, trials=trials, summary=summary, timeseries=ts)
        res.flags = result_flags(self.spec, res)
        self.results.append(res)
        self.hashes.add(ch)
        self.trials_used += len(trials)
        self.bus.emit("experiment_completed", {"experiment_id": eid, "summary": summary, "flags": res.flags,
                                               "values": d.intervention.values, "var": d.intervention.var,
                                               "timeseries": ts, "seconds": round(time.time() - t0, 3)}, config_hash=ch)
        return res

    def _grade(self, res: ExperimentResult) -> list[str]:
        refs, evs = [], []
        for h in self._active():
            for i, p in enumerate(h.predictions):
                if p.intervention_var != res.design.intervention.var:
                    continue
                if p.condition and any(abs(res.design.controls.get(k, -1e9) - v) > 1e-6 for k, v in p.condition.items()):
                    continue
                refs.append(h); evs.append(evaluate_prediction(self.spec, p, res, i))
        evs = holm_adjust(evs)
        out = []
        for h, e in zip(refs, evs):
            h.evidence.append(e)
            if not h.predictions_locked:
                h.predictions_locked = True  # pre-registration lock (H8)
            s = sum(x.verdict == "supported" for x in h.evidence); c = sum(x.verdict == "contradicted" for x in h.evidence)
            h.status = "contradicted" if c and e.verdict == "contradicted" else "supported" if s and not c else "testing" if not s else h.status
            n = len(h.evidence)
            h.confidence = round(min(0.95, max(0.05, (s + 1) / (n + 2))), 3)  # Laplace: capped, never certain
            out.append(e.verdict)
            self.feedback.append(f"{res.experiment_id} → {h.id} prediction {e.prediction_index}: {e.verdict.upper()}: {e.detail}")
            self.bus.emit("evaluation", {"hypothesis_id": h.id, "evidence": e.model_dump(), "status": h.status, "confidence": h.confidence})
        if not refs:
            self.bus.emit("evaluation", {"hypothesis_id": None, "evidence": None, "note": "no active prediction concerned this manipulation"})
        for f in res.flags:
            self._finding("statistics", "result.flag", "warn", f)
        return out

    def _revise(self):
        d = self._ask(["revise_hypothesis", "design_experiments"])
        if d.type != "revise_hypothesis":
            return
        parent = next((h for h in self.hyps if h.id == d.parent_id), None)
        if parent is None:
            self._finding("hypothesis", "H9.unknown_parent", "block", f"Unknown parent {d.parent_id}.")
            return
        depth = parent.id.count(".")
        fs = G.check_revision(parent, d.revised, d.cited_evidence, depth, self.spec, self.hyps)
        self._findings(fs, f"revision of {parent.id}")
        if any(f.severity == "block" for f in fs):
            return
        hid, ver = self._new_id(parent)
        rev = d.revised.model_copy(update={"id": hid, "version": ver, "parent_id": parent.id, "status": "proposed",
                                           "evidence": [], "revision_reason": d.rationale,
                                           "created_by": d.revised.created_by or self.model.model_id})
        rev.predictions_hash = G.predictions_hash(rev)
        parent.status = "revised"  # parent kept, frozen, visible: history is never rewritten
        self.hyps.append(rev)
        self.bus.emit("hypothesis_revised", {"parent_id": parent.id, "hypothesis": rev.model_dump(),
                                             "cited_evidence": d.cited_evidence or [e.experiment_id for e in parent.evidence if e.verdict != "supported"]})

    def _conclude(self):
        d = self._ask(["conclude"])
        if d.type != "conclude":
            d = Conclude(summary="Inconclusive: the model did not return a conclusion.", best_hypothesis_id=None)
        manipulated = {r.design.intervention.var for r in self.results}
        seeds = max((len(r.design.seeds) for r in self.results), default=0)
        c, fs = G.check_conclusion(d, self.spec, self.hyps, manipulated, len(self.results), seeds)
        self._findings(fs, "conclusion")
        self.conclusion = c
        self.bus.emit("run_concluded", {"conclusion": c.model_dump(), "disclaimer": self.spec.disclaimer})

    def summary(self) -> dict:
        return {"run_id": self.run_id, "status": self.status, "question": self.question, "env_id": self.spec.env_id,
                "model_id": self.model.model_id, "hypotheses": [h.model_dump() for h in self.hyps],
                "experiments": [{"experiment_id": r.experiment_id, "config_hash": r.config_hash, "design": r.design.model_dump(),
                                 "summary": r.summary, "flags": r.flags} for r in self.results],
                "findings": [f.model_dump() for f in self.findings],
                "conclusion": self.conclusion.model_dump() if self.conclusion else None,
                "disclaimer": self.spec.disclaimer}


def replay(env: ResearchEnvironment, results: list[ExperimentResult]) -> dict:
    """Re-run every recorded design and check the metrics are identical (reproducibility)."""
    diffs = []
    for r in results:
        d = r.design
        configs = [{**d.controls, d.intervention.var: t.value} for t in r.trials]
        raw = env.simulate(configs, [t.seed for t in r.trials], [False] * len(configs))
        for t, x in zip(r.trials, raw):
            if x["metrics"] != t.metrics:
                diffs.append({"experiment": r.experiment_id, "value": t.value, "seed": t.seed})
    return {"identical": not diffs, "experiments": len(results), "diffs": diffs[:20]}
