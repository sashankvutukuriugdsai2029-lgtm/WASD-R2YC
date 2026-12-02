"""Guardrails are layered and run as deterministic code, never by the model.

1 scope (ethics/bias/privacy) · 2 hypothesis (falsifiability, pre-registration) · 3 design (experimental method)
4 statistics (in harness.evaluator) · 5 claims (honest output) · 6 human control (stop, paid-model consent)
"""
from .claims import check_conclusion
from .design import check_design, config_hash
from .hypothesis import check_hypothesis, check_revision, predictions_hash
from .scope import screen_question

__all__ = ["check_conclusion", "check_design", "config_hash", "check_hypothesis", "check_revision",
           "predictions_hash", "screen_question"]
