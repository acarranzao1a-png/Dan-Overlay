/* Josh type shit v2 (ui-15): the dan over the map's picture, to fill a stream.
 *
 * Data, all from overlay.js:
 *   __danSkinData(d)         the analysis landed (dan, sublevel, palette)
 *   __danSkinBackground(url) the picture of the selected map
 *   __danSkinMap / Course / Envelope / Play / Viz   the song, for the pulses
 *
 * What moves, and when:
 *   another map    its picture clouds over, melts and turns into the next one,
 *                  from the centre out
 *   the analysis   the letters of the dan fold into bars that run like an
 *                  equalizer, the MSD spins, and grey emblems flow into each other
 *   the result     the bars open as the new name, the digits stop one after the
 *                  other, the emblem lands and a wave goes out through everything
 *   the music      the emblem and the picture swell with the beat, and the drop
 *                  of the song breaks the picture (drop.js); all of it off until
 *                  it is switched on in the settings
 *
 * Who draws it (melt.js): a shader on the graphics card in OBS, tosu and
 * browsers; the desktop window has no graphics card (overlay_host.py), so there
 * the same melt is worked out small and stretched, which a frosted picture does
 * not show.  Both only while something changes.  At rest there is nothing but a
 * canvas with the picture, one with the emblem, and text: no loop is running.
 */
