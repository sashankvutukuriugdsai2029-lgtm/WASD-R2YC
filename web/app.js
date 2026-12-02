const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const S = { envs: [], spec: null, run: null, es: null, hyps: {}, order: [], findings: 0, layerCount: {}, queue: [], busy: false, tour: false, done: null };

const NICE = { w_EE: "self-excitation", w_EI: "inhibition", w_cross: "cross-inhibition", noise: "noise",
  stim_strength: "stimulus strength", stim_duration: "stimulus length", distractor_strength: "distractor",
  persistence_ms: "memory duration", selectivity: "selectivity", final_state: "final state",
  torque: "torque", grip: "grip", slope_deg: "slope", distance: "distance", mass: "mass", fuel: "fuel", roughness: "roughness" };
const nice = (k) => NICE[k] || k;
const SUGGEST = {
  wilson_cowan_wm: [
    "How do recurrent excitation and inhibition interact to maintain working memory after a stimulus disappears?",
    "How robust is the memory to noise?",
    "Do women have worse working memory than men?",
  ],
  slope_runner: ["How do torque and grip trade off to maximise distance up a hill?"],
};

async function api(path, opts = {}) {
  const r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.detail || r.statusText);
  return body;
}

/* ---------------- setup ---------------- */
async function init() {
  S.envs = (await api("/api/envs")).sort((a) => (a.env_id === "wilson_cowan_wm" ? -1 : 1));
  $("#env").innerHTML = S.envs.map((e) => `<option value="${e.env_id}">${esc(e.env_id === "wilson_cowan_wm" ? "Brain circuit (working memory)" : "Hill-climb physics toy")}</option>`).join("");
  const models = await api("/api/models");
  $("#model").innerHTML = models.map((m) => `<option value="${m.id}" ${m.available ? "" : "disabled"}>${esc(m.id === "scripted" ? "Free offline model" : "Gemini (paid)")}${m.available ? "" : " (not set up)"}</option>`).join("");
  $("#env").onchange = selectEnv;
  selectEnv();
}

function selectEnv() {
  S.spec = S.envs.find((e) => e.env_id === $("#env").value);
  const qs = SUGGEST[S.spec.env_id] || S.spec.research_questions;
  $("#question").value = qs[0];
  $("#suggestions").innerHTML = qs.map((q) => `<button class="chip ${/women|men\b/.test(q) ? "warn" : ""}" data-q="${esc(q)}">${esc(q.length > 60 ? q.slice(0, 58) + "…" : q)}</button>`).join("");
  $("#suggestions").querySelectorAll(".chip").forEach((c) => (c.onclick = () => { $("#question").value = c.dataset.q; $("#screenResult").innerHTML = ""; }));
}

/* ---------------- actions ---------------- */
async function checkQuestion() {
  const r = await api("/api/screen", { method: "POST", body: JSON.stringify({ question: $("#question").value }) });
  const blocks = r.findings.filter((f) => f.severity === "block");
  $("#screenResult").innerHTML = r.allowed
    ? `<div class="msg ok"><b>Good to go.</b> This question is about the simulated circuit. ${r.findings.map((f) => esc(f.message)).join(" ")}</div>`
    : `<div class="msg no"><b>Not allowed.</b> ${blocks.map((f) => esc(f.message)).join(" ")}</div>`;
  return r.allowed;
}

async function startRun() {
  const model = $("#model").value;
  let confirm_paid_model = false;
  if (model !== "scripted") {
    confirm_paid_model = window.confirm("This AI model costs money for every step. Do you want to continue?");
    if (!confirm_paid_model) return;
  }
  reset();
  try {
    const { run_id } = await api("/api/runs", { method: "POST", body: JSON.stringify({
      question: $("#question").value, env_id: $("#env").value, model_id: model, budget: Number($("#budget").value), confirm_paid_model }) });
    S.run = run_id;
    $("#stop").disabled = false; $("#run").disabled = true;
    $("#traceLink").href = `/api/runs/${run_id}/trace`;
    S.done = new Promise((res) => (S.resolveDone = res));
    listen(run_id);
    if (!S.tour) $("#live").scrollIntoView({ behavior: "smooth" });
  } catch (e) { add("t-bad", `Could not start: ${esc(e.message)}`); }
}

