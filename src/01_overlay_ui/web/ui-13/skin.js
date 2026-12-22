/* Pulse skin (ui-13): the dan's look and everything that moves.
 *
 * Look: per-dan gradient, accent and base colour from the website's dans.js,
 * the Reform letters as emblems (Greek dans) and DDMythical-style numerals for
 * dans 1-10 (tools/skins/make_dan_emblems.py), and the website's dan ruler.
 * The sublevel rides on the emblem as marks (LOW −−, MID-LOW −, MID none,
 * MID-HIGH +, HIGH ++) that carry the emblem's own effect.
 * The other modes (Celestial, Signicial, Shoegazer, LN, 7K) use the overlay's
 * palettes and a text emblem.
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
  const GREEK_BY_NAME = Object.fromEntries(GREEK.map((d) => [d.name.toLowerCase(), d]));
  const EMBLEMS = [...Array.from({ length: 10 }, (_, i) => `emblems/d${i + 1}.png`), ...GREEK.map((g) => `emblems/${g.file}.png`)];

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
  }
  function setEmblemImage(src) {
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
  if (ruler) new ResizeObserver(() => { if (scanning || pull) measureRuler(); else if (rulerDp) placeRuler(rulerDp, "now"); }).observe(ruler);

  // ── analysing: like tuning a radio.  The ruler sweeps, and the number and the
  // (grey) emblem are the ones under its pointer; the result pulls it in ──────
  const dpInt = hud.querySelector(".px-dp-int"), dpDec = hud.querySelector(".px-dp-dec"), msdEls = [...hud.querySelectorAll(".px-msd, #danSecondaryVal")];
  const MID = 11.8, SWING = 6.4;
  let scanning = false, landPending = false, scanT0 = 0, scanPh = 0, scanIx = -1, dial = 0, pull = null, geoR = null, lastData = null, wave = 0;
  function tune(v) {
    dial = v;
    if (geoR && geoR.h) track.style.transform = `translateY(${(geoR.h / 2 - (RULER_MAX - v) * geoR.step).toFixed(1)}px)`;
    const [whole, rest] = v.toFixed(2).split(".");
    dpInt.textContent = whole.padStart(2, "0"); dpDec.textContent = `.${rest}`;
  }
  const measureRuler = () => { geoR = track && ruler ? { h: ruler.clientHeight, step: step() } : null; };
  function startScan() {
    if (scanning) return;
    scanning = true;
    landPending = true;
    pull = null;
    scanT0 = performance.now();
    scanPh = Math.asin(clamp(((dial || rulerDp || MID) - MID) / SWING, -1, 1));
    scanIx = -1;
    measureRuler();
    if (track) track.style.transition = "none";
    items.forEach((it) => it.classList.remove("on"));
    hud.style.setProperty("--a", "141, 151, 173"); hud.style.setProperty("--a2", "93, 104, 128");
    accent = [141, 151, 173]; accent2 = [93, 104, 128];
    // the numbers of the map before are not this one's
    for (const el of msdEls) if (/\d/.test(el.textContent)) { el.dataset.was = el.textContent; el.textContent = "--.--"; }
    wake();
  }
  // once per frame, from the loop that draws everything
  function scanStep(now) {
    if (scanning && canAnimateNow()) {
      const v = MID + SWING * Math.sin((now - scanT0) / 1000 * 1.75 + scanPh);
      tune(v);
      const i = clamp(Math.floor(v) - 1, 0, 19);
      // (Reform, and the very first map; a text emblem of another mode stays)
      if (i !== scanIx && (hud.dataset.mode === "reform" || hud.dataset.mode === "idle")) { scanIx = i; setEmblemImage(EMBLEMS[i]); }
    } else if (pull) {
      const u = clamp((now - pull.t0) / 720, 0, 1), c = 1.1, e = 1 + (c + 1) * (u - 1) ** 3 + c * (u - 1) ** 2;
      if (u < 1) tune(pull.a + (pull.b - pull.a) * e);
      else { const { b, text } = pull; pull = null; dial = b; [dpInt.textContent, dpDec.textContent] = text; if (rulerDp) placeRuler(rulerDp, "now"); }
    }
  }
  function stopScan() { scanning = false; }
  new MutationObserver(() => {
    if (hud.classList.contains("is-computing")) startScan();
    else if (scanning) {                          // it ended without a result: back to the last one
      stopScan();
      for (const el of msdEls) if (el.dataset.was && !/\d/.test(el.textContent)) el.textContent = el.dataset.was;
      if (lastData) { nameEl.textContent = lastData.danTitle; hud.querySelector(".px-tier-name").textContent = lastData.tierName; window.__danSkinData(lastData); }
    }
    if (rulerDp && !scanning && !pull) placeRuler(rulerDp, "now");     // L changed the layout
    if (scanning || pull) measureRuler();
    geo = null;
    fitDiff();
  }).observe(hud, { attributes: true, attributeFilter: ["class"] });

  // ── the result lands ─────────────────────────────────────────────────────
  // Website "land": the emblem drops in bright and blurred, a light column,
  // two rings, and dots burst out in the dan's colours.
  function land() {
    if (!canAnimateNow()) return;
    const E = { easing: "cubic-bezier(0.16, 1, 0.3, 1)" };
    emb.animate([
      { transform: "scale(1.6)", filter: "blur(10px) brightness(2.6)", opacity: 0 },
      { transform: "scale(0.9)", filter: "blur(0px) brightness(1.7)", opacity: 1, offset: 0.5 },
      { transform: "scale(1.04)", filter: "brightness(1.15)", offset: 0.75 },
      { transform: "scale(1)", filter: "none", opacity: 1 },
    ], { duration: 720, easing: "ease-out" });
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
    drops.pop(cell.offsetLeft + cell.offsetWidth / 2, cell.offsetTop + cell.offsetHeight / 2, emb.offsetWidth * 0.72);
  }

  // ── data from overlay.js (_updateProposalsSkin) ──────────────────────────
  let lastKey = "";
  window.__danSkinData = (d) => {
    if (!d) return;
    const wasScanning = scanning || landPending;
    lastData = d;
    stopScan();
    landPending = false;
    const cat = String(d.category || "");
    const label = String(d.reformLabel || "");
    const mode = label ? "reform" : /7K/.test(cat) ? "7k" : /LN/.test(cat) ? "ln" : "other";
    hud.dataset.mode = mode;
    geo = null;
    const greek = GREEK_BY_NAME[label.toLowerCase()];
    const num = label.match(/^(\d+)/);
    if (greek) {
      applyLook(greek);
      setEmblemImage(`emblems/${greek.file}.png`);
    } else if (num && +num[1] >= 1 && +num[1] <= 10) {
      applyLook(lookFromPalette(d.palette));
      setEmblemImage(`emblems/d${+num[1]}.png`);
    } else {
      applyLook(lookFromPalette(d.palette));
      setEmblemText(d.symbol);
    }
    setMarks(d.tierCount, label);
    const lv = mode === "reform" ? window.DanLevels.level(Number(d.dp) || 1) : null;
    const q = Number(d.tierCount) >= 1 && Number(d.tierCount) <= 5 ? Number(d.tierCount) - 1 : -1;
    mapSpec = {
      reform: !!lv, dp: Number(d.dp) || 0, q,
      title: String((lv && lv.i >= 10 ? label : d.danTitle) || "").toUpperCase(), sub: String(d.tierName || "").toUpperCase(),
      ...(lv ? { img: window.DanLevels.image(lv.i), look: window.DanLevels.LOOK[lv.i] }
        : { text: d.symbol, look: { a: `rgb(${trip(accent)})`, stops: gStops.map(([o, c]) => `${c} ${Math.round(o * 100)}%`).join(", "), fx: "shine" } }),
    };
    const catEl = $("ui-category");
    if (catEl) catEl.textContent = cat.replace(/\s*4K$/, "").replace(/^7K MANIA$/, "7K");
    const key = `${mode}|${label || d.danTitle}|${cat}`;
    if (mode === "reform") {
      rulerDp = Number(d.dp) || 1;
      if (!wasScanning || !canAnimateNow()) placeRuler(rulerDp, "glide");
    } else rulerDp = 0;
    if (wasScanning && dial && canAnimateNow()) {      // the number and the ruler, pulled in together
      const cur = clamp(Math.floor(rulerDp), 1, 20);
      if (rulerDp) items.forEach((it, i) => it.classList.toggle("on", i + 1 === cur));
      measureRuler();
      pull = { a: dial, b: rulerDp ? clamp(rulerDp, 1, 20.999) : Number(d.dp) || 0, t0: performance.now(), text: [dpInt.textContent, dpDec.textContent] };
      nameEl.animate([{ clipPath: "inset(-8% 100% -8% 0)" }, { clipPath: "inset(-8% -2%)" }], { duration: 560, easing: "cubic-bezier(0.16, 1, 0.3, 1)" });
      wake();
    } else { pull = null; dial = Number(d.dp) || 0; }
    if (wasScanning || key !== lastKey) land();
    lastKey = key;
    fitDiff();
  };

  // ── the end of a play: result and the dan it was played at (../result/) ──
  const splash = window.ResultSplash.create(hud);
  let mapSpec = null;          // the map's dan as the splash draws it
  window.__danSkinResult = (r) => splash.show({ ...r, map: scanning ? null : mapSpec });
  function followResult(p) {
    const state = Number(p.game_state) || 0;
    if (state === 2) splash.hide();
    else if (state === 7) splash.update(window.ResultSplash.percent(p.results_accuracy));
    else splash.leave();
  }

  // Idle look: DanOverlay brand colours and logo
  applyLook(BRAND);
  setEmblemImage("logo.svg");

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
  let ceil = -60, eP = 0, fm = 0, fv = 0, top = 1e-4, last = -1e9, kick = 0, ringIx = 0;
  let raf = 0, prev = 0, decay = 0.13, lightGain = 1;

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
      decay = b.decay; lightGain = b.light;
      kick = Math.max(kick, b.s);
      if (b.ring) ringOut(b.s);
    },
  });
  // the drops of the song: a puff of dots from below, and the emblem swells
  const drops = window.Drops.create({
    before: hud.querySelector(".px-ruler"), offsetMs, wake: () => wake(), look: () => gStops.map(([, c]) => c),
    onDrop: (s) => {
      decay = 0.32; lightGain = 1;
      kick = Math.max(kick, s);
      ringOut(s);
      emb.animate([{ transform: "scale(1)" }, { transform: `scale(${(1 + 0.06 * s).toFixed(3)})`, offset: 0.28 }, { transform: "scale(1)" }],
        { duration: 640, easing: "cubic-bezier(0.16, 1, 0.3, 1)" });
    },
  });
  const inPlay = () => beatGrid.clock.state === 2 && beatGrid.clock.playing;
  const notMine = (p) => !!(p && p.md5 && mapMd5 && p.md5 !== mapMd5);
  window.__danSkinMap = (p) => {
    const md5 = String((p && p.md5) || "");
    if (md5 && md5 === mapMd5) return;          // same chart (a mod change re-sends it)
    mapMd5 = md5;
    splash.hide();
    mapSpec = null;
    beatGrid.reset();
    drops.setChart(null);
  };
  window.__danSkinCourse = (p) => { if (p && !notMine(p)) { beatGrid.setChart(p); drops.setChart(p); } };
  window.__danSkinEnvelope = (p) => { if (!notMine(p)) { beatGrid.setEnvelope(p); drops.setAudio(p); } };
  window.__danSkinPlay = (p) => {
    if (!p) return;
    followResult(p);
    beatGrid.report(p);
    if ((beatGrid.active() && (beatOn() || bgOn())) || (drops.planned() && inPlay())) wake();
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
    decay = 0.13; lightGain = 1;
    kick = Math.max(kick, s);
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
    if (!raf) draw();
  }).observe(cv);

  // Fumen's "spectrum" style: 64 mirrored bars (bass in the middle, highs to
  // both sides), rounded, a gradient from the accent (top) to the second colour
  // (bottom), white peak caps that fall faster and faster, and on Stage a
  // reflection under the base.  Plus the website's flash on every kick.
  const SIDE = 32;                                  // bars per side (64 in all)
  const lv = new Float32Array(SIDE), peaks = new Float32Array(SIDE), falls = new Float32Array(SIDE);
  let barGrad = null, reflGrad = null, flashGrad = null, gradKey = "", geo = null;
  function resample() {
    for (let j = 0; j < SIDE; j++) {
      const a = (j * N) / SIDE, z = ((j + 1) * N) / SIDE;
      let v = 0;
      for (let i = Math.floor(a); i < Math.ceil(z) && i < N; i++) v = Math.max(v, shown[i]);
      lv[j] = v;
    }
    // analysing: a wave runs along the bars, out from the middle
    if (wave > 0.01) {
      const at = ((performance.now() - scanT0) / 900) % 1.35 - 0.15;
      for (let j = 0; j < SIDE; j++) lv[j] = Math.max(lv[j], wave * 0.75 * Math.exp(-90 * (j / SIDE - at) ** 2));
    }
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
      flashGrad = ctx.createRadialGradient(W / 2, H, 0, W / 2, H, Math.max(W, H) * 0.8);
      flashGrad.addColorStop(0, `rgba(${r},${g},${b},0.30)`);
      flashGrad.addColorStop(0.55, `rgba(${r},${g},${b},0.09)`);
      flashGrad.addColorStop(1, `rgba(${r},${g},${b},0)`);
    }
    // (text only has no panel for the flash to light)
    if (beatOn() && kick > 0.01 && !root.classList.contains("compat-transparent-text")) {
      ctx.globalAlpha = kick;
      ctx.fillStyle = flashGrad; ctx.fillRect(0, 0, W, H);
      ctx.globalAlpha = 1;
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

  let lastK = -1;
  const paintBg = window.BeatGrid.background({ art, scrim, light });
  function applyBeat() {
    paintBg(kick * (canAnimateNow() ? 1 : 0.3), window.BeatGrid.bgPower(), lightGain);
    const k = beatOn() ? kick * (canAnimateNow() ? 1 : 0.3) : 0;
    if (Math.abs(k - lastK) < 0.004) return;
    lastK = k;
    if (k < 0.004) {
      emb.style.transform = ""; glow.style.opacity = ""; glow.style.transform = "";
      return;
    }
    emb.style.transform = `scale(${(1 + 0.075 * k).toFixed(4)})`;
    glow.style.opacity = (0.38 + 0.6 * k).toFixed(3);
    glow.style.transform = `scale(${(1 + 0.2 * k).toFixed(4)})`;
  }

  function frame(now) {
    raf = 0;
    if (document.hidden) { kick = 0; applyBeat(); return; }
    const dt = Math.min(0.1, (now - prev) / 1000) || 0.016;
    prev = now;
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
    kick *= Math.exp(-dt / decay);
    if (kick < 0.002) kick = 0;
    const beating = beatOn() || bgOn();
    if (beating) beatGrid.step(now); else beatGrid.forget();
    drops.step(beatGrid.songNow(), inPlay());
    scanStep(now);
    wave = scanning && canAnimateNow() ? Math.min(1, wave + dt * 4) : Math.max(0, wave - dt * 5);
    applyBeat();
    draw(dt);
    let any = (scanning && canAnimateNow()) || pull || wave > 0 || kick > 0 || drops.active() || (drops.planned() && inPlay()) || queue.length > 0 || peaksMoving() || (beating && beatGrid.active());
    if (!any) for (let i = 0; i < N; i++) if (shown[i] > 0.002) { any = true; break; }
    if (any) raf = requestAnimationFrame(frame);
    else if (ctx) ctx.clearRect(0, 0, cv.width, cv.height);
  }
  function wake() {
    if (raf || document.hidden) return;
    prev = performance.now();
    raf = requestAnimationFrame(frame);
  }
  document.addEventListener("visibilitychange", () => { if (!document.hidden && (queue.length || beatGrid.active() || scanning || pull)) wake(); });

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
