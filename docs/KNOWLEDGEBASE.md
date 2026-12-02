# NEUROLOOP — Knowledgebase (GitHub · Hugging Face · Kaggle)

> A curated list of resources that feed **ideas, components and enhancements** into the harness. Each entry says *how we'd use it*.
> ✅ = well-known / verified · 🔎 = found via search, verify before depending on it.
> Tip: once code exists, `/graphify add <url>` pulls a paper or repo into the project knowledge graph (see [SKILLS.md](SKILLS.md)).

## 1. GitHub

### 1.1 Harness and agent infrastructure
| Repo | Use in NEUROLOOP | When |
|---|---|---|
| ✅ `karpathy/autoresearch` | Reference for budgeted loops, the keep/revert ledger and a human steering brief (`program.md`). It is also our **foil** in the pitch. | Pitch / design |
| ✅ `SakanaAI/AI-Scientist-v2` | Reference for the experiment-manager role and tree search over attempts (→ lineage graph) | Design |
| ✅ `Farama-Foundation/Gymnasium` | API idiom for our env contract. Possible `gymnasium.Env` wrapper so RL baselines can run on our envs. | Post-MVP |
| ✅ `facebookresearch/MLGym` | Gym-style research-agent tasks. A candidate adapter target. | Post-MVP |
| ✅ `allenai/discoveryworld` | Discovery tasks plus scoring rubrics. A NeuroLoop-Bench design reference. | Bench |
| ✅ `pydantic/pydantic` (+ `pydantic-ai`) | Contracts and structured LLM output. pydantic-ai is an alternative model-agnostic adapter layer. | MVP |
| ✅ `googleapis/python-genai` | Gemini SDK (structured output via JSON schema) | MVP |
| ✅ `anthropics/anthropic-sdk-python` | Claude adapter (swap demo) | MVP (S5) |
| ✅ `UKGovernmentBEIS/inspect_ai` | Eval framework with trace logs, for running NeuroLoop-Bench at scale | Bench |
| ✅ `langfuse/langfuse` / `Arize-ai/phoenix` | Trace-UI inspiration. Optional OpenTelemetry export of our events. | Post-MVP |
| ✅ `facebook/Ax` + `pytorch/botorch` | Bayesian optimisation and expected information gain for the planner (replaces EIG-lite) | Post-MVP |
| ✅ `optuna/optuna` | Simpler sampler-based planner baseline | Bench baseline |
| 🔎 `raktim-mondol/co-scientist` | Hypothesis generation, ranking and tournament ideas | Design |
| 🔎 `hysohail/agentic-experiment-designer` | Multi-provider hypothesis → experiment loop (README is marketing-heavy, so check the code) | Reference |

