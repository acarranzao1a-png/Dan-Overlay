/* Kaleido (ui-16): the picture of the map is a kaleidoscope, and the dan is its centre.  This is what draws the
 * card, on one canvas, from a state that skin.js gives it; it keeps nothing of its own from a frame to the next
 * but pictures that are dear to make.
 *
 *   another map    it folds in mirrors, turns into the next one's while its dan is worked out, and opens.  While maps
 *                  go by quickly it stays folded and turns a click with each one, its picture and its name at once
 *   a drop         something is coming: a circle closes on the letter, a step with each of the four beats, as an
 *                  approach circle does.  Outside of it the picture loses its colour and its light, inside it folds
 *                  more and more; then nothing moves, and the hit throws the circle out with the whole picture in it
 *   a play         the border of the card is the song: it lights up as it goes, with a sign at each pause and
 *                  a gap between the stages of a marathon
 *   the result     the better the play, the more mirrors its mandala has: none if it was not a clear, 12 a PERFECT
 *
 * Without a background ("Text only") the picture is only seen in a round glass behind the letter, in those same
 * moments, and the rest of the time there is nothing but the letter, the words and the border: it can be over the game.
 *
 * The mirrors are worked out pixel by pixel here (the card is small), so it looks the same with a graphics card
 * or without one, and only while something folds; the rest of the time it is an ordinary picture.
 *
 *   const now = Kaleido.draw(g, s)     s: see draw();  now: { busy, size, x, y, show }, where its signs go (../signs)
 *   Kaleido.forget()                   the pictures kept: another size, another font */
