/* The dans made with AI: the "feng" remakes of the Reform dans (Epsifeng, SiFeng, ...),
 * joke charts with golden pictures, laser eyes and an AI version of the song.  The dan is
 * worked out as any other's; this only changes how it arrives and leaves it in gold:
 *
 *   the prompt   the dan goes grey, and somebody types what they want
 *   the steps    the emblem comes out of the noise, and the name with it
 *   it is wrong  letters that are not, an emblem with more arms than it should
 *   the lasers   two eyes light up in the right emblem and write the right name
 *
 * Shared by Pulse (ui-13), Course (ui-14) and Josh Type Shit v2 (ui-15).  Everything is
 * drawn on one canvas over the card, for as long as it lasts, and nothing after.
 *
 *   AiDan.map(p)      another map (its title and difficulty say if it is one of them)
 *   AiDan.waiting     its dan has not turned gold yet;   AiDan.on   it has
 *   AiDan.gold(on)    the emblems and colours of DanLevels, in gold or their own
 *   AiDan.play(o)     the arrival -> true, or false if there is nothing to show
 *   AiDan.engrave(o)  the eyes of an emblem uncover some elements of the page, one by one
 *   AiDan.noise(el, v)  an emblem goes to noise (v: 0) or comes back out of it (1)
 *   AiDan.stop()      whatever is playing, at its end */