(() => {
  "use strict";
  const root = document.documentElement, $ = (id) => document.getElementById(id), hud = $("hud-15");
  if (!hud) return;
  const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v), lerp = (a, b, t) => a + (b - a) * t;
  const part = (t, from, dur) => clamp((t - from) / dur), smooth = (t) => t * t * (3 - 2 * t);
  const outExpo = (t) => (t >= 1 ? 1 : 1 - 2 ** (-10 * t)), inCubic = (t) => t * t * t;
  const inOut = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
  const outBack = (t, s = 1.7) => 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2;
  const { DAN, LOOK, level, courseName } = window.DanLevels;

  const FOLD = 230, MORPH = 1150, GHOST = 230, NB = 7;    // ms: letters into bars, picture, one grey emblem;  bars
  const LEAST = 430;                                      // the calculation shows at least this long
  const WAVE = 1700, GIVE_UP = 15000;
  const OPACITY_GHOST = 0.44;

  // "Reduce Motion" in the settings (never the Windows animation setting), and
  // nothing to animate for while the page is not seen
  const still = () => root.classList.contains("reduce-motion") || document.hidden || root.classList.contains("dan-away");
  const bare = () => root.classList.contains("compat-transparent");           // "Text only"

  // ── settings ─────────────────────────────────────────────────────────────
  const S = { logo: 1, msd: 1, dan: 1, tier: 1, opacity: 0.74, blur: 0, bright: 1, beat: false, bg: false, power: 1, offset: 0, drop: "", marathon: true };
  function readSettings() {
    const o = typeof _settings === "object" ? _settings : {}, num = (k, d) => (Number.isFinite(Number(o[k])) ? Number(o[k]) : d);
    S.logo = num("j2Logo", 100) / 100; S.msd = num("j2Msd", 100) / 100; S.dan = num("j2Dan", 100) / 100; S.tier = num("j2Tier", 100) / 100;
    S.opacity = num("j2Opacity", 74) / 100; S.blur = num("j2Blur", 0) / 100; S.bright = num("j2Bright", 100) / 100;
    S.beat = o.j2Pulse === true; S.bg = o.j2PulseBg === true; S.power = num("pulseBgPower", 50) / 50; S.offset = num("pulseOffset", 0);
    S.drop = window.DropFx.NUM[o.j2Drop] ? o.j2Drop : ""; S.marathon = o.j2Marathon !== false;
  }

  // ── colours ──────────────────────────────────────────────────────────────
  const BRAND = { a: "#ff6a3d", stops: "#19bdf0, #6a4ff0 30%, #ff2468 58%, #ff6a3d 78%, #ffbe78" };
  const toRgb = (c) => { const m = String(c).match(/(\d+)\D+(\d+)\D+(\d+)/); return m ? [+m[1], +m[2], +m[3]] : null; };
  const fromHex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const hex = (c) => "#" + c.map((v) => Math.round(v).toString(16).padStart(2, "0")).join("");
  const mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
  const lum = ([r, g, b]) => (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
  const sat = (c) => { const x = Math.max(...c); return x ? (x - Math.min(...c)) / x : 0; };
  function lookFromPalette(pal) {                         // the colours of another mode
    const cols = (pal || []).map(toRgb).filter(Boolean);
    if (!cols.length) return BRAND;
    let a = cols[0];
    for (const c of cols) if (sat(c) * 0.7 + lum(c) * 0.5 > sat(a) * 0.7 + lum(a) * 0.5) a = c;
    while (lum(a) < 0.42) a = mix(a, [255, 255, 255], 0.18);
    const st = cols.map((c, i) => hex(c) + (cols.length > 1 ? ` ${Math.round((i / (cols.length - 1)) * 100)}%` : ""));
    if (cols.length === 1) st.push(`${hex(mix(cols[0], [255, 255, 255], 0.45))} 100%`);
    return { a: hex(a), stops: st.join(", ") };
  }

  // The colours of a text as a loop: there and back, so that it can run for ever,
  // and a light in the way back.  Its first half is the gradient as it is
  function loopStops(stops, light) {
    const list = stops.split(/,(?![^(]*\))/).map((s) => s.trim().split(/\s+/)), st = list.map(([c, o], i) => [o ? parseFloat(o) / 100 : i / Math.max(1, list.length - 1), c[0] === "#" ? fromHex(c) : toRgb(c)]);
    const at = (x) => { let i = 0; while (i < st.length - 2 && x > st[i + 1][0]) i++; const [a, A] = st[i], [b, B] = st[Math.min(i + 1, st.length - 1)]; return mix(A, B, clamp((x - a) / Math.max(1e-6, b - a))); };
    return Array.from({ length: 41 }, (_, i) => { const x = i / 40; return [x, hex(mix(at(1 - Math.abs(1 - x * 2)), [255, 255, 255], light * Math.exp(-(((x - 0.76) / 0.075) ** 2))))]; });
  }

  // ── size ─────────────────────────────────────────────────────────────────
  let W = 0, H = 0, D = 1, U = 1, T = 1;                  // page, device pixels per px, a hundredth of the height, the text's own
  const art = $("jt-art"), shade = $("jt-shade"), emb = $("jt-emb"), halo = $("jt-halo"), ring = $("jt-ring");
  const text = $("jt-text"), msdEl = $("jt-msd"), nameEl = $("jt-name"), tierEl = $("jt-tier");
  const px = (v) => v.toFixed(2) + "px";
  const emblemSize = () => 80 * U * S.logo;
  // An emblem is a square.  A wide LN name goes whole in the middle of a larger one, so
  // that it is as tall as the others, up to the width of the name over it
  const spread = (em = shownEmblem) => (em && em.wide ? Math.max(1, Math.min(em.wide, (0.7 * W) / emblemSize())) : 1);

  function measure() {
    W = Math.max(1, hud.clientWidth); H = Math.max(1, hud.clientHeight); D = Math.min(3, window.devicePixelRatio || 1);
    U = Math.min(H / 100, W / 177.78);
    // the three rows never leave the page, however large they are set
    const tall = 6.58 * S.msd + 3.86 * (0.4 + 0.6 * S.msd) + 18.9 * S.dan + 3.55 * (0.4 + 0.6 * S.tier) + 10.04 * S.tier;
    T = U * Math.min(1, 94 / tall);
    hud.style.setProperty("--tm", px(T * S.msd)); hud.style.setProperty("--tt", px(T * S.tier));
    const e = emblemSize(), h = e * 1.5;
    fitEmblem(); emb.style.marginTop = px(-1.2 * U);
    halo.style.width = halo.style.height = px(h); halo.style.left = halo.style.top = px(-h / 2);
    ring.style.width = ring.style.height = px(e); ring.style.left = ring.style.top = px(-e / 2);
    for (let i = 1; i <= 3; i++) $(`jt-b${i}`).setAttribute("stdDeviation", `0 ${(i * 0.055 * 9.4 * T * S.msd * 0.95).toFixed(2)}`);
  }

  // ── the picture: cropped, blurred and dimmed once, into a canvas ─────────
  const Pic = { img: null, url: "", asked: 0, t0: -1e9, tm: -1e9, moving: false };
  function bake() {
    if (bare()) { art.width = art.height = 1; return; }
    const blur = S.blur * 6 * U * D, small = blur > 20 ? 0.25 : blur > 8 ? 0.5 : 1;       // a blurred one needs fewer pixels
    const w = Math.max(2, Math.round(Math.min(1920, W * D) * small)), h = Math.max(2, Math.round((w * H) / W));
    if (art.width !== w || art.height !== h) { art.width = w; art.height = h; }
    const c = art.getContext("2d", { alpha: false }), im = Pic.img, b = (blur * w) / (W * D);
    c.filter = "none";
    if (im) {
      const iw = im.naturalWidth || im.width, ih = im.naturalHeight || im.height, over = b * 2;
      const s = Math.max((w + over * 2) / iw, (h + over * 2) / ih);
      if (b > 0.3) c.filter = `blur(${b.toFixed(1)}px)`;
      c.imageSmoothingQuality = "high";
      c.drawImage(im, (w - iw * s) / 2, (h - ih * s) / 2, iw * s, ih * s);
      c.filter = "none";
      if (S.bright < 1) { c.fillStyle = `rgba(0,0,0,${(1 - S.bright).toFixed(3)})`; c.fillRect(0, 0, w, h); }
    } else {                                              // a map without one
      const g = c.createRadialGradient(w / 2, h * 0.45, 0, w / 2, h * 0.45, w * 0.62);
      g.addColorStop(0, "#27304c"); g.addColorStop(1, "#070a13");
      c.fillStyle = g; c.fillRect(0, 0, w, h);
    }
  }
  // quieter behind the text and at the corners (the same sums as in melt.js)
  function bakeShade() {
    if (bare()) { shade.width = shade.height = 1; return; }
    const w = 192, h = Math.max(8, Math.min(192, Math.round((192 * H) / W))), k = 100 * U;
    shade.width = w; shade.height = h;
    const c = shade.getContext("2d"), im = c.createImageData(w, h);
    for (let y = 0, i = 3; y < h; y++) for (let x = 0; x < w; x++, i += 4) {
      const qx = (((x + 0.5) / w - 0.5) * W) / k, qy = ((0.5 - (y + 0.5) / h) * H) / k;
      im.data[i] = Math.round((1 - window.Melt.shade(qx, qy)) * 255 + Math.random() - 0.5);
    }
    c.putImageData(im, 0, 0);
  }

  // ── emblems: pictures;  letters for the modes without them (LN, 7K, Shoegazer)
  const images = new Map();
  function load(url) {
    if (!images.has(url)) {
      images.set(url, new Promise((ok) => {
        const im = new Image();
        im.onload = () => (im.decode ? im.decode().then(() => ok(im), () => ok(im)) : ok(im));
        im.onerror = () => { images.delete(url); ok(null); };
        im.src = url;
      }));
      if (images.size > 6) images.delete(images.keys().next().value);
    }
    return images.get(url);
  }
  function letterEmblem(txt, look) {                      // tall, narrow and fainter: the name is over it in the same colours
    const cv = document.createElement("canvas"), big = document.createElement("canvas"); cv.width = cv.height = big.width = big.height = 640;
    const c = cv.getContext("2d"), t = String(txt || "?").trim() || "?";
    const face = /[Ͱ-Ͽ]/.test(t) ? "800 {}px 'Segoe UI', 'Noto Sans', sans-serif" : "ultra-condensed 900 {}px Archivo, 'Arial Black', 'Segoe UI', sans-serif";
    c.font = face.replace("{}", "400"); c.textAlign = "center"; c.textBaseline = "alphabetic";
    const m = c.measureText(t), size = Math.min(520, (400 * 560) / Math.max(1, m.width)), up = Math.min(1.7, 400 / (size * 0.72));
    c.font = face.replace("{}", String(Math.round(size)));
    const n = c.measureText(t), y = (n.actualBoundingBoxAscent - n.actualBoundingBoxDescent) / 2;
    c.translate(320, 320); c.scale(1, Math.max(1, up));
    c.lineJoin = "round"; c.lineWidth = size * 0.1; c.strokeStyle = "#06080e"; c.strokeText(t, 0, y);
    const g = c.createLinearGradient(-n.width / 2, -200, n.width / 2, 200), st = look.stops.split(/,\s*(?=#)/);
    st.forEach((s, i) => { const [col, at] = s.trim().split(/\s+/); g.addColorStop(clamp(at ? parseFloat(at) / 100 : i / Math.max(1, st.length - 1)), col); });
    c.fillStyle = g; c.fillText(t, 0, y);
    const o = big.getContext("2d"); o.globalAlpha = 0.6; o.drawImage(cv, 0, 0);
    return big;
  }
  function inSquare(im, wide) {
    if (!im || wide === 1) return im;
    const cv = document.createElement("canvas"), n = 960, h = (n * im.naturalHeight) / im.naturalWidth;
    cv.width = cv.height = n; cv.wide = wide;
    const c = cv.getContext("2d"); c.imageSmoothingQuality = "high"; c.drawImage(im, 0, (n - h) / 2, n, h);
    return cv;
  }
  let shownEmblem = null;
  const fitEmblem = () => { const e = emblemSize() * spread(); emb.style.width = emb.style.height = px(e); emb.style.left = emb.style.top = px(-e / 2); };
  function drawEmblem(src) {                              // at the size it is seen: shrinking it live costs more and looks worse
    shownEmblem = src; fitEmblem();
    const n = Math.max(16, Math.min(src && src.wide ? 960 : 640, Math.round(emblemSize() * spread() * D)));
    if (emb.width !== n) emb.width = emb.height = n;
    const c = emb.getContext("2d");
    c.clearRect(0, 0, n, n);
    if (src) { c.imageSmoothingQuality = "high"; c.drawImage(src, 0, 0, n, n); }
  }

  // ── the text ─────────────────────────────────────────────────────────────
  const span = (cls, t) => { const e = document.createElement("span"); e.className = cls; e.textContent = t; return e; };
  const glyph = (c) => { const e = span("c", ""); e.append(span("o", c), span("f", c)); return e; };
  const reels = [0, 1, 2, 3, 4].map((i) => {
    const r = span(i === 2 ? "rl" : "rl d", "");
    msdEl.append(r);
    if (i === 2) { r.append(glyph(".")); return null; }
    const sl = span("sl", "");
    for (let d = 0; d < 20; d++) sl.append(glyph(String(d % 10)));
    r.append(sl);
    return { box: r, sl, p: 0, p0: 0, look: "" };
  }).filter(Boolean);
  const unit = span("un", ""); unit.append(span("o", "MSD"), span("f", "MSD")); msdEl.append(unit);
  const bx = tierEl.querySelector(".bx"), sweep = bx.querySelector("b"), tx = tierEl.querySelector(".tx");
  const bars = Array.from({ length: NB }, () => { const b = document.createElement("div"); b.className = "bar"; nameEl.append(b); return { el: b, x: 0, h: 0, o: 0, x0: 0, h0: 0, o0: 0 }; });

  /* How much closer each letter goes to the one before, in em.  Every letter is an
   * element of its own, so the pairs that the font brings closer (TA, LT, DA) are
   * lost: they are measured here, whole and apart.  Next to a D or a K, which the
   * font hardly moves, the slope of an A still leaves a hole at this size */
  const MORE = { DA: -0.035, KA: -0.01, PA: -0.03 };
  function pairs(name, fs) {
    const box = document.createElement("div"), one = (t) => { const s = span("", t); s.style.cssText = "position:absolute;white-space:pre"; box.append(s); return s; };
    box.style.cssText = `position:absolute;visibility:hidden;letter-spacing:0;font-kerning:normal;font-size:${px(fs)}`;
    const all = name.map((c, i) => (i && c.trim() && name[i - 1].trim() ? [name[i - 1] + c, one(name[i - 1] + c), one(name[i - 1]), one(c)] : null));
    nameEl.append(box);
    const w = (e) => e.offsetWidth;
    const out = all.map((a) => (a ? (w(a[1]) - w(a[2]) - w(a[3])) / fs + (MORE[a[0]] || 0) : 0));
    box.remove();
    return out;
  }
  // the letters of a dan, measured once per size.  In a marathon (marathon.js) it stands
  // somewhere else: host, in `into`;  most: its size;  room: the widest it can be
  function makeWord(d, host = nameEl, most = 27 * T * S.dan, room = Math.min(118 * T * S.dan, 0.93 * W), into = null) {
    if (into) into.append(host);
    const el = document.createElement("div");
    el.className = "word"; el.style.setProperty("--loop", loopStops(d.look.stops, 0.62).map(([o, c]) => `${c} ${(o * 100).toFixed(1)}%`).join(", "));
    for (const c of d.name) { const l = span("lt", ""); l.append(span("o", c), span("f", c), span("w", c)); el.append(l); }
    host.append(el);
    pairs(d.name, 400).forEach((k, i) => { if (Math.abs(k) > 0.001) el.children[i].style.marginLeft = `${k.toFixed(4)}em`; });
    el.style.setProperty("--fs", px(most));
    const fs = Math.min(most, (most * room) / Math.max(1, el.offsetWidth));
    el.style.setProperty("--fs", px(fs));
    const width = el.offsetWidth;
    const all = [...el.children].map((l) => ({ l, f: l.children[1], hi: l.children[2], off: l.offsetLeft, w: l.offsetWidth, x: l.offsetLeft + l.offsetWidth / 2 - width / 2, s: 1, o: 1, h: 0, s0: 1, o0: 1, h0: 0 }));
    for (const q of all) { q.f.style.backgroundSize = `${width * 2}px 100%`; q.f.style.backgroundPosition = `calc(var(--gx, 0px) - ${q.off}px) 0`; q.hi.style.opacity = 0; }
    return { el, on: all.filter((q) => q.l.textContent.trim()), fs, width };
  }
  function pose(q, s, o, h, y = 1) {
    q.s = s; q.o = o; q.h = h;
    q.l.style.transform = s === 1 && y === 1 ? "" : `scale(${s.toFixed(4)}, ${y.toFixed(4)})`;
    q.l.style.opacity = o; q.hi.style.opacity = h;
  }
  const seen = (w, on) => { if (w) w.el.style.visibility = on ? "" : "hidden"; };

  // where the three rows go: one block, centred, whatever is in it and its sizes
  function rows(d, w) {
    const has = d.value || d.due, cap = has ? 6.58 * S.msd * T : 0, name = w.fs * 0.7, pill = d.tier ? 10.04 * S.tier * T : 0;
    const g1 = has ? 3.86 * (0.4 + 0.6 * S.msd) * T : 0, g2 = d.tier ? 3.55 * (0.4 + 0.6 * S.tier) * T : 0;
    const top = H / 2 - (cap + g1 + name + g2 + pill) / 2;
    return [top - 2.82 * S.msd * T, top + cap + g1 + name / 2, top + cap + g1 + name + g2];
  }
  function tierWidth(t) { const was = tx.textContent; tx.textContent = t; const w = tx.offsetWidth; tx.textContent = was; return w; }

  // ── what is shown: C.now, and C.next on its way ──────────────────────────
  // d: { key, name, tier, value "34.02", unit, look, em (canvas or image), mode, sig,
  //      due: the value comes later and its place is kept }
  const IDLE = { key: "", name: ["D", "A", "N", "O", "V", "E", "R", "L", "A", "Y"], tier: "READY", value: "", unit: "MSD", look: BRAND, em: null, mode: "" };
  const C = { st: "rest", now: IDLE, next: null, w1: null, w2: null, tc: 0, tr: 0, box: null, y: null };
  let melt = null, kick = 0, covered = false;               // kick: the pulse now, 0..1
  const swell = window.BeatGrid.swell(), anim = window.BeatGrid.loop(frame);

  function layText() {                                    // after a change of size, settings or font
    if (C.w1) C.w1.el.remove();
    if (C.w2) C.w2.el.remove();
    C.w1 = makeWord(C.now); C.w2 = C.next ? makeWord(C.next) : null;
    C.now.tw = tierWidth(C.now.tier);
    if (C.next) { C.next.tw = tierWidth(C.next.tier); seen(C.w2, false); }
  }
  function place(y) {
    C.y = y;
    msdEl.style.transform = `translate(-50%, ${px(y[0])})`; nameEl.style.transform = `translateY(${px(y[1])})`; tierEl.style.transform = `translate(-50%, ${px(y[2])})`;
  }
  function box(w, h, o, up) {
    C.box = { w, h, o };
    bx.style.width = px(w); bx.style.height = px(h); bx.style.marginLeft = px(-w / 2); bx.style.marginTop = px(-h / 2);
    tx.style.opacity = o; tx.style.transform = `translate(-50%, ${(-47 + up).toFixed(1)}%)`;
  }
  const boxOf = (d) => { const fs = 6.2 * T * S.tier; return d.tier ? [d.tw + 1.25 * fs, 1.62 * fs] : [0, 0]; };
  function reel(r, p, speed) {
    p = ((p % 10) + 10) % 10; r.p = p;
    r.sl.style.transform = `translateY(${(-p * 1.3).toFixed(3)}em)`;
    const look = speed > 0.04 ? String(Math.min(3, Math.ceil(speed * 3))) : "";
    if (look !== r.look) { r.look = look; r.sl.style.filter = look && !hud.classList.contains("lite") ? `url(#jt-v${look})` : ""; }
    r.sl.style.opacity = speed > 0 ? (1 - speed * 0.3).toFixed(3) : 1;
  }
  const digits = (d) => (d.value ? d.value.padStart(5, " ") : " 0.00").replace(".", "").split("").map((c) => (c === " " ? 0 : +c));
  function dress(d) {                                     // unit, colours and a first digit only when there is one
    hud.style.setProperty("--a", d.look.a); hud.style.setProperty("--edge", hex(mix(fromHex(d.look.a), [16, 20, 32], 0.3)));
    if (unit.firstChild.textContent !== d.unit) for (const e of unit.children) e.textContent = d.unit;
    reels[0].box.classList.toggle("none", d.value.length < 5);
    if (tx.textContent !== d.tier) tx.textContent = d.tier;
    const [r, g, b] = fromHex(d.look.a);
    halo.style.background = `radial-gradient(closest-side, rgba(${r},${g},${b},.62), rgba(${r},${g},${b},.22) 45%, rgba(${r},${g},${b},0))`;
    ring.style.background = `radial-gradient(closest-side, rgba(${r},${g},${b},0) 74%, rgba(${r},${g},${b},.8) 90%, rgba(${r},${g},${b},0))`;
  }

  // ── the colours run ──────────────────────────────────────────────────────
  // At rest the gradient of the name goes on moving, and the other texts take part
  // of its colour as it passes: one light for the three rows.  The letters are
  // drawn once, as a mask over the page's own, and all that moves is a strip of
  // colour behind them: painting the text again each time took a whole core.
  // Without a graphics card 30 times a second, which is enough for this slow
  const flow = { x: 0, t: 0, id: 0, raf: 0, on: false, cv: document.createElement("canvas"), mask: document.createElement("canvas"), rows: [], w: 1 };
  flow.cv.className = "jt-flow"; text.after(flow.cv);
  const fctx = flow.cv.getContext("2d"), canFlow = "fontStretch" in fctx;
  const strips = new Map();
  function strip(stops, light, w) {                       // one turn of the loop, a pixel high
    const id = `${stops}|${light}|${w}`;
    if (!strips.has(id)) {
      const v = document.createElement("canvas"), g = v.getContext("2d"); v.width = w; v.height = 1;
      const l = g.createLinearGradient(0, 0, w, 0); for (const [o, col] of loopStops(stops, light)) l.addColorStop(o, col);
      g.fillStyle = l; g.fillRect(0, 0, w, 1);
      if (strips.size > 12) strips.clear();
      strips.set(id, v);
    }
    return strips.get(id);
  }
  function pour(d, dg) {
    flow.on = false;
    if (!canFlow) return;
    const white = [255, 255, 255], a = fromHex(d.look.a), w = Math.max(2, Math.round(C.w1.width * 2 * D)), pale = `#ffffff, ${hex(mix(white, a, 0.5))}`, own = `${d.look.a}, ${hex(mix(a, white, 0.55))}`;
    const dot = msdEl.querySelector(".rl:not(.d) .f"), row = (els, stops, light) => {
      const at = els.flatMap((e) => { const css = getComputedStyle(e), font = `${css.fontWeight} ${parseFloat(css.fontSize) * D}px ${css.fontFamily}`; return window.Calc.letters(e, hud).map((q) => ({ ...q, font })); });
      if (!at.length) return null;
      const x0 = Math.min(...at.map((q) => q.x)), x1 = Math.max(...at.map((q) => q.x + q.w)), y0 = Math.min(...at.map((q) => q.y)), y1 = Math.max(...at.map((q) => q.y + q.h));
      return { at, x0, x1, y0, y1, im: strip(stops, light, w) };
    };
    const rows = [row(C.w1.on.map((q) => q.f), d.look.stops, 0.62)];
    if (d.value) rows.push(row([...reels.filter((r) => !r.box.classList.contains("none")).map((r) => r.sl.children[dg[reels.indexOf(r)]].lastChild), dot], pale, 0), row([unit.lastChild], own, 0.4));
    if (d.tier) rows.push(row([tx], pale, 0));
    flow.rows = rows.filter(Boolean);
    const X0 = Math.floor(Math.min(...flow.rows.map((r) => r.x0)) * D) / D, Y0 = Math.floor(Math.min(...flow.rows.map((r) => r.y0)) * D) / D;
    const X1 = Math.max(...flow.rows.map((r) => r.x1)), Y1 = Math.max(...flow.rows.map((r) => r.y1)), n = Math.ceil((X1 - X0) * D), m = Math.ceil((Y1 - Y0) * D);
    if (!(n > 0 && m > 0) || n > 8000) return;
    for (const v of [flow.cv, flow.mask]) { v.width = n; v.height = m; }
    Object.assign(flow.cv.style, { left: px(X0), top: px(Y0), width: px(n / D), height: px(m / D) });
    const g = flow.mask.getContext("2d");
    g.fontStretch = "expanded"; g.fillStyle = "#000"; g.textBaseline = "alphabetic";
    for (const r of flow.rows) {
      for (const q of r.at) { if (g.font !== q.font) { g.font = q.font; g.fontStretch = "expanded"; } g.fillText(q.c, (q.x - X0) * D, (q.base - Y0) * D); }
      Object.assign(r, { l: Math.floor((r.x0 - X0) * D), t: Math.floor((r.y0 - Y0) * D), W: Math.ceil((r.x1 - r.x0) * D) + 2, H: Math.ceil((r.y1 - r.y0) * D) + 2 });
    }
    flow.w = w; flow.from = (X0 - (W / 2 - C.w1.width / 2)) * D;           // the strip starts where the name does
    flow.on = true; drip();
  }
  function drip() {
    const g = fctx, { w, cv } = flow;
    g.globalCompositeOperation = "source-over"; g.clearRect(0, 0, cv.width, cv.height);
    for (const r of flow.rows) {
      let x = (flow.x * w - flow.from) % w; while (x > r.l) x -= w; while (x + w <= r.l) x += w;
      g.save(); g.beginPath(); g.rect(r.l, r.t, r.W, r.H); g.clip();
      for (; x < r.l + r.W; x += w) g.drawImage(r.im, 0, 0, w, 1, x, r.t, w, r.H);
      g.restore();
    }
    g.globalCompositeOperation = "destination-in"; g.drawImage(flow.mask, 0, 0);
  }
  function runs() {
    if (flow.id || flow.raf || !flow.on || mara.on || Ai.playing) return;
    flow.t = performance.now();
    const next = () => { if (hud.classList.contains("lite")) flow.id = setTimeout(go, 33); else flow.raf = requestAnimationFrame(go); };
    const go = () => {
      flow.id = flow.raf = 0;
      if (still() || C.st !== "rest" || !ready || !flow.on || mara.on || Ai.playing) return;        // wake() and settle() start it again
      const now = performance.now();
      flow.x = (flow.x + Math.min(200, now - flow.t) / 7500) % 1; flow.t = now;
      drip(); next();
    };
    next();
  }
  function ebb() {                                        // the page's own letters again, with the colours where they are
    if (!hud.classList.contains("flow")) return;
    hud.style.setProperty("--gx", `${(flow.x * C.w1.width * 2).toFixed(1)}px`);
    hud.classList.remove("flow");
  }

  // everything where it ends
  function settle() {
    if (C.next) { if (C.w1) C.w1.el.remove(); C.w1 = C.w2; C.w2 = null; C.now = C.next; C.next = null; }
    C.st = "rest";
    const d = C.now, dg = digits(d), b = boxOf(d);
    hud.classList.remove("go");
    seen(C.w1, true); C.w1.on.forEach((q) => pose(q, 1, 1, 0));
    bars.forEach((x) => { x.o = 0; x.el.style.visibility = "hidden"; });
    reels.forEach((r, i) => reel(r, dg[i], 0));
    dress(d); place(rows(d, C.w1));
    msdEl.style.opacity = d.value ? 1 : 0; tierEl.style.opacity = d.tier ? 1 : 0; sweep.style.opacity = 0;
    box(b[0], b[1], 1, 0); text.style.transform = "";
    if (shownEmblem !== d.em || !emb.width) drawEmblem(d.em);
    emb.style.transform = ""; emb.style.opacity = S.opacity; halo.style.opacity = 0; ring.style.visibility = "hidden";
    pour(d, dg); hud.classList.toggle("flow", flow.on && !mara.on); runs();
  }

  // ── the changes ──────────────────────────────────────────────────────────
  function startCalc(now) {
    clearTimeout(aiTimer); Ai.stop();
    if (C.st === "calc" && !C.next) return;
    if (C.next && now < C.tr) { dropNext(); return; }
    if (C.next) {                                         // it was still landing: go on from what is seen
      if (C.w1) C.w1.el.remove();
      C.w1 = C.w2; C.w2 = null; C.now = C.next; C.next = null;
    }
    C.st = "calc"; C.tc = now; C.tr = Infinity; C.grey = false; ghost = window.Calc.passing(C.now.mode, Math.floor(Math.random() * 20));
    for (const q of C.w1.on) { q.s0 = q.s; q.o0 = q.o; q.h0 = q.h; }
    for (const b of bars) { b.x0 = b.x; b.h0 = b.h; b.o0 = b.o; }
    for (const r of reels) r.p0 = r.p;
    mara.leave();
    C.b0 = C.box; C.m0 = Number(msdEl.style.opacity) || 0; C.t0 = Number(tierEl.style.opacity) || 0; C.y0 = C.y;
    ebb(); hud.classList.add("go");
    if (melt) melt.leave(C.now);
    wake();
  }
  function dropNext() { if (C.w2) C.w2.el.remove(); C.w2 = null; C.next = null; C.tr = Infinity; }
  function result(d, now) {
    if ((C.next || C.st !== "calc") && d.key === (C.next || C.now).key) return;      // the same one again
    if (C.st !== "calc" || (C.next && now >= C.tr)) startCalc(now);
    dropNext();
    C.next = d; C.w2 = makeWord(d); d.tw = tierWidth(d.tier); seen(C.w2, false);
    C.tr = Math.max(now, C.tc + LEAST); C.y1 = rows(d, C.w2); C.b1 = boxOf(d); C.dressed = false;
    if (melt) melt.arrive(d);
    wake();
  }

  // the grey emblems of the calculation: which two are seen, and how far one is into the other
  let ghost = window.Calc.passing("", 3);
  function ghosts(a) { const i = Math.floor(a / GHOST); return { i, x: inOut((a % GHOST) / GHOST) }; }

  // ── one frame of the text ────────────────────────────────────────────────
  function drawText(now) {
    const a = now - C.tc, b = now - C.tr, N = C.next, P = C.now, W1 = C.w1, W2 = C.w2, landed = b >= 0;
    if (landed && !C.dressed) { C.dressed = true; dress(N); }
    if (!landed && a > 120 && !C.grey) { C.grey = true; hud.style.setProperty("--a", "#c9d2e6"); hud.style.setProperty("--edge", "#8a94ad"); }

    // MSD: it spins while it is computed, and its digits stop one after the other
    const dg = N ? digits(N) : null;
    reels.forEach((r, i) => {
      const V = 15.5 + i * 1.7, t0 = i * 26, run = (t) => (t < 260 ? (V * t * t) / 520 : V * (t - 130)) / 1000;
      const land = C.tr + 60 + i * 85, dur = 520;
      if (now < land) { const t = Math.max(0, a - t0); reel(r, r.p0 + run(t), Math.min(1, t / 260)); return; }
      if (now >= land + dur) { reel(r, dg[i], 0); return; }
      const p0 = r.p0 + run(Math.max(0, land - C.tc - t0));
      let end = Math.floor(p0 / 10) * 10 + dg[i];
      while (end < p0 + 3.2) end += 10;
      reel(r, p0 + (end - p0) * outBack(part(now, land, dur), 0.9), (1 - part(now, land, dur * 0.5)) * 0.9);
    });
    msdEl.style.opacity = landed ? lerp(1, N.value ? 1 : 0, part(b, 0, 260)) : lerp(C.m0, 1, part(a, 0, 220));

    // the name: letters fold into bars, the bars run, and open as the next name
    seen(W1, a < FOLD + 130); seen(W2, b > 60);
    const thin = 0.105;
    if (a < FOLD + 130) W1.on.forEach((q, i) => {
      const k = inCubic(part(a, Math.abs(i - (W1.on.length - 1) / 2) * Math.min(16, 90 / W1.on.length), FOLD - 40));
      pose(q, lerp(q.s0, thin, k), k >= 1 ? 0 : q.o0, Math.max(k * 0.9, q.h0 * (1 - k)));
    });
    const each = W2 ? Math.min(38, 190 / W2.on.length) : 38, wait = (i) => 150 + Math.abs(i - (W2.on.length - 1) / 2) * each;
    if (b > 60) W2.on.forEach((q, i) => {
      const k = part(b, wait(i), 460);
      pose(q, k <= 0 ? thin : lerp(thin, 1, outBack(k, 1.5)), k <= 0 ? 0 : 1, 1 - part(b, wait(i) + 90, 420), k <= 0 ? 1 : lerp(1.1, 1, outExpo(k)));
    });
    const u = T * S.dan, H1 = W1.fs * 0.7, wd = 1.75 * u, go = inOut(part(a, FOLD - 60, 340)), back = landed ? inOut(part(b, 0, 230)) : 0;
    const near = (w, j) => w.on[Math.round((j * (w.on.length - 1)) / (NB - 1))];
    bars.forEach((r, j) => {
      const show = (a > FOLD - 90 || r.o0 > 0) && b < 560;
      r.el.style.visibility = show ? "visible" : "hidden";
      if (!show) { r.o = 0; return; }
      const wave = 0.3 + 0.7 * (0.5 + 0.5 * Math.sin((a / 1000) * 8.2 - j * 0.82)) ** 1.5;
      r.x = lerp(r.o0 > 0 ? r.x0 : near(W1, j).x, (j - (NB - 1) / 2) * 8.6 * u, go); r.h = lerp(r.o0 > 0 ? r.h0 : H1, wave * 15.5 * u, go);
      r.o = Math.max(r.o0, part(a, FOLD - 90, 70));
      if (landed) {
        const q = near(W2, j);
        r.x = lerp(r.x, q.x, back); r.h = lerp(r.h, W2.fs * 0.742, back); r.o *= 1 - part(b, wait(W2.on.indexOf(q)), 120);
      }
      const c = landed ? mix([255, 255, 255], fromHex(N.look.a), part(b, 0, 200) * 0.45) : mix([127, 138, 166], [255, 255, 255], 0.55 + 0.45 * wave), st = r.el.style;
      st.width = px(wd); st.height = px(r.h); st.marginLeft = px(-wd / 2); st.marginTop = px(-r.h / 2);
      st.transform = `translateX(${px(r.x)})`; st.opacity = r.o; st.background = `rgb(${c.map(Math.round)})`;
      st.boxShadow = `0 0 0 ${px(0.34 * u)} #06080e`;
    });

    // the pill closes to a line that scans, and opens again
    const lw = 34 * T * S.tier, lh = 0.9 * T * S.tier, open = b > 300;
    if (open) { const k = N.tier ? outBack(part(b, 300, 420), 1.4) : 0, o = outExpo(part(b, 380, 420)); box(lerp(lw, C.b1[0], k), lerp(lh, C.b1[1], Math.max(0, k)), o, (1 - o) * 55); }
    else { const k = inOut(part(a, 0, 260)); box(lerp(C.b0.w || lw, lw, k), lerp(C.b0.h || lh, lh, k), C.b0.o * (1 - part(a, 0, 130)), 0); }
    tierEl.style.opacity = landed ? lerp(1, N.tier ? 1 : 0, part(b, 200, 200)) : lerp(C.t0, 1, part(a, 0, 220));
    sweep.style.opacity = part(a, 200, 120) * (landed ? 1 - part(b, 200, 200) : 1);
    sweep.style.transform = `translateX(${(((-17 + 100 * (0.5 - 0.5 * Math.cos((a / 1000) * 5.2))) / 34) * 100).toFixed(1)}%)`;

    // a long name is smaller: the other rows stay as close to it
    const y1 = landed ? C.y1 : C.y0, k = landed ? outExpo(part(b, 0, 500)) : 0;
    place(C.y0.map((v, i) => lerp(v, y1[i], k)));
    const j = landed ? Math.exp(-b / 140) * Math.sin(b / 34) : 0;        // the text jumps a little with the wave
    text.style.transform = Math.abs(j) > 0.01 ? `scale(${(1 + j * 0.012).toFixed(4)})` : "";
    return !landed || b < 1050;
  }

  // ── one frame of everything ──────────────────────────────────────────────
  function frame(now) {
    if (still()) { finish(); return false; }
    pulse(now);
    if (C.st === "calc" && !C.next && now - C.tc > GIVE_UP) { finish(); return false; }      // no result came: the last one stays
    const calm = C.st === "calc", textMoves = calm && drawText(now);
    const b = calm ? now - C.tr : 1e9, m = Pic.moving && Pic.tm > 0 ? part(now - Pic.tm, 0, MORPH) : Pic.moving ? 0 : 1;
    if (Pic.moving && m >= 1) { Pic.moving = false; }
    const drop = calm || Pic.moving ? null : Drop.at(now), hard = !!melt && melt.kind === "gpu";
    dropText(drop);
    if (!drop || hard) { if (softDrop) softDrop.stop(); }
    const moves = Pic.moving || textMoves || (calm && b < WAVE) || !!(drop && hard);
    if (moves && melt) {
      try {
        covered = melt.draw({
          now, a: calm ? now - C.tc : 1e9, b, calc: calm ? clamp(part(now - C.tc, 0, 260) - part(b, 0, 320)) : 0,
          m: m < 1 ? m * (2 - m) * 0.35 + m * 0.65 : 1, cloud: Pic.moving ? smooth(part(now - Pic.t0, 0, 340)) : 0, moving: Pic.moving,
          from: C.now, to: C.next || C.now, ghost, ghosts, kick, view, drop,
        });
      } catch (e) {                                       // never without a result on the screen for a drawing that failed
        console.warn("[skin 15]", e);
        try { melt.stop(); } catch (_) { }
        melt = null; covered = false;
      }
    } else if (melt && covered) { covered = false; endCalc(); melt.rest(now); }
    if (!moves && calm) endCalc();
    if (!moves) applyPulse(drop);
    const plays = mara.step(now);
    if (drop && !hard && !moves) { softDrop = softDrop || window.DropFx.soft(view); softDrop.draw(drop.kind, drop.d, C.now.look.a, drop.d > 0.12 && S.bg && !bare() ? 1 + 0.05 * kick * Math.min(1.4, S.power) : 1); }
    return moves || plays || !!drop || Drop.near() || !!(melt && melt.fading(now)) || pulsing();
  }
  function endCalc() { if (C.st === "calc") { settle(); aiSoon(500); } }

  // ── a dan made with AI (../ai/ai-dan.js) ─────────────────────────────────
  // Its dan lands as any other's; then a prompt makes it again, in gold
  const Ai = window.AiDan;
  let aiTimer = 0, playing = false;
  function aiSoon(ms) { clearTimeout(aiTimer); if (Ai.waiting) aiTimer = setTimeout(aiPlay, ms); }
  async function aiTurn(im) {                             // the same dan, in gold
    const d = C.now; if (!Ai.waiting || C.st !== "rest" || !d.course) return;
    if (!im) { im = await Ai.load(d.i); if (!im || C.now !== d || C.st !== "rest" || !Ai.waiting) return; }
    Ai.gold(true);
    C.now = { ...d, look: Ai.LOOK, em: im }; C.now.key = keyOf(C.now);
    if (C.w1) C.w1.el.remove(); C.w1 = makeWord(C.now); C.now.tw = tierWidth(C.now.tier);
    settle(); mara.layout();
  }
  async function aiPlay() {
    const d = C.now; if (!Ai.waiting || C.st !== "rest" || !d.course || !ready) return;
    const im = await Ai.load(d.i);
    if (!im || !Ai.waiting || C.now !== d || C.st !== "rest") return;
    if (still() || playing || mara.on) { aiTurn(im); return; }
    ebb();
    const name = [];
    for (const q of C.w1.on) for (const z of window.Calc.letters(q.f, hud)) { const p = name[name.length - 1]; if (p && z.x - p.x - p.w > C.w1.fs * 0.12) name.push({ ...p, c: " ", x: p.x + p.w, w: z.x - p.x - p.w }); name.push(z); }
    if (!name.length) { aiTurn(im); return; }
    const css = getComputedStyle(C.w1.on[0].f), base = name[0].base, mono = "'JetBrains Mono', 'Cascadia Mono', Consolas, monospace";
    Ai.play({
      i: d.i, host: hud, was: d.em, emb: { x: W / 2, y: H / 2 - 1.2 * U, s: emblemSize() }, u: emblemSize() * 0.5, dim: S.opacity,
      name, own: d.look.stops, font: `${css.fontWeight} ${css.fontSize} ${css.fontFamily}`, stretch: "expanded", ink: 0.115,
      prompt: { x: W / 2, y: base + 9.4 * T, font: `800 ${(4 * T).toFixed(1)}px ${mono}`, align: "center", plate: 4 * T },
      step: { x: W / 2, y: base - C.w1.fs * 0.72 - 3.6 * T, font: `800 ${(4.6 * T).toFixed(1)}px ${mono}`, align: "center", plate: 4.6 * T },
      hide: [emb, nameEl, msdEl, tierEl, flow.cv], dimmed: [],
      turn: () => { void aiTurn(im); },
      done(cut) {
        if (C.st !== "rest") return;
        runs();
        if (!cut && !still()) for (const e of [msdEl, tierEl]) e.animate([{ opacity: 0 }, { opacity: e.style.opacity }], { duration: 320, easing: "ease-out" });
      },
    });
  }
  function finish() {                                     // no animation: straight to the end
    dropText(null); if (softDrop) softDrop.stop();
    Ai.stop(); anim.stop(); swell.stop();
    kick = 0; Pic.moving = false; covered = false;
    if (C.st === "calc" || C.next) settle();
    if (melt) melt.stop();
    applyPulse();
  }
  function wake() {
    if (still()) { finish(); return; }
    if (C.st === "rest" && ready) runs();
    anim.wake();
  }

  // ── what melt.js draws from ──────────────────────────────────────────────
  const view = {
    hud, art, emb, halo, ring, host: $("jt-melt"), pic: $("jt-pic"), logo: $("jt-logo"), shadeCv: shade, noise: () => window.Melt.noise(), S,
    get W() { return W; }, get H() { return H; }, get D() { return D; }, get U() { return U; }, get size() { return emblemSize() * mara.grow; }, get side() { return emblemSize(); }, spread, get grow() { return mara.grow; },
    bare, OPACITY_GHOST, GHOST, fns: { clamp, lerp, part, smooth, outExpo, inOut, outBack, fromHex, mix },
    drawEmblem, sheet: null,
  };

  // ── a marathon is played ─────────────────────────────────────────────────
  const mara = window.JoshMarathon.create({
    hud, S, text, still, emb, logo: $("jt-logo"), extras: [msdEl, tierEl], word: makeWord, size: () => ({ W, H, D, U }),
    dan: () => C.now, shown: () => { ebb(); return C.w1; },
    ready: () => ready && C.st === "rest" && C.now !== IDLE,
    // the dan of a song of the marathon, as if it were a map: what the page draws of it
    async danOf(dp) {
      const lv = level(dp), i = lv.i, em = await load(Ai.on ? Ai.url(i) : window.DanLevels.large(i));
      return { i, dp, em, look: LOOK[i], course: courseName(i), name: Array.from(i < 10 ? courseName(i) : DAN[i].toUpperCase()) };
    },
    icon: (i) => (Ai.on ? Ai.url(i) : window.DanLevels.large(i)),
    askSongs() { if (C.now.course) void apiCall("want_levels", false); },
    ai: () => (Ai.on && C.now.look === Ai.LOOK && C.now.course ? Ai : null), redraw: (src) => drawEmblem(src || C.now.em),
    songNow: () => beat.songNow(), wake: () => { if (!still()) wake(); },
    back() {                                              // the page's own text again
      if (C.st !== "rest") return;
      hud.classList.toggle("flow", flow.on); runs();
      if (!still()) for (const e of [text, flow.cv]) e.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 420, delay: 120, easing: "ease-out", fill: "backwards" });
    },
  });

  // ── a picture arrives ────────────────────────────────────────────────────
  // overlay.js sends a small one (960 x 540); a page that fills a stream asks
  // for a larger one and gives it a moment, which the clouding over covers
  const apiCall = async (name, ...args) => {
    try {
      const fn = typeof _waitForPywebviewMethod === "function" ? await _waitForPywebviewMethod(name, 1500) : null;
      return fn ? await fn(...args) : null;
    } catch (_) { return null; }
  };
  const picture = (url) => new Promise((ok) => {
    if (!url) { ok(null); return; }
    const im = new Image();
    if (/^https?:/.test(url)) im.crossOrigin = "anonymous";
    im.onload = () => (im.decode ? im.decode().then(() => ok(im), () => ok(im)) : ok(im));
    im.onerror = () => { if (im.crossOrigin) { const again = new Image(); again.onload = () => ok(again); again.onerror = () => ok(null); again.src = url; } else ok(null); };
    im.src = url;
  });
  window.__danSkinBackground = async (url) => {
    url = url || "";
    if (url === Pic.url && url) return;                   // another difficulty of the same song
    Pic.url = url;
    const turn = ++Pic.asked;
    if (ready && !bare() && !still()) {
      if (melt) melt.keep(Pic.moving);                    // what is seen now is where it starts from
      Pic.t0 = performance.now(); Pic.tm = -1; Pic.moving = true;
      wake();
    }
    const large = url && Math.max(W * D, (H * D * 16) / 9) > 1000 && !bare();
    const better = large ? apiCall("get_map_picture", Math.round(W * D), Math.round(H * D)).then((u) => (u ? picture(u) : null)) : Promise.resolve(null);
    const late = new Promise((r) => setTimeout(() => r(null), 260));
    const im = (large && (await Promise.race([better, late]))) || (await picture(url));
    // the page's own picture changes once the melt covers it
    const hold = Pic.moving && melt ? Pic.t0 + melt.hold - performance.now() : 0;
    if (hold > 0) await new Promise((r) => setTimeout(r, hold));
    if (turn !== Pic.asked) return;
    Pic.img = im;
    if (!ready) return;
    bake();
    if (Pic.moving) { if (melt) melt.next(); Pic.tm = performance.now(); wake(); }
    if (large) better.then((big) => { if (big && big !== im && turn === Pic.asked) { Pic.img = big; bake(); if (melt) melt.sharper(); } });
  };

  // ── a result arrives ─────────────────────────────────────────────────────
  const bound = (k) => { const e = document.querySelector(`.js-offscreen [data-bind="${k}"]`); return e ? e.textContent.trim() : ""; };
  let turnData = 0;
  const keyOf = (o) => [o.name.join(""), o.tier, o.value, o.unit, o.look.stops, o.sig].join("|");
  window.__danSkinData = async (d) => {
    if (!d) return;
    const turn = ++turnData, reform = !!String(d.reformLabel || ""), lv = reform ? level(Number(d.dp) || 0) : null;
    if (reform && Ai.waiting && (still() || playing || mara.on)) Ai.gold(true);        // no time for its arrival
    const look = reform ? LOOK[lv.i] : lookFromPalette(d.palette);
    const name = reform ? (lv.i < 10 ? courseName(lv.i) : DAN[lv.i].toUpperCase()) : String(d.danTitle || "—").toUpperCase();
    const out = { name: Array.from(name), tier: String(d.tierName || "").toUpperCase(), look, mode: d.category, sig: reform ? "" : d.emblem || d.symbol, course: reform ? courseName(lv.i) : "", i: reform ? lv.i : -1, dp: Number(d.dp) || 0 };
    const icon = reform ? (Ai.on ? Ai.url(lv.i) : window.DanLevels.large(lv.i)) : d.emblem;                     // a tier or a stage has its own
    out.em = (icon && inSquare(await load(icon), window.Calc.shape(icon))) || letterEmblem(d.symbol, look);
    const v = parseFloat(bound("msd"));                                              // now: it may have come while the icon loaded
    out.value = v > 0 ? Math.min(99.99, v).toFixed(2) : ""; out.unit = /QSR/i.test(bound("msd-lbl")) ? "QSR" : "MSD";
    out.due = !!d.msdDue && !out.value; out.key = keyOf(out);
    if (turn !== turnData || !ready) { if (!ready) waiting = out; return; }
    show(out);
  };
  function show(out) {
    if (still()) { if (anim.on) finish(); dropNext(); C.next = out; C.w2 = makeWord(out); out.tw = tierWidth(out.tier); settle(); return; }
    result(out, performance.now());
  }
  // an MSD that the dan did not wait for (a busy PC): it appears in the place kept for it
  window.__danSkinExtras = ({ msd, pending }) => {
    const value = msd.value > 0 ? Math.min(99.99, msd.value).toFixed(2) : "", d = C.next || C.now, turn = turnData;
    if (d === IDLE || !value && pending || !d.due && d.value === value && d.unit === msd.unit) return;
    if (C.st === "calc" && performance.now() >= C.tr) {                              // it is landing
      setTimeout(() => { if (turn === turnData) window.__danSkinExtras({ msd, pending }); }, 200);
      return;
    }
    Object.assign(d, { value, unit: msd.unit, due: false }); d.key = keyOf(d);
    if (C.next) { C.y1 = rows(C.next, C.w2); return; }
    if (C.st !== "rest" || !ready) return;
    settle();
    if (!still()) for (const e of [msdEl, flow.cv]) e.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 320, easing: "ease-out" });
  };
  // overlay.js marks the wait for a result with is-computing
  let computing = false;
  const begin = () => { if (ready && computing && !still()) { turnData++; startCalc(performance.now()); } };
  new MutationObserver(() => { const on = hud.classList.contains("is-computing"); if (on === computing) return; computing = on; begin(); })
    .observe(hud, { attributes: true, attributeFilter: ["class"] });

  // ── the music ────────────────────────────────────────────────────────────
  let mapMd5 = "", hasSong = false;
  const wantsBeat = () => S.beat || (S.bg && !bare());
  const hit = (s, gap, at = performance.now()) => { swell.hit(at, s, gap); wake(); };       // gap: ms to the next one, if it is known
  // The drops: known before they come, so the page tenses first.  Everything goes
  // by the song's time; one that is found when it is already going is left out
  let softDrop = null;
  const Drop = (() => {
    const X = window.DropFx;
    let chart = null, audio = null, list = [], cur = null;
    const playing = () => !!S.drop && window.Drops.heard(beat.clock);
    const since = (o) => ((beat.songNow() - o.ms) / (beat.clock.speed || 1) + 12 - S.offset) / 1000;      // 12: it is on the screen a frame later
    const plan = () => { list = window.Drops.plan(chart, audio); };
    return {
      setChart(p) { chart = p; if (!p) audio = null; cur = null; plan(); },
      setAudio(p) { audio = p && Array.isArray(p.energy) ? { energy: p.energy, step: Number(p.step_ms) || 100 } : null; plan(); },
      get list() { return list; },
      near: () => playing() && list.some((o) => { const d = since(o); return d > -X.LEAD - 0.5 && d < 0; }),
      at() {
        if (!playing()) { cur = null; return null; }
        for (const o of list) {
          const d = since(o);
          if (d < -X.LEAD || d >= X.LAST[S.drop]) continue;
          if (cur !== o.ms && d > 0.12) continue;
          cur = o.ms; return { kind: S.drop, d };
        }
        cur = null; return null;
      },
    };
  })();
  let dropped = "";
  function dropText(drop) {                               // the text is drawn in, and jumps
    const f = drop && window.DropFx.text(drop.kind, drop.d), t = f && (f.x || Math.abs(f.scale - 1) > 0.0004) ? `translateX(${px(f.x * U)}) scale(${f.scale.toFixed(4)})` : "";
    if (t === dropped) return;
    dropped = t;
    flow.cv.style.transformOrigin = `${px(W / 2 - parseFloat(flow.cv.style.left || 0))} ${px(H / 2 - parseFloat(flow.cv.style.top || 0))}`;
    text.style.transform = flow.cv.style.transform = t; mara.follow(t);
  }
  const beat = window.BeatGrid.create({ offsetMs: () => S.offset, dataset: root.dataset, onPulse: (p) => hit(p.s, p.gap, p.at) });
  const ear = window.Kicks.create({ offsetMs: () => S.offset, onKick: (s) => { beat.heard(performance.now()); if (!beat.planned() && beat.clock.playing) hit(s); } });
  let rate = 1;
  window.__danSkinMap = (p) => { const md5 = String((p && p.md5) || ""), r = Number(p && p.mod_speed) || 1; if (r !== rate) { rate = r; mara.forget(); } if (md5 && md5 === mapMd5) return; mapMd5 = md5; hasSong = false; clearTimeout(aiTimer); Ai.map(p); beat.reset(); Drop.setChart(null); mara.setCourse(null); begin(); askSong(); };
  window.__danSkinCourse = (p) => { if (p && p.md5 && mapMd5 && p.md5 !== mapMd5) return; beat.setChart(p); Drop.setChart(p); mara.setCourse(p); };
  window.__danSkinEnvelope = (p) => { if (p && p.md5 && mapMd5 && p.md5 !== mapMd5) return; hasSong = true; beat.setEnvelope(p); Drop.setAudio(p); };
  window.__danSkinPlay = (p) => {
    if (!p) return;
    const was = playing; playing = Number(p.game_state) === 2;
    if (playing && !was) { clearTimeout(aiTimer); Ai.stop(); void aiTurn(); }       // no arrival in the middle of a play
    beat.report(p); mara.report(p); if (wantsBeat() && beat.active() || Drop.near() || mara.phase === 1) wake();
  };
  window.__danSkinCourseActive = () => mara.on;
  window.__danSkinLevels = (p) => { if (p && p.md5 === mapMd5 && Math.abs((Number(p.mod_speed) || 1) - rate) < 0.002) mara.songs(p); };
  window.__danSkinViz = (bands, active, p) => { if (!wantsBeat() || beat.planned()) { ear.clear(); return; } ear.feed(active, p); if (ear.waiting()) wake(); };
  function pulse(now) {
    if (!wantsBeat()) { swell.stop(); kick = 0; beat.forget(); return; }
    ear.step(now); beat.step(now);
    kick = swell.at(now);
  }
  const pulsing = () => wantsBeat() && (kick > 0 || beat.active() || ear.waiting());
  let drawn = "";
  function applyPulse(drop) {                             // at rest; while something melts melt.js draws it
    if (C.st === "calc" || Pic.moving) { drawn = ""; return; }
    const e = S.beat ? kick : 0, g = S.bg && !bare() ? kick * Math.min(1.4, S.power) : 0, l = drop ? window.DropFx.lead(drop.d) : 0, key = `${Math.round(e * 125)}|${Math.round(g * 125)}|${Math.round(l * 100)}`;
    if (key === drawn) return;                            // the tail of a pulse moves less than anyone sees
    drawn = key;
    emb.style.transform = e || l ? `scale(${((1 + 0.105 * e) * (1 - 0.12 * l)).toFixed(4)})` : ""; emb.style.opacity = (S.opacity + (1 - S.opacity) * 0.8 * e).toFixed(3);
    halo.style.opacity = e ? (0.42 * e).toFixed(3) : 0;
    art.style.transform = g ? `scale(${(1 + 0.05 * g).toFixed(4)})` : ""; shade.style.opacity = g ? (1 - 0.5 * g).toFixed(3) : "";
  }
  // Python works the song out only for a page that asks.  With the chart's own
  // beats this needs just how loud the song is, once; without them, its spectrum
  function askSong() {
    if (!(wantsBeat() || S.drop) || still() || (beat.planned() && hasSong)) return;
    void apiCall("want_spectrum");
  }
  setInterval(askSong, 3000);

  // ── settings, size, start ────────────────────────────────────────────────
  let ready = false, waiting = null, lookNow = "";
  function relay(force) {
    readSettings();
    const key = [W, H, D, S.logo, S.msd, S.dan, S.tier, S.blur, S.bright, S.opacity, S.marathon, bare()].join();
    hud.classList.toggle("beat", S.beat); hud.classList.toggle("beat-bg", S.bg); hud.classList.toggle("bare", bare());
    if (!ready || (!force && key === lookNow)) { applyPulse(); return; }
    lookNow = key;
    finish(); measure(); layText(); bake(); bakeShade(); shownEmblem = null; settle();
    if (melt) melt.resize();
    mara.layout();
    drawn = ""; applyPulse();
  }
  window.__danSkinVizRefresh = () => { relay(false); if (ready) runs(); if (wantsBeat() || S.drop) { askSong(); wake(); } };
  let sizing = 0;
  function sized() {
    sizing = 0;
    if (hud.clientWidth === W && hud.clientHeight === H && Math.min(3, window.devicePixelRatio || 1) === D) return;
    W = hud.clientWidth; relay(true);
  }
  new ResizeObserver(() => { if (!sizing) sizing = requestAnimationFrame(sized); }).observe(hud);
  document.addEventListener("visibilitychange", () => { if (document.hidden) finish(); else wake(); });

  (async () => {
    hud.insertAdjacentHTML("beforeend", '<svg width="0" height="0" style="position:absolute" aria-hidden="true">' +
      [1, 2, 3].map((i) => `<filter id="jt-v${i}" x="-10%" width="120%" y="-5%" height="110%"><feGaussianBlur id="jt-b${i}" stdDeviation="0"/></filter>`).join("") + "</svg>");
    readSettings();
    const font = document.fonts.load("900 40px Archivo", "ZETA 0123").catch(() => 0);
    const [logo] = await Promise.all([load("../images/logo.svg"), Promise.race([font, new Promise((r) => setTimeout(r, 1200))])]);
    if (logo) { const c = document.createElement("canvas"); c.width = c.height = 640; c.getContext("2d").drawImage(logo, 40, 40, 560, 560); IDLE.em = c; }
    W = 0; measure(); layText(); bake(); bakeShade(); settle(); ready = true;
    melt = window.Melt.create(view);
    hud.classList.toggle("lite", melt.kind !== "gpu");
    font.then(() => { if (ready) relay(true); });          // it came late: the letters are measured again
    load("../images/ghosts.webp").then((im) => { view.sheet = im; melt.sheet(); });
    if (waiting) { const w = waiting; waiting = null; show(w); } else { computing = hud.classList.contains("is-computing"); begin(); }
    window.__josh = { mara, C, Pic, S, view, get melt() { return melt; }, hit, beat, Drop };
  })();
})();
