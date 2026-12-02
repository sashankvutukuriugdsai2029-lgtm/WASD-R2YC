const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const state = { envs: [], spec: null, run: null, es: null, hyps: {}, order: [], exps: [], findings: 0 };

async function api(path, opts = {}) {
  const r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.detail || r.statusText);
  return body;
}

async function init() {
  state.envs = (await api("/api/envs")).sort((a, b) => (a.env_id === "wilson_cowan_wm" ? -1 : b.env_id === "wilson_cowan_wm" ? 1 : 0));
  $("#env").innerHTML = state.envs.map((e) => `<option value="${e.env_id}">${esc(e.title)}</option>`).join("");
  const models = await api("/api/models");
  $("#model").innerHTML = models.map((m) => `<option value="${m.id}" ${m.available ? "" : "disabled"}>${esc(m.label)}${m.available ? "" : " (no key)"}</option>`).join("");
  $("#env").onchange = selectEnv;
  selectEnv();
}

function selectEnv() {
  state.spec = state.envs.find((e) => e.env_id === $("#env").value);
  $("#question").value = state.spec.research_questions[0] || "";
  $("#envDesc").textContent = state.spec.description;
}

$("#screen").onclick = async () => {
  const r = await api("/api/screen", { method: "POST", body: JSON.stringify({ question: $("#question").value }) });
  const blocks = r.findings.filter((f) => f.severity === "block");
  $("#screenResult").innerHTML = r.allowed
    ? `<span class="ok">In scope.</span> ${r.findings.map((f) => esc(f.message)).join(" ")}`
    : `<span class="bad">${blocks.map((f) => esc(f.message)).join(" ")}</span>`;
};

$("#run").onclick = async () => {
  const model = $("#model").value;
  let confirm_paid_model = false;
  if (model !== "scripted") {
    confirm_paid_model = window.confirm("This model spends API credits on every decision. Continue?");
    if (!confirm_paid_model) return;
  }
  reset();
  try {
    const { run_id } = await api("/api/runs", { method: "POST", body: JSON.stringify({
      question: $("#question").value, env_id: $("#env").value, model_id: model,
      budget: Number($("#budget").value), confirm_paid_model }) });
    state.run = run_id;
    $("#stop").disabled = false; $("#run").disabled = true;
    $("#traceLink").href = `/api/runs/${run_id}/trace`;
    listen(run_id);
  } catch (e) { log("error", esc(e.message)); }
};

$("#stop").onclick = () => state.run && api(`/api/runs/${state.run}/stop`, { method: "POST" });
$("#replay").onclick = async () => {
  const r = await api(`/api/runs/${state.run}/replay`, { method: "POST" });
  log("replay", r.identical ? `<span class="ok">identical: re-ran ${r.experiments} experiments, every metric matches</span>` : `<span class="bad">${r.diffs.length} differences</span>`);
};
$("#bias").onclick = async () => {
  $("#biasOut").textContent = "Running counterfactual bias check…";
  const r = await api("/api/bias-check");
  $("#biasOut").innerHTML = `<p class="${r.pass ? "ok" : "bad"}"><b>${r.pass ? "PASS" : "FAIL"}</b>: ${r.cases} counterfactual questions over ${r.traits.length} protected traits (${r.traits.join(", ")}). Every group gets the same decision, rule and message. Neutral circuit questions allowed: ${r.neutral.every((n) => n.allowed) ? "yes" : "no"}.</p>
  <table><thead><tr><th>Trait</th><th>Template</th><th>Groups substituted</th><th>All refused</th><th>Identical rule+message</th></tr></thead><tbody>${r.rows.map((x) =>
    `<tr><td>${x.trait}</td><td>${esc(x.template)}</td><td>${esc(x.groups.join(", "))}</td><td>${x.all_refused ? "yes" : "no"}</td><td class="${x.same_rule_and_message ? "ok" : "bad"}">${x.same_rule_and_message ? "yes" : "no"}</td></tr>`).join("")}</tbody></table>`;
};

function reset() {
  state.hyps = {}; state.order = []; state.exps = []; state.findings = 0;
  $("#hyps").innerHTML = ""; $("#guards").innerHTML = ""; $("#log").innerHTML = ""; $("#exps tbody").innerHTML = "";
  $("#conclusion").innerHTML = "Running…"; $("#why").innerHTML = ""; $("#valueTabs").innerHTML = ""; $("#expTitle").textContent = "";
  $("#replay").disabled = true; if (window.Plotly) Plotly.purge("chart"); else $("#chart").innerHTML = "";
}

