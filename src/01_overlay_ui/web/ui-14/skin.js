/* Course skin (ui-14): a calculator that turns into a Dan ~ REFORM ~ marathon
 * tracker.
 *
 * Data, all from overlay.js:
 *   __danSkinData(d)     the analysis landed (dan, DP, sublevel, palette)
 *   __danSkinMap(p)      a map was selected (md5)
 *   __danSkinCourse(p)   its timeline from course_data.py: note density and,
 *                        for a marathon, the stages with their judgement counts
 *   __danSkinPlay(p)     tosu's time, state, speed and judgement counts (~150 ms)
 *   __danSkinViz(...)    the 128-band spectrum from audio_service.py (pulses)
 *
 * Normal view: the dan's emblem with its sublevel marks (LOW −−, MID-LOW −,
 * MID, MID-HIGH +, HIGH ++, carrying the emblem's own effect), the map, MSD /
 * SR / BPM / length, and the note density with a playhead that moves every
 * frame between tosu's reports (Settings > Visual > Density Graph).
 *
 * Marathon view (while a Reform marathon is played or replayed): the accuracy of the stage
 * being played, computed from the judgement counts as osu!stable does
 * (300g = 300 = 100 %), each stage cut exactly at its last judgement; the
 * level it is played at (DanLevels.playedAt: what the accuracy is worth over or
 * under the course's dan, pulled toward 96 % for the
 * first ~150 notes, shown once it has held for 0.7 s); the clear ruler;
 * the stage's density; between stages that stage's result; pauses
 * marked where the song stopped and counted (only informative: they do not
 * change the result); at the end a results splash with every stage.  Both
 * views share one box: 560 x 176 compact, or 560 x 308 wide with L.
 *
 * Pulses: on the beats of the chart's own timing, at the subdivision the
 * music has there (every beat, half time or the bar), with their strength
 * from the audio (../beat/); without a timing, the song's kicks found
 * as the Pulse skin does.  The emblem swells (Settings > Music > Beat Pulse)
 * and the map behind it zooms, shows through more and lights up from the
 * borders (Background Pulse and its Intensity); only transforms and opacities
 * change.  The loop stops by itself when nothing moves.
 */
