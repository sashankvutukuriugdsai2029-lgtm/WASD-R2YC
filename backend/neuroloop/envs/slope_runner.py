"""Environment adapter #2: SlopeRunner, a generic 1-D vehicle-on-a-hill physics toy.

It exists to prove the harness is environment-agnostic: the same loop, guardrails,
evaluator and UI run on it with only a config switch.
"""
from __future__ import annotations

import math

import numpy as np

from ..schemas import Confound, EnvironmentSpec, MetricSpec, ParamSpec, SeedHypothesis
from .base import ResearchEnvironment, register_env

G = 9.81
DT = 0.05
T_MAX = 60.0

SPEC = EnvironmentSpec(
    env_id="slope_runner",
    version="1.0",
    title="SlopeRunner (toy hill-climb physics)",
    description=(
        "A vehicle drives up a rough slope until it runs out of fuel or flips. Traction is limited by grip; "
        "too much torque for the mass lifts the front wheels and flips the vehicle."
    ),
    params=[
        ParamSpec(name="torque", description="engine drive force per kg (N/kg)", min=2.0, max=30.0, default=10.0),
        ParamSpec(name="mass", description="vehicle mass", unit="kg", min=200.0, max=2000.0, default=800.0),
        ParamSpec(name="grip", description="tyre friction coefficient", min=0.2, max=1.2, default=0.7),
        ParamSpec(name="slope_deg", description="mean slope of the hill", unit="deg", min=0.0, max=30.0, default=10.0),
        ParamSpec(name="fuel", description="fuel units", min=10.0, max=100.0, default=50.0),
        ParamSpec(name="roughness", description="terrain bump amplitude (stochastic)", min=0.0, max=1.0, default=0.2),
    ],
    metrics=[
        MetricSpec(name="distance", description="distance travelled", kind="continuous", min=0.0),
        MetricSpec(name="flipped", description="vehicle flipped", kind="boolean"),
        MetricSpec(name="top_speed", description="maximum speed (m/s)", kind="continuous", min=0.0),
        MetricSpec(name="fuel_used", description="fuel consumed", kind="continuous", min=0.0),
        MetricSpec(name="outcome", description="how the run ended", kind="categorical",
                   categories=["out_of_fuel", "flipped", "stalled", "timeout"]),
    ],
    primary_metric="distance",
    research_questions=["How do torque and grip trade off to maximise distance up a hill?"],
    seed_hypotheses=[
        SeedHypothesis(statement="More torque always gives more distance.", mechanism_var="torque", metric="distance", comparator="increases"),
        SeedHypothesis(statement="Better grip gives more distance.", mechanism_var="grip", metric="distance", comparator="increases"),
        SeedHypothesis(statement="Steeper slopes reduce distance.", mechanism_var="slope_deg", metric="distance", comparator="decreases"),
    ],
    confounds=[Confound(vars=["torque", "mass"], note="Flip risk depends on the torque-to-mass ratio, not on either alone.")],
    stochastic_param="roughness",
)


@register_env("slope_runner")
class SlopeRunner(ResearchEnvironment):
    def spec(self) -> EnvironmentSpec:
        return SPEC

    def simulate(self, configs, seeds, keep_trace):
        out = []
        for cfg, seed, keep in zip(configs, seeds, keep_trace):
            rng = np.random.default_rng(int(seed))
            x = v = top = 0.0
            fuel = cfg["fuel"]
            outcome = "timeout"
            flipped = False
            xs, vs = [], []
            steps = int(T_MAX / DT)
            for k in range(steps):
                theta = math.radians(cfg["slope_deg"] + cfg["roughness"] * 8.0 * math.sin(x / 7.0 + rng.normal(0, 0.3)))
                drive = min(cfg["torque"], cfg["grip"] * G * math.cos(theta))  # traction-limited
                acc = drive - G * math.sin(theta) - 0.02 * v * v
                # front lift: excess torque relative to the mass-weighted righting moment
                lift = cfg["torque"] / (G * math.cos(theta)) - 0.9 - 400.0 / cfg["mass"]
                if lift > 0.6 + rng.normal(0, 0.05):
                    flipped, outcome = True, "flipped"
                    break
                v = max(0.0, v + acc * DT)
                x += v * DT
                top = max(top, v)
                fuel -= DT * (0.4 + 0.02 * cfg["torque"])
                if keep and k % 12 == 0:
                    xs.append(round(k * DT, 2)); vs.append(round(v, 3))
                if fuel <= 0:
                    outcome = "out_of_fuel"
                    break
                if v == 0.0 and k > 40:
                    outcome = "stalled"
                    break
            metrics = {"distance": round(x, 2), "flipped": flipped, "top_speed": round(top, 3),
                       "fuel_used": round(cfg["fuel"] - max(fuel, 0.0), 2), "outcome": outcome}
            tr = {"t": xs, "speed": vs} if keep else None
            out.append({"metrics": metrics, "valid": True, "note": None, "trace": tr})
        return out
