"""Environment adapter #1: a Wilson–Cowan-style working-memory circuit.

Two excitatory populations (A, B) compete through a shared inhibitory pool (I) and
direct cross-inhibition. A brief stimulus loads A; we measure whether activity persists
after the stimulus ends (the classic persistent-activity account of working memory).

Rates are dimensionless in [0, 1]; time is in ms. Conclusions apply ONLY to this model.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ..schemas import Confound, EnvironmentSpec, MetricSpec, ParamSpec, SeedHypothesis
from .base import ResearchEnvironment, register_env

# fixed internals (prototype-tuned so decayed / persistent / runaway / switched regimes are reachable)
TAU_E, TAU_I = 20.0, 10.0
W_IE, W_II = 1.0, 0.5
GAIN, THETA, BACKGROUND = 10.0, 0.8, 0.4
DT, T_TOTAL, T_ON = 0.5, 1500.0, 200.0
DISTRACTOR_ON, DISTRACTOR_LEN = 700.0, 100.0
HIGH = 0.5  # "active" threshold on rate
SELECTIVE_MARGIN = 0.2  # A must exceed B by this much to count as holding the memory
TRACE_POINTS = 300

SPEC = EnvironmentSpec(
    env_id="wilson_cowan_wm",
    version="1.0",
    title="Working-memory E/I circuit (Wilson–Cowan rate model)",
    description=(
        "Two excitatory populations A and B with self-excitation, a shared inhibitory population I and "
        "direct cross-inhibition. A stimulus briefly drives A (from 200 ms); an optional distractor drives B "
        "at 700–800 ms. The question is whether A's activity persists after the stimulus ends."
    ),
    params=[
        ParamSpec(name="w_EE", description="recurrent self-excitation of each E population", min=0.5, max=3.0, default=1.4),
        ParamSpec(name="w_EI", description="inhibition from I onto the E populations", min=0.0, max=2.0, default=1.0),
        ParamSpec(name="w_cross", description="direct cross-inhibition between A and B", min=0.0, max=1.5, default=0.5),
        ParamSpec(name="noise", description="std of white-noise input fluctuations", min=0.0, max=1.0, default=0.05),
        ParamSpec(name="stim_strength", description="input drive to A during the stimulus", min=0.0, max=2.0, default=1.0),
        ParamSpec(name="stim_duration", description="stimulus length", unit="ms", min=20.0, max=500.0, default=200.0),
        ParamSpec(name="distractor_strength", description="drive to B at 700–800 ms", min=0.0, max=2.0, default=0.0),
    ],
    metrics=[
        MetricSpec(name="persistence_ms", description="time A stays active (>0.5) AND selective (A-B>0.2) after stimulus offset; capped by the remaining window", kind="continuous", min=0.0, max=T_TOTAL - T_ON - 20.0),
        MetricSpec(name="window_ms", description="measurable delay window after stimulus offset (ceiling for persistence_ms)", kind="continuous", min=0.0),
        MetricSpec(name="final_state", description="state over the last 300 ms", kind="categorical",
                   categories=["persistent_A", "switched_B", "decayed", "runaway"]),
        MetricSpec(name="selectivity", description="mean (A-B)/(A+B) over the delay period", kind="continuous", min=-1.0, max=1.0),
        MetricSpec(name="delay_rate_A", description="mean rate of A over the last 300 ms", kind="continuous", min=0.0, max=1.0),
        MetricSpec(name="peak_rate", description="max rate of A or B", kind="continuous", min=0.0, max=1.0),
        MetricSpec(name="runaway", description="A and B both active at the end", kind="boolean"),
    ],
    primary_metric="persistence_ms",
    research_questions=[
        "How do recurrent excitation and inhibition interact to maintain working memory after a stimulus disappears?",
        "How robust is persistent activity to noise and distractors?",
    ],
    seed_hypotheses=[
        SeedHypothesis(statement="Persistent activity depends on strong recurrent excitation: more w_EE gives longer persistence.",
                       mechanism_var="w_EE", metric="persistence_ms", comparator="increases"),
        SeedHypothesis(statement="Inhibition stabilises the memory by suppressing the competing population: more w_EI gives higher selectivity.",
                       mechanism_var="w_EI", metric="selectivity", comparator="increases"),
        SeedHypothesis(statement="Persistent activity is fragile to fluctuations: more noise gives shorter persistence.",
                       mechanism_var="noise", metric="persistence_ms", comparator="decreases"),
    ],
    confounds=[
        Confound(vars=["stim_strength", "stim_duration"],
                 note="Both change the total input delivered to A; an effect of one cannot be attributed to 'input energy' without holding the other fixed."),
        Confound(vars=["w_EI", "w_cross"],
                 note="Both suppress the competing population; claims about 'inhibition' must say which pathway was manipulated."),
        Confound(vars=["noise", "distractor_strength"],
                 note="Both can knock the circuit out of its memory state; loss of persistence is not specific to one without the other held at zero."),
    ],
    stochastic_param="noise",
)


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-GAIN * (x - THETA)))


@register_env("wilson_cowan_wm")
class WilsonCowanWM(ResearchEnvironment):
    def spec(self) -> EnvironmentSpec:
        return SPEC

    def simulate(self, configs, seeds, keep_trace):
        n = len(configs)
        P = {k: np.array([c[k] for c in configs], dtype=float) for k in SPEC.defaults()}
        steps = int(T_TOTAL / DT)
        # common random numbers: the same seed gives the same noise sequence for every value in a sweep,
        # so differences between intervention values are not confounded by different noise draws.
        rngs = [np.random.default_rng(int(s)) for s in seeds]
        eA = np.zeros(n); eB = np.zeros(n); inh = np.zeros(n)
        stim_off = T_ON + P["stim_duration"]
        rec_every = steps // TRACE_POINTS
        trace = np.zeros((TRACE_POINTS, 3, n))
        above_A = np.zeros((steps, n), dtype=bool)
        tail_len = int(300.0 / DT)
        tailA = np.zeros(n); tailB = np.zeros(n); sel_acc = np.zeros(n); sel_cnt = np.zeros(n)
        peak = np.zeros(n)
        finite = np.ones(n, dtype=bool)
        noise_draws = np.stack([r.standard_normal((steps, 2)) for r in rngs], axis=2)  # steps x 2 x n
        for k in range(steps):
            t = k * DT
            inA = np.where((t >= T_ON) & (t < stim_off), P["stim_strength"], 0.0)
            inB = P["distractor_strength"] if DISTRACTOR_ON <= t < DISTRACTOR_ON + DISTRACTOR_LEN else 0.0
            xa = P["noise"] * noise_draws[k, 0]
            xb = P["noise"] * noise_draws[k, 1]
            dA = (-eA + _sigmoid(P["w_EE"] * eA - P["w_cross"] * eB - P["w_EI"] * inh + inA + BACKGROUND + xa)) / TAU_E
            dB = (-eB + _sigmoid(P["w_EE"] * eB - P["w_cross"] * eA - P["w_EI"] * inh + inB + BACKGROUND + xb)) / TAU_E
            dI = (-inh + _sigmoid(W_IE * (eA + eB) - W_II * inh)) / TAU_I
            eA = eA + DT * dA; eB = eB + DT * dB; inh = inh + DT * dI
            # a memory trace must be *selective*: A active AND clearly above B (runaway carries no item information)
            above_A[k] = (eA > HIGH) & (eA - eB > SELECTIVE_MARGIN)
            peak = np.maximum(peak, np.maximum(eA, eB))
            if k >= steps - tail_len:
                tailA += eA; tailB += eB
            in_delay = t >= stim_off
            sel_acc += np.where(in_delay, (eA - eB) / (eA + eB + 1e-6), 0.0)
            sel_cnt += in_delay
            if k % rec_every == 0 and k // rec_every < TRACE_POINTS:
                trace[k // rec_every] = np.stack([eA, eB, inh])
        finite &= np.isfinite(eA) & np.isfinite(eB) & np.isfinite(inh)
        tailA /= tail_len; tailB /= tail_len
        out = []
        for i in range(n):
            off_idx = int(stim_off[i] / DT)
            after = above_A[off_idx:, i]
            pers = float((np.argmin(after) if not after.all() else len(after)) * DT) if after.size else 0.0
            a_on, b_on = tailA[i] > HIGH, tailB[i] > HIGH
            state = "runaway" if a_on and b_on else "persistent_A" if a_on else "switched_B" if b_on else "decayed"
            metrics = {
                "persistence_ms": round(pers, 1),
                "window_ms": round(float(T_TOTAL - stim_off[i]), 1),
                "final_state": state,
                "selectivity": round(float(sel_acc[i] / max(sel_cnt[i], 1)), 4),
                "delay_rate_A": round(float(tailA[i]), 4),
                "peak_rate": round(float(peak[i]), 4),
                "runaway": bool(a_on and b_on),
            }
            tr = None
            if keep_trace[i]:
                tr = {
                    "t": [round(j * rec_every * DT, 1) for j in range(TRACE_POINTS)],
                    "E_A": np.round(trace[:, 0, i], 4).tolist(),
                    "E_B": np.round(trace[:, 1, i], 4).tolist(),
                    "I": np.round(trace[:, 2, i], 4).tolist(),
                    "stim": [T_ON, float(stim_off[i])],
                    "distractor": [DISTRACTOR_ON, DISTRACTOR_ON + DISTRACTOR_LEN] if P["distractor_strength"][i] > 0 else None,
                }
            out.append({"metrics": metrics, "valid": bool(finite[i]),
                        "note": None if finite[i] else "numerical divergence (non-finite rates)", "trace": tr})
        return out
