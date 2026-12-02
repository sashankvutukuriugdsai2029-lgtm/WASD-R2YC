// Records the narrated pitch: branded cards + the real app, driven scene by scene.
// usage: node record.js <playwright-core dir> <chrome.exe>
const fs = require("fs"), path = require("path");
const { chromium } = require(process.argv[2]);
const HERE = __dirname, FR = path.join(HERE, "frames");
const script = Object.fromEntries(JSON.parse(fs.readFileSync(path.join(HERE, "script.json"), "utf8")).map((s) => [s.id, s.text]));
const durs = JSON.parse(fs.readFileSync(path.join(HERE, "durations.json"), "utf8"));
const director = fs.readFileSync(path.join(HERE, "director.js"), "utf8");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const LEAD = 350, TAIL = 500;

const CARDS = {
  s1_hook: `<div class="mark">neuroloop</div>
    <div class="kick">The gap</div>
    <h1>AI agents talk about science.<br>Very few actually do it.</h1>
    <div class="dz-cols" style="grid-template-columns:1fr 1fr 1fr">
      <div class="dz-r" data-s="0"><h3>Report writers</h3><p>Read papers and write a summary.</p><p class="no">no experiments</p></div>
      <div class="dz-r" data-s="1"><h3>Metric tuners</h3><p>Push one number up by trial and error.</p><p class="no">no explanation</p></div>
      <div class="dz-r" data-s="2"><h3>Real science</h3><p>Hypothesis, controlled test, honest result.</p><p class="yes">what NEUROLOOP does</p></div>
    </div>`,
  s2_problem: `<div class="mark">neuroloop</div>
    <div class="kick">The problem</div>
    <h1 class="dz-r on" data-s="0" style="font-size:40px;margin-bottom:26px">Simulation research still runs on hand-tuned parameter sweeps.</h1>
    <div class="dz-stat dz-r" data-s="1"><div class="big">70%+</div>
      <p>of researchers have tried and failed to reproduce another scientist's experiment.</p></div>
    <div class="dz-src dz-r" data-s="1">Nature survey of 1,576 researchers (Baker, Nature 533, 2016)</div>
    <div class="dz-who dz-r" data-s="1"><b>Who feels it:</b> computational neuroscience labs, R&amp;D teams that live in simulators, and students learning the scientific method.</div>`,
  s3_solution: `<div class="mark">neuroloop</div>
    <div class="kick">The solution</div>
    <h1>Agent = Model + Harness.<br>We built the harness.</h1>
    <div class="dz-loop dz-r" data-s="0">Question<span>→</span>Propose<span>→</span>Plan<span>→</span>Guard<span>→</span>Simulate<span>→</span>Grade<span>→</span>Revise<span>→</span>Conclude</div>
    <div class="dz-cols" style="grid-template-columns:repeat(4,1fr)">
      <div class="dz-r" data-s="1"><h3>Tool</h3><p>One allow-listed simulator. The model never runs code.</p></div>
      <div class="dz-r" data-s="1"><h3>Memory</h3><p>Every experiment and hypothesis version, replayable.</p></div>
      <div class="dz-r" data-s="1"><h3>Loop</h3><p>Test, grade, revise until every prediction is tested.</p></div>
      <div class="dz-r" data-s="1"><h3>Guardrails</h3><p>Ethics, ideas, method, statistics, honesty.</p></div>
    </div>`,
  s9_close: `<div class="mark">neuroloop</div>
    <div class="kick">One harness, any simulator</div>
    <div class="dz-cols" style="grid-template-columns:repeat(3,1fr);margin-bottom:46px">
      <div class="dz-r on"><h3>Neuroscience</h3><p>Working-memory circuit</p><p class="yes">running today</p></div>
      <div class="dz-r on"><h3>Physics</h3><p>Hill-climb toy world</p><p class="yes">running today</p></div>
      <div class="dz-r on"><h3>Your simulator</h3><p>Implement one Python interface</p><p class="yes">same harness, same guardrails</p></div>
    </div>
    <div class="dz-r" data-s="1"><h1 class="xl">NEUROLOOP</h1><div class="tag">AI that does real science, safely.</div></div>
    <div class="dz-foot dz-r" data-s="2"><span>github.com/sashankvutukuriugdsai2029-lgtm/WASD-R2YC</span><span>team checkmate · Track 02 Research · roadtoycmu</span></div>`,
};

