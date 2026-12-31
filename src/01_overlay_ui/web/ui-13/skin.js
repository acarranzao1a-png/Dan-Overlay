/* Pulse skin (ui-13): the dan's look and everything that moves.
 *
 * Look: per-dan gradient, accent and base colour from the website's dans.js,
 * the Reform letters as emblems (Greek dans) and DDMythical-style numerals for
 * dans 1-10 (tools/skins/make_dan_emblems.py), and the website's dan ruler.
 * The sublevel rides on the emblem as marks (LOW −−, MID-LOW −, MID none,
 * MID-HIGH +, HIGH ++) that carry the emblem's own effect.
 * The other modes use the overlay's palettes;  Celestial, Signicial and LN have
 * emblems of their own (../images/), Shoegazer and 7K a text one.
 *
 * Music: the analysis of the website player (try-vis.js) and of Fumen's
 * visualizer (DerTesti/fumen, src/lib/vis/analysis.ts; both the same): 128
 * bands spaced like hearing, an adaptive ceiling, kicks taken from the low
 * end.  Drawn like Fumen's "spectrum" style: mirrored bars (bass in the
 * middle), a solid gradient, falling peak caps, a reflection on Stage, and the
 * website's flash from the bottom on every kick.  The spectrum comes
 * from Python (audio_visualizer._compute_spectrum: the same two analysers the
 * site reads from Web Audio), ~30 per second, each stamped with the moment its
 * audio plays and drawn at that moment (see "Sync" below).
 * The bars follow the sound; the pulses (emblem, rings, flash, background)
 * fall on the beats of the chart's timing, as fast as the music feels there
 * (../beat/, shared with Course).  Without a chart's timing they fall on the
 * kicks heard in the audio.
 * The loop runs only while there is something to show; it stops by itself in
 * silence, pauses, Etterna (no audio) and while the page is hidden.
 * Settings > Music: "Beat Pulse", "Audio Visualizer" and "Background Pulse"
 * (with its Intensity) turn the parts off.
 */
