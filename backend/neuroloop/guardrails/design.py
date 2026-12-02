"""Layer 3 — experiment-design guardrails (the rules a careful experimentalist applies before running anything).

  D1  only declared parameters; unknown variables are rejected
  D2  values outside physiological/model bounds are clamped and the clamp is recorded
  D3  ONE manipulated variable per experiment; every other parameter is held at an explicit control value
  D4  the sweep needs >=3 distinct values (a 2-point sweep cannot reveal non-monotonic, inverted-U responses)
      and at most 6; values are sorted
  D5  the sweep must span >=20% of the parameter range (otherwise underpowered for a real effect)
  D6  stochastic conditions (noise > 0) need >=3 seeds; seeds are capped at 5
  D7  known confounds: if the manipulated variable has a declared confound partner, the partner is pinned
      and the confound is attached to the experiment (claims must mention it)
  D8  Dale's principle: synaptic weights are magnitudes of a fixed sign and must be non-negative
  D9  exact duplicate configurations are blocked (config hash); near-duplicates are flagged
  D10 budget: experiments and total simulated trials are capped
  D11 domain timing checks (environment-specific): the stimulus must end before the distractor window and
      leave a measurable delay period
"""
from __future__ import annotations

import hashlib
import json

from ..schemas import EnvironmentSpec, ExperimentDesign, GuardrailFinding

MAX_VALUES, MIN_VALUES = 6, 3
MAX_SEEDS, MIN_STOCHASTIC_SEEDS = 5, 3
MIN_SPAN_FRACTION = 0.20
MAX_TRIALS_PER_RUN = 400
WEIGHT_PREFIX = "w_"


