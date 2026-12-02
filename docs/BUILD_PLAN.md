# NEUROLOOP — Build Plan

> Team of 3 · four-hour build window · contract-first. Read [PRD](PRD.md) and [ARCHITECTURE](ARCHITECTURE.md) first.
> Roles: **P1 = Environment & Simulation**, **P2 = Harness Core & Models**, **P3 = Frontend & Demo**.

## Phase 0: Before the clock starts (prep, allowed by most buildathon rules; check yours)

| # | Task | Owner | Done when |
|---|---|---|---|
| 0.1 | Team signs off on PRD scope (M1–M11) and the open questions in PRD §12 | All | Decisions written in PRD |
| 0.2 | Get API keys (Gemini; Claude optional) into each laptop's `.env` | All | `.env` present and gitignored |
| 0.3 | Install toolchain: `uv`, Node 20+, Python 3.11+ | All | `uv --version`, `node -v` |
| 0.4 | Pull the Neuromatch W2D4 Wilson–Cowan notebook. Find params that give bistability. | P1 | Notes in `docs/notes/wc-params.md` |
| 0.5 | Verify the current Gemini model id and structured-output params (context7 / ai.google.dev) | P2 | Model id in `.env.example` |
| 0.6 | Rehearse the demo script below once on paper | P3 | — |
| 0.7 | Open Claude Code in the repo. Confirm the skills load (`/graphify`, ui-ux-pro-max, frontend-design). | All | See SKILLS.md |

## Phase 1: Build timeline (4:00)

| Time | P1 Environment | P2 Harness | P3 Frontend | Sync point |
|---|---|---|---|---|
| **0:00–0:30** | Scaffold `backend/` (uv, FastAPI hello). Write `envs/base.py`. | **Write `schemas.py`** (all contracts) | Scaffold Vite + React + TS + Tailwind. Tokens from DESIGN_SYSTEM. Generate `types.ts` from schemas. | **0:30 CONTRACT FREEZE.** `schemas.py` + `types.ts` + `mocks/run.fixture.json` committed. |
| **0:30–1:30** | `WilsonCowanWM`: equations, metrics, `spec()`. Test that all 4 regimes are reachable. | `ScriptedModel`, `guardrails.py`, `evaluator.py` (+ unit tests on synthetic series) | Research Lab screen against mocks: spec-driven param panel, circuit SVG, hypothesis list, activity log | **1:30** env returns real metrics; harness evaluates synthetic data |
| **1:30–2:30** | `ToolRouter` integration, `/api/experiments/manual`, timeseries endpoint, downsampling | `controller.py` loop + `HypothesisManager` + `trace.py` (SQLite + JSONL + SSE). End-to-end run with ScriptedModel. | Live Experiment screen: Plotly traces, small multiples, metric strip. SSE client with mock replay. | **2:30** an end-to-end ScriptedModel run streams to the UI |
| **2:30–3:15** | `SlopeRunner` env (replaceability proof) | `GeminiAdapter` + repair loop + fallback. Planner discrimination scoring (S1). | Hypothesis Evolution: lineage graph, hypothesis cards, experiment table, "why this experiment" card | **3:15** Gemini run produces an H1 → H1.1 revision |
| **3:15–3:45** | Replay endpoint + determinism test | Tune prompts for the demo path. Record the **golden run** trace. | Trace drawer, env/model switcher, disclaimer badge, polish pass (ui-ux-pro-max checklist) | **3:45 FEATURE FREEZE** |
| **3:45–4:00** | Fallback checks (offline mode) | Pitch numbers ready (experiments, revisions) | Rehearse demo twice: once live, once on the golden run | Ship |

**Critical-path rule:** P2 and P3 never wait on P1. They build against `mocks/run.fixture.json` and ScriptedModel until the real env lands.

## Phase 2: Task breakdown (tickets)

### P1: Environment
- [ ] `envs/base.py`: ABC + `@register_env` registry + generic `Observation`/`StepResult`
- [ ] `wilson_cowan.py`: Euler–Maruyama, seeded `np.random.default_rng(seed)`, vectorised over seeds
- [ ] Metrics: `persistence_ms`, `final_state`, `selectivity`, `delay_rate_A`, `peak_rate`, `runaway`
- [ ] `tests/test_regimes.py`: one config per final_state category. Determinism. < 200 ms.
- [ ] `slope_runner.py`: params, metrics and spec. Same tests pattern.
- [ ] `/api/experiments/manual`, `/api/experiments/{id}/timeseries` (downsample to ≤ 600 pts)
- [ ] Replay: re-run recorded designs and assert identical metrics

