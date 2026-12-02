# NEUROLOOP — Design System & Screens

> Generated with the **ui-ux-pro-max** skill (v2.15.0), then curated by hand. Queries used:
> `"developer tool real-time monitoring dashboard dark" --design-system`, `"data-dense dashboard flat" --domain style`,
> `"technical developer monospace data" --domain typography`, `"real-time time series line chart" --domain chart`.
> We kept the palette, style and chart guidance. We **rejected** the tool's suggestions of Glassmorphism (it hurts dense data legibility) and Cinzel/Josefin (a luxury real-estate mood), plus a first-pass "Portfolio Grid" pattern (off-target). This follows the skill's own rule: verify fit, and don't persist unverified output.

## 0. Current direction (2 Dec 2026 revision, supersedes the tokens in §1 and §2)

The shipped UI (`web/`) uses a **six-step green palette** and a plain, editorial layout. We revised it on purpose to avoid the common tells of AI-generated sites:

| Avoid | What we do instead |
|---|---|
| Purple or rainbow gradients | Flat colours only, no gradients anywhere |
| Pill badges and chips everywhere | Status is a coloured word; example questions are underlined text links |
| Fake macOS window bars around screenshots or charts | Charts sit in a plain bordered figure |
| Generic icon sets added for decoration | No decorative icons. If one is ever needed for a control, use Lucide |
| Cards for everything, floating or hover-lift animations | Sections separated by hairlines. Only the form and the live panel have a border. No movement on hover |
| Background grids and glows | Flat `#051F20` page background |
| Marketing copy and "no credit card required" lines under buttons | Short, specific sentences. The simulation disclaimer lives in the footer and in each result's limits |

```css
:root {
  --g0: #051F20;  /* page background */
  --g1: #0B2B26;  /* form surface, tour caption */
  --g2: #163832;  /* hairlines, dividers */
  --g3: #235347;  /* input borders, chart axes */
  --g4: #8EB69B;  /* muted text, focus ring, inhibitory trace */
  --g5: #DAF1DE;  /* headings, primary button, population A trace */
  --text: #BFD6C5;
  /* status words */
  --good: #A6E3B4; --bad: #EFA48B; --unsure: #E6CC8A;
  /* data series: colour AND dash style */
  --ea: #DAF1DE /* solid */; --eb: #E3AE72 /* dashed, the one warm accent */; --inh: #8EB69B /* dotted */;
}
```

**Typography:** headings in **Source Serif 4**, body in **IBM Plex Sans**, numbers and parameter values in **IBM Plex Mono**.

## 1. Direction (original plan)

**"Instrument panel for a lab."** Dark, calm and data-dense. The UI should feel like an oscilloscope plus a lab notebook, not a marketing site. Motion is used only to convey state changes (a new event arrives, a hypothesis is revised).

