// Injected into the live NEUROLOOP page. Draws branded cards, subtitles, chapter labels and highlights
// on top of the real app, using the app's own palette and fonts.
(() => {
  const css = `
  html { scrollbar-width: none; } ::-webkit-scrollbar { display: none; }
  .dz-card { position: fixed; inset: 0; z-index: 100; background: var(--g0); color: var(--text); padding: 64px 96px 150px;
    display: flex; flex-direction: column; justify-content: center; opacity: 0; transition: opacity .35s ease; font-family: var(--sans); }
  .dz-card.on { opacity: 1; }
  .dz-card .mark { position: absolute; top: 40px; left: 96px; font: 500 17px var(--mono); color: var(--fg); }
  .dz-card .kick { font: 500 15px var(--mono); color: var(--muted); letter-spacing: .04em; margin-bottom: 18px; text-transform: uppercase; }
  .dz-card h1 { font: 600 52px/1.15 var(--serif); color: var(--fg); margin: 0 0 34px; max-width: 980px; letter-spacing: -.01em; }
  .dz-card h1.xl { font-size: 92px; margin-bottom: 14px; }
  .dz-card .tag { font: 500 30px/1.3 var(--serif); color: var(--text); }
  .dz-r { opacity: 0; transform: translateY(8px); transition: opacity .45s ease, transform .45s ease; }
  .dz-r.on { opacity: 1; transform: none; }
  .dz-cols { display: grid; gap: 0; border-top: 1px solid var(--g2); }
  .dz-cols > div { padding: 20px 28px 0; border-left: 1px solid var(--g2); }
  .dz-cols > div:first-child { padding-left: 0; border-left: 0; }
  .dz-cols h3 { font: 600 24px var(--serif); color: var(--fg); margin: 0 0 8px; }
  .dz-cols p { font-size: 19px; line-height: 1.5; margin: 0; }
  .dz-cols .no { color: var(--bad); font: 500 15px var(--mono); margin-top: 10px; }
  .dz-cols .yes { color: var(--good); font: 500 15px var(--mono); margin-top: 10px; }
  .dz-stat { display: grid; grid-template-columns: auto 1fr; gap: 36px; align-items: center; margin-top: 8px; }
  .dz-stat .big { font: 600 140px/1 var(--serif); color: var(--fg); }
  .dz-stat p { font: 500 30px/1.35 var(--serif); color: var(--fg); margin: 0; max-width: 620px; }
  .dz-src { font: 14px var(--mono); color: var(--muted); margin-top: 18px; }
  .dz-who { margin-top: 40px; font-size: 20px; padding-top: 18px; border-top: 1px solid var(--g2); }
  .dz-who b { color: var(--fg); }
  .dz-loop { font: 500 19px var(--mono); color: var(--fg); padding: 16px 0; margin-bottom: 28px; border-top: 1px solid var(--g2); border-bottom: 1px solid var(--g2); }
  .dz-loop span { color: var(--muted); margin: 0 10px; }
  .dz-foot { position: absolute; left: 96px; right: 96px; bottom: 132px; font: 15px var(--mono); color: var(--muted); display: flex; justify-content: space-between; }
  .dz-sub { position: fixed; left: 50%; bottom: 30px; transform: translateX(-50%); width: min(1040px, calc(100vw - 80px)); z-index: 120;
    background: var(--g1); border: 1px solid var(--g3); border-radius: 8px; padding: 14px 22px; font: 400 22px/1.45 var(--sans); color: var(--fg);
    text-align: center; opacity: 0; transition: opacity .25s; }
  .dz-sub.on { opacity: 1; }
  .dz-chap { position: fixed; top: 0; left: 0; right: 0; height: 56px; z-index: 110; background: var(--g0); border-bottom: 1px solid var(--g2);
    display: flex; align-items: center; justify-content: space-between; padding: 0 120px; opacity: 0; transition: opacity .3s; }
  .dz-chap.on { opacity: 1; }
  .dz-chap .t { font: 600 17px var(--sans); color: var(--fg); }
  .dz-chap .t span { font: 500 15px var(--mono); color: var(--g0); background: var(--g4); border-radius: 4px; padding: 2px 7px; margin-right: 12px; }
  .dz-chap .w { font: 500 15px var(--mono); color: var(--muted); }
  .dz-hl { position: absolute; z-index: 90; border: 2.5px solid var(--g5); border-radius: 10px; pointer-events: none;
    transition: all .35s ease; opacity: 0; }
  .dz-hl.on { opacity: 1; }
  `;
  const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
  const sub = document.createElement("div"); sub.className = "dz-sub"; document.body.appendChild(sub);
  const chap = document.createElement("div"); chap.className = "dz-chap"; document.body.appendChild(chap);
  const hl = document.createElement("div"); hl.className = "dz-hl"; document.body.appendChild(hl);
  let card = null, subTimer = [];

  const SHOW = (t) => t.replace(/Neuro loop/g, "NEUROLOOP").replace(/seventy percent/g, "70%").replace(/ninety/g, "90")
    .replace(/Wilson Cowan/g, "Wilson–Cowan").replace(/Hypothesis one/g, "Hypothesis 1");

  const D = {
    card(html) {
      const old = card;
      card = document.createElement("div"); card.className = "dz-card"; card.innerHTML = html;
      document.body.appendChild(card);
      requestAnimationFrame(() => requestAnimationFrame(() => card.classList.add("on")));
      if (old) setTimeout(() => old.remove(), 400);
    },
    hideCard() { if (!card) return; const c = card; card = null; c.classList.remove("on"); setTimeout(() => c.remove(), 400); },
    reveal(i) { document.querySelectorAll(`.dz-card [data-s="${i}"]`).forEach((e, k) => setTimeout(() => e.classList.add("on"), k * 260)); },
    // Show the narration sentence by sentence, timed by length, and reveal card parts tagged with that sentence index.
    say(text, secs) {
      subTimer.forEach(clearTimeout); subTimer = [];
      const parts = text.match(/[^.?!]+[.?!]+/g).map((s) => s.trim());
      const total = parts.reduce((a, s) => a + s.length, 0);
      let t = 0;
      parts.forEach((s, i) => {
        subTimer.push(setTimeout(() => { sub.textContent = SHOW(s); sub.classList.add("on"); D.reveal(i); }, t * 1000));
        t += (s.length / total) * secs;
      });
      subTimer.push(setTimeout(() => sub.classList.remove("on"), secs * 1000 + 250));
    },
    chapter(n, label) { if (!label) { chap.classList.remove("on"); return; } chap.innerHTML = `<div class="t"><span>${n}</span>${label}</div><div class="w">neuroloop · live product</div>`; chap.classList.add("on"); },
    find(spec) {
      const [sel, text] = spec.split("|");
      const all = [...document.querySelectorAll(sel)];
      return text ? all.find((e) => e.textContent.includes(text)) : all[0];
    },
    hl(spec, pad = 8) {
      const el = D.find(spec); if (!el) { hl.classList.remove("on"); return false; }
      const r = el.getBoundingClientRect();
      Object.assign(hl.style, { left: `${r.left + scrollX - pad}px`, top: `${r.top + scrollY - pad}px`, width: `${r.width + 2 * pad}px`, height: `${r.height + 2 * pad}px` });
      hl.classList.add("on"); return true;
    },
    unhl() { hl.classList.remove("on"); },
    scrollTo(spec, offset = 84) {
      const el = D.find(spec); if (!el) return;
      window.scrollTo({ top: el.getBoundingClientRect().top + scrollY - offset, behavior: "smooth" });
    },
  };
  window.D = D;
})();
