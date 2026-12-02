"""Layer 4 — statistics guardrails. The model never grades its own predictions; this code does.

  S1  invalid trials (numerical divergence) are excluded and reported, never silently averaged
  S2  effect size is normalised to the metric's range; |effect| < min_effect is 'no meaningful change'
  S3  seed-level bootstrap (fixed RNG) gives a p-value for the direction of the effect
  S4  Holm–Bonferroni correction across all predictions graded in one experiment (multiple comparisons)
  S5  ceiling/floor detection: if the metric is pinned at its limit, the result is INCONCLUSIVE, not 'no effect'
  S6  non-monotonic (inverted-U) detection: a monotonic prediction over a peaked response is CONTRADICTED
  S7  default verdict is 'inconclusive'; support needs direction + magnitude + significance
  S8  deterministic runs (no noise) carry no sampling uncertainty; this is stated, not hidden
"""
from __future__ import annotations

from collections import Counter

import numpy as np

from ..schemas import EnvironmentSpec, Evidence, ExperimentResult, Prediction

ALPHA = 0.05
N_BOOT = 400


def _spearman(x: np.ndarray, y: np.ndarray) -> float:
    if np.ptp(x) == 0 or np.ptp(y) == 0:
        return 0.0
    rx = np.argsort(np.argsort(x)).astype(float)
    ry = np.argsort(np.argsort(y)).astype(float)
    return float(np.corrcoef(rx, ry)[0, 1])


def _numeric(v) -> float:
    return float(v) if not isinstance(v, bool) else (1.0 if v else 0.0)


def evaluate_prediction(spec: EnvironmentSpec, pred: Prediction, result: ExperimentResult, idx: int = 0) -> Evidence:
    eid = result.experiment_id
    m = spec.metric(pred.metric)
    var = result.design.intervention.var

    def ev(verdict, detail, effect=None, p=None):
        return Evidence(experiment_id=eid, prediction_index=idx, verdict=verdict, effect=effect, p_value=p, detail=detail)

    if m is None:
        return ev("inconclusive", f"metric {pred.metric} not observed")
    if pred.intervention_var and pred.intervention_var != var:
        return ev("inconclusive", f"experiment manipulated {var}, prediction concerns {pred.intervention_var}")

    valid = [t for t in result.trials if t.valid]
    dropped = len(result.trials) - len(valid)
    note_drop = f" ({dropped} invalid trial(s) excluded)" if dropped else ""
    values = sorted({t.value for t in valid})
    if pred.range:
        values = [v for v in values if pred.range[0] - 1e-9 <= v <= pred.range[1] + 1e-9]

    if pred.comparator == "equals_category":
        target = values[-1] if values else None
        cats = [str(t.metrics[pred.metric]) for t in valid if t.value == target]
        if not cats:
            return ev("inconclusive", "no valid trials" + note_drop)
        modal, n = Counter(cats).most_common(1)[0]
        frac = n / len(cats)
        want = str(pred.threshold).lower()
        if modal.lower() == want and frac >= 0.67:
            return ev("supported", f"modal {pred.metric} at {var}={target} is {modal} ({n}/{len(cats)})" + note_drop, frac)
        if modal.lower() != want and frac >= 0.67:
            return ev("contradicted", f"modal {pred.metric} at {var}={target} is {modal}, not {pred.threshold}" + note_drop, frac)
        return ev("inconclusive", f"no consistent category across seeds ({dict(Counter(cats))})" + note_drop)

    if len(values) < 3 and pred.comparator in ("increases", "decreases", "no_change"):
        return ev("inconclusive", f"only {len(values)} value(s) inside the prediction's range; need ≥3" + note_drop)

    by_val = {v: np.array([_numeric(t.metrics[pred.metric]) for t in valid if t.value == v]) for v in values}
    means = np.array([by_val[v].mean() for v in values])
    lo = m.min if m.min is not None else float(min(means.min(), 0))
    hi = m.max if m.max is not None else float(max(means.max(), 1e-9))
    scale = max(hi - lo, 1e-9)

    # S5 ceiling / floor (uses a per-trial window if the env reports one, e.g. window_ms)
    def at_limit(v):
        trials = [t for t in valid if t.value == v]
        if pred.metric == "persistence_ms" and trials and "window_ms" in trials[0].metrics:
            return all(t.metrics[pred.metric] >= t.metrics["window_ms"] - 1 for t in trials), "ceiling (memory held for the whole delay window)"
        mean = by_val[v].mean()
        if m.max is not None and mean >= m.max - 0.01 * scale:
            return True, "ceiling"
        if m.min is not None and mean <= m.min + 0.01 * scale:
            return True, "floor"
        return False, ""

    limits = [at_limit(v) for v in values]
    if all(l for l, _ in limits):
        return ev("inconclusive", f"{limits[0][1]} at every tested value; the measure can't register a change" + note_drop)

    if pred.comparator in ("gt", "lt"):
        thr = float(pred.threshold)
        ok = (means > thr).all() if pred.comparator == "gt" else (means < thr).all()
        bad = (means <= thr).all() if pred.comparator == "gt" else (means >= thr).all()
        verdict = "supported" if ok else "contradicted" if bad else "inconclusive"
        return ev(verdict, f"means {np.round(means, 3).tolist()} vs {pred.comparator} {thr}" + note_drop)

    effect = float((means[-1] - means[0]) / scale)
    # S3 bootstrap over seeds
    rng = np.random.default_rng(0)
    deterministic = all(np.ptp(by_val[v]) == 0 for v in values)
    if deterministic:
        p = 0.0 if abs(effect) >= pred.min_effect else 1.0
    else:
        boots = []
        for _ in range(N_BOOT):
            bm = [rng.choice(by_val[v], size=len(by_val[v]), replace=True).mean() for v in values]
            boots.append(_spearman(np.array(values), np.array(bm)))
        boots = np.array(boots)
        p = float(min(1.0, 2 * min((boots <= 0).mean(), (boots >= 0).mean())))
    det = " (deterministic: no sampling noise, effect-size criterion only)" if deterministic else ""

    # S6 non-monotonic response
    k = int(np.argmax(means)) if pred.comparator != "decreases" else int(np.argmin(means))
    if 0 < k < len(values) - 1:
        rise = abs(means[k] - means[0]) / scale
        fall = abs(means[k] - means[-1]) / scale
        if rise >= pred.min_effect and fall >= pred.min_effect and pred.comparator in ("increases", "decreases"):
            shape = "inverted-U" if pred.comparator == "increases" else "U-shaped"
            return ev("contradicted",
                      f"non-monotonic ({shape}): {pred.metric} peaks at {var}={values[k]} and falls again at {values[-1]}; "
                      f"a monotonic '{pred.comparator}' claim does not hold over the tested range" + note_drop + det,
                      effect, p)

    direction = 1 if pred.comparator == "increases" else -1 if pred.comparator == "decreases" else 0
    if pred.comparator == "no_change":
        if abs(effect) < pred.min_effect:
            return ev("supported", f"effect {effect:+.2f} below the meaningful threshold {pred.min_effect}" + note_drop + det, effect, p)
        return ev("contradicted" if p < ALPHA else "inconclusive", f"effect {effect:+.2f} (p={p:.3f})" + note_drop + det, effect, p)
    if abs(effect) < pred.min_effect:
        return ev("inconclusive", f"effect {effect:+.2f} is smaller than the meaningful threshold {pred.min_effect}" + note_drop + det, effect, p)
    if np.sign(effect) == direction:
        return ev("supported" if p < ALPHA else "inconclusive", f"{pred.metric} {pred.comparator} (effect {effect:+.2f}, p={p:.3f})" + note_drop + det, effect, p)
    return ev("contradicted" if p < ALPHA else "inconclusive", f"opposite direction: effect {effect:+.2f}, p={p:.3f}" + note_drop + det, effect, p)