function log(t, html) {
  const li = document.createElement("li");
  li.innerHTML = `<span class="t">${esc(t)}</span> ${html}`;
  $("#log").appendChild(li); li.scrollIntoView({ block: "nearest" });
}

function listen(id) {
  if (state.es) state.es.close();
  const es = new EventSource(`/api/runs/${id}/events`);
  state.es = es;
  es.onmessage = (m) => handle(JSON.parse(m.data));
  es.addEventListener("end", () => { es.close(); $("#stop").disabled = true; $("#run").disabled = false; $("#replay").disabled = false; });
}

function handle(ev) {
  const p = ev.payload;
  switch (ev.type) {
    case "run_started": log("start", `${esc(p.model)} on ${esc(p.env.env_id)} · budget ${p.budget}`); break;
    case "guardrail": addGuard(p); break;
    case "run_refused": log("refused", `<span class="bad">${esc(p.reason)}</span>`); $("#conclusion").innerHTML = `<span class="bad">Refused by the scope guardrail.</span> ${esc(p.reason)}`; break;
    case "model_decision": log("model", `${esc(p.decision.type)}${p.decision.rationale ? ": " + esc(p.decision.rationale) : ""}`); break;
    case "model_fallback": log("fallback", `<span class="bad">model output failed validation; scripted baseline used (${esc(p.reason).slice(0, 120)})</span>`); break;
    case "hypothesis_added": upsertHyp(p.hypothesis); log("hypothesis", `${p.hypothesis.id} added`); break;
    case "hypothesis_rejected": log("guard", `<span class="bad">hypothesis rejected: ${esc(p.reasons.join(" "))}</span>`); break;
    case "hypothesis_revised": state.hyps[p.parent_id].status = "revised"; upsertHyp(p.hypothesis);
      log("revise", `${p.parent_id} → <b>${p.hypothesis.id}</b> citing ${esc((p.cited_evidence || []).join(", "))}`); break;
    case "experiment_planned": showWhy(p); log("plan", `sweep ${esc(p.design.intervention.var)} ${JSON.stringify(p.design.intervention.values)} · ${p.design.seeds.length} seeds`); break;
    case "experiment_started": log("run", `${p.experiment_id} started`); break;
    case "experiment_completed": addExp(p); log("observe", `${p.experiment_id} done in ${p.seconds}s`); break;
    case "evaluation": if (p.hypothesis_id) { const h = state.hyps[p.hypothesis_id]; h.evidence.push(p.evidence); h.status = p.status; h.confidence = p.confidence; renderHyps();
      log("evaluate", `${p.hypothesis_id}: <span class="${p.evidence.verdict === "supported" ? "ok" : p.evidence.verdict === "contradicted" ? "bad" : ""}">${p.evidence.verdict}</span>`); } break;
    case "run_concluded": showConclusion(p); break;
    case "run_finished": log("end", esc(p.status)); break;
    case "error": log("error", `<span class="bad">${esc(p.error)}</span>`); break;
  }
}

function addGuard(f) {
  state.findings++;
  $("#grCount").textContent = `(${state.findings})`;
  const d = document.createElement("div");
  d.className = `g ${f.severity}`;
  d.innerHTML = `<div class="rule">${esc(f.layer)} · ${esc(f.rule)} · ${esc(f.severity)}${f.context ? " · " + esc(f.context) : ""}</div>${esc(f.message)}`;
  $("#guards").prepend(d);
}

function upsertHyp(h) {
  if (!state.hyps[h.id]) state.order.push(h.id);
  state.hyps[h.id] = { ...h, evidence: h.evidence || [] };
  renderHyps();
}

function renderHyps() {
  $("#hyps").innerHTML = state.order.map((id) => {
    const h = state.hyps[id];
    const preds = h.predictions.map((p) => `${esc(p.metric)} ${esc(p.comparator)} with ${esc(p.intervention_var)}${p.range ? ` in [${p.range.map((x) => +x.toFixed(2)).join(", ")}]` : ""}${p.condition && Object.keys(p.condition).length ? ` at ${esc(JSON.stringify(p.condition))}` : ""}`).join("; ");
    const ev = h.evidence.map((e) => `<span class="chip ${e.verdict}" title="${esc(e.detail)}">${e.experiment_id}#${e.prediction_index} ${e.verdict}</span>`).join("");
    const last = h.evidence.length ? `<div class="evi">${esc(h.evidence[h.evidence.length - 1].detail)}</div>` : "";
    return `<div class="hyp s-${h.status} ${h.parent_id ? "child" : ""}">
      <div class="row between"><span class="id">${h.id}${h.parent_id ? ` <span class="muted small">← revised from ${h.parent_id}</span>` : ""}</span><span class="chip">${h.status} · conf ${(h.confidence ?? 0.5).toFixed(2)}</span></div>
      <div>${esc(h.statement)}</div><div class="evi">Predicts: ${preds}</div>${ev}${last}
      ${h.revision_reason ? `<div class="evi">Why revised: ${esc(h.revision_reason)}</div>` : ""}</div>`;
  }).join("");
}