(function (root) {
  "use strict";
  const L = root.DanLevels, HERE = document.currentScript ? document.currentScript.src.replace(/ai\/[^/]*$/, "images/gold/") : "../images/gold/";
  const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v), lerp = (a, b, t) => a + (b - a) * t, part = (t, a, d) => clamp((t - a) / d);
  const io = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2), TAU = Math.PI * 2;
  const rnd = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

  // ── which maps ───────────────────────────────────────────────────────────
  // "Epsifeng", "~ SIFENG - GAM ~", "(Sifeng ver.)", "Sifalpha", "Dan ~ REFORM ~ SPECIAL", "Hitsugi to Futago but better"
  const NAMES = /\bsi ?feng\b|(?:alpha|beta|gamma?|delta|epsi(?:lon)?|zeta|eta|theta|iota|kappa|\d(?:st|nd|rd|th)) ?feng\b|\bsif(?:alpha|beta|gam|delta|epsi|zeta|eta|theta|iota|kappa)|reform\W+(?:extra\W+)?(?:special|golden)\b|\bbut better\b/i;
  const match = (p) => !!p && NAMES.test(`${p.title || ""} ${p.version || ""}`);

  // ── gold ─────────────────────────────────────────────────────────────────
  const FILE = [...Array.from({ length: 10 }, (_, i) => `d${i + 1}`), "alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta", "iota", "kappa"];
  // where the two eyes are: x, x, y of the picture, on the metal of each letter
  const EYES = [[.373, .54, .227], [.412, .592, .219], [.408, .588, .21], [.467, .633, .325], [.394, .573, .396], [.406, .585, .427], [.406, .585, .219], [.412, .604, .365], [.406, .585, .202], [.269, .51, .356],
    [.408, .588, .223], [.39, .581, .156], [.415, .606, .3], [.415, .594, .404], [.412, .592, .188], [.404, .521, .29], [.396, .613, .302], [.39, .644, .283], [.458, .575, .237], [.373, .552, .302]];
  const LOOK = { a: "#f5c453", a2: "#ff9a2e", base: "#171006", stops: "#cf9022, #ffe9a0 28%, #ecb033 52%, #fff3c4 76%, #dda230", fx: "shine", gold: true };
  LOOK.g = LOOK.stops;
  const own = L.LOOK.slice(), ownImage = L.image, url = (i) => `../images/gold/${FILE[i]}.webp`;
  let waiting = false, on = false;
  function gold(v) {
    on = !!v; if (on) waiting = false;
    // the objects of the last map stay as they were: something may still be drawn from them
    for (let i = 0; i < own.length; i++) L.LOOK[i] = on ? LOOK : own[i];
    L.image = on ? url : ownImage;
  }
  const kept = new Map();
  function load(i) {                                      // -> the picture, ready to be drawn
    if (!kept.has(i)) kept.set(i, new Promise((ok) => { const im = new Image(); im.onload = () => (im.decode ? im.decode() : Promise.resolve()).then(() => ok(im), () => ok(im)); im.onerror = () => { kept.delete(i); ok(null); }; im.src = HERE + FILE[i] + ".webp"; }));
    return kept.get(i);
  }

  // ── drawing ──────────────────────────────────────────────────────────────
  const canvas = (w, h) => { const c = document.createElement("canvas"); c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h)); return c; };
  let lights = null;                                      // soft lights, drawn once: a gradient or a shadow in every frame is slow
  function light(k) {
    if (!lights) lights = [["255,74,30", 0.95], ["255,190,90", 0.95], ["255,255,240", 1]].map(([c, a]) => {
      const v = canvas(96, 96), g = v.getContext("2d"), l = g.createRadialGradient(48, 48, 0, 48, 48, 48);
      l.addColorStop(0, `rgba(${c},${a})`); l.addColorStop(0.35, `rgba(${c},${a * 0.42})`); l.addColorStop(1, `rgba(${c},0)`); g.fillStyle = l; g.fillRect(0, 0, 96, 96); return v;
    });
    return lights[k];
  }
  const shine = (g, k, x, y, r, a) => { if (a <= 0.01) return; g.globalAlpha = a; g.drawImage(light(k), x - r, y - r, r * 2, r * 2); g.globalAlpha = 1; };
  // the eyes, and what they write with.  k: how lit, u: a unit of the size of the emblem
  function eyes(g, at, u, k, to, now) {
    g.save(); g.globalCompositeOperation = "lighter"; g.lineCap = "round";
    at.forEach(([x, y], i) => {
      const f = 0.86 + 0.14 * Math.sin(now / 13 + i * 2);
      shine(g, 0, x, y, u * 0.24 * (0.5 + 0.5 * k), k);
      if (to) for (const [w, c] of [[0.115, "rgba(255,58,26,.17)"], [0.052, "rgba(255,106,42,.55)"], [0.02, "#fff1cf"]]) { g.strokeStyle = c; g.lineWidth = Math.max(1.1, w * u * f); g.beginPath(); g.moveTo(x, y); g.lineTo(to[0], to[1]); g.stroke(); }
      shine(g, 2, x, y, u * 0.075 * (0.6 + 0.4 * k), k);
    });
    if (to) {
      shine(g, 1, to[0], to[1], u * 0.34, 0.95); shine(g, 2, to[0], to[1], u * 0.10, 1);
      for (let i = 0; i < 12; i++) {                      // what jumps out of the metal
        const p = (now / 420 + rnd(i)) % 1, n = Math.floor(now / 420 + rnd(i)), a = -Math.PI * (0.08 + 0.84 * rnd(i + n * 13)), v = u * (0.2 + 0.36 * rnd(i + 9 + n)), s = Math.max(1.2, u * 0.018);
        g.globalAlpha = 1 - p; g.fillStyle = i % 3 ? "#ffc65a" : "#fff"; g.fillRect(to[0] + Math.cos(a) * v * p, to[1] + Math.sin(a) * v * p + u * 0.42 * p * p, s, s);
      }
    }
    g.restore();
  }
  const eyesOf = (i, x, y, s) => { const [a, b, h] = EYES[i]; return [[x + (a - 0.5) * s, y + (h - 0.5) * s], [x + (b - 0.5) * s, y + (h - 0.5) * s]]; };
  // a picture that is still being made: q 0 noise .. 1 itself
  function unmade(im, q, seed, into) {
    const n = Math.round(lerp(10, 58, q ** 1.7)), c = into || canvas(n, n); if (c.width !== n || c.height !== n) { c.width = c.height = n; }
    const g = c.getContext("2d", { willReadFrequently: true }); g.clearRect(0, 0, n, n); if (im) g.drawImage(im, 0, 0, n, n);
    const D = g.getImageData(0, 0, n, n), d = D.data, z = (1 - q) ** 1.1;
    for (let y = 0, o = 0, i = 0; y < n; y++) for (let x = 0; x < n; x++, o += 4, i++) {
      const a = d[o + 3] / 255, r = Math.hypot(x / n - 0.5, y / n - 0.5), m = rnd(i * 1.37 + seed * 91.7), w = clamp(z * 1.12), na = z * clamp((0.47 - r) * 8) * (0.35 + 0.65 * m);
      d[o] = lerp(d[o] * a, 105 + 150 * m, w); d[o + 1] = lerp(d[o + 1] * a, 58 + 150 * rnd(i + seed * 7), w); d[o + 2] = lerp(d[o + 2] * a, 14 + 80 * rnd(i * 3 + seed), w); d[o + 3] = Math.max(a * (1 - z * 0.5), na) * 255;
    }
    g.putImageData(D, 0, 0); return c;
  }

  // ── the names it gets wrong ──────────────────────────────────────────────
  const LIKE = { E: "3", S: "Z", A: "4", O: "0", I: "1", T: "7", N: "И", R: "Я", M: "W", P: "9", L: "J", H: "N", D: "O", G: "C", "0": "O", "1": "I" };
  function wrong(name, k) {
    const c = [...name], at = c.map((q, i) => [q, i]).filter(([q]) => q !== " ").map(([, i]) => i), pick = (n) => at[Math.floor(rnd(n + c.length) * at.length)];
    if (k === 0) { const pairs = at.filter((i) => at.includes(i + 1) && c[i] !== c[i + 1]), i = pairs[Math.floor(pairs.length * 0.45)] ?? 0; [c[i], c[i + 1]] = [c[i + 1], c[i]]; const j = at[at.length - 2]; c.splice(j, 0, c[j]); }      // EPSLION DAAN
    else { for (const n of [2, 5, 8]) { const i = pick(n * 3.1); if (LIKE[c[i]]) c[i] = LIKE[c[i]]; } const i = at[0]; if (LIKE[c[i]]) c[i] = LIKE[c[i]]; c.splice(at[Math.floor(at.length / 2)], 0, c[at[Math.floor(at.length / 2)]]); }          // 3PZIILON DAN
    return c.join("");
  }
  const JUNK = "ΣΠΨ#%&$@E3P5S1L0NDA/";

  // ── one at a time ────────────────────────────────────────────────────────
  let cur = null, raf = 0;
  function loop(now) {
    raf = 0; const me = cur; if (!me) return;
    let more = false;
    try { more = me.draw(now - me.t0, now); } catch (e) { console.warn("[ai dan]", e); }           // never without a result on the screen
    if (cur !== me) return;
    if (more) raf = requestAnimationFrame(loop); else finish(me);
  }
  function finish(me) { if (cur === me) { cur = null; if (raf) cancelAnimationFrame(raf); raf = 0; } me.end(); }
  function begin(me) { if (cur) finish(cur); cur = me; me.t0 = performance.now(); loop(me.t0); return true; }
  const stop = () => { if (cur) finish(cur); };
  // a canvas over a part of the host, in the pixels of the screen
  function stage(host, x, y, w, h) {
    const d = Math.min(2, root.devicePixelRatio || 1), cv = canvas(w * d, h * d), g = cv.getContext("2d");
    cv.className = "ai-stage"; cv.style.cssText = `left:${x}px;top:${y}px;width:${w}px;height:${h}px`; host.append(cv);
    return { cv, g, clear() { g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, w, h); g.translate(-x, -y); }, d };
  }

  /* The arrival.  All in px of the host:
   *   i             which dan (0..19)
   *   host          where it is drawn (position: relative)
   *   was           the emblem as it is seen (a picture or a canvas)
   *   emb           { x, y, s }: its centre and its side;   dim: how faint the emblem stays (Josh's is behind the text)
   *   name          [{ c, x, w, base }] the letters, font: their CSS font, stretch, own: the colours they have
   *   ink           how thick the dark edge of the letters is, in em (0: none);   u: the size the lasers go by
   *   prompt, step  { x, y, font, align, plate }: where it is typed, and where the steps are counted;
   *                 plate: the size of the dark plate behind, for a text over a bare picture
   *   hide          elements that are not seen meanwhile;   dimmed: elements that are seen less
   *   turn()        the page can put its gold on (nothing of it is seen)
   *   done(cut)     the page is seen again;  cut: it was stopped */
  const T = { type: 130, typed: 720, gen: 860, step: 68, steps: 15, bad: 1880, worse: 2200, right: 2470, look: 2560, write: 2800, wrote: 3750, close: 3930, end: 4650 };
  function play(o) {
    const { emb, name } = o, u = o.u || emb.s, ink = o.ink || 0; if (!name.length) return false;
    const text = name.map((q) => q.c).join(""), x0 = name[0].x, x1 = name[name.length - 1].x + name[name.length - 1].w, wide = x1 - x0, base = name[0].base, fs = parseFloat(/([\d.]+)px/.exec(o.font)[1]);
    const X = 0, Y = Math.max(0, Math.floor(Math.min(emb.y - emb.s * 0.62, base - fs * 1.5, o.prompt.y - fs))), W = o.host.clientWidth, H = Math.min(o.host.clientHeight, Math.ceil(Math.max(emb.y + emb.s * 0.62, base + fs, o.step.y + fs))) - Y;
    const st = stage(o.host, X, Y, W, H), g = st.g, d = st.d, faces = [], at = eyesOf(o.i, emb.x, emb.y, emb.s), sees = o.dim || 1;
    const prompt = `> ${text.toLowerCase()}, but better, gold, lasers, 8k`, w1 = wrong(text, 0), w2 = wrong(text, 1);
    let im = null, turned = false, plain = null, metal = null, hot = null, stepped = -1, frame = null;
    load(o.i).then((v) => { im = v; });
    // the name in one colour, once: the letters are where the page has them
    function strip(fill) {
      const c = canvas((wide + fs) * d, fs * 1.9 * d), q = c.getContext("2d"); q.setTransform(d, 0, 0, d, 0, 0); q.translate(fs * 0.5 - x0, fs * 1.35 - base); q.font = o.font; try { q.fontStretch = o.stretch; } catch (_) { }
      const l = q.createLinearGradient(x0, 0, x1, 0); for (const [k, s] of fill) l.addColorStop(k, s);
      // (the gradient goes over the whole name, not over each letter)
      const paint = canvas(c.width, c.height), p = paint.getContext("2d"); p.setTransform(d, 0, 0, d, 0, 0); p.translate(fs * 0.5 - x0, fs * 1.35 - base); p.fillStyle = l; p.fillRect(x0 - fs, base - fs * 2, wide + fs * 2, fs * 4);
      const only = canvas(c.width, c.height), y = only.getContext("2d"); y.setTransform(d, 0, 0, d, 0, 0); y.translate(fs * 0.5 - x0, fs * 1.35 - base); y.font = o.font; try { y.fontStretch = o.stretch; } catch (_) { }
      for (const z of name) {
        const m = y.measureText(z.c).width || z.w;
        for (const [k, edge] of ink ? [[q, true], [y, false]] : [[y, false]]) {
          k.save(); k.translate(z.x, base); k.scale(z.w / m, 1);
          if (edge) { k.lineJoin = "round"; k.lineWidth = fs * ink; k.strokeStyle = "#06080e"; k.strokeText(z.c, 0, 0); } else k.fillText(z.c, 0, 0);
          k.restore();
        }
      }
      y.setTransform(1, 0, 0, 1, 0, 0); y.globalCompositeOperation = "source-in"; y.drawImage(paint, 0, 0);
      q.setTransform(1, 0, 0, 1, 0, 0); q.drawImage(only, 0, 0);
      return c;
    }
    const stops = (s) => s.split(/,(?![^(]*\))/).map((v, i, all) => { const m = /^(.*?)(?:\s+([\d.]+)%)?$/.exec(v.trim()); return [m[2] ? m[2] / 100 : i / Math.max(1, all.length - 1), m[1]]; });
    const lay = (c, a, from = x0 - fs * 0.5, to = x1 + fs * 0.5) => { if (!c || a <= 0.01 || to <= from) return; const k = from - (x0 - fs * 0.5); g.globalAlpha = a; g.drawImage(c, k * d, 0, (to - from) * d, c.height, from, base - fs * 1.35, to - from, fs * 1.9); g.globalAlpha = 1; };
    // a wrong name, in the width of the right one
    function say(t, a, j, seed) {
      g.font = o.font; try { g.fontStretch = o.stretch; } catch (_) { }
      const all = [...t], ws = all.map((c) => g.measureText(c).width), sum = ws.reduce((p, q) => p + q, 0), k = Math.min(1.12, (wide * 1.03) / sum); let x = x0;
      all.forEach((c, i) => { const w = ws[i] * k, m = x + w / 2; g.save(); g.globalAlpha = a; g.fillStyle = i % 3 ? "#e9b243" : "#ffdf8a"; g.translate(m + (rnd(i + seed) - 0.5) * j * fs * 0.5, base + (rnd(i * 3 + seed) - 0.5) * j * fs * 0.45); g.transform(k, 0, (rnd(i * 7 + seed) - 0.5) * j * 0.7, 1, 0, 0); if (ink) { const f = g.fillStyle; g.lineJoin = "round"; g.lineWidth = fs * ink; g.strokeStyle = "#06080e"; g.strokeText(c, -ws[i] / 2, 0); g.fillStyle = f; } g.fillText(c, -ws[i] / 2, 0); g.restore(); x += w; });
    }
    const notes = [];                                     // they are drawn last, over everything
    const small = (p, t, color, a) => { if (a > 0.01) notes.push([p, t, color, a]); };
    const write = ([p, t, color, a]) => {
      g.globalAlpha = a; g.font = p.font; g.textAlign = p.align || "left";
      if (p.plate) { const n = p.plate, w = Math.max(p.w || 0, g.measureText(t).width); p.w = w; g.fillStyle = "rgba(6,8,14,.74)"; g.beginPath(); g.roundRect(p.x - (p.align === "center" ? w / 2 : 0) - n * 0.7, p.y - n * 1.12, w + n * 1.4, n * 1.6, n * 0.4); g.fill(); } g.fillStyle = "rgba(5,8,16,.85)"; g.fillText(t, p.x + 0.8, p.y + 1); g.fillStyle = color; g.fillText(t, p.x, p.y); g.textAlign = "left"; g.globalAlpha = 1;
    };
    const pic = (v, sx = 1, sy = 1, a = 1, dx = 0, dy = 0) => { if (!v) return; g.save(); g.globalAlpha = a * sees; g.translate(emb.x + dx * emb.s, emb.y + dy * emb.s); g.scale(sx, sy); g.drawImage(v, -emb.s / 2, -emb.s / 2, emb.s, emb.s); g.restore(); };
    const grey = canvas(emb.s * d, emb.s * d);
    if (o.was) { const q = grey.getContext("2d"); q.filter = "grayscale(1) brightness(.62)"; const iw = o.was.naturalWidth || o.was.width, ih = o.was.naturalHeight || o.was.height, k = Math.min(grey.width / iw, grey.height / ih); try { q.drawImage(o.was, (grey.width - iw * k) / 2, (grey.height - ih * k) / 2, iw * k, ih * k); } catch (_) { } }
    const was = canvas(grey.width, grey.height); if (o.was) { const iw = o.was.naturalWidth || o.was.width, ih = o.was.naturalHeight || o.was.height, k = Math.min(was.width / iw, was.height / ih); try { was.getContext("2d").drawImage(o.was, (was.width - iw * k) / 2, (was.height - ih * k) / 2, iw * k, ih * k); } catch (_) { } }
    plain = strip(stops(o.own)); const ash = strip([[0, "#8b93a6"], [1, "#a4abbb"]]);
    for (const e of o.hide) e.classList.add("ai-off");
    const low = (o.dimmed || []).map((e) => e.animate([{ opacity: 1 }, { opacity: 0.4, offset: 0.07 }, { opacity: 0.4, offset: 0.8 }, { opacity: 1 }], { duration: T.wrote + 300, easing: "ease-in-out" }));
    let cut = true;
    return begin({
      draw(t, now) { notes.length = 0; const more = this.paint(t, now); notes.forEach(write); return more; },
      paint(t, now) {
        if (!im && t > T.gen) { if (t > T.gen + 1200) return false; this.t0 = now - T.gen; t = T.gen; }         // its picture is late: it waits a little
        st.clear(); g.textBaseline = "alphabetic"; g.imageSmoothingEnabled = true;
        // it goes grey, and the prompt is typed
        if (t < T.gen) {
          const k = io(part(t, 0, 320)), z = Math.floor(part(t, T.type, T.typed - T.type) * prompt.length);
          pic(was, 1, 1, 1 - k); pic(grey, 1, 1, k); lay(plain, 1 - k); lay(ash, k * 0.62);
          small(o.prompt, prompt.slice(0, z) + (z < prompt.length || Math.floor(now / 260) % 2 ? "▌" : ""), "#ffd978", part(t, 40, 120));
          return true;
        }
        if (!turned) { turned = true; o.turn(); for (const e of o.hide) e.classList.add("ai-off"); metal = strip(stops(LOOK.stops)); hot = strip([[0, "#fff4c8"], [1, "#ffffff"]]); }
        const typed = 1 - part(t, T.close, 260);
        small(o.prompt, prompt + (Math.floor(now / 260) % 2 && t < T.bad ? "▌" : ""), "#ffd978", typed);
        if (t < T.bad) {                                  // the steps
          const s = Math.min(T.steps, Math.floor((t - T.gen) / T.step) + 1), q = s / T.steps;
          if (s !== stepped) { stepped = s; frame = unmade(im, q * 0.93, s, frame); }
          g.imageSmoothingEnabled = q > 0.8;
          if (s < T.steps - 4) pic(frame, 1, 1, 1); else { pic(frame, -0.62, 0.8, 1, -0.17); pic(frame, 0.62, 0.8, 1, 0.17); }        // it goes for the wrong one
          say([...w1].map((c, i) => (c === " " || rnd(i * 5 + 1) * 0.75 < q - 0.2 ? c : JUNK[Math.floor(rnd(i * 7 + s * 3) * JUNK.length)])).join(""), 0.35 + 0.6 * q, (1 - q) * 0.5, s);
          small(o.step, `STEP ${s}/${T.steps}`, "#f5c453", 1);
          return true;
        }
        if (t < T.right) {                                // what it says it is
          const two = t >= T.worse, h = t - (two ? T.worse : T.bad), j = Math.exp(-h / 75);
          if (!two) { pic(im, -0.62, 0.8, 1, -0.17 + (rnd(3) - 0.5) * j * 0.3); pic(im, 0.62, 0.8, 1, 0.17); } else { pic(im, 0.64, 0.64, 1, 0.03 + j * 0.1, -0.2); pic(im, -0.64, 0.64, 1, -0.03 - j * 0.1, 0.2); }
          say(two ? w2 : w1, 1, j, two ? 40 : 20);
          if (j > 0.1) { g.save(); g.globalCompositeOperation = "lighter"; for (let i = 0; i < 4; i++) { g.fillStyle = i % 2 ? "rgba(255,215,106,.14)" : "rgba(255,255,255,.1)"; g.fillRect(X, Y + rnd(i + (two ? 9 : 2)) * H, W, 2 + rnd(i) * fs * 0.25); } g.restore(); }
          small(o.step, two ? "RETRY 2" : "DONE?", two ? "#ff8a5c" : "#f5c453", 1);
          return true;
        }
        // the right one, with its eyes lit, writes the name
        const h = t - T.right, pop = 1 + 0.14 * Math.exp(-h / 90), lit = part(t, T.look, 150) * (1 - part(t, T.close, 220)), k = part(t, T.write, T.wrote - T.write), fire = t >= T.write && t < T.close - 40;
        const head = lerp(x0 - fs * 0.1, x1 + fs * 0.15, k), tremble = fire ? Math.sin(now / 11) * u * 0.006 : 0;
        pic(im, pop, pop, 1, tremble / emb.s);
        if (k < 1) { g.save(); g.beginPath(); g.rect(head, base - fs * 1.4, x1 + fs - head, fs * 2); g.clip(); say(w2, lerp(1, 0.3, part(t, T.look, 180)), 0, 40); g.restore(); }
        if (k > 0) {
          lay(metal, 1, x0 - fs * 0.5, k < 1 ? head : x1 + fs * 0.5);
          // white hot, and it cools
          const span = fs * 0.42;
          for (let x = x0 - fs * 0.5; x < Math.min(head, x1 + fs * 0.5); x += span) { const age = t - (T.write + ((x - x0) / Math.max(1, wide)) * (T.wrote - T.write)); lay(hot, Math.exp(-Math.max(0, age) / 210), x, Math.min(head, x + span)); }
        }
        small(o.step, "FIXING", "#ff8a5c", (1 - part(t, T.wrote, 120)) * part(t, T.look, 120));
        if (lit > 0) eyes(g, at, u, lit, fire ? [k < 1 ? head : x1 + fs * 0.15, base - fs * 0.36 + Math.sin(now / 19) * fs * 0.3 * (k < 1 ? 1 : 0.2)] : null, now);
        // done: a light goes over the piece
        const v = part(t, T.close + 40, 620);
        if (v > 0 && v < 1) { const c = lerp(x0 - fs * 2, x1 + fs * 2, io(v)); for (let i = -3; i <= 3; i++) lay(hot, 0.62 * (1 - Math.abs(i) / 4), Math.max(x0 - fs * 0.5, c + i * fs * 0.3), Math.min(x1 + fs * 0.5, c + (i + 1) * fs * 0.3)); }
        cut = false;
        return t < T.end;
      },
      end() { for (const a of low) a.cancel(); if (!turned) { turned = true; o.turn(); } st.cv.remove(); for (const e of o.hide) e.classList.remove("ai-off"); o.done(cut); },
    });
  }

  /* The eyes of an emblem uncover elements of the page.
   *   i, host, emb   as in play();   hits: [{ el, box: { x, y, w, h }, at, ms, back }]
   *   they are covered until their turn; the beam goes over each, from left to right.
   *   { path(k) -> [x, y], at, ms }: the beam just goes along it;   cover: an element of no
   *   size at x, seen from the left on */
  function engrave(o) {
    const last = Math.max(...o.hits.map((q) => q.at + q.ms)), st = stage(o.host, 0, 0, o.host.clientWidth, o.host.clientHeight), at = eyesOf(o.i, o.emb.x, o.emb.y, o.emb.s);
    for (const q of o.hits) if (q.el) q.el.style.clipPath = "inset(-20% 100% -20% -10%)";
    return begin({
      draw(t, now) {
        st.clear(); let to = null;
        for (const q of o.hits) {
          const k = part(t, q.at, q.ms);
          if (q.k === 1) continue;
          q.k = k; if (q.path) { if (k > 0 && k < 1) to = q.path(k); continue; }
          if (q.cover) { q.cover.style.opacity = k > 0.12 ? 1 : 0; q.cover.style.clipPath = k < 1 ? `polygon(-9999px -9999px, ${(q.box.x + q.box.w * k - q.x).toFixed(1)}px -9999px, ${(q.box.x + q.box.w * k - q.x).toFixed(1)}px 9999px, -9999px 9999px)` : ""; if (k > 0 && k < 1) to = [q.box.x + q.box.w * k, q.box.y + q.box.h * (0.5 + 0.28 * Math.sin(now / 19))]; continue; }
          q.el.style.clipPath = k >= 1 ? "" : `inset(-20% ${(110 - 120 * k).toFixed(1)}% -20% -10%)`;
          if (k > 0 && k < 1) to = [q.box.x + q.box.w * clamp(1.2 * k - 0.1), q.box.y + q.box.h * (0.5 + 0.28 * Math.sin(now / 19))];
        }
        eyes(st.g, at, o.u || o.emb.s * (o.size || 1), part(t, 0, 160) * (1 - part(t, last + 60, 200)), to, now);
        return t < last + 280;
      },
      end() { for (const q of o.hits) { if (q.el) q.el.style.clipPath = ""; if (q.cover) { q.cover.style.clipPath = ""; q.cover.style.opacity = 1; } } st.cv.remove(); if (o.done) o.done(); },
    });
  }

  /* An emblem that is made again: a small canvas over its picture.  v: 0 noise, 1 itself */
  const over = new WeakMap();
  function noise(el, v, ms = 260) {
    const img = el.querySelector("img"); if (!img) return;
    let me = over.get(el); if (me) clearInterval(me.id); else me = { v: 1, cv: null };
    over.set(el, me);
    if (!me.cv || !me.cv.isConnected) { me.cv = canvas(8, 8); me.cv.className = "ai-px"; img.after(me.cv); }
    const from = me.v, n = Math.max(2, Math.round(ms / 52)); let k = 0;
    const draw = () => {
      k++; me.v = lerp(from, v, Math.min(1, k / n));
      if (!img.isConnected || me.v > 0.98) { clearInterval(me.id); me.cv.remove(); img.classList.remove("ai-off"); if (!img.isConnected) me.v = 1; return; }
      img.classList.add("ai-off"); if (img.complete) unmade(img, 0.12 + 0.8 * me.v, k + Math.floor(performance.now() / 50) % 50, me.cv);
      if (k >= n && v >= 0.98) return;
      if (k >= n) { clearInterval(me.id); me.id = setInterval(() => { if (!img.isConnected) { clearInterval(me.id); return; } unmade(img, 0.12 + 0.8 * v, Math.floor(performance.now() / 160) % 97, me.cv); }, 160); }        // it waits there, alive
    };
    me.id = setInterval(draw, 52); draw();
  }

  root.AiDan = {
    match, load, gold, play, engrave, noise, unmade, stop, LOOK, url, HERE, T,
    // another map: what was playing is over, and its dan starts with its own colours
    map(p) { stop(); gold(false); waiting = match(p); if (waiting) for (const n of ["plus", "minus"]) new Image().src = `${HERE}${n}.webp`; return waiting; },
    get waiting() { return waiting; }, get on() { return on; }, get playing() { return !!cur; },
  };
})(window);