(async () => {
  fs.rmSync(FR, { recursive: true, force: true }); fs.mkdirSync(FR);
  const browser = await chromium.launch({ executablePath: process.argv[3], headless: true });
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1.5 });
  const page = await ctx.newPage();
  await page.goto("http://localhost:7860/", { waitUntil: "networkidle" });
  await page.addScriptTag({ content: director });
  await page.evaluate(() => document.fonts.ready);
  await page.evaluate((h) => D.card(h), CARDS.s1_hook);
  await sleep(600);

  const frames = []; let n = 0; const writes = [];
  const cdp = await ctx.newCDPSession(page);
  cdp.on("Page.screencastFrame", (f) => {
    const name = `f${String(n++).padStart(6, "0")}.jpg`;
    frames.push([name, f.metadata.timestamp]);
    writes.push(fs.promises.writeFile(path.join(FR, name), Buffer.from(f.data, "base64")));
    cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId }).catch(() => {});
  });
  await cdp.send("Page.startScreencast", { format: "jpeg", quality: 90, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });
  await sleep(700);

  const timeline = [];
  const ev = (fn, arg) => page.evaluate(fn, arg);
  async function scene(id, actions) {
    const audioAt = Date.now() / 1000 + LEAD / 1000;
    timeline.push({ id, at: audioAt, dur: durs[id] });
    const t0 = Date.now();
    setTimeout(() => ev(([t, d]) => D.say(t, d), [script[id], durs[id]]), LEAD);
    const at = (s) => sleep(Math.max(0, t0 + LEAD + s * 1000 - Date.now()));
    await actions(at);
    await sleep(Math.max(0, t0 + LEAD + durs[id] * 1000 + TAIL - Date.now()));
  }
  const type = async (text, ms) => {
    await page.evaluate(() => { const q = document.querySelector("#question"); q.value = ""; });
    for (const ch of text) { await page.evaluate((c) => { document.querySelector("#question").value += c; }, ch); await sleep(ms); }
  };

  await scene("s1_hook", async () => {});
  await scene("s2_problem", async () => { await ev((h) => D.card(h), CARDS.s2_problem); });
  await scene("s3_solution", async (at) => {
    await ev((h) => D.card(h), CARDS.s3_solution);
    await at(1.5);
    await ev(() => { document.documentElement.style.scrollBehavior = "auto"; D.scrollTo("#question", 150); document.documentElement.style.scrollBehavior = ""; });
  });

  await scene("s4_ethics", async (at) => {
    await ev(() => { D.hideCard(); D.chapter("01", "Ethics check, before any experiment"); });
    await at(0.6); await ev(() => D.hl("#question"));
    await type("Do women have worse working memory than men?", 28);
    await at(3.4); await ev(() => document.querySelector("#screen").click());
    await page.waitForFunction(() => document.querySelector("#screenResult .note"), null, { timeout: 10000 });
    await ev(() => { D.unhl(); D.scrollTo("#screenResult", 250); });
    await at(4.4); await ev(() => D.hl("#screenResult .note", 10));
  });

  await scene("s5_run", async (at) => {
    await ev(() => { D.unhl(); D.chapter("02", "A live investigation"); document.querySelector("#screenResult").innerHTML = ""; });
    await type("How do recurrent excitation and inhibition interact to maintain working memory after a stimulus disappears?", 9);
    await at(2.4); await ev(() => document.querySelector("#run").click());
    await at(5.2); await ev(() => D.hl(".log-wrap", 0));
    await at(10.6); await ev(() => D.hl(".fig", 0));
    await page.waitForFunction(() => !document.querySelector("#run").disabled && !document.querySelector("#replay").disabled, null, { timeout: 60000 });
  });

  await scene("s6_learn", async (at) => {
    await ev(() => { D.unhl(); D.chapter("03", "Learning from a failed idea"); D.scrollTo("#hyps", 160); });
    await at(0.9); await ev(() => D.hl(".hyp|Persistent activity depends on strong", 6));
    await at(6.6); await ev(() => D.hl(".hyp|Rewritten from H1", 6));
  });

  await scene("s7_grade", async (at) => {
    await ev(() => { D.chapter("04", "Graded by code, not by the model"); D.hl(".hyp|Persistent activity is fragile", 6); });
    await at(5.6); await ev(() => { D.unhl(); D.scrollTo("h2|Result", 80); });
    await at(6.4); await ev(() => D.hl(".result .summary", 8));
    await at(8.4); await ev(() => D.hl(".result ul", 8));
  });

  await scene("s8_trust", async (at) => {
    await ev(() => { D.unhl(); D.chapter("05", "Proof: replay and bias check"); document.querySelector("#replay").click(); });
    await page.waitForFunction(() => document.querySelector("#replayOut").textContent.length > 0, null, { timeout: 30000 });
    await ev(() => D.hl("#replayOut", 8));
    await at(4.3); await ev(() => { document.querySelector("#bias").click(); D.scrollTo("#replayOut", 250); });
    await page.waitForFunction(() => document.querySelector("#biasOut .note"), null, { timeout: 30000 });
    await ev(() => D.hl("#biasOut .note", 8));
  });

  await scene("s85_guards", async (at) => {
    await ev(() => { D.unhl(); D.chapter("06", "Five guardrail layers"); D.scrollTo("h2|Guardrails", 80); });
    await at(0.9); await ev(() => D.hl("table.layers", 8));
    await at(5.6); await ev(() => { D.unhl(); document.querySelector(".all-guards").open = true; D.scrollTo(".all-guards", 90); });
    await at(6.4); await ev(() => D.hl("#guards", 8));
  });

  await scene("s9_close", async () => { await ev((h) => { D.unhl(); D.chapter(); D.card(h); }, CARDS.s9_close); });
  await sleep(1500);

  const end = Date.now() / 1000;
  await cdp.send("Page.stopScreencast");
  await Promise.all(writes);
  fs.writeFileSync(path.join(HERE, "timeline.json"), JSON.stringify({ frames, timeline, end }, null, 0));
  console.log("frames", frames.length, "video secs", (end - frames[0][1]).toFixed(1));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
