# NEUROLOOP — Research: Landscape, Inspiration & Positioning

> Method: web research on 2026-12-02 across GitHub, arXiv, Hugging Face, Kaggle and product sites.
> **Confidence tags:** ✅ well-known / verified project · 🔎 found via search, title and snippet only (verify before citing on stage).

## 1. TL;DR

- "AI scientist" systems are crowded. **Harnesses for *experimental* scientific agents with versioned, falsifiable hypotheses are not.** Most systems either write papers (Sakana AI Scientist, Agent Laboratory) or hill-climb a metric (Karpathy's autoresearch).
- Environments for evaluating discovery agents exist (DiscoveryWorld, ScienceWorld, MLGym, PhysGym), but they are **benchmarks, not reusable runtimes** you can plug a new simulator into.
- Recent papers (2026) independently call out the exact gap we target: auditable hypothesis evolution, and loops that "don't drift". That **validates the thesis.** We should cite them as motivation, not claim to be first.
- Our wedge is a **reusable harness** that combines: (1) an environment contract, (2) model adapters, (3) machine-checkable predictions, (4) discrimination-driven planning, (5) replayable traces, and (6) ground-truth benchmarking on simulators.

## 2. Competitive / adjacent landscape

| System | What it is | Loop type | Env-agnostic? | Hypothesis versioning? | What we borrow | Where we differ |
|---|---|---|---|---|---|---|
| ✅ **Karpathy `autoresearch`** ([github](https://github.com/karpathy/autoresearch)) | An agent edits a training file and keeps a commit only if `val_bpb` improves. Fixed 5-min budget. `results.tsv` log. Human steers via `program.md`. | Greedy hill-climb on one metric | No (LLM training only) | No | Fixed budgets, the keep/revert ledger, `program.md` as the human steering surface (→ our *research brief*) | We test **explanations**, not just metrics, and choose experiments to **discriminate** |
| ✅ **Sakana AI Scientist-v2** ([github](https://github.com/sakanaai/ai-scientist-v2), [paper](https://arxiv.org/abs/2504.08066)) | End-to-end ML research to a written paper. Agentic tree search run by an experiment-manager agent. | Tree search over code experiments | ML only | Implicit | Experiment-manager role, tree of attempts → our lineage graph | No LLM-written code. Our product is the reusable harness, not the paper. |
| ✅ **Agent Laboratory** | Specialised LLM agents across the research lifecycle | Pipeline | No | No | Role decomposition | We avoid multi-agent "debate theatre" (an explicit non-goal) |
| ✅ **Google AI co-scientist** (and 🔎 open re-implementations such as [raktim-mondol/co-scientist](https://github.com/raktim-mondol/co-scientist)) | Generate → rank (tournament) → evolve hypotheses → protocol | Hypothesis tournament, no experiments executed | N/A | Yes (evolution) | Hypothesis evolution and ranking ideas | **We execute experiments** in an environment and grade predictions deterministically |
| ✅ **FutureHouse (Robin, Kosmos-style systems)** | Autonomous discovery agents for biology, literature + data analysis | Literature/data loops | No | Partial | World-model / persistent-state idea | Ours is a runtime that others build on |
| ✅ **DiscoveryWorld** ([arXiv 2406.06769](https://arxiv.org/abs/2406.06769), NeurIPS 2024) | Text-based virtual world for full discovery cycles (Allen AI et al.) | Benchmark | Its own world | N/A | Task design, difficulty tiers, scoring of discovery, not just success | We are a harness that could *drive* such worlds via an adapter |
| ✅ **ScienceWorld** | Elementary-science text environment | Benchmark | — | — | — | — |
| ✅ **MLGym / MLGym-Bench** (Meta, [arXiv 2502.14499](https://arxiv.org/abs/2502.14499)) | Gymnasium-style framework for AI-research agents | Gym loop | Gym-style | No | **Gymnasium-style interface** → our `reset/observe/act/evaluate` | Ours adds a hypothesis layer and evaluation of *predictions* |
| ✅ **PhysGym** ([arXiv 2507.15550](https://arxiv.org/abs/2507.15550)) | Interactive physics discovery with controlled priors | Benchmark | Physics | — | **Controlled priors / ground truth**, which inspired NeuroLoop-Bench | — |
| 🔎 *Toward Auditable AI Scientists: A Hypothesis Evolution Protocol for LLM Agents* ([arXiv 2607.09195](https://arxiv.org/pdf/2607.09195)) | A protocol for auditable hypothesis evolution | — | — | Yes | Strong external validation of our core thesis. Read before the pitch. | — |
| 🔎 *An AI Scientist that Doesn't Drift* ([arXiv 2608.07542](https://arxiv.org/pdf/2608.07542)) | Argues tight keep-if-better loops converge on local refinements. Keeps structured records of unresolved hypotheses. | — | — | Yes | The "drift" critique of autoresearch-style loops is our pitch's problem statement | — |
| 🔎 *SciResearch-Eval* ([arXiv 2611.21541](https://arxiv.org/pdf/2611.21541)) | Evaluating scientific judgement in experimental agents | Eval | — | — | Metric ideas for NeuroLoop-Bench | — |
| ✅ **Claude Agent SDK / "agent harness" concept** ([Cloudflare](https://developers.cloudflare.com/agents/concepts/harness/), [DataCamp](https://www.datacamp.com/blog/agent-harness)) | Industry framing: *agent = model + harness* (tools, memory, state, guardrails, observability) | — | — | — | Vocabulary for the pitch. Hooks/permissions → our guardrails. | We specialise the harness for **experimental science** |
| ✅ **NeuroGym** ([github](https://github.com/neurogym/neurogym)) | Gymnasium-based collection of neuroscience tasks (many with working-memory delays) | RL tasks | Gym | — | A future **adapter #3** (cognitive-task environments) | — |
| ✅ **neurolib** (neurolib-dev) | Python whole-brain / neural-mass models (incl. Wilson–Cowan) with exploration + evolutionary search | Param search | — | — | Reference Wilson–Cowan implementation, and a future adapter | Adds hypothesis reasoning on top of param search |

## 3. UX and product inspiration (patterns we take, not designs we copy)

| Source | Pattern | Where it lands in NEUROLOOP |
|---|---|---|
| **Weights & Biases / MLflow** | Runs table with config columns, parallel-coordinates over params | Experiment history table, plus a "config diff" between experiments |
| **Langfuse / LangSmith / Arize Phoenix** | Nested trace tree: each LLM call with inputs, outputs, latency, cost | **Trace drawer**: every harness event, prompt hash, validation errors, fallbacks |
| **Git graph / GitHub network view** | Branching lineage with labelled commits | **Hypothesis lineage graph** (H1 → H1.1 → H1.2) with an evidence id on each edge |
| **Elicit / Consensus** | Claim cards with supporting and contradicting evidence counts | **Hypothesis cards** with ✓ / ✗ / ? evidence chips |
| **Neuromatch Academy W2D4 (Wilson–Cowan) interactive widgets** | Slider → live phase/trace plot | **Param panel + live activity chart** for manual exploration |
| **TensorBoard / Grafana** | Time series with annotations and shaded regions | Stimulus window shading, threshold line, state annotations |
| **Linear / GitHub Actions run view** | Step list with status icons and streaming logs | **Agent activity log**: Plan → Validate → Run → Evaluate → Revise |
| **autoresearch `program.md`** | Human writes a plain-language research brief | **Research Brief** box: question, mode, budget, constraints |

## 4. Scientific grounding (for credibility on stage)

- **Wilson–Cowan (1972)** rate models of interacting E/I populations are the standard teaching model (✅ Neuromatch Academy Computational Neuroscience, W2D4 "Dynamical Systems" tutorials).
- **Persistent activity / attractor models of working memory:** ✅ Compte et al. 2000 and Wang 2001 (*Trends Neurosci.*, "Synaptic reverberation underlying mnemonic persistent activity") describe the recurrent-excitation and inhibition-balance mechanism. The 🔎 [Neuroblox working-memory tutorial](https://neuroblox.github.io/NeurobloxDocsHost/dev/tutorials/working_memory) shows exactly our setup: a bistable Wilson–Cowan population with strong recurrent excitation, two competing populations with mutual inhibition, and pulse loading.
- **Noise-induced transitions:** noise near the bistability boundary causes spontaneous state loss or switching. This is textbook dynamical-systems behaviour and makes H3 testable.
- **Honest framing:** conclusions are about *the model*. Say this out loud in the demo, because it reads as rigour, not weakness.

## 5. Positioning

**Category:** Infrastructure for autonomous experimental agents ("Gymnasium + LangSmith for AI scientists").

**Against autoresearch:** "They hill-climb a metric. We test explanations."
**Against AI Scientist / co-scientist:** "They write papers or rank ideas. We run controlled experiments and grade predictions with code, not with the LLM."
**Against DiscoveryWorld / MLGym:** "They are benchmarks. We are the runtime: bring your own simulator and your own model."

**Defensibility (from the source thread, reinforced by the research):**
1. Hypothesis-aware experiment selection (discrimination over reward)
2. Causal intervention tracking (one variable changed per experiment, controls recorded)
3. Reproducible research state (seed, config hash, prompt hash, model id, env version)
4. **New from this research:** ground-truth benchmarking (NeuroLoop-Bench) that scores *scientific judgement*, which the 2026 eval papers say is missing

## 6. Pitch narrative (90 seconds)

1. *Problem:* "AI scientists today either write essays or hill-climb metrics. Neither does science."
2. *Insight:* "Science is a loop: hypothesis → falsifiable prediction → controlled experiment → revision. That loop is infrastructure. It's a harness."
3. *Demo:* the H1 → H1.1 revision moment, then the discriminating follow-up experiment.
4. *Proof it's a harness:* swap the environment live (SlopeRunner) and swap the model (Gemini → Scripted/Claude).
5. *Moat:* replayable traces plus ground-truth scoring of scientific judgement.
6. *Ask / next:* SDK and MCP server, more environments (NeuroGym, neurolib, Brian2), data-grounded envs.

## 7. Sources

- Karpathy autoresearch: https://github.com/karpathy/autoresearch · guides: https://www.datacamp.com/tutorial/guide-to-autoresearch, https://www.freecodecamp.org/news/build-an-ai-agent-that-runs-its-own-llm-experiments-with-autoresearch/
- Sakana AI Scientist-v2: https://github.com/sakanaai/ai-scientist-v2 · https://arxiv.org/abs/2504.08066
- DiscoveryWorld: https://arxiv.org/abs/2406.06769
- MLGym: https://arxiv.org/abs/2502.14499 · PhysGym: https://arxiv.org/abs/2507.15550
- 🔎 Hypothesis Evolution Protocol: https://arxiv.org/pdf/2607.09195 · 🔎 AI Scientist that Doesn't Drift: https://arxiv.org/pdf/2608.07542 · 🔎 SciResearch-Eval: https://arxiv.org/pdf/2611.21541 · 🔎 Recursive Self-Improvement survey: https://arxiv.org/pdf/2607.07663
- 🔎 co-scientist re-implementation: https://github.com/raktim-mondol/co-scientist · 🔎 agentic-experiment-designer: https://github.com/hysohail/agentic-experiment-designer
- Agent harness concept: https://developers.cloudflare.com/agents/concepts/harness/ · https://www.datacamp.com/blog/agent-harness · https://ai-sdk.dev/docs/ai-sdk-harnesses/overview
- NeuroGym: https://github.com/neurogym/neurogym
- Neuroblox working-memory tutorial: https://neuroblox.github.io/NeurobloxDocsHost/dev/tutorials/working_memory
- Gemini structured output: https://ai.google.dev/gemini-api/docs/structured-output · https://blog.google/technology/developers/gemini-api-structured-outputs/