- **Style:** Data-Dense Dashboard (12-col grid, 8 px gaps, 12 px card padding, sticky headers, compact cards)
- **Mode:** dark-first, with light supported (judges' projectors can wash out dark UIs, so test both)
- **Icons:** Lucide SVG only. No emoji.

## 2. Tokens

```css
:root[data-theme="dark"] {
  --color-background: #0F172A;  --color-foreground: #F8FAFC;
  --color-card: #1B2336;        --color-card-foreground: #F8FAFC;
  --color-muted: #272F42;       --color-muted-foreground: #94A3B8;
  --color-border: #475569;      --color-ring: #F8FAFC;
  --color-primary: #1E293B;     --color-on-primary: #FFFFFF;
  --color-secondary: #334155;   --color-on-secondary: #FFFFFF;
  --color-accent: #22C55E;      --color-on-accent: #0F172A;   /* "live / supported" */
  --color-destructive: #EF4444; --color-on-destructive: #000000; /* "contradicted / stop" */
  /* semantic, research-specific */
  --color-supported: #22C55E;   --color-contradicted: #EF4444;
  --color-inconclusive: #EAB308; --color-revised: #A78BFA;
  /* data series: colour AND dash style (never hue alone) */
  --series-EA: #38BDF8;  /* solid  */
  --series-EB: #F59E0B;  /* dashed */
  --series-I:  #C084FC;  /* dotted */
  --stimulus-band: rgba(56,189,248,0.12);
  --grid-gap: 8px; --card-padding: 12px; --header-height: 56px; --sidebar-width: 280px;
  --radius: 6px;
}
:root[data-theme="light"] {
  --color-background: #F8FAFC; --color-foreground: #0F172A; --color-card: #FFFFFF;
  --color-muted: #E9EEF5; --color-muted-foreground: #475569; --color-border: #CBD5E1;
  --color-accent: #15803D; --color-destructive: #DC2626; --color-ring: #1E3A5F;
}
```

**Typography (ui-ux-pro-max "Dashboard Data" pairing):** headings and numbers in **Fira Code**, body and labels in **Fira Sans**.
`https://fonts.googleapis.com/css2?family=Fira+Code:wght@400;500;600&family=Fira+Sans:wght@400;500;600&display=swap`
Scale: 12 / 14 / 16 / 20 / 24. Body is 14 px in dense panels and 16 px in prose. Line-height 1.5 (1.3 in tables). Use tabular numbers for metrics.

## 3. Status language (consistent everywhere)

| State | Colour token | Icon (Lucide) | Label |
|---|---|---|---|
| Proposed | muted | `circle-dashed` | Proposed |
| Testing | accent (pulse) | `flask-conical` | Testing |
| Supported | supported | `check-circle-2` | Supported |
| Contradicted | contradicted | `x-circle` | Contradicted |
| Inconclusive | inconclusive | `help-circle` | Inconclusive |
| Revised | revised | `git-branch` | Revised → H1.1 |
| Guardrail blocked | inconclusive | `shield-alert` | Blocked: reason |

## 4. Screens (one workflow, a persistent top bar)

**Top bar (all screens):** NEUROLOOP wordmark · env selector · model selector · mode (Explore / Investigate / Challenge) · budget meter (`5/8 experiments`) · Run / Pause / Stop · Trace drawer toggle · the "Simulated model, not biological evidence" badge.

### 4.1 Research Lab
```
┌ Research Brief ───────────────┐┌ Circuit ───────────────────────┐┌ Agent Activity ──────────┐
│ Question (editable)           ││   (A)⟲ ──┤  ├── (B)⟲           ││ 12:01 Plan   sweep w_EE   │
│ Mode · Budget · Seed          ││     \      I      /             ││ 12:01 Guard  ok           │
│ ─ Hypotheses ─                ││  edge width = weight value      ││ 12:02 Run    4×3 trials   │
│ [H1 ● Testing   ✓1 ✗0 ?0]     │├ Parameters (generated from spec)┤│ 12:02 Eval   ✗ H1 pred#1  │
│ [H2 ○ Proposed]               ││ w_EE  ━━━●━━  1.50              ││ 12:03 Revise H1 → H1.1    │
│ [H3 ○ Proposed]               ││ w_EI  ━━●━━━  1.00   [Run once] ││ (streams via SSE)         │
│ [+ Inject hypothesis]         ││ …                               ││ [Approve next] [Veto]     │
└───────────────────────────────┘└─────────────────────────────────┘└───────────────────────────┘
```
- The circuit diagram is SVG. Edge thickness and opacity follow the live parameter values. The edge being intervened on is highlighted.
- The parameter panel is **generated from `EnvironmentSpec`**, so switching to SlopeRunner re-renders it automatically. That is the visual harness proof.

### 4.2 Live Experiment
- The main chart shows E_A (solid), E_B (dashed) and I (dotted) against time, with the stimulus window shaded and the 0.5 threshold line drawn.
- Small multiples: one mini chart per intervention value (for example w_EE = 1.0 / 1.3 / 1.6 / 1.9), with seeds overlaid at low opacity.
- A metric strip under each: `persistence_ms`, `final_state` chip, `selectivity`.
- A side panel shows the current config (diff vs. the previous experiment highlighted) and the hypotheses under test with their predictions.
- Charts follow the ui-ux-pro-max guidance: Plotly `scattergl` for ≥ 1000 points, and anomalies (runaway) marked with a shape **and** a text annotation. The accessible fallback is a data table toggle.

### 4.3 Hypothesis Evolution
```
H1 ──(E3 ✗ non-monotonic)──▶ H1.1 ──(E5 ✓)──▶ supported
H2 ──(E4 ✓)──▶ supported
H3 ──(E6 ?)──▶ testing
```
- A lineage graph on the left (git-graph style). Clicking a node opens its **Hypothesis card**: statement, predictions (each with predicted vs. observed and a mini sparkline), assumptions, evidence chips, revision reason and author (model id or human).
- An **experiment history** table on the right (W&B-style): id, hypotheses, intervention, controls, seeds, verdicts and config hash. Clicking a row jumps to Live Experiment.
- A "Next experiment" card explains *why it was chosen* (discrimination score breakdown).

### 4.4 Trace drawer (bottom sheet)
A Langfuse-style event list: type, step, model id, prompt hash, config hash, latency, validation errors and fallbacks. It has **Replay run** and **Export JSONL** buttons.

## 5. Interaction & accessibility checklist (ui-ux-pro-max pre-delivery)
- [ ] Contrast ≥ 4.5:1 for text in both themes; focus rings visible
- [ ] All controls keyboard-reachable; sliders have numeric inputs too
- [ ] No info conveyed by colour alone (dash styles, icons, text labels)
- [ ] `prefers-reduced-motion`: no pulsing; charts render the final frame
- [ ] Loading skeletons for charts; streaming states labelled "live" only while SSE is connected (show "stale" otherwise)
- [ ] `cursor-pointer` + 150–300 ms hover transitions on interactive elements
- [ ] Responsive at 1024 / 1440 (primary: laptop + projector); 768 collapses to tabs; 375 is read-only
- [ ] No emoji icons. Lucide only.

## 6. Regenerating / extending
```powershell
python "$env:USERPROFILE\.claude\plugins\cache\ui-ux-pro-max-skill\ui-ux-pro-max\2.15.0\.claude\skills\ui-ux-pro-max\scripts\search.py" "data-dense dashboard flat" --domain style
```
On Windows use `python` (there is no `python3` alias). The plugin version folder may change after updates. In Claude Code, prefer just asking for the skill ("use ui-ux-pro-max to review the Lab screen").
