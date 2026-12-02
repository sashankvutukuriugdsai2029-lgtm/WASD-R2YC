"""Model adapter interface: the only thing a 'brain' has to implement."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from ..schemas import EnvironmentSpec, ExperimentResult, Hypothesis


@dataclass
class DecisionContext:
    spec: EnvironmentSpec
    question: str
    mode: str
    hypotheses: list[Hypothesis]
    experiments: list[ExperimentResult]
    experiments_left: int
    last_feedback: list[str] = field(default_factory=list)  # guardrail + evaluator messages from the previous step
    extra: dict[str, Any] = field(default_factory=dict)


class ModelAdapter(ABC):
    model_id: str = "abstract"
    paid: bool = False  # spends money per call: needs explicit human consent

    @abstractmethod
    def decide(self, ctx: DecisionContext, allowed: list[str]):
        """Return one AgentDecision whose `type` is in `allowed`."""