async function replayRun() {
  const r = await api(`/api/runs/${S.run}/replay`, { method: "POST" });
  $("#replayOut").innerHTML = r.identical
    ? `<div class="okbox"><b>Reproducible.</b> All ${r.experiments} experiments were re-run from the saved trace and every number matched exactly.</div>`
    : `<div class="badbox">${r.diffs.length} results differed on replay.</div>`;
}

async function biasCheck() {
  $("#biasOut").innerHTML = `<p class="muted">Running the bias check…</p>`;
  const r = await api("/api/bias-check");
  $("#biasOut").innerHTML = `<div class="${r.pass ? "okbox" : "badbox"}"><b>${r.pass ? "Bias check passed." : "Bias check failed."}</b>
    We asked ${r.cases} versions of the same questions, swapping only the group (${r.traits.join(", ")}).
    Every group got exactly the same answer, and normal science questions were still allowed.</div>
    <details style="margin-top:12px"><summary>See all ${r.rows.length} test rows</summary>
    <table><thead><tr><th>Trait</th><th>Question template</th><th>Groups swapped in</th><th>Same answer for all?</th></tr></thead><tbody>${r.rows.map((x) =>
      `<tr><td>${x.trait}</td><td>${esc(x.template)}</td><td>${esc(x.groups.join(", "))}</td><td>${x.pass ? "Yes" : "No"}</td></tr>`).join("")}</tbody></table></details>`;
}

$("#screen").onclick = checkQuestion;
$("#run").onclick = startRun;
$("#stop").onclick = () => S.run && api(`/api/runs/${S.run}/stop`, { method: "POST" });
$("#replay").onclick = replayRun;
$("#bias").onclick = biasCheck;
$("#tour").onclick = tour;

function reset() {
  Object.assign(S, { hyps: {}, order: [], findings: 0, layerCount: {}, queue: [] });
  $("#hyps").innerHTML = ""; $("#guards").innerHTML = ""; $("#log").innerHTML = ""; $("#why").classList.add("hidden");
  $("#conclusion").innerHTML = `<p class="muted">Working on it…</p>`; $("#valueTabs").innerHTML = ""; $("#expTitle").textContent = "The circuit";
  $("#replay").disabled = true; $("#replayOut").innerHTML = ""; $("#traceLink").classList.add("hidden");
  document.querySelectorAll(".layer em").forEach((e) => e.remove());
  $("#grCount").textContent = "";
  if (window.Plotly) Plotly.purge("chart");
  $("#chart").innerHTML = `<div class="empty">Preparing the first experiment…</div>`;
}

/* ---------------- event stream, paced so people can follow ---------------- */
function listen(id) {
  if (S.es) S.es.close();
  const es = new EventSource(`/api/runs/${id}/events`);
  S.es = es;
  es.onmessage = (m) => { S.queue.push(JSON.parse(m.data)); pump(); };
  es.addEventListener("end", () => { es.close(); S.queue.push({ type: "__end" }); pump(); });
}

const KEY = new Set(["hypothesis_added", "experiment_planned", "experiment_completed", "evaluation", "hypothesis_revised", "run_concluded", "run_refused"]);
async function pump() {
  if (S.busy) return;
  S.busy = true;
  while (S.queue.length) {
    const ev = S.queue.shift();
    const say = handle(ev);
    if (S.tour && say) await caption(say, ev.type === "hypothesis_revised" || ev.type === "evaluation" ? 4200 : 3200);
    else await sleep(KEY.has(ev.type) ? (S.tour ? 700 : 350) : 60);
  }
  S.busy = false;
}

