# NEUROLOOP — Product Requirements Document

| | |
|---|---|
| **Product** | NEUROLOOP: a model-agnostic harness for autonomous scientific experiments |
| **Version** | PRD v1.0 (pre-build) |
| **Date** | 2026-12-02 |
| **Context** | Buildathon with a four-hour build window and a team of 3 |
| **Status** | Draft for team sign-off. Build starts only after sign-off. |
| **Related** | [00-SOURCE-IDEA](00-SOURCE-IDEA.md) · [ARCHITECTURE](ARCHITECTURE.md) · [BUILD_PLAN](BUILD_PLAN.md) · [DESIGN_SYSTEM](DESIGN_SYSTEM.md) · [RESEARCH](RESEARCH.md) · [KNOWLEDGEBASE](KNOWLEDGEBASE.md) · [META_PROMPT](META_PROMPT.md) |

---

## 1. One-liner

**NEUROLOOP is the runtime that turns any LLM into a disciplined experimentalist.** It owns the loop: hypothesis → prediction → controlled experiment → evaluation → revision. It is a harness, so it works with any reasoning model and any scientific environment that implements a four-method contract. Our first environment is a recurrent neural circuit that holds a working memory.

> **AI Agent = Model + Harness.** We ship the harness.

## 2. Problem

LLM "AI scientists" mostly fall into two failure modes:

1. **Talkers.** They search papers and write reports, but never touch an experiment.
2. **Hill-climbers.** They tweak parameters and keep whatever scores higher (the autoresearch pattern). They optimise a metric, but never state **why**, never make falsifiable predictions, and drift into local refinements.

What is missing is **infrastructure** that forces scientific discipline on any model:

- explicit, versioned hypotheses with falsifiable predictions
- experiments chosen to **discriminate** between competing explanations
- deterministic evaluation of prediction vs observation, without the LLM grading itself
- memory that stops repeated or redundant experiments
- a full, replayable audit trail: model, params, seed, hypothesis version

Researchers building autonomous agents rebuild this scaffolding for every project. Most AI-scientist demos don't expose it at all.

## 3. Product principles (what makes this a harness)

| # | Principle | Implication |
|---|---|---|
| P1 | **The harness owns the loop** | The LLM proposes. Deterministic code validates, executes, evaluates and records. |
| P2 | **Model-agnostic** | `ModelAdapter` interface. Gemini, Claude and a `ScriptedModel` (offline, deterministic) all plug in. |
| P3 | **Environment-agnostic** | `ResearchEnvironment` contract: `spec · reset · observe · act · evaluate`. |
| P4 | **Falsifiability first** | No hypothesis is accepted without ≥1 machine-checkable prediction. |
| P5 | **Discriminate, don't maximise** | The planner prefers the experiment where hypotheses disagree most. |
| P6 | **Everything is reproducible** | Seeded runs, content-hashed configs, an append-only trace, and replay. |
| P7 | **Guardrails are code** | Parameter bounds, budgets, dedup and action allow-lists, enforced before execution. |

## 4. Target users & personas

| Persona | Need | What NEUROLOOP gives them |
|---|---|---|
| **Agent builder** (primary for the buildathon judges) | A reusable runtime for experimental agents | SDK, env contract, model adapters, traces, an eval harness |
| **Computational neuroscientist** | Explore circuit parameter regimes systematically and get hypotheses with evidence | A virtual lab, hypothesis lineage, and reproducible experiment logs |
| **Research supervisor / PI** (the in-app user role) | Steer an agent without micromanaging it | Sets the question, mode and budget. Can approve, veto or inject a hypothesis. |
| **AI-safety / eval researcher** | Measure *scientific judgement*, not just task success | Ground-truth environments plus harness metrics (§10) |

## 5. Jobs to be done

1. *When I have a research question and a simulator,* I want an agent to run disciplined experiments, *so I get conclusions backed by evidence instead of plausible prose.*
2. *When the agent changes its mind,* I want to see exactly which observation forced the change.
3. *When I swap the model or the environment,* I want the infrastructure to keep working unchanged.
4. *When I present results,* I want to replay any run exactly.

## 6. Scope

### 6.1 MVP (four-hour build), must have

