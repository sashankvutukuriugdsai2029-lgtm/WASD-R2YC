"""Versioned prompt templates sent to LLM adapters (hash-logged for reproducibility)."""
from __future__ import annotations

import hashlib
import json

from ..schemas import EnvironmentSpec

PROMPT_VERSION = "1"

DECISION_SHAPES = {
    "propose_hypotheses": '{"type":"propose_hypotheses","hypotheses":[{"id":"H1","statement":"...","mechanism_vars":["<param>"],'
                          '"predictions":[{"metric":"<metric>","comparator":"increases|decreases|no_change|gt|lt|equals_category",'
                          '"intervention_var":"<param>","threshold":null,"range":null,"condition":{},"min_effect":0.15}],'
                          '"assumptions":["..."]}],"rationale":"..."}',
    "design_experiments": '{"type":"design_experiments","candidates":[{"hypothesis_ids":["H1"],"intervention":{"var":"<param>",'
                          '"values":[v1,v2,v3,v4,v5]},"controls":{"<param>":value},"seeds":[0,1,2],"rationale":"..."}],"rationale":"..."}',
    "revise_hypothesis": '{"type":"revise_hypothesis","parent_id":"H1","revised":{<hypothesis>},"cited_evidence":["E1"],"rationale":"..."}',
    "conclude": '{"type":"conclude","best_hypothesis_id":"H1 or null","summary":"...","limitations":["..."]}',
}


def system_prompt(spec: EnvironmentSpec, question: str, mode: str, left: int, allowed: list[str]) -> str:
    params = "\n".join(f"- {p.name} [{p.min}, {p.max}] default {p.default} {p.unit}: {p.description}" for p in spec.params)
    metrics = "\n".join(f"- {m.name} ({m.kind}{', ' + str(m.categories) if m.categories else ''}): {m.description}" for m in spec.metrics)
    confounds = "\n".join(f"- {c.vars}: {c.note}" for c in spec.confounds) or "- none declared"
    shapes = "\n".join(DECISION_SHAPES[a] for a in allowed)
    return f"""You are the reasoning module inside NEUROLOOP, a scientific experimentation harness.
You do NOT run experiments, edit code or grade results: deterministic harness code does that.
Reply with exactly ONE JSON object whose "type" is one of {allowed}. Shapes:
{shapes}

Environment: {spec.env_id} v{spec.version}: {spec.description}
Controllable parameters:
{params}
Observable metrics:
{metrics}
Known confounds:
{confounds}
Research question: {question}
Mode: {mode}. Remaining experiment budget: {left}.

Rules: every hypothesis needs machine-checkable predictions using ONLY the parameters and metrics above.
Keep competing hypotheses and prefer experiments where they predict different outcomes. Manipulate ONE
variable per experiment with 3–6 values. When evidence contradicts a hypothesis, revise it citing the
experiment id, or abandon it. Conclusions concern only this simulated model, never humans or patients.
If unsure, say so: never invent results."""


def render_context(ctx, allowed: list[str]) -> str:
    hyp = [{"id": h.id, "status": h.status, "statement": h.statement,
            "predictions": [p.model_dump(exclude_defaults=True) for p in h.predictions],
            "evidence": [{"exp": e.experiment_id, "pred": e.prediction_index, "verdict": e.verdict, "detail": e.detail}
                         for e in h.evidence]} for h in ctx.hypotheses]
    exps = [{"id": r.experiment_id, "var": r.design.intervention.var, "values": r.design.intervention.values,
             "controls": {k: v for k, v in r.design.controls.items() if ctx.spec.param(k) and v != ctx.spec.param(k).default},
             "summary": {k: v for k, v in r.summary.items()}, "flags": r.flags} for r in ctx.experiments[-6:]]
    return json.dumps({"hypotheses": hyp, "recent_experiments": exps, "feedback": ctx.last_feedback[-8:],
                       "allowed": allowed}, default=str)


def prompt_hash(text: str) -> str:
    return hashlib.sha256((PROMPT_VERSION + text).encode()).hexdigest()[:12]
