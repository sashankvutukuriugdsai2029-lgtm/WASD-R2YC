"""Gemini adapter: structured JSON decisions, one repair retry, then a logged fallback to ScriptedModel."""
from __future__ import annotations

import json
import os

from pydantic import TypeAdapter, ValidationError

from ..harness.prompts import render_context, system_prompt
from ..schemas import AgentDecision
from .base import DecisionContext, ModelAdapter
from .scripted import ScriptedModel

_DECISION = TypeAdapter(AgentDecision)


class GeminiModel(ModelAdapter):
    paid = True

    def __init__(self, model: str | None = None):
        from google import genai  # optional dependency

        self.model_id = model or os.environ.get("NEUROLOOP_MODEL", "gemini-flash-latest")
        self._client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        self._fallback = ScriptedModel()
        self.last_prompt = ""
        self.fallbacks = 0

    def _call(self, prompt: str) -> str:
        from google.genai import types

        resp = self._client.models.generate_content(
            model=self.model_id, contents=prompt,
            config=types.GenerateContentConfig(system_instruction=self._system, temperature=0.3,
                                               response_mime_type="application/json"))
        return resp.text or ""

    def decide(self, ctx: DecisionContext, allowed: list[str]):
        self._system = system_prompt(ctx.spec, ctx.question, ctx.mode, ctx.experiments_left, allowed)
        prompt = render_context(ctx, allowed)
        self.last_prompt = self._system + "\n" + prompt
        err = None
        for attempt in range(2):
            try:
                raw = self._call(prompt if attempt == 0 else prompt + f"\n\nYour previous reply failed validation:\n{err}\n"
                                 f"Return ONE corrected JSON object whose \"type\" is one of {allowed}.")
                d = _DECISION.validate_python(json.loads(raw))
                if d.type not in allowed:
                    raise ValueError(f"decision type {d.type!r} not allowed here; allowed {allowed}")
                return d
            except (ValidationError, ValueError, json.JSONDecodeError) as e:
                err = str(e)[:1500]
            except Exception as e:  # network / quota: no retry storm
                err = f"{type(e).__name__}: {e}"[:500]
                break
        self.fallbacks += 1
        d = self._fallback.decide(ctx, allowed)
        d._fallback_reason = err  # type: ignore[attr-defined]
        return d


def available() -> bool:
    if not os.environ.get("GEMINI_API_KEY"):
        return False
    try:
        import google.genai  # noqa: F401
        return True
    except ImportError:
        return False
