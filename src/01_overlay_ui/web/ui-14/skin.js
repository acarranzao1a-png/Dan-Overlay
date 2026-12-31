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
 * Live view (while a Reform marathon is played or replayed, or any map from its first
 * judged note): the accuracy, computed from the judgement counts as ScoreV1 does, in
 * osu!stable and in osu!lazer; the level it is
 * played at (DanLevels.playedAt: what the accuracy is worth over or under the map's dan,
 * looking at what is still to come of the map, and pulled toward 96 % for the first notes;
 * shown once it has held for 0.7 s); how it
 * would end (CLEAR ...) and what is missing for the next one.  The density is the ground
 * of the card and the only progress there is.  In a marathon it is cut in its stages,
 * each with its result, the accuracy is the one of the stage being played (cut exactly
 * at its last judgement) and the header has the one of the whole course; between stages,
 * that stage's result; at the end a results splash with every stage.  Pauses are marked
 * where the song stopped and counted (only informative: they do not change the result).
 * Both views share one box: 560 x 176 compact, or 560 x 308 wide with L.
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
  const pfWrap = $("pf-wrap"), pfEmb = $("pf-emb"), mpWrap = $("mp-wrap"), mpEmb = $("mp-emb"), finWrap = $("fin-wrap"), finEmb = $("fin-emb"), fin = $("cx-fin");
  const art = $("cx-art"), scrim = $("cx-scrim"), light = $("cx-light"), csMain = $("cs-main");

  // ── dans ─────────────────────────────────────────────────────────────────
  const { DAN, LOOK, QUINT, level, lvName, courseName, playedAt, playedOut, accOf, lnMap, goesBy, steps, tierAt, shown: asShown, fillStages } = window.DanLevels, image = (i) => window.DanLevels.image(i), Ai = window.AiDan;      // (gold on the dans made with AI)
  const BRAND = { a: "#ff6a3d", stops: "#19bdf0, #6a4ff0 30%, #ff2468 58%, #ff6a3d 78%, #ffbe78", fx: "shine" };
  // o: a play, or a stage, in ScoreV1 and ScoreV2 (dan-levels.js says which one counts)
  const TYPES = [["NO CLEAR", 0, "✕"], ["CLEAR", 1, "C"], ["OVER CLEAR", 1, "OC"], ["HARD CLEAR", 1, "HC"], ["PERFECT", 1, "P"]];
  const clearType = (o) => TYPES[tierAt(goesBy(o))];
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
    if (host.parentElement.classList.contains("cs-side")) paint(host.parentElement, spec.look);        // its name, in its own colour
    const ar = window.Calc.shape(spec.img);
    host.style.setProperty("--ar", ar);
    if (host === nmWrap) nmLayer.classList.toggle("wide-emb", ar > 1);
    el.dataset.fx = spec.fx || "shine";
    let body;
    if (spec.img) body = `<img src="${spec.img}" alt="">`;
    else {
      const t = String(spec.text || "?").trim() || "?";
      const esc = t.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
      body = `<span class="cx-etxt${/[Ͱ-Ͽ]/.test(t) ? " gk" : ""}" data-len="${Array.from(t).length}"><span class="o">${esc}</span><span class="f">${esc}</span></span>`;
    }
    const kinds = spec.q >= 0 ? QUINT[spec.q][2] : [];
    // the plus and minus of each dan (../signs/signs.js), or the plain ones where there is no icon of ours
    const own = kinds.length ? window.DanSigns.key(spec.img) : "";
    const marks = own ? window.DanSigns.html(kinds) : kinds.length ? `<span class="cx-marks"><span class="cx-ink">${kinds.map((k) => `<i class="cx-m ${k}"></i>`).join("")}</span></span>` : "";
    el.innerHTML = (spec.img ? '<canvas class="cx-sh"></canvas>' : "") + body + marks;
    window.DanSigns.start(el, own);
    const im = spec.img && el.querySelector("img");
    if (im) { const soft = () => window.Calc.filtered(el.firstChild, im, "brightness(0) blur(7.5px)", 1.5); if (im.complete) soft(); else im.onload = soft; }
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
    e.style.transform = `scale(${(1 + 0.095 * k).toFixed(4)})`;
    g.style.opacity = (0.26 + 0.55 * k).toFixed(3);
    g.style.transform = `scale(${(1 + 0.2 * k).toFixed(4)})`;
  }
  function swap(el, fn) { el.classList.add("cx-out"); setTimeout(() => { fn(); el.classList.remove("cx-out"); }, 180); }
  function rise(els, delay0) {
    els.forEach((el, i) => {
      el.classList.remove("cx-rise"); void el.offsetWidth; el.style.animationDelay = `${delay0 + i * 70}ms`; el.classList.add("cx-rise");
      // then it lets go: its last frame would hold the piece still in a drop
      el.onanimationend = (e) => { if (e.target === el && e.animationName === "cxRise") { el.classList.remove("cx-rise"); el.style.animationDelay = ""; el.onanimationend = null; } };
    });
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
  // The playhead slides by fractions of a pixel: in a long map it moves about one pixel a
  // second, and on whole pixels that is a tick a second.  Only what is around it is drawn again
  const SLIDE = 1 / 16;
  // A pause: a line with a head where the song stopped.  It is red, and ice blue on a dan
  // whose own colours have red;  its dark edge parts it from the graph
  const hasRed = (look) => [look.a, ...stopsOf(look.stops).map((s) => s.c)].some((c) => {
    const m = /^#([0-9a-f]{6})/i.exec(c), [R, G, B] = m ? [0, 2, 4].map((i) => parseInt(m[1].substr(i, 2), 16)) : (c.match(/[\d.]+/g) || [0, 0, 0]).map(Number);
    const span = R - Math.min(G, B);
    return R > 130 && R >= Math.max(G, B) && span > 0.45 * R && G - B < 0.25 * span && B - G < 0.4 * span;       // from pink to red; not orange
  });
  const pauseInk = { look: null, color: "" };
  function pauseDraw(g, x, d, H) {
    if (pauseInk.look !== D.look) { pauseInk.look = D.look; pauseInk.color = hasRed(D.look) ? "#7fe9ff" : "#ff5a6a"; }
    for (const [ink, more] of [["rgba(4,8,20,.7)", 1.1 * d], [pauseInk.color, 0]]) {
      g.fillStyle = ink; g.fillRect(x - d * 0.75 - more, 0, d * 1.5 + more * 2, H);
      g.beginPath(); g.arc(x, 3.5 * d, 3 * d + more, 0, Math.PI * 2); g.fill();
    }
  }
  function headArea(g, a, b, d, H) {                 // from where it was (a) to where it is (b), with its glow
    const x0 = Math.floor(Math.min(a, b) - 17 * d - 1), x1 = Math.ceil(Math.max(a, b) + 17 * d + 1);
    g.beginPath(); g.rect(x0, 0, x1 - x0, H); g.clip();
  }
  // A thin line between two pixels is painted on both, at half its strength: moving, it
  // blinks at every pixel.  With soft sides it has the same light wherever it is
  function headDraw(g, x, ys, from, d, H, r, line) {
    const wide = Math.max(1, 0.6 * d), a = g.globalAlpha;
    g.fillStyle = line;
    for (let c = Math.floor(x - 3.5 * wide); c <= x + 3.5 * wide; c++) {
      g.globalAlpha = a * 0.75 * Math.exp(-(((c + 0.5 - x) / wide) ** 2) / 2);
      g.fillRect(c, 0, 1, H);
    }
    g.globalAlpha = a;
    // the dot goes over the corners of the curve in one movement (a cubic B-spline)
    const n = ys.length - 1, f = clamp(x - from, 0, n), k = Math.floor(f), t = f - k, q = 1 - t, at = (i) => ys[clamp(i, 0, n)];
    const y = (at(k - 1) * q * q * q + at(k) * (3 * t * t * t - 6 * t * t + 4) + at(k + 1) * (3 * q * q * q - 6 * q * q + 4) + at(k + 2) * t * t * t) / 6;
    const side = Math.ceil(16 * d);
    g.drawImage(glowOf(r * d, d, side), x - side, y - side);
    g.beginPath(); g.arc(x, y, r * d, 0, Math.PI * 2); g.fillStyle = "#fff"; g.fill();
  }
  // the dot's glow, blurred once for each colour and size
  const glow = { key: "", cv: null };
  function glowOf(r, d, n) {
    const key = `${D.look.a}|${r}|${d}`;
    if (glow.key !== key) {
      const c = document.createElement("canvas"), h = c.getContext("2d");
      c.width = c.height = n * 2;
      h.beginPath(); h.arc(n, n, r, 0, Math.PI * 2); h.fillStyle = "#fff"; h.shadowColor = D.look.a; h.shadowBlur = 10 * d; h.fill();
      glow.key = key; glow.cv = c;
    }
    return glow.cv;
  }
  // the played part, from x0 to x: its end fades in over a few pixels, under the line
  function litDraw(g, img, x0, x, x1, H, d) {
    if (x >= x1) { g.drawImage(img, x0, 0, x1 - x0, H, x0, 0, x1 - x0, H); return; }
    const half = 2 * d, whole = Math.max(x0, Math.floor(x - half)), a = g.globalAlpha;
    if (whole > x0) g.drawImage(img, x0, 0, whole - x0, H, x0, 0, whole - x0, H);
    for (let c = whole; c < Math.min(x1, x + half); c++) {
      const u = clamp((x + half - c - 0.5) / (2 * half), 0, 1);
      if (u > 0) { g.globalAlpha = a * u * u * (3 - 2 * u); g.drawImage(img, c, 0, 1, H, c, 0, 1, H); }
    }
    g.globalAlpha = a;
  }
  class Graph {
    constructor(cv, pad) { this.cv = cv; this.ctx = cv.getContext("2d"); this.pad = pad; this.lit0 = -1e9; this.ok = false; }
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
      const lit = clamp((performance.now() - this.lit0) / 260, 0, 1);              // after the wave it comes in slowly
      const marks = this.marks ? this.marks() : null, inside = ms > this.t0 && ms < this.t1, was = this.lastX;
      const key = `${inside}|${marks ? marks.length : 0}`, same = !force && lit >= 1 && was >= 0 && key === this.key;
      if (same && Math.abs(x - was) < SLIDE) return;
      this.lastX = lit < 1 ? -1 : x; this.key = key;
      g.save();
      if (same && inside) headArea(g, was, x, d, H);
      g.clearRect(0, 0, W, H);
      g.drawImage(this.dim, 0, 0);
      g.globalAlpha = lit;
      if (x > 0) litDraw(g, this.lit, 0, x, W, H, d);
      // pauses: where the song stopped
      if (marks && marks.length) {
        for (const m of marks) {
          if (m < this.t0 || m > this.t1) continue;
          const mx = Math.round(((m - this.t0) / (this.t1 - this.t0)) * W);
          pauseDraw(g, mx, d, H);
        }
      }
      if (inside) headDraw(g, x, this.ys, 0, d, H, 2.6, "rgba(255,255,255,.6)");
      g.restore();
    }
  }
  const nmGraph = new Graph($("nm-graph"), 3);
  // The live view's: from border to border and down to the foot of the card, a piece for
  // each stage.  What is played has the dan's colours, a stage under 96 % red
  class CourseGraph {
    constructor(cv) { this.cv = cv; this.ctx = cv.getContext("2d"); this.ok = false; }
    build() {
      const st = stages(), d = DPR(), W = Math.round(this.cv.clientWidth * d), H = Math.round(this.cv.clientHeight * d);
      this.ok = false;
      if (!curve || !W || !H || !st.length) return;
      this.cv.width = W; this.cv.height = H; this.d = d; this.key = "";
      const one = st.length < 2, big = wide(), foot = (one ? (big ? 16 : 8) : big ? 33 : 23) * d, top = 5 * d, gap = one ? 0 : 5 * d, w = (W - gap * (st.length - 1)) / st.length;
      this.floor = one ? H : H - foot + 5 * d;            // the marks of the pauses end over the results
      let max = 8;
      for (const s of st) for (let t = s.start; t <= s.end; t += STEP) max = Math.max(max, nps(t));
      this.segs = st.map((s, k) => {
        const x0 = Math.round(k * (w + gap)), x1 = Math.round(k * (w + gap) + w), ys = new Float32Array(x1 - x0 + 1);
        for (let x = 0; x < ys.length; x++) ys[x] = H - foot - (nps(lerp(s.start, s.end, x / (x1 - x0))) / max) * (H - foot - top);
        return { x0, x1, ys, t0: s.start, t1: s.end };
      });
      const layer = () => { const c = document.createElement("canvas"); c.width = W; c.height = H; return c; };
      const each = (g, fn) => { g.lineJoin = "round"; for (const s of this.segs) { const line = () => { g.beginPath(); s.ys.forEach((y, x) => (x ? g.lineTo(s.x0 + x, y) : g.moveTo(s.x0, y))); }; fn(s, line, () => { line(); g.lineTo(s.x1, H); g.lineTo(s.x0, H); g.closePath(); }); } };
      const down = (g, a, z, rgb) => { const q = g.createLinearGradient(0, 0, 0, H); q.addColorStop(0, `rgba(${rgb},${a})`); q.addColorStop(1, `rgba(${rgb},${z})`); return q; };
      this.dim = layer(); let g = this.dim.getContext("2d");
      each(g, (s, line, area) => {
        area(); g.fillStyle = down(g, 0.11, 0.015, "255,255,255"); g.fill();
        line(); g.strokeStyle = "rgba(5,10,24,.34)"; g.lineWidth = 3.4 * d; g.stroke();     // it reads on a bright picture too
        line(); g.strokeStyle = "rgba(238,242,250,.40)"; g.lineWidth = 1.3 * d; g.stroke();
      });
      const lit = (color, a) => {
        const c = layer(), h = c.getContext("2d");
        each(h, (s, line, area) => { area(); h.fillStyle = color; h.fill(); });
        h.globalCompositeOperation = "destination-in"; h.fillStyle = down(h, a, 0, "0,0,0"); h.fillRect(0, 0, W, H);
        h.globalCompositeOperation = "source-over";
        each(h, (s, line) => { line(); h.strokeStyle = color; h.lineWidth = 1.7 * d; h.stroke(); });
        return c;
      };
      const own = g.createLinearGradient(0, 0, W, 0);
      for (const s of stopsOf(D.look.stops)) { try { own.addColorStop(clamp(s.o, 0, 1), s.c); } catch (_) { } }
      this.lit = lit(own, 0.44); this.bad = one ? null : lit("#ff5a6a", 0.22);
      this.ok = true;
    }
    draw(ms, force) {
      if (!this.ok) return;
      const g = this.ctx, d = this.d, H = this.cv.height, along = (s) => clamp((ms - s.t0) / (s.t1 - s.t0), 0, 1);
      const how = this.segs.map((s, k) => { const x = P && P.st[k]; return !x || !x.done || this.segs.length < 2 ? 1 : x.unknown ? 2 : clearType(x)[1] ? 3 : 4; });
      const now = this.segs.find((s) => ms > s.t0 && ms < s.t1), x = now ? now.x0 + along(now) * (now.x1 - now.x0) : -1;
      const key = `${how}|${this.segs.map((s) => (ms >= s.t1 ? 1 : 0))}|${now ? now.x0 : -1}|${P ? P.pauses.length : 0}`;
      const same = !force && key === this.key, was = this.lastX;
      if (same && Math.abs(x - was) < SLIDE) return;
      this.key = key; this.lastX = x;
      g.save();
      if (same) headArea(g, was, x, d, H);
      g.clearRect(0, 0, this.cv.width, H); g.drawImage(this.dim, 0, 0);
      this.segs.forEach((s, k) => {
        const w = along(s) * (s.x1 - s.x0);
        if (w <= 0) return;
        g.globalAlpha = [0, 1, 0.3, 0.72, 0.85][how[k]];
        litDraw(g, how[k] === 4 ? this.bad : this.lit, s.x0, s.x0 + w, s.x1, H, d);
      });
      g.globalAlpha = 1;
      for (const p of P ? P.pauses : []) {              // where the song stopped
        const s = this.segs[p.stage] || this.segs[0], mx = Math.round(s.x0 + clamp((p.ms - s.t0) / (s.t1 - s.t0), 0, 1) * (s.x1 - s.x0));
        pauseDraw(g, mx, d, this.floor);
      }
      if (now) {
        const q = g.createLinearGradient(0, 0, 0, H); q.addColorStop(0, "rgba(255,255,255,.75)"); q.addColorStop(1, "rgba(255,255,255,0)");
        headDraw(g, x, now.ys, now.x0, d, H, 2.7, q);
      }
      g.restore();
    }
  }
  const csGraph = new CourseGraph($("cs-graph"));
  nmGraph.marks = () => (P ? P.pauses.map((p) => p.ms) : null);

  // ── state ────────────────────────────────────────────────────────────────
  const D = { ready: false, reform: false, dp: 0, look: BRAND, spec: null, title: "", key: "" };   // the analysis
  let mapMd5 = "", course = null, curve = null, STEP = 100, G = 0;   // G: changes with every map
  let courseOn = false, leftAt = 0;
  // the song's clock and its beats (../beat/): pulses come through onPulse
  const beatGrid = window.BeatGrid.create({
    offsetMs: () => offsetMs(), dataset: hud.dataset,
    onPulse: (b) => {
      lightGain = b.light;
      swell.hit(b.at, b.s, b.gap);
      if (b.ring && beatOn()) ringOut(courseOn ? pfWrap : nmWrap, b.s);
    },
  });
  const CLK = beatGrid.clock, songNow = beatGrid.songNow;
  // the drops of the song: the last lap (../beat/drop-act.js);  the puff of dots is for
  // a result that lands
  const act = window.DropAct.create({
    kind: "lap", hud, under: $("cx-nm"), clock: CLK, now: songNow, offsetMs: () => offsetMs(), kick: () => kick, picture: () => picture,
    look: () => { const im = (courseOn ? pfWrap : nmWrap).querySelector(".cx-emb img"); return { cols: stopsOf((D.look || BRAND).stops).map((s) => [s.o, s.c]), dark: getComputedStyle(root).getPropertyValue("--navy").trim(), img: im }; },
    parts: () => [...hud.querySelectorAll(courseOn ? ".cs-a, .cs-map, .cs-mid, .cs-verd, .cs-you, .cs-graph, .cs-stages" : "#nm-wrap, #nm-kick, #nm-dan, .nm-sub, .nm-title, .nm-meta, .nm-stats, #nm-graph")]
      .map((el) => ({ el, emb: el === nmWrap || el.matches(".cs-map, .cs-you"), name: el.id === "nm-dan", ground: el.classList.contains("cs-graph") })),
  });
  const drops = window.Drops.create({ before: $("cx-nm"), wake: () => wake(), look: () => stopsOf((D.look || BRAND).stops).map((s) => s.c) });
  let P = null;   // the play in progress (marathon bookkeeping)

  const nps = (t) => {
    if (!curve) return 0;
    const f = t / STEP, k = Math.floor(f);
    if (k < 0 || k >= curve.length - 1) return 0;
    return curve[k] + (curve[k + 1] - curve[k]) * (f - k);
  };
  // where the playhead goes: in a play, and with the preview of Etterna's menu
  // (its chart preview can be moved by hand); after a finished marathon the
  // whole chart is lit
  let preview = false;
  function drawMs() {
    if (CLK.state === 2 || preview) return songNow();
    if (courseOn && V.phase === "summary") return 1e12;
    if (courseOn && leftAt && P) return P.ms;       // it may only be a moment (leaving)
    return -1e9;
  }
  const stages = () => (course && course.stages) || [];

  // ── analysing: laps of the course ───────────────────────────────────────
  // Something runs over the whole card, again and again, reading the map: along its
  // density, along the route that is laid where the name was, and round the emblem,
  // where a hand sweeps one grey emblem away and leaves the next one.  All of them
  // are the same runner, so they pass together.  With the result comes the last
  // lap: the hand leaves the emblem of the dan, the letters of its name stand up on
  // the route as it goes by, and at the finish line the ring bursts.
  // (../calc/calc.js: when it starts, aims and lands)
  const { fns: { lerp, smooth, part, inOut, outBack, outExpo } } = window.Calc;
  const LAP = 640, IDLE = { a: "#8d97ad", stops: "#8d97ad, #eef2fa" };
  const nmLayer = $("cx-nm"), statEls = [...hud.querySelectorAll(".nm-stats b")];
  const still = () => !canAnimateNow() || document.hidden || root.classList.contains("dan-away");
  const toHex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)), wide = () => hud.classList.contains("expanded");
  const ghost = window.Calc.ghosts();
  let lastData = null, passing = null, first = null, final = null;
  // the runner: p in laps;  aim: the last lap, from a to b
  const run = { p: 0, now: 0, aim: null, op: 0 };
  const along = (p) => { const x = p - Math.floor(p); return x - 0.34 * Math.sin(Math.PI * 2 * x) / (Math.PI * 2); };           // a little slower at both ends
  const passed = () => (run.aim && run.p >= run.aim.b ? 1 : along(run.p));

  // the emblem, with the hand and its ring
  const face = $("nm-flow"), fctx = face.getContext("2d"), dial = $("nm-dial"), dctx = dial.getContext("2d");
  const fits = (c, w, h) => { const d = DPR(), W = Math.round(w * d), H = Math.round(h * d); if (c.width !== W || c.height !== H) { c.width = W; c.height = H; } return d; };
  // Sizes, asked for once and not in every frame: each question in the middle of the
  // drawing made the browser lay out the card again
  const M = { fw: 0, fh: 0, dw: 0, gw: 0, gh: 0, mid: 0 };
  function sizes() {
    M.fw = face.clientWidth; M.fh = face.clientHeight; M.dw = dial.clientWidth;
    M.gw = nmGraph.cv.clientWidth; M.gh = nmGraph.cv.clientHeight; M.mid = nmDan.offsetLeft + nmDan.parentElement.offsetLeft;
  }
  function snapshot() {                             // the emblem of the page;  null: it is text, or not loaded
    const im = nmEmb.querySelector("img"), n = 256;
    if (!im || !im.complete || !im.naturalWidth) return null;
    const cv = document.createElement("canvas"), W = Math.round(n * window.Calc.shape(im.src)), r = Math.min(W / im.naturalWidth, n / im.naturalHeight), w = im.naturalWidth * r, h = im.naturalHeight * r;
    cv.width = W; cv.height = n;
    try { cv.getContext("2d").drawImage(im, (W - w) / 2, (n - h) / 2, w, h); } catch (_) { return null; }
    return cv;
  }
  function emblemOf(i) {                            // of the lap i: the coloured one it starts from, grey ones, and the result's
    if (i <= 0) return first;
    if (run.aim && i >= run.aim.b) return final || (final = snapshot());
    return ghost(passing(i));
  }
  function drawFace(b) {
    const seen = b === null || b < 0;
    face.style.visibility = seen ? "visible" : "hidden";
    if (!seen || !M.fw) return;
    const d = fits(face, M.fw, M.fh), N = face.width, n = face.height, g = fctx, i = Math.floor(run.p), T = Math.PI * 2, a0 = -Math.PI / 2, a1 = a0 + along(run.p) * T;
    const put = (im, from, to) => {
      if (!im) return;
      const grey = im !== first && im !== final, k = grey && (!lastData || /^reform/i.test(lastData.category || "")) ? 1.087 : 1;       // (the cells of the sheet have a margin)
      const ar = im.width / im.height, w = Math.min(n * ar, N) * k, h = w / ar;                         // one that is wide, as the page has it
      g.save(); g.beginPath(); g.moveTo(N / 2, n / 2); g.arc(N / 2, n / 2, Math.max(n, N), from, to); g.closePath(); g.clip();
      g.globalAlpha = grey ? 0.9 : 1; g.drawImage(im, N / 2 - w / 2, n / 2 - h / 2, w, h);
      g.restore();
    };
    g.clearRect(0, 0, N, n); g.imageSmoothingQuality = "medium";
    if (a1 < a0 + T - 0.001) put(emblemOf(i), a1, a0 + T);
    if (a1 > a0 + 0.001) put(emblemOf(i + 1) || emblemOf(i), a0, a1);
  }
  const RING = 24, hues = [[106, 79, 240], [255, 36, 104], [255, 106, 61]];         // stages round it, lit as the hand goes by
  function drawDial(a, b) {
    const seen = a > 0 && (b === null || b < 640);
    dial.style.visibility = seen ? "visible" : "hidden";
    if (!seen || !M.dw) return;
    const d = fits(dial, M.dw, M.dw), n = dial.width, g = dctx, c = n / 2, T = Math.PI * 2;
    const come = part(a, 0, 220), out = b === null || b < 0 ? 0 : part(b, 0, 600), R = (c - 3.2 * d) * (0.86 + 0.14 * outExpo(out)) * lerp(0.9, 1, outExpo(come));
    const last = run.aim ? part(run.p, run.aim.b - 1, 1) : 0, x = passed(), hot = toHex(D.look.a);
    g.clearRect(0, 0, n, n); g.lineCap = "butt"; g.globalAlpha = come * (1 - out) ** 1.4;
    for (let k = 0; k < RING; k++) {
      const at = (k + 0.5) / RING, age = ((x - at) % 1 + 1) % 1, near = run.p < 1 && at > x ? 0 : Math.exp(-age * 3.4);
      const done = run.aim && run.p >= run.aim.b - 1 && at <= x ? 1 : 0;
      const col = done ? hot : hues[age < 0.12 ? 2 : age < 0.3 ? 1 : 0];
      g.strokeStyle = done || near > 0.05 ? `rgba(${col.join(",")},${(done ? 1 : 0.14 + 0.86 * near).toFixed(3)})` : "rgba(255,255,255,.14)";
      g.lineWidth = (2 + 1.5 * (done ? 0.6 : near)) * d * (1 - out * 0.7);
      g.beginPath(); g.arc(c, c, R, (at - 0.36 / RING) * T - T / 4, (at + 0.36 / RING) * T - T / 4); g.stroke();
    }
    if (out === 0) {                                // the hand, and the light it drags
      const A = x * T - T / 4, r = R - 3 * d;
      if (g.createConicGradient) {
        const w = 0.2 * Math.min(1, run.p * 3), f = g.createConicGradient(A - w * T, c, c), z = last > 0 ? hot.join(",") : "255,255,255";
        f.addColorStop(0, `rgba(${z},0)`); f.addColorStop(Math.max(0.001, w), `rgba(${z},.2)`); f.addColorStop(Math.min(1, w + 0.001), `rgba(${z},0)`);
        g.fillStyle = f; g.beginPath(); g.moveTo(c, c); g.arc(c, c, r, A - w * T, A); g.closePath(); g.fill();
      }
      const l = g.createLinearGradient(c, c, c + Math.cos(A) * r, c + Math.sin(A) * r);
      l.addColorStop(0, "rgba(255,255,255,0)"); l.addColorStop(0.45, "rgba(255,255,255,.35)"); l.addColorStop(1, "rgba(255,255,255,.95)");
      g.strokeStyle = l; g.lineWidth = 1.6 * d; g.beginPath(); g.moveTo(c, c); g.lineTo(c + Math.cos(A) * r, c + Math.sin(A) * r); g.stroke();
    }
    g.globalAlpha = 1;
  }

  // the name: its letters lie down on the route, and the next ones stand up on it
  const road = document.createElement("canvas"), rctx = road.getContext("2d"), way = { x0: 0, x1: 0, y: 0, fs: 30, low: null, high: null, on: false };
  road.className = "calc-over nm-road"; road.style.visibility = "hidden"; nmLayer.append(road);
  function build(stops) {
    const at = window.Calc.letters(nmDan, nmLayer, true), css = getComputedStyle(nmDan), box = document.createElement("div"), W = nmDan.offsetWidth * 2.2;
    if (!at.length) return null;
    box.className = "calc-over nm-letters";
    for (const k of ["fontFamily", "fontSize", "fontWeight", "fontStretch"]) box.style[k] = css[k];
    // the gradient of the name drifts: it goes on from where it is
    const x0 = at[0].x, end = at[at.length - 1], drift = (nmDan.offsetWidth - W) * (parseFloat(css.backgroundPositionX) || 0) / 100;
    const on = at.filter((q) => q.c.trim()).map((q) => {
      const l = document.createElement("span"), f = document.createElement("i"), w = document.createElement("b");
      l.style.cssText = `left:${q.x.toFixed(2)}px;top:${q.y.toFixed(2)}px;width:${q.w.toFixed(2)}px;height:${q.h.toFixed(2)}px;line-height:${q.h.toFixed(2)}px;transform-origin:50% ${(q.base - q.y).toFixed(2)}px`;
      f.textContent = w.textContent = q.c; f.style.background = `linear-gradient(90deg, ${stops}) ${(x0 - q.x + drift).toFixed(2)}px 0 / ${W.toFixed(1)}px 100% no-repeat`;
      f.style.webkitBackgroundClip = f.style.backgroundClip = "text";
      l.append(f, w); box.append(l);
      return { l, w, x: q.x + q.w / 2, k: 1 };
    });
    nmLayer.append(box);
    return { box, on, x0, x1: end.x + end.w, y: at[0].base, fs: parseFloat(css.fontSize) };
  }
  const drop = (n) => { if (n) n.box.remove(); };
  function pose(q, k, hi) {
    q.k = k; q.l.style.transform = `scaleY(${k.toFixed(4)})`; q.l.style.visibility = k < 0.02 ? "hidden" : ""; q.w.style.opacity = hi.toFixed(3);
  }
  function drawName(a, b, ms) {
    if (!way.on) return false;
    const { low, high, fs } = way, x = passed(), first0 = run.p < 1, last = run.aim && run.p >= run.aim.b - 1, mid = M.mid;
    // from the width of one name to that of the next
    const half = fs * 3.3, rest = wide() ? [way.mid - half, way.mid + half] : [mid, mid + half * 2], to = last && high ? [high.x0, high.x1] : first0 && low ? [low.x0, low.x1] : rest, e = 1 - Math.exp(-ms / 110);
    way.x0 += (to[0] - way.x0) * e; way.x1 += (to[1] - way.x1) * e;
    if (high) { way.y += (high.y - way.y) * e; }
    const head = way.x0 + (way.x1 - way.x0) * x;
    if (low) { let any = false; for (const q of low.on) { const k = first0 ? 1 - smooth(part(head, q.x - fs * 0.15, fs * 0.8)) : Math.max(0, q.k - ms / 90); pose(q, Math.min(q.k, k), 1 - k); any = any || q.k > 0.01; } if (!any) { drop(low); way.low = null; } }
    let left = b === null || b < 0;
    if (high && last) {
      const reach = b !== null && b >= 0 ? high.x1 + b * fs * 0.0105 : high.x0 + (high.x1 - high.x0) * x;
      for (const q of high.on) {
        const u = part(reach, q.x, fs * 1.9); if (u < 1) left = true;
        pose(q, u <= 0 ? 0 : outBack(u, 2), 1 - smooth(part(reach, q.x + fs * 0.7, fs * 2.2)));
        if (reach < q.x + fs * 2.9) left = true;
      }
    }
    // the route: its stages, and the runner on it
    const op = Math.min(part(a, 0, 140), b === null || b < 0 ? 1 : 1 - part(b, 0, 220));
    road.style.visibility = op > 0 ? "visible" : "hidden";
    if (op > 0) {
      const pad = fs * 0.5, w = way.x1 - way.x0, H = fs * 1.5, g = rctx, d = fits(road, Math.ceil(w / 8) * 8 + pad * 2, H), y = H - fs * 0.3, hot = last ? toHex(D.look.a).map((v) => Math.round(255 + (v - 255) * 0.5)) : [238, 242, 250], c = (o) => `rgba(${hot},${(o * op).toFixed(3)})`;
      road.style.width = `${road.width / d}px`; road.style.height = `${H}px`;
      road.style.transform = `translate(${(way.x0 - pad).toFixed(2)}px, ${(way.y - y).toFixed(2)}px)`;
      g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, road.width, H); g.lineCap = "round";
      const X = pad + w * x, gone = last ? 1 : 0;                   // the last time, the letters stay instead of it
      g.lineWidth = Math.max(1.4, fs * 0.05);
      if (!gone || x < 1) { g.strokeStyle = c(0.24); g.beginPath(); g.moveTo(gone ? X : pad + (first0 ? 0 : 0), y); g.lineTo(first0 ? X : pad + w, y); g.stroke(); }
      const tail = Math.max(pad, X - w * 0.5), t = g.createLinearGradient(tail, 0, X, 0);
      t.addColorStop(0, c(0)); t.addColorStop(1, c(0.95)); g.strokeStyle = t; g.beginPath(); g.moveTo(tail, y); g.lineTo(X, y); g.stroke();
      for (let i = 0; i < 7; i++) {
        const at = i / 6; if ((gone && at < x) || (first0 && at > x)) continue;
        const age = ((x - at) % 1 + 1) % 1, k = first0 || at <= x ? Math.exp(-age * 5) : 0;
        g.fillStyle = c(0.42 + 0.58 * k); g.beginPath(); g.arc(pad + w * at, y, fs * (0.06 + 0.055 * k), 0, 7); g.fill();
      }
      const beam = g.createLinearGradient(0, y - fs * 1.1, 0, y);     // what it reads with
      beam.addColorStop(0, c(0)); beam.addColorStop(1, c(0.6)); g.fillStyle = beam; g.fillRect(X - fs * 0.025, y - fs * 1.1, fs * 0.05, fs * 1.1);
      g.fillStyle = c(1); g.shadowColor = c(0.9); g.shadowBlur = fs * 0.35 * d; g.beginPath(); g.arc(X, y, fs * 0.115, 0, 7); g.fill(); g.shadowBlur = 0;
    }
    return left;
  }

  const numbers = window.Calc.readout(statEls, (el) => !!el.dataset.live);      // what is counting down stays
  const calc = window.Calc.timing({
    still, wake: () => wake(),
    begin() {
      Ai.stop();
      const going = hud.classList.contains("calc"), now = performance.now();
      if (going && face.width > 1) { const c = document.createElement("canvas"); c.width = c.height = face.width; c.getContext("2d").drawImage(face, 0, 0); first = c; }      // from what is seen
      else first = snapshot();
      final = null; run.p = 0; run.now = now; run.aim = null;
      passing = window.Calc.passing(lastData ? lastData.category : "", Math.floor(Math.random() * 20)); ghost.now(lastData && lastData.category);
      drop(way.low); way.low = way.high; way.high = null;
      if (!way.on) {
        way.low = build(D.spec ? D.look.stops : BRAND.stops);
        const n = way.low; if (n) Object.assign(way, { on: true, x0: n.x0, x1: n.x1, y: n.y, fs: n.fs, mid: (n.x0 + n.x1) / 2 });
      }
      nmDan.style.visibility = way.on ? "hidden" : "";
      numbers.begin(); readAgain();
      paint(hud, IDLE); hud.classList.add("calc"); sizes();
      act.stop(); drops.fade();                     // the last result's dots are not this map's
    },
    show(d) { apply(d, false); },
    aim(d) {
      const a = run.p, b = Math.floor(a) + 2, ms = 300 + 170 * (b - a - 1);
      apply(d, true);
      run.aim = { a, b, ms }; run.now = performance.now(); sizes();
      if (way.on) { drop(way.high); way.high = build(D.look.stops); if (way.high) for (const q of way.high.on) pose(q, 0, 1); }
      return ms;
    },
    hit() { hud.classList.remove("calc"); strike(); aiSoon(620); },
    draw(now, a, b) {
      const ms = Math.min(100, now - run.was || 16); run.was = now;
      if (b !== null && run.aim) { const u = part(b, -run.aim.ms, run.aim.ms); run.p = lerp(run.aim.a, run.aim.b, u * (1.7 - 0.7 * u)); }
      drawFace(b); drawDial(a, b);
      let left = drawName(a, b, ms);
      const x = passed();
      numbers.each((q) => {
        const off = 1 - smooth(part(a, q.i * 30, 240)), at = (q.i + 0.5) / statEls.length;
        const t = q.goal === null ? 0 : now - q.at - (b === null ? 0 : q.i * 55), k = outExpo(part(t, 0, 640));                // up to its own as soon as it is known
        if (q.goal !== null && t < 640) left = true;
        q.el.style.opacity = Math.max(off, k, 0.3 + 0.5 * Math.exp(-(((x - at + 1) % 1) * 4.5))).toFixed(3);
        return Math.max(q.v0 * off, (q.goal || 0) * k);
      }, now);
      return b === null || b < 640 || left;
    },
    end() {
      hud.classList.remove("calc");
      drawFace(1); drawDial(0, null); numbers.end(); for (const el of statEls) el.style.opacity = "";
      drop(way.low); drop(way.high); way.low = way.high = null; way.on = false; road.style.visibility = "hidden";
      nmDan.style.visibility = ""; run.aim = null; first = final = null;
      nmDan.getAnimations().forEach((x) => { x.currentTime = 0; });       // its colours go on from where the letters left them
      fitDan();
    },
    none() { paint(hud, D.look); },
  });
  // the card got another size while analysing (the preview of the panel opens with one and
  // takes its own at once), or its font arrived: the route goes where the name is now
  let laid = "";
  const placed = () => { if (`${nmLayer.clientWidth}x${nmLayer.clientHeight}` !== laid) Ai.stop(); sizes(); const at = `${nmLayer.clientWidth}x${nmLayer.clientHeight}`; if (at === laid) return; laid = at; calc.relayout(); };
  new ResizeObserver(placed).observe(nmLayer);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => calc.relayout());
  // the finish line: the emblem is already there, and this is its light
  function strike() {
    const E = { duration: 950, easing: EASE };
    nmEmb.animate([{ transform: "none", filter: "none" }, { transform: "scale(1.2)", filter: "brightness(2.3)", offset: 0.2 }, { transform: "scale(.96)", filter: "brightness(1.25)", offset: 0.52 }, { transform: "none", filter: "none" }], { duration: 640, easing: "ease-out" });
    nmWrap.querySelector(".cx-glow").animate([{ opacity: 1, transform: "scale(1.75)" }, { opacity: 0.26, transform: "scale(1)" }], E);
    nmWrap.querySelectorAll(".cx-ring").forEach((r, i) => r.animate([{ opacity: 0.9, transform: "scale(1.2)" }, { opacity: 0, transform: `scale(${2.1 + i * 0.6})` }], { duration: 640 + i * 140, delay: i * 90, easing: EASE, fill: "backwards" }));
    nmEmb.querySelectorAll(".cx-m, .sign").forEach((m, i) => m.animate(
      [{ transform: "scale(0)" }, { transform: "scale(1.5)", offset: 0.6 }, { transform: "none" }], { duration: 340, delay: 160 + i * 130, easing: "ease-out", fill: "backwards" }));
    if (!courseOn) drops.pop(nmWrap.offsetLeft + nmWrap.offsetWidth / 2, nmWrap.offsetTop + nmWrap.offsetHeight / 2, nmWrap.offsetWidth * 0.8);
  }
  // the rate of the map, in the colour of its mod: " · DT 1.3×"
  const modTag = () => (D.mod ? ` · <b class="cx-mod" data-mod="${/^(DT|NC|HT)/.exec(D.mod)?.[0] || ""}">${D.mod}</b>` : "");
  // overlay.js marks the wait for a result with is-computing
  let computing = false, wasWide = wide();
  new MutationObserver(() => {
    const on = hud.classList.contains("is-computing");
    if (on !== computing) { computing = on; if (on) calc.start(); else calc.cancel(); }
    if (wide() !== wasWide) { wasWide = wide(); picture.stop(); calc.relayout(); }       // L changed the layout
    fitDan();
  }).observe(hud, { attributes: true, attributeFilter: ["class"] });

  // ── another map ──────────────────────────────────────────────────────────
  // a soft light goes over the last picture and leaves the next one behind it;  the
  // lines of text push each other out upwards
  const veil = document.createElement("canvas"), vctx = veil.getContext("2d");
  const picture = window.Calc.card({
    hud, bg: $("danBg"), still, bare: () => root.classList.contains("compat-transparent"), wake: () => wake(), ms: 900, soft: true,
    mix(c, w, h, A, B, u) {
      const e = u * u * (3 - 2 * u), soft = w * 0.34, X = e * (w + soft), zoom = (g, im, o) => g.drawImage(im, -o, (-o * h) / w, w + o * 2, h + (o * 2 * h) / w);
      zoom(c, A, e * w * 0.03);
      if (veil.width !== w || veil.height !== h) { veil.width = w; veil.height = h; }
      vctx.globalCompositeOperation = "copy"; zoom(vctx, B, (1 - e) * w * 0.045);
      const m = vctx.createLinearGradient(X - soft, 0, X, 0);
      m.addColorStop(0, "rgba(0,0,0,1)"); m.addColorStop(0.5, "rgba(0,0,0,.5)"); m.addColorStop(1, "rgba(0,0,0,0)");
      vctx.globalCompositeOperation = "destination-in"; vctx.fillStyle = m; vctx.fillRect(0, 0, w, h);
      c.drawImage(veil, 0, 0);
      const l = c.createLinearGradient(X - soft, 0, X + soft * 0.15, 0), o = 0.17 * Math.sin(Math.PI * u);
      l.addColorStop(0, "rgba(255,255,255,0)"); l.addColorStop(0.72, `rgba(255,255,255,${o.toFixed(3)})`); l.addColorStop(1, "rgba(255,255,255,0)");
      c.fillStyle = l; c.fillRect(X - soft, 0, soft * 1.15, h);
    },
  });
  window.__danSkinBackground = (url) => { act.stop(); picture.show(url); };
  window.Calc.lines([
    { el: hud.querySelector(".nm-title"), key: () => hud.querySelector(".nm-title").textContent },
    { el: hud.querySelector(".nm-meta"), key: () => `${$("nm-diff-src").textContent}|${hud.querySelector(".nm-artist").textContent}` },
    { el: nmKick, key: () => nmKick.textContent },
  ], {
    moves: () => !still() && !courseOn, ms: [340, 620, 130, 55],
    out: [{ transform: "none", clipPath: "inset(0 -9px 0 -9px)", opacity: 1 }, { transform: "translateY(-100%)", clipPath: "inset(100% -9px 0 -9px)", opacity: 0.2 }],
    in: [{ transform: "translateY(100%)", clipPath: "inset(0 -9px 100% -9px)" }, { transform: "none", clipPath: "inset(0 -9px -9px -9px)" }],
  });

  // wide: a name longer than its room is made smaller, never cut
  let danFit = "";
  function fitDan() {
    const tight = nmLayer.classList.contains("wide-emb"), key = `${wide()}|${tight}|${nmDan.textContent}`;
    if (key === danFit) return;
    danFit = key;
    nmDan.style.fontSize = "";
    if (!wide() && !tight) return;
    const room = nmDan.clientWidth, need = nmDan.scrollWidth;
    if (need > room + 1) nmDan.style.fontSize = `${Math.floor(parseFloat(getComputedStyle(nmDan).fontSize) * room / need * 2) / 2}px`;
  }
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { danFit = ""; fitDan(); });

  let given = null;                                          // the last result, shown already or not
  window.__danSkinData = (d) => { given = d || given; if (d && !calc.result(d)) apply(d, false); };
  function kicker(d) {
    const cat = String(d.category || "");
    nmKick.textContent = `${cat.replace(/\s*4K$/, " 4K") || "DanOverlay"} · `;
    // the type of a rice chart; a long-note course is graded on something else
    const type = /\bLN\b/.test(cat) ? "" : String(d.chartType || "");
    if (type) nmKick.appendChild(document.createElement("b")).textContent = type;
    else nmKick.append("estimated dan");
    D.mod = String(d.mod || "");
    if (D.mod) nmKick.insertAdjacentHTML("beforeend", modTag());
  }
  // The map's dan as it is drawn, here and on the results screen: from the dan itself,
  // which the card may still be on its way to show
  function specOf(d) {
    if (!d) return null;
    const count = Number(d.tierCount) || 0, q = count >= 1 && count <= 5 ? count - 1 : -1;
    const own = { dp: Number(d.dp) || 0, reform: !!d.reformLabel, sub: String(d.tierName || "").toUpperCase() || "—" };
    if (own.reform) {
      const i = level(own.dp).i;
      return { ...reformSpec({ i, q }), ...own, title: i < 10 ? courseName(i) : DAN[i].toUpperCase() };
    }
    return { img: d.emblem || "", text: d.symbol, look: lookFromPalette(d.palette), q, fx: "shine", ...own, title: String(d.danTitle || "").toUpperCase() };
  }
  // landing: the last lap has started (calc.aim), and strike() comes at its end
  function apply(d, landing) {
    if (d.reformLabel && Ai.waiting && (still() || courseOn || CLK.state === 2)) Ai.gold(true);        // no time for its arrival
    lastData = d; ghost.of(d.category);
    const cat = String(d.category || ""), spec = specOf(d), q = spec.q;
    D.dp = spec.dp; D.reform = spec.reform; D.look = spec.look; D.title = spec.title;
    D.cat = cat.replace(/\s*4K$/, " 4K");
    D.spec = spec;
    paint(hud, D.look);
    setEmblem(nmEmb, spec);
    nmDan.className = "nm-dan cx-grad";
    nmDan.textContent = D.title || "—";
    const n = Array.from(nmDan.textContent).length;
    if (n > 13) nmDan.dataset.len = "l"; else if (n > 9) nmDan.dataset.len = "m"; else delete nmDan.dataset.len;
    fitDan();
    nmSub.textContent = spec.sub;
    kicker(d);
    const key = `${D.title}|${cat}|${q}`;
    if (!landing && key !== D.key) land(nmWrap);
    if (!landing) aiSoon(780);
    D.key = key;
    D.ready = true;
    if (nmGraph.ok || curve) buildNormalGraph(false);
    if (courseOn) { refreshCourseLook(); groundGraph(); }
    maybeEnterCourse();
  }

  // ── a dan made with AI (../ai/ai-dan.js) ─────────────────────────────────
  // Its dan lands as any other's; then a prompt makes it again, in gold
  let aiTimer = 0;
  function aiSoon(ms) { clearTimeout(aiTimer); if (Ai.waiting && lastData && lastData.reformLabel) aiTimer = setTimeout(aiPlay, ms); }
  function aiTurn() { if (!Ai.waiting || !lastData || !lastData.reformLabel) return; Ai.gold(true); apply(lastData, true); }
  // where an emblem of the page is
  const spot = (wrap) => { let x = wrap.offsetWidth / 2, y = wrap.offsetHeight / 2; for (let e = wrap; e && e !== hud; e = e.offsetParent) { x += e.offsetLeft; y += e.offsetTop; } return { x, y, s: wrap.offsetWidth }; };
  function aiPlay() {
    if (!Ai.waiting || !lastData || !lastData.reformLabel) return;
    if (calc.on) { aiSoon(90); return; }                   // the last of its landing
    if (still() || courseOn || CLK.state === 2) { aiTurn(); return; }
    const name = window.Calc.letters(nmDan, hud, true), css = getComputedStyle(nmDan), img = nmEmb.querySelector("img"), marks = () => nmEmb.querySelectorAll(".cx-m, .sign");
    if (!name.length || !img) { aiTurn(); return; }
    act.stop(); drops.fade();
    const kick = spot(nmKick), sub = spot(nmSub), big = wide(), mid = name[0].x + (name[name.length - 1].x + name[name.length - 1].w - name[0].x) / 2;
    Ai.play({
      i: level(D.dp).i, host: hud, was: img, emb: spot(nmWrap), name, own: D.look.stops, stretch: "expanded",
      font: `${css.fontWeight} ${css.fontSize} ${css.fontFamily}`,
      prompt: { x: big ? mid : name[0].x, y: kick.y + 3.5, font: `800 ${big ? 10 : 9.5}px 'JetBrains Mono', 'Cascadia Mono', Consolas, monospace`, align: big ? "center" : "left" },
      step: { x: big ? mid : name[0].x, y: sub.y + 4, font: "800 11px 'JetBrains Mono', 'Cascadia Mono', Consolas, monospace", align: big ? "center" : "left" },
      hide: [nmEmb, nmDan, nmKick, nmSub.parentElement], dimmed: [hud.querySelector(".nm-map"), hud.querySelector(".nm-stats"), nmGraph.cv],
      turn: aiTurn,
      done(cut) {
        if (cut || still()) return;
        nmDan.getAnimations().forEach((a) => { a.currentTime = 0; });
        marks().forEach((m, i) => m.animate([{ transform: "scale(0)" }, { transform: "scale(1.5)", offset: 0.6 }, { transform: "none" }], { duration: 340, delay: i * 130, easing: "ease-out", fill: "backwards" }));
      },
    });
  }
  // the eyes of an emblem uncover some elements of the live view
  function aiEngrave(wrap, dp, list, size) {
    if (!Ai.on || still() || !list.length) return false;
    const boxOf = (el) => { const s = { x: 0, y: 0, w: el.offsetWidth, h: el.offsetHeight }; for (let e = el; e && e !== hud; e = e.offsetParent) { s.x += e.offsetLeft; s.y += e.offsetTop; } return s; };
    return Ai.engrave({ i: level(dp).i, host: hud, emb: spot(wrap), size, hits: list.map(([el, at, ms]) => ({ el, at, ms, box: boxOf(el) })) });
  }

  // ── a map was selected ───────────────────────────────────────────────────
  window.__danSkinMap = (p) => {
    mapRate = Number(p && p.mod_speed) || 1;
    const md5 = String((p && p.md5) || "");
    if (md5 && md5 === mapMd5) return;          // same chart (a mod change re-sends it)
    mapMd5 = md5;
    clearTimeout(aiTimer); Ai.map(p);
    G++;
    ripple();
    course = null; curve = null; hasSong = false; beatGrid.reset(); act.setChart(null);
    askSpectrum();
    etterna = !!p && p.game === "etterna"; askHits();
    nmGraph.ok = false; csGraph.ok = false;
    if (!sea.on) nmGraph.ctx.clearRect(0, 0, nmGraph.cv.width, nmGraph.cv.height);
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
    // the same map, but another timeline: its file came after its name
    if (courseOn && course && (!!course.marathon !== !!p.marathon || stages().length !== (p.stages || []).length)) exitCourse();
    course = p;
    act.setChart(p);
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

  function buildNormalGraph(fresh) {
    if (!curve || !course) return;
    nmGraph.build((course.first_ms || 0) - 1000, (course.last_ms || 0) + 1000);
    if (fresh && nmGraph.ok && canAnimateNow() && !courseOn) {
      if (!sea.on) ripple();
      sea.to = sample(); sea.up.fill(0); wake();
    } else if (fresh || !sea.on) { sea.on = false; nmGraph.draw(drawMs(), true); }
  }

  // Another map: its density is not known yet.  Where the runner goes by, the line of
  // the last one falls to a calm water;  when the new one is known, it rises as he
  // passes again.  On the same map he only reads it
  const SEA = 280, sea = { on: false, t0: 0, x: 0, from: null, to: null, dn: new Float64Array(SEA + 1), up: new Float64Array(SEA + 1) }, heights = new Float32Array(SEA + 1);
  function sample() {                               // the graph's line at SEA + 1 places, 0 at the foot .. 1
    const H = nmGraph.cv.height, W = nmGraph.cv.width;
    return Float32Array.from({ length: SEA + 1 }, (_, i) => 1 - nmGraph.ys[Math.round((i / SEA) * W)] / H);
  }
  function waterFrom(line, to) {
    if (!canAnimateNow() || courseOn || !nmGraph.cv.clientWidth) { sea.on = false; return; }
    const was = sea.on;
    sea.from = line; sea.to = to; sea.on = true; sea.t0 = performance.now(); sea.dn.fill(0); sea.up.fill(to && to === line ? 1 : 0);
    if (!was && !calc.on) { run.p = 0; run.now = sea.t0; }
    sea.x = along(run.p); sizes(); wake();
  }
  const ripple = () => waterFrom(sea.on ? Float32Array.from(heights) : nmGraph.ok ? sample() : null, null);
  function readAgain() { if (!sea.on && nmGraph.ok && curve) { const l = sample(); waterFrom(l, l); } }
  function drawSea(now) {
    if (!sea.on) { run.op = 0; return false; }
    const cv = nmGraph.cv, g = nmGraph.ctx, d = DPR(), t = (now - sea.t0) / 1000;
    const cw = Math.round(M.gw * d), ch = Math.round(M.gh * d), risen = sea.to && sea.up[SEA] > 0 && now - sea.up[SEA] > 460;
    if (!cw || courseOn || still() || (risen && !calc.on && run.op < 0.02) || (!sea.to && !calc.on && t > 14)) {
      sea.on = false; g.clearRect(0, 0, cv.width, cv.height);
      if (nmGraph.ok) { nmGraph.lit0 = now; nmGraph.draw(drawMs(), true); }
      return false;
    }
    if (cv.width !== cw || cv.height !== ch) { cv.width = cw; cv.height = ch; }
    const x = passed(), mark = (i) => { if (sea.to) { if (!sea.up[i]) sea.up[i] = now; } if (!sea.dn[i]) sea.dn[i] = now; };
    if (x >= sea.x) for (let i = Math.ceil(sea.x * SEA); i <= x * SEA; i++) mark(i);
    else { for (let i = Math.ceil(sea.x * SEA); i <= SEA; i++) mark(i); for (let i = 0; i <= x * SEA; i++) mark(i); }
    sea.x = x;
    const reading = calc.busy || (run.aim && run.p < run.aim.b) || !risen;
    run.op += ((reading ? 1 : 0) - run.op) * 0.14;
    for (let i = 0; i <= SEA; i++) {
      const q = i / SEA, calm = (0.11 + 0.035 * Math.sin(q * 13 - t * 4.4) + 0.022 * Math.sin(q * 29 + t * 3.1)) * Math.min(1, Math.sin(Math.PI * q) * 3);
      let h = lerp(sea.from ? sea.from[i] : calm * part(t, 0, 0.3), calm, sea.dn[i] ? inOut(part(now, sea.dn[i], 300)) : 0);
      if (sea.up[i]) { const u = part(now, sea.up[i], 460); h = lerp(h, sea.to[i], u >= 1 ? 1 : outBack(u, 1.5)); }
      heights[i] = h;
    }
    const X = (i) => (i / SEA) * cw, Y = (i) => ch - clamp(heights[i], 0, 1) * ch, hx = x * cw, o = run.op * part(x, 0, 0.05) * (1 - part(x, 0.95, 0.05));
    const path = () => { g.beginPath(); g.moveTo(0, Y(0)); for (let i = 1; i <= SEA; i++) g.lineTo(X(i), Y(i)); }, under = () => { path(); g.lineTo(cw, ch); g.lineTo(0, ch); g.closePath(); };
    g.clearRect(0, 0, cw, ch); g.lineJoin = "round";
    under(); g.fillStyle = "rgba(255,255,255,.06)"; g.fill();
    if (o > 0.01) {                                 // the light of the runner, behind him
      const r = cw * 0.16, l = g.createLinearGradient(hx - r, 0, hx, 0);
      l.addColorStop(0, "rgba(255,255,255,0)"); l.addColorStop(1, `rgba(255,255,255,${(0.3 * o).toFixed(3)})`);
      g.save(); g.beginPath(); g.rect(hx - r, 0, r, ch); g.clip(); under(); g.fillStyle = l; g.fill(); g.restore();
    }
    path(); g.strokeStyle = "rgba(5,10,24,.34)"; g.lineWidth = 3.4 * d; g.stroke();
    path(); g.strokeStyle = "rgba(238,242,250,.46)"; g.lineWidth = 1.3 * d; g.stroke();
    if (o > 0.01) {
      const y = Y(Math.round(x * SEA)), l = g.createLinearGradient(0, 0, 0, ch);
      l.addColorStop(0, "rgba(255,255,255,0)"); l.addColorStop(1, `rgba(255,255,255,${(0.6 * o).toFixed(3)})`);
      g.fillStyle = l; g.fillRect(hx - 0.6 * d, 0, 1.2 * d, ch);
      g.globalAlpha = o; g.beginPath(); g.arc(hx, y, 2.7 * d, 0, 7); g.fillStyle = "#fff"; g.shadowColor = "rgba(255,255,255,.9)"; g.shadowBlur = 9 * d; g.fill(); g.shadowBlur = 0; g.globalAlpha = 1;
    }
    return true;
  }
  // he runs while there is something to read
  function runner(now) {
    if ((calc.on || sea.on) && !run.aim) run.p += Math.min(400, now - run.now) / LAP;
    run.now = now;
  }
  new ResizeObserver(() => { sizes(); if (curve && !courseOn) buildNormalGraph(false); }).observe($("nm-graph"));

  // ── marathon view ────────────────────────────────────────────────────────
  // It takes over when a play (or a replay) of a marathon starts; while it is
  // only selected, the calculator stays.  Any other map has it too, as one stage
  // and from its first judged note (Settings > Visual > Live Performance)
  const liveAll = () => root.dataset.livePerf !== "off";
  // Etterna only counts the judgements of a play for a page that shows them (its bridge,
  // dan_overlay_gameplay.lua).  They come as osu!mania would judge the same hits, so the dan
  // is worked out as any other; the percentage, the grade and the judge are Etterna's (P.et)
  let etterna = false, asksHits = false;
  function askHits() {
    if (!etterna || (!liveAll() && !asksHits)) return;
    const on = asksHits = liveAll();
    // (the window's API may not be there yet with the first map)
    if (typeof _waitForPywebviewMethod === "function") _waitForPywebviewMethod("want_hits", 8000).then((ask) => ask && on === asksHits && ask(on), () => { });
    else window.pywebview?.api?.want_hits?.(on);
  }
  const CUTS = [[80, "A"], [93, "AA"], [99.7, "AAA"], [99.955, "AAAA"], [99.9935, "AAAAA"]];
  function setGrade(et) {
    const v = $("cs-verdict"), next = CUTS.find(([at]) => et.wife < at);
    put(v, et.grade || "D"); dress(v, `cs-verdict ${et.wife >= 93 ? "cx-grad" : ""}`);
    put($("cs-vsub"), [et.judge ? `JUDGE ${et.judge}` : "", next ? `${Math.max(0.01, next[0] - et.wife).toFixed(2)} TO ${next[1]}` : ""].filter(Boolean).join(" · "));
  }
  const single = () => !!course && !course.marathon;
  function maybeEnterCourse() {
    if (courseOn || CLK.state !== 2 || !D.ready || !course || !course.available || calc.busy) return;
    if (!course.marathon && !(liveAll() && P && P.N > 0 && stages().length)) return;
    enterCourse();
  }
  function courseLevel() { return D.reform ? level(D.dp) : null; }
  function refreshCourseLook() {
    const lv = courseLevel();
    $("cs-name").textContent = !lv ? (D.title || "COURSE") : single() ? lvName(lv) : courseName(lv.i);
    nameMap();
  }
  // The left side: the dan of what is being played, whatever the performance is.  The map;
  // in a marathon the song (k), and the course at its end (k = -1)
  let mapShown = "";
  const side = (el, name, sub = "") => {
    const html = sub ? `${name}<small>${sub}</small>` : name, key = `${wide()}|${html}`;
    if (el.fitted === key) return;
    el.fitted = key; put(el, html); el.style.fontSize = "";
    const room = el.parentElement.clientWidth, need = el.scrollWidth;       // "TRANSCENDENCE II MID" is longer than its side
    if (room && need > room) el.style.fontSize = `${(parseFloat(getComputedStyle(el).fontSize) * room / need).toFixed(2)}px`;
  };
  function nameMap(k = V.phase === "summary" || totalOn() ? -1 : V.phase === "break" ? V.card : curStage()) {
    const own = k < 0 ? D.dp : ownDan(k) || D.dp, lv = D.reform ? level(own) : null;
    put($("cs-mapk"), single() ? "MAP" : k < 0 ? "COURSE" : `STAGE ${k + 1}`);
    const key = lv ? `${lv.key}` : `${D.title}|${D.spec ? D.spec.img || D.spec.text : ""}`;
    if (key !== mapShown) {
      mapShown = key;
      setEmblem(mpEmb, lv ? { ...reformSpec(lv), q: -1 } : { ...(D.spec || { text: "?", look: D.look }), q: -1 });
    }
    if (lv) side($("cs-mapn"), DAN[lv.i].toUpperCase(), lv.sub); else side($("cs-mapn"), D.title || "—", nmSub.textContent);
    put($("cs-mapd"), D.dp ? `DP ${own.toFixed(2)}` : "");
  }
  // The right side: the dan that the accuracy is worth, and how far it is from the map's
  function namePerf(lv, own, none) {
    const el = $("cs-diff"), d = lv ? Math.round((lv.dp - own) * 10) / 10 : 0;
    pfWrap.parentElement.classList.toggle("off", !lv);
    if (lv) side($("cs-perf"), DAN[lv.i].toUpperCase(), lv.sub); else side($("cs-perf"), none);
    dress(el, `cs-diff ${!lv ? "" : d > 0 ? "up" : d < 0 ? "down" : ""}`);
    put(el, !lv ? "" : d ? `${d > 0 ? "▲" : "▼"} ${Math.abs(d).toFixed(1)} DAN` : "SAME DAN");
  }
  function enterCourse() {
    act.stop(); clearTimeout(aiTimer); Ai.stop();
    courseOn = true;
    if (Ai.waiting) aiTurn();
    const one = single();
    hud.classList.toggle("one", one); hud.classList.toggle("no-perf", !D.reform); mapShown = "";
    root.dataset.course = "on";
    hud.dataset.view = "course";
    $("cx-cs").removeAttribute("aria-hidden");
    refreshCourseLook();
    const st = stages();
    hud.style.setProperty("--n", st.length);
    $("cs-stages").innerHTML = one ? "" : st.map((s, k) => `<div class="sg" id="sg${k}"><i>${k + 1}</i><em></em><span class="v"></span></div>`).join("");
    if (!one) nameStages();
    if (one) { const sub = $("cs-sub"); sub.textContent = hud.querySelector("[data-bind=map-title]").textContent; sub.shownHtml = null; }
    resetCourseView();
    rise(Array.from($("cx-cs").children), 180);
    setTimeout(() => { land(mpWrap); if (D.reform) land(pfWrap); }, 420);
    // a dan made with AI: its eyes draw the road that is ahead
    if (Ai.on) { const my = G; setTimeout(() => { if (courseOn && my === G && !Ai.playing) aiEngrave(mpWrap, D.dp, [[$(one ? "cs-mapn" : "cs-name"), 0, 320], [$("cs-graph"), 380, one ? 700 : 950]]); }, 980); }
    wake();
  }
  function exitCourse() {
    act.stop(); Ai.stop();
    courseOn = false;
    root.dataset.course = "off";
    hud.dataset.view = "normal";
    $("cx-cs").setAttribute("aria-hidden", "true");
    if (curve) buildNormalGraph(false);          // the window may have changed size meanwhile
  }
  // the course's own level on the emblem, no stage played yet
  function resetPerf() {
    const lv = D.reform ? level((!totalOn() && ownDan(curStage())) || D.dp) : null;       // in a marathon, the song that comes
    hud.classList.toggle("no-perf", !lv);
    nameMap();
    if (lv) { setEmblem(pfEmb, { ...reformSpec(lv), q: -1 }); namePerf(null, 0, "—"); }
    V.perfKey = lv ? lv.key : null; V.candSince = 0;
  }
  // what the marathon view shows (P keeps the play's numbers)
  const V = { phase: "ready", card: -1, cardUntil: 0, resultAcc: 0, accShown: 0, accTarget: 0, accStage: -1, perfKey: null, candSince: 0 };
  function resetCourseView() {
    Object.assign(V, { phase: "ready", card: -1, cardUntil: 0, resultAcc: 0, accShown: 0, accTarget: 0, accStage: -1 });
    resetPerf();
    groundGraph();
    renderCourse(performance.now(), drawMs());
  }
  function groundGraph() { csGraph.build(); csGraph.draw(drawMs(), true); }
  new ResizeObserver(() => { if (courseOn) groundGraph(); }).observe($("cs-graph"));

  // "Whole map": the accuracy over the dan of the map.  "Played part": over the dan of
  // what has been played, which live_levels.py gives for some moments of each stage
  // In a marathon each song has its own dan, as if it were a map, with both: the same
  // file cuts them out.  The dan of the whole marathon stays for the total
  let partDans = null, asked = "", askedAt = 0;
  const byPart = () => root.dataset.livePerf === "part";
  window.__danSkinLevels = (p) => {
    if (p.md5 === mapMd5 && Math.abs((Number(p.mod_speed) || 1) - mapRate) < 0.002) partDans = { key: `${mapMd5}|${mapRate}`, stages: p.stages, own: p.own || [], done: p.done };
    if (courseOn && partDans && !single()) {
      if (V.phase === "ready" && !(P && P.N > 0) && V.perfKey !== level(ownDan(curStage()) || D.dp).key) { resetPerf(); pop(pfWrap); }
      nameStages();
    }
    wake();
  };
  function askLevels() {
    const key = `${mapMd5}|${mapRate}`, part = byPart(), want = `${key}|${part}`;
    if ((!part && (!course || !course.marathon)) || !D.reform || !mapMd5 || asked === want) return;
    asked = want; askedAt = performance.now(); if (partDans && partDans.key !== key) partDans = null;
    window.pywebview?.api?.want_levels?.(part);
  }
  const ownDan = (k) => (!single() && partDans && partDans.key === `${mapMd5}|${mapRate}` && partDans.own[k]) || 0;
  // under each song that has not been played, the dan it is
  function nameStages() {
    stages().forEach((_, i) => { const el = $(`sg${i}`), dp = D.reform ? ownDan(i) : 0; if (el) put(el.querySelector("em"), dp ? lvName(level(dp)) : ""); });
  }
  // the dan the accuracy of stage k is added to, at a time of the song (none: the whole
  // stage);  null: not known yet
  function ground(k, ms) {
    if (k < 0) return D.dp;
    if (!single()) {                                       // a marathon
      const own = ownDan(k);
      if (!byPart() || ms === undefined) return own || (performance.now() - askedAt > 6000 || (partDans && partDans.done) ? D.dp : null);
    } else if (!byPart()) return D.dp;
    const L = partDans && partDans.key === `${mapMd5}|${mapRate}` ? partDans.stages[k] : null;
    // none after a while (a chart it cannot cut): as with the whole map
    if (!L || !L.length) return performance.now() - askedAt > 6000 || (partDans && partDans.done) ? D.dp : null;
    // it ends in the dan of the map (a simfile's long notes are read another way when it is cut)
    const last = L[L.length - 1][1], fix = single() && partDans.done ? D.dp / last : 1;
    const i = ms === undefined ? -1 : L.findIndex(([t]) => t >= ms);
    if (i < 0) return last * fix;
    if (i === 0) return L[0][1] * fix;
    const [t0, a] = L[i - 1], [t1, b] = L[i];
    return (a + (b - a) * ((ms - t0) / Math.max(1, t1 - t0))) * fix;
  }
  // what is still to come of a stage (DanLevels.road), from the strain of the chart and its
  // density;  null: not known, and the accuracy so far is taken for the end's
  let ways = { key: "", list: [] };
  function wayOf(k) {
    const s = stages()[k], a = typeof _lastAnalysisPayload === "undefined" ? null : _lastAnalysisPayload, g = a && a.strain_graph;
    if (!s || !curve || !g || a.md5 !== mapMd5 || Math.abs((Number(a.mod_speed) || 1) - mapRate) > 0.002) return null;
    const key = `${mapMd5}|${mapRate}|${curve.length}|${stages().length}`;
    if (ways.key !== key) ways = { key, list: [] };
    if (ways.list[k] === undefined) {
      // ISOR counts its times from the first note, and the stages go by the song's
      const at = a.engine === "isor" ? (course.first_ms || 0) / (mapRate || 1) : 0;
      ways.list[k] = window.DanLevels.road(nps, at ? { values: g.values, times: (g.times || []).map((t) => t + at) } : g, s.start, s.end, mapRate);
    }
    return ways.list[k] && { share: ways.list[k], total: notesOf(s) };
  }
  const notesOf = (s) => (P && P.v2 ? s.n_lazer : s.n);
  // k: the stage (none: all of them);  ms: it is being played, and there is more of it to come
  function perfLevel(acc, n, k = -1, ms) {
    const dp = ground(k, ms) ?? D.dp, st = stages();
    if (ms !== undefined) return playedAt(dp, acc, n, byPart() ? null : wayOf(k));
    return playedOut(dp, acc, n, k < 0 ? st.reduce((a, s) => a + notesOf(s), 0) : st[k] ? notesOf(st[k]) : Infinity);
  }
  // These run in every frame of a play: what is already there is not written again
  // (the page worked its layout out sixty times a second for the same text)
  const put = (el, html) => { if (el.shownHtml !== html) { el.shownHtml = html; el.innerHTML = html; } };
  const dress = (el, cls) => { if (el.className !== cls) el.className = cls; };
  const style = (el, key, v) => { if (el.style[key] !== v) el.style[key] = v; };
  // a verdict that the accuracy on screen does not explain (95.50 % and CLEAR, in osu!lazer):
  // the one it goes by is told too
  const byStable = (o, brief = true) => window.DanLevels.why(o, Number(two(seen(o))), brief);
  // what is missing for the next one
  function missing(o) {
    const v = goesBy(o), next = steps().map((at, i) => [at, ["CLEAR", "OC", "HC", "PERFECT"][i]]).find(([at]) => v < at);
    return byStable(o) || (next ? `${Math.max(0.01, next[0] - v).toFixed(2)} TO ${next[1]}` : "");
  }
  function setVerdict(o, sub) {
    const v = $("cs-verdict"), [ct, ok] = clearType(o), pass = !ok && single();        // only a course asks for 96 %
    put(v, pass ? "PASS" : ct); dress(v, `cs-verdict ${ok ? "cx-grad" : pass ? "" : "bad"}`);
    put($("cs-vsub"), sub);
  }
  function curStage() {
    if (!P) return 0;
    const k = P.st.findIndex((s) => !s.done);
    return k < 0 ? P.st.length - 1 : k;
  }

  // ── the play: judgement counts → accuracy per stage ──────────────────────
  // As ScoreV1 in both games: a rainbow 300 and a 300 are 300, then 200, 100, 50, miss;
  // acc = Σ / (300·N).  v2 (its mod, and osu!lazer): a hold note is judged twice
  // A play the page joins late (OBS opened, page reloaded mid-course): tosu's
  // counts run from the start of the play, so the stages already over cannot
  // be told apart — they stay unknown ("—") instead of showing made-up
  // numbers; the stage in progress is measured from now; the overall result
  // (all counts from the start) stays exact.
  // Settings > Accuracy: the one on screen is the game's own (acc) or ScoreV1's (v1).
  // An accuracy is the game's own (`how`: what a rainbow 300 is worth in it, and whether it
  // cuts the decimals); the dan it is worth goes by ScoreV1's (v1), the same in any game
  let how = { best: 300, cut: false };
  const acc = (w, n, g) => accOf(w, n, g, how.best), two = (v) => asShown(v, how.cut && !stableAcc());
  const stableAcc = () => root.dataset.accFrom === "stable", seen = (o) => (stableAcc() ? o.v1 : o.acc);
  function newPlay(v2, N = 0, W = 0, R = 0) {
    const st = stages();
    P = { v2: !!v2, N, W, R, ms: 0, st: st.map(() => ({ n0: 0, w0: 0, g0: 0, done: false, acc: 0, v1: 0, n: 0, unknown: false })),
      finShown: false, results: false, pauses: [], paused: false };
    if (N > 0 && st.length && !single()) {              // (one stage: all the counts are its own)
      const B = bounds();
      let k = 0;
      while (k < B.length - 1 && N >= B[k]) { P.st[k].done = true; P.st[k].unknown = true; k++; }
      P.st[k].n0 = N; P.st[k].w0 = W; P.st[k].g0 = R;
      P.st[k].partial = N - (k ? B[k - 1] : 0) > 40;
    }
    if (courseOn) resetCourseView();
    hideFinal();
  }
  function bounds() {
    let c = 0;
    return stages().map((s) => (c += (P && P.v2 ? s.n_lazer : s.n)));
  }
  // marks: the counts at the end of each stage, kept by the program (stage_marks.py)
  function onHits(h, v2, ms, ended, marks) {
    const n = (k) => Number(h[k]) || 0;
    const N = n("geki") + n("300") + n("katu") + n("100") + n("50") + n("0");
    const W = 300 * (n("geki") + n("300")) + 200 * n("katu") + 100 * n("100") + 50 * n("50"), R = n("geki");
    if (!P) newPlay(v2, N, W, R);
    else if (N < P.N) {
      // A retry starts the counts again, and the song with them.  On its way to the
      // results the game has an empty score for a moment: that is the same play
      if (ended || ms > P.ms - 50) return;
      newPlay(v2);
    }
    P.v2 = !!v2;
    P.N = N; P.W = W; P.R = R; P.ms = ms;
    if (!courseOn) return;
    if (single()) { if (N) tick(); else exitCourse(); return; }      // it ends on the game's results screen; a retry waits for its first note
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
        s.acc = acc(W - s.w0, s.n, R - s.g0); s.v1 = accOf(W - s.w0, s.n); s.v2 = accOf(W - s.w0, s.n, R - s.g0, 305);
      }
      if (P.st[k + 1]) { P.st[k + 1].n0 = N; P.st[k + 1].w0 = W; P.st[k + 1].g0 = R; P.st[k + 1].partial = N - B[k] > 40; }
      if (s.unknown) fillStages(P.st, marks, how.best);
      stageDone(k);
      k++;
    }
    if (P.st.some((s) => s.unknown || s.partial)) fillStages(P.st, marks, how.best);
    // the results are here and some note was never counted: the last stage ends with what there is
    if (ended && k === B.length - 1 && !P.st[k].done && N > P.st[k].n0) {
      const s = P.st[k];
      s.done = true; s.n = N - s.n0; s.acc = acc(W - s.w0, s.n, R - s.g0); s.v1 = accOf(W - s.w0, s.n); s.v2 = accOf(W - s.w0, s.n, R - s.g0, 305);
      stageDone(k);
    }
    tick();
  }
  function stageAcc() {
    const k = curStage(), s = P && P.st[k];
    if (!s || s.done) return { n: 0, acc: 0, v1: 0, v2: 0 };
    const n = P.N - s.n0;
    return { n, acc: acc(P.W - s.w0, n, P.R - s.g0), v1: accOf(P.W - s.w0, n), v2: accOf(P.W - s.w0, n, P.R - s.g0, 305) };
  }
  function stageDone(k) {
    const s = P.st[k];
    if (s.unknown && k < P.st.length - 1) return;   // nothing to show for it
    if (k < P.st.length - 1) {
      // the main row shows this stage's result during the rest
      V.phase = "break"; V.card = k; V.resultAcc = seen(s); V.cardUntil = performance.now() + 2600;
      if (totalOn()) {                                  // the course's stays, and says how the stage went
        const o = overall();
        V.accShown = V.accTarget = seen(o); put($("cs-acc"), `${two(seen(o))}<small>%</small>`);
        setVerdict(o, `STAGE ${k + 1} · ${two(seen(s))}%`);
        return;
      }
      const lv = D.reform ? perfLevel(s.v1, s.n, k) : null;
      swap(csMain, () => {
        put($("cs-acc"), `${two(seen(s))}<small>%</small>`);
        nameMap();
        if (lv) { namePerf(lv, ownDan(k) || D.dp); setEmblem(pfEmb, { ...reformSpec(lv), q: -1 }); V.perfKey = lv.key; }
        setVerdict(s, byStable(s) || `STAGE ${k + 1} RESULT`);
        land(pfWrap);
        if (Ai.on && lv) requestAnimationFrame(() => { if (courseOn && V.phase === "break") aiEngrave(pfWrap, lv.i + 1, [[$("cs-acc"), 260, 420], [$("cs-perf"), 700, 200], [$("cs-verdict"), 920, 260]]); });
      });
    } else {
      setTimeout(showSummary, 450);
    }
  }
  // the whole course: every count since the play started (exact even when the
  // page joined late)
  function overall() {
    return { n: P.N, acc: acc(P.W, P.N, P.R), v1: accOf(P.W, P.N), v2: accOf(P.W, P.N, P.R, 305) };
  }
  // Settings > Accuracy in marathons: the large number is the stage's, or the whole course's so far (as the
  // game's).  With the course's, the dans are the course's too, and the header has the stage
  const totalOn = () => root.dataset.accShow === "total" && !single();
  const shownAcc = () => (!P ? { n: 0, acc: 0, v1: 0, v2: 0 } : totalOn() ? overall() : stageAcc());
  // the accuracy alone decides; pauses are only counted
  function courseResult(o) {
    const [, ok] = clearType(o);
    return ok ? { word: "CLEARED", sub: "COURSE CLEARED", cls: "" } : { word: "NOT CLEARED", sub: "COURSE FAILED", cls: "pz" };
  }
  function showSummary() {
    if (!P || !courseOn) return;
    const o = overall(), r = courseResult(o), lv = D.reform ? perfLevel(o.v1, o.n) : null;
    V.phase = "summary"; V.card = -1; V.resultAcc = seen(o);
    swap(csMain, () => {
      put($("cs-acc"), `${two(seen(o))}<small>%</small>`);
      nameMap();
      if (lv) { namePerf(lv, D.dp); setEmblem(pfEmb, { ...reformSpec(lv), q: -1 }); V.perfKey = lv.key; }
      setVerdict(o, byStable(o) || r.sub);
      land(pfWrap);
    });
    setTimeout(showFinal, 600);
  }

  // ── the end of a play: result and the dan it was played at (../result/) ──
  // Marathons in the course view have their own, with every stage (showFinal)
  const splash = window.ResultSplash.create(hud);
  window.__danSkinResult = (r) => {
    if (courseOn && !single()) return;
    if (courseOn) exitCourse();                    // one map: the result is this one
    splash.show({ ...r, map: r.dan === "ready" ? specOf(given) : null });
  };
  window.__danSkinRegrade = splash.regrade;
  window.__danSkinResultDan = (r) => splash.dan({ ...r, map: r.dan === "ready" ? specOf(given) : null });
  function followResult(p) {
    const state = Number(p.game_state) || 0;
    if (state === 2) splash.hide();
    else if (state === 7) { if (p.results_ready !== false) splash.update(window.ResultSplash.percent(p.results_accuracy), p.result_id, p.osu_accuracy, p.v2_accuracy); }
    else splash.leave();
  }

  // ── results splash: once per course ──────────────────────────────────────
  let finTimer = 0;
  function showFinal() {
    if (!P || P.finShown || V.phase !== "summary") return;
    P.finShown = true;
    if (root.dataset.resultFx === "off") return;      // the view itself already says how it went
    const o = overall(), [ct, ok] = clearType(o), lv = D.reform ? perfLevel(o.v1, o.n) : null;
    const r = courseResult(o), nz = pauseCount();
    $("fin-k").innerHTML = `${$("cs-name").textContent} · <span class="${r.cls}">${r.word}</span>`;
    const v = $("fin-v"); v.textContent = ct; v.className = ok ? "cx-grad" : "bad";
    $("fin-p").textContent = lv ? `PLAYING AT ${lvName(lv)}` : "";
    const z = $("fin-z");
    z.textContent = (nz ? `‖ ${nz} PAUSE${nz > 1 ? "S" : ""}` : "NO PAUSES") + (byStable(o, false) ? ` · ${byStable(o, false)}` : "");
    z.className = nz ? "pz" : "";
    setEmblem(finEmb, lv ? reformSpec(lv) : (D.spec || { text: "?", look: D.look, q: -1 }));
    $("fin-rows").innerHTML = P.st.map((s, k) => {
      const delay = `style="animation-delay:${450 + k * 120}ms"`;
      const c = pauseCount(k), lab = `S${k + 1}${c ? `<b class="pz">‖${c}</b>` : ""}`;
      if (s.unknown) {
        return `<div class="fr" ${delay}><span class="s">${lab}</span><span>—</span><span class="c">NOT TRACKED</span><span class="cx-emb"></span><span class="pl"></span></div>`;
      }
      const [t, okk] = clearType(s);
      const pl = D.reform ? lvName(perfLevel(s.v1, s.n, k)) : "";
      return `<div class="fr" ${delay}><span class="s">${lab}</span><span>${two(seen(s))}%</span>` +
        `<span class="c ${okk ? "ok" : "bad"}">${t}</span><span class="cx-emb" id="fe${k}"></span><span class="pl">${pl}</span></div>`;
    }).join("");
    P.st.forEach((s, k) => { const el = $(`fe${k}`); if (el && D.reform && !s.unknown) setEmblem(el, reformSpec(perfLevel(s.v1, s.n, k))); });
    fin.classList.remove("show"); void fin.offsetWidth; fin.classList.add("show");
    fin.removeAttribute("aria-hidden");
    setTimeout(() => land(finWrap), 120);
    if (Ai.on && lv && !still()) {                     // each song comes out of the noise as the eyes get to its line
      const rows = [...$("fin-rows").children];
      for (const r of rows) { r.style.animation = "none"; r.style.opacity = 1; r.style.transform = "none"; }
      setTimeout(() => { if (fin.classList.contains("show")) aiEngrave(finWrap, lv.i + 1, [[$("fin-acc"), 0, 380], ...rows.map((r, k) => [r, 480 + k * 330, 270])], 0.8); }, 700);
      rows.forEach((r) => { r.style.clipPath = "inset(0 100% 0 0)"; });
      rows.forEach((r, k) => { const e = r.querySelector(".cx-emb"); if (e && e.firstChild) { Ai.noise(e, 0, 1); setTimeout(() => Ai.noise(e, 1, 420), 700 + 480 + k * 330 + 170); } });
    }
    const t0 = performance.now(), el = $("fin-acc");
    const count = (t) => {
      const f = Math.min(1, (t - t0) / 900), e = 1 - Math.pow(1 - f, 3);
      el.innerHTML = `${two(seen(o) * e)}<small>%</small>`;
      if (f < 1 && fin.classList.contains("show")) requestAnimationFrame(count);
    };
    if (canAnimateNow()) requestAnimationFrame(count); else el.innerHTML = `${two(seen(o))}<small>%</small>`;
    clearTimeout(finTimer);
    finTimer = setTimeout(hideFinal, 12000);
  }
  function hideFinal() { if (Ai.playing && fin.classList.contains("show")) Ai.stop(); clearTimeout(finTimer); fin.classList.remove("show"); fin.setAttribute("aria-hidden", "true"); }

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

  // Neither a play nor its results: the menu.  A marathon waits a moment first, for its
  // results or because the game only said so by mistake
  let leaveTimer = 0;
  function leaving() {
    clearTimeout(leaveTimer);
    if (!leftAt || !(P || courseOn)) return;
    const wait = !P || P.results ? 0 : V.phase === "summary" ? 4000 : courseOn && !single() ? 900 : 0;
    const rest = wait - (performance.now() - leftAt);
    if (rest > 0) { leaveTimer = setTimeout(leaving, rest + 5); return; }
    const marked = P && P.pauses.length;
    P = null; hideFinal();
    if (courseOn) exitCourse();
    if (marked) nmGraph.draw(drawMs(), true);      // its pauses go with it
  }

  window.__danSkinPlay = (p) => {
    if (!p) return;
    const state = Number(p.game_state) || 0;
    if (p.hits) how = { best: Number(p.max_weight) || 300, cut: !!p.lazer };
    followResult(p);
    beatGrid.report(p);
    preview = !!p.preview;
    showLeft(p);

    if (state === 2) {
      leftAt = 0;
      if (p.hits) {
        const wife = Number(p.wife), et = p.wife != null && Number.isFinite(wife) ? { wife, grade: p.grade, judge: Number(p.judge) || 0 } : null;
        if (P) P.et = et;
        onHits(p.hits, p.score_v2, Number(p.ms) || 0, false, p.marks);
        P.et = et;
      }
      else if (!P) newPlay(p.score_v2);
      askLevels();
      maybeEnterCourse();
    } else if (state === 7) {
      leftAt = 0;
      if (courseOn && single()) exitCourse();
      if (P && p.hits) onHits(p.hits, p.score_v2, P.ms, true, p.marks);
      if (P) { P.results = true; if (V.phase === "summary") showFinal(); }
    } else if (P || courseOn) {
      if (!leftAt) leftAt = performance.now();
      leaving();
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
    if (P) {
      const was = P.paused; P.paused = !!p.paused;
      if (Ai.on && courseOn && was !== P.paused && !still()) Ai.noise(pfEmb, P.paused ? 0.3 : 1, P.paused ? 380 : 420);       // it stops generating
    }
    if (list && list.length !== had) {
      const st = stages();
      P.pauses = list.filter((ms) => !st.length || ms >= st[0].start).map((ms) => {
        let k = 0;
        for (let i = 0; i < st.length; i++) if (ms >= st[i].start - 1500) k = i;
        return { ms, stage: k };
      });
      (courseOn ? csGraph : nmGraph).draw(drawMs(), true);
      if (P.pauses.length > had && canAnimateNow()) {
        (courseOn ? $("cs-tag") : pzTag).animate([{ transform: "scale(1.12)" }, { transform: "none" }], { duration: 380, easing: EASE });
      }
    }
    const n = pauseCount(), text = n && Number(p.game_state) === 2 ? `‖${n}` : "";
    if (pzTag.textContent !== text) pzTag.textContent = text;
  }
  // what is left of the song, as LEFT in the normal view
  const left = (ms) => { const s = Math.max(0, Math.ceil((course.last_ms - Math.max(ms, course.first_ms || 0)) / (CLK.speed || 1) / 1000 - 0.5)); return `-${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
  const pauseCount = (stage) => (P ? P.pauses.filter((p) => stage === undefined || p.stage === stage).length : 0);

  // what tosu reports, smoothed for the eye (runs with every report)
  function tick() {
    if (!courseOn || !P) return;
    if (V.phase !== "live" && V.phase !== "ready") return;
    const whole = totalOn(), k = whole ? -1 : curStage(), a = shownAcc();
    V.accTarget = P.et && single() ? P.et.wife : seen(a);
    if (a.n === 0) { V.accShown = 0; return; }
    if (V.accStage !== k) { V.accShown = V.accTarget; V.accStage = k; }
    if (!D.reform || (!whole && ground(k, P.ms) === null)) return;
    // far under 90 % the level would say nothing: the map's own stays (as on the results)
    const low = single() && a.v1 < 90 && a.n > 150, lv = low ? { key: "low" } : whole ? perfLevel(a.v1, a.n) : perfLevel(a.v1, a.n, k, P.ms), now = performance.now();
    if (lv.key !== V.perfKey) {
      // the shown level follows once the estimate has been elsewhere for 0.7 s
      if (!V.candSince) V.candSince = now;
      else if (now - V.candSince > 700) {
        V.perfKey = lv.key; V.candSince = 0;
        setEmblem(pfEmb, { ...reformSpec(low ? courseLevel() : lv), q: -1 }); pop(pfWrap);
        if (Ai.on && !still()) { Ai.noise(pfEmb, 0, 1); Ai.noise(pfEmb, 1, 300); }
      }
    } else V.candSince = 0;
    // the name goes with its emblem; how far it is from the map moves with every report
    if (V.perfKey === "low") namePerf(null, 0, P.et ? "TOO LOW" : "UNDER 90%");
    else if (lv.key === V.perfKey) namePerf(lv, (!whole && ownDan(k)) || D.dp);
  }

  function renderCourse(now, ms) {
    const st = stages(), N = st.length;
    if (!N) return;
    const k = curStage(), a = shownAcc(), whole = totalOn();
    const span = st[N - 1].end - st[0].start, sp = CLK.speed || 1;
    if (V.phase === "ready" && a.n > 0) V.phase = "live";
    // the header: the song, or how the whole course goes;  pauses and rate;  what is left
    if (V.phase === "break") {
      const nx = st[V.card + 1];
      const rest = Math.max(0, (nx.start - ms) / 1000 / sp).toFixed(1);
      put($("cs-sub"), Ai.on ? `&gt; generating stage ${V.card + 2}, but better... ${rest}s` : `Stage ${V.card + 2} in ${rest}s`);
      if (ms >= nx.start - 150 && now >= V.cardUntil) {
        V.phase = "live"; V.card = -1;
        if (whole) nameMap(); else swap(csMain, () => resetPerf());
      }
    } else if (!single()) {
      const o = P && P.N ? overall() : null, r = V.phase === "summary" ? courseResult(o) : null;
      put($("cs-sub"), r ? `<span class="${r.cls}">${r.word}</span>` : o ? whole ? `Stage ${k + 1}${stageAcc().n ? ` · ${two(seen(stageAcc()))}%` : ""}` : `Total ${two(seen(o))}%` : `${N} stages · ${fmt(span / sp)}`);
    }
    const pz = pauseCount(), stopped = P && P.paused && CLK.state === 2;
    put($("cs-tag"), `${stopped ? `<span class="pz blink">${Ai.on ? "&gt; STOPPED" : "PAUSED"}</span>` : ""}${pz ? `<span class="pz">‖${pz}</span>` : ""}${modTag().replace(" · ", "")}`);
    put($("cs-time"), V.phase === "summary" ? "" : left(ms));
    if (V.phase === "live" || V.phase === "ready") {
      V.accShown = Math.abs(V.accTarget - V.accShown) < 0.004 ? V.accTarget : V.accShown + (V.accTarget - V.accShown) * 0.18;
      if (a.n === 0) V.accShown = 0;
      put($("cs-acc"), `${two(V.accShown)}<small>%</small>`);
      if (a.n && P.et && single()) setGrade(P.et);
      else if (a.n) setVerdict(a, missing(a));
      else { const v = $("cs-verdict"); dress(v, "cs-verdict none"); put(v, "—"); put($("cs-vsub"), single() ? "READY" : `STAGE ${k + 1} · READY`); }
    }
    csGraph.draw(ms);
    if (single()) return;
    st.forEach((s, i) => {
      const el = $(`sg${i}`); if (!el) return;
      const x = P && P.st[i], done = !!(x && x.done), unknown = done && x.unknown, live = !done && i === k && V.phase === "live";
      dress(el, `sg${live ? " live" : done && !unknown ? (clearType(x)[1] ? " done" : " done fail") : ""}`);
      const c = pauseCount(i);
      put(el.querySelector(".v"), `${unknown ? "—" : done ? two(seen(x)) : ""}${c ? `<b class="pz">‖${c}</b>` : ""}`);
    });
  }

  // the window size is the layout's (L), the same for normal maps and marathons
  window.__danSkinCourseActive = () => courseOn;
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
  let ceil = -60, eP = 0, fm = 0, fv = 0, top = 1e-4, lastHit = -1e9;
  let kick = 0, lightGain = 1;                              // kick: the pulse now, 0..1
  const swell = window.BeatGrid.swell();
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
    lightGain = 1;
    swell.hit(performance.now(), s);
    if (s > 0.6 && beatOn()) ringOut(courseOn ? pfWrap : nmWrap, s);
  }
  function hear(now) {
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
  }
  window.__danSkinEnvelope = (p) => {
    if (p && p.md5 && mapMd5 && p.md5 !== mapMd5) return;
    hasSong = true;
    beatGrid.setEnvelope(p);
    act.setAudio(p);
  };

  let hasSong = false;                                       // its envelope is here
  const paintBg = window.BeatGrid.background({ art, scrim, light });
  let lastWrap = null, lastPulse = "";
  // the parts of the background have a layer each only while they pulse (skin.css)
  let beatsAt = -1e9;
  function beats(now) {
    if (kick > 0) beatsAt = now;
    const on = now - beatsAt < 2500;
    if (on !== hud.classList.contains("beats")) hud.classList.toggle("beats", on);
    return on;
  }
  function applyPulse() {
    const k = kick * (canAnimateNow() ? 1 : 0.3), wrap = courseOn ? (hud.classList.contains("no-perf") ? mpWrap : pfWrap) : nmWrap;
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
  // Python works the song out only for a page that asks.  With the chart's own
  // beats this needs just how loud the song is, once; without them, its spectrum
  async function askSpectrum() {
    if (document.hidden || (!beatOn() && !bgOn() && !act.waiting()) || (hasSong && beatGrid.planned())) return;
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
  const anim = window.BeatGrid.loop(frame);
  function frame(now) {
    if (document.hidden) { act.stop(); Ai.stop(); swell.stop(); kick = 0; applyPulse(); settleAll(now); return false; }
    runner(now);
    const counting = calc.step(now), melts = picture.draw(now), ms = drawMs(), runs = drawSea(now);
    if (courseOn) renderCourse(now, ms);
    else if (nmGraph.ok && !runs) nmGraph.draw(ms);
    hear(now);
    if (beatOn() || bgOn()) beatGrid.step(now); else beatGrid.forget();
    drops.step();
    kick = swell.at(now);
    const acting = !calc.on && act.step(now);       // until it has put everything back
    const pulses = beats(now);
    applyPulse();
    const easing = courseOn && Math.abs(V.accTarget - V.accShown) > 0.005;
    // the song moves something here: a playhead or the chart's beats.  Without a
    // timeline it moves nothing; each report wakes the loop once more
    const moves = CLK.playing && (courseOn || nmGraph.ok || beatGrid.planned() || (act.planned() && window.Drops.heard(CLK)));
    return counting || melts || acting || runs || pulses || now - nmGraph.lit0 < 300 || moves || drops.active() || queue.length > 0 || kick > 0 || easing || (courseOn && V.phase === "break");
  }
  function wake() { if (!document.hidden) anim.wake(); }
  function settleAll(now) { calc.step(now); picture.stop(); drawSea(now); }        // not seen: everything where it ends
  document.addEventListener("visibilitychange", () => { if (!document.hidden) { wake(); askSpectrum(); } else settleAll(performance.now()); });

  // Settings changed (overlay.js _applySettings)
  window.__danSkinVizRefresh = () => {
    if (!beatOn() && !bgOn()) queue.length = 0;
    askHits();
    if (courseOn && single() && !liveAll()) exitCourse(); else maybeEnterCourse();
    if (curve && !courseOn) buildNormalGraph(false);
    applyPulse();
    askSpectrum();
  };

  // Idle look: DanOverlay brand colours and logo
  paint(hud, BRAND);
  setEmblem(nmEmb, { img: "../images/logo.svg", look: BRAND, q: -1, fx: "shine" });
  root.dataset.course = "off";
})();