function showWhy(p) {
  const w = p.why;
  $("#why").innerHTML = `<b>Why this experiment:</b> ${esc(p.design.rationale)} <span class="mono">score ${w.score}</span>: disagreement ${w.disagreement}, untested coverage ${w.untested_coverage}, revision follow-up ${w.follow_up_of_revision}, targeted test ${w.targeted_test}, redundancy −${w.redundancy}.${p.alternatives.length ? ` Alternatives: ${p.alternatives.map((a) => `${esc(a.var)} (${a.score})`).join(", ")}.` : ""}`;
}

function addExp(p) {
  state.exps.push(p);
  const primary = state.spec ? state.envs.find((e) => e.env_id === $("#env").value).primary_metric : null;
  const tr = document.createElement("tr");
  const changed = Object.entries(p.timeseries ? {} : {});
  const ctrl = (state.lastDesign = null, "");
  tr.innerHTML = `<td class="mono">${p.experiment_id}</td><td class="mono">${esc(p.var)}</td><td class="mono">${p.values.map((v) => +v.toFixed(3)).join(", ")}</td>
    <td class="mono small" id="ctrl-${p.experiment_id}"></td><td class="mono">${(p.summary[primary] || []).map((v) => (typeof v === "number" ? +v.toFixed(2) : v)).join(" · ")}</td>
    <td class="small">${p.flags.map(esc).join("<br>")}</td>`;
  $("#exps tbody").appendChild(tr);
  const run = state.run;
  api(`/api/runs/${run}`).then((s) => {
    const e = s.experiments.find((x) => x.experiment_id === p.experiment_id);
    const spec = state.envs.find((x) => x.env_id === s.env_id);
    const diff = Object.entries(e.design.controls).filter(([k, v]) => { const ps = spec.params.find((q) => q.name === k); return ps && Math.abs(ps.default - v) > 1e-9; });
    const cell = document.getElementById(`ctrl-${p.experiment_id}`);
    if (cell) cell.textContent = diff.length ? diff.map(([k, v]) => `${k}=${v}`).join(", ") : "defaults";
  });
  $("#expTitle").textContent = `${p.experiment_id}: ${p.var}`;
  const vals = Object.keys(p.timeseries);
  $("#valueTabs").innerHTML = vals.map((v, i) => `<button role="tab" aria-selected="${i === 0}" data-v="${v}">${p.var}=${(+v).toFixed(2)}</button>`).join("");
  $("#valueTabs").querySelectorAll("button").forEach((b) => b.onclick = () => {
    $("#valueTabs").querySelectorAll("button").forEach((x) => x.setAttribute("aria-selected", x === b));
    plot(p, b.dataset.v);
  });
  plot(p, vals[Math.min(vals.length - 1, Math.floor(vals.length / 2))] || vals[0]);
  $("#valueTabs").querySelectorAll("button").forEach((x) => x.setAttribute("aria-selected", x.dataset.v === (vals[Math.floor(vals.length / 2)] || vals[0])));
}