| ID | Requirement | Acceptance criteria |
|---|---|---|
| **M1** | `ResearchEnvironment` contract | Abstract base with `spec()`, `reset(config, seed)`, `observe()`, `act(action)`, `evaluate(prediction, result)`. Typed with Pydantic. |
| **M2** | Neuroscience adapter: `WilsonCowanWM` | 2 excitatory populations + 1 inhibitory, Euler–Maruyama integration, seeded. Has the 6 parameters from the source idea plus `distractor_strength` (ARCHITECTURE §5.2). Returns time series and metrics (`persistence_ms`, `final_state`, `selectivity`, `peak_rate`, `runaway`). A 1 s simulation finishes in < 200 ms. |
| **M3** | `ModelAdapter` + Gemini adapter + `ScriptedModel` | Structured JSON decisions validated by Pydantic. On parse failure: one retry with the error message, then a scripted fallback. The demo can run fully offline. |
| **M4** | Hypothesis manager | Create and revise (`H1 → H1.1`), with lineage, predictions, status, evidence links and revision reason. |
| **M5** | Tool router + guardrails | Allow-listed actions only. Params clamped or rejected against `spec()` bounds. Experiment budget. Config-hash dedup. |
| **M6** | Evaluator | Deterministic prediction check (direction, threshold or categorical), with multi-seed effect size. Verdict: `supported` / `contradicted` / `inconclusive`. |
| **M7** | Iteration controller | Loop until budget is exhausted, a hypothesis meets its stopping criteria, or the user stops it. The verdict is fed back to the model. |
| **M8** | Persistent trace + memory | SQLite (runs, hypotheses, experiments, events) plus a JSONL trace. Every event carries `run_id`, `step`, `model_id`, `seed` and `config_hash`. |
| **M9** | FastAPI + SSE | Start a run, stream events live, fetch hypotheses, experiments and trace. |
| **M10** | UI: 3 screens, one workflow | Research Lab · Live Experiment · Hypothesis Evolution (see DESIGN_SYSTEM). |
| **M11** | **Replaceability proof** | A second toy environment (`SlopeRunner`, a 1-D hill-climb physics toy) runs through the **same** harness with only a config switch. |

### 6.2 Should have (if time allows inside the 4 h)

| ID | Requirement |
|---|---|
| S1 | Discrimination-scored planner: score candidate experiments by how much the active hypotheses' predictions disagree (EIG-lite). |
| S2 | Agent modes: **Explore** (map the regime), **Investigate** (test one hypothesis), **Challenge** (try to falsify the leading hypothesis). |
| S3 | Human-in-the-loop: approve or veto the next experiment, or inject a hypothesis. |
| S4 | Replay a run from its trace and get identical metrics. |
| S5 | Swap the model live (Gemini ↔ Scripted ↔ Claude) from the UI. |

### 6.3 Later (post-buildathon roadmap)

- **NeuroLoop-Bench:** ground-truth scoring of agents (see §10), with random and grid baselines.
- Bayesian optimisation and true expected information gain (Ax/BoTorch) for experiment selection.
- More environments: NeuroGym cognitive tasks, neurolib whole-brain models, Brian2 spiking circuits, Monod fermentation, ecology Lotka–Volterra.
- Data-grounded environments that fit to real recordings (DANDI / Allen / IBL).
- MCP server exposing the harness, so any MCP client (Claude Code, Gemini CLI) can drive experiments.
- Python SDK on PyPI (`neuroloop`), plus a hosted multi-tenant runner.
- Literature grounding: retrieve priors from papers and attach citations to hypotheses.

### 6.4 Explicit non-goals

A neuroscience chatbot · paper summariser · visualisation-only dashboard · hardcoded experiment script · multi-agent debate theatre · LLM-generated or executed simulation code · claims about the human brain (all conclusions apply **only to the simulated model**).

## 7. Core user flow (demo path)

1. **Supervisor** opens the Research Lab, picks env = `WilsonCowanWM`, model = Gemini, mode = Investigate, budget = 8 experiments, and enters the research question.
2. **Harness** asks the model for competing hypotheses. Guardrails reject any hypothesis without a checkable prediction. H1, H2 and H3 appear.
3. **Planner** asks the model for candidate experiments, scores them for discrimination and dedup, and picks one (for example, sweep `w_EE ∈ {1.0, 1.3, 1.6, 1.9}` with everything else fixed, 3 seeds).
4. **Router** validates against `spec()` and runs it. The **Live Experiment** screen streams E_A, E_B and I traces with stimulus shading.
5. **Evaluator** computes the effect and compares it with H1's prediction. Result: *decayed at low w_EE, persistent in the middle, then runaway activation of population B at the high end (w_EE ≈ 2.5 with default inhibition)*. This is a partial contradiction.
6. **Controller** feeds back the verdict. The model revises **H1 → H1.1** ("supports persistence within a stable range; inhibition bounds it") and proposes a discriminating follow-up: vary inhibition with w_EE fixed.
7. The **Hypothesis Evolution** screen shows the lineage graph, prediction-vs-observed cards and the reason for revision.
8. **Replaceability moment:** switch the env to `SlopeRunner`. The same harness runs, with hypotheses about slope and torque.
9. **Trace drawer:** every decision, prompt hash, seed and config. Click **Replay** for identical numbers.

## 8. Functional requirements (detail)

### 8.1 Hypothesis object
`id, version, parent_id, statement, mechanism_vars[], predictions[], assumptions[], falsification_conditions[], status ∈ {proposed, testing, supported, contradicted, revised, rejected}, confidence ∈ [0,1], evidence[{experiment_id, verdict, effect}], revision_reason, created_by (model_id | human)`.

