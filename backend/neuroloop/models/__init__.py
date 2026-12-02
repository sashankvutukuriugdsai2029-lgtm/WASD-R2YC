from .base import DecisionContext, ModelAdapter
from .scripted import ScriptedModel


def available_models() -> list[dict]:
    from . import gemini

    out = [{"id": "scripted", "label": "Scripted baseline (offline, free)", "paid": False, "available": True}]
    out.append({"id": "gemini", "label": "Gemini (uses API credits)", "paid": True, "available": gemini.available()})
    return out


def make_model(model_id: str) -> ModelAdapter:
    if model_id == "gemini":
        from .gemini import GeminiModel

        return GeminiModel()
    return ScriptedModel()


__all__ = ["DecisionContext", "ModelAdapter", "ScriptedModel", "available_models", "make_model"]
