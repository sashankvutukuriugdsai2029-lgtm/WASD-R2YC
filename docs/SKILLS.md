# NEUROLOOP — Claude Code Skills & Tooling

Skills and plugins were picked for this stack: Python/FastAPI harness, React/TS UI, the Gemini API, and a data-heavy dashboard. Everything is **project-scoped**, declared in `.claude/settings.json` and `.claude/skills/`, so every teammate who opens the repo in Claude Code gets the same setup.

## Installed

| Skill / plugin | Source | Scope | Why it's here | When to use |
|---|---|---|---|---|
| **graphify** (skill) | [Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify) · PyPI `graphifyy` | `.claude/skills/graphify/` + hooks in `.claude/settings.json` | Builds a knowledge graph of code, docs and papers (local tree-sitter AST, no vector store). Keeps the agent's context small as the codebase grows. Pulls papers and repos into the same graph. | `/graphify .` after the first code lands. `graphify query "…"` before grepping. `graphify update .` after changes. `/graphify add <arxiv-url>` for papers in KNOWLEDGEBASE. |
| **ui-ux-pro-max** (plugin) | [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | project | Design-system reasoning (styles, palettes, type pairings, chart guidance, 141 UX rules, a11y checklist). Generated [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md). | Every UI decision and review |
| **frontend-design** (plugin) | claude-plugins-official (Anthropic) | project (declared) | Distinctive, production-grade UI that avoids a generic "AI look" | Building React components within our tokens |
| **feature-dev** (plugin) | claude-plugins-official (Anthropic) | project (declared) | Structured feature workflow (explore → architect → implement → review agents) | Each multi-file feature (controller loop, SSE, lineage graph) |
| **context7** (plugin, MCP) | claude-plugins-official (Upstash) | project (declared) | Up-to-date, version-specific library docs. Model ids and SDK params drift (google-genai especially). | Before using google-genai, FastAPI, Plotly, Pydantic APIs |
| **playwright** (plugin, MCP) | claude-plugins-official (Microsoft) | project (declared) | Browser automation for UI smoke tests and screenshots | The DoD UI check and demo rehearsal |
| **huggingface-skills** (plugin) | claude-plugins-official ([huggingface/skills](https://github.com/huggingface/skills)) | project (declared) | Spaces deploy, dataset publishing, open-weight models | Post-MVP: deploy demo, publish traces / NeuroLoop-Bench |

Built-in skills already available in this Claude Code install and worth using: `code-review`, `simplify`, `security-review` (before the demo: API keys and CORS), `run` (launch and screenshot the app), `skill-creator` (see below).

### Install notes (what was actually done, 2026-12-02)
```powershell
claude plugin marketplace add nextlevelbuilder/ui-ux-pro-max-skill
```
```powershell
claude plugin install ui-ux-pro-max@ui-ux-pro-max-skill --scope project
```
```powershell
uv tool install graphifyy
```
```powershell
graphify install --project
```
- The local `claude` CLI (v2.1.117) could not resolve entries from the refreshed `claude-plugins-official` marketplace ("not found in marketplace"). So `frontend-design`, `feature-dev`, `context7`, `playwright` and `huggingface-skills` were **declared** in `.claude/settings.json` → `enabledPlugins`. Claude Code installs and enables declared plugins when it next starts in this folder. If one doesn't appear, update Claude Code and run, for example:
  ```powershell
  claude plugin install frontend-design@claude-plugins-official --scope project
  ```
- `graphify install --project` also added `PreToolUse` hooks (`graphify hook-guard …`) and a `graphify` section in `CLAUDE.md`. **Every teammate needs graphify on PATH** (`uv tool install graphifyy`). The hooks are no-ops until `graphify-out/` exists.
- **Windows:** there is no `python3` alias. Use `python` (or `py -3`) when running ui-ux-pro-max scripts by hand.

## Teammate setup (one-time)
```powershell
winget install astral-sh.uv
```
```powershell
uv tool install graphifyy
```
Then open the repo in Claude Code and accept the project plugins/marketplace prompt.

## Considered, not installed (and why)

| Candidate | Decision |
|---|---|
| `pyright-lsp` / `typescript-lsp` | Useful, but they need global language-server binaries. Optional per teammate. |
| `anthropics/skills` → `webapp-testing` | Covered by the playwright plugin |
| `mcp-server-dev` | Post-MVP, when we build the NEUROLOOP MCP server (KNOWLEDGEBASE E3) |
| `agent-sdk-dev` | Only if we add a Claude-Agent-SDK-based adapter later |
| Graphify Cloud / hosted MCP | Not needed. The local CLI is enough, and it keeps code private. |

## Custom project skill (recommended, create with `skill-creator` on build day)
**`neuroloop-env-adapter`**: a skill that scaffolds a new `ResearchEnvironment` adapter (spec, reset/observe/act/evaluate, regime tests) from a short description. It turns "add a new science domain" into a 10-minute task, makes a great live demo of the harness's extensibility, and makes post-buildathon adapters (NeuroGym, neurolib, fermentation) fast.