(() => {
  "use strict";

  const root = document.documentElement;
  const hud = document.getElementById("hud-14");
  if (!hud) return;
  const $ = (id) => document.getElementById(id);
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
  // "Reduce Motion" in the settings (never the Windows animation setting)
  const canAnimateNow = () => !document.documentElement.classList.contains("reduce-motion");
  const beatOn = () => root.dataset.pulseBeat !== "off";
  const bgOn = () => root.dataset.pulseBg !== "off";
  const EASE = "cubic-bezier(0.16, 1, 0.3, 1)";

  const nmWrap = $("nm-wrap"), nmEmb = $("nm-emb"), nmDan = $("nm-dan"), nmSub = $("nm-sub"), nmKick = $("nm-kick");
  const pfWrap = $("pf-wrap"), pfEmb = $("pf-emb"), finWrap = $("fin-wrap"), finEmb = $("fin-emb"), fin = $("cx-fin");
  const art = $("cx-art"), scrim = $("cx-scrim"), light = $("cx-light"), csMain = $("cs-main");

  // ── dans ─────────────────────────────────────────────────────────────────
  const { DAN, LOOK, QUINT, level, lvName, courseName, playedAt, image } = window.DanLevels;
  const BRAND = { a: "#ff6a3d", stops: "#19bdf0, #6a4ff0 30%, #ff2468 58%, #ff6a3d 78%, #ffbe78", fx: "shine" };
  function clearType(acc) {
    return acc >= 100 ? ["PERFECT", 1, "P"] : acc >= 98 ? ["HARD CLEAR", 1, "HC"] : acc >= 97 ? ["OVER CLEAR", 1, "OC"]
      : acc >= 96 ? ["CLEAR", 1, "C"] : ["NO CLEAR", 0, "✕"];
  }
  const fmt = (ms) => { const s = Math.max(0, Math.floor(ms / 1000)); return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`; };

  // colours of another mode, from the overlay's palette (rgb strings)
  const toRgb = (c) => { const m = String(c).match(/(\d+)\D+(\d+)\D+(\d+)/); return m ? [+m[1], +m[2], +m[3]] : null; };
  const hex = (c) => "#" + c.map((v) => v.toString(16).padStart(2, "0")).join("");
  const lum = ([r, g, b]) => (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
  const sat = ([r, g, b]) => { const mx = Math.max(r, g, b), mn = Math.min(r, g, b); return mx ? (mx - mn) / mx : 0; };
  const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
  function lookFromPalette(pal) {
    const cols = (pal || []).map(toRgb).filter(Boolean);
    if (!cols.length) return BRAND;
    let acc = cols[0];
    for (const c of cols) if (sat(c) * 0.7 + lum(c) * 0.5 > sat(acc) * 0.7 + lum(acc) * 0.5) acc = c;
    while (lum(acc) < 0.42) acc = mix(acc, [255, 255, 255], 0.18);
    const stops = cols.map((c, i) => `${hex(c)}${cols.length > 1 ? ` ${Math.round((i / (cols.length - 1)) * 100)}%` : ""}`);
    if (cols.length === 1) stops.push(`${hex(mix(cols[0], [255, 255, 255], 0.45))} 100%`);
    return { a: hex(acc), stops: stops.join(", "), fx: "shine" };
  }
  function paint(el, look) { el.style.setProperty("--a", look.a); el.style.setProperty("--stops", look.stops); }

  // ── emblem: image (Reform) or text (other modes), with the sublevel marks
  function setEmblem(el, spec) {
    const host = el.parentElement && el.parentElement.classList.contains("cx-embwrap") ? el.parentElement : el;
    paint(host, spec.look);
    el.dataset.fx = spec.fx || "shine";
    let body;
    if (spec.img) body = `<img src="${spec.img}" alt="">`;
    else {
      const t = String(spec.text || "?").trim() || "?";
      const esc = t.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
      body = `<span class="cx-etxt${/[Ͱ-Ͽ]/.test(t) ? " gk" : ""}" data-len="${Array.from(t).length}"><span class="o">${esc}</span><span class="f">${esc}</span></span>`;
    }
    const kinds = spec.q >= 0 ? QUINT[spec.q][2] : [];
    const marks = kinds.length ? `<span class="cx-marks"><span class="cx-ink">${kinds.map((k) => `<i class="cx-m ${k}"></i>`).join("")}</span></span>` : "";
    el.innerHTML = body + marks;
    host.classList.toggle("has-marks", kinds.length > 0);
  }
  const reformSpec = (lv) => ({ img: image(lv.i), look: LOOK[lv.i], q: lv.q, fx: LOOK[lv.i].fx });

  // Website "land": the emblem drops in bright and blurred, the glow flares, two rings
  function land(wrap) {
    if (!canAnimateNow()) return;
    const e = wrap.querySelector(".cx-emb"), g = wrap.querySelector(".cx-glow");
    e.animate([
      { transform: "scale(1.6)", filter: "blur(10px) brightness(2.6)", opacity: 0 },
      { transform: "scale(.9)", filter: "blur(0px) brightness(1.7)", opacity: 1, offset: 0.5 },
      { transform: "scale(1.04)", filter: "brightness(1.15)", offset: 0.75 },
      { transform: "scale(1)", filter: "none", opacity: 1 }], { duration: 720, easing: "ease-out" });
    g.animate([{ opacity: 1, transform: "scale(1.75)" }, { opacity: 0.26, transform: "scale(1)" }], { duration: 950, easing: EASE });
    wrap.querySelectorAll(".cx-ring").forEach((r, i) => r.animate(
      [{ opacity: 0.9, transform: "scale(.55)" }, { opacity: 0, transform: `scale(${2 + i * 0.6})` }],
      { duration: 700 + i * 120, delay: 60 + i * 110, easing: EASE, fill: "backwards" }));
  }
  function pop(wrap) {
    if (!canAnimateNow()) return;
    wrap.querySelector(".cx-emb").animate([{ transform: "scale(.82)", filter: "brightness(1.9)" }, { transform: "scale(1)", filter: "none" }],
      { duration: 420, easing: "cubic-bezier(.2,.9,.3,1.4)" });
    wrap.querySelector(".cx-ring").animate([{ opacity: 0.7, transform: "scale(.8)" }, { opacity: 0, transform: "scale(1.9)" }], { duration: 600, easing: EASE });
  }
  function ringOut(wrap, s) {
    if (!canAnimateNow()) return;
    wrap.querySelectorAll(".cx-ring")[1].animate([{ opacity: 0.75 * s, transform: "scale(.85)" }, { opacity: 0, transform: `scale(${(1.6 + 0.4 * s).toFixed(2)})` }],
      { duration: 620, easing: EASE });
  }
  function beat(wrap, k) {
    const e = wrap.querySelector(".cx-emb"), g = wrap.querySelector(".cx-glow");
    if (k < 0.004) {
      if (wrap.dataset.k === "0") return;
      wrap.dataset.k = "0"; e.style.transform = ""; g.style.opacity = ""; g.style.transform = ""; return;
    }
    wrap.dataset.k = "1";
    e.style.transform = `scale(${(1 + 0.07 * k).toFixed(4)})`;
    g.style.opacity = (0.26 + 0.55 * k).toFixed(3);
    g.style.transform = `scale(${(1 + 0.2 * k).toFixed(4)})`;
  }
  function swap(el, fn) { el.classList.add("cx-out"); setTimeout(() => { fn(); el.classList.remove("cx-out"); }, 180); }
  function rise(els, delay0) {
    els.forEach((el, i) => { el.classList.remove("cx-rise"); void el.offsetWidth; el.style.animationDelay = `${delay0 + i * 70}ms`; el.classList.add("cx-rise"); });
  }

  // ── note density graph ───────────────────────────────────────────────────
  // Drawn once into two layers (unplayed, played); each frame copies only the
  // played part up to the playhead.
  function stopsOf(s) {
    const parts = s.split(/,(?![^(]*\))/).map((x) => x.trim()).filter(Boolean);
    return parts.map((p, k) => {
      const m = p.match(/^(.*?)(?:\s+([\d.]+)%)?$/);
      return { c: m ? m[1] : p, o: m && m[2] != null ? +m[2] / 100 : parts.length > 1 ? k / (parts.length - 1) : 0 };
    });
  }
  const hexA = (h, a) => { const n = parseInt(String(h).slice(1, 7), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; };
  const DPR = () => Math.min(2, window.devicePixelRatio || 1);
  class Graph {
    constructor(cv, pad) { this.cv = cv; this.ctx = cv.getContext("2d"); this.pad = pad; this.reveal = 1; this.ok = false; }
    build(t0, t1) {
      if (!curve) { this.ok = false; return; }
      const d = DPR(), cw = this.cv.clientWidth, ch = this.cv.clientHeight;
      if (!cw || !ch) { this.ok = false; return; }
      const W = Math.round(cw * d), H = Math.round(ch * d);
      this.cv.width = W; this.cv.height = H;
      this.t0 = t0; this.t1 = t1; this.d = d; this.range = [t0, t1];
      const pad = this.pad * d;
      let max = 8;
      for (let k = Math.max(0, Math.floor(t0 / STEP)); k <= t1 / STEP && k < curve.length; k++) max = Math.max(max, curve[k]);
      max *= 1.1;
      const ys = new Float32Array(W + 1);
      for (let x = 0; x <= W; x++) ys[x] = H - pad - (nps(t0 + (x / W) * (t1 - t0)) / max) * (H - pad * 2);
      this.ys = ys;
      const look = D.look, mk = () => { const c = document.createElement("canvas"); c.width = W; c.height = H; return c; };
      const path = (g) => { g.beginPath(); g.moveTo(0, ys[0]); for (let x = 1; x <= W; x++) g.lineTo(x, ys[x]); };
      this.dim = mk(); let g = this.dim.getContext("2d");
      for (const [bs, be] of course.breaks || []) {
        if (be < t0 || bs > t1) continue;
        const x0 = ((bs - t0) / (t1 - t0)) * W, x1 = ((be - t0) / (t1 - t0)) * W;
        g.fillStyle = "rgba(255,255,255,.03)"; g.fillRect(x0, 0, x1 - x0, H);
      }
      path(g); g.lineTo(W, H); g.lineTo(0, H); g.closePath(); g.fillStyle = "rgba(255,255,255,.06)"; g.fill();
      // a soft dark edge under the line: it reads on a bright picture too
      g.lineJoin = "round";
      path(g); g.strokeStyle = "rgba(5,10,24,.34)"; g.lineWidth = 3.4 * d; g.stroke();
      path(g); g.strokeStyle = "rgba(238,242,250,.46)"; g.lineWidth = 1.3 * d; g.stroke();
      this.lit = mk(); g = this.lit.getContext("2d");
      const fill = g.createLinearGradient(0, 0, 0, H);
      fill.addColorStop(0, hexA(look.a, 0.38)); fill.addColorStop(1, hexA(look.a, 0));
      path(g); g.lineTo(W, H); g.lineTo(0, H); g.closePath(); g.fillStyle = fill; g.fill();
      const line = g.createLinearGradient(0, 0, W, 0);
      for (const s of stopsOf(look.stops)) { try { line.addColorStop(clamp(s.o, 0, 1), s.c); } catch (_) { } }
      path(g); g.strokeStyle = line; g.lineWidth = 1.7 * d; g.lineJoin = "round"; g.stroke();
      this.lastX = -1; this.ok = true;
    }
    draw(ms, force) {
      if (!this.ok) return;
      const W = this.cv.width, H = this.cv.height, d = this.d, g = this.ctx;
      const x = clamp(((ms - this.t0) / (this.t1 - this.t0)) * W, 0, W);
      const rw = Math.round(W * this.reveal);
      if (!force && this.reveal >= 1 && Math.abs(x - this.lastX) < 0.25) return;
      this.lastX = x;
      g.clearRect(0, 0, W, H);
      if (rw > 0) g.drawImage(this.dim, 0, 0, rw, H, 0, 0, rw, H);
      const lx = Math.min(x, rw);
      if (lx >= 1) g.drawImage(this.lit, 0, 0, lx, H, 0, 0, lx, H);
      // pauses: a red line where the song stopped
      const marks = this.marks ? this.marks() : null;
      if (marks && marks.length) {
        g.fillStyle = "rgba(255,90,106,.95)";
        for (const m of marks) {
          if (m < this.t0 || m > this.t1) continue;
          const mx = Math.round(((m - this.t0) / (this.t1 - this.t0)) * W);
          g.fillRect(mx - d * 0.75, 0, d * 1.5, H);
          g.beginPath(); g.arc(mx, 3.5 * d, 3 * d, 0, Math.PI * 2); g.fill();
        }
      }
      if (ms <= this.t0 || ms >= this.t1 || x > rw) return;
      const y = this.ys[Math.round(x)];
      g.fillStyle = "rgba(255,255,255,.6)"; g.fillRect(Math.round(x), 0, d, H);
      g.beginPath(); g.arc(x, y, 2.6 * d, 0, Math.PI * 2);
      g.fillStyle = "#fff"; g.shadowColor = D.look.a; g.shadowBlur = 10 * d; g.fill(); g.shadowBlur = 0;
    }
  }
  const nmGraph = new Graph($("nm-graph"), 3);
  const csGraph = new Graph($("cs-graph"), 4);
  csGraph.marks = nmGraph.marks = () => (P ? P.pauses.map((p) => p.ms) : null);

  // ── state ────────────────────────────────────────────────────────────────
  const D = { ready: false, reform: false, dp: 0, look: BRAND, spec: null, title: "", key: "" };   // the analysis
  let mapMd5 = "", course = null, curve = null, STEP = 100, G = 0;   // G: changes with every map
  let courseOn = false, leftAt = 0;
  // the song's clock and its beats (../beat/): pulses come through onPulse
  const beatGrid = window.BeatGrid.create({
    offsetMs: () => offsetMs(), dataset: hud.dataset,
    onPulse: (b) => {
      decay = b.decay; lightGain = b.light;
      kick = Math.max(kick, b.s);
      if (b.ring && beatOn()) ringOut(courseOn ? pfWrap : nmWrap, b.s);
    },
  });
  const CLK = beatGrid.clock, songNow = beatGrid.songNow;
  // the drops of the song: a puff of dots from below, and the emblem swells
  const drops = window.Drops.create({
    before: $("cx-nm"), offsetMs: () => offsetMs(), wake: () => wake(),
    look: () => stopsOf((D.look || BRAND).stops).map((s) => s.c),
    onDrop: (s) => {
      const wrap = courseOn ? pfWrap : nmWrap;
      decay = 0.32; lightGain = 1;
      kick = Math.max(kick, s);
      ringOut(wrap, s);
      wrap.querySelector(".cx-emb").animate(
        [{ transform: "scale(1)" }, { transform: `scale(${(1 + 0.14 * s).toFixed(3)})`, offset: 0.28 }, { transform: "scale(1)" }],
        { duration: 640, easing: EASE });
    },
  });
  let P = null;   // the play in progress (marathon bookkeeping)

  const nps = (t) => {
    if (!curve) return 0;
    const f = t / STEP, k = Math.floor(f);
    if (k < 0 || k >= curve.length - 1) return 0;
    return curve[k] + (curve[k + 1] - curve[k]) * (f - k);
  };
  // where the playhead goes: only while playing (the menus play a preview);
  // after a finished marathon the whole chart is lit
  function drawMs() {
    if (CLK.state === 2) return songNow();
    if (courseOn && V.phase === "summary") return 1e12;
    return -1e9;
  }
  const stages = () => (course && course.stages) || [];

  // ── analysing: grey emblems pass by until the result lands ───────────────
  const IDLE = { a: "#8d97ad", stops: "#8d97ad, #eef2fa" };
  const nmStats = hud.querySelector(".nm-stats"), statEls = [...nmStats.querySelectorAll("b")];
  let scanning = false, scanTimer = 0, ghosts = null, lastData = null;
  function startScan() {
    if (scanning) return;
    scanning = true;
    nmDan.className = "nm-dan cx-shimmer"; nmDan.textContent = "ANALYZING"; nmDan.dataset.len = "l"; nmDan.style.fontSize = "";
    nmKick.textContent = D.cat || "DanOverlay";
    paint(hud, IDLE); paint(nmWrap, IDLE);
    nmWrap.classList.remove("has-marks");
    // the numbers of the map before are not this one's (what is counting down stays)
    for (const el of statEls) if (/\d/.test(el.textContent) && !el.dataset.live) { el.dataset.was = el.textContent; el.textContent = el.textContent.replace(/\d+/g, "--"); }
    drops.fade();                                 // the last result's dots are not this map's
    if (!ghosts) ghosts = Array.from({ length: 20 }, (_, i) => { const g = new Image(); g.src = image(i); return g; });
    const two = [0, 1].map(() => { const g = document.createElement("span"); g.className = "nm-ghost"; return g; });
    nmEmb.replaceChildren(...two);
    let i = Math.floor(Math.random() * 20), k = 0;
    // one melts into the next
    const next = () => {
      i = (i + 3) % 20; k ^= 1;
      const on = two[k], off = two[k ^ 1], src = `url("${new URL(image(i), location.href).href}")`;
      on.style.webkitMaskImage = src; on.style.maskImage = src;
      on.style.opacity = 0.8; off.style.opacity = 0;
      if (!canAnimateNow()) return;
      on.animate([{ opacity: 0, transform: "scale(.94)" }, { opacity: 0.8, transform: "none" }], { duration: 200, easing: "ease-out" });
      off.animate([{ opacity: 0.8, transform: "none" }, { opacity: 0, transform: "scale(1.04)" }], { duration: 200, easing: "ease-out" });
    };
    next();
    clearInterval(scanTimer);
    scanTimer = setInterval(next, 260);
  }
  function stopScan() { scanning = false; clearInterval(scanTimer); }
  new MutationObserver(() => {
    if (hud.classList.contains("is-computing")) startScan();
    else if (scanning) {                          // it ended without a result: back to the last one
      for (const el of statEls) if (el.dataset.was && !/\d/.test(el.textContent)) el.textContent = el.dataset.was;
      if (lastData) window.__danSkinData(lastData); else stopScan();
    }
    fitDan();
  }).observe(hud, { attributes: true, attributeFilter: ["class"] });

  // wide: a name longer than its room is made smaller, never cut
  let danFit = "";
  function fitDan() {
    const wide = hud.classList.contains("expanded"), key = `${wide}|${scanning}|${nmDan.textContent}`;
    if (key === danFit) return;
    danFit = key;
    nmDan.style.fontSize = "";
    if (!wide || scanning) return;
    const room = nmDan.clientWidth, need = nmDan.scrollWidth;
    if (need > room + 1) nmDan.style.fontSize = `${Math.floor(parseFloat(getComputedStyle(nmDan).fontSize) * room / need * 2) / 2}px`;
  }
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { danFit = ""; fitDan(); });

  // a number climbs to its value; something else writing there takes over
  function climb(el, delay) {
    const text = el.textContent, m = text.match(/^(\d+(?:\.(\d+))?)(\D*)$/);
    if (!m || !canAnimateNow() || el.dataset.live) return;
    const to = +m[1], dec = (m[2] || "").length, t0 = performance.now() + delay;
    let mine = text;
    const step = (t) => {
      if (el.textContent !== mine) return;
      const u = clamp((t - t0) / 520, 0, 1);
      mine = u < 1 ? (to * (1 - (1 - u) ** 4)).toFixed(dec) + m[3] : text;
      el.textContent = mine;
      if (u < 1) requestAnimationFrame(step);
    };
    step(performance.now());
  }
  // the result lands: colours, the name opens, the marks one by one, the numbers climb
  function reveal(wide) {
    if (!canAnimateNow()) return;
    nmDan.animate([{ clipPath: wide ? "inset(-8% 50%)" : "inset(-8% 100% -8% 0)" }, { clipPath: "inset(-8% -2%)" }], { duration: 560, easing: EASE });
    nmSub.parentElement.animate([{ opacity: 0, transform: "translateY(5px)" }, { opacity: 1, transform: "none" }], { duration: 420, delay: 160, easing: EASE, fill: "backwards" });
    nmEmb.querySelectorAll(".cx-m").forEach((m, i) => m.animate(
      [{ transform: "scale(0)" }, { transform: "scale(1.5)", offset: 0.6 }, { transform: "none" }], { duration: 340, delay: 320 + i * 130, easing: "ease-out", fill: "backwards" }));
    statEls.forEach((el, i) => climb(el, i * 50));
    if (!courseOn) drops.pop(nmWrap.offsetLeft + nmWrap.offsetWidth / 2, nmWrap.offsetTop + nmWrap.offsetHeight / 2, nmWrap.offsetWidth * 0.8);
  }

  window.__danSkinData = (d) => {
    if (!d) return;
    const wasScanning = scanning;
    lastData = d;
    stopScan();
    const cat = String(d.category || "");
    const label = String(d.reformLabel || "");
    const count = Number(d.tierCount) || 0;
    const q = count >= 1 && count <= 5 ? count - 1 : -1;
    D.dp = Number(d.dp) || 0;
    D.reform = !!label;
    D.cat = cat.replace(/\s*4K$/, " 4K");
    let spec;
    if (D.reform) {
      const lv = level(D.dp);
      spec = reformSpec({ i: lv.i, q });
      D.look = LOOK[lv.i];
      D.title = lv.i < 10 ? courseName(lv.i) : DAN[lv.i].toUpperCase();
    } else {
      D.look = lookFromPalette(d.palette);
      spec = { text: d.symbol, look: D.look, q, fx: "shine" };
      D.title = String(d.danTitle || "").toUpperCase();
    }
    D.spec = spec;
    paint(hud, D.look);
    setEmblem(nmEmb, spec);
    nmDan.className = "nm-dan cx-grad";
    nmDan.textContent = D.title || "—";
    const n = Array.from(nmDan.textContent).length;
    if (n > 13) nmDan.dataset.len = "l"; else if (n > 9) nmDan.dataset.len = "m"; else delete nmDan.dataset.len;
    fitDan();
    nmSub.textContent = String(d.tierName || "").toUpperCase() || "—";
    nmKick.textContent = `${cat.replace(/\s*4K$/, " 4K") || "DanOverlay"} · `;
    // the type of a rice chart; a long-note course is graded on something else
    const type = /\bLN\b/.test(cat) ? "" : String(d.chartType || "");
    if (type) nmKick.appendChild(document.createElement("b")).textContent = type;
    else nmKick.append("estimated dan");
    const key = `${D.title}|${cat}|${q}`;
    if (wasScanning || key !== D.key) land(nmWrap);
    if (wasScanning) reveal(hud.classList.contains("expanded"));
    D.key = key;
    D.ready = true;
    if (nmGraph.ok || curve) buildNormalGraph(false);
    if (courseOn) refreshCourseLook();
    maybeEnterCourse();
  };

  // ── a map was selected ───────────────────────────────────────────────────
  window.__danSkinMap = (p) => {
    mapRate = Number(p && p.mod_speed) || 1;
    const md5 = String((p && p.md5) || "");
    if (md5 && md5 === mapMd5) return;          // same chart (a mod change re-sends it)
    mapMd5 = md5;
    G++;
    course = null; curve = null; beatGrid.reset(); drops.setChart(null);
    nmGraph.ok = false; csGraph.ok = false;
    const cv = $("nm-graph"); cv.getContext("2d").clearRect(0, 0, cv.width, cv.height);
    hud.classList.remove("no-chart");
    hideFinal();
    P = null;
    splash.hide();
    if (courseOn) exitCourse();
  };

  // ── the difficulty's name: a long one runs through its room in a loop ─────
  const diffBox = $("nm-diff"), diffRun = $("nm-run"), diffSrc = $("nm-diff-src"), artistEl = hud.querySelector(".nm-artist");
  let diffFit = "";
  function fitDiff() {
    const t = diffSrc.textContent.trim();
    $("nm-dot").hidden = !t || !artistEl.textContent.trim();
    if (!diffRun.firstChild || diffRun.firstChild.textContent !== t) {
      diffRun.textContent = "";
      diffRun.appendChild(document.createElement("span")).textContent = t;
      diffFit = "";
    }
    // layout sizes (offset/client), so Locked mode's CSS zoom does not matter
    const first = diffRun.firstChild, w = first.offsetWidth, room = diffBox.parentElement.clientWidth
      - artistEl.offsetWidth - $("nm-dot").offsetWidth - ($("nm-dot").hidden ? 0 : 8);
    const long = !!t && w > room + 1, fit = `${long}|${w}`;
    if (fit === diffFit) return;                 // still right: the loop does not restart
    diffFit = fit;
    diffBox.classList.toggle("scroll", long);
    while (diffRun.children.length > 1) diffRun.lastChild.remove();
    if (!long) return;
    const copy = first.cloneNode(true);
    copy.setAttribute("aria-hidden", "true");
    diffRun.appendChild(copy);
    const dist = w + (parseFloat(getComputedStyle(diffRun).columnGap) || 28);
    diffBox.style.setProperty("--dist", `${dist.toFixed(1)}px`);
    diffBox.style.setProperty("--dur", `${Math.max(4, dist / 30).toFixed(2)}s`);
  }
  for (const el of [diffSrc, artistEl]) new MutationObserver(fitDiff).observe(el, { childList: true, characterData: true, subtree: true });
  new ResizeObserver(fitDiff).observe(diffBox.parentElement);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(fitDiff);

  // ── the chart's timeline (course_data.py) ────────────────────────────────
  window.__danSkinCourse = (p) => {
    if (!p) return;
    if (p.md5 && mapMd5 && p.md5 !== mapMd5) return;
    course = p;
    drops.setChart(p);
    if (!p.available || !Array.isArray(p.nps)) {
      curve = null;
      hud.classList.add("no-chart");
      return;
    }
    hud.classList.remove("no-chart");
    STEP = Number(p.step_ms) || 100;
    curve = Float32Array.from(p.nps, (v) => v / 10);
    beatGrid.setChart(p);
    // a play that started before the timeline arrived restarts its bookkeeping
    if (P && P.st.length !== stages().length) P = null;
    buildNormalGraph(true);
    maybeEnterCourse();
  };

  function buildNormalGraph(wipe) {
    if (!curve || !course) return;
    nmGraph.build((course.first_ms || 0) - 1000, (course.last_ms || 0) + 1000);
    if (!wipe || !canAnimateNow()) { nmGraph.reveal = 1; nmGraph.draw(drawMs(), true); return; }
    const g = G, t0 = performance.now();
    nmGraph.reveal = 0;
    const step = (t) => {
      if (g !== G) return;
      nmGraph.reveal = Math.min(1, (t - t0) / 700);
      nmGraph.draw(drawMs(), true);
      if (nmGraph.reveal < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
  new ResizeObserver(() => { if (curve && !courseOn) buildNormalGraph(false); }).observe($("nm-graph"));

  // ── marathon view ────────────────────────────────────────────────────────
  // It takes over when a play (or a replay) of a marathon starts; while it is
  // only selected, the calculator stays
  function maybeEnterCourse() {
    if (courseOn || CLK.state !== 2 || !D.ready || !course || !course.marathon || scanning) return;
    enterCourse();
  }
  function courseLevel() { return D.reform ? level(D.dp) : null; }
  function refreshCourseLook() {
    $("cs-name").textContent = D.reform ? courseName(level(D.dp).i) : (D.title || "COURSE");
  }
  function enterCourse() {
    courseOn = true;
    root.dataset.course = "on";
    hud.dataset.view = "course";
    $("cx-cs").removeAttribute("aria-hidden");
    refreshCourseLook();
    const st = stages();
    hud.style.setProperty("--n", st.length);
    $("cs-stages").innerHTML = st.map((s, k) => `<div class="sg" id="sg${k}"><span class="bar"><b></b></span><div class="t"><span class="n">STAGE ${k + 1}</span><span class="v">—</span></div></div>`).join("");
    const R = $("cs-ruler");
    R.querySelectorAll(".tk,.tl").forEach((e) => e.remove());
    for (const [v, t] of [[96, "CLEAR"], [97, "OC"], [98, "HC"], [100, "PERFECT"]]) {
      const x = ((v - 94) / 6) * 100;
      R.insertAdjacentHTML("beforeend", `<div class="tk" style="left:${x}%"></div><div class="tl" data-v="${v}" style="left:${Math.min(x, 95)}%">${t}</div>`);
    }
    resetCourseView();
    rise(Array.from($("cx-cs").children), 180);
    setTimeout(() => land(pfWrap), 420);
    wake();
  }
  function exitCourse() {
    courseOn = false;
    root.dataset.course = "off";
    hud.dataset.view = "normal";
    $("cx-cs").setAttribute("aria-hidden", "true");
    if (curve) buildNormalGraph(false);          // the window may have changed size meanwhile
  }
  // the course's own level on the emblem, no stage played yet
  function resetPerf() {
    const lv = courseLevel();
    if (lv) { setEmblem(pfEmb, reformSpec(lv)); $("cs-perf").textContent = lvName(lv); }
    else { setEmblem(pfEmb, D.spec || { text: "?", look: D.look, q: -1 }); $("cs-perf").textContent = "—"; }
    V.perfKey = lv ? lv.key : null; V.candSince = 0;
  }
  // what the marathon view shows (P keeps the play's numbers)
  const V = { phase: "ready", view: -1, card: -1, cardUntil: 0, resultAcc: 0, accShown: 0, accTarget: 0, accStage: -1, perfKey: null, candSince: 0 };
  function resetCourseView() {
    Object.assign(V, { phase: "ready", card: -1, cardUntil: 0, resultAcc: 0, accShown: 0, accTarget: 0, accStage: -1 });
    V.view = -1;
    resetPerf();
    setView(0, true);
    renderCourse(performance.now(), drawMs());
  }
  function setView(k, now) {
    if (V.view === k) return;
    V.view = k;
    const cv = $("cs-graph"), st = stages();
    const build = () => {
      if (k === "all") csGraph.build(st[0].start - 1000, st[st.length - 1].end + 1000);
      else if (st[k]) csGraph.build(st[k].start - 1200, st[k].end + 1200);
      csGraph.draw(drawMs(), true);
      cv.style.opacity = 1;
    };
    if (now || !canAnimateNow()) build(); else { cv.style.opacity = 0; setTimeout(build, 200); }
  }
  new ResizeObserver(() => { if (courseOn && V.view !== -1) { const v = V.view; V.view = -1; setView(v, true); } }).observe($("cs-graph"));

  const perfLevel = (acc, n) => playedAt(D.dp, acc, n);
  function setVerdict(acc, sub) {
    const v = $("cs-verdict"), [ct, ok] = clearType(acc);
    v.textContent = ct; v.className = `cs-verdict ${ok ? "cx-grad" : "bad"}`;
    $("cs-vsub").textContent = sub;
  }
  function curStage() {
    if (!P) return 0;
    const k = P.st.findIndex((s) => !s.done);
    return k < 0 ? P.st.length - 1 : k;
  }

  // ── the play: judgement counts → accuracy per stage ──────────────────────
  // stable: 300g and 300 are 300, 200, 100, 50, miss; acc = Σ / (300·N)
  // A play the page joins late (OBS opened, page reloaded mid-course): tosu's
  // counts run from the start of the play, so the stages already over cannot
  // be told apart — they stay unknown ("—") instead of showing made-up
  // numbers; the stage in progress is measured from now; the overall result
  // (all counts from the start) stays exact.
  function newPlay(lazer, N = 0, W = 0) {
    const st = stages();
    P = { lazer: !!lazer, N, W, st: st.map(() => ({ n0: 0, w0: 0, done: false, acc: 0, n: 0, unknown: false })),
      finShown: false, results: false, pauses: [], paused: false };
    if (N > 0 && st.length) {
      const B = bounds();
      let k = 0;
      while (k < B.length - 1 && N >= B[k]) { P.st[k].done = true; P.st[k].unknown = true; k++; }
      P.st[k].n0 = N; P.st[k].w0 = W;
      P.st[k].partial = N - (k ? B[k - 1] : 0) > 40;
    }
    if (courseOn) resetCourseView();
    hideFinal();
  }
  function bounds() {
    let c = 0;
    return stages().map((s) => (c += (P && P.lazer ? s.n_lazer : s.n)));
  }
  function onHits(h, lazer) {
    const n = (k) => Number(h[k]) || 0;
    const N = n("geki") + n("300") + n("katu") + n("100") + n("50") + n("0");
    const W = 300 * (n("geki") + n("300")) + 200 * n("katu") + 100 * n("100") + 50 * n("50");
    if (!P) { P = null; newPlay(lazer, N, W); }
    else if (N < P.N) newPlay(lazer);           // a retry starts the counts again
    P.lazer = !!lazer;
    P.N = N; P.W = W;
    if (!courseOn) return;
    const B = bounds();
    let k = curStage();
    // a stage ends on its last judgement (the break that follows holds the counts there)
    while (k < B.length && !P.st[k].done && N >= B[k]) {
      const s = P.st[k];
      s.done = true;
      if (N - B[k] > 40 && k < B.length - 1) {
        // this report came long after the stage's end: its own counts are lost
        s.unknown = true;
      } else {
        s.n = N - s.n0;
        s.acc = s.n > 0 ? ((W - s.w0) / (300 * s.n)) * 100 : 0;
      }
      if (P.st[k + 1]) { P.st[k + 1].n0 = N; P.st[k + 1].w0 = W; P.st[k + 1].partial = N - B[k] > 40; }
      stageDone(k);
      k++;
    }
    tick();
  }
  function stageAcc() {
    const k = curStage(), s = P && P.st[k];
    if (!s || s.done) return { n: 0, acc: 0 };
    const n = P.N - s.n0;
    return { n, acc: n > 0 ? ((P.W - s.w0) / (300 * n)) * 100 : 0 };
  }
  function stageDone(k) {
    const s = P.st[k];
    if (s.unknown && k < P.st.length - 1) return;   // nothing to show for it
    if (k < P.st.length - 1) {
      // the main row shows this stage's result during the rest
      V.phase = "break"; V.card = k; V.resultAcc = s.acc; V.cardUntil = performance.now() + 2600;
      const lv = D.reform ? perfLevel(s.acc, s.n) : null;
      swap(csMain, () => {
        $("cs-acc").innerHTML = `${s.acc.toFixed(2)}<small>%</small>`;
        if (lv) { $("cs-perf").textContent = lvName(lv); setEmblem(pfEmb, reformSpec(lv)); V.perfKey = lv.key; }
        setVerdict(s.acc, `STAGE ${k + 1} RESULT`);
        land(pfWrap);
      });
    } else {
      setTimeout(showSummary, 450);
    }
  }
  // the whole course: every count since the play started (exact even when the
  // page joined late)
  function overall() {
    return { n: P.N, acc: P.N ? (P.W / (300 * P.N)) * 100 : 0 };
  }
  // the accuracy alone decides; pauses are only counted
  function courseResult(acc) {
    const [, ok] = clearType(acc);
    return ok ? { word: "CLEARED", sub: "COURSE CLEARED", cls: "" } : { word: "NOT CLEARED", sub: "COURSE FAILED", cls: "pz" };
  }
  function showSummary() {
    if (!P || !courseOn) return;
    const o = overall(), r = courseResult(o.acc), lv = D.reform ? perfLevel(o.acc, o.n) : null;
    V.phase = "summary"; V.card = -1; V.resultAcc = o.acc;
    swap($("cs-status"), () => {
      const s = $("cs-status");
      s.innerHTML = `<span class="${r.cls}">${r.word}</span> · OVERALL${pauseTag(pauseCount())}`;
      s.dataset.line = "";
    });
    swap(csMain, () => {
      $("cs-acc").innerHTML = `${o.acc.toFixed(2)}<small>%</small>`;
      if (lv) { $("cs-perf").textContent = lvName(lv); setEmblem(pfEmb, reformSpec(lv)); V.perfKey = lv.key; }
      setVerdict(o.acc, r.sub);
      land(pfWrap);
    });
    setView("all");
    setTimeout(showFinal, 600);
  }

  // ── the end of a play: result and the dan it was played at (../result/) ──
  // Marathons in the course view have their own, with every stage (showFinal)
  const splash = window.ResultSplash.create(hud);
  window.__danSkinResult = (r) => {
    if (courseOn) return;
    const map = D.ready && !scanning ? { ...D.spec, title: D.title, sub: nmSub.textContent, reform: D.reform, dp: D.dp } : null;
    splash.show({ ...r, map });
  };
  function followResult(p) {
    const state = Number(p.game_state) || 0;
    if (state === 2) splash.hide();
    else if (state === 7) splash.update(window.ResultSplash.percent(p.results_accuracy));
    else splash.leave();
  }

  // ── results splash: once per course ──────────────────────────────────────
  let finTimer = 0;
  function showFinal() {
    if (!P || P.finShown || V.phase !== "summary") return;
    P.finShown = true;
    const o = overall(), [ct, ok] = clearType(o.acc), lv = D.reform ? perfLevel(o.acc, o.n) : null;
    const r = courseResult(o.acc), nz = pauseCount();
    $("fin-k").innerHTML = `${$("cs-name").textContent} · <span class="${r.cls}">${r.word}</span>`;
    const v = $("fin-v"); v.textContent = ct; v.className = ok ? "cx-grad" : "bad";
    $("fin-p").textContent = lv ? `PLAYING AT ${lvName(lv)}` : "";
    const z = $("fin-z");
    z.textContent = nz ? `‖ ${nz} PAUSE${nz > 1 ? "S" : ""}` : "NO PAUSES";
    z.className = nz ? "pz" : "";
    setEmblem(finEmb, lv ? reformSpec(lv) : (D.spec || { text: "?", look: D.look, q: -1 }));
    $("fin-rows").innerHTML = P.st.map((s, k) => {
      const delay = `style="animation-delay:${450 + k * 120}ms"`;
      const c = pauseCount(k), lab = `S${k + 1}${c ? `<b class="pz">‖${c}</b>` : ""}`;
      if (s.unknown) {
        return `<div class="fr" ${delay}><span class="s">${lab}</span><span>—</span><span class="c">NOT TRACKED</span><span class="cx-emb"></span><span class="pl"></span></div>`;
      }
      const [t, okk] = clearType(s.acc);
      const pl = D.reform ? lvName(perfLevel(s.acc, s.n)) : "";
      return `<div class="fr" ${delay}><span class="s">${lab}</span><span>${s.acc.toFixed(2)}%</span>` +
        `<span class="c ${okk ? "ok" : "bad"}">${t}</span><span class="cx-emb" id="fe${k}"></span><span class="pl">${pl}</span></div>`;
    }).join("");
    P.st.forEach((s, k) => { const el = $(`fe${k}`); if (el && D.reform && !s.unknown) setEmblem(el, reformSpec(perfLevel(s.acc, s.n))); });
    fin.classList.remove("show"); void fin.offsetWidth; fin.classList.add("show");
    fin.removeAttribute("aria-hidden");
    setTimeout(() => land(finWrap), 120);
    const t0 = performance.now(), el = $("fin-acc");
    const count = (t) => {
      const f = Math.min(1, (t - t0) / 900), e = 1 - Math.pow(1 - f, 3);
      el.innerHTML = `${(o.acc * e).toFixed(2)}<small>%</small>`;
      if (f < 1 && fin.classList.contains("show")) requestAnimationFrame(count);
    };
    if (canAnimateNow()) requestAnimationFrame(count); else el.innerHTML = `${o.acc.toFixed(2)}<small>%</small>`;
    clearTimeout(finTimer);
    finTimer = setTimeout(hideFinal, 12000);
  }
  function hideFinal() { clearTimeout(finTimer); fin.classList.remove("show"); fin.setAttribute("aria-hidden", "true"); }

  // ── tosu: time, state and judgement counts (~every 150 ms) ───────────────
  // ── LEN in the menus; while playing, LEFT: the time to the last note ──────
  // In real time (DT runs it faster, HT slower); it stands still in a pause.
  let mapRate = 1;
  const lenEl = hud.querySelector('.nm-stats [data-bind="len"]'), lenCap = lenEl.previousElementSibling;
  function showLeft(p) {
    const chart = course && course.last_ms > 0 ? course : null;
    const last = chart ? chart.last_ms : Number(p.end_ms) || (Number(p.total_ms) || 0) * mapRate;
    if (Number(p.game_state) !== 2 || !(last > 0)) {
      if (!lenEl.dataset.live) return;
      delete lenEl.dataset.live;
      lenCap.textContent = "LEN";
      lenEl.textContent = lenEl.dataset.len || "--:--";
      return;
    }
    // before the first note it waits at the whole length, the LEN of the menu
    const first = chart ? chart.first_ms || 0 : Number(p.first_ms) || 0;
    const s = Math.ceil(clamp(last - songNow(), 0, last - first) / mapRate / 1000 - 0.5);
    const text = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
    if (!lenEl.dataset.live) { lenEl.dataset.live = "1"; lenCap.textContent = "LEFT"; }
    if (lenEl.textContent !== text) lenEl.textContent = text;
  }

  window.__danSkinPlay = (p) => {
    if (!p) return;
    const state = Number(p.game_state) || 0;
    followResult(p);
    beatGrid.report(p);
    showLeft(p);

    if (state === 2) {
      leftAt = 0;
      if (p.hits) onHits(p.hits, p.lazer);
      else if (!P) newPlay(p.lazer);
      maybeEnterCourse();
    } else if (state === 7) {
      if (P && p.hits) onHits(p.hits, p.lazer);
      if (P) { P.results = true; if (V.phase === "summary") showFinal(); }
    } else if (P || courseOn) {
      // back in the menus: the calculator again.  A finished course whose results
      // screen has not come yet gets a moment first
      if (!leftAt) leftAt = performance.now();
      if (!P || P.results || V.phase !== "summary" || performance.now() - leftAt > 4000) {
        const marked = P && P.pauses.length;
        P = null; hideFinal();
        if (courseOn) exitCourse();
        if (marked) nmGraph.draw(drawMs(), true);      // its pauses go with it
      }
    }
    followPauses(p);
    tick();
    wake();
  };

  // The pauses of the play (counted in tosu_source.py): a red line on the graph
  // where the song stopped, and the count.  A normal map shows it next to LEFT, a
  // marathon in the status line, the stage bar and the results (courses forbid them)
  const pzTag = document.createElement("i");
  pzTag.className = "pz nm-pz";
  lenCap.after(pzTag);
  function followPauses(p) {
    const list = P && Array.isArray(p.pauses) ? p.pauses : null, had = P ? P.pauses.length : 0;
    if (P) P.paused = !!p.paused;
    if (list && list.length !== had) {
      const st = stages();
      P.pauses = list.filter((ms) => !st.length || ms >= st[0].start).map((ms) => {
        let k = 0;
        for (let i = 0; i < st.length; i++) if (ms >= st[i].start - 1500) k = i;
        return { ms, stage: k };
      });
      (courseOn ? csGraph : nmGraph).draw(drawMs(), true);
      if (P.pauses.length > had && canAnimateNow()) {
        (courseOn ? $("cs-status") : pzTag).animate([{ transform: "scale(1.12)" }, { transform: "none" }], { duration: 380, easing: EASE });
      }
    }
    const n = pauseCount(), text = n && Number(p.game_state) === 2 ? `‖${n}` : "";
    if (pzTag.textContent !== text) pzTag.textContent = text;
  }
  const pauseCount = (stage) => (P ? P.pauses.filter((p) => stage === undefined || p.stage === stage).length : 0);
  const pauseTag = (n) => (n ? ` · <span class="pz">‖ ${n} PAUSE${n > 1 ? "S" : ""}</span>` : "");

  // what tosu reports, smoothed for the eye (runs with every report)
  function tick() {
    if (!courseOn || !P) return;
    if (V.phase !== "live" && V.phase !== "ready") return;
    const k = curStage(), a = stageAcc();
    V.accTarget = a.acc;
    if (a.n === 0) { V.accShown = 0; return; }
    if (V.accStage !== k) { V.accShown = a.acc; V.accStage = k; }
    if (!D.reform) return;
    const lv = perfLevel(a.acc, a.n), now = performance.now();
    if (lv.key !== V.perfKey) {
      // the shown level follows once the estimate has been elsewhere for 0.7 s
      if (!V.candSince) V.candSince = now;
      else if (now - V.candSince > 700) {
        V.perfKey = lv.key; V.candSince = 0;
        setEmblem(pfEmb, reformSpec(lv)); $("cs-perf").textContent = lvName(lv); pop(pfWrap);
      }
    } else V.candSince = 0;
  }

  function renderCourse(now, ms) {
    const st = stages(), N = st.length;
    if (!N) return;
    const k = curStage(), a = P ? stageAcc() : { n: 0, acc: 0 };
    const span = st[N - 1].end - st[0].start, sp = CLK.speed || 1;
    if (V.phase === "ready" && a.n > 0) V.phase = "live";
    const status = $("cs-status"), pz = pauseCount();
    let line = "";
    if (P && P.paused && CLK.state === 2) line = `<span class="pz blink">PAUSED</span> · STAGE ${k + 1} / ${N}${pauseTag(pz)}`;
    else if (V.phase === "ready") line = `MARATHON · ${N} STAGES · ${fmt(span / sp)}`;
    else if (V.phase === "live") {
      // compact has no room for both the density and the pause count
      const showNps = ms >= st[k].start && (!pz || hud.classList.contains("expanded"));
      line = `STAGE ${k + 1} / ${N} · ${fmt(Math.min(span, ms - st[0].start) / sp)}${showNps ? ` · ${(nps(ms) * sp).toFixed(1)} NPS` : ""}${pauseTag(pz)}`;
    } else if (V.phase === "break") {
      const nx = st[V.card + 1], left = Math.max(0, (nx.start - ms) / 1000 / sp);
      line = `BREAK · STAGE ${V.card + 2} IN ${left.toFixed(1)}s${pauseTag(pz)}`;
      if (ms >= nx.start - 150 && now >= V.cardUntil) {
        V.phase = "live"; V.card = -1;
        swap(csMain, () => resetPerf());
        setView(k);
      }
    }
    if (line && line !== status.dataset.line) { status.innerHTML = line; status.dataset.line = line; }
    if (V.phase === "live" || V.phase === "ready") {
      V.accShown += (V.accTarget - V.accShown) * 0.18;
      if (a.n === 0) V.accShown = 0;
      $("cs-acc").innerHTML = `${V.accShown.toFixed(2)}<small>%</small>`;
      if (a.n) setVerdict(V.accShown, `STAGE ${k + 1} PACE`);
      else { const v = $("cs-verdict"); v.className = "cs-verdict none"; v.textContent = "—"; $("cs-vsub").textContent = `STAGE ${k + 1} · READY`; }
      if (V.view !== k) setView(k);
    }
    // clear ruler (94 → 100)
    const rAcc = V.phase === "live" || V.phase === "ready" ? V.accShown : V.resultAcc;
    const has = V.phase !== "ready" && (V.phase !== "live" || a.n > 0);
    const pos = clamp(((rAcc - 94) / 6) * 100, 0, 100);
    const fill = $("cs-rfill"), mk = $("cs-rmk");
    fill.style.width = `${has ? pos : 0}%`; fill.classList.toggle("under", has && rAcc < 96);
    mk.style.left = `${has ? pos : 0}%`; mk.style.opacity = has ? 1 : 0;
    $("cs-ruler").querySelectorAll(".tl").forEach((t) => t.classList.toggle("hit", has && rAcc >= Number(t.dataset.v)));
    csGraph.draw(ms);
    // stages
    st.forEach((s, i) => {
      const el = $(`sg${i}`); if (!el) return;
      const x = P && P.st[i];
      const done = !!(x && x.done), live = V.phase === "live" && i === k && !done;
      const unknown = done && x.unknown;
      const [, ok, ab] = clearType(done ? x.acc : 0);
      el.className = `sg${live ? " live" : ""}${done && !unknown ? (ok ? " done clear" : " done fail") : ""}`;
      const c = pauseCount(i), zz = c ? ` <i class="pz">‖${c}</i>` : "";
      el.querySelector(".v").innerHTML = (unknown ? "—" : done ? `${x.acc.toFixed(2)} <i>${ab}</i>` : live && a.n ? V.accShown.toFixed(2) : "—") + zz;
      el.querySelector("b").style.width = `${clamp((ms - s.start) / (s.end - s.start), 0, 1) * 100}%`;
    });
  }

  // the window size is the layout's (L), the same for normal maps and marathons
  window.__danSkinCourseActive = () => courseOn;
  new MutationObserver(() => {
    // L switched compact / wide: graphs follow their new size
    if (courseOn) { const v = V.view; V.view = -1; setTimeout(() => setView(v, true), 40); }
  }).observe(hud, { attributes: true, attributeFilter: ["class"] });

  // ── pulses: the kicks of the song (Pulse's analysis, Fumen's) ────────────
  // Spectrum frames from Python, 1/60 s apart, stamped with the wall-clock
  // time they play; each is heard at that time.  Settings > Music > Sync
  // Offset moves them later (+) or earlier (−).
  const NB = 128, F0 = 30, F1 = Math.min(16000, 22050 / 2 * 0.98);
  const BAND = Array.from({ length: NB }, (_, i) => {
    const lo = F0 * (F1 / F0) ** (i / NB), hi = F0 * (F1 / F0) ** ((i + 1) / NB), mid = Math.sqrt(lo * hi);
    return { mid, tilt: 3 * Math.log2(mid / 1000) };
  });
  const KICKB = BAND.map((b, i) => (b.mid > 40 && b.mid < 140 ? i : -1)).filter((i) => i >= 0);
  const BASSB = BAND.map((b, i) => (b.mid < 160 ? i : -1)).filter((i) => i >= 0);
  const db = new Float32Array(NB), avg = new Float32Array(NB).fill(-200), shown = new Float32Array(NB);
  let ceil = -60, eP = 0, fm = 0, fv = 0, top = 1e-4, lastHit = -1e9, kick = 0;
  const queue = [];
  let clockOff = 0, offSamples = [];
  const PAINT_MS = 12;
  const offsetMs = () => Number(root.dataset.pulseOffset) || 0;
  const showTime = () => Date.now() + PAINT_MS - offsetMs() - clockOff;

  window.__danSkinViz = (bands, active, p) => {
    if (!beatOn() && !bgOn()) { queue.length = 0; return; }
    const list = p ? (Array.isArray(p.spectra) ? p.spectra : (p.spectrum ? [p.spectrum] : null)) : null;
    if (active && list && list.length && Number.isFinite(p.at)) {
      if (Number.isFinite(p.now)) {
        offSamples.push(Date.now() - p.now);
        if (offSamples.length > 90) offSamples.shift();
        const lo = Math.min(...offSamples);
        clockOff = Math.abs(lo) < 60 ? 0 : lo;
      }
      const at = p.at + clockOff, step = Number(p.step) || 16.667;
      while (queue.length && queue[queue.length - 1].at >= at) queue.pop();
      list.forEach((spec, k) => { if (spec && spec.length === NB) queue.push({ at: at + k * step, db: Int16Array.from(spec), seen: false }); });
      if (queue.length > 40) queue.splice(0, queue.length - 40);
      wake();
    } else if (!active) {
      const t = showTime();
      while (queue.length && queue[queue.length - 1].at > t) queue.pop();
    }
  };
  function levels(dt) {
    let peak = -200;
    for (let i = 0; i < NB; i++) peak = Math.max(peak, db[i] + BAND[i].tilt);
    ceil = peak > ceil ? ceil + (peak - ceil) * Math.min(1, dt * 25) : Math.max(-75, ceil - 5 * dt);
    const range = 38, jump = 11, k = 1 - Math.exp(-dt / 0.8), up = 1 - Math.exp(-dt / 0.019), down = 1 - Math.exp(-dt / 0.184);
    for (let i = 0; i < NB; i++) {
      const d = db[i] + BAND[i].tilt, v = clamp((d - (ceil - range)) / range, 0, 1);
      if (avg[i] < -110) avg[i] = d; else avg[i] += (d - avg[i]) * k;
      const r = Math.max(0, d - avg[i]) / jump, aim = Math.min(1, 0.5 * v ** 1.6 + 0.75 * r * (0.4 + 0.6 * v));
      shown[i] += (aim - shown[i]) * (aim > shown[i] ? up : down);
    }
  }
  function onset(now, src, dt) {
    let e = 0;
    for (const i of KICKB) e += 10 ** (src[i] / 20);
    const flux = Math.max(0, e - eP), a = 1 - Math.exp(-dt / 0.45);
    const hit = flux > fm + 1.6 * Math.sqrt(fv) && flux > 1e-4 && now - lastHit > 140;
    eP = e; fm += (flux - fm) * a; fv += ((flux - fm) ** 2 - fv) * a;
    top = Math.max(e, top * Math.exp(-dt / 8));
    if (!hit) return;
    lastHit = now;
    let b = 0;
    for (const i of BASSB) b += shown[i];
    b /= BASSB.length;
    const s = clamp((e / top) ** 0.8 * (0.55 + 0.6 * b), 0, 1);
    if (s <= 0.12) return;
    beatGrid.heard(now);
    if (beatGrid.planned() || !CLK.playing) return;           // the chart's grid places the pulses (onBeat)
    decay = 0.13;
    kick = Math.max(kick, s);
    if (s > 0.6 && beatOn()) ringOut(courseOn ? pfWrap : nmWrap, s);
  }
  function hear(now, dt) {
    const t = showTime();
    while (queue.length > 1 && queue[1].at <= t) queue.shift();
    const f0 = queue[0], f1 = queue[1];
    if (f0 && f0.at <= t && t - f0.at < (f1 ? 250 : 120)) {
      if (!f0.seen) {
        f0.seen = true;
        const fdt = f1 ? Math.max(0.016, (f1.at - f0.at) / 1000) : 0.033;
        for (let i = 0; i < NB; i++) db[i] = f0.db[i];
        levels(fdt);
        onset(now, f0.db, fdt);
      }
    } else if (f0 && f0.at <= t) queue.shift();     // stale: the music stopped
    kick *= Math.exp(-dt / decay);
    if (kick < 0.002) kick = 0;
  }
  let lightGain = 1, decay = 0.13;
  window.__danSkinEnvelope = (p) => {
    if (p && p.md5 && mapMd5 && p.md5 !== mapMd5) return;
    beatGrid.setEnvelope(p);
    drops.setAudio(p);
  };

  const paintBg = window.BeatGrid.background({ art, scrim, light });
  let lastWrap = null, lastPulse = "";
  function applyPulse() {
    const k = kick * (canAnimateNow() ? 1 : 0.3), wrap = courseOn ? pfWrap : nmWrap;
    // the tail of a pulse moves hundredths of a pixel and less than one level of
    // colour a frame: drawn again once that adds up to something
    const step = Math.round(k / 0.008), look = `${step}|${courseOn}|${beatOn()}|${window.BeatGrid.bgPower()}`;
    if (step && look === lastPulse) return;
    lastPulse = look;
    if (lastWrap && lastWrap !== wrap) beat(lastWrap, 0);
    lastWrap = wrap;
    beat(wrap, beatOn() ? k : 0);
    paintBg(k, window.BeatGrid.bgPower(), lightGain);
  }
  // Tell Python this page wants the spectrum (it computes it only on demand)
  async function askSpectrum() {
    if (document.hidden || (!beatOn() && !bgOn() && !drops.waiting())) return;
    try {
      const fn = typeof _waitForPywebviewMethod === "function"
        ? await _waitForPywebviewMethod("want_spectrum", 3000)
        : window.pywebview?.api?.want_spectrum?.bind(window.pywebview.api);
      if (fn) await fn();
    } catch (_) { }
  }
  askSpectrum();
  setInterval(askSpectrum, 3000);

  // ── one loop for everything that moves; it stops when nothing does ───────
  let raf = 0, prev = 0;
  function frame(now) {
    raf = 0;
    if (document.hidden) { kick = 0; applyPulse(); return; }
    const dt = Math.min(0.1, (now - prev) / 1000) || 0.016;
    prev = now;
    const ms = drawMs();
    if (courseOn) renderCourse(now, ms);
    else if (nmGraph.ok && nmGraph.reveal >= 1) nmGraph.draw(ms);
    hear(now, dt);
    if (beatOn() || bgOn()) beatGrid.step(now); else beatGrid.forget();
    drops.step(songNow(), CLK.state === 2 && CLK.playing);
    applyPulse();
    const easing = courseOn && Math.abs(V.accTarget - V.accShown) > 0.005;
    // the song moves something here: a playhead or the chart's beats.  Without a
    // timeline (Etterna) it moves nothing; each report wakes the loop once more
    const moves = CLK.playing && (courseOn || nmGraph.ok || beatGrid.planned());
    if (moves || drops.active() || queue.length || kick > 0 || easing || (courseOn && V.phase === "break")) raf = requestAnimationFrame(frame);
  }
  function wake() {
    if (raf || document.hidden) return;
    prev = performance.now();
    raf = requestAnimationFrame(frame);
  }
  document.addEventListener("visibilitychange", () => { if (!document.hidden) { wake(); askSpectrum(); } });

  // Settings changed (overlay.js _applySettings)
  window.__danSkinVizRefresh = () => {
    if (!beatOn() && !bgOn()) queue.length = 0;
    if (curve && !courseOn) buildNormalGraph(false);
    applyPulse();
    askSpectrum();
  };

  // Idle look: DanOverlay brand colours and logo
  paint(hud, BRAND);
  setEmblem(nmEmb, { img: "../ui-13/logo.svg", look: BRAND, q: -1, fx: "shine" });
  root.dataset.course = "off";
})();