### P2: Harness core
- [ ] `schemas.py` (ARCHITECTURE §3), exported JSON Schema → `frontend/src/api/types.ts` (via `datamodel-code-generator` or hand-mirrored)
- [ ] `models/base.py`, `scripted.py`, `gemini.py` (+ `claude.py` if time)
- [ ] `guardrails.py`, `evaluator.py` (direction/threshold/category + non-monotonic detection)
- [ ] `state.py` (ResearchState, HypothesisManager with lineage), `memory.py` (config hash, nearest-neighbour redundancy)
- [ ] `planner.py` (discrimination score), `controller.py` (loop + stopping policy), `trace.py`
- [ ] `api/routes.py` + `api/events.py` (SSE with `Last-Event-ID`)
- [ ] `tests/test_harness_e2e.py`: ScriptedModel on both envs gives ≥ 1 revision and concludes within budget

### P3: Frontend & demo
- [ ] Tokens + fonts + Lucide. Top bar with env/model/mode/budget/run controls.
- [ ] `ResearchLab.tsx`: brief, hypothesis list, `CircuitDiagram`, spec-driven `ParamPanel`, `AgentLog`
- [ ] `LiveExperiment.tsx`: `ActivityChart` (Plotly scattergl, stimulus band, dash styles), small multiples, metric strip
- [ ] `HypothesisEvolution.tsx`: `LineageGraph`, `HypothesisCard`, experiment table, next-experiment rationale
- [ ] `TraceDrawer.tsx` + Replay + Export
- [ ] Playwright smoke test (start run → chart renders → revision card appears)
- [ ] Demo script rehearsal + golden-run fallback toggle

## Phase 3: Definition of Done (demo-ready)

1. `uv run pytest` is green (regimes, evaluator, guardrails, e2e, replay).
2. `uv run uvicorn neuroloop.api.app:app` + `npm run dev` gives a working UI at `localhost:5173`.
3. A live Gemini run shows: H1–H3 proposed → sweep → **contradiction** → **H1.1 revision** → **discriminating follow-up** → conclusion with limitations.
4. Switching the env to SlopeRunner runs with **zero code changes**.
5. Switching the model to Scripted (offline) runs with **zero code changes**.
6. Replay returns `identical: true`.
7. The UI passes the DESIGN_SYSTEM §5 checklist at 1440 px and 1024 px.

## Phase 4: Four-minute demo script

| t | Beat | Screen | Line |
|---|---|---|---|
| 0:00 | Problem | Title | "AI scientists either write essays or hill-climb metrics. Neither does science." |
| 0:20 | The harness | Architecture slide | "Agent = model + harness. We built the harness. The model proposes; our code validates, runs, grades and remembers." |
| 0:45 | Brief | Research Lab | Enter the question. Mode = Investigate. Budget 8. Run. |
| 1:00 | Competing hypotheses | Lab | H1/H2/H3 appear, each with machine-checkable predictions. A guardrail rejects one vague hypothesis (show the "Blocked" chip). |
| 1:30 | Experiment 1 | Live Experiment | w_EE sweep. Traces stream. Persistence rises, then **runaway** at high w_EE. |
| 2:00 | **The moment** | Hypothesis Evolution | The evaluator marks H1 *contradicted (non-monotonic)*. The model revises it to **H1.1**. The "why next" card shows it chose an inhibition sweep **because H1.1 and H2 disagree there.** |
| 2:40 | Experiment 2 | Live | The inhibition sweep shifts the runaway boundary. H1.1 is supported. |
| 3:00 | Harness proof | Top bar | Switch env → SlopeRunner. Same loop, new science. Switch model → Scripted, which runs offline. |
| 3:30 | Reproducibility | Trace drawer | Replay → `identical: true`. "Every decision is auditable." |
| 3:45 | Close | — | "NEUROLOOP: give AI a laboratory, not a library. Next: SDK, MCP server, NeuroLoop-Bench." |

## Phase 5: Risk playbook (on stage)

| Failure | Response |
|---|---|
| Gemini slow or erroring | Toggle model → Scripted. Say "the harness is model-agnostic. Watch." It becomes a feature. |
| Network down | Load the golden-run trace in replay mode |
| Model doesn't produce a contradiction | Challenge mode targets the leading hypothesis. Worst case, inject H1 manually ("supervisor injects a hypothesis"). |
| UI crash | Backend-only run via `curl` + JSONL trace on screen (prepare the command) |

## Phase 6: After the buildathon (roadmap)
1. NeuroLoop-Bench + baselines (E1) → publish results and traces to Hugging Face (E10)
2. MCP server (E3) so Claude Code or Gemini CLI can drive experiments
3. Ax/BoTorch EIG planner (E2)
4. NeuroGym and neurolib adapters (E4, E5) → data-grounded env (E9)
5. `pip install neuroloop` SDK + docs site

## Git workflow
- `main` is protected by convention. Each person works on `p1/env`, `p2/harness` or `p3/ui` and merges at each sync point.
- The contract files (`schemas.py`, `types.ts`) change only at sync points, with all three agreeing.
- Run `graphify update .` after big merges so Claude Code's code graph stays current.
