"""Shared contracts between model, harness, environments and UI.

The model only ever produces `AgentDecision` objects. Everything else is produced by
deterministic harness code.
"""
from __future__ import annotations

from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, Field

# ---------------------------------------------------------------- environment spec


class ParamSpec(BaseModel):
    name: str
    description: str
    unit: str = ""
    min: float
    max: float
    default: float


class MetricSpec(BaseModel):
    name: str
    description: str
    kind: Literal["continuous", "categorical", "boolean"]
    categories: list[str] | None = None
    min: float | None = None  # known floor (for floor-effect detection)
    max: float | None = None  # known ceiling (for ceiling-effect detection)


class Confound(BaseModel):
    """A known confound in this environment, declared by the domain expert who wrote the adapter."""

    vars: list[str]
    note: str


class SeedHypothesis(BaseModel):
    """Domain priors an environment may offer (used by ScriptedModel and shown to LLMs as context)."""

    statement: str
    mechanism_var: str
    metric: str
    comparator: Literal["increases", "decreases"]


class EnvironmentSpec(BaseModel):
    env_id: str
    version: str
    title: str
    description: str
    params: list[ParamSpec]
    metrics: list[MetricSpec]
    primary_metric: str
    research_questions: list[str] = []
    seed_hypotheses: list[SeedHypothesis] = []
    confounds: list[Confound] = []
    stochastic_param: str | None = None  # param that injects noise (seeds matter when > 0)
    disclaimer: str = "Simulated model — not biological evidence."

    def param(self, name: str) -> ParamSpec | None:
        return next((p for p in self.params if p.name == name), None)

    def metric(self, name: str) -> MetricSpec | None:
        return next((m for m in self.metrics if m.name == name), None)

    def defaults(self) -> dict[str, float]:
        return {p.name: p.default for p in self.params}


# ---------------------------------------------------------------- hypotheses

Comparator = Literal["increases", "decreases", "no_change", "gt", "lt", "equals_category"]
Verdict = Literal["supported", "contradicted", "inconclusive"]


class Prediction(BaseModel):
    metric: str
    comparator: Comparator
    intervention_var: str | None = None
    threshold: float | str | None = None
    range: tuple[float, float] | None = None  # restrict the claim to this sub-range of the intervention var
    condition: dict[str, float] = {}  # parameter values the claim is conditional on (planner uses them as controls)
    min_effect: float = 0.15  # minimum normalised effect size to count as a real change


class Evidence(BaseModel):
    experiment_id: str
    prediction_index: int
    verdict: Verdict
    effect: float | None = None
    p_value: float | None = None
    detail: str


class Hypothesis(BaseModel):
    id: str = ""
    version: str = "1"
    parent_id: str | None = None
    statement: str
    mechanism_vars: list[str]
    predictions: list[Prediction] = Field(min_length=1)
    assumptions: list[str] = []
    status: Literal["proposed", "testing", "supported", "contradicted", "revised", "rejected"] = "proposed"
    confidence: float = 0.5
    evidence: list[Evidence] = []
    revision_reason: str | None = None
    created_by: str = ""
    predictions_locked: bool = False  # pre-registration lock: set once any prediction has been tested
    predictions_hash: str | None = None


# ---------------------------------------------------------------- experiments


class Intervention(BaseModel):
    var: str
    values: list[float] = Field(min_length=1)


class ExperimentDesign(BaseModel):
    hypothesis_ids: list[str] = []
    intervention: Intervention
    controls: dict[str, float] = {}
    seeds: list[int] = [0, 1, 2]
    rationale: str = ""


class Trial(BaseModel):
    value: float
    seed: int
    metrics: dict[str, Any]
    valid: bool = True
    note: str | None = None


class ExperimentResult(BaseModel):
    experiment_id: str
    config_hash: str
    design: ExperimentDesign
    trials: list[Trial]
    summary: dict[str, list[Any]]  # metric -> per-value aggregate (mean or modal category)
    flags: list[str] = []  # quality flags raised by result guardrails (ceiling, runaway, invalid trials…)
    timeseries: dict[str, dict[str, Any]] = {}  # value -> {series_name: samples}


# ---------------------------------------------------------------- model decisions


class ProposeHypotheses(BaseModel):
    type: Literal["propose_hypotheses"] = "propose_hypotheses"
    hypotheses: list[Hypothesis]
    rationale: str = ""


class ReviseHypothesis(BaseModel):
    type: Literal["revise_hypothesis"] = "revise_hypothesis"
    parent_id: str
    revised: Hypothesis
    cited_evidence: list[str] = []  # experiment ids that motivated the revision
    rationale: str = ""


class DesignExperiments(BaseModel):
    type: Literal["design_experiments"] = "design_experiments"
    candidates: list[ExperimentDesign] = Field(min_length=1, max_length=4)
    rationale: str = ""


class Conclude(BaseModel):
    type: Literal["conclude"] = "conclude"
    best_hypothesis_id: str | None = None
    summary: str
    limitations: list[str] = []


AgentDecision = Annotated[
    Union[ProposeHypotheses, ReviseHypothesis, DesignExperiments, Conclude], Field(discriminator="type")
]

# ---------------------------------------------------------------- guardrails & trace


class GuardrailFinding(BaseModel):
    layer: Literal["scope", "hypothesis", "design", "statistics", "claims", "budget", "human"]
    rule: str
    severity: Literal["block", "fix", "warn", "info"]
    message: str


class TraceEvent(BaseModel):
    run_id: str
    step: int
    ts: float
    type: str
    model_id: str | None = None
    prompt_hash: str | None = None
    config_hash: str | None = None
    payload: dict[str, Any] = {}
