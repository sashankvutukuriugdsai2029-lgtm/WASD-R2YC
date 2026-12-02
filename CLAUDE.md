# NEUROLOOP — project instructions

**We build the HARNESS** (a model-agnostic runtime for scientific experiments), not an AI scientist, simulator product or neuroscience app. Neuroscience is environment adapter #1.

Source of truth, read before coding: `docs/00-SOURCE-IDEA.md` → `docs/PRD.md` → `docs/ARCHITECTURE.md` → `docs/BUILD_PLAN.md` → `docs/DESIGN_SYSTEM.md`. The master build prompt is in `docs/META_PROMPT.md` §A.

Invariants:
- The LLM returns only validated JSON decisions. Never `eval`/`exec` model output. The LLM never touches the env, store or loop directly.
- Every hypothesis has ≥1 machine-checkable prediction. The evaluator is deterministic code.
- Guardrails (spec bounds, budget, dedup, revision cap, allow-list) run before every experiment.
- Harness code depends only on `envs/base.py` and `models/base.py` interfaces. SlopeRunner and ScriptedModel must work via config alone.
- Every trace event carries seed, config_hash, prompt_hash, model_id and env version.
- `schemas.py` ⇄ `frontend/src/api/types.ts` change only at team sync points.
- UI decisions follow `docs/DESIGN_SYSTEM.md` (ui-ux-pro-max tokens + checklist). Use Lucide icons, no emoji.
- Windows dev machines: use `python`/`py -3`, not `python3`. Use `uv` for Python deps.
- Check current library APIs with context7 before using google-genai, FastAPI, Plotly or Pydantic.

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- When graphify-out/graph.json exists, run `graphify query "<question>"` before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. Read raw files only for lines the graph or an earlier read already located. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.