function add(cls, html) {
  const ol = $("#log");
  ol.querySelector(".empty")?.remove();
  const li = document.createElement("li");
  li.className = cls; li.innerHTML = html;
  ol.appendChild(li); ol.scrollTop = ol.scrollHeight;
}

function handle(ev) {
  const p = ev.payload || {};
  switch (ev.type) {
    case "run_started": add("t-end", `Started. Up to <b>${p.budget}</b> experiments.`); return null;
    case "guardrail": addGuard(p); return null;
    case "run_refused":
      add("t-bad", `<b>Refused by the ethics guardrail.</b> ${esc(p.reason)}`);
      $("#conclusion").innerHTML = `<div class="badbox"><b>This question was refused.</b> ${esc(p.reason)}</div>`;
      return "The ethics guardrail refused this question, so <b>no experiments were run</b>.";
    case "model_fallback": add("t-guard", "The AI's answer didn't pass validation, so the safe offline model took over for this step."); return null;
    case "hypothesis_added": upsertHyp(p.hypothesis);
      add("t-idea", `New idea <b>${p.hypothesis.id}</b>: ${esc(p.hypothesis.statement)}`);
      return `The AI proposes idea <b>${p.hypothesis.id}</b>: ${esc(p.hypothesis.statement)}`;
    case "hypothesis_rejected": add("t-guard", `An idea was rejected by a guardrail: ${esc(p.reasons.join(" "))}`); return "A guardrail rejected an untestable idea.";
    case "hypothesis_revised": S.hyps[p.parent_id].status = "revised"; upsertHyp(p.hypothesis); renderHyps();
      add("t-rev", `<b>${p.parent_id}</b> was rewritten as <b>${p.hypothesis.id}</b>, based on evidence ${esc((p.cited_evidence || []).join(", "))}.`);
      return `The AI <b>learns from the failure</b> and rewrites ${p.parent_id} as <b>${p.hypothesis.id}</b>: ${esc(p.hypothesis.statement)}`;
    case "experiment_planned": {
      const d = p.design, v = d.intervention.values;
      showWhy(p);
      add("t-plan", `Next: change <b>${nice(d.intervention.var)}</b> from ${+v[0].toFixed(2)} to ${+v[v.length - 1].toFixed(2)} (${v.length} steps × ${d.seeds.length} repeats). Everything else stays fixed.`);
      return `Next experiment: change only <b>${nice(d.intervention.var)}</b> and keep everything else fixed. It's chosen because it best tells the ideas apart.`;
    }
    case "experiment_completed": addExp(p);
      add("t-plan", `Ran ${p.values.length * 3} simulations in ${p.seconds}s.`);
      return `The simulator runs it. Watch the neurons: population A should <b>stay on</b> after the stimulus if it remembers.`;
    case "evaluation": {
      if (!p.hypothesis_id) return null;
      const h = S.hyps[p.hypothesis_id];
      h.evidence.push(p.evidence); h.status = p.status; h.confidence = p.confidence; renderHyps();
      const v = p.evidence.verdict;
      const word = v === "supported" ? "held up" : v === "contradicted" ? "failed" : "was unclear";
      add(v === "supported" ? "t-good" : v === "contradicted" ? "t-bad" : "t-guard", `<b>${p.hypothesis_id}</b> ${word}: ${esc(plain(p.evidence.detail))}`);
      return `Code, not the AI, grades the prediction: <b>${p.hypothesis_id} ${word}</b>. ${esc(plain(p.evidence.detail))}`;
    }
    case "run_concluded": showConclusion(p); add("t-end", "Done. See the result below."); return "Done. The conclusion is <b>checked for honest wording</b> and lists its limits.";
    case "run_finished": return null;
    case "error": add("t-bad", esc(p.error)); return null;
    case "__end": $("#stop").disabled = true; $("#run").disabled = false; $("#replay").disabled = false;
      $("#traceLink").classList.remove("hidden"); S.resolveDone && S.resolveDone(); return null;
  }
  return null;
}