### 1.2 Neuroscience simulation (environment adapters)
| Repo | Use | When |
|---|---|---|
| ✅ `neurolib-dev/neurolib` | Python neural-mass models (Wilson–Cowan, ALN, …) with exploration and evolution utilities. Use to **cross-check our WC implementation** and as adapter #3 (whole-brain). | Prep + post-MVP |
| ✅ `neurogym/neurogym` | Gymnasium cognitive tasks (delayed match, working memory). Adapter: the agent hypothesises about *which RNN properties solve a task*. | Post-MVP |
| ✅ `brian-team/brian2` | Spiking-network adapter (the source thread's "future option") | Post-MVP |
| ✅ `NeuromatchAcademy/course-content` | W2D4 Wilson–Cowan tutorial code. Fastest way to sanity-check equations and parameter regimes. | **Prep (T-0)** |
| ✅ `the-virtual-brain/tvb-root` | Large-scale brain simulator, a long-term adapter | Later |
| ✅ `nest/nest-simulator` | Large spiking networks | Later |
| 🔎 `ulisespereira/chaos-forgetting-palimpsest` | Attractor-network working-memory code (forgetting/chaos). Ideas for a "capacity & forgetting" experiment family. | Later |
| 🔎 `maneesh51/PDNE-WilsonCowanNeuron` | Python Wilson–Cowan neuron code (reservoir focus) | Reference |

### 1.3 Frontend and visualisation
| Repo | Use |
|---|---|
| ✅ `plotly/react-plotly.js` | Activity traces (scattergl), stimulus shading |
| ✅ `xyflow/xyflow` (React Flow) | Hypothesis lineage graph and circuit diagram (if time allows) |
| ✅ `TanStack/query`, `pmndrs/zustand` | Server state and the SSE store |
| ✅ `shadcn-ui/ui` + Tailwind | Fast accessible components (match ui-ux-pro-max tokens) |
| ✅ `lucide-icons/lucide` | SVG icons (ui-ux-pro-max rule: no emoji icons) |

## 2. Hugging Face

| Resource | Use | When |
|---|---|---|
| ✅ **HF Spaces** (Docker or Gradio SDK) | Free public hosting of the demo: FastAPI backend + static frontend in one Docker Space | Post-build deploy |
| ✅ **`smolagents`** (huggingface) | Contrast: code-executing agents. We deliberately **don't** let the LLM run code. Good pitch contrast and tool-schema reference. | Design |
| ✅ **Papers page** ([AI Scientist-v2](https://huggingface.co/papers/2504.08066)) | Track related work. `/graphify add` papers into the knowledge graph. | Ongoing |
| ✅ Open-weight LLMs via **Inference Providers** (Qwen, Llama, Gemma) | Adapter #4: an **open-weight model** for the model-swap demo and for cheap bench sweeps | Post-MVP |
| 🔎 **OmniMouse two-photon calcium dataset** (Willeke et al., ICLR 2026) | Future *data-grounded* environment: fit circuit params to real recordings, then the agent hypothesises about the fitted model | Later |
| 🔎 **`MarksonChen/flare`** (mirror of 12 public neuro datasets incl. DANDI Neuropixels sets) | One-stop access for data-grounded envs | Later |
| 🔎 **Homogenized C. elegans neural activity + connectome** | A tiny, complete nervous system: an excellent second neuroscience env (connectome-constrained dynamics) | Later |
| **Publish our own:** `neuroloop-traces` dataset | Release golden-run traces plus NeuroLoop-Bench results as an HF dataset. Credibility, and "scientific judgement" training data. | Post-buildathon |

> The `huggingface-skills` plugin is enabled in this repo (see SKILLS.md). Use it for Spaces deployment and dataset publishing.

## 3. Kaggle

Kaggle is mostly **static datasets and competitions**. It is useful for data-grounded future envs and for showing the harness generalises. It is not core to the 4-hour MVP.

| Resource | Use |
|---|---|
| ✅ *Predict seizures in long-term human intracranial EEG* (2016, 630+ teams) | Example of a domain where a hypothesis harness could drive feature/mechanism experiments on a surrogate model |
| ✅ EEG / BCI datasets (motor imagery, grasp-and-lift) | Data-grounded env: "which band-power features predict X?" with a deterministic evaluator |
| 🔎 *EEG Foundation Challenge* (NeurIPS 2025, 3,000+ subjects, 128-ch) — [eeg2025.github.io](https://eeg2025.github.io/data) | Large-scale target for a future "analysis environment" |
| 🔎 ENS ChallengeData: rat hippocampal spike-state classification | Spike-data env idea |
| **Kaggle Notebooks (free GPU/CPU)** | Run NeuroLoop-Bench sweeps (many seeds × models) cheaply. Publish a public notebook as an adoption channel. |

## 4. Other data portals (high-value, not on the three sites)
✅ **DANDI Archive** (NWB neurophysiology) · ✅ **Allen Brain Observatory** (AllenSDK) · ✅ **International Brain Laboratory** brain-wide map · ✅ **OpenNeuro** (fMRI/EEG). These are the backbone for data-grounded environments after the buildathon.

## 5. Enhancement backlog (derived from the knowledgebase)

| # | Enhancement | Source of idea | Value | Effort |
|---|---|---|---|---|
| E1 | **NeuroLoop-Bench**: ground-truth scoring vs random/grid/Optuna baselines | PhysGym, DiscoveryWorld, SciResearch-Eval | ★★★ | M |
| E2 | Ax/BoTorch expected-information-gain planner | Ax/BoTorch | ★★★ | M |
| E3 | MCP server: `list_envs`, `start_run`, `propose`, `run_experiment`, `get_trace` | MCP ecosystem | ★★★ | S |
| E4 | NeuroGym adapter (cognitive tasks) | NeuroGym | ★★ | M |
| E5 | neurolib adapter (whole-brain WC/ALN) | neurolib | ★★ | M |
| E6 | Literature priors: attach citations to hypotheses via paper search | co-scientist, FutureHouse | ★★ | M |
| E7 | OpenTelemetry export of the trace → Langfuse/Phoenix | Langfuse/Phoenix | ★ | S |
| E8 | Gymnasium wrapper so RL agents can be compared on the same envs | Gymnasium | ★ | S |
| E9 | Data-grounded env from DANDI/OmniMouse (fit → hypothesise) | HF / DANDI | ★★★ | L |
| E10 | Open-weight model adapter + HF dataset of traces | HF | ★★ | S |
| E11 | "Research brief" file (`brief.md`) as a human steering surface | autoresearch `program.md` | ★★ | S |
| E12 | Distractor stimulus to population B (robustness experiments) | WM literature | ★★ | S |