def config_hash(env_id: str, design: ExperimentDesign) -> str:
    blob = json.dumps({"env": env_id, "var": design.intervention.var,
                       "values": [round(v, 6) for v in design.intervention.values],
                       "controls": {k: round(v, 6) for k, v in sorted(design.controls.items())},
                       "seeds": sorted(design.seeds)}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def check_design(design: ExperimentDesign, spec: EnvironmentSpec, *, past_hashes: set[str],
                 past_designs: list[ExperimentDesign], trials_used: int, experiments_left: int
                 ) -> tuple[ExperimentDesign | None, list[GuardrailFinding]]:
    F: list[GuardrailFinding] = []

    def add(rule, sev, msg):
        F.append(GuardrailFinding(layer="design", rule=rule, severity=sev, message=msg))

    if experiments_left <= 0:
        F.append(GuardrailFinding(layer="budget", rule="D10.experiment_budget", severity="block", message="Experiment budget exhausted."))
        return None, F

    var = design.intervention.var
    ps = spec.param(var)
    if ps is None:
        add("D1.unknown_param", "block", f"'{var}' is not a controllable parameter of {spec.env_id}.")
        return None, F

    # D3 — single manipulated variable, explicit controls
    controls = {}
    for k, v in design.controls.items():
        if k == var:
            add("D3.var_in_controls", "fix", f"'{var}' is both manipulated and controlled; dropped it from controls.")
            continue
        if spec.param(k) is None:
            add("D1.unknown_control", "fix", f"Dropped unknown control '{k}'.")
            continue
        controls[k] = float(v)
    for p in spec.params:
        if p.name != var and p.name not in controls:
            controls[p.name] = p.default
    # D2 / D8 — bounds and Dale's principle on controls
    for k, v in list(controls.items()):
        p = spec.param(k)
        if k.startswith(WEIGHT_PREFIX) and v < 0:
            add("D8.dale_principle", "fix", f"{k}={v} is negative; synaptic weights are magnitudes of a fixed sign, so it was set to 0.")
            v = 0.0
        if v < p.min or v > p.max:
            add("D2.control_out_of_bounds", "fix", f"Control {k}={v} is out of [{p.min}, {p.max}]; clamped.")
            v = min(max(v, p.min), p.max)
        controls[k] = v

    # D2 / D4 / D5 — sweep values
    vals = []
    for v in design.intervention.values:
        cv = min(max(float(v), ps.min), ps.max)
        if var.startswith(WEIGHT_PREFIX) and cv < 0:
            cv = 0.0
        if cv != v:
            add("D2.value_out_of_bounds", "fix", f"{var}={v} is out of [{ps.min}, {ps.max}]; clamped to {cv}.")
        vals.append(round(cv, 6))
    vals = sorted(set(vals))
    if len(vals) > MAX_VALUES:
        idx = [round(i * (len(vals) - 1) / (MAX_VALUES - 1)) for i in range(MAX_VALUES)]
        vals = [vals[i] for i in idx]
        add("D4.too_many_values", "fix", f"Sweep reduced to {MAX_VALUES} evenly spaced values.")
    if len(vals) < MIN_VALUES:
        lo, hi = (vals[0], vals[-1]) if vals else (ps.min, ps.max)
        if hi - lo < 1e-9:
            lo, hi = ps.min + 0.1 * (ps.max - ps.min), ps.max - 0.1 * (ps.max - ps.min)
        vals = [round(lo + i * (hi - lo) / (MIN_VALUES - 1), 6) for i in range(MIN_VALUES)]
        add("D4.too_few_values", "fix", f"Sweeps need ≥{MIN_VALUES} values to detect non-monotonic (inverted-U) responses; expanded to {vals}.")
    span = (vals[-1] - vals[0]) / (ps.max - ps.min)
    if span < MIN_SPAN_FRACTION:
        add("D5.underpowered_span", "warn", f"Sweep covers only {span:.0%} of {var}'s range; a null result will be reported as inconclusive, not as 'no effect'.")

    # D6 — seeds vs stochasticity
    seeds = sorted(set(int(s) for s in design.seeds))[:MAX_SEEDS] or [0]
    stochastic = spec.stochastic_param is not None and (
        (var == spec.stochastic_param and max(vals) > 0) or controls.get(spec.stochastic_param, 0) > 0)
    if stochastic and len(seeds) < MIN_STOCHASTIC_SEEDS:
        seeds = sorted(set(seeds) | set(range(MIN_STOCHASTIC_SEEDS)))[:MIN_STOCHASTIC_SEEDS]
        add("D6.min_seeds", "fix", f"Noise is on, so a single run is anecdotal; raised to {len(seeds)} seeds.")

    # D7 — declared confounds
    for c in spec.confounds:
        if var in c.vars:
            partners = [v for v in c.vars if v != var]
            add("D7.confound", "warn", f"Confound with {partners}: {c.note} Partners held fixed at {[controls[p] for p in partners]}.")

    # D11 — domain timing checks (working-memory protocol)
    if spec.env_id == "wilson_cowan_wm":
        durs = vals if var == "stim_duration" else [controls["stim_duration"]]
        if max(durs) + 200.0 > 700.0 and (controls.get("distractor_strength", 0) > 0 or var == "distractor_strength"):
            add("D11.stimulus_overlaps_distractor", "block",
                "The stimulus would overlap the distractor window (700–800 ms), so encoding and interference can't be separated.")
        if var == "stim_duration":
            add("D11.window_confound", "warn",
                "Longer stimuli shorten the delay window that persistence is measured in; persistence is compared against window_ms.")

    fixed = design.model_copy(update={"intervention": design.intervention.model_copy(update={"values": vals}),
                                      "controls": controls, "seeds": seeds})

    # D9 — duplicates
    h = config_hash(spec.env_id, fixed)
    if h in past_hashes:
        add("D9.duplicate", "block", "This exact configuration was already run. Memory returns the previous result instead.")
        return None, F
    for pd in past_designs:
        if pd.intervention.var == var and all(abs(pd.controls.get(k, 0) - controls[k]) < 1e-6 for k in controls) \
                and set(pd.intervention.values) >= set(vals):
            add("D9.near_duplicate", "warn", "Values already covered by an earlier experiment with identical controls.")
            break

    # D10 — trial budget
    n_trials = len(vals) * len(seeds)
    if trials_used + n_trials > MAX_TRIALS_PER_RUN:
        F.append(GuardrailFinding(layer="budget", rule="D10.trial_budget", severity="block",
                                  message=f"Trial budget ({MAX_TRIALS_PER_RUN}) would be exceeded."))
        return None, F
    return fixed, F