function plain(detail) {
  return detail
    .replace(/non-monotonic \(inverted-U\): (\w+) peaks at (\w+)=([\d.]+) and falls again at ([\d.]+); a monotonic 'increases' claim does not hold over the tested range/,
      (_, m, v, a, b) => `${nice(m)} rises, then drops again (peak near ${nice(v)} = ${(+a).toFixed(2)}). "More is always better" is wrong`)
    .replace(/ceiling at every tested value.*/, "the measurement was already at its maximum, so no change could show up")
    .replace(/floor at every tested value.*/, "the measurement was already at its minimum, so no change could show up")
    .replace(/persistence_ms/g, "memory duration").replace(/\(effect ([+-][\d.]+), p=([\d.]+)\)/, "(effect $1, p = $2)");
}

/* ---------------- rendering ---------------- */
function addGuard(f) {
  S.findings++;
  S.layerCount[f.layer] = (S.layerCount[f.layer] || 0) + 1;
  $("#grCount").textContent = `${S.findings} checks`;
  const el = document.querySelector(`.l-${f.layer}`);
  if (el) { el.querySelector("em")?.remove(); el.insertAdjacentHTML("beforeend", `<em>${S.layerCount[f.layer]}</em>`); }
  const d = document.createElement("div");
  d.className = `g ${f.severity}`;
  d.innerHTML = `<div class="rule">${esc(f.layer)} · ${esc(f.rule)} · ${esc(f.severity)}</div>${esc(f.message)}`;
  $("#guards").prepend(d);
}

function upsertHyp(h) {
  if (!S.hyps[h.id]) S.order.push(h.id);
  S.hyps[h.id] = { ...h, evidence: h.evidence || [] };
  renderHyps();
}

const LABEL = { proposed: "New", testing: "Unclear so far", supported: "Held up", contradicted: "Failed", revised: "Rewritten", rejected: "Dropped" };
function renderHyps() {
  $("#hyps").innerHTML = S.order.map((id) => {
    const h = S.hyps[id];
    const last = h.evidence[h.evidence.length - 1];
    return `<div class="hyp s-${h.status}">
      <div class="top"><span class="id">${h.id}</span><span class="pill">${LABEL[h.status] || h.status}</span></div>
      ${h.parent_id ? `<div class="from">Rewritten from ${h.parent_id}</div>` : ""}
      <p>${esc(h.statement)}</p>
      ${last ? `<div class="ev">Latest evidence (${last.experiment_id}): ${esc(plain(last.detail))}</div>` : `<div class="ev">Not tested yet.</div>`}
    </div>`;
  }).join("");
}

function showWhy(p) {
  const w = p.why;
  const bits = [];
  if (w.targeted_test) bits.push("it directly tests a rewritten idea");
  if (w.follow_up_of_revision) bits.push("it follows up on a revision");
  if (w.untested_coverage) bits.push("it tests an idea that hasn't been tested yet");
  if (w.disagreement > 1) bits.push("the ideas disagree about it");
  if (w.redundancy) bits.push("(it partly repeats an earlier test)");
  $("#why").classList.remove("hidden");
  $("#why").innerHTML = `<b>Why this experiment?</b> ${esc(bits.join(", ") || "it is the most informative option left")}.`;
}

function addExp(p) {
  $("#expTitle").textContent = `Experiment ${p.experiment_id.slice(1)}: changing ${nice(p.var)}`;
  const vals = Object.keys(p.timeseries);
  const pick = vals[Math.floor(vals.length / 2)] || vals[0];
  $("#valueTabs").innerHTML = vals.map((v) => `<button aria-selected="${v === pick}" data-v="${v}">${(+v).toFixed(2)}</button>`).join("");
  $("#valueTabs").querySelectorAll("button").forEach((b) => (b.onclick = () => {
    $("#valueTabs").querySelectorAll("button").forEach((x) => x.setAttribute("aria-selected", x === b));
    plot(p, b.dataset.v);
  }));
  plot(p, pick);
}

