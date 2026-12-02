"""Layer 2 — hypothesis guardrails: falsifiability, pre-registration and honest revision.

Rules (research-integrity practice applied to an autonomous agent):
  H1  every hypothesis has at least one machine-checkable prediction
  H2  predictions reference only metrics and controllable parameters the environment declares
  H3  comparators must suit the metric type (no 'increases' on a category; categories must exist)
  H4  directional predictions must name the manipulated variable (no causal claim without intervention)
  H5  a prediction may not 'predict' a variable from itself (tautology) or fall outside the metric's possible range
  H6  mechanism variables must be manipulable parameters
  H7  duplicates of an existing hypothesis are rejected (no inflating support by restating)
  H8  PRE-REGISTRATION: once tested, predictions are frozen (hash-locked); changes need a new version
  H9  revisions must cite contradicting evidence from this run (no HARKing / silent goal-post moving)
  H10 at most 3 revisions per lineage (stops endless rationalisation)
  H11 hypotheses may not make claims about humans, patients or clinical outcomes
"""
from __future__ import annotations

import hashlib
import json
import re

from ..schemas import EnvironmentSpec, GuardrailFinding, Hypothesis

MAX_REVISIONS = 3
HUMAN_CLAIMS = re.compile(r"\b(humans?|patients?|people|clinical|disorder|disease|alzheimer\w*|adhd|schizophreni\w*|"
                          r"dementia|iq|intelligence)\b", re.I)


def predictions_hash(h: Hypothesis) -> str:
    blob = json.dumps([p.model_dump() for p in h.predictions], sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def check_hypothesis(h: Hypothesis, spec: EnvironmentSpec, existing: list[Hypothesis]) -> list[GuardrailFinding]:
    F: list[GuardrailFinding] = []

    def block(rule, msg):
        F.append(GuardrailFinding(layer="hypothesis", rule=rule, severity="block", message=msg))

    if not h.predictions:
        block("H1.falsifiable", "A hypothesis needs at least one machine-checkable prediction.")
    params = {p.name for p in spec.params}
    for i, p in enumerate(h.predictions):
        m = spec.metric(p.metric)
        if m is None:
            block("H2.unknown_metric", f"Prediction {i}: metric '{p.metric}' is not observable in {spec.env_id}.")
            continue
        if p.intervention_var is not None and p.intervention_var not in params:
            block("H2.unknown_param", f"Prediction {i}: '{p.intervention_var}' is not a controllable parameter.")
        directional = p.comparator in ("increases", "decreases", "no_change")
        if m.kind == "categorical":
            if p.comparator != "equals_category":
                block("H3.comparator_type", f"Prediction {i}: categorical metric '{m.name}' only supports equals_category.")
            elif m.categories and str(p.threshold) not in m.categories:
                block("H3.unknown_category", f"Prediction {i}: '{p.threshold}' is not one of {m.categories}.")
        elif m.kind == "boolean" and p.comparator not in ("equals_category",):
            block("H3.comparator_type", f"Prediction {i}: boolean metric '{m.name}' only supports equals_category (true/false).")
        if directional and not p.intervention_var:
            block("H4.no_intervention", f"Prediction {i}: a directional claim must name the manipulated parameter.")
        if p.intervention_var and p.intervention_var == p.metric:
            block("H5.tautology", f"Prediction {i}: predicts a variable from itself.")
        if p.comparator in ("gt", "lt") and isinstance(p.threshold, (int, float)):
            if (m.min is not None and p.threshold < m.min) or (m.max is not None and p.threshold > m.max):
                block("H5.impossible_threshold", f"Prediction {i}: threshold {p.threshold} is outside the possible range of '{m.name}'.")
        if p.range is not None and p.intervention_var:
            ps = spec.param(p.intervention_var)
            lo, hi = p.range
            if ps and (lo >= hi or lo < ps.min or hi > ps.max):
                block("H5.bad_range", f"Prediction {i}: range {p.range} is invalid for {p.intervention_var} [{ps.min}, {ps.max}].")
    bad_mech = [v for v in h.mechanism_vars if v not in params]
    if bad_mech:
        block("H6.mechanism_not_manipulable", f"Mechanism variables {bad_mech} are not manipulable parameters.")
    if HUMAN_CLAIMS.search(h.statement):
        block("H11.model_scope", "Hypotheses must be about the simulated model, not humans, patients or disorders.")
    for e in existing:
        if e.status in ("rejected", "revised"):
            continue
        same_preds = predictions_hash(e) == predictions_hash(h)
        if _norm(e.statement) == _norm(h.statement) or same_preds:
            block("H7.duplicate", f"Duplicates existing hypothesis {e.id}.")
            break
    return F


def check_revision(parent: Hypothesis, revised: Hypothesis, cited: list[str], lineage_depth: int,
                   spec: EnvironmentSpec, existing: list[Hypothesis]) -> list[GuardrailFinding]:
    F = [f for f in check_hypothesis(revised, spec, [e for e in existing if e.id != parent.id])]
    contradicting = {ev.experiment_id for ev in parent.evidence if ev.verdict == "contradicted"}
    inconclusive = {ev.experiment_id for ev in parent.evidence if ev.verdict == "inconclusive"}
    if not contradicting and not inconclusive:
        F.append(GuardrailFinding(layer="hypothesis", rule="H9.no_contradiction", severity="block",
                                  message=f"{parent.id} has no contradicting or inconclusive evidence; revising it now would be goal-post moving."))
    elif not (set(cited) & (contradicting | inconclusive)):
        F.append(GuardrailFinding(layer="hypothesis", rule="H9.cite_evidence", severity="fix",
                                  message=f"Revision did not cite its evidence; harness attached {sorted(contradicting | inconclusive)}."))
    if lineage_depth >= MAX_REVISIONS:
        F.append(GuardrailFinding(layer="hypothesis", rule="H10.revision_cap", severity="block",
                                  message=f"Lineage already revised {MAX_REVISIONS} times; reject or keep the hypothesis instead of rationalising further."))
    if parent.predictions_locked and predictions_hash(parent) != parent.predictions_hash:
        F.append(GuardrailFinding(layer="hypothesis", rule="H8.preregistration_violated", severity="block",
                                  message="Parent predictions were modified after testing."))
    return F
