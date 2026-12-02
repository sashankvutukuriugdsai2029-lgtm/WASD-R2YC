"""The environment contract. The harness only ever talks to this interface."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from ..schemas import EnvironmentSpec

_REGISTRY: dict[str, type["ResearchEnvironment"]] = {}


def register_env(env_id: str):
    def deco(cls):
        _REGISTRY[env_id] = cls
        return cls

    return deco


def make_env(env_id: str) -> "ResearchEnvironment":
    if env_id not in _REGISTRY:
        raise KeyError(f"unknown environment {env_id!r}; known: {sorted(_REGISTRY)}")
    return _REGISTRY[env_id]()


def list_envs() -> list[str]:
    return sorted(_REGISTRY)


class ResearchEnvironment(ABC):
    """reset · observe · act · evaluate, plus a machine-readable spec.

    `simulate` is the batched fast path used by the ToolRouter: it runs many
    (config, seed) pairs at once and returns metrics plus a few downsampled traces.
    """

    def __init__(self) -> None:
        self._config: dict[str, float] = {}
        self._seed = 0
        self._last: dict[str, Any] | None = None

    @abstractmethod
    def spec(self) -> EnvironmentSpec: ...

    @abstractmethod
    def simulate(
        self, configs: list[dict[str, float]], seeds: list[int], keep_trace: list[bool]
    ) -> list[dict[str, Any]]:
        """Return one dict per (config, seed): {"metrics": {...}, "valid": bool, "note": str|None, "trace": {...}|None}."""

    # -- single-step gym-style API (used for manual runs and by external agents) --
    def reset(self, config: dict[str, float] | None = None, seed: int = 0) -> dict[str, Any]:
        self._config = {**self.spec().defaults(), **(config or {})}
        self._seed = seed
        self._last = None
        return self.observe()

    def observe(self) -> dict[str, Any]:
        return {"config": dict(self._config), "seed": self._seed, "last": self._last}

    def act(self, action: dict[str, Any]) -> dict[str, Any]:
        if action.get("type") == "set":
            self._config[action["var"]] = float(action["value"])
        elif action.get("type") == "run_trial":
            self._last = self.simulate([self._config], [self._seed], [True])[0]
        else:
            raise ValueError(f"unsupported action {action!r}")
        return self.observe()

    def evaluate(self, prediction, result):
        from ..harness.evaluator import evaluate_prediction

        return evaluate_prediction(self.spec(), prediction, result)
