"""ScriptedModel: a deterministic, offline baseline policy.

It is a transparent rule-based "brain" so the harness runs with no API key, and it is the baseline
any LLM must beat. It only uses the environment spec and the evidence the harness feeds back.
"""
from __future__ import annotations

import re

from ..schemas import (Conclude, DesignExperiments, ExperimentDesign, Hypothesis, Intervention, Prediction,
                       ProposeHypotheses, ReviseHypothesis)
from .base import DecisionContext, ModelAdapter


def _sweep(lo: float, hi: float, n: int = 5) -> list[float]:
    return [round(lo + i * (hi - lo) / (n - 1), 4) for i in range(n)]


class ScriptedModel(ModelAdapter):
    model_id = "scripted-baseline-v1"

    def decide(self, ctx: DecisionContext, allowed: list[str]):
        if "propose_hypotheses" in allowed:
            return self._propose(ctx)
        if "revise_hypothesis" in allowed:
            r = self._revise(ctx)
            if r is not None:
                return r
        return self._design_or_conclude(ctx, allowed)

    # ------------------------------------------------------------------ propose
    def _propose(self, ctx):
        hs = []
        for i, s in enumerate(ctx.spec.seed_hypotheses[:3], 1):
            hs.append(Hypothesis(id=f"H{i}", statement=s.statement, mechanism_vars=[s.mechanism_var],
                                 predictions=[Prediction(metric=s.metric, comparator=s.comparator, intervention_var=s.mechanism_var)],
                                 assumptions=["other parameters held at defaults"], created_by=self.model_id))
        if not hs:  # generic fallback: one hypothesis per first three params on the primary metric
            for i, p in enumerate(ctx.spec.params[:3], 1):
                hs.append(Hypothesis(id=f"H{i}", statement=f"{ctx.spec.primary_metric} increases with {p.name}.",
                                     mechanism_vars=[p.name], created_by=self.model_id,
                                     predictions=[Prediction(metric=ctx.spec.primary_metric, comparator="increases", intervention_var=p.name)]))
        return ProposeHypotheses(hypotheses=hs, rationale="Competing single-mechanism hypotheses taken from the environment's declared priors.")

    # ------------------------------------------------------------------ revise
    def _revise(self, ctx):
        for h in ctx.hypotheses:
            if h.status != "contradicted":
                continue
            ev = next((e for e in reversed(h.evidence) if e.verdict == "contradicted"), None)
            if ev is None:
                continue
            pred = h.predictions[ev.prediction_index]
            var = pred.intervention_var
            ps = ctx.spec.param(var)
            m = re.search(r"peaks at \S+=([-\d.]+) and falls again at ([-\d.]+)", ev.detail)
            if m and ps:
                peak, high = float(m.group(1)), float(m.group(2))
                other = next((s.mechanism_var for s in ctx.spec.seed_hypotheses
                              if s.mechanism_var not in (var, ctx.spec.stochastic_param)), None)
                preds = [Prediction(metric=pred.metric, comparator=pred.comparator, intervention_var=var, range=(ps.min, peak))]
                stmt = (f"{var} supports {pred.metric} only within a bounded range (up to about {peak}); "
                        f"beyond it the circuit leaves the useful regime.")
                mech = [var]
                if other:
                    preds.append(Prediction(metric=pred.metric, comparator="increases", intervention_var=other, condition={var: high}))
                    stmt += f" Raising {other} should restore {pred.metric} at high {var} ({var}={high})."
                    mech.append(other)
                rev = Hypothesis(id="", statement=stmt, mechanism_vars=mech, predictions=preds, created_by=self.model_id,
                                 assumptions=[f"the drop above {var}={peak} reflects loss of stability, not measurement artefact"])
                return ReviseHypothesis(parent_id=h.id, revised=rev, cited_evidence=[ev.experiment_id],
                                        rationale=f"{ev.experiment_id} showed a non-monotonic response; restrict the claim and test a stabilising mechanism.")
            if pred.comparator in ("increases", "decreases"):
                flip = "decreases" if pred.comparator == "increases" else "increases"
                rev = Hypothesis(id="", statement=f"{pred.metric} {flip} with {var} (direction reversed by evidence).",
                                 mechanism_vars=[var], created_by=self.model_id,
                                 predictions=[pred.model_copy(update={"comparator": flip})])
                return ReviseHypothesis(parent_id=h.id, revised=rev, cited_evidence=[ev.experiment_id],
                                        rationale=f"{ev.experiment_id} showed the opposite direction.")
        return None

    # ------------------------------------------------------------------ design / conclude
    def _design_or_conclude(self, ctx, allowed):
        tested = {(e.design.intervention.var, tuple(sorted(e.design.controls.items()))) for e in ctx.experiments}
        cands: list[ExperimentDesign] = []
        for h in ctx.hypotheses:
            if h.status in ("rejected", "revised"):
                continue
            for pi, pred in enumerate(h.predictions):
                var = pred.intervention_var
                ps = ctx.spec.param(var) if var else None
                if ps is None:
                    continue
                if any(ev.prediction_index == pi for ev in h.evidence):
                    continue
                lo = pred.range[0] if pred.range else ps.min + 0.05 * (ps.max - ps.min)
                hi = pred.range[1] if pred.range else ps.max
                ctrl = dict(pred.condition)
                if var == ctx.spec.stochastic_param:
                    lo = max(lo, 0.0)
                key = (var, tuple(sorted({**ctx.spec.defaults(), **ctrl, var: None}.items(), key=lambda x: x[0])))
                cands.append(ExperimentDesign(hypothesis_ids=[h.id], intervention=Intervention(var=var, values=_sweep(lo, hi)),
                                              controls=ctrl, seeds=[0, 1, 2],
                                              rationale=f"Test {h.id} prediction on {pred.metric} by sweeping {var}"
                                                        + (f" with {ctrl}" if ctrl else "") + "."))
        if cands and "design_experiments" in allowed and ctx.experiments_left > 0:
            return DesignExperiments(candidates=cands[:4], rationale="One sweep per untested prediction; planner picks the most discriminating.")
        supported = sorted([h for h in ctx.hypotheses if any(e.verdict == "supported" for e in h.evidence)],
                           key=lambda h: -sum(e.verdict == "supported" for e in h.evidence))
        best = supported[0] if supported else None
        lines = []
        for h in ctx.hypotheses:
            s = sum(e.verdict == "supported" for e in h.evidence); c = sum(e.verdict == "contradicted" for e in h.evidence)
            i = sum(e.verdict == "inconclusive" for e in h.evidence)
            lines.append(f"{h.id} [{h.status}] ✓{s} ✗{c} ?{i}")
        summary = (f"Best-supported: {best.id}: {best.statement} " if best else "No hypothesis was supported. ") + "Evidence: " + "; ".join(lines) + "."
        return Conclude(best_hypothesis_id=best.id if best else None, summary=summary,
                        limitations=["Scripted baseline policy: no literature priors beyond the environment's declared hypotheses."])