(function (root) {
  "use strict";
  const { PI, sin, cos, exp, floor, min, max, abs } = Math, TAU = PI * 2;
  const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v), lerp = (a, b, t) => a + (b - a) * t, part = (t, a, d) => clamp((t - a) / d);
  const outExpo = (t) => (t >= 1 ? 1 : 1 - 2 ** (-10 * t)), outCubic = (t) => 1 - (1 - t) ** 3, inCubic = (t) => t * t * t, smooth = (t) => t * t * (3 - 2 * t);
  const outBack = (t) => (t <= 0 ? 0 : 1 + 3.1 * (t - 1) ** 3 + 2.1 * (t - 1) ** 2);

  // the card: 150 wide, the letter in a square of 108 with its middle at CX, CY
  const W = 150, CX = 75, CY = 94, E = 108, FULL = 124, PAD = 10;        // PAD: around the card, for what stands on its border
  const FORMS = { icon: { h: 190, rows: 0 }, dan: { h: 258, rows: 1 }, full: { h: 300, rows: 2 }, words: { h: 116, rows: 1, only: true } };
  const BIG = '"Dela Gothic One","Zen Kaku Gothic New",sans-serif', SMALL = '"Zen Kaku Gothic New","Yu Gothic UI",sans-serif';
  const DARK = "#07060d", ICE = "#a8dcff", SOFT = "rgba(255,255,255,.82)", DOT = "  ·  ";      // DOT: between the parts of a line
  const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)), rgba = (h, a) => `rgba(${hex(h)},${a})`;
  const lift = (h, a) => "#" + hex(h).map((v) => Math.round(lerp(v, 255, a)).toString(16).padStart(2, "0")).join("");
  const stopsOf = (s) => s.split(",").map((x, k, p) => { const [c, o] = x.trim().split(/\s+/); return [o ? parseFloat(o) / 100 : k / max(1, p.length - 1), c]; });
  const canvas = (w, h) => { const c = document.createElement("canvas"); c.width = max(1, w); c.height = max(1, h); return c; };
  const paint = (g, x0, y0, x1, y1, stops, f = (c) => c) => { const l = g.createLinearGradient(x0, y0, x1, y1); for (const [o, c] of stops) l.addColorStop(clamp(o), f(c)); return l; };
  const glow = (g, x, y, r, stops) => { const l = g.createRadialGradient(x, y, 0, x, y, r); for (const [o, c] of stops) l.addColorStop(o, c); return l; };

  // what the dan courses call a play, and the mirrors of each
  const TIERS = {                                              // (Etterna's grades are made in skin.js)
    fail: { word: "FAILED", n: 0, grad: stopsOf("#ff4d5e, #ff8f7a") },
    pass: { word: "PASS", n: 0, grad: stopsOf("#b9c2d6, #eef2fa") }, clear: { word: "CLEAR", n: 3, grad: stopsOf("#5fbf4a, #c9f59a") },
    over: { word: "OVER CLEAR", n: 4, grad: stopsOf("#22b573, #9df5c8") }, hard: { word: "HARD CLEAR", n: 6, grad: stopsOf("#ff6a2b, #ffb43a 55%, #ffe39a") },
    perfect: { word: "PERFECT", n: 12, grad: stopsOf("#ff7ab8, #ffd84d 30%, #7df5c0 55%, #6fc3ff 78%, #c79bff") },
  };

  // ── the mirrors ──────────────────────────────────────────────────────────
  const TAB = 4096, COS = new Float32Array(TAB + 1), SIN = new Float32Array(TAB + 1);
  for (let i = 0; i <= TAB; i++) { COS[i] = cos((i / TAB) * TAU); SIN[i] = sin((i / TAB) * TAU); }
  // how far and where each pixel is from the centre; only for the sizes in use
  const lens = new Map();
  function room(w, h, cx, cy) {
    const key = `${w}|${h}|${cx}|${cy}`;
    let r = lens.get(key);
    if (r) return r;
    if (lens.size > 5) lens.delete(lens.keys().next().value);
    const R = new Float32Array(w * h), T = new Float32Array(w * h);
    for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i++) { R[i] = Math.hypot(x + 0.5 - cx, y + 0.5 - cy); T[i] = Math.atan2(y + 0.5 - cy, x + 0.5 - cx) + PI; }
    r = { R, T, out: new ImageData(w, h), cv: canvas(w, h), push: new Float32Array(4096) };
    r.px = new Uint32Array(r.out.data.buffer);
    lens.set(key, r);
    return r;
  }
  /* src: { px, w, h }, the picture as the card shows it.  f: { n mirrors, m how folded 0..1, turn, from, zoom,
   * split: the colours apart, seam: light on the edges of the mirrors, gain, ring: [[radius, width, push]...],
   * iris: a circle, 0 for none; core: what folds is inside of it, and not outside;  flare: the light of its edge;
   * drain: [colour, light] that what is outside has lost, 0..1 } */
  function fold(src, w, h, cx, cy, f) {
    const lensed = room(w, h, cx, cy), said = `${f.n}|${f.m}|${f.turn}|${f.from}|${f.zoom}|${f.split}|${f.seam}|${f.gain}|${f.iris}|${f.core}|${f.flare}|${f.drain}|${f.ring}`;
    if (lensed.said === said && lensed.of === src) return lensed.cv;                 // it stands still
    lensed.said = said; lensed.of = src;
    const { R, T, out, cv, px, push } = lensed, S = src.px, half = PI / max(1, f.n), two = half * 2, K = TAB / TAU, far = push.length - 1, z = w / W;
    push.fill(0);
    let rings = 0;
    for (const [r0, wd, a] of f.ring || []) if (abs(a) > 0.05) {
      rings = 1;
      for (let r = max(0, floor(r0 - wd * 3)); r < min(far, r0 + wd * 3); r++) { const u = (r - r0) / wd; push[r] += a * u * exp(-u * u) * 2.3; }
    }
    const { m, turn, from, zoom, seam } = f, split = f.split * w > 0.7 ? f.split : 0, gain = Math.round(f.gain * 256), W1 = w - 1, H1 = h - 1, W2 = W1 * 2, H2 = H1 * 2;
    const iris = f.iris || 0, core = !!f.core, drain = f.drain, grey = drain ? Math.round(drain[0] * 256) : 0, dark = drain ? Math.round((1 - drain[1]) * 256) : 256, lip = 4.5 * z, flare = 420 * (f.flare ?? 1);
    for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i++) {
      const r = R[i];
      let sx = x, sy = y, lit = 256;
      const beyond = iris > 0 && r > iris;
      if (m !== 0 && (iris > 0 ? (core ? !beyond : beyond && !drain) : true)) {
        let a = T[i] - turn; a -= two * floor(a / two);
        const other = a > half; if (other) a = two - a;
        let k = (a + from) * K; k -= TAB * floor(k / TAB);
        const j = k | 0, rr = r * zoom, e = min(a, half - a) * r;
        sx += (cx - rr * COS[j] - x) * m; sy += (cy - rr * SIN[j] - y) * m;
        if (e < 1.1 * z) lit += seam * (1.1 * z - e) / z;
        if (other) lit -= 34 * m;
      }
      if (iris > 0) {                                         // a thick glass: it shines at its edge and bends what is near
        const e = iris - r;
        if (e > -lip && e < lip) lit += flare * (1 - abs(e) / lip);
        if (e > 0 && e < lip * 3) { const u = 1 - e / (lip * 3), b = 8 * z * u * u / (r + 0.5); sx += (x + 0.5 - cx) * b; sy += (y + 0.5 - cy) * b; }
      }
      let ux = 0, uy = 0;
      if (rings || split) { ux = (x + 0.5 - cx) / (r + 0.5); uy = (y + 0.5 - cy) / (r + 0.5); }
      if (rings) { const d = push[r | 0]; sx += ux * d; sy += uy * d; if (d > 0) lit += d * 5 / z; }
      // off the picture: it goes on in a mirror
      sx = abs(sx); if (sx > W1) { sx %= W2; if (sx > W1) sx = W2 - sx; }
      sy = abs(sy); if (sy > H1) { sy %= H2; if (sy > H1) sy = H2 - sy; }
      const X = sx | 0, Y = sy | 0, p = Y * w + X, fx = ((sx - X) * 256) | 0, fy = ((sy - Y) * 256) | 0, p1 = X < W1 ? p + 1 : p, q = Y < H1 ? p + w : p, q1 = X < W1 ? q + 1 : q;
      const c0 = S[p], c1 = S[p1], c2 = S[q], c3 = S[q1], g = 256 - fx, t = 256 - fy, a0 = (g * t) >> 8, a1 = (fx * t) >> 8, a2 = (g * fy) >> 8, a3 = 256 - a0 - a1 - a2;
      let rd = ((c0 & 255) * a0 + (c1 & 255) * a1 + (c2 & 255) * a2 + (c3 & 255) * a3) >> 8;
      let gr = (((c0 >> 8) & 255) * a0 + ((c1 >> 8) & 255) * a1 + ((c2 >> 8) & 255) * a2 + ((c3 >> 8) & 255) * a3) >> 8;
      let bl = (((c0 >> 16) & 255) * a0 + ((c1 >> 16) & 255) * a1 + ((c2 >> 16) & 255) * a2 + ((c3 >> 16) & 255) * a3) >> 8;
      if (split) {                                            // red goes out, blue comes in
        const d = split * r;
        let ax = (sx + ux * d) | 0, ay = (sy + uy * d) | 0;
        ax = ax < 0 ? -ax : ax > W1 ? W2 - ax : ax; ay = ay < 0 ? -ay : ay > H1 ? H2 - ay : ay;
        rd = S[min(H1, max(0, ay)) * w + min(W1, max(0, ax))] & 255;
        ax = (sx - ux * d) | 0; ay = (sy - uy * d) | 0; ax = ax < 0 ? -ax : ax; ay = ay < 0 ? -ay : ay;
        bl = (S[min(H1, ay) * w + min(W1, ax)] >> 16) & 255;
      }
      if (beyond && drain) { const v = (rd * 77 + gr * 150 + bl * 29) >> 8; rd += ((v - rd) * grey) >> 8; gr += ((v - gr) * grey) >> 8; bl += ((v - bl) * grey) >> 8; lit = (lit * dark) >> 8; }
      const l = (lit * gain) >> 8, r2 = (rd * l) >> 8, g2 = (gr * l) >> 8, b2 = (bl * l) >> 8;
      px[i] = 0xff000000 | ((b2 > 255 ? 255 : b2) << 16) | ((g2 > 255 ? 255 : g2) << 8) | (r2 > 255 ? 255 : r2);
    }
    cv.getContext("2d").putImageData(out, 0, 0);
    return cv;
  }
  /* Only a ripple, with nothing folded: what it does not reach is copied, and it alone is worked out */
  function ripple(src, w, h, cx, cy, rings, split) {
    const lensed = room(w, h, cx, cy), { R, out, cv, px, push } = lensed, S = src.px, far = push.length - 1, z = w / W, W1 = w - 1, H1 = h - 1;
    let from = far, to = 0;
    lensed.said = ""; push.fill(0); px.set(S);
    for (const [r0, wd, a] of rings) if (abs(a) > 0.12) {
      const x = max(0, floor(r0 - wd * 2.6)), y = min(far, Math.ceil(r0 + wd * 2.6));
      from = min(from, x); to = max(to, y);
      for (let r = x; r < y; r++) { const u = (r - r0) / wd; push[r] += a * u * exp(-u * u) * 2.3; }
    }
    for (let y = 0; y < h; y++) {
      const dy = y + 0.5 - cy; if (abs(dy) > to) continue;
      const reach = Math.sqrt(to * to - dy * dy), xa = max(0, floor(cx - reach)), xb = min(w, Math.ceil(cx + reach));
      for (let x = xa, i = y * w + xa; x < xb; x++, i++) {
        const r = R[i]; if (r < from) { const skip = floor(Math.sqrt(max(0, from * from - dy * dy)) + cx) - x; if (skip > 1) { x += skip - 1; i += skip - 1; } continue; }
        const d = push[r | 0]; if (d < 0.05 && d > -0.05) continue;
        const ux = (x + 0.5 - cx) / (r + 0.5), uy = dy / (r + 0.5), at = (e) => { let a = (x + ux * e + 0.5) | 0, b = (y + uy * e + 0.5) | 0; a = a < 0 ? -a : a > W1 ? 2 * W1 - a : a; b = b < 0 ? -b : b > H1 ? 2 * H1 - b : b; return S[max(0, min(H1, b)) * w + max(0, min(W1, a))]; };
        const c = at(d), lit = 256 + (d > 0 ? d * 5 / z : 0), g = (((c >> 8) & 255) * lit) >> 8;
        let rd = c & 255, bl = (c >> 16) & 255;
        if (split) { rd = at(d * 1.35) & 255; bl = (at(d * 0.65) >> 16) & 255; }
        rd = (rd * lit) >> 8; bl = (bl * lit) >> 8;
        px[i] = 0xff000000 | ((bl > 255 ? 255 : bl) << 16) | ((g > 255 ? 255 : g) << 8) | (rd > 255 ? 255 : rd);
      }
    }
    cv.getContext("2d").putImageData(out, 0, 0);
    return cv;
  }
  // the dark of the card, where the letter and the words are: once for each form and size
  const shades = new Map();
  function shade(form, z, foot) {
    const key = `${form}|${z}|${foot}`;
    let c = shades.get(key);
    if (c) return c;
    if (shades.size > 3) shades.delete(shades.keys().next().value);
    const F = FORMS[form], H = F.h, top = CY + 40, g = (c = canvas(Math.round(W * z), Math.round(H * z))).getContext("2d");
    g.setTransform(z, 0, 0, z, 0, 0); g.fillStyle = glow(g, CX, CY, 80, [[0, "rgba(6,5,14,.46)"], [1, "rgba(6,5,14,0)"]]); g.fillRect(0, 0, W, H);
    if (F.rows) { g.fillStyle = paint(g, 0, top, 0, H, [[0, 0], [0.34, 0.68], [1, 0.88]], (a) => `rgba(6,5,14,${a})`); g.fillRect(0, top, W, H - top); } else if (foot) { g.fillStyle = paint(g, 0, H - 44, 0, H, [[0, 0], [0.6, 0.6], [1, 0.75]], (a) => `rgba(6,5,14,${a})`); g.fillRect(0, H - 44, W, 44); }
    shades.set(key, c);
    return c;
  }
  // the picture as the card shows it, once for each size
  function cover(p, w, h) {                                   // p: { im, light }
    const key = `${w}|${h}`, C = (p.covers = p.covers || {});
    if (C[key]) return C[key];
    const c = canvas(w, h), g = c.getContext("2d", { willReadFrequently: true }), i = p.im, iw = i.naturalWidth || i.width, ih = i.naturalHeight || i.height, r = max(w / iw, h / ih) * 1.02;
    g.imageSmoothingQuality = "high";
    g.drawImage(i, (w - iw * r) / 2, (h - ih * r) / 2, iw * r, ih * r);
    if (p.light < 1) { g.fillStyle = `rgba(0,0,0,${1 - p.light})`; g.fillRect(0, 0, w, h); }                       // Settings > Background brightness
    const sizes = Object.keys(C); if (sizes.length > 2) delete C[sizes[0]];
    return (C[key] = { cv: c, w, h, px: new Uint32Array(g.getImageData(0, 0, w, h).data.buffer) });
  }

  let mixed = null;
  function blend(a, b, t) {                                   // one fold and not two, while a picture turns into another
    const n = a.px.length, k = Math.round(clamp(t) * 256), l = 256 - k, A = a.px, B = b.px;
    if (!mixed || mixed.length !== n) mixed = new Uint32Array(n);
    for (let i = 0; i < n; i++) { const p = A[i], q = B[i]; mixed[i] = 0xff000000 | ((((p & 0xff00ff) * l + (q & 0xff00ff) * k) >>> 8) & 0xff00ff) | ((((p & 0xff00) * l + (q & 0xff00) * k) >>> 8) & 0xff00); }
    return { px: mixed, w: a.w, h: a.h };
  }

  // ── an instant of the song ───────────────────────────────────────────────
  const NS = [2, 3, 4, 6], NOTCH = PI / 6, CLOSE = [215, 112, 88, 69, 53], EYE = [4, 72, 63, 55, 48];      // with each beat of the tension: the mirrors, and how far the circle is (in the card, and without it)
  // another map: the circle opens from the letter, and the mirrors that are left run away outwards
  const open = (q, v, k = 1) => {
    const u = outCubic(part(v, 0, 380));
    q.iris = v < 380 ? 8 + 235 * u ** 1.15 : 0; q.core = 0; q.flare = 1; q.m = v < 380 ? 1 : 0; q.zoom = lerp(0.62, 0.3, u); q.split = 0.05 * k * exp(-v / 110); q.seam = 330 * exp(-v / 120);
    q.ring.push([v * 0.42, 17, 15 * k * exp(-v / 330)]);
  };
  /* beat: { k: the pulse now 0..1, age: since it began, power };  drop: { gone: ms since it, below 0 before, q: ms of a
   * beat };  t: a clock, for the trembling;  wide: Settings > Background pulse strength */
  const HUSH = 150;
  function pose({ beat, drop, t }) {
    const q = { k: beat.k, n: 6, m: 0, turn: PI / 2, from: 0, zoom: 1, split: 0, seam: 0, gain: 1, ring: [], hot: 0, size: 1, beat: beat.age, power: beat.power, lead: 0, since: 1e9, punch: 0, iris: 0, core: 0, flare: 1, drain: null, dim: 0, jit: [0, 0] };
    const gone = drop ? drop.gone : -1e9, b = drop ? drop.q : 400;
    if (gone < 0 && gone > -4 * b) {
      const s = min(3, floor((gone + 4 * b) / b)), e = gone + 4 * b - s * b, u = outExpo(part(e, 0, 240)), hush = outCubic(part(gone, -HUSH - 60, 60)), M = [0, 0.6, 0.85, 0.95, 1], L = part(gone, -4 * b, 4 * b) || 1e-6;
      q.lead = L; q.step = s; q.stepAge = e; q.n = NS[s]; q.m = lerp(M[s], M[s + 1], u); q.hush = hush; q.core = 1;
      // the circle closes a step with each beat, and leans a little on the next one
      q.close = s + u; q.iris = lerp(CLOSE[s], CLOSE[s + 1], u) - 2.5 * (e / b) * (1 - hush); q.flare = 0.55 + 0.9 * exp(-e / 130) * (1 - hush);
      q.drain = [lerp(0.2, 0.94, L), lerp(0.12, 0.66, L)];
      q.turn = PI / 2 + (s + u) * NOTCH; q.from = -(s + u) * NOTCH * 0.55; q.zoom = lerp(1, 0.55, L); q.split = 0.012 * L * (1 - hush); q.seam = 50 + 130 * L; q.gain = 0.86 + 0.16 * L + 0.2 * (1 - u);
      // all goes to the middle, and trembles more and more; before the hit, nothing
      const w = 2.1 * L ** 2.2 * (1 - hush); q.jit = [w * sin(t * 0.083), w * cos(t * 0.071)]; q.b = b;
      q.size = lerp(1, 0.74, L ** 0.8) + 0.07 * (1 - u) * (1 - hush); q.dim = 0.58 * L ** 1.2; q.k *= 1 - L;
    } else if (gone >= 0) {
      q.since = gone; q.hot = 1 - smooth(part(gone, 24 * b, 6 * b));
      q.ring.push([gone * 0.46, 18, 17 * exp(-gone / 330)]);
      if (gone < 340) {                                       // out with the circle, and the picture in it falls into place
        const u = outCubic(part(gone, 0, 300)); q.iris = CLOSE[4] + 225 * u; q.core = 1; q.flare = 1.5 * (1 - u); q.drain = [0.94 * (1 - u), 0.66 * (1 - u)];
        q.turn = PI / 2 + (4 + 0.9 * u) * NOTCH; q.from = -4 * NOTCH * 0.55; q.zoom = lerp(0.55, 1, u); q.m = exp(-gone / 58) * cos(gone / 70) * (1 - part(gone, 260, 80)); q.split = 0.07 * exp(-gone / 110); q.seam = 300 * exp(-gone / 80);
      }
      q.gain = 0.74 + 0.32 * q.hot + 0.34 * exp(-gone / 150); q.size = 1 + 0.42 * exp(-gone / 105) * cos(gone / 120); q.punch = exp(-gone / 120);
      if (gone > b * 0.8 && beat.age < 900) { q.ring.push([12 + beat.age * 0.36, 11, 7.5 * beat.power * q.hot * exp(-beat.age / 190)]); q.split = max(q.split, 0.014 * q.k * q.hot); }
      return q;
    }
    if (!q.lead) q.gain = 0.74 + 0.07 * q.k;
    return q;
  }

  // ── the letter ───────────────────────────────────────────────────────────
  const sprites = new Map();
  function emblem(img, px) {                                  // with its shadow, once for each size
    const key = img.src + px;
    let c = sprites.get(key);
    if (c) return c;
    if (sprites.size > 24) sprites.delete(sprites.keys().next().value);
    const pad = Math.ceil(px * 0.16), k = min(px / img.naturalWidth, px / img.naturalHeight), w = img.naturalWidth * k, h = img.naturalHeight * k;
    c = canvas(px + pad * 2, px + pad * 2);
    const g = c.getContext("2d");
    g.imageSmoothingQuality = "high"; g.shadowColor = "rgba(3,3,10,.95)"; g.shadowBlur = px * 0.13; g.shadowOffsetY = px * 0.02;
    for (let i = 0; i < 2; i++) g.drawImage(img, pad + (px - w) / 2, pad + (px - h) / 2, w, h);
    sprites.set(key, c);
    return c;
  }
  // a light that goes over the letter, and only over it
  const sheen = canvas(1, 1);
  function glossy(img, px, at, a) {
    sheen.width = sheen.height = px;
    const g = sheen.getContext("2d"), k = min(px / img.naturalWidth, px / img.naturalHeight), w = img.naturalWidth * k, h = img.naturalHeight * k, x = lerp(-0.5, 1.5, at) * px;
    g.drawImage(img, (px - w) / 2, (px - h) / 2, w, h); g.globalCompositeOperation = "source-in";
    g.fillStyle = paint(g, x - px * 0.24, 0, x + px * 0.24, px * 0.22, [[0, 0], [0.5, a], [1, 0]], (v) => `rgba(255,255,255,${v})`); g.fillRect(0, 0, px, px);
    return sheen;
  }
  /* the glass of the kaleidoscope, with the map's picture in it.  o: { r, n, turn, from, zoom, split, seam, gain, a,
   * hole: what is already open of it, 0..1, rim: colours, wide: of its rim, flare } */
  const LENS = 150;
  const round = (g, r) => { g.moveTo(CX + r, CY); g.arc(CX, CY, r, 0, TAU); };
  function eye(g, z, o) {
    if (o.a < 0.01 || o.r < 2 || o.hole > 0.99) return;
    const side = Math.round(LENS * min(z, 1.25)), c = fold(o.src(side, side), side, side, side / 2, side / 2, { n: o.n, m: o.m ?? 1, turn: o.turn, from: o.from, zoom: o.zoom, split: o.split || 0, seam: o.seam, gain: o.gain, ring: [], iris: 0 }), rim = paint(g, CX - o.r, CY - o.r, CX + o.r, CY + o.r, o.rim, (x) => lift(x, clamp(0.2 + 0.5 * (o.flare || 0))));
    g.save(); g.globalAlpha *= o.a; g.save(); g.beginPath(); round(g, o.r); if (o.hole > 0) round(g, o.r * o.hole); g.clip("evenodd");
    g.drawImage(c, CX - LENS / 2, CY - LENS / 2, LENS, LENS); g.fillStyle = glow(g, CX, CY, o.r, [[0, "rgba(6,5,14,.42)"], [0.7, "rgba(6,5,14,.1)"], [0.9, "rgba(6,5,14,.05)"], [1, "rgba(6,5,14,.5)"]]); g.fillRect(CX - 75, CY - 75, 150, 150); g.restore();
    const line = (r, w, c2) => { g.beginPath(); round(g, r); g.lineWidth = w; g.strokeStyle = c2; g.stroke(); }, wide = o.wide || 1.9;
    line(o.r, wide + 2.6, "rgba(6,5,14,.8)"); line(o.r, wide + 1.4 * (o.flare || 0), rim); if (o.twice && o.r > 8) line(o.r - 4.4, 1.1, rim); if (o.hole > 0) line(o.r * o.hole, 2.4, "rgba(255,255,255,.95)");
    g.restore();
  }

  // ── the words ────────────────────────────────────────────────────────────
  /* a line, as wide as the one above it.  o: { font, size, top, fit: as wide as the card, track: spaced to a part
   * of it, fill, show 0..1, sx, edge }.  It opens from its middle, as in a mirror */
  function line(g, t, y, o) {
    if (o.show <= 0 || !t) return;
    g.save();
    let px = o.size;
    const wide = () => { g.font = o.font.replace("$", px); return g.measureText(t).width; };
    g.letterSpacing = "0px";
    let w = wide();
    if (o.small && w > FULL + 6) { px = max(o.small, (px * (FULL + 6)) / w); w = wide(); }       // a little smaller, before it is cut
    if (o.fit) { px = min(o.top, (px * FULL) / w); w = wide(); } else if (o.track) { const free = clamp((FULL * o.track - w) / max(1, t.length - 1), 0, 7); g.letterSpacing = `${free}px`; w = g.measureText(t).width - free; } else if (w > FULL + 6) {
      while (t && g.measureText(`${t}…`).width > FULL + 6) t = t.slice(0, -1);
      t = `${t.trimEnd()}…`; w = g.measureText(t).width;
    }
    g.textAlign = "left"; g.textBaseline = "alphabetic"; g.translate(o.x ?? CX, y); g.scale(o.sx || 1, 1);
    if (o.show < 1) { const hw = (w / 2 + 6) * o.show; g.beginPath(); g.rect(-hw, -px * 1.2, hw * 2, px * 1.7); g.clip(); }
    g.lineJoin = "round"; g.strokeStyle = DARK; g.lineWidth = o.edge ?? 5; g.strokeText(t, -w / 2, 0);
    g.fillStyle = Array.isArray(o.fill) ? paint(g, -w / 2, 0, w / 2, 0, o.fill, (c) => lift(c, 0.8 * (o.white || 0))) : o.fill;
    g.fillText(t, -w / 2, 0); g.restore();
  }
  /* a number that changes: each figure in a place of its own, so that nothing moves around it */
  function figures(g, t, unit, y, o) {
    if (o.show <= 0) return;
    g.save(); g.font = `${o.size}px ${BIG}`;
    const cell = max(...[..."0123456789"].map((c) => g.measureText(c).width)), dot = g.measureText(".").width, wide = (c) => (c === "." ? dot : cell), w0 = [...t].reduce((a, c) => a + wide(c), 0);
    const px = o.size * 0.56; g.font = `${px}px ${BIG}`; const uw = g.measureText(unit).width, w = w0 + uw + 2;
    g.textAlign = "center"; g.textBaseline = "alphabetic"; g.translate(CX, y); g.scale(o.sx || 1, 1);
    if (o.show < 1) { const hw = (w / 2 + 6) * o.show; g.beginPath(); g.rect(-hw, -o.size * 1.2, hw * 2, o.size * 1.7); g.clip(); }
    g.lineJoin = "round"; g.strokeStyle = DARK; g.lineWidth = 5; g.fillStyle = o.fill || "#fff";
    for (const pass of [0, 1]) { let x = -w / 2; g.font = `${o.size}px ${BIG}`; for (const c of t) { const u = wide(c); if (pass) g.fillText(c, x + u / 2, 0); else g.strokeText(c, x + u / 2, 0); x += u; } g.font = `${px}px ${BIG}`; if (pass) g.fillText(unit, x + 2 + uw / 2, 0); else g.strokeText(unit, x + 2 + uw / 2, 0); }
    g.restore();
  }
  /* A title in one line, or in two as even as they can be, a little smaller if it has to.  What still does not
   * fit runs through its line (running), without stopping */
  const widthOf = (g, t, f) => { g.font = f; g.letterSpacing = "0px"; return g.measureText(t).width; };
  function lines(g, t) {
    for (const px of [14, 12.5]) {
      const f = `900 ${px}px ${SMALL}`;
      if (widthOf(g, t, f) <= FULL + 4) return { px, f, L: [t] };
      const a = t.includes(" ") ? t.split(" ") : [...t], by = t.includes(" ") ? " " : "";
      let best = null;
      for (let i = 1; i < a.length; i++) { const l = [a.slice(0, i).join(by), a.slice(i).join(by)], w = max(...l.map((x) => widthOf(g, x, f))); if (!best || w < best[1]) best = [l, w]; }
      if (best && best[1] <= FULL + 4) return { px, f, L: best[0] };
    }
    return { px: 14, f: `900 14px ${SMALL}`, L: [t], runs: true };
  }
  // the title and the difficulty by themselves: dy: how far from their place, a: how much they are seen
  function names(g, v, y, z, a, dy) {
    if (a <= 0) return;
    g.save(); g.globalAlpha *= a; g.translate(0, dy);
    const T = lines(g, v.title), at = places(v, y, T);
    if (!T.runs) T.L.forEach((x, i) => line(g, x, at[i], { font: T.f, size: T.px, fill: "#fff", show: 1, edge: 4 }));
    if (widthOf(g, v.chart, CHART) <= FULL + 4) line(g, v.chart, at[2], { font: CHART, size: 11, fill: SOFT, show: 1, edge: 3.5 });
    running(g, v, y, z, 0); g.restore();
  }
  const CHART = `700 11px ${SMALL}`, places = (v, y, T) => (T.L.length > 1 ? [y + 80, y + 80 + T.px + 1.5, y + 80 + (T.px + 1.5) * 2 + 1.5] : [y + 86, 0, y + 102]);
  const strips = new Map(), veil = canvas(1, 1);
  function strip(t, f, px, fill, z) {                          // a line that runs, written once
    const key = `${t}|${f}|${fill}|${z}`;
    let c = strips.get(key);
    if (c) return c;
    if (strips.size > 5) strips.delete(strips.keys().next().value);
    const w = widthOf(sheen.getContext("2d"), t, f), h = px * 1.7; c = canvas(Math.ceil((w + 6) * z), Math.ceil(h * z)); c.long = w; c.tall = h;
    const g = c.getContext("2d"); g.setTransform(z, 0, 0, z, 0, 0); g.font = f; g.textBaseline = "alphabetic"; g.lineJoin = "round"; g.strokeStyle = DARK; g.lineWidth = 4; g.strokeText(t, 3, px * 1.2); g.fillStyle = fill; g.fillText(t, 3, px * 1.2);
    strips.set(key, c);
    return c;
  }
  function running(g, v, y, z, t) {
    const T = lines(g, v.title), at = places(v, y, T), Q = [], WAIT = 1200, SPEED = 0.03, GAP = 30;       // WAIT: only once, to read how it starts
    if (T.runs) Q.push([v.title, T.f, 14, "#fff", at[0]]);
    if (v.chart && widthOf(g, v.chart, CHART) > FULL + 4) Q.push([v.chart, CHART, 11, SOFT, at[2]]);
    const u = max(0, t - WAIT), gone = SPEED * (u < 600 ? (u * u) / 1200 : u - 300), w = FULL + 8;        // it starts softly
    for (const [text, f, px, fill, top] of Q) {
      const c = strip(text, f, px, fill, z), go = gone % (c.long + GAP);
      veil.width = Math.round(w * z); veil.height = c.height;
      const k = veil.getContext("2d"); for (const o of [0, c.long + GAP]) k.drawImage(c, gone ? (3 - go + o) * z : Math.round((3 + o) * z), 0);
      k.globalCompositeOperation = "destination-in"; k.fillStyle = paint(k, 0, 0, veil.width, 0, [[0, 1 - min(1, gone / 8)], [0.08, 1], [0.9, 1], [1, 0]], (a) => `rgba(0,0,0,${a})`); k.fillRect(0, 0, veil.width, veil.height);
      g.drawImage(veil, CX - w / 2, top - px * 1.2, w, veil.height / z);
    }
  }
  // the dan a play is worth: its small letter, its name, and how far it is from the map's
  function level(g, p, y, show, z) {
    if (show <= 0) return;
    const d = p.lv, diff = p.diff, far = abs(diff) < 0.05 ? "=" : `${diff > 0 ? "+" : "−"}${abs(diff).toFixed(1)}`, name = d.name.toUpperCase();
    g.save(); g.globalAlpha *= show; g.letterSpacing = "0px"; g.textBaseline = "alphabetic"; g.textAlign = "left"; g.lineJoin = "round"; g.strokeStyle = DARK; g.lineWidth = 4;
    const f1 = `900 12px ${SMALL}`, f2 = `700 11px ${SMALL}`; g.font = f1; const w1 = g.measureText(name).width; g.font = f2; const w2 = g.measureText(far).width, mk = abs(d.mark) * 6.4, w = 17 + w1 + (mk ? mk + 2 : 0) + 6 + w2;
    let x = CX - w / 2; const c = emblem(d.emI, Math.round(18 * z)), e = (c.width / z); g.drawImage(c, x + 7 - e / 2, y - 4.5 - e / 2, e, e); x += 17;
    g.font = f1; g.strokeText(name, x, y); g.fillStyle = paint(g, x, 0, x + w1, 0, d.grad); g.fillText(name, x, y); x += w1 + 2;
    for (let i = 0; i < abs(d.mark); i++) { const q = x + i * 6.4 + 2.6, r = y - 7.4; g.fillStyle = DARK; g.fillRect(q - 3.6, r - 1.9, 7.2, 3.8); if (d.mark > 0) g.fillRect(q - 1.9, r - 3.6, 3.8, 7.2); g.fillStyle = d.grad[d.grad.length - 1][1]; g.fillRect(q - 2.6, r - 0.9, 5.2, 1.8); if (d.mark > 0) g.fillRect(q - 0.9, r - 2.6, 1.8, 5.2); }
    x += mk ? mk + 6 : 4; g.font = f2; g.strokeText(far, x, y); g.fillStyle = diff > 0.05 ? "#9df5b0" : diff < -0.05 ? "#ffb3a8" : "#fff"; g.fillText(far, x, y); g.restore();
  }
  /* the type of chart, the stars and the BPM: in one line, or the type over the other two when they do not fit */
  function foot(g, v, y, show) {
    const o = { font: `700 $px ${SMALL}`, size: 11, small: 9, fill: v.footFill || SOFT, show, edge: 3.5 }, cut = v.foot.indexOf(DOT);
    if (cut < 0 || widthOf(g, v.foot, `700 9px ${SMALL}`) <= FULL + 6) { line(g, v.foot, y + 58, o); return; }
    line(g, v.foot.slice(0, cut), y + 53, { ...o, font: `900 $px ${SMALL}`, size: 10.5, fill: v.footFill || "#fff" }); line(g, v.foot.slice(cut + DOT.length), y + 64, { ...o, size: 10.5 });
  }
  /* what is written.  v: { name, grad, sub, big: [figures, unit], foot, lv, diff, rows, title, chart }, one of what() */
  function words(g, v, y, rows, show, q, z) {
    const s = (at) => outExpo(part(show, at, 420)), sx = (1 + 0.1 * (q.punch || 0) + 0.018 * q.k) * (1 - (q.tight || 0)), white = clamp((q.punch || 0) * 1.1);
    line(g, v.name.toUpperCase(), y, { font: `$px ${BIG}`, size: 30, top: 38, fit: 1, fill: v.grad, show: s(0), sx, white, edge: 6 });
    line(g, v.sub.toUpperCase(), y + 16.5, { font: `900 11.5px ${SMALL}`, size: 11.5, track: 0.88, fill: v.subFill || "#fff", show: s(80), sx, edge: 4 });
    figures(g, v.big[0], v.big[1], y + 40, { size: v.big[1].length > 1 ? 19.5 : 23, show: s(150), sx });
    if (v.lv) level(g, v, y + 58, s(220), z); else if (v.foot && !(v.rows && rows > 1)) foot(g, v, y, s(220));
    if (rows < 2) return;
    if (v.rows) {                                             // the stages of a marathon, one under the other
      v.rows.forEach((r, i) => {
        const yy = y + 60 + i * min(15, 48 / max(1, v.rows.length - 1)), a = s(320 + i * 110); if (a <= 0) return;
        g.save(); g.globalAlpha *= a; g.translate(0, 6 * (1 - a)); g.textBaseline = "alphabetic"; g.lineJoin = "round"; g.strokeStyle = DARK; g.lineWidth = 3.5; g.letterSpacing = "0px";
        const put = (t, x, al, f, c) => { g.font = f; g.textAlign = al; g.strokeText(t, x, yy); g.fillStyle = c; g.fillText(t, x, yy); };
        put(`S${i + 1}`, 14, "left", `900 11px ${SMALL}`, "rgba(255,255,255,.6)"); put(r.acc === null ? "—" : `${r.acc.toFixed(2)}%`, 82, "right", `900 11.5px ${SMALL}`, "#fff");
        if (r.lv) { const c = emblem(r.lv.emI, Math.round(16 * z)), e = c.width / z; g.drawImage(c, 95 - e / 2, yy - 4 - e / 2, e, e); }
        if (r.acc === null) { g.restore(); return; }
        put(r.tier.word.split(" ").map((x) => x[0] + x.slice(1).toLowerCase())[0], 136, "right", `900 10px ${SMALL}`, r.tier.grad[1][1]); g.restore();
      });
      return;
    }
    if (v.named) return;                                      // they are there already
    const T = lines(g, v.title), at = places(v, y, T);
    if (!T.runs) T.L.forEach((x, i) => line(g, x, at[i], { font: T.f, size: T.px, fill: "#fff", show: s(270 + i * 50), edge: 4 }));
    if (widthOf(g, v.chart, CHART) <= FULL + 4) line(g, v.chart, at[2], { font: CHART, size: 11, fill: SOFT, show: s(350), edge: 3.5 });
  }

  /* Writing with a border around each letter is the dearest thing of an ordinary frame, and it says the same
   * for seconds: it is kept, and only drawn again when it changes */
  const kept = new Map();
  function written(g, v, y, rows, show, q, z, H) {
    if (show < 900 || (q.punch || 0) > 0.02 || q.tight) { words(g, v, y, rows, show, q, z); return; }
    const key = `${z}|${H}|${rows}|${v.name}|${v.grad[0][1]}|${v.sub}${v.subFill || ""}|${v.big}|${v.foot}|${v.lv ? v.lv.key + v.lv.mark + v.diff.toFixed(1) : ""}|${v.title}|${v.chart}|${v.rows ? v.rows.length : 0}`, w = Math.round(W * z), h = Math.round(H * z);
    let c = kept.get(key);
    if (!c) {
      if (kept.size > 3) { const [k, old] = kept.entries().next().value; kept.delete(k); c = old; } else c = canvas(w, h);
      c.width = w; c.height = h;
      const t = c.getContext("2d"); t.setTransform(z, 0, 0, z, 0, 0); words(t, v, y, rows, 1e6, { k: 0 }, z); kept.set(key, c);
    }
    const sx = 1 + 0.018 * q.k;
    g.drawImage(c, CX - CX * sx, 0, W * sx, H);
  }

  // ── the border is the song ───────────────────────────────────────────────
  /* round: a rounded rectangle from the middle of its top, clockwise, as points of the same length */
  const track = (x, y, w, h, r) => {
    const P = [], N = 6, arc = (cx, cy, a) => { for (let i = 0; i <= N; i++) { const v = a + (i / N) * (PI / 2); P.push([cx + cos(v) * r, cy + sin(v) * r]); } };
    P.push([x + w / 2, y]); arc(x + w - r, y + r, -PI / 2); arc(x + w - r, y + h - r, 0); arc(x + r, y + h - r, PI / 2); arc(x + r, y + r, PI); P.push([x + w / 2, y]);
    const L = [0]; for (let i = 1; i < P.length; i++) L.push(L[i - 1] + Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]));
    return { P, L, len: L[L.length - 1] };
  };
  const spot = ({ P, L, len }, u) => { const d = clamp(u) * len; let i = 1; while (i < L.length - 1 && L[i] < d) i++; const f = (d - L[i - 1]) / max(1e-6, L[i] - L[i - 1]), [a, b] = [P[i - 1], P[i]], x = lerp(a[0], b[0], f), y = lerp(a[1], b[1], f), n = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [x, y, -(b[1] - a[1]) / n, (b[0] - a[0]) / n]; };
  const along = (g, T, a, b) => { if (b <= a) return; const [x, y] = spot(T, a); g.beginPath(); g.moveTo(x, y); for (let i = 1; i < T.P.length; i++) { const u = T.L[i] / T.len; if (u > a && u < b) g.lineTo(...T.P[i]); } const e = spot(T, b); g.lineTo(e[0], e[1]); };
  function border(g, H, d, p, q, flat) {
    // flat: the line under the words, where there is no card
    const T = flat ? { P: [[CX - 58, flat], [CX + 58, flat]], L: [0, 116], len: 116 } : track(1.25, 1.25, W - 2.5, H - 2.5, 18.8), stages = p ? p.stages || [[0, 1]] : [[0, 1]], gap = stages.length > 1 ? (flat ? 2.2 : 4) / T.len : 0, live = max(q.k * 0.5, q.punch || 0), low = 1 - 0.75 * (q.dim || 0);
    g.save(); g.globalAlpha *= low;
    const ink = (a) => (flat ? paint(g, CX - 58, 0, CX + 58, 0, d.grad, (c) => rgba(lift(c, 0.3), a)) : paint(g, 0, 0, W, H, d.grad, (c) => rgba(lift(c, 0.3), a)));
    g.lineCap = "butt"; g.lineJoin = "round";
    if (!p) { along(g, T, 0, 1); g.lineWidth = 1.5; g.strokeStyle = ink(0.38 + 0.5 * live); g.stroke(); g.restore(); return; }
    stages.forEach(([a, b], i) => {
      const x = a + (i ? gap / 2 : 0), y = b - (i < stages.length - 1 ? gap / 2 : 0), own = p.done && p.done[i] ? p.done[i] : null;
      along(g, T, x, y); g.lineWidth = flat ? 5 : 2.5; g.strokeStyle = "rgba(5,5,12,.72)"; g.stroke(); g.lineWidth = flat ? 2.4 : 1.6; g.strokeStyle = "rgba(255,255,255,.2)"; g.stroke();
      if (p.at > x) { along(g, T, x, min(y, p.at)); g.lineWidth = flat ? 2.6 : 2.5; g.strokeStyle = own ? own.lv.grad[own.lv.grad.length - 1][1] : ink(1); g.stroke(); }
    });
    // each pause, where it was: its sign, always upright, in a round badge that stands on the border
    const mark = (u, big) => {
      const [x, y] = spot(T, u), d = (rr, c) => { g.beginPath(); g.arc(x, y, rr * big, 0, TAU); g.fillStyle = c; g.fill(); };
      g.save(); g.globalAlpha = 1; d(8, DARK); d(6.7, ICE); d(5.2, "#0d1a2b"); g.fillStyle = "#ffffff";
      for (const k of [-1, 1]) { g.beginPath(); g.roundRect(x + (k * 1.75 - 0.95) * big, y - 2.9 * big, 1.9 * big, 5.8 * big, 0.5 * big); g.fill(); }
      g.restore();
    };
    for (const u of p.pauses || []) mark(u, 1);
    if (p.paused) {                                           // while it lasts, a ring goes out of it
      const [x, y] = spot(T, p.at), u = (p.paused % 1000) / 1000; g.beginPath(); g.arc(x, y, 7.5 + 3.2 * outCubic(u), 0, TAU); g.lineWidth = 2 * (1 - u); g.strokeStyle = `rgba(168,220,255,${1 - u})`; g.stroke(); mark(p.at, 1 + 0.22 * exp(-(p.paused % 1000) / 150));
    }
    if (p.at > 0 && p.at < 1 && !p.paused) { const [x, y] = spot(T, p.at), r = 6.5 + 4 * q.k; g.globalCompositeOperation = "lighter"; g.fillStyle = glow(g, x, y, r, [[0, "rgba(255,255,255,1)"], [0.3, rgba(lift(d.col, 0.4), 0.7)], [1, rgba(d.col, 0)]]); g.fillRect(x - r, y - r, r * 2, r * 2); g.globalCompositeOperation = "source-over"; }
    g.restore();
  }

  function forget() { for (const c of [lens, shades, sprites, kept, strips]) c.clear(); mixed = null; sheen.width = sheen.height = veil.width = veil.height = 1; }

  /* what the card says now, from the state */
  function what(s) {
    const m = s.map, p = s.play, r = s.result, own = { title: m.title, chart: m.chart };
    if (r) return { ...own, name: r.tier.word, grad: r.tier.grad, sub: r.lv ? `played at ${r.lv.name}` : r.note || m.name, big: [r.acc > 0 ? r.acc.toFixed(2) : "--.--", r.unit || "%"], foot: r.foot || (r.pauses ? `${r.pauses} PAUSE${r.pauses > 1 ? "S" : ""}` : "NO PAUSES"), footFill: !r.foot && r.pauses ? ICE : SOFT, rows: r.rows };
    if (p) return { ...own, name: m.name, grad: m.grad, sub: p.paused ? "paused" : p.sub || m.sub, subFill: p.paused ? ICE : p.subFill || null, big: [p.acc.toFixed(2), "%"], lv: p.lv, diff: p.diff, foot: p.foot ?? m.foot, title: p.title || m.title, chart: p.chart || m.chart };
    return { ...own, name: m.name, grad: m.grad, sub: m.sub, big: [m.msd[0], ` ${m.msd[1]}`], foot: m.foot };
  }

  /* one frame.  s: {
   *   form, scale, bg, frame, t: the page's clock,
   *   map: what is seen, { name, sub, grad, col, emI, big, msd: [figures, unit], foot, title, chart },
   *   pic: { now, was, since }: pictures { im, light }, and how long ago one began to turn into the other,
   *   was / age: the last map that was open, and how long ago it was left;  from: the one before this, n: how many have
   *     gone by, turn: how long ago the last one came;  born: how long ago the dan is known, below 0 if it is not,
   *   beat, drop: see pose(),
   *   play: { age, acc, lv, diff, sub, foot, cut: since a stage changed, paused };  border: { at 0..1, pauses, paused, stages, done },
   *   result: { age, tier, acc, lv, pauses, foot, note, rows } } */
  const FOLD = 250, OPEN = 520;
  function draw(g, s) {
    const m = s.map, F = FORMS[s.form], H = F.h, z = s.scale, bg = s.bg && !F.only, w = Math.round(W * z), h = Math.round(H * z), r = s.result, p = r ? null : s.play;
    const age = s.was ? s.age : 1e9, turn = s.was ? s.turn : 1e9, nth = s.n || 1, born = s.was ? min(s.born, age - FOLD) : 1e9, coming = born < OPEN && !!s.was, q = pose(s);        // born: since the dan is known
    const clean = () => Object.assign(q, { n: 6, split: 0, ring: [], hot: 0, lead: 0, punch: 0, since: 1e9, iris: 0, core: 0, drain: null, dim: 0, jit: [0, 0], size: 1 });
    if (coming) {                                             // another map: it folds, turns into the next one and opens
      clean(); const a = part(age, 0, FOLD), click = nth - 1 + outExpo(part(turn, 0, 240)), soft = nth > 1 ? 0.4 : 1;                   // each map is a click of the tube, and many together do not flash
      q.turn = PI / 2 + age * 0.0009 + 1.5 * NOTCH * click; q.from = -age * 0.0006 - 0.42 * click; q.seam = 110 + 230 * soft * exp(-turn / 90); q.gain = (nth > 2 ? 0.76 : 0.82) + 0.26 * soft * exp(-turn / 110); q.m = smooth(a); q.zoom = lerp(1, 0.66, a) + 0.1 * exp(-turn / 120) * a; q.split = 0.035 * exp(-turn / 80) * a;
      if (born >= 0) { open(q, born, 0.8); q.gain = 0.76 + 0.3 * exp(-born / 140); q.size = 1 + 0.3 * exp(-born / 95) * cos(born / 110); q.punch = 0.7 * exp(-born / 120); }
    } else if (p && p.cut < 760) {                            // another stage: it folds and opens at once
      const v = p.cut; clean(); q.turn = PI / 2 + (v / 1000) * 1.4; q.from = -(v / 1000) * 0.8; q.seam = 120; q.gain = 0.86; q.n = 6; q.m = smooth(part(v, 0, 240)); q.zoom = lerp(1, 0.62, q.m); q.size = 1 - 0.1 * q.m;
      if (v >= 380) { open(q, v - 380, 0.7); q.gain = 0.76 + 0.25 * exp(-(v - 380) / 140); q.size = 1 + 0.2 * exp(-(v - 380) / 95) * cos((v - 380) / 110); q.punch = 0.5 * exp(-(v - 380) / 120); }
    } else if (r) {                                           // the mandala of the play: it comes with a turn, and goes on very slowly
      const v = r.age, w0 = min(v, 5200), n = r.tier.n, u = outExpo(part(v, 120, 700)); clean(); q.k = 0; q.n = max(1, n); q.m = n ? smooth(part(v, 0, 300)) : 0; q.turn = PI / 2 + (1 - u) * 1.8 + w0 * 0.00003; q.from = -0.6 - w0 * 0.00004; q.zoom = lerp(1, 0.66, q.m);
      q.seam = 70 + 200 * exp(-w0 / 400); q.gain = 0.78 + 0.35 * exp(-max(0, w0 - 120) / 260); q.split = v < 1600 ? 0.03 * exp(-v / 260) : 0; q.ring.push([(v - 120) * 0.34, 15, v > 120 ? 11 * exp(-(v - 120) / 320) : 0]); q.size = 1 + 0.26 * exp(-max(0, v - 160) / 100) * cos((v - 160) / 115) * (v > 160 ? 1 : 0); q.punch = v > 160 ? 0.8 * exp(-(v - 160) / 150) : 0;
    }
    const o = Math.round(PAD * z), raw = () => g.setTransform(1, 0, 0, 1, o, o), unit = () => g.setTransform(z, 0, 0, z, o, o);
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, g.canvas.width, g.canvas.height); unit(); g.save();
    // what is behind the mirrors: this picture, or the one before turning into it
    const P = s.pic, into = P.was ? part(P.since, 0, 150) : 1, src = (a, b) => (into >= 1 ? cover(P.now, a, b) : into <= 0 ? cover(P.was, a, b) : blend(cover(P.was, a, b), cover(P.now, a, b), smooth(into)));
    const busy = abs(q.m) > 0.002 || q.iris > 0, rings = q.ring.filter((x) => abs(x[2]) > 0.12 && x[0] - x[1] * 2.6 < 230), cy = CY * z;
    if (bg) {
      g.beginPath(); g.roundRect(0, 0, W, H, 20); g.clip();
      {
        raw();
        const zf = r && r.age > 5200 ? z : min(z, coming && nth > 2 ? 1 : 1.25), wf = Math.round(W * zf), hf = Math.round(H * zf);         // what folds is moving: fewer pixels are enough, and fewer yet while maps go by
        if (busy) { const c = src(wf, hf); g.drawImage(fold(c, wf, hf, wf / 2, CY * zf, { ...q, ring: rings.map((x) => x.map((v) => v * zf)), iris: q.iris * zf }), 0, 0, w, h); }
        else {
          const c = rings.length || into < 1 ? src(wf, hf) : cover(P.now, w, h), sc = q.k < 0.02 ? 1 : 1 + 0.02 * s.power * q.k * (0.4 + 0.6 * q.hot);
          g.imageSmoothingQuality = "low"; g.drawImage(rings.length || !c.cv ? ripple(c, wf, hf, wf / 2, CY * zf, rings.map((x) => x.map((v) => v * zf)), q.hot * q.k > 0.05 || q.split > 0.004) : c.cv, (w - w * sc) / 2, cy - cy * sc, w * sc, h * sc);
          if (q.gain < 1) { g.fillStyle = `rgba(6,5,14,${1 - q.gain})`; g.fillRect(0, 0, w, h); } else if (q.gain > 1) { g.globalCompositeOperation = "lighter"; g.globalAlpha = min(1, q.gain - 1); if (c.cv) g.drawImage(c.cv, 0, 0, w, h); g.globalAlpha = 1; g.globalCompositeOperation = "source-over"; }
        }
        unit();
      }
      // the letter and the words have to be read on any picture
      raw(); g.drawImage(shade(s.form, z, !F.rows && !!(p || r)), 0, 0); unit();
    }
    const now = { busy, size: 1, x: 0, y: 0, show: -1 }, known = !s.was || born >= 0, old = s.was && age < FOLD, who = r && r.lv ? r.lv : m;
    if (!F.only) {
      // light of the dan behind it, with each beat and each hit
      const a = (0.16 + 0.55 * q.k + 1.1 * (q.punch || 0)) * (known ? 1 : 0), full = 62 + 16 * q.k + 60 * (q.punch || 0), rad = bg ? full : min(full, 73);       // (without a card nothing hides its end)
      if (a > 0.02) { g.globalCompositeOperation = "lighter"; g.fillStyle = glow(g, CX, CY, rad, [[0, rgba(lift(who.col, 0.35 * (q.punch || 0)), 0.78 * min(1, a))], [1, rgba(who.col, 0)]]); g.beginPath(); g.arc(CX, CY, rad, 0, TAU); g.fill(); g.globalCompositeOperation = "source-over"; }
      const put = (k, size, alpha, x = 0, y = 0, rot = 0) => { if (!k.emI) return; const c = emblem(k.emI, Math.round((k.big || E) * z * 1.15)), d = (c.width / z / 1.15) * size; g.save(); g.globalAlpha = alpha; g.translate(CX + x + q.jit[0], CY + y + q.jit[1]); if (rot) g.rotate(rot); g.drawImage(c, -d / 2, -d / 2, d, d); g.restore(); };
      // without a card the picture is only in the glass: with the tension, with the hit, while a dan is worked out, and as the medal of a play
      const ink = (n, rr, o2) => eye(g, z, { n, r: rr, turn: q.turn, from: q.from, zoom: q.zoom, split: q.split, seam: q.seam, gain: max(0.95, q.gain), a: 1, hole: 0, rim: m.grad, src, ...o2 });
      const away = (v) => { const u = outCubic(part(v, 0, 420)); return { hole: u, a: 1 - part(v, 220, 200), flare: 1 - u }; };
      if (!bg) {
        if (r) { const n = r.tier.n, u = outBack(part(r.age, 120, 420)); if (n) ink(n, 69 * max(0, u), { rim: r.tier.grad, wide: 1.8 + n * 0.12, twice: n > 3 }); } else if (coming) { if (born >= 0) ink(6, 52 + 20 * outCubic(part(born, 0, 380)), away(born)); else if (age > 120) ink(6, 53 * outBack(part(age, 120, 260)) + 5 * exp(-turn / 90), { flare: exp(-turn / 110) }); } else if (p && p.cut < 820) ink(6, p.cut < 380 ? 62 * outBack(part(p.cut, 0, 300)) : 62 + 10 * outCubic(part(p.cut, 380, 380)), p.cut < 380 ? {} : away(p.cut - 380));
        else if (q.lead > 0) ink(q.n, lerp(EYE[q.step], EYE[q.step + 1], q.step ? outExpo(part(q.stepAge, 0, 240)) : outBack(part(q.stepAge, 0, 300))) - 1.6 * (q.stepAge / q.b) * (1 - q.hush), { m: 1, flare: q.flare - 0.4 });
        else if (q.since < 420) { const u = outCubic(part(q.since, 0, 260)); ink(6, 48 + 25 * u, { hole: part(q.since, 50, 300) ** 0.7, a: 1 - part(q.since, 260, 160), m: exp(-q.since / 90), zoom: lerp(0.55, 1, u), flare: 1.4 * (1 - u), gain: 1.25 }); } else if (q.hot > 0.05 && q.beat < 300) { const u = outCubic(q.beat / 300); g.save(); g.globalAlpha = 0.55 * q.hot * q.power * (1 - u); g.beginPath(); round(g, lerp(46, 73, u)); g.lineWidth = 3 - 2 * u; g.strokeStyle = lift(m.col, 0.4); g.stroke(); g.restore(); }
      }
      if (old) { const u = part(age, 0, 200); put(s.was, 1 - 0.75 * inCubic(u), 1 - part(age, 90, 110), 0, 0, 0.9 * inCubic(u)); } else if (known) {
        const turned = r && r.lv ? part(r.age, 120, 40) : 1, k = turned ? who : m, size = (bg ? q.size : 1 + (q.size - 1) * 0.6) * (1 + 0.095 * q.k) * (coming ? outExpo(part(born, 0, 160)) : r ? (r.age < 140 ? 1 - 0.7 * inCubic(part(r.age, 0, 140)) : 1) : 1);
        const e = q.since < 420 ? q.since : coming ? born : r ? r.age - 160 : 1e9;
        if (e >= 0 && e < 420) put(k, size * (1 + (bg ? 0.5 : 0.2) * outExpo(e / 420)), 0.34 * (1 - e / 420));
        put(k, size, 1);
        const sw = q.since < 700 ? part(q.since, 60, 520) : r ? part(r.age, 300, 620) : part(s.t % 7800, 0, 900), px = Math.round((k.big || E) * z);
        if (sw > 0 && sw < 1 && k.emI) { const d = (k.big || E) * size; g.drawImage(glossy(k.emI, px, sw, 0.62), CX - d / 2, CY - d / 2, d, d); }
        Object.assign(now, { size, x: q.jit[0], y: q.jit[1], show: coming ? born - 120 : r && r.lv ? r.age - 320 : 1e6 });
      } else if (age > 150) {                                 // working out the dan: a light that goes round, and jumps with each map
        const a = part(age, 150, 120), hit = exp(-turn / 110), rr = 21 + 7 * hit, v = age / 150; g.save(); g.globalAlpha = a; g.lineCap = "round";
        for (const [w1, c] of [[6, "rgba(6,5,14,.6)"], [2.6, "#ffffff"]]) { g.beginPath(); g.arc(CX, CY, rr, v, v + 1.9); g.lineWidth = w1; g.strokeStyle = c; g.stroke(); }
        g.globalCompositeOperation = "lighter"; g.fillStyle = glow(g, CX, CY, 15 + 16 * hit, [[0, "rgba(255,255,255,.95)"], [0.22, "rgba(255,255,255,.45)"], [1, "rgba(255,255,255,0)"]]); g.fillRect(CX - 34, CY - 34, 68, 68); g.restore();
      }
    }
    // the words, and how those of before leave: they close to the middle and the next ones open
    const y = F.only ? 38 : 178, since = r ? r.age - 200 : p ? p.age - 160 : s.was ? born - 60 : 1e6, say = what(s);
    if (F.rows) {
      const leave = r ? r.age : p ? p.age : 1e6, past = r ? what({ ...s, result: null, play: r.before || null }) : p ? what({ ...s, play: null }) : null;
      const write = (t, k) => {
        if (old) { t.save(); t.globalAlpha = 1 - part(age, 60, 130); words(t, { ...what({ map: s.was }), named: true }, y, F.rows, 1e6, { k: 0, tight: 0.3 * inCubic(part(age, 0, 190)) }, z); t.restore(); } else if (past && leave < 200) { t.save(); t.globalAlpha = 1 - part(leave, 60, 130); words(t, past, y, F.rows, 1e6, { k: 0 }, z); t.restore(); } else if (since > 0 && known) written(t, s.was && since < 900 ? { ...say, named: true } : say, y, F.rows, since, k, z, H);
      };
      {                                                        // they tighten with each beat, and the hit lets them go
        const T = F.only ? 0.17 : 0.09, S4 = [0, 0.3, 0.55, 0.8, 1];
        if (q.lead > 0) q.tight = T * lerp(S4[q.step], S4[q.step + 1], outBack(part(q.stepAge, 0, 220)));
        else if (F.only && q.since < 420) { const u = outExpo(q.since / 420); g.save(); g.globalAlpha = 0.4 * (1 - u); g.translate(CX, 0); g.scale(1 + 0.24 * u, 1); g.translate(-CX, 0); written(g, say, y, 1, 1e6, { k: 0 }, z, H); g.restore(); }
      }
      g.save(); g.globalAlpha *= 1 - (q.dim || 0); write(g, q);
      if (F.rows > 1 && s.was && since < 900) {                // the name of a map is known at once, and pushes the one before out
        const u = outCubic(part(turn, 0, 150)), last = nth > 1 ? s.from : s.was; if (u < 1) names(g, what({ map: last }), y, z, 1 - 1.5 * u, -10 * u); names(g, what({ map: m }), y, z, u, 10 * (1 - u));
      } else if (F.rows > 1 && known && since > 600 && !say.rows) { g.globalAlpha *= s.was ? 1 : part(since, 600, 300); running(g, say, y, z, s.run); }
      if (F.only && !known && age > 130) {                     // only words: a line that waits, with a light that goes to and fro
        const hit = exp(-turn / 110), hw = 40 + 16 * hit, x = CX + hw * sin(age / 170), y1 = y - 9; g.globalAlpha = part(age, 130, 120); g.lineCap = "round";
        for (const [w1, c] of [[7, DARK], [3, `rgba(255,255,255,${0.35 + 0.6 * hit})`]]) { g.beginPath(); g.moveTo(CX - hw, y1); g.lineTo(CX + hw, y1); g.lineWidth = w1; g.strokeStyle = c; g.stroke(); }
        g.globalCompositeOperation = "lighter"; g.fillStyle = glow(g, x, y1, 12, [[0, "rgba(255,255,255,1)"], [0.35, "rgba(255,255,255,.5)"], [1, "rgba(255,255,255,0)"]]); g.fillRect(x - 12, y1 - 12, 24, 24);
      }
      g.restore();
    } else if ((p || r) && since > 0) {    // only the picture: the accuracy, small, at its foot
      const a = outExpo(part(since, 0, 420));
      if (r) line(g, say.name, H - 12, { font: `$px ${BIG}`, size: 14, top: 14.5, fit: 1, fill: say.grad, show: a, edge: 5 }); else { g.save(); g.globalAlpha *= 1 - (q.dim || 0); figures(g, say.big[0], "%", H - 12, { size: 16, show: a }); g.restore(); }
    }
    g.restore();
    const line1 = H - 6, prog = r ? (r.play ? { ...r.play, at: 1 } : null) : s.border;
    // only words: two lights come to the middle, a step with each beat, and run away with the hit
    if (F.only && (q.lead > 0 || q.since < 260)) {
      const u = q.lead > 0 ? (q.close / 4) * 0.97 : 1 - outCubic(q.since / 260), a = q.lead > 0 ? 1 : 1 - q.since / 260, y1 = line1;
      for (const k of [-1, 1]) { const x = CX + k * 58 * (1 - u); g.globalAlpha = a; g.beginPath(); g.moveTo(CX + k * 58, y1); g.lineTo(x, y1); g.lineCap = "round"; g.lineWidth = 6; g.strokeStyle = DARK; g.stroke(); g.lineWidth = 3; g.strokeStyle = paint(g, CX - 58, 0, CX + 58, 0, m.grad, (c) => lift(c, 0.45)); g.stroke(); g.globalCompositeOperation = "lighter"; g.fillStyle = glow(g, x, y1, 9, [[0, "rgba(255,255,255,1)"], [0.35, rgba(lift(m.col, 0.4), 0.6)], [1, rgba(m.col, 0)]]); g.fillRect(x - 9, y1 - 9, 18, 18); g.globalCompositeOperation = "source-over"; }
      g.globalAlpha = 1;
    }
    if (s.frame) { if (bg || (prog && !F.only)) border(g, H, who, prog, q); else if (prog) border(g, H, who, prog, q, line1); }
    return now;
  }
  /* does the title or the difficulty of this map not fit?  Then its line runs */
  const runs = (m) => { const g = sheen.getContext("2d"); return !!lines(g, m.title).runs || widthOf(g, m.chart, CHART) > FULL + 4; };
  root.Kaleido = { W, PAD, CX, CY, E, FORMS, TIERS, stopsOf, draw, forget, runs, OPEN, SMALL, BIG };
})(window);