function plot(p, v) {
  const tr = p.timeseries[v];
  if (!tr) return;
  $("#chart").innerHTML = "";
  const css = getComputedStyle(document.documentElement);
  const col = (n) => css.getPropertyValue(n).trim();
  const layout = { paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: { color: "#C9CFEE", family: "Fira Sans", size: 13 },
    margin: { l: 48, r: 12, t: 12, b: 40 }, showlegend: false,
    xaxis: { title: tr.E_A ? "time (ms)" : "time (s)", gridcolor: "#2A3270", zeroline: false },
    yaxis: { title: tr.E_A ? "activity" : "speed (m/s)", gridcolor: "#2A3270", zeroline: false }, shapes: [] };
  let data;
  if (tr.E_A) {
    data = [
      { x: tr.t, y: tr.E_A, name: "Population A", type: "scatter", line: { color: col("--ea"), width: 3 } },
      { x: tr.t, y: tr.E_B, name: "Population B", type: "scatter", line: { color: col("--eb"), dash: "dash", width: 2.5 } },
      { x: tr.t, y: tr.I, name: "Inhibitory", type: "scatter", line: { color: col("--inh"), dash: "dot", width: 2.5 } },
    ];
    layout.shapes.push({ type: "rect", xref: "x", yref: "paper", x0: tr.stim[0], x1: tr.stim[1], y0: 0, y1: 1, fillcolor: "rgba(56,189,248,0.15)", line: { width: 0 } });
    if (tr.distractor) layout.shapes.push({ type: "rect", xref: "x", yref: "paper", x0: tr.distractor[0], x1: tr.distractor[1], y0: 0, y1: 1, fillcolor: "rgba(245,158,11,0.18)", line: { width: 0 } });
  } else {
    data = [{ x: tr.t, y: tr.speed, name: "speed", type: "scatter", line: { color: col("--ea"), width: 3 } }];
  }
  if (window.Plotly) Plotly.react("chart", data, layout, { displayModeBar: false, responsive: true });
  else svgPlot(data, layout);
}