(() => {
  "use strict";

  const root = document.documentElement;
  const hud = document.getElementById("hud-13");
  if (!hud) return;
  const $ = (id) => document.getElementById(id);
  const emb = $("px-emb"), embImg = $("px-emb-img"), embTxt = $("px-emb-txt");
  const glow = $("px-glow"), beam = $("px-beam"), art = $("px-art"), scrim = $("px-tint"), light = $("px-light");
  const rings = [$("px-ring-a"), $("px-ring-b")];
  const track = $("px-ruler-track"), ruler = track ? track.parentElement : null;
  const diff = $("px-diff"), diffTrack = $("px-diff-track"), diffSrc = hud.querySelector('[data-bind="map-diff"]');
  const cv = $("px-vis"), nameEl = hud.querySelector(".px-name");
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
  const beatOn = () => root.dataset.pulseBeat !== "off";
  const bgOn = () => root.dataset.pulseBg !== "off";
  const barsOn = () => root.dataset.pulseBars !== "off";
  // "Reduce Motion" in the settings (never the Windows animation setting)
  const canAnimateNow = () => !!(emb && emb.animate) && !document.documentElement.classList.contains("reduce-motion");

  // ── colours ──────────────────────────────────────────────────────────────
  // From the website (dans.js): a = accent, base = card colour, g = gradient
  const BRAND = { a: "#ff6a3d", a2: "#19bdf0", base: "#050a18", g: "#19bdf0, #6a4ff0 30%, #ff2468 58%, #ff6a3d 78%, #ffbe78" };
  const GREEK = [
    ["Alpha", "α", "alpha", "#ff8560", "#5f50dc", "#130f1e", "#7d54d6, #e5484d 42%, #ff9a4d 72%, #ffd84d"],
    ["Beta", "β", "beta", "#ffd84f", "#f07f2e", "#17120a", "#ff9247, #ffe851"],
    ["Gamma", "γ", "gamma", "#57e6b7", "#4a63ff", "#0a1416", "#ff2d55, #8a2be2 26%, #2b6bff 48%, #57e6b7 76%, #58c04f"],
    ["Delta", "δ", "delta", "#fea54b", "#9a63b4", "#160f17", "#fea54b, #c77b5e 45%, #8a5aa6"],
    ["Epsilon", "ε", "epsilon", "#ff7aa5", "#6fa3d8", "#190c16", "#fdf0d8, #e8346c 34%, #a33a94 58%, #8fc0e6 82%, #fdf5e4"],
    ["Zeta", "ζ", "zeta", "#79dbf6", "#fc937c", "#0b131b", "#fc937c, #c9a6cf 48%, #79dbf6"],
    ["Eta", "η", "eta", "#ff5a4c", "#a3160f", "#190a0a", "#ff7a64, #c01c14"],
    ["Theta", "θ", "theta", "#f8434b", "#7c0508", "#140506", "#ff5a4f, #a00a0d"],
    ["Iota", "ι", "iota", "#ff3d3d", "#4d0606", "#0e0405", "#ff3a30, #8a0a0a"],
    ["Kappa", "κ", "kappa", "#eef6f6", "#8d9aa0", "#0d0e10", "#ffffff, #b9fbfd 40%, #9aa0a6 70%, #fcfdd7"],
  ].map(([name, l, file, a, a2, base, g]) => ({ name, l, file, a, a2, base, g }));
  // the Zeta of [GB]Thaumiel, on a map of theirs (DanLevels.redZeta)
  const RED_ZETA = { name: "Zeta", l: "ζ", file: "zeta-red", a: "#ff5468", a2: "#8f0c20", base: "#19080c", g: "#ff7a88, #b01028" };
  const GREEK_BY_NAME = Object.fromEntries(GREEK.map((d) => [d.name.toLowerCase(), d]));

  const hexRgb = (h) => { const n = parseInt(h.slice(1, 7), 16); return [n >> 16, (n >> 8) & 255, n & 255]; };
  const strRgb = (s) => { const m = String(s).match(/(\d+)\D+(\d+)\D+(\d+)/); return m ? [+m[1], +m[2], +m[3]] : null; };
  const toRgb = (c) => (String(c).startsWith("#") ? hexRgb(c) : strRgb(c));
  const lum = ([r, g, b]) => (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
  const sat = ([r, g, b]) => { const mx = Math.max(r, g, b), mn = Math.min(r, g, b); return mx ? (mx - mn) / mx : 0; };
  const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
  const trip = (c) => c.join(", ");

  // Overlay palette (rgb strings) -> the same shape as a website entry
  function lookFromPalette(pal) {
    const cols = (pal || []).map(toRgb).filter(Boolean);
    if (!cols.length) return BRAND;
    let acc = cols[0];
    for (const c of cols) if (sat(c) * 0.7 + lum(c) * 0.5 > sat(acc) * 0.7 + lum(acc) * 0.5) acc = c;
    while (lum(acc) < 0.42) acc = mix(acc, [255, 255, 255], 0.18);
    const other = cols.reduce((best, c) => (Math.abs(lum(c) - lum(acc)) + sat(c) > Math.abs(lum(best) - lum(acc)) + sat(best) ? c : best), cols[cols.length - 1]);
    const stops = cols.map((c, i) => `rgb(${trip(c)})${cols.length > 1 ? ` ${Math.round((i / (cols.length - 1)) * 100)}%` : ""}`);
    if (cols.length === 1) stops.push(`rgb(${trip(mix(cols[0], [255, 255, 255], 0.45))}) 100%`);
    return { a: acc, a2: other, base: mix([7, 9, 16], cols[0], 0.10), g: stops.join(", ") };
  }

  let gStops = [], accent = hexRgb(BRAND.a), accent2 = hexRgb(BRAND.a2);
  function parseStops(g) {
    const parts = g.split(/,(?![^(]*\))/).map((s) => s.trim()).filter(Boolean);
    return parts.map((p, i) => {
      const m = p.match(/^(.*?)(?:\s+([\d.]+)%)?$/);
      const off = m && m[2] != null ? +m[2] / 100 : parts.length > 1 ? i / (parts.length - 1) : 0;
      return [clamp(off, 0, 1), m ? m[1] : p];
    });
  }
  function applyLook(look) {
    const a = Array.isArray(look.a) ? look.a : toRgb(look.a);
    const a2 = Array.isArray(look.a2) ? look.a2 : toRgb(look.a2 || look.a);
    const base = Array.isArray(look.base) ? look.base : toRgb(look.base);
    hud.style.setProperty("--g", look.g);
    hud.style.setProperty("--a", trip(a));
    hud.style.setProperty("--a2", trip(a2));
    hud.style.setProperty("--base", trip(base));
    gStops = parseStops(look.g);
    accent = a;
    accent2 = a2;
  }

  // ── emblem ───────────────────────────────────────────────────────────────
  function setEmblemText(text) {
    const t = String(text || "").trim() || "?";
    embTxt.dataset.len = String(Array.from(t).length);
    embTxt.classList.toggle("gk", /[Ͱ-Ͽ]/.test(t));
    embTxt.textContent = "";
    for (const cls of ["o", "f"]) {
      const s = document.createElement("span");
      s.className = cls;
      s.textContent = t;
      embTxt.appendChild(s);
    }
    embImg.hidden = true;
    embTxt.hidden = false;
    embShape(1);
  }
  const shade = $("px-shade");                     // its shadow (skin.css)
  embImg.addEventListener("load", () => window.Calc.filtered(shade, embImg, "brightness(0) blur(6.4px)", 1.5));
  let ar = 1;
  function embShape(v) {
    if (v === ar) return;
    ar = v; hud.style.setProperty("--ar", v); hud.classList.toggle("wide-emb", v > 1);
    if (geoD) measureDrum();                         // its place moved with the text
  }
  function setEmblemImage(src) {
    embShape(window.Calc.shape(src));
    if (embImg.getAttribute("src") !== src) embImg.src = src;
    embImg.hidden = false;
    embTxt.hidden = true;
  }

  // ── sublevel marks on the emblem: LOW −− · MID-LOW − · MID · MID-HIGH + · HIGH ++
  const marks = $("px-marks"), ink = marks ? marks.firstElementChild : null;
  const MARKS = [[], ["minus", "minus"], ["minus"], [], ["plus"], ["plus", "plus"]];
  function setMarks(count, label) {
    if (!marks) return;
    const kinds = MARKS[Number(count) || 0] || [];
    ink.textContent = "";
    for (const k of kinds) {
      const m = document.createElement("i");
      m.className = `px-m ${k}`;
      ink.appendChild(m);
    }
    // the effect of the emblem the marks sit on
    const l = String(label || "").toLowerCase();
    marks.dataset.fx = /^(eta|theta|iota)$/.test(l) ? "smear" : l === "kappa" ? "rgb" : "shine";
    marks.hidden = !kinds.length;
  }

  // ── dan ruler ────────────────────────────────────────────────────────────
  // Dans 1..20 from bottom to top as on the website: 1-10 numbers, then α-κ.
  const RULER_MAX = 21;
  const items = [];
  function ordinalDan(n) {
    const s = n % 10 === 1 && n !== 11 ? "st" : n % 10 === 2 && n !== 12 ? "nd" : n % 10 === 3 && n !== 13 ? "rd" : "th";
    return `${n}${s} Dan`;
  }
  if (track) {
    for (let d = 1; d <= 20; d++) {
      const g = d > 10 ? GREEK[d - 11] : null;
      const it = document.createElement("div");
      it.className = "px-r-item";
      it.style.setProperty("--y", String(RULER_MAX - d - 1));
      const gl = document.createElement("span");
      gl.className = "px-r-glyph" + (g ? " gk" : "");
      gl.textContent = g ? g.l : String(d);
      let ig = g ? g.g : null;
      if (!ig) {
        const pal = typeof DAN_PALETTES !== "undefined" ? DAN_PALETTES[ordinalDan(d)] : null;
        ig = pal ? pal.join(", ") : "#f4f6f9, #8f9bab";
      }
      gl.style.setProperty("--ig", ig);
      it.appendChild(gl);
      track.appendChild(it);
      items.push(it);
    }
  }
  let rulerDp = 0;
  const step = () => parseFloat(getComputedStyle(hud).getPropertyValue("--step")) || 40;
  // how: "now" (no motion), "glide" (ease out), "spring" (overshoot, on landing)
  function placeRuler(dp, how) {
    if (!track || !ruler) return;
    const v = clamp(dp, 1, 20.999);
    const y = (RULER_MAX - v) * step();          // a dan's glyph sits mid-span
    track.style.transition = how === "spring" ? "transform 1.05s cubic-bezier(0.34, 1.56, 0.64, 1)"
      : how === "glide" ? "transform 1.1s cubic-bezier(0.16, 1, 0.3, 1)" : "none";
    track.style.transform = `translateY(${(ruler.clientHeight / 2 - y).toFixed(1)}px)`;
    const cur = Math.floor(v);
    items.forEach((it, i) => it.classList.toggle("on", i + 1 === cur));
  }
  if (ruler) new ResizeObserver(() => { if (calc.on) measureRuler(); else if (rulerDp) placeRuler(rulerDp, "now"); }).observe(ruler);

  // ── analysing: a radio looking for its station ───────────────────────────
  // The ruler goes from dan to dan, and everything is a reading of it.  The emblem
  // is a drum behind a magnifier, that turns with the ruler and clicks into each
  // dan;  the numbers are what the pointer is at;  the ticks, how far it is into
  // that dan.  Where the name was a pulse runs, with a beat every time the ruler
  // gets somewhere.  The result pulls the ruler to its dan, the emblem lights up
  // there, and the beat of that writes the name.
  // (../calc/calc.js: when it starts, aims and lands)
  const { fns: { lerp, smooth, part } } = window.Calc;
  const HOP = 480, PULL = 300, IDLE_A = [141, 151, 173], IDLE_A2 = [93, 104, 128], LEAN = Math.tan(Math.PI / 9);      // the slant of the ticks
  const dpInt = hud.querySelector(".px-dp-int"), dpDec = hud.querySelector(".px-dp-dec"), ticks = [...hud.querySelectorAll(".px-ticks i")];
  const still = () => !canAnimateNow() || document.hidden || root.classList.contains("dan-away");
  const reform = () => hud.dataset.mode === "reform";
  const DPR = () => Math.max(1, Math.min(2, window.devicePixelRatio || 1)), fits = (c, w, h) => { const d = DPR(), W = Math.round(w * d), H = Math.round(h * d); if (c.width !== W || c.height !== H) { c.width = W; c.height = H; } };
  // the ruler on a spring: v is where it is, in dans (1..21) or in the levels of the mode
  const dial = { v: 11, vel: 0, goal: 11 };
  let set = window.Calc.set(""), unit = 1, unit1 = 1, from = 11, hop = -1, ran = 0, level = 0;
  let geoR = null, lastData = null, wave = 0, waveT0 = 0, burst = -1e9;
  function spring(ms, k, c) {
    for (; ms > 0; ms -= 4) { const h = Math.min(ms, 4) / 1000; dial.vel += (k * (dial.goal - dial.v) - c * dial.vel) * h; dial.v += dial.vel * h; }
  }
  const measureRuler = () => { geoR = track && ruler ? { h: ruler.clientHeight, step: step() } : null; };
  function tune() {
    if (geoR && geoR.h && reform()) track.style.transform = `translateY(${(geoR.h / 2 - (RULER_MAX - clamp(dial.v, 0.6, 21.4)) * geoR.step).toFixed(1)}px)`;
  }
  // where a result is on it, and how much dp each step is worth there
  function home(d) {
    const dp = Number(d.dp) || 0, at = d.reformLabel ? -1 : window.Calc.place(d.emblem), v = at >= 0 ? at + 1.5 : clamp(dp, 1, 20.999);
    return { v, unit: dp / v };
  }
  // the next station: far enough to be a trip, and with a dan in the middle of the glass
  function hopTo() {
    const n = set[1], far = n * (0.18 + Math.random() * 0.27), up = dial.v < n * 0.35 || (dial.v < n * 0.75 && Math.random() < 0.5);
    dial.goal = clamp(Math.floor(dial.v + (up ? far : -far)), 1, n) + 0.32 + Math.random() * 0.36;
  }

  // the drum
  const drum = $("px-flow"), dctx = drum.getContext("2d"), ghost = window.Calc.ghosts();
  let geoD = null, drumMask = null;
  function measureDrum() {
    const cell = drum.parentElement, w = cell.clientWidth, h = cell.clientHeight;
    geoD = w && h ? { w, h, e: parseFloat(getComputedStyle(hud).getPropertyValue("--emb")) || emb.offsetHeight, x: emb.offsetLeft + emb.offsetWidth / 2, y: emb.offsetTop + emb.offsetHeight / 2 } : null;
    drumMask = dctx.createLinearGradient(0, 0, 0, h || 1);
    for (const [at, o] of [[0, 0], [0.2, 1], [0.8, 1], [1, 0]]) drumMask.addColorStop(at, `rgba(0,0,0,${o})`);
  }
  function drawDrum(op) {
    drum.style.visibility = op > 0.004 && geoD ? "visible" : "hidden";
    if (op <= 0.004 || !geoD) return;
    fits(drum, geoD.w, geoD.h);
    const d = drum.width / geoD.w, g = dctx, { e, x, y } = geoD, i0 = Math.floor(dial.v), f = dial.v - i0 - 0.5, p = 4 * f * f * f;
    const size = e * (set[0] < 20 ? 1.087 : 1), R = e * 1.12, fast = part(Math.abs(dial.vel), 0, 26);        // (the cells of the sheet have a margin)
    g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, geoD.w, geoD.h);
    g.imageSmoothingQuality = "medium";
    for (let k = -2; k <= 2; k++) {
      const n = i0 + k;
      if (n < 1 || n > set[1]) continue;
      const im = ghost(set[0] + n - 1);
      if (!im) continue;
      for (let m = fast > 0.06 ? 0 : 1; m < (fast > 0.06 ? 3 : 2); m++) {                 // fast: seen in three places at once
        const a = (k - p + (m - 1) * fast * 0.2) * 0.98, c = Math.cos(a);
        if (c <= 0.05) continue;
        const s = size * lerp(0.7, 1, c), sy = s * Math.sqrt(c);
        g.globalAlpha = op * 0.9 * c ** 2.4 * (m === 1 ? 1 - 0.45 * fast : 0.34 * fast);
        g.drawImage(im, x - s / 2, y - Math.sin(a) * R - sy / 2, s, sy);
      }
    }
    g.globalAlpha = 1;                                              // it goes out of sight before the edges
    g.globalCompositeOperation = "destination-in"; g.fillStyle = drumMask; g.fillRect(0, 0, geoD.w, geoD.h); g.globalCompositeOperation = "source-over";
  }

  // the pulse in the place of the name
  const trace = document.createElement("canvas"), tctx = trace.getContext("2d");
  trace.className = "calc-over"; trace.style.zIndex = 3; trace.style.visibility = "hidden"; hud.append(trace);
  let line = null, beats = [], swept = 0, cut = 0;                 // swept: how far it has run, in px;  cut: up to where the name is gone
  const beatAt = (x) => 0.13 * Math.exp(-(((x + 0.62) / 0.16) ** 2)) + Math.exp(-((x / 0.09) ** 2)) - 0.42 * Math.exp(-(((x - 0.2) / 0.1) ** 2)) + 0.2 * Math.exp(-(((x - 0.72) / 0.2) ** 2));
  function measureLine() {
    const at = window.Calc.letters(nameEl, hud);
    if (!at.length) { line = null; return; }
    const z = at[at.length - 1], fs = parseFloat(getComputedStyle(nameEl).fontSize), x = at[0].x, w = Math.min(nameEl.offsetWidth, z.x + z.w - x);
    line = { x, w, fs, wait: Math.min(hud.clientWidth - x - fs * 0.9, Math.max(w, fs * 7.5)), y: at[0].base - fs * 0.36, top: at[0].y, h: at[0].h };
  }
  function nameFrom(l, r) {                                        // shows it from l to r, with the slant
    if (!line) return;
    const s = nameEl.style, k = line.h * LEAN / 2;
    if (l <= -k && r >= line.w + k) { s.clipPath = ""; s.visibility = ""; return; }
    if (r - l < 0.5) { s.visibility = "hidden"; return; }
    const X = (v, e) => `${(v + e).toFixed(1)}px`;
    s.visibility = ""; s.clipPath = `polygon(${X(l, k)} -20%, ${X(r, k)} -20%, ${X(r, -k)} 120%, ${X(l, -k)} 120%)`;
  }
  function drawTrace(a, b) {
    if (!line) return;
    const g = tctx, { fs, y, top, h } = line, W = line.wait, pad = fs * 0.5, H = h + fs * 0.9, y0 = y - top + fs * 0.45, d = DPR();
    trace.style.visibility = b !== null && b > 520 ? "hidden" : "visible";
    if (b !== null && b > 520) return;
    fits(trace, W + pad * 2 + fs, H);
    trace.style.transform = `translate(${(line.x - pad).toFixed(1)}px, ${(top - fs * 0.45).toFixed(1)}px)`;
    trace.style.width = `${W + pad * 2 + fs}px`; trace.style.height = `${H}px`;
    g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, W + pad * 2 + fs, H);
    g.lineJoin = g.lineCap = "round";
    const col = (o) => `rgba(${accent.map((v) => Math.round(255 + (v - 255) * 0.35)).join(",")},${o.toFixed(3)})`, unitX = fs * 0.62;
    const height = (X) => { let v = 0; for (const q of beats) { const z = (X - q.x) / unitX; if (z > -1.4 && z < 1.7) v += q.s * beatAt(z); } return y0 - v * fs * 0.52; };
    const stroke = (X0, X1, shift, op0, op1) => {                  // of the trace from X0 to X1, drawn at X - shift
      if (X1 - X0 < 1) return;
      const gr = g.createLinearGradient(pad + X0 - shift, 0, pad + X1 - shift, 0);
      gr.addColorStop(0, col(op0)); gr.addColorStop(1, col(op1));
      g.beginPath();
      for (let X = X0; ; X = Math.min(X1, X + 1.5)) { g.lineTo(pad + X - shift, height(X)); if (X >= X1) break; }
      g.strokeStyle = gr; g.lineWidth = Math.max(1.6, fs * 0.075); g.stroke();
    };
    const out = b === null ? 1 : b < 0 ? 1 : 1 - part(b, 0, 130);
    if (out > 0) {
      const n = Math.floor(swept / W), x = swept - n * W, gap = W * 0.16;
      if (n > 0) stroke(swept - W + gap, n * W, (n - 1) * W, 0, 0.9 * out * (1 - x / W) ** 1.3);
      stroke(n * W, swept, n * W, 0.9 * out * (1 - x / W) ** 1.3, out);
      g.fillStyle = col(out); g.shadowColor = col(0.9 * out); g.shadowBlur = fs * 0.4 * d;
      g.beginPath(); g.arc(pad + x, height(swept), Math.max(2, fs * 0.1), 0, 7); g.fill(); g.shadowBlur = 0;
    }
    if (b !== null && b >= 0) {                                    // the beat that writes the name
      const u = part(b, 40, 380), X = (u * (2 - u)) * (line.w + fs * 0.6), op = u > 0 ? 1 - part(b, 360, 150) : 0;
      if (op > 0) {
        beats = [{ x: X - fs * 0.42, s: 1.15 * (1 - u * 0.5) }];
        stroke(Math.max(0, X - fs * 2.6), X, 0, 0, op);
        const k = H * LEAN / 2, z = fs * 0.7, gr = g.createLinearGradient(pad + X - z, 0, pad + X, 0);
        gr.addColorStop(0, "rgba(255,255,255,0)"); gr.addColorStop(1, `rgba(255,255,255,${(0.24 * op * (1 - part(X, line.w - fs * 0.4, fs * 0.6))).toFixed(3)})`);
        g.fillStyle = gr; g.beginPath(); g.moveTo(pad + X - z + k, fs * 0.45); g.lineTo(pad + X + k, fs * 0.45); g.lineTo(pad + X - k, H - fs * 0.45); g.lineTo(pad + X - z - k, H - fs * 0.45); g.fill();
      }
      nameFrom(-1e3, u >= 1 ? 1e4 : u > 0 ? X - fs * 0.1 : -1e3);
    }
  }

  const numbers = window.Calc.readout([dpInt, dpDec, $("danMetrics"), $("danSecondaryVal")], null, (el) => (
    el === dpInt ? (v) => String(Math.floor(v + 1e-6)) : el === dpDec ? (v) => `.${String(Math.floor((v % 1) * 100 + 1e-6)).padStart(2, "0")}` : null));
  const calc = window.Calc.timing({
    still, wake: () => wake(),
    begin() {
      Ai.stop();
      const h = lastData ? home(lastData) : { v: 11, unit: 1 }, now = performance.now(), going = hud.classList.contains("calc");
      set = window.Calc.set(lastData && lastData.category); ghost.now(lastData && lastData.category);
      if (!going) { dial.v = h.v; dial.vel = 0; }                  // else it goes on from where it is
      unit = unit1 = h.unit || 1; from = Math.max(1, dial.v); hop = -1; ran = waveT0 = now; level = 0;
      measureRuler(); measureDrum(); measureLine();
      beats = []; swept = 0; cut = 0;
      numbers.begin();
      if (track) track.style.transition = "none";
      items.forEach((it) => it.classList.remove("on"));
      hud.style.setProperty("--a", trip(IDLE_A)); hud.style.setProperty("--a2", trip(IDLE_A2));
      accent = IDLE_A; accent2 = IDLE_A2;
      hud.classList.add("calc");
      act.stop(); drops.fade();                     // the last result's dots are not this map's
    },
    show(d) { apply(d, false); },
    aim(d) {
      apply(d, true);
      const h = home(d);
      dial.goal = h.v; unit1 = h.unit; measureRuler();
      return PULL;
    },
    hit() {
      hud.classList.remove("calc");
      ticks.forEach((t) => { t.style.transform = t.style.opacity = ""; });
      measureLine(); burst = performance.now();
      land(); aiSoon(760);
    },
    draw(now, a, b) {
      const ms = Math.min(400, now - ran), t = b === null ? 0 : smooth(part(b, -PULL, PULL)); ran = now;
      if (b === null) {
        const i = Math.floor(a / HOP);
        if (i !== hop) { hop = i; hopTo(); if (line) beats.push({ x: swept + line.wait * (a < 60 ? 0.62 : 0.2), s: 0.75 + Math.random() * 0.25 }); if (beats.length > 5) beats.shift(); }
        spring(ms, 100, 17);
      } else spring(ms, 300, 24);
      const settled = b >= 0 && Math.abs(dial.goal - dial.v) < 0.004 && Math.abs(dial.vel) < 0.05;
      tune(); drawDrum(b === null || b < 0 ? part(a, 0, 110) : 1 - part(b, 0, 170));
      const dp = Math.max(0, dial.v * lerp(unit, unit1, t));
      numbers.each((q) => {
        if (q.el === dpInt || q.el === dpDec) return dp;
        const seek = q.v0 ? q.v0 * (0.3 + 0.7 * dial.v / from) : 22 * dial.v / 11 * part(a, 0, 260);
        return b === null || q.goal === null ? seek : lerp(seek, q.goal * (1 + 0.6 * (dial.v - dial.goal) / Math.max(1, dial.goal)), t);
      });
      if (b === null || b < 0) {
        level += ((dial.v % 1) * 5 - level) * (1 - Math.exp(-ms / 90));                 // a needle with some weight
        ticks.forEach((el, j) => {
          const k = part(level - j, 0, 1) * part(a, 60, 200);
          el.style.transform = `skewX(-20deg) scaleY(${(1 + 0.22 * k).toFixed(3)})`; el.style.opacity = (0.26 + 0.74 * k).toFixed(3);
        });
      }
      if (line) {
        swept += ms * line.wait * (1 / (HOP * 2) + (a < 700 ? Math.exp(-a / 170) / 230 : 0));      // the first time it sweeps the name away
        if (b === null || b < 0) { cut = Math.max(cut, swept); nameFrom(cut, line.w + 1e3 * (cut < line.w)); }
        drawTrace(a, b);
      }
      return b === null || b < 520 || !settled;
    },
    end() {
      hud.classList.remove("calc");
      numbers.end(); drawDrum(0);
      trace.style.visibility = "hidden"; nameEl.style.clipPath = nameEl.style.visibility = "";
      dial.vel = 0;
      if (rulerDp) placeRuler(rulerDp, "now");
      ticks.forEach((t) => { t.style.transform = t.style.opacity = ""; });
    },
    none() { applyLook(BRAND); },
  });
  // overlay.js marks the wait for a result with is-computing
  let computing = false;
  new MutationObserver(() => {
    const on = hud.classList.contains("is-computing");
    if (on !== computing) { computing = on; if (on) calc.start(); else calc.cancel(); }
    const stage = hud.classList.contains("expanded");
    if (stage === wasStage) return;                 // L changed the layout
    wasStage = stage;
    if (rulerDp) placeRuler(rulerDp, "now");
    act.stop(); Ai.stop(); measureRuler(); picture.stop(); fitName();
    calc.relayout();
    geo = null;
    fitDiff();
  }).observe(hud, { attributes: true, attributeFilter: ["class"] });
  let wasStage = hud.classList.contains("expanded");

  // a name longer than its room is made smaller ("TRANSCENDENCE I")
  let nameFit = "";
  function fitName() {
    const key = `${hud.classList.contains("expanded")}|${nameEl.textContent}|${hud.dataset.mode}`;
    if (key === nameFit) return;
    nameFit = key;
    nameEl.style.fontSize = "";
    for (let k = 0; k < 4; k++) {                    // (the room grows a little as it shrinks)
      const room = nameEl.clientWidth, need = nameEl.scrollWidth;
      if (!room || need <= room) break;
      nameEl.style.fontSize = `${Math.floor(parseFloat(getComputedStyle(nameEl).fontSize) * Math.max(0.5, room / need) * 2 - 0.5) / 2}px`;
    }
  }
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { nameFit = ""; fitName(); });

  // ── another map ──────────────────────────────────────────────────────────
  // slats with the slant of the ticks open over the last picture, one after the
  // other, and the lines of text are swept the same way
  const SLATS = 7, ease = (t) => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);
  const picture = window.Calc.card({
    hud, bg: $("danBg"), still, bare: () => root.classList.contains("compat-transparent"), wake: () => wake(), ms: 820,
    mix(c, w, h, A, B, u, k) {
      const lean = h * LEAN, span = (w + lean) / SLATS, open = (i) => ease(part(u, (i / SLATS) * 0.46, 0.54)), o = (1 - ease(u)) * w * 0.035;
      c.drawImage(A, 0, 0, w, h);
      c.save(); c.beginPath();
      for (let i = 0; i < SLATS; i++) {
        const t = open(i), x = i * span, r = x + span * t + (t >= 1 ? 1 : 0);
        if (t > 0) { c.moveTo(x, 0); c.lineTo(r, 0); c.lineTo(r - lean, h); c.lineTo(x - lean, h); c.closePath(); }
      }
      c.clip(); c.drawImage(B, -o * 2, -o * h / w, w + o * 2, h + (o * 2 * h) / w); c.restore();
      c.lineWidth = 1.4 * k;
      for (let i = 0; i < SLATS; i++) {                          // the light on the edge of each
        const t = open(i), r = i * span + span * t;
        if (t <= 0 || t >= 1) continue;
        c.strokeStyle = `rgba(255,255,255,${(0.42 * Math.sin(Math.PI * t)).toFixed(3)})`;
        c.beginPath(); c.moveTo(r, 0); c.lineTo(r - lean, h); c.stroke();
      }
    },
  });
  window.__danSkinBackground = (url) => { act.stop(); picture.show(url); };
  const slant = (l, r) => `polygon(calc(${l} + 6px) -9px, calc(${r} + 6px) -9px, calc(${r} - 6px) calc(100% + 9px), calc(${l} - 6px) calc(100% + 9px))`;
  window.Calc.lines([
    { el: hud.querySelector(".px-title"), key: () => hud.querySelector(".px-title").textContent },
    { el: hud.querySelector(".px-sub"), key: () => `${diffSrc ? diffSrc.textContent : ""}|${hud.querySelector(".px-artist").textContent}` },
  ], {
    moves: () => !still(), ms: [300, 560, 110, 60],
    out: [{ clipPath: slant("-16px", "100% + 16px"), transform: "none" }, { clipPath: slant("100% + 15px", "100% + 16px"), transform: "translateX(16px)" }],
    in: [{ clipPath: slant("-16px", "-15px"), transform: "translateX(-16px)" }, { clipPath: slant("-16px", "100% + 16px"), transform: "none" }],
  });

  // ── the result lands ─────────────────────────────────────────────────────
  // Website "land": the emblem drops in bright and blurred, a light column,
  // two rings, and dots burst out in the dan's colours.  The blur is drawn once, on
  // a canvas over the emblem that fades: as a CSS filter it was worked out again in
  // every frame, and without a graphics card that was too much.  Only transforms and
  // opacities move here
  const flash = $("px-flash");
  function land() {
    if (!canAnimateNow()) return;
    const E = { easing: "cubic-bezier(0.16, 1, 0.3, 1)" };
    window.Calc.filtered(flash, embImg.hidden ? null : embImg, "blur(4px) brightness(2.3)", 1.5);
    emb.animate([
      { transform: "scale(1.6)", opacity: 0 },
      { transform: "scale(0.9)", opacity: 1, offset: 0.5 },
      { transform: "scale(1.04)", offset: 0.75 },
      { transform: "scale(1)", opacity: 1 },
    ], { duration: 720, easing: "ease-out" });
    flash.animate([{ opacity: 1 }, { opacity: 0.95, offset: 0.25 }, { opacity: 0.4, offset: 0.55 }, { opacity: 0 }], { duration: 760, easing: "ease-out" });
    glow.animate([{ opacity: 1, transform: "scale(1.75)" }, { opacity: 0.38, transform: "scale(1)" }], { duration: 950, ...E });
    beam.animate([
      { opacity: 0, transform: "scaleY(0.2)" },
      { opacity: 0.95, transform: "scaleY(1)", offset: 0.22 },
      { opacity: 0, transform: "scaleY(1.1)" },
    ], { duration: 820, ...E });
    rings.forEach((r, i) => r.animate([
      { opacity: 0.95, transform: "scale(0.55)" },
      { opacity: 0, transform: `scale(${2.0 + i * 0.6})` },
    ], { duration: 700 + i * 120, delay: 60 + i * 110, ...E, fill: "backwards" }));
    // the marks one by one, and the same dots as a drop's
    marks.querySelectorAll(".px-m").forEach((m, i) => m.animate(
      [{ transform: "scale(0)" }, { transform: "scale(1.5)", offset: 0.6 }, { transform: "none" }], { duration: 340, delay: 320 + i * 130, easing: "ease-out", fill: "backwards" }));
    const cell = emb.parentElement;
    drops.pop(cell.offsetLeft + cell.offsetWidth / 2, cell.offsetTop + cell.offsetHeight / 2, Math.min(emb.offsetWidth, emb.offsetHeight * 1.3) * 0.72);
  }

  // ── a dan made with AI (../ai/ai-dan.js) ─────────────────────────────────
  // Its dan lands as any other's; then a prompt makes it again, in gold
  const Ai = window.AiDan;
  let aiTimer = 0, playing = false;
  function aiSoon(ms) { clearTimeout(aiTimer); if (Ai.waiting && lastData && lastData.reformLabel) aiTimer = setTimeout(aiPlay, ms); }
  function aiTurn() { if (!Ai.waiting || !lastData || !lastData.reformLabel) return; Ai.gold(true); apply(lastData, true); }
  const spot = (el) => { let x = el.offsetWidth / 2, y = el.offsetHeight / 2; for (let e = el; e && e !== hud; e = e.offsetParent) { x += e.offsetLeft; y += e.offsetTop; } return { x, y, s: el.offsetWidth }; };
  function aiPlay() {
    if (!Ai.waiting || !lastData || !lastData.reformLabel) return;
    if (calc.on) { aiSoon(90); return; }                   // the last of its landing
    if (still() || playing) { aiTurn(); return; }
    const name = window.Calc.letters(nameEl, hud), css = getComputedStyle(nameEl);
    if (!name.length || embImg.hidden || !embImg.complete) { aiTurn(); return; }
    act.stop(); drops.fade();
    const fs = parseFloat(css.fontSize), text = hud.querySelector(".px-map-text"), title = spot(text), mono = "'JetBrains Mono', 'Cascadia Mono', Consolas, monospace", x = name[0].x, y = title.y - text.offsetHeight / 2;
    Ai.play({
      i: window.DanLevels.level(Number(lastData.dp) || 1).i, host: hud, was: embImg, emb: spot(emb), name, own: gStops.map(([o, c]) => `${c} ${(o * 100).toFixed(1)}%`).join(", "),
      font: `${css.fontWeight} ${css.fontSize} ${css.fontFamily}`, stretch: "semi-expanded",
      prompt: { x, y: y + fs * 0.5, font: `800 ${fs > 28 ? 12 : 9.5}px ${mono}`, align: "left" }, step: { x, y: y + fs * 0.5 + (fs > 28 ? 18 : 14), font: `800 ${fs > 28 ? 12 : 9.5}px ${mono}`, align: "left" },
      hide: [emb, nameEl, text, hud.querySelector(".px-cat")], dimmed: [hud.querySelector(".px-metric"), hud.querySelector(".px-tier")],
      turn: aiTurn,
      done(cut) {
        if (cut || still()) return;
        marks.querySelectorAll(".px-m").forEach((m, i) => m.animate([{ transform: "scale(0)" }, { transform: "scale(1.5)", offset: 0.6 }, { transform: "none" }], { duration: 340, delay: i * 130, easing: "ease-out", fill: "backwards" }));
      },
    });
  }

  // ── data from overlay.js (_updateProposalsSkin) ──────────────────────────
  let lastKey = "";
  let given = null;                                          // the last dan, shown already or not
  window.__danSkinData = (d) => { given = d || given; if (d && !calc.result(d)) apply(d, false); };
  // landing: the ruler is on its way to it (calc.aim), and land() comes when it gets there
  function apply(d, landing) {
    if (d.reformLabel && Ai.waiting && (still() || playing)) Ai.gold(true);        // no time for its arrival
    lastData = d; ghost.of(d.category);
    const cat = String(d.category || "");
    const label = String(d.reformLabel || "");
    const mode = label ? "reform" : /7K/.test(cat) ? "7k" : /LN/.test(cat) ? "ln" : "other";
    hud.dataset.mode = mode;
    geo = null;
    const greek = label === "Zeta" && window.DanLevels.isRed(15) ? RED_ZETA : GREEK_BY_NAME[label.toLowerCase()];
    const num = label.match(/^(\d+)/);
    if (label && Ai.on) {
      applyLook(Ai.LOOK);
      setEmblemImage(window.DanLevels.image(window.DanLevels.level(Number(d.dp) || 1).i));
    } else if (greek) {
      applyLook(greek);
      setEmblemImage(`../images/reform/${greek.file}.png`);
    } else if (num && +num[1] >= 1 && +num[1] <= 10) {
      applyLook(lookFromPalette(d.palette));
      setEmblemImage(`../images/reform/d${+num[1]}.png`);
    } else {
      applyLook(lookFromPalette(d.palette));
      if (d.emblem) setEmblemImage(d.emblem); else setEmblemText(d.symbol);
    }
    setMarks(d.tierCount, label);
    const modEl = $("px-mod");                   // the rate, in the colour of its mod
    modEl.textContent = String(d.mod || "");
    modEl.dataset.mod = /^(DT|NC|HT)/.exec(modEl.textContent)?.[0] || "";
    const catEl = $("ui-category");
    if (catEl) catEl.textContent = cat.replace(/\s*4K$/, "").replace(/^7K MANIA$/, "7K");
    const key = `${mode}|${label || d.danTitle}|${cat}`;
    if (mode === "reform") {
      rulerDp = Number(d.dp) || 1;
      if (!landing) placeRuler(rulerDp, "glide");
    } else rulerDp = 0;
    fitName();
    items.forEach((it, i) => it.classList.toggle("on", !!rulerDp && i + 1 === clamp(Math.floor(rulerDp), 1, 20)));
    if (!landing && key !== lastKey) land();
    if (!landing) aiSoon(780);
    lastKey = key;
    fitDiff();
  }

  // ── the end of a play: result and the dan it was played at (../result/) ──
  const splash = window.ResultSplash.create(hud);
  // the map's dan as the splash draws it: from the dan itself, which the card may
  // still be on its way to show
  function specOf(d) {
    if (!d) return null;
    const label = String(d.reformLabel || ""), lv = label ? window.DanLevels.level(Number(d.dp) || 1) : null;
    const q = Number(d.tierCount) >= 1 && Number(d.tierCount) <= 5 ? Number(d.tierCount) - 1 : -1;
    const spec = {
      reform: !!lv, dp: Number(d.dp) || 0, q,
      title: String((lv && lv.i >= 10 ? label : d.danTitle) || "").toUpperCase(), sub: String(d.tierName || "").toUpperCase(),
    };
    if (lv) return { ...spec, img: window.DanLevels.image(lv.i), look: window.DanLevels.LOOK[lv.i] };
    const look = lookFromPalette(d.palette), a = Array.isArray(look.a) ? look.a : toRgb(look.a);
    return { ...spec, img: d.emblem || "", text: d.symbol,
      look: { a: `rgb(${trip(a)})`, stops: parseStops(look.g).map(([o, c]) => `${c} ${Math.round(o * 100)}%`).join(", "), fx: "shine" } };
  }
  window.__danSkinResult = (r) => splash.show({ ...r, map: r.dan === "ready" ? specOf(given) : null });
  window.__danSkinRegrade = splash.regrade;
  window.__danSkinResultDan = (r) => splash.dan({ ...r, map: r.dan === "ready" ? specOf(given) : null });
  function followResult(p) {
    const state = Number(p.game_state) || 0;
    if (state === 2) splash.hide();
    else if (state === 7) { if (p.results_ready !== false) splash.update(window.ResultSplash.percent(p.results_accuracy), p.result_id, p.osu_accuracy, p.v2_accuracy); }
    else splash.leave();
  }

  // Idle look: DanOverlay brand colours and logo
  applyLook(BRAND);
  setEmblemImage("../images/logo.svg");

  // ── difficulty chip: a long name runs through it in a loop ───────────────
  let diffText = null;
  function fitDiff() {
    if (!diff || !diffSrc) return;
    const t = (diffSrc.textContent || "").trim();
    if (t !== diffText) {
      diffText = t;
      diffTrack.textContent = "";
      const s = document.createElement("span");
      s.textContent = t;
      diffTrack.appendChild(s);
      diff.hidden = !t;
    }
    if (!t) return;
    diff.classList.remove("scroll");
    while (diffTrack.children.length > 1) diffTrack.lastChild.remove();
    const first = diffTrack.firstChild;
    // layout sizes (offset/client), so Locked mode's CSS zoom does not matter
    const pad = parseFloat(getComputedStyle(diff).paddingLeft) + parseFloat(getComputedStyle(diff).paddingRight);
    const room = diff.clientWidth - pad;
    const w = first.offsetWidth;
    if (w <= room + 1) return;
    const copy = first.cloneNode(true);
    copy.setAttribute("aria-hidden", "true");
    diffTrack.appendChild(copy);
    const gap = parseFloat(getComputedStyle(diffTrack).columnGap) || 24;
    const dist = w + gap;
    diff.style.setProperty("--dist", `${dist.toFixed(1)}px`);
    diff.style.setProperty("--dur", `${Math.max(4, dist / 34).toFixed(2)}s`);
    diff.classList.add("scroll");
  }
  if (diffSrc) new MutationObserver(fitDiff).observe(diffSrc, { childList: true, characterData: true, subtree: true });
  if (diff) new ResizeObserver(() => fitDiff()).observe(diff.parentElement);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { diffText = null; fitDiff(); });

  // ── music: the website player's visualizer (try-vis.js) ──────────────────
  // Same bands as audio_visualizer.py (SPEC_*): 30 Hz up to the decoder's
  // Nyquist (22.05 kHz audio: ~10.8 kHz).
  //
  // Sync: Python sends the spectra ~150 ms before their audio plays, two per
  // message, 1/60 s apart, stamped with the wall-clock time they belong to
  // ("at", "step").  Each is drawn at that time (two are blended for the
  // moments in between), so the send
  // interval and the transport add no delay.  Settings > Music > Sync Offset
  // moves everything later (+) or earlier (-) for the audio device's delay.
  const N = 128, F0 = 30, F1 = Math.min(16000, 22050 / 2 * 0.98);
  const B = Array.from({ length: N }, (_, i) => {
    const lo = F0 * (F1 / F0) ** (i / N), hi = F0 * (F1 / F0) ** ((i + 1) / N), mid = Math.sqrt(lo * hi);
    return { mid, tilt: 3 * Math.log2(mid / 1000) };
  });
  const KICK = B.map((b, i) => (b.mid > 40 && b.mid < 140 ? i : -1)).filter((i) => i >= 0);
  const BASS = B.map((b, i) => (b.mid < 160 ? i : -1)).filter((i) => i >= 0);
  const db = new Float32Array(N), avg = new Float32Array(N).fill(-200), shown = new Float32Array(N);
  let ceil = -60, eP = 0, fm = 0, fv = 0, top = 1e-4, last = -1e9, kick = 0, ringIx = 0;      // kick: the pulse now, 0..1
  let lightGain = 1;
  const swell = window.BeatGrid.swell(), anim = window.BeatGrid.loop(frame);

  // Rendering lands on screen about a frame after it is drawn
  const PAINT_MS = 12;
  const queue = [];            // { at, db: Int16Array, seen } in display order
  let clockOff = 0, offSamples = [];
  const offsetMs = () => Number(root.dataset.pulseOffset) || 0;
  const showTime = () => Date.now() + PAINT_MS - offsetMs() - clockOff;

  function feed(bands, active, p) {
    const list = p ? (Array.isArray(p.spectra) ? p.spectra : (p.spectrum ? [p.spectrum] : null)) : null;
    if (active && list && list.length && Number.isFinite(p.at)) {
      // Same machine: same clock.  Another machine (browser source on a
      // second PC): learn the difference from the smallest observed delay.
      if (Number.isFinite(p.now)) {
        offSamples.push(Date.now() - p.now);
        if (offSamples.length > 90) offSamples.shift();
        const lo = Math.min(...offSamples);
        clockOff = Math.abs(lo) < 60 ? 0 : lo;
      }
      const at = p.at + clockOff, step = Number(p.step) || 16.667;
      while (queue.length && queue[queue.length - 1].at >= at) queue.pop();   // a seek re-sent the future
      list.forEach((spec, k) => {
        if (spec && spec.length === N) queue.push({ at: at + k * step, db: Int16Array.from(spec), seen: false });
      });
      if (queue.length > 40) queue.splice(0, queue.length - 40);
      wake();
    } else if (!active) {
      // paused / stopped: drop what was scheduled for later
      const t = showTime();
      while (queue.length && queue[queue.length - 1].at > t) queue.pop();
    }
  }

  function levels(dt) {
    let peak = -200;
    for (let i = 0; i < N; i++) peak = Math.max(peak, db[i] + B[i].tilt);
    // The loudest band sets the scale; it falls slowly, so a calm part after a
    // loud one stays calm for a while
    ceil = peak > ceil ? ceil + (peak - ceil) * Math.min(1, dt * 25) : Math.max(-75, ceil - 5 * dt);
    // Fumen's defaults: sensitivity 0.5 (range 38, jump 11), reaction 0.7
    const range = 38, jump = 11, k = 1 - Math.exp(-dt / 0.8), up = 1 - Math.exp(-dt / 0.019), down = 1 - Math.exp(-dt / 0.184);
    for (let i = 0; i < N; i++) {
      const d = db[i] + B[i].tilt, v = clamp((d - (ceil - range)) / range, 0, 1);
      if (avg[i] < -110) avg[i] = d; else avg[i] += (d - avg[i]) * k;
      const rise = Math.max(0, d - avg[i]) / jump, aim = Math.min(1, 0.5 * v ** 1.6 + 0.75 * rise * (0.4 + 0.6 * v));
      shown[i] += (aim - shown[i]) * (aim > shown[i] ? up : down);
    }
  }
  // A ring leaves the emblem on the strong beats
  function ringOut(s) {
    if (!beatOn() || !canAnimateNow()) return;
    const r = rings[ringIx++ % rings.length];
    r.animate([{ opacity: 0.8 * s, transform: "scale(0.82)" }, { opacity: 0, transform: `scale(${(1.5 + 0.4 * s).toFixed(2)})` }],
      { duration: 620, easing: "cubic-bezier(0.16, 1, 0.3, 1)" });
  }

  // ── the beat (../beat/): the song's clock, the chart's timing ────────────
  let mapMd5 = "";
  const beatGrid = window.BeatGrid.create({
    offsetMs, dataset: hud.dataset,
    onPulse: (b) => {
      lightGain = b.light;
      swell.hit(b.at, b.s, b.gap);
      if (b.ring) ringOut(b.s);
    },
  });
  // the drops of the song: the card is the speaker (../beat/drop-act.js);  the puff of
  // dots is for a result that lands
  const act = window.DropAct.create({
    kind: "cone", hud, under: cv, clock: beatGrid.clock, now: beatGrid.songNow, offsetMs, kick: () => kick, picture: () => picture,
    look: () => ({ cols: gStops, dark: getComputedStyle(hud).getPropertyValue("--base"), img: embImg.hidden ? null : embImg }),
    parts: () => [...hud.querySelectorAll(".px-ruler, .px-emblem, .px-dp, .px-tier, .px-name-row, .px-map-text, .px-metric, .px-vis")].map((el) => ({ el, emb: el.matches(".px-emblem"), name: el.matches(".px-name-row"), bars: el === cv })),
  });
  const drops = window.Drops.create({ before: hud.querySelector(".px-ruler"), wake: () => wake(), look: () => gStops.map(([, c]) => c) });
  const heard = () => window.Drops.heard(beatGrid.clock);
  const notMine = (p) => !!(p && p.md5 && mapMd5 && p.md5 !== mapMd5);
  window.__danSkinMap = (p) => {
    const md5 = String((p && p.md5) || "");
    if (md5 && md5 === mapMd5) return;          // same chart (a mod change re-sends it)
    mapMd5 = md5;
    clearTimeout(aiTimer); Ai.map(p);
    splash.hide();
    given = null;
    beatGrid.reset();
    act.setChart(null);
  };
  window.__danSkinCourse = (p) => { if (p && !notMine(p)) { beatGrid.setChart(p); act.setChart(p); } };
  window.__danSkinEnvelope = (p) => { if (!notMine(p)) { beatGrid.setEnvelope(p); act.setAudio(p); } };
  window.__danSkinPlay = (p) => {
    if (!p) return;
    const was = playing; playing = Number(p.game_state) === 2;
    if (playing && !was) { clearTimeout(aiTimer); Ai.stop(); if (!calc.on) aiTurn(); }       // no arrival in the middle of a play
    followResult(p);
    beatGrid.report(p);
    if ((beatGrid.active() && (beatOn() || bgOn())) || (act.planned() && heard())) wake();
  };

  // A kick is a jump in low-end energy well above what the last half second
  // has been jumping.  Run once per frame, when that frame's moment comes.
  function onset(now, src, dt) {
    let e = 0;
    for (const i of KICK) e += 10 ** (src[i] / 20);
    const flux = Math.max(0, e - eP), a = 1 - Math.exp(-dt / 0.45);
    const hit = flux > fm + 1.6 * Math.sqrt(fv) && flux > 1e-4 && now - last > 140;
    eP = e; fm += (flux - fm) * a; fv += ((flux - fm) ** 2 - fv) * a;
    top = Math.max(e, top * Math.exp(-dt / 8));
    if (!hit) return;
    last = now;
    let b = 0;
    for (const i of BASS) b += shown[i];
    b /= BASS.length;
    // As strong as the low end is loud next to the last few seconds of the song
    const s = clamp((e / top) ** 0.8 * (0.55 + 0.6 * b), 0, 1);
    if (s <= 0.12) return;
    beatGrid.heard(now);
    // the chart's timing places the pulses; when the song stops, nothing pulses
    if (beatGrid.planned()) return;
    lightGain = 1;
    swell.hit(performance.now(), s);
    if (s > 0.6) ringOut(s);
  }

  // canvas sized in device pixels (sharp under Locked zoom too)
  const ctx = cv ? cv.getContext("2d", { alpha: true }) : null;
  let W = 0, H = 0, D = 1;
  if (cv) new ResizeObserver((entries) => {
    const e = entries[0], box = e.devicePixelContentBoxSize && e.devicePixelContentBoxSize[0];
    const cw = e.contentRect.width, ch = e.contentRect.height;
    if (!cw || !ch) return;
    const pw = box ? box.inlineSize : Math.round(cw * Math.min(2, devicePixelRatio || 1));
    const ph = box ? box.blockSize : Math.round(ch * Math.min(2, devicePixelRatio || 1));
    D = Math.min(2, pw / cw);            // 2x is plenty for soft bars; keeps 4K cheap
    W = cw; H = ch; geo = null;
    cv.width = Math.round(cw * D); cv.height = Math.round(ch * D);
    if (!anim.on) draw();
  }).observe(cv);

  // Fumen's "spectrum" style: 64 mirrored bars (bass in the middle, highs to
  // both sides), rounded, a gradient from the accent (top) to the second colour
  // (bottom), white peak caps that fall faster and faster, and on Stage a
  // reflection under the base.  Plus the website's flash on every kick.
  const SIDE = 32;                                  // bars per side (64 in all)
  const lv = new Float32Array(SIDE), peaks = new Float32Array(SIDE), falls = new Float32Array(SIDE);
  let barGrad = null, reflGrad = null, gradKey = "", geo = null;
  function resample() {
    for (let j = 0; j < SIDE; j++) {
      const a = (j * N) / SIDE, z = ((j + 1) * N) / SIDE;
      let v = 0;
      for (let i = Math.floor(a); i < Math.ceil(z) && i < N; i++) v = Math.max(v, shown[i]);
      lv[j] = v;
    }
    // analysing: a wave runs along the bars, out from the middle;  the result sends a high one
    const t = performance.now(), one = (at, h, w) => { for (let j = 0; j < SIDE; j++) lv[j] = Math.max(lv[j], h * Math.exp(-w * (j / SIDE - at) ** 2)); };
    if (wave > 0.01) for (const p of [0, 0.5]) one(((t - waveT0) / (HOP * 2) + p) % 1 * 1.3 - 0.12, wave * 0.72, 90);       // one with each beat
    const u = (t - burst) / 760;
    if (u < 1) one(u * 1.2, (1 - u) ** 0.7, 46);
  }
  function draw(dt = 0) {
    if (!ctx || !W || !H) return;
    ctx.setTransform(D, 0, 0, D, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const stage = hud.classList.contains("expanded");
    if (!geo) {                     // the strip: --viz-h tall, right of the ruler
      const cs = getComputedStyle(hud);
      geo = { vizH: parseFloat(cs.getPropertyValue("--viz-h")) || 0, left: parseFloat(cs.getPropertyValue("--rule-w")) || 0 };
    }
    const { vizH, left } = geo;
    const base = stage ? H - vizH * 0.24 : H - 4, maxH = stage ? vizH * 0.70 : vizH - 9;
    const [r, g, b] = accent, [r2, g2, b2] = accent2;
    const key = `${r},${g},${b},${r2},${g2},${b2},${W},${H},${stage},${vizH}`;
    if (key !== gradKey) {
      gradKey = key;
      barGrad = ctx.createLinearGradient(0, base - maxH, 0, base);
      barGrad.addColorStop(0, `rgba(${r},${g},${b},0.92)`);
      barGrad.addColorStop(1, `rgba(${r2},${g2},${b2},0.42)`);
      reflGrad = ctx.createLinearGradient(0, base, 0, base + maxH * 0.35);
      reflGrad.addColorStop(0, `rgba(${r2},${g2},${b2},0.28)`);
      reflGrad.addColorStop(1, `rgba(${r2},${g2},${b2},0)`);
    }
    if (!barsOn() || maxH <= 2) return;
    resample();
    const span = W - left, slot = (span * 0.92) / (SIDE * 2), bw = slot * 0.62, cx = left + span / 2;
    const rad = Math.min(bw / 2, 3), minH = 1.5, cap = 1.5, capGap = 2.5;
    const off = (slot - bw) / 2;
    // bars (both sides in one path)
    ctx.fillStyle = barGrad;
    ctx.beginPath();
    for (let j = 0; j < SIDE; j++) {
      const h = Math.max(minH, lv[j] * maxH), y = base - h;
      const xr = cx + j * slot + off, xl = cx - (j + 1) * slot + off;
      if (ctx.roundRect && h > rad * 2) { ctx.roundRect(xr, y, bw, h, [rad, rad, 0, 0]); ctx.roundRect(xl, y, bw, h, [rad, rad, 0, 0]); }
      else { ctx.rect(xr, y, bw, h); ctx.rect(xl, y, bw, h); }
    }
    ctx.fill();
    // reflection (Stage: there is room under the base)
    if (stage) {
      ctx.fillStyle = reflGrad;
      ctx.beginPath();
      for (let j = 0; j < SIDE; j++) {
        const h = lv[j] * maxH * 0.35;
        if (h < 1) continue;
        ctx.rect(cx + j * slot + off, base + 1, bw, h);
        ctx.rect(cx - (j + 1) * slot + off, base + 1, bw, h);
      }
      ctx.fill();
    }
    // peak caps: jump up with the bar, then fall faster and faster
    ctx.fillStyle = "rgba(255,255,255,0.85)";
    ctx.beginPath();
    for (let j = 0; j < SIDE; j++) {
      if (lv[j] >= peaks[j]) { peaks[j] = lv[j]; falls[j] = 0; }
      else if (dt > 0) { falls[j] += dt * 2.4; peaks[j] = Math.max(0, peaks[j] - falls[j] * dt); }
      if (peaks[j] <= 0.02) continue;
      const y = base - peaks[j] * maxH - capGap;
      ctx.rect(cx + j * slot + off, y, bw, cap);
      ctx.rect(cx - (j + 1) * slot + off, y, bw, cap);
    }
    ctx.fill();
  }
  const peaksMoving = () => { for (let j = 0; j < SIDE; j++) if (peaks[j] > 0.002) return true; return false; };

  let lastK = -1, beatsAt = -1e9;
  const flashEl = $("px-kick");
  new ResizeObserver(() => { const w = hud.clientWidth, h = hud.clientHeight; if (h) flashEl.style.setProperty("--kr", `${Math.round(80 * Math.max(w, h) / h)}%`); }).observe(hud);
  // the parts of the background have a layer each only while they pulse (skin.css)
  function pulsing(now) {
    if (kick > 0) beatsAt = now;
    const on = now - beatsAt < 2500;
    if (on !== hud.classList.contains("beats")) hud.classList.toggle("beats", on);
    return on;
  }
  const paintBg = window.BeatGrid.background({ art, scrim, light });
  function applyBeat() {
    paintBg(kick * (canAnimateNow() ? 1 : 0.3), window.BeatGrid.bgPower(), lightGain);
    const k = beatOn() ? kick * (canAnimateNow() ? 1 : 0.3) : 0;
    if (Math.abs(k - lastK) < 0.004) return;
    lastK = k;
    flashEl.style.opacity = k < 0.01 ? "" : (0.85 * k).toFixed(3);          // from the bottom, over the whole card
    if (k < 0.004) {
      emb.style.transform = ""; glow.style.opacity = ""; glow.style.transform = "";
      return;
    }
    emb.style.transform = `scale(${(1 + 0.085 * k).toFixed(4)})`;
    glow.style.opacity = (0.38 + 0.6 * k).toFixed(3);
    glow.style.transform = `scale(${(1 + 0.2 * k).toFixed(4)})`;
  }

  function frame(now, dt) {
    if (document.hidden) { act.stop(); Ai.stop(); swell.stop(); kick = 0; applyBeat(); calc.step(now); picture.stop(); return false; }
    const t = showTime();
    // the latest frame whose moment has come, and the next one
    while (queue.length > 1 && queue[1].at <= t) queue.shift();
    const f0 = queue[0], f1 = queue[1];
    const ears = !!f0 && f0.at <= t && t - f0.at < (f1 ? 250 : 120);
    if (ears) {
      if (!f0.seen) {                      // this frame's moment: look for a kick
        f0.seen = true;
        onset(now, f0.db, f1 ? Math.max(0.016, (f1.at - f0.at) / 1000) : 0.033);
      }
      if (f1 && f1.at > f0.at) {
        const q = clamp((t - f0.at) / (f1.at - f0.at), 0, 1);
        for (let i = 0; i < N; i++) db[i] = f0.db[i] + (f1.db[i] - f0.db[i]) * q;
      } else {
        for (let i = 0; i < N; i++) db[i] = f0.db[i];
      }
      levels(dt);
    } else {
      if (f0 && f0.at <= t) queue.shift();    // stale: the music stopped
      const k = Math.exp(-dt / 0.25);
      for (let i = 0; i < N; i++) shown[i] *= k;
    }
    const beating = beatOn() || bgOn();
    if (beating) beatGrid.step(now); else beatGrid.forget();
    drops.step();
    kick = swell.at(now);
    const acting = !calc.on && act.step(now);       // until it has put everything back
    const counting = calc.step(now), melts = picture.draw(now);
    wave = calc.busy ? Math.min(1, wave + dt * 4) : Math.max(0, wave - dt * 5);
    const pulses = pulsing(now);
    applyBeat();
    draw(dt);
    let any = counting || melts || acting || pulses || wave > 0 || now - burst < 760 || kick > 0 || drops.active() || (act.planned() && heard()) || queue.length > 0 || peaksMoving() || (beating && beatGrid.active());
    if (!any) for (let i = 0; i < N; i++) if (shown[i] > 0.002) { any = true; break; }
    if (!any && ctx) ctx.clearRect(0, 0, cv.width, cv.height);
    return any;
  }
  function wake() { if (!document.hidden) anim.wake(); }
  document.addEventListener("visibilitychange", () => { if (document.hidden) { calc.step(performance.now()); picture.stop(); } else if (queue.length || beatGrid.active() || calc.on) wake(); });

  // Tell Python this page draws the spectrum (it computes it only on demand)
  async function askSpectrum() {
    if (document.hidden) return;
    try {
      const fn = typeof _waitForPywebviewMethod === "function"
        ? await _waitForPywebviewMethod("want_spectrum", 3000)
        : window.pywebview?.api?.want_spectrum?.bind(window.pywebview.api);
      if (fn) await fn();
    } catch (_) { }
  }
  askSpectrum();
  setInterval(askSpectrum, 3000);
  document.addEventListener("visibilitychange", askSpectrum);

  window.__danSkinViz = feed;
  window.__danSkinVizRefresh = () => { lastK = -1; geo = null; applyBeat(); draw(); };
})();