def holm_adjust(evidence: list[Evidence]) -> list[Evidence]:
    """S4: Holm–Bonferroni over every p-valued verdict from one experiment."""
    tested = [(i, e) for i, e in enumerate(evidence) if e.p_value is not None and e.verdict != "inconclusive"
              and "non-monotonic" not in e.detail]
    m = len(tested)
    out = list(evidence)
    for rank, (i, e) in enumerate(sorted(tested, key=lambda x: x[1].p_value)):
        adj = min(1.0, e.p_value * (m - rank))
        if adj >= ALPHA:
            out[i] = e.model_copy(update={"verdict": "inconclusive",
                                          "detail": e.detail + f" — not significant after Holm correction (adj p={adj:.3f})"})
        elif m > 1:
            out[i] = e.model_copy(update={"detail": e.detail + f" (Holm adj p={adj:.3f})"})
    return out


def result_flags(spec: EnvironmentSpec, result: ExperimentResult) -> list[str]:
    flags = []
    bad = [t for t in result.trials if not t.valid]
    if bad:
        flags.append(f"S1: {len(bad)} trial(s) diverged numerically and were excluded")
    if any(t.metrics.get("runaway") for t in result.trials):
        vals = sorted({t.value for t in result.trials if t.metrics.get("runaway")})
        flags.append(f"Runaway (both populations active) at {result.design.intervention.var}={vals}: activity there carries no item information")
    if spec.stochastic_param and all(result.design.controls.get(spec.stochastic_param, 0) == 0 for _ in [0]) \
            and result.design.intervention.var != spec.stochastic_param:
        flags.append("S8: noise is off, so results are deterministic and seeds are identical")
    return flags
