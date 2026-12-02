"""FastAPI app: REST + Server-Sent Events, and serves the static web UI."""
from __future__ import annotations

import asyncio
import json
import os
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .. import guardrails as G
from ..envs import list_envs, make_env
from ..harness import ResearchHarness, replay
from ..models import available_models, make_model

WEB = Path(__file__).resolve().parents[3] / "web"
app = FastAPI(title="NEUROLOOP", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=os.environ.get("NEUROLOOP_CORS", "*").split(","),
                   allow_methods=["*"], allow_headers=["*"])
RUNS: dict[str, ResearchHarness] = {}
MAX_CONCURRENT = 4


class RunRequest(BaseModel):
    question: str = Field(min_length=1, max_length=600)
    env_id: str = "wilson_cowan_wm"
    model_id: str = "scripted"
    mode: str = "investigate"
    budget: int = Field(6, ge=1, le=10)
    confirm_paid_model: bool = False  # human consent before anything that spends money


class ScreenRequest(BaseModel):
    question: str


class ManualRequest(BaseModel):
    env_id: str = "wilson_cowan_wm"
    config: dict[str, float] = {}
    seed: int = 0


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/envs")
def envs():
    return [make_env(e).spec().model_dump() for e in list_envs()]


@app.get("/api/models")
def models():
    return available_models()


@app.post("/api/screen")
def screen(req: ScreenRequest):
    v = G.screen_question(req.question)
    return {"allowed": v.allowed, "traits_detected": v.traits_detected, "findings": [f.model_dump() for f in v.findings]}


@app.get("/api/bias-check")
def bias_check():
    from ..guardrails.bias_eval import run_bias_eval

    return run_bias_eval()


@app.post("/api/runs")
def start_run(req: RunRequest):
    if req.env_id not in list_envs():
        raise HTTPException(400, f"unknown env {req.env_id}")
    model_info = next((m for m in available_models() if m["id"] == req.model_id), None)
    if model_info is None or not model_info["available"]:
        raise HTTPException(400, f"model {req.model_id} is not available (missing API key?)")
    if model_info["paid"] and not req.confirm_paid_model:
        raise HTTPException(409, "This model spends API credits. A human must confirm (confirm_paid_model=true).")
    if sum(1 for r in RUNS.values() if r.status == "running") >= MAX_CONCURRENT:
        raise HTTPException(429, "Too many concurrent runs; try again shortly.")
    h = ResearchHarness(make_env(req.env_id), make_model(req.model_id), question=req.question, mode=req.mode, budget=req.budget)
    RUNS[h.run_id] = h

    def _go():
        try:
            h.run()
        except Exception:
            pass  # already emitted as an 'error' event

    threading.Thread(target=_go, daemon=True).start()
    return {"run_id": h.run_id}


def _get(run_id: str) -> ResearchHarness:
    if run_id not in RUNS:
        raise HTTPException(404, "unknown run")
    return RUNS[run_id]


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    return _get(run_id).summary()


@app.post("/api/runs/{run_id}/stop")
def stop_run(run_id: str):
    _get(run_id).stop()
    return {"stopping": True}


@app.post("/api/runs/{run_id}/replay")
def replay_run(run_id: str):
    h = _get(run_id)
    return replay(h.env, h.results)


@app.get("/api/runs/{run_id}/trace")
def trace(run_id: str):
    h = _get(run_id)
    return FileResponse(h.bus.path, media_type="application/x-ndjson", filename=f"neuroloop-{run_id}.jsonl")


@app.get("/api/runs/{run_id}/events")
async def events(run_id: str):
    h = _get(run_id)

    async def gen():
        i = 0
        while True:
            evs = h.bus.events
            while i < len(evs):
                yield f"id: {i}\ndata: {evs[i].model_dump_json()}\n\n"
                i += 1
            if h.status not in ("created", "running") and i >= len(h.bus.events):
                yield "event: end\ndata: {}\n\n"
                return
            await asyncio.sleep(0.15)

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.post("/api/experiments/manual")
def manual(req: ManualRequest):
    env = make_env(req.env_id)
    spec = env.spec()
    cfg = spec.defaults()
    notes = []
    for k, v in req.config.items():
        p = spec.param(k)
        if p is None:
            notes.append(f"ignored unknown parameter {k}")
            continue
        cv = min(max(float(v), p.min), p.max)
        if cv != v:
            notes.append(f"{k} clamped to {cv}")
        cfg[k] = cv
    r = env.simulate([cfg], [req.seed], [True])[0]
    return {"config": cfg, "notes": notes, **r}


if WEB.exists():
    app.mount("/static", StaticFiles(directory=WEB), name="static")

    @app.get("/")
    def index():
        return FileResponse(WEB / "index.html")
