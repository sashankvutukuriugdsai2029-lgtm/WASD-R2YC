# 00 — Source Idea (from the team's ChatGPT ideation thread)

> Source: the team's shared ChatGPT conversation "Research Harness Ideas" (link kept by the team).
> This file condenses that thread and lists the decisions it **locked**. Everything else in `/docs` is built on it.

## How the idea evolved

| Step | Team input | Outcome |
|---|---|---|
| 1 | "harness for game like hill climbing or smtg" | Analogy: a game loop (configure → run → score → upgrade) applied to science. |
| 2 | "scientific research (config of hypothesis changing): setting environment, picking a niche and making a harness for that" | Three niches were proposed (FERMENTLAB, PHYTOGEN, BATTERYGYM). The central idea: *make the environment the playground and hypothesis evolution the intelligence.* |
| 3 | "research harness direction: **both** (interacting with an env + discovering hypotheses). Niche: **neuroscience**. Strongest buildathon concept, architecture, **four-hour MVP**." | **NEUROLOOP**: a closed-loop investigation of working-memory persistence in a Wilson–Cowan-style E/I circuit. |
| 4 | "**PLEASE KEEP IN MIND WE HAVE TO BUILD A HARNESS. LETS NOT PIVOT FROM THAT**" | Re-anchored: *We are building the harness, NOT the scientist, NOT the simulator, NOT a neuroscience app.* |

## The hill-climb analogy (kept as product language)

| Game loop | Research harness |
|---|---|
| Vehicle configuration | Hypothesis + experiment configuration |
| Terrain | Scientific environment |
| Driving controls | Experimental interventions |
| Distance / fuel | Experimental outcomes / experiment budget |
| Upgrade vehicle | Revise hypothesis or parameters |
| Best run | Strongest-supported hypothesis |

## Locked decisions (non-negotiable unless the team re-decides)

1. **Product = the harness.** `AI Agent = Model + Harness`. The harness owns the loop. The LLM never runs experiments directly or manages its own state.
2. **Model-agnostic.** Gemini was the first brain proposed. A model adapter lets us swap in another LLM (Claude or a scripted/offline model) without touching the harness.
3. **Environment-agnostic.** A standard environment contract: `reset() · observe() · act() · evaluate()`. Neuroscience is **adapter #1**. Swapping in a second adapter without rewriting the harness is **the key proof**.
4. **First environment:** a rate-based recurrent E/I circuit (two excitatory populations A and B, one shared inhibitory population), with Wilson–Cowan-style dynamics in NumPy/SciPy. Brian2 is reserved for future spiking-neuron work.
5. **First research question:** "How do recurrent excitation and inhibition interact to maintain working memory after a stimulus disappears?"
6. **Seed hypotheses:** H1 recurrent excitation · H2 inhibitory stabilisation · H3 noise sensitivity.
7. **Controllable parameters:** recurrent excitation, inhibitory strength, cross-inhibition, noise, stimulus strength, stimulus duration.
8. **No arbitrary code execution by the LLM.** It works only through a validated tool interface such as `run_experiment(...)`. It cannot alter the simulation equations.
9. **Hypotheses are versioned** (H1 → H1.1). Each version keeps its predictions, configs, observations, supporting and contradicting evidence, and the reason for revision.
10. **Experiment selection discriminates between hypotheses.** The MVP uses rule-based selection. Bayesian optimisation and expected information gain come later.
11. **Reproducibility:** every result traces back to the model version, parameters, seed, hypothesis version and config.
12. **Stack proposed:** React + Vite + TypeScript · Plotly.js · Python + FastAPI · NumPy + SciPy · Pydantic · SQLite · Gemini API.
13. **Three screens, one workflow:** Research Lab → Live Experiment → Hypothesis Evolution.
14. **Team of 3, four hours.** The simulation engineer delivers the API contract and mock output by 0:30.

## Explicit NON-goals (from the thread)

- A neuroscience chatbot
- A paper-summarisation platform
- A dashboard that only visualises neural activity
- A hardcoded sequence of experiments
- Multiple LLM agents pretending to debate
- An LLM that freely changes simulation code

## Positioning statement (verbatim intent)

> **NEUROLOOP is a model-agnostic scientific experimentation harness that equips AI agents to interact with research environments, conduct controlled experiments, evaluate hypotheses, maintain experimental memory and autonomously iterate.** Neuroscience is our first test environment. Our product is the harness.

Tagline candidates: *"Don't just ask AI to explain science. Give it a laboratory and let it investigate."*

## The demo moment

> The most impressive moment is not the AI writing a scientific paragraph. It is the AI choosing **which experiment to run next because the last one challenged its explanation**.