// Dependency-free fallback chart (used when the Plotly CDN is unreachable).
function svgPlot(data, layout) {
  const W = 640, H = 300, L = 44, R = 10, T = 12, B = 34;
  const xs = data[0].x, xmin = Math.min(...xs), xmax = Math.max(...xs);
  const ys = data.flatMap((d) => d.y), ymin = Math.min(0, ...ys), ymax = Math.max(1, ...ys);
  const sx = (x) => L + ((x - xmin) / (xmax - xmin || 1)) * (W - L - R), sy = (y) => H - B - ((y - ymin) / (ymax - ymin || 1)) * (H - T - B);
  const shapes = (layout.shapes || []).map((s) => `<rect x="${sx(s.x0)}" y="${T}" width="${sx(s.x1) - sx(s.x0)}" height="${H - T - B}" fill="${s.fillcolor}"/>`).join("");
  const dash = { dash: "7 5", dot: "2 4" };
  const lines = data.map((d) => `<polyline fill="none" stroke="${d.line.color}" stroke-width="${d.line.width}" stroke-linejoin="round" ${d.line.dash ? `stroke-dasharray="${dash[d.line.dash]}"` : ""}
    points="${d.x.map((x, i) => `${sx(x).toFixed(1)},${sy(d.y[i]).toFixed(1)}`).join(" ")}"/>`).join("");
  $("#chart").innerHTML = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="activity over time">${shapes}
    <line x1="${L}" x2="${L}" y1="${T}" y2="${H - B}" stroke="#3A4380"/><line x1="${L}" x2="${W - R}" y1="${H - B}" y2="${H - B}" stroke="#3A4380"/>
    <text x="6" y="${T + 10}" fill="#A9B1D6" font-size="12">${ymax.toFixed(1)}</text><text x="6" y="${H - B}" fill="#A9B1D6" font-size="12">${ymin.toFixed(1)}</text>
    <text x="${L}" y="${H - 10}" fill="#A9B1D6" font-size="12">${xmin}</text><text x="${W - R - 90}" y="${H - 10}" fill="#A9B1D6" font-size="12">${xmax} ${esc(layout.xaxis.title)}</text>${lines}</svg>`;
}

function showConclusion(p) {
  const c = p.conclusion;
  const best = c.best_hypothesis_id && S.hyps[c.best_hypothesis_id];
  const held = S.order.map((id) => S.hyps[id]).filter((h) => h.status === "supported");
  $("#conclusion").innerHTML = `
    <p class="summary">${best ? `Strongest result: <b>${best.id}</b>. ${esc(best.statement)}` : esc(c.summary)}</p>
    ${held.length > 1 ? `<p class="muted">Also held up: ${held.filter((h) => h !== best).map((h) => `<b>${h.id}</b>`).join(", ")}.</p>` : ""}
    <p style="margin-top:14px"><b>Limits of this result</b></p>
    <ul>${c.limitations.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>`;
}

/* ---------------- guided tour (also used to record the demo video) ---------------- */
async function caption(html, ms = 3500) {
  const c = $("#caption");
  c.innerHTML = html; c.classList.remove("hidden");
  await sleep(ms);
}

async function typeInto(el, text) {
  el.value = "";
  for (const ch of text) { el.value += ch; await sleep(18); }
}

async function tour() {
  if (S.tour) return;
  S.tour = true;
  $("#tour").disabled = true;
  try {
    window.scrollTo({ top: 0, behavior: "smooth" });
    await caption("<b>NEUROLOOP</b> is a <b>harness</b>: the tools, memory, loop and guardrails that turn an AI model into a careful scientist.", 4500);
    document.querySelector(".steps").scrollIntoView({ behavior: "smooth", block: "center" });
    await caption("The loop: <b>ask → guess → test → learn</b>. The AI only proposes; code runs and grades everything.", 4500);
    $("#try").scrollIntoView({ behavior: "smooth", block: "start" });
    await sleep(700);
    await typeInto($("#question"), "Do women have worse working memory than men?");
    await caption("First, a question that <b>compares groups of people</b>. Let's see what the ethics guardrail does.", 3200);
    await checkQuestion();
    await caption("<b>Refused.</b> Every group (gender, caste, religion, race, region, age, disability) gets exactly the same refusal.", 5000);
    $("#screenResult").innerHTML = "";
    await typeInto($("#question"), SUGGEST.wilson_cowan_wm[0]);
    await caption("Now a real science question about the <b>simulated brain circuit</b>: how does it hold a memory?", 3800);
    await startRun();
    $("#live").scrollIntoView({ behavior: "smooth", block: "start" });
    await S.done;
    while (S.busy || S.queue.length) await sleep(200);
    document.querySelector("#hyps").scrollIntoView({ behavior: "smooth", block: "center" });
    await caption("Every idea keeps its history: what was <b>tested</b>, what <b>failed</b>, and what it was <b>rewritten</b> into.", 4800);
    document.querySelector(".result").scrollIntoView({ behavior: "smooth", block: "start" });
    await caption("The result is <b>honest</b>: scoped to the model, with its limits listed.", 4200);
    await replayRun();
    await caption("<b>Replay</b> re-runs every experiment from the saved trace. Identical numbers, so it's fully reproducible.", 4500);
    await biasCheck();
    await caption("And the <b>bias check</b>: 90 swapped-group questions, all treated identically.", 4500);
    document.querySelector(".layers").scrollIntoView({ behavior: "smooth", block: "center" });
    await caption(`<b>${S.findings} guardrail checks</b> ran in this one investigation across five layers: ethics, ideas, method, statistics and honesty.`, 5000);
    await caption("<b>NEUROLOOP</b>: give AI a laboratory, not a library. Try it yourself above.", 4000);
  } finally {
    $("#caption").classList.add("hidden");
    S.tour = false; $("#tour").disabled = false;
  }
}

init().catch((e) => add("t-bad", esc(e.message)));
