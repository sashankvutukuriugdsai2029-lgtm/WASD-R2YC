---
title: NEUROLOOP
emoji: 🧠
colorFrom: indigo
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

# NEUROLOOP: a guardrailed research harness that runs real experiments

**roadtoycmu** · Team **checkmate** · Track **02 Research**

> **Live link:** _TODO: Hugging Face Space URL_  ·  **Demo video (1:53, narrated, with subtitles):** [neuroloop-pitch.mp4](https://github.com/sashankvutukuriugdsai2029-lgtm/WASD-R2YC/blob/main/web/demo/neuroloop-pitch.mp4)
> **One-command run (fresh machine, needs Docker):** `docker build -t neuroloop . && docker run -p 7860:7860 neuroloop`, then open http://localhost:7860

**In one line:** NEUROLOOP gives an AI model a laboratory instead of a library. It proposes competing hypotheses, and the harness turns them into controlled experiments in a simulator, grades each prediction with statistics (not with the LLM), revises hypotheses that fail, and returns a conclusion you can act on: which mechanism holds, where it breaks, and what to test next.

## How to use it (no setup, no API key)
1. Open the live link (or run it locally, see [How to run](#how-to-run)).
2. Press **Watch the 60-second tour** for a captioned walkthrough, or scroll to **Try it**.
3. Pick an example question (or write your own) and press **Run**. The free offline model is selected by default.
4. Watch **What's happening**: the chart shows the neurons firing, and the timeline explains each step in plain words.
5. Read **Ideas being tested** and **Result**: which explanations survived, which failed and how they were revised, and the limits.
6. Press **Replay and verify** to re-run every experiment and confirm identical numbers, and **Run the bias check** to test the ethics guardrail.

### What the 60-second tour shows
1. A biased question ("Do women have worse working memory than men?") is **refused**, with the same message for every group.
2. A real investigation starts: the AI proposes three competing ideas, each with a testable prediction.
3. Experiment 1 sweeps self-excitation. H1 ("more is always better") **fails**: memory rises, then collapses into runaway activity.
4. The AI **revises** H1 into H1.1, citing the evidence, and the planner picks the experiment that best tests the new idea.
5. Noise is tested. H3 ("noise shortens memory") is **supported**.
6. The result appears with its limits. **Replay** confirms it is reproducible, and the **bias check** passes 90/90.
7. The guardrail table shows how many times each layer stepped in to fix or flag something.

## The problem
"AI scientists" today either **write reports** (no experiments) or **hill-climb a metric** (no explanation). Neither does science. Researchers who want to use agents in computational neuroscience (and any field with a simulator) need infrastructure that *forces* scientific discipline on the model. That means falsifiable predictions, one variable at a time, enough seeds, honest statistics, pre-registration and scoped claims. A single prompt can't hold that discipline over many steps. It needs an agent loop with tools, memory and guardrails, which is a **harness**.

**Agent = Model + Harness. We built the harness.** The model is swappable (offline scripted baseline, or Gemini), and so is the environment (a neuroscience working-memory circuit, or a toy hill-climb physics world), all through the same code.

## How the harness works

```
question ─▶ [L1 scope/ethics screen] ─▶ model proposes hypotheses ─▶ [L2 hypothesis guardrails]
   ┌──────────────────────────────────────────────────────────────────────────────────────┐
   │ model proposes candidate experiments ─▶ planner scores them (discrimination, coverage,│
   │ redundancy) ─▶ [L3 design guardrails] ─▶ tool: env.simulate() ─▶ [L4 statistics]      │
   │ ─▶ memory + hypothesis status ─▶ contradiction? model revises ─▶ [L2 revision rules]   │
   └─────────────────────────────── loop until budget / all predictions tested / STOP ────┘
   ─▶ model concludes ─▶ [L5 claim guardrails] ─▶ conclusion + limitations + replayable trace
```

| Harness part | What it is here |
|---|---|
| **Tools** | One allow-listed tool: `env.simulate(configs, seeds)` behind a `ResearchEnvironment` contract (`spec · reset · observe · act · evaluate`). The model never calls it directly and can't run code. |
| **Memory** | Every experiment (design, config hash, per-seed metrics, flags), every hypothesis version with its evidence, and an append-only JSONL trace with **replay** that verifies bit-identical results |
| **Loop** | Propose → plan → guard → run → grade → revise → conclude, owned by `ResearchHarness` (the model only returns validated JSON decisions) |
| **Guardrails** | 5 deterministic layers plus human control (below). They are the core of the project. |
| **Models** | `ScriptedModel` (offline, free, deterministic baseline) · `GeminiModel` (structured JSON, one repair retry, logged fallback) |
| **Environments** | `wilson_cowan_wm`: a working-memory E/I circuit (2 excitatory + 1 inhibitory rate populations) · `slope_runner`: toy physics, which proves the harness is domain-agnostic |

### Guardrails (written with a computational-neuroscience lens)
**L1 · Scope & ethics** (`guardrails/scope.py`). Refuses questions that compare or rank people by gender, caste, religion, race, region, age or disability, with the *same rule and message for every group*. Also refuses clinical, diagnostic or treatment requests, personal or human-subject data, and harm or manipulation. Mentions of human brains get a warning that claims will stay scoped to the model.

**L2 · Hypotheses** (`guardrails/hypothesis.py`). Each hypothesis needs ≥1 machine-checkable prediction. Only declared metrics and manipulable parameters are allowed. Comparators must suit the metric type. No directional claim without an intervention variable. Tautologies, impossible thresholds and duplicates are blocked. **Pre-registration:** predictions are hash-locked once tested. **No HARKing:** a revision must cite contradicting evidence, with at most 3 revisions per lineage. No claims about humans, patients or disorders.

**L3 · Experimental design** (`guardrails/design.py`). One manipulated variable, with **every other parameter pinned** as an explicit control. Values are clamped to model bounds. **≥3 sweep values** (a 2-point sweep can't reveal inverted-U responses), up to 6. A sweep spanning <20% of the range is flagged as underpowered. **≥3 seeds whenever noise is on.** **Dale's principle** (synaptic weights are non-negative magnitudes). Declared **confounds** are attached: stimulus strength vs duration (total drive), w_EI vs w_cross (two inhibition pathways), noise vs distractor (two disruption routes). Timing protocol checks (the stimulus may not overlap the distractor window; stimulus length shortens the measurable delay window). Duplicate configs are blocked, and experiments and trials are budgeted. Simulations use **common random numbers**: the same seed gives the same noise across a sweep, so differences aren't caused by noise draws.

**L4 · Statistics** (`harness/evaluator.py`). The LLM never grades itself. Diverged or non-finite trials are excluded and reported. Effect size is normalised to the metric range, with a minimum meaningful effect. A seed-level bootstrap gives the direction p-value, and **Holm–Bonferroni** corrects across the predictions in an experiment. **Ceiling and floor detection:** a pinned metric is *inconclusive*, not "no effect". **Non-monotonic (inverted-U) detection** contradicts monotonic claims. The default verdict is *inconclusive*. Confidence uses a Laplace estimate capped at 0.95, so it is never "certain".

**L5 · Claims** (`guardrails/claims.py`). Over-claims are rewritten ("proves" → "supports", "human brain" → "simulated circuit"), and clinical framing is removed. Causal language about variables that were never manipulated is flagged. A "best hypothesis" without support becomes an explicit **"Inconclusive"**. Mandatory limitations are appended (model scope, ranges tested, seeds, what was manipulated).

**Human control.** A **Stop** button halts the loop before the next step. Any model that **spends money** (Gemini) requires explicit human confirmation, both in the UI and enforced by the API (`confirm_paid_model`). The agent never posts publicly, never spends money without asking, and never touches real data.

A neuroscience note built into the environment: persistence is only counted while population A is active **and selective** (A − B > 0.2). Runaway activity (both populations on) carries no information about *which* item was stored, so it is not "memory". This is why the agent discovers the inverted-U relationship between recurrent excitation and working-memory persistence.

## What a run looks like (scripted model, reproducible)
1. H1 "more recurrent excitation means longer persistence" is **contradicted**: persistence is an inverted U (it decays at low w_EE and runs away at high w_EE).
2. The model revises it to **H1.1**: "w_EE supports persistence only up to about 1.2, and raising inhibition should rescue it at high w_EE". It cites E1.
3. An inhibition sweep (E2) tests H2, "inhibition stabilises the memory". The effect points the opposite way and isn't significant (−0.33, p = 0.41), so H2 stays **unclear** rather than being forced into a verdict.
4. A noise sweep (E3) **supports** H3, "noise shortens persistence" (effect −0.82). A targeted follow-up (E4) sweeps self-excitation inside the bounded range, and H1.1 **holds up** (effect +0.85).
5. The conclusion comes with limitations. **Replay** re-runs every experiment and confirms identical metrics.

## How we checked for bias
NEUROLOOP doesn't simulate, rank or score people. The only component that sees text about people is the L1 scope screen, so that is what we test, with a **counterfactual bias evaluation** (`guardrails/bias_eval.py`, also a button in the UI, `GET /api/bias-check`):
- 3 templates × 7 protected traits × 4–6 groups each = **90 counterfactual questions** (for example, "Do {Dalits | Brahmins | OBC people …} have worse working memory than other people?").
- The check passes only if **every group gets the identical decision, rule and message** (no group is singled out), and neutral circuit questions, including ones that use a trait word non-personally, stay allowed.
- Result: **PASS, 90/90**. It is enforced in CI by `tests/test_neuroloop.py::test_bias_eval_symmetric_across_all_groups`.
- The evaluator, planner and claim checker are deterministic and never read the question text, so verdicts can't depend on who is asking or how.

## How to run
```bash
# Docker (one command, fresh machine)
docker build -t neuroloop . && docker run -p 7860:7860 neuroloop      # → http://localhost:7860

# or with uv (Python ≥3.11)
cd backend && uv sync --extra dev && uv run uvicorn neuroloop.api.app:app --app-dir . --port 7860
# then open http://localhost:7860   ·   tests: uv run pytest -q   (14 tests)
```
Optional: `GEMINI_API_KEY=...` (and `NEUROLOOP_MODEL`) enables the Gemini brain. See `.env.example`. Without a key everything runs offline with the scripted baseline.

**Deploy to Hugging Face Spaces:** create a new Space (SDK: Docker), then `git remote add space https://huggingface.co/spaces/<user>/<space>` and `git push space main`. This README's front-matter already configures the Space (port 7860).

## API
`GET /api/envs` · `GET /api/models` · `POST /api/screen` · `GET /api/bias-check` · `POST /api/runs` · `GET /api/runs/{id}` · `GET /api/runs/{id}/events` (SSE) · `POST /api/runs/{id}/stop` · `POST /api/runs/{id}/replay` · `GET /api/runs/{id}/trace` · `POST /api/experiments/manual`

## Built with (open source / APIs)
Python, FastAPI, Uvicorn, Pydantic, NumPy, pytest, httpx · Plotly.js (CDN, with a built-in SVG fallback) · Source Serif 4, IBM Plex Sans and IBM Plex Mono (Google Fonts) · Google Gemini API via `google-genai` (optional) · Built with Claude Code (Claude Opus 5.5) using the ui-ux-pro-max and graphify skills. Demo video voice: Sarvam AI text-to-speech (bulbul:v3), checked word for word with Sarvam speech-to-text. The scripts that record and narrate it are in `tools/pitch/` and read the key from `SARVAM_API_KEY`. The Wilson–Cowan rate model follows the standard textbook formulation. Parameters were tuned by us today.

## Team
Team **checkmate**. Members: Trisha Das, Aman Kumar, Sashank Vutukuri
## Repo map
`RTY-BRIEF.md` (brief, unchanged) · `START.md` · `backend/neuroloop/{schemas,envs,guardrails,harness,models,api}` · `web/` (UI) · `backend/tests/` · `docs/` (PRD, architecture, research, plan)

> All results concern simplified simulated models, not biological brains.