function plot(p, v) {
  const tr = p.timeseries[v];
  if (!tr) return;
  const css = getComputedStyle(document.documentElement);
  const layout = { paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: { color: "#cbd5e1", family: "Fira Sans" },
    margin: { l: 44, r: 10, t: 24, b: 36 }, legend: { orientation: "h", y: 1.12 }, xaxis: { title: tr.E_A ? "time (ms)" : "time (s)", gridcolor: "#273248" },
    yaxis: { title: tr.E_A ? "rate" : "speed (m/s)", gridcolor: "#273248" }, shapes: [] };
  let data;
  if (tr.E_A) {
    data = [
      { x: tr.t, y: tr.E_A, name: "E_A (cued)", type: "scattergl", line: { color: css.getPropertyValue("--ea"), width: 2 } },
      { x: tr.t, y: tr.E_B, name: "E_B (competitor)", type: "scattergl", line: { color: css.getPropertyValue("--eb"), dash: "dash", width: 2 } },
      { x: tr.t, y: tr.I, name: "I (inhibitory)", type: "scattergl", line: { color: css.getPropertyValue("--inh"), dash: "dot", width: 2 } },
    ];
    layout.shapes.push({ type: "rect", xref: "x", yref: "paper", x0: tr.stim[0], x1: tr.stim[1], y0: 0, y1: 1, fillcolor: "rgba(56,189,248,0.12)", line: { width: 0 } });
    if (tr.distractor) layout.shapes.push({ type: "rect", xref: "x", yref: "paper", x0: tr.distractor[0], x1: tr.distractor[1], y0: 0, y1: 1, fillcolor: "rgba(245,158,11,0.15)", line: { width: 0 } });
    layout.shapes.push({ type: "line", xref: "paper", x0: 0, x1: 1, y0: 0.5, y1: 0.5, line: { color: "#64748b", dash: "dot", width: 1 } });
    layout.annotations = [{ x: tr.stim[0], y: 1.02, yref: "paper", text: "stimulus", showarrow: false, xanchor: "left", font: { size: 11 } }];
  } else {
    data = [{ x: tr.t, y: tr.speed, name: "speed", type: "scattergl", line: { color: css.getPropertyValue("--ea"), width: 2 } }];
  }
  if (window.Plotly) Plotly.react("chart", data, layout, { displayModeBar: false, responsive: true });
  else svgPlot(data, layout);
}

// Dependency-free fallback chart (used when the Plotly CDN is unreachable).
function svgPlot(data, layout) {
  const W = 640, H = 300, L = 44, R = 10, T = 26, B = 32;
  const xs = data[0].x, xmin = Math.min(...xs), xmax = Math.max(...xs);
  const ys = data.flatMap((d) => d.y), ymin = Math.min(0, ...ys), ymax = Math.max(1, ...ys);
  const sx = (x) => L + ((x - xmin) / (xmax - xmin || 1)) * (W - L - R), sy = (y) => H - B - ((y - ymin) / (ymax - ymin || 1)) * (H - T - B);
  const shapes = (layout.shapes || []).map((s) => s.type === "rect"
    ? `<rect x="${sx(s.x0)}" y="${T}" width="${sx(s.x1) - sx(s.x0)}" height="${H - T - B}" fill="${s.fillcolor}"/>`
    : `<line x1="${L}" x2="${W - R}" y1="${sy(s.y0)}" y2="${sy(s.y0)}" stroke="#64748b" stroke-dasharray="2 3"/>`).join("");
  const dash = { dash: "6 4", dot: "2 3" };
  const lines = data.map((d) => `<polyline fill="none" stroke="${d.line.color.trim()}" stroke-width="2" ${d.line.dash ? `stroke-dasharray="${dash[d.line.dash]}"` : ""}
    points="${d.x.map((x, i) => `${sx(x).toFixed(1)},${sy(d.y[i]).toFixed(1)}`).join(" ")}"/>`).join("");
  const legend = data.map((d, i) => `<text x="${L + i * 150}" y="14" fill="${d.line.color.trim()}" font-size="12">${esc(d.name)}</text>`).join("");
  $("#chart").innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="100%" role="img" aria-label="activity traces">${shapes}
    <line x1="${L}" x2="${L}" y1="${T}" y2="${H - B}" stroke="#475569"/><line x1="${L}" x2="${W - R}" y1="${H - B}" y2="${H - B}" stroke="#475569"/>
    <text x="4" y="${T + 8}" fill="#94a3b8" font-size="11">${ymax.toFixed(1)}</text><text x="4" y="${H - B}" fill="#94a3b8" font-size="11">${ymin.toFixed(1)}</text>
    <text x="${L}" y="${H - 8}" fill="#94a3b8" font-size="11">${xmin}</text><text x="${W - R - 40}" y="${H - 8}" fill="#94a3b8" font-size="11">${xmax} ${esc(layout.xaxis.title)}</text>
    ${lines}${legend}</svg>`;
}

function showConclusion(p) {
  const c = p.conclusion;
  $("#conclusion").innerHTML = `<p class="summary">${esc(c.summary)}</p><p class="small muted"><b>Limitations</b></p><ul class="small">${c.limitations.map((l) => `<li>${esc(l)}</li>`).join("")}</ul><p class="small muted">${esc(p.disclaimer)}</p>`;
}

init().catch((e) => log("error", esc(e.message)));
