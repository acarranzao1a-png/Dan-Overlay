/* Kaleido (ui-16): the dan in the middle of a kaleidoscope made of the map's picture, on a tall card.
 *
 * Who does what: kaleido.js draws the card from a state;  play.js follows a play and its stages;  this puts the
 * two together with what overlay.js tells, and says when there is something to draw.
 *
 * Data, all from overlay.js:
 *   __danSkinMap(p)          a map was selected: its name, at once
 *   __danSkinBackground(url) its picture
 *   __danSkinData(d)         its dan
 *   __danSkinCourse / Envelope / Play / Viz / Levels   the song, for the pulses, the drops and the play
 *   __danSkinResult(r)       the results screen
 *
 * It fits in a window of any size.  L goes through its formats: only the picture, with the dan, complete (with the
 * map's name) and only words.  In "Text only" (OBS, tosu) there is no picture behind.
 */
(() => {
  "use strict";
  const root = document.documentElement, $ = (id) => document.getElementById(id), hud = $("hud-16");
  if (!hud) return;
  const K = window.Kaleido, L = window.DanLevels, Ai = window.AiDan, { W, PAD, CX, CY, E, FORMS, TIERS, stopsOf } = K;
  const cv = $("kl-card"), g = cv.getContext("2d", { willReadFrequently: true }), emb = $("kl-emb");       // (its mirrors are made by the processor)
  const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v);
  const outBack = (t) => (t <= 0 ? 0 : t >= 1 ? 1 : 1 + 3.1 * (t - 1) ** 3 + 2.1 * (t - 1) ** 2);
  const still = () => root.classList.contains("reduce-motion") || document.hidden || root.classList.contains("dan-away");
  const bare = () => root.classList.contains("compat-transparent");            // "Text only"
  const api = async (name, ...args) => {
    try {
      const fn = typeof _waitForPywebviewMethod === "function" ? await _waitForPywebviewMethod(name, 3000) : null;
      return fn ? await fn(...args) : null;
    } catch (_) { return null; }
  };

  // ── settings ─────────────────────────────────────────────────────────────
  const S = { form: "dan", frame: true, beat: true, bg: true, power: 1, offset: 0, drop: true, live: true, light: 1 };
  function readSettings() {
    const o = typeof _settings === "object" ? _settings : {}, d = root.dataset;
    S.form = FORMS[o.kForm] ? o.kForm : "dan"; S.frame = o.kFrame !== false; S.light = clamp((Number(o.kBright ?? 100)) / 100);
    S.beat = d.pulseBeat !== "off"; S.bg = d.pulseBg !== "off"; S.power = clamp(Number(d.pulseBgPower ?? 50) / 50, 0, 2); S.offset = Number(d.pulseOffset) || 0;
    S.drop = d.dropFx !== "off"; S.live = d.livePerf !== "off";
  }

  // ── the colours of a dan ─────────────────────────────────────────────────
  const BRAND = { a: "#ff6a3d", stops: "#19bdf0, #6a4ff0 30%, #ff2468 58%, #ff6a3d 78%, #ffbe78" };
  const toRgb = (c) => { const m = String(c).match(/(\d+)\D+(\d+)\D+(\d+)/); return m ? [+m[1], +m[2], +m[3]] : null; };
  const hex = (c) => "#" + c.map((v) => Math.round(v).toString(16).padStart(2, "0")).join(""), mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
  const lum = ([r, q, b]) => (0.2126 * r + 0.7152 * q + 0.0722 * b) / 255, sat = (c) => { const x = Math.max(...c); return x ? (x - Math.min(...c)) / x : 0; };
  function lookOf(pal) {                                      // of another scale, from the page's palette
    const cols = (pal || []).map(toRgb).filter(Boolean);
    if (!cols.length) return BRAND;
    let a = cols[0];
    for (const c of cols) if (sat(c) * 0.7 + lum(c) * 0.5 > sat(a) * 0.7 + lum(a) * 0.5) a = c;
    while (lum(a) < 0.42) a = mix(a, [255, 255, 255], 0.18);
    if (cols.length === 1) cols.push(mix(cols[0], [255, 255, 255], 0.45));
    return { a: hex(a), stops: cols.map((c, i) => `${hex(c)} ${Math.round((i / (cols.length - 1)) * 100)}%`).join(", ") };
  }

  // ── pictures ─────────────────────────────────────────────────────────────
  const images = new Map();
  function load(url) {
    if (!images.has(url)) {
      images.set(url, new Promise((ok) => {
        const im = new Image();
        if (/^https?:/.test(url)) im.crossOrigin = "anonymous";
        im.onload = () => (im.decode ? im.decode().then(() => ok(im), () => ok(im)) : ok(im));
        im.onerror = () => { images.delete(url); ok(null); };
        im.src = url;
      }));
      if (images.size > 40) images.delete(images.keys().next().value);
    }
    return images.get(url);
  }
  // letters, for a scale without icons (Shoegazer)
  function letters(txt, look) {
    const c = document.createElement("canvas"), n = 320, t = String(txt || "?").trim() || "?"; c.width = c.height = n;
    const q = c.getContext("2d"), face = "900 {}px Archivo, 'Arial Black', 'Segoe UI', sans-serif"; q.font = face.replace("{}", "200");
    const size = Math.min(230, (200 * 290) / Math.max(1, q.measureText(t).width)); q.font = face.replace("{}", String(Math.round(size))); q.textAlign = "center"; q.textBaseline = "alphabetic";
    const m = q.measureText(t), y = n / 2 + (m.actualBoundingBoxAscent - m.actualBoundingBoxDescent) / 2, f = q.createLinearGradient(n / 2 - m.width / 2, 0, n / 2 + m.width / 2, n);
    for (const [o, col] of stopsOf(look.stops)) f.addColorStop(clamp(o), col);
    q.lineJoin = "round"; q.lineWidth = size * 0.12; q.strokeStyle = "#07060d"; q.strokeText(t, n / 2, y); q.fillStyle = f; q.fillText(t, n / 2, y);
    return Object.assign(c, { src: `text:${t}|${look.stops}`, naturalWidth: n, naturalHeight: n });
  }
  // a map without a picture gets one made of its dan: its colours, and its icon
  function ownPicture(m) {
    const c = document.createElement("canvas"), q = c.getContext("2d"); c.width = 480; c.height = 480;
    q.fillStyle = "#0b0d18"; q.fillRect(0, 0, 480, 480);
    const col = m.grad.map((x) => x[1]);
    for (const [x, y, r, i] of [[90, 70, 260, 0], [400, 150, 240, 0.5], [120, 400, 250, 0.75], [390, 420, 230, 1]]) { const f = q.createRadialGradient(x, y, 0, x, y, r), k = col[Math.round(i * (col.length - 1))]; f.addColorStop(0, k); f.addColorStop(1, `${k}00`); q.globalAlpha = 0.62; q.fillStyle = f; q.fillRect(0, 0, 480, 480); }
    q.globalAlpha = 0.34; if (m.emI) for (const [x, y, s, a] of [[330, 60, 150, 0.5], [40, 210, 130, -0.4], [250, 330, 190, 0.2], [120, 20, 90, 0.9]]) { q.save(); q.translate(x + s / 2, y + s / 2); q.rotate(a); q.drawImage(m.emI, -s / 2, -s / 2, s, s); q.restore(); }
    return c;
  }

  // ── what is shown ────────────────────────────────────────────────────────
  // a map: { md5, name, sub, grad, col, emI, key: its signs, mark, msd, foot, title, chart, big, dp, reform }
  const map = (o) => ({ md5: "", name: "—", sub: "", grad: stopsOf(BRAND.stops), col: BRAND.a, emI: null, key: "", kinds: [], msd: ["--.--", "MSD"], k7: false, type: "", foot: "", title: "", chart: "", big: 0, dp: 0, reform: false, ...o });
  const C = { map: map({ name: "DanOverlay", sub: "ready", title: "Waiting for a map" }), was: null, from: null, n: 1, left: 0, turn: 0, known: 1 };       // left: when the last open one was; known: when the dan came, 0: not yet
  const Pic = { now: null, was: null, at: -1e9, url: "", asked: 0, own: true };
  let ready = false, z = 1, D = 1, result = null, cutAt = -1e9, playAt = 0, wasRest = false, shownK = -1, accShown = 0, runAt = 0, runs = false, sig = "", drawn = 0, lastPlay = null;

  const wrap = (im) => ({ im, light: S.light });
  function setPicture(im) {
    Pic.own = !im;
    const next = wrap(im || ownPicture(C.map));
    if (Pic.now && !still()) { Pic.was = Pic.now; Pic.at = performance.now(); } else { Pic.was = null; Pic.at = -1e9; }
    Pic.now = next; dirty();
  }
  function dirty() { sig = ""; wake(); }

  // the card is left: it folds.  While maps go by it stays folded, and turns with each one
  function leave(next) {
    const t = performance.now(), open = C.known && (!C.was || t - Math.max(C.known, C.left + 250) > 240);
    if (still()) { C.map = next; C.was = C.from = null; C.known = 0; return; }
    if (open || !C.was) Object.assign(C, { was: C.map, from: C.map, n: 1, left: t, turn: t }); else Object.assign(C, { from: C.map, n: C.n + 1, turn: t });
    C.map = next; C.known = 0;
  }
  const blank = (o) => map({ ...o, grad: C.map.grad, col: C.map.col });
  function rounded() {                                        // the same map comes back from a result
    const m = C.map; leave({ ...m }); C.known = performance.now(); dirty();
  }

  // ── a map is selected ────────────────────────────────────────────────────
  const bound = (k) => { const e = document.querySelector(`.js-offscreen [data-bind="${k}"]`); return e ? e.textContent.trim() : ""; };
  let mapMd5 = "", rate = 1, etterna = false, hasSong = false, answered = 0;
  function footOf(m) {                                        // what kind of chart it is, its stars and its BPM
    const sr = m.k7 ? 0 : parseFloat(bound("sr")), bpm = bound("bpm").replace(/\s*bpm/i, ""), out = m.type ? [m.type] : [];
    if (sr > 0) out.push(`${sr.toFixed(2)}★`);
    if (/\d/.test(bpm)) out.push(`${bpm} BPM`);
    return out.join("  ·  ");
  }
  function numbers(m) {
    // there is no MSD for 7K: its stars are the large number
    const v = parseFloat(bound(m.k7 ? "sr" : "msd")), unit = m.k7 ? "SR" : /QSR/i.test(bound("msd-lbl")) ? "QSR" : "MSD", foot = footOf(m), text = v > 0 ? Math.min(99.99, v).toFixed(2) : "--.--";
    if (m.msd[0] === text && m.msd[1] === unit && m.foot === foot) return;
    m.msd = [text, unit]; m.foot = foot; dirty();
  }
  const names = (p) => { let v = String(p.version || p.diff_name || "").trim(); if (/^\[.*\]$/.test(v)) v = v.slice(1, -1).trim(); return { title: String(p.title || p.artist || "").trim(), chart: v }; };
  // the letters of a title in Japanese come in files of their own, when they are asked for
  function askLetters(m) { void document.fonts.load(`900 14px ${K.SMALL}`, `${m.title}${m.chart}`).then((f) => { if (f.length && m === C.map && /[^\u0000-\u024f]/.test(m.title + m.chart)) { K.forget(); runs = K.runs(m); dirty(); } }).catch(() => 0); }

  window.__danSkinMap = (p) => {
    const md5 = String((p && p.md5) || ""), r = Number(p && p.mod_speed) || 1, said = names(p || {});
    const other = md5 !== mapMd5 || !md5, faster = r !== rate;
    rate = r;
    if (!other && !faster) return;                            // the same one, told again
    etterna = !!p && p.game === "etterna"; askHits();
    if (other) {
      mapMd5 = md5; hasSong = false; Ai.map(p); beat.reset(); Drop.setChart(null); play.setCourse(null); result = null; ear.clear(); pulse.at = -1e9;
      leave(blank({ md5, ...said })); askLetters(C.map); Pic.next = "";
      void smallPicture(C.map);
    } else leave(blank({ md5, ...said }));                    // another rate of it
    runs = K.runs(C.map); askSong(); dirty();
  };
  // Going through the song list the page gets a map's picture when the player stops.  This card only needs a small
  // one, and lives of them: it asks for each, one at a time
  let asking = false;
  async function smallPicture(m) {
    if (asking || still()) return;
    asking = true;
    const url = await api("get_map_picture", 480, 270); asking = false;
    if (m !== C.map) { void smallPicture(C.map); return; }
    if (url && Pic.next !== m.md5) { const im = await load(url); images.delete(url); if (im && m === C.map && Pic.next !== m.md5) { Pic.next = m.md5; setPicture(im); } }
  }
  window.__danSkinBackground = async (url) => {
    url = url || ""; Pic.url = url;
    const turn = ++Pic.asked, m = C.map, small = url && Pic.next === m.md5;
    // this one is larger (960 x 540): it takes the place of the small one without a sign
    const im = url ? await load(url) : null; if (url) images.delete(url);
    if (turn !== Pic.asked) return;
    if (small && im) { if (Math.max(FORMS[S.form].h * z * D, W * z * D) > 270) { Pic.now = wrap(im); dirty(); } return; }
    Pic.next = m.md5; setPicture(im);
  };

  // ── its dan ──────────────────────────────────────────────────────────────
  const QUINT = ["", "Low", "Mid-Low", "Mid", "Mid-High", "High"], MARKS = [[], ["minus", "minus"], ["minus"], [], ["plus"], ["plus", "plus"]];
  // a level of Reform, as it is drawn
  async function reform(dp, q) {
    const lv = L.level(dp), i = lv.i, url = Ai.on ? Ai.url(i) : L.image(i), k = q ?? lv.q + 1;
    return { name: i < 10 ? L.courseName(i) : L.DAN[i], short: L.DAN[i], sub: QUINT[k], kinds: MARKS[k], mark: k - 3, grad: stopsOf(L.LOOK[i].stops), col: L.LOOK[i].a, emI: await load(url), key: window.DanSigns.key(url), key5: lv.key };
  }
  const TALL = { "ln-11": 1.24, "ln-12": 1.24, "ln-16": 1.12 };                 // the LN names of two and three characters stand here
  async function other(d) {
    const look = lookOf(d.palette), k = clamp(Number(d.tierCount) || 0, 0, 5), id = (/([^/]+)\.webp$/.exec(d.emblem || "") || [])[1], tall = TALL[id];
    const im = d.emblem ? await load(tall ? `../images/ln/standing/${id}.webp` : d.emblem) : null;
    return { name: String(d.danTitle || "—"), sub: String(d.tierName || QUINT[k]), kinds: MARKS[k], grad: stopsOf(look.stops), col: look.a, emI: im || letters(d.symbol, look), key: im ? window.DanSigns.key(d.emblem) : "", big: tall ? E * tall : 0 };
  }
  window.__danSkinData = async (d) => {
    if (!d) return;
    const m = C.map, turn = ++answered, own = !!String(d.reformLabel || "");
    if (own && Ai.waiting) Ai.gold(true);
    const look = own ? await reform(Number(d.dp) || 0, clamp(Number(d.tierCount) || 3, 1, 5)) : await other(d);
    if (turn !== answered || m !== C.map) return;
    const same = C.known && m.name === look.name && m.sub === look.sub && m.reform === own;
    // the scale or the engine was changed on a map that is open: it folds as for another one
    let to = m;
    if (C.known && !same && ready && !still()) { leave(blank({ ...m })); to = C.map; }
    Object.assign(to, look, { dp: Number(d.dp) || 0, reform: own, k7: /7K/.test(String(d.category || "")), type: String(d.chartType || "") }); numbers(to);
    if (!C.known) C.known = performance.now();
    if (Pic.own && ready) { Pic.now = wrap(ownPicture(to)); Pic.was = null; }
    dress(); place(); dirty();
  };
  // the difficulty and the stars may come after the dan
  new MutationObserver(() => { if (C.known) numbers(C.map); }).observe(document.querySelector(".js-offscreen"), { childList: true, characterData: true, subtree: true });
  // overlay.js marks the wait for a result with is-computing
  let computing = false;
  new MutationObserver(() => {
    const on = hud.classList.contains("is-computing"); if (on === computing) return; computing = on;
    if (on && C.known && ready && performance.now() - C.turn > 60) { leave({ ...C.map }); answered++; dirty(); }        // the same map, worked out again
    if (!on) { const turn = answered; setTimeout(() => { if (!hud.classList.contains("is-computing") && !C.known && turn === answered) none(); }, 1500); }
  }).observe(hud, { attributes: true, attributeFilter: ["class"] });
  function none() { Object.assign(C.map, { name: "no dan", sub: "", kinds: [], key: "", emI: logo }); C.known = performance.now(); dress(); place(); dirty(); }

  // ── the signs of the dan, over the card (../signs) ───────────────────────
  // They move by themselves, and at rest nothing else does: so they are not a part of the drawing
  let dressed = "";
  const shownMap = () => (result && result.lv && performance.now() - result.at > 160 ? result.lv : C.map);
  function dress() {
    const m = shownMap(), id = `${m.key}|${m.kinds}|${m.name}|${Ai.on}`;
    if (id === dressed) return;
    dressed = id;
    const src = m.emI && !m.emI.src.startsWith("text:") ? m.emI.src : "";
    if (m.key) { emb.innerHTML = `<img src="${src}" alt="" hidden>${window.DanSigns.html(m.kinds)}`; window.DanSigns.start(emb, m.key); }
    else emb.innerHTML = m.kinds.length ? `<span class="kl-plain${Ai.on ? " gold" : ""}">${m.kinds.map((k) => `<i class="${k}"></i>`).join("")}</span>` : "";
    emb.classList.toggle("tall", !!m.big);
    emb.style.setProperty("--c1", m.grad[0][1]); emb.style.setProperty("--c2", m.grad[m.grad.length - 1][1]);
    marks = [...emb.querySelectorAll("i")];
  }
  let marks = [], posed = "";
  function pose(now) {                                        // they go with the letter
    const s = FORMS[S.form].only || now.show < 0 ? 0 : now.size, key = `${s.toFixed(3)}|${now.x.toFixed(1)}|${now.y.toFixed(1)}|${now.show > 420 ? "" : Math.round(now.show)}`;
    if (key === posed) return;
    posed = key;
    emb.style.visibility = s ? "" : "hidden";
    emb.style.transform = `translate(${(now.x * z).toFixed(2)}px, ${(now.y * z).toFixed(2)}px) scale(${s.toFixed(4)})`;
    marks.forEach((e, i) => { const p = now.show > 420 ? 1 : outBack(clamp((now.show - i * 80) / 280)); e.style.transform = p === 1 ? "" : `scale(${p.toFixed(3)})`; });
  }

  // ── size ─────────────────────────────────────────────────────────────────
  function place() {
    const w = hud.clientWidth, h = hud.clientHeight, F = FORMS[S.form]; if (!w || !h) return;
    D = Math.min(3, window.devicePixelRatio || 1); z = Math.max(0.2, Math.min(w / (W + PAD * 2), h / (F.h + PAD * 2)));
    const cw = Math.round((W + PAD * 2) * z * D), ch = Math.round((F.h + PAD * 2) * z * D), left = Math.round((w - cw / D) / 2), top = Math.round((h - ch / D) / 2);
    if (cv.width !== cw || cv.height !== ch) { cv.width = cw; cv.height = ch; K.forget(); for (const p of [Pic.now, Pic.was]) if (p) p.covers = null; }
    Object.assign(cv.style, { width: `${cw / D}px`, height: `${ch / D}px`, left: `${left}px`, top: `${top}px` });
    const e = (shownMap().big || E) * z, x = left + (PAD + CX) * z - e / 2, y = top + (PAD + CY) * z - e / 2;
    Object.assign(emb.style, { left: `${x}px`, top: `${y}px`, width: `${e}px`, height: `${e}px` });
    for (const k of ["--e", "--iw", "--ih"]) emb.style.setProperty(k, `${e}px`);
    sig = ""; posed = "";
  }

  // ── the music ────────────────────────────────────────────────────────────
  const swell = window.BeatGrid.swell(), pulse = { at: -1e9, s: 0 };
  const hit = (s, gap, at = performance.now()) => { swell.hit(at, s, gap); pulse.at = at; pulse.s = s; wake(); };
  const wantsBeat = () => S.beat || S.bg;
  const beat = window.BeatGrid.create({ offsetMs: () => S.offset, dataset: root.dataset, onPulse: (p) => hit(p.s, p.gap, p.at) });
  const ear = window.Kicks.create({ offsetMs: () => S.offset, onKick: (s) => { beat.heard(performance.now()); if (!beat.planned() && beat.clock.playing) hit(s); } });
  // the drops are known before they come: the card tenses first (drops.js finds them)
  const Drop = (() => {
    let chart = null, audio = null, list = [], cur = null;
    const plan = () => { list = window.Drops.plan(chart, audio); };
    const beatAt = (ms) => { let len = 500; for (const [t, l] of (chart && chart.timing) || []) if (+t <= ms + 5 && +l > 0) len = +l; return len; };
    // four beats of it, or the two or eight that last about as much
    const step = (o) => { let l = beatAt(o.ms) / (beat.clock.speed || 1); if (!(l > 0)) return 400; while (l < 290) l *= 2; while (l > 600) l /= 2; return l; };
    const gone = (o) => (beat.songNow() - o.ms) / (beat.clock.speed || 1) + 12 - S.offset;          // 12: it is on the screen a frame later
    const on = () => S.drop && window.Drops.heard(beat.clock);
    return {
      setChart(p) { chart = p; if (!p) audio = null; cur = null; plan(); },
      setAudio(p) { audio = p && Array.isArray(p.energy) ? { energy: p.energy, step: Number(p.step_ms) || 100 } : null; plan(); },
      waiting: () => on() && list.some((o) => { const d = gone(o); return d > -6000 && d < 0; }),
      at() {
        if (!on()) { cur = null; return null; }
        for (const o of list) {
          const q = step(o), d = gone(o);
          if (d < -4 * q || d > 30 * q) continue;
          if (cur !== o.ms && d > -3.4 * q && d < 900) continue;                     // too late for its tension: it is left out
          cur = o.ms; return { gone: d, q };
        }
        cur = null; return null;
      },
    };
  })();
  function askSong() { if (!(wantsBeat() || S.drop) || still() || (beat.planned() && hasSong)) return; void api("want_spectrum"); }
  setInterval(askSong, 3000);
  const mine = (p) => !(p && p.md5 && mapMd5 && p.md5 !== mapMd5);
  window.__danSkinEnvelope = (p) => { if (!mine(p)) return; hasSong = true; beat.setEnvelope(p); Drop.setAudio(p); };
  window.__danSkinViz = (bands, active, p) => { if (!wantsBeat() || beat.planned()) { ear.clear(); return; } ear.feed(active, p); if (ear.waiting()) wake(); };

  // ── a play ───────────────────────────────────────────────────────────────
  const play = window.KaleidoPlay.create({ dan: () => C.map, map: () => ({ md5: mapMd5, rate }), songNow: () => beat.songNow(), ask: (part) => void api("want_levels", part) });
  let asksHits = false;
  function askHits() { if (!etterna || (!S.live && !asksHits)) return; asksHits = S.live; void api("want_hits", asksHits); }
  window.__danSkinCourse = (p) => { if (!p || !mine(p)) return; beat.setChart(p); Drop.setChart(p); play.setCourse(p); dirty(); };
  window.__danSkinLevels = (p) => { play.levels(p); dirty(); };
  window.__danSkinCourseActive = () => play.on && !play.single();
  let left = 0;
  window.__danSkinPlay = (p) => {
    if (!p) return;
    const was = play.on, state = Number(p.game_state) || 0;
    beat.report(p); play.report(p);
    if (state === 2) { left = 0; if (result && !result.course) hide(false); else if (result && play.P && play.P.N < 3) hide(false); } else if (state !== 7) { if (result && !left) { left = 1; hideIn(Math.max(600, result.at + 5000 - performance.now())); } }
    if (play.on && !was) { playAt = performance.now(); shownK = -1; wasRest = false; cutAt = -1e9; accShown = 0; }
    if (result && state === 7 && p.results_ready !== false) correct(p);
    course(); wake();
  };
  const levels = new Map();                                   // the levels a play goes through, as they are drawn
  function drawn5(lv) { const k = `${lv.key}|${Ai.on}|${L.isRed(lv.i)}`; if (!levels.has(k)) { levels.set(k, null); void reform(lv.dp).then((x) => { levels.set(k, { ...x, name: x.short }); dirty(); }); if (levels.size > 30) levels.delete(levels.keys().next().value); } return levels.get(k); }
  function playState(t) {
    if (!S.live && !S.frame) return null;
    const p = play.on ? play.now() : null; if (!p) return null;
    const out = { age: t - playAt, at: p.at, pauses: p.pauses, paused: p.paused, stages: p.stages, cut: t - cutAt };
    if (p.done) out.done = p.done.map((d) => (d && d.lv ? { lv: drawn5(d.lv) || C.map } : null));
    // before its first note it is the map;  between two stages, what the play is worth so far
    if (!S.live || (p.n === 0 && !p.rest && !(p.of && p.k > 0))) return { ...out, waits: true, acc: 0, sub: "" };
    if (p.n === 0 && !p.rest) { if (wasRest) { wasRest = false; cutAt = t; out.cut = 0; } return { ...out, acc: play.two(play.seen(play.total())), sub: `stage ${p.k + 1}/${p.of}`, lv: null }; }
    // a stage is over: how it went, for a moment;  then the card folds and the next one opens
    if (wasRest && !p.rest) { cutAt = t; out.cut = 0; } wasRest = !!p.rest;
    const a = p.rest || p;
    if (shownK !== (p.rest ? p.rest.k : p.k) || Math.abs(a.acc - accShown) > 20) { shownK = p.rest ? p.rest.k : p.k; accShown = a.acc; }
    accShown = Math.abs(a.acc - accShown) < 0.004 ? a.acc : accShown + (a.acc - accShown) * 0.18; out.moving = accShown !== a.acc;
    out.acc = accShown;
    const lv = p.rest ? p.rest.lv : p.lv; out.lv = lv ? drawn5(lv) : null; out.diff = p.rest && lv ? lv.dp - (play.ownDan(p.rest.k) || C.map.dp) : p.diff;
    if (p.rest) { const T = tierOf(p.rest.a); out.sub = T.word; out.subFill = T.grad[1][1]; } else if (p.et) out.sub = `${p.et.grade || "D"}${p.et.judge ? ` · judge ${p.et.judge}` : ""}`; else if (p.of) out.sub = `stage ${p.k + 1}/${p.of}`;
    if (p.low) out.foot = "UNDER 90%"; else if (!C.map.reform && !p.et) out.foot = missing(p);
    return out;
  }
  // what the dan courses call it, and what is missing for the next one
  const WORDS = ["pass", "clear", "over", "hard", "perfect"], tierOf = (a) => TIERS[WORDS[L.tierAt(L.goesBy(a))]];
  function missing(p) { const a = play.total(), v = L.goesBy(a), i = L.steps().findIndex((x) => v < x); return i < 0 ? "" : `${Math.max(0.01, L.steps()[i] - v).toFixed(2)} TO ${["CLEAR", "OVER", "HARD", "PERFECT"][i]}`; }

  // ── results ──────────────────────────────────────────────────────────────
  let ends = 0;
  // the border keeps what the play left on it; a score that is only opened has none
  function trail() { const p = play.P && play.now(); return p && p.at > 0.05 ? { pauses: p.pauses, stages: p.stages, done: null } : null; }
  const perf = () => root.dataset.resultPerf !== "off", fx = () => root.dataset.resultFx !== "off";
  const GRADES = { AAAAA: 12, AAAA: 8, AAA: 6, AA: 4, A: 3 };
  function show(r) {                                          // r: { acc, tier, lv: a level or null, pauses, foot, note, rows, raw, course }
    clearTimeout(ends); left = 0;
    const same = result && result.lv && r.lv && result.level && result.level.key === r.lv.key ? result.lv : null;       // told again
    result = { ...r, at: still() ? -1e9 : performance.now(), level: r.lv, lv: same, before: lastPlay, play: r.frame || trail() };
    if (r.lv) void reform(r.lv.dp).then((x) => { if (result && result.level === r.lv) { result.lv = { ...x, name: x.short }; setTimeout(() => { dress(); place(); dirty(); }, 180); dirty(); } });
    dirty();
  }
  function hide(round = true) { clearTimeout(ends); if (!result) return; result = null; dressed = ""; if (round && !still()) rounded(); dress(); place(); dirty(); }
  const hideIn = (ms) => { clearTimeout(ends); ends = setTimeout(hide, ms); };
  const worth = (r) => r.even || (r.grade ? 0 : r.acc), stable = () => root.dataset.accFrom === "stable";
  function dressResult(r) {
    const a = { v1: worth(r), v2: r.v2 }, on = stable() && !r.grade && r.even ? r.even : r.acc, m = C.map;
    const tier = r.failed ? TIERS.fail : r.grade ? { word: r.grade.text.toUpperCase(), n: GRADES[r.grade.text.replace(/[.:!]/g, "")] || 0, grad: stopsOf(`${r.grade.color}, #ffffff`) } : tierOf(a);
    const known = r.dan === "ready", lv = perf() && known && m.reform && m.dp > 0 && !r.failed && a.v1 >= 90 ? L.playedAt(m.dp, a.v1) : null;
    return { acc: on, tier, lv, pauses: Number(r.pauses) || 0, foot: r.grade && r.grade.judge ? `JUDGE ${r.grade.judge}` : !r.grade && !r.failed && r.even ? L.why(a, Number(on.toFixed(2))) : "", note: perf() && r.dan === "waiting" ? "calculating dan" : "", raw: r };
  }
  window.__danSkinResult = (r) => { if (!fx() || !r || (play.P && !play.single())) return; show(dressResult(r)); };
  window.__danSkinResultDan = (r) => { if (!result || result.course) return; const at = result.at; show(dressResult({ ...result.raw, dan: r.dan, mod: r.mod })); result.at = Math.min(at, performance.now() - 200); };
  window.__danSkinRegrade = (r) => { if (!result || !result.raw || !result.raw.grade || result.raw.failed) return false; const at = result.at; show(dressResult({ ...result.raw, ...r })); result.at = at; return true; };
  function correct(p) {                                       // the results screen corrected the accuracy
    const r = result.raw, v = Number(p.results_accuracy) || 0, acc = v <= 1 ? v * 100 : Math.min(100, v); if (!r || result.course) return;
    if (r.id && p.result_id && p.result_id !== r.id) { hide(); return; }                      // another score was opened: it brings its own
    if (p.result_id) r.id = p.result_id;
    if (!(acc > 0) || r.failed || r.grade) return;
    const even = Number(p.osu_accuracy) || 0; if (Math.abs(acc - r.acc) < 0.005 && !(even > 0 && Math.abs(even - (r.even || 0)) >= 0.005)) return;
    const at = result.at; Object.assign(r, { acc, even: even > 0 ? even : r.even, v2: Number(p.v2_accuracy) || r.v2 }); show(dressResult(r)); result.at = at;
  }
  // a marathon ended: the total, and each of its stages
  function course() {
    const P = play.P; if (!P || play.single() || !P.endAt || P.told || !fx() || performance.now() - P.endAt < 900) { if (P && P.endAt && !P.told) setTimeout(course, 300); return; }
    P.told = true;
    const o = play.total(), st = P.st, tier = tierOf(o), end = play.now();
    show({ course: true, acc: play.two(play.seen(o)), tier: tier === TIERS.pass ? { ...tier, word: "NO CLEAR" } : tier, lv: perf() && C.map.reform ? play.level(o) : null, pauses: P.pauses.length, foot: "", note: "",
      rows: st.map((s, i) => { const lv = s.unknown || !C.map.reform ? null : play.level(s, i); return { acc: s.unknown ? null : play.two(play.seen(s)), tier: s.unknown ? TIERS.pass : tierOf(s), get lv() { return lv ? drawn5(lv) : null; } }; }),
      frame: end && { pauses: end.pauses, stages: end.stages, get done() { return end.done && end.done.map((d) => (d && d.lv ? { lv: drawn5(d.lv) || C.map } : null)); } } });
  }

  // ── one loop for everything that moves; it stops when nothing does ───────
  const anim = window.BeatGrid.loop(frame);
  let logo = null, shine = 0;
  function frame(t) {
    if (!ready) return false;
    const quiet = still();
    if (!quiet) { ear.step(t); if (wantsBeat()) beat.step(t); else beat.forget(); }
    const k = quiet ? 0 : swell.at(t), drop = quiet ? null : Drop.at(), since = quiet ? 1e9 : t - pulse.at;
    const p = result ? null : playState(t), r = result, moving = C.was && !quiet, opened = C.known ? t - C.known : -1, settled = !moving || (C.known && t - Math.max(C.known, C.left + 250) > 1000);
    if (!runAt || !settled) runAt = t;
    if (!r) lastPlay = p && !p.waits ? p : null;
    const s = {
      form: S.form, scale: z * D, bg: !bare(), frame: S.frame, power: S.bg ? S.power : 0, t, map: C.map, run: quiet ? 0 : Math.max(0, t - runAt),
      pic: { now: Pic.now, was: quiet ? null : Pic.was, since: t - Pic.at }, beat: { k: S.beat ? k : 0, age: S.bg ? since : 1e9, power: pulse.s }, drop,
      play: p && !p.waits ? p : null, border: p, result: r && { ...r, age: quiet ? 1e6 : t - r.at },
    };
    if (moving) Object.assign(s, { was: C.was, from: C.from, n: C.n, age: t - C.left, turn: t - C.turn, born: opened });
    // what moves by itself;  the rest is drawn when it has changed
    const busy = moving && !settled || (drop && drop.gone < 700) || (r && !quiet && t - r.at < 5400) || (p && p.cut < 900) || (p && p.age < 700) || (p && p.paused && !quiet) || t - Pic.at < 200;
    const glint = !quiet && t % 7800 < 940, slides = runs && S.form === "full" && !quiet;
    const key = `${S.form}|${Math.round(k * 125)}|${since < 700 && drop ? Math.round(since / 16) : ""}|${p ? `${Math.round(p.at * 2600)}|${p.acc.toFixed(2)}|${p.sub}|${p.lv ? p.lv.key5 : ""}|${(p.diff || 0).toFixed(1)}|${p.pauses.length}` : ""}|${C.map.name}|${C.map.sub}|${r ? 1 : 0}|${quiet}|${z}|${bare()}|${S.frame}`;
    if (busy || glint || slides || key !== sig) {
      sig = busy ? "" : key; drawn++;
      const now = K.draw(g, s);
      dress(); pose(now);
    }
    if (settled && C.was && C.known && t - C.known > 1500) { C.was = C.from = null; }
    if (Pic.was && t - Pic.at > 400) Pic.was = null;
    clearTimeout(shine); if (!quiet) shine = setTimeout(wake, 7800 - (t % 7800) + 5);
    if (quiet) return false;
    return !!(busy || glint || slides || k > 0 || ear.waiting() || (beat.clock.playing && (play.on || (wantsBeat() && beat.active()) || Drop.waiting() || drop)) || (p && p.moving) || (!C.known && C.was));
  }
  function wake() {
    if (!ready) return;
    if (still()) { swell.stop(); if (C.was && C.known) C.was = C.from = null; anim.stop(); frame(performance.now()); return; }
    anim.wake();
  }
  document.addEventListener("visibilitychange", wake);
  new MutationObserver(() => { if (still() !== quietNow) { quietNow = still(); dirty(); } }).observe(root, { attributes: true, attributeFilter: ["class"] });
  let quietNow = still();

  // ── settings, size, start ────────────────────────────────────────────────
  window.__danSkinVizRefresh = () => {
    const was = `${S.form}|${S.light}`; readSettings();
    if (`${S.form}|${S.light}` !== was) { for (const p of [Pic.now, Pic.was]) if (p) { p.light = S.light; p.covers = null; } place(); }
    if (!wantsBeat()) { swell.stop(); beat.forget(); ear.clear(); }
    askHits(); askSong(); dirty();
  };
  let sizing = 0;
  new ResizeObserver(() => { if (!sizing) sizing = requestAnimationFrame(() => { sizing = 0; place(); wake(); }); }).observe(hud);

  (async () => {
    readSettings();
    const fonts = Promise.all([document.fonts.load(`20px ${K.BIG}`, "ZETA mid 0123456789.%"), document.fonts.load(`900 14px ${K.SMALL}`, "MSD ★·−+"), document.fonts.load(`700 11px ${K.SMALL}`, "MSD ★·−+")]).catch(() => 0);
    const [im] = await Promise.all([load("../images/logo.svg"), Promise.race([fonts, new Promise((ok) => setTimeout(ok, 1500))])]);
    logo = im; for (const m of [C.map, C.was]) if (m && !m.emI && (m !== C.map || C.known)) m.emI = im;
    if (!Pic.now) { Pic.now = wrap(ownPicture(C.map)); Pic.own = true; }
    ready = true; place(); dress(); runs = K.runs(C.map); dirty();
    void fonts.then(() => { K.forget(); runs = K.runs(C.map); dirty(); });                      // they came late: written again
    window.__kaleido = { C, S, Pic, play, beat, Drop, hit, wake, get drawn() { return drawn; }, get result() { return result; }, get z() { return z * D; } };
  })();
})();