### 8.2 Prediction object (machine-checkable)
`metric, intervention_var, comparator ∈ {increases, decreases, no_change, gt, lt, equals_category}, threshold?, condition{var: value}, min_effect`. The evaluator **only** grades predictions in this schema. Free-text predictions are rejected.

### 8.3 Experiment object
`id, hypothesis_ids[], intervention{var, values[]}, controls{var: value}, seeds[], config_hash, status, results[{value, seed, metrics}], cost`.

### 8.4 Agent decision (model → harness)
A union type: `ProposeHypotheses | ReviseHypothesis | DesignExperiment | Conclude`. Each includes a short `rationale`. Invalid JSON gets one repair retry with the validation error. After that, the run falls back to `ScriptedModel` and logs the fallback.

### 8.5 Guardrails
Bounds from `spec()`. Max values per sweep (≤ 6). Max seeds (≤ 5). Run budget (experiments and wall-clock). Dedup by `config_hash`. Action allow-list. Max revisions per hypothesis (≤ 3) to stop flip-flopping. A user STOP is always honoured.

### 8.6 Stopping policy
Stop when the budget is exhausted, **or** a hypothesis is `supported` across ≥ 2 independent interventions and survived ≥ 1 Challenge, **or** 3 consecutive inconclusive results.

## 9. Non-functional requirements

| Area | Requirement |
|---|---|
| Latency | Simulation < 200 ms per seed. Full loop step (LLM + sim + eval) < 8 s with Gemini Flash. UI streams within 300 ms of an event. |
| Reliability | The demo runs offline with `ScriptedModel`. A recorded "golden run" can be replayed if the network fails. |
| Reproducibility | Same seed + config → bit-identical metrics. The trace includes package versions. |
| Security | No `eval`/`exec` of model output. API keys only in `.env`, never sent to the client. CORS locked to the dev origin. |
| Accessibility | WCAG AA contrast. Keyboard-navigable. Series distinguished by line style as well as colour. Respects `prefers-reduced-motion`. |
| Portability | Runs on Windows, macOS and Linux. Python ≥ 3.11 with `uv`. Node ≥ 20. |
| Honesty | The UI labels everything **"Simulated model, not biological evidence."** |

## 10. Success metrics

**Buildathon (judging):**
- Live demo shows ≥ 1 hypothesis revision caused by a contradicted prediction, followed by a discriminating follow-up experiment.
- The environment swap works live with zero harness code changes.
- Replay reproduces identical metrics.

**Harness quality (NeuroLoop-Bench, measurable because the simulator's ground truth is known):**

| Metric | Definition |
|---|---|
| Ground-truth recovery | Did the final supported hypothesis match the known mechanism (for example, "persistence requires w_EE above the bistability threshold, bounded by inhibition")? |
| Experiments-to-insight | Number of experiments until the correct hypothesis is supported |
| Redundancy rate | Share of experiments that added no discriminating information |
| Revision quality | Share of contradictions that led to a revision (vs. ignored or rationalised away) |
| Calibration | Brier score of hypothesis confidence vs. ground truth |
| Baseline lift | All of the above vs. random search and grid search under the same budget |

## 11. Risks & mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| Simulator produces no interesting regimes | Med | Pre-tune default params so bistability exists (BUILD_PLAN T-0 prep). Unit-test the four final states. |
| LLM returns malformed JSON | Med | Pydantic schema plus one repair retry, then fall back to `ScriptedModel` |
| Gemini latency or quota on stage | Med | Flash-tier model, cached golden run, offline scripted mode |
| Scope creep into a "neuro app" | High | The PRD non-goals. Every PR answers: *"Does this improve the harness?"* |
| Integration crunch at 3:15 | High | Contract-first: shared `schemas.py` and TS types at 0:30, mock SSE stream for the frontend |
| Over-claiming science | Med | Model-scoped conclusions plus a UI disclaimer |
| Model name / SDK drift | Med | Model id comes from env var `NEUROLOOP_MODEL`. Verify current Gemini model names via context7 / docs on build day. |

## 12. Open questions (decide before build)

1. Final brain for the demo: Gemini Flash (as proposed) or Claude? We recommend Gemini as primary to match the pitch, with Claude as the swap demo.
2. Is the second environment (`SlopeRunner`) mandatory for the demo? **Recommended yes.** It is the single strongest harness proof.
3. Hosting: local laptop only, or also deploy to a Hugging Face Space or Render?
4. Is SSE enough, or do we need WebSocket for approve/veto? SSE + POST is enough.

## 13. Glossary

- **Harness:** the runtime around a model (loop, tools, state, memory, guardrails, evaluation, tracing).
- **Environment adapter:** an implementation of the `ResearchEnvironment` contract.
- **Persistence:** time that population A stays above threshold after the stimulus ends.
- **Discriminating experiment:** an experiment where active hypotheses predict different outcomes.
