/* What skins 13 and 14 do where the song drops: the whole card lives it, its picture,
 * its emblem and its text.  Four beats of tension, the hit, and the picture of the map
 * stays sharp and bright while the good part begins.  Shared by Pulse and Course.
 *
 *   cone   (13) the card is the speaker: the cone is sucked in and trembles, the drop
 *          pushes it out, and it goes on with every beat
 *   (after the hit the beats go on as they always do, each as strong as the last: the
 *   blow is over by the next one, and the picture swells as the page's own would)
 *   lap    (14) two lights run round the card, a sector with each beat, and the camera
 *          goes after them; where they meet everything takes off
 *
 *   const act = DropAct.create({ kind, hud, under, parts, look, picture, clock, now, offsetMs, kick })
 *       under: the canvas goes before it;  parts(): the pieces that move (.emb, .name, .bars and .ground
 *       tell which: the ground reaches the borders of the card, so it only sinks and leaps)
 *       look(): { cols: [[0..1, color]], dark, img }     the dan's colours, and its emblem
 *       picture(): the map's picture behind the card (Calc.card)
 *   act.setChart(p)  act.setAudio(p)     as the skin gets them
 *   act.step(now)        once per frame;  -> there is something going on
 *   act.planned()        there is a drop to wait for
 *   act.stop()           at once: another map, another layout, not seen
 *
 * Nothing depends on the user's picture being blurred: the tension has its own, out of
 * focus and with little colour, and the hit another, always sharp and brought to the same
 * light.  A map without a picture gets one made of its dan.  "Text only" has nothing
 * behind the text, so there the text does it all, and the emblem and the name of the
 * dan leave echoes.
 * Where the drops are: drops.js.  Settings > Music > Drop Effect.
 */
(function (root) {
  "use strict";
  const html = document.documentElement;
  const { abs, min, max, exp, sin, cos, PI, floor, round, hypot, sqrt } = Math;
  const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v), part = (v, a, l) => clamp((v - a) / l), smooth = (t) => t * t * (3 - 2 * t), lerp = (a, b, t) => a + (b - a) * t;
  const rnd = (n) => { const v = sin(n * 127.1 + 11.7) * 43758.5453; return v - floor(v); };
  const allowed = () => html.dataset.dropFx !== "off" && !html.classList.contains("reduce-motion");
  const bare = () => html.classList.contains("compat-transparent");               // "Text only"
  const cfg = (k, d) => { const v = parseFloat(getComputedStyle(html).getPropertyValue(k)); return Number.isFinite(v) ? v : d; };

  // ── colours ──────────────────────────────────────────────────────────────
  const WHITE = [255, 255, 255], BLACK = [2, 3, 8];
  const rgb = (c) => { if (c[0] === "#") { const n = parseInt(c.slice(1, 7), 16); return [n >> 16, (n >> 8) & 255, n & 255]; } return (String(c).match(/[\d.]+/g) || [255, 255, 255]).slice(0, 3).map(Number); };
  const css = (c, a = 1) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${clamp(a).toFixed(3)})`, mix = (a, b, t) => a.map((v, i) => lerp(v, b[i], t));
  // the dan's colours: 0 the middle of the card, 1 its sides
  function tone(c, t) { const s = c.cols; let i = 0; while (i < s.length - 2 && t > s[i + 1][0]) i++; const a = s[i], b = s[min(s.length - 1, i + 1)]; return mix(a[1], b[1], b[0] > a[0] ? clamp((t - a[0]) / (b[0] - a[0])) : 0); }
  function both(g, c, a, white) { const q = g.createLinearGradient(0, 0, c.w, 0); for (let i = 0; i <= 8; i++) q.addColorStop(i / 8, css(mix(tone(c, abs(i / 4 - 1)), WHITE, white), a)); return q; }

  // ── the parts of a picture ───────────────────────────────────────────────
  const LAST = 3;                                          // seconds, with the way back
  const fill = (g, c, col, a) => { if (a > 0.004) { g.fillStyle = css(col, a); g.fillRect(-1, -1, c.w + 2, c.h + 2); } };
  const pic = (g, c, im, z = 1, a = 1, dx = 0, dy = 0) => { if (a < 0.004) return; g.globalAlpha = a; g.drawImage(im, (c.w / 2) * (1 - z) + dx, (c.h / 2) * (1 - z) + dy, c.w * z, c.h * z); g.globalAlpha = 1; };
  // a colour that is the same in every frame is made once (c.kept), and shows as much as asked
  const kept = (c, name, make) => c.kept[name] || (c.kept[name] = make());
  function scrim(g, c, a) {
    g.fillStyle = kept(c, "scrim", () => { const q = g.createLinearGradient(0, 0, c.w, 0); q.addColorStop(0, css(c.dark, 0.80)); q.addColorStop(0.46, css(c.dark, 0.55)); q.addColorStop(1, css(c.dark, 0.74)); return q; });
    g.globalAlpha = clamp(a); g.fillRect(0, 0, c.w, c.h); g.globalAlpha = 1;
  }
  function light(g, c, a, size) {
    if (a < 0.01) return;
    const R = c.h * size;
    g.save(); g.translate(c.w / 2, c.h / 2); g.scale(c.w / c.h, 1); g.globalAlpha = clamp(a);
    g.fillStyle = kept(c, "light", () => { const q = g.createRadialGradient(0, 0, 0, 0, 0, R), t = tone(c, 0.4); q.addColorStop(0, css(mix(t, WHITE, 0.6))); q.addColorStop(0.45, css(t, 0.45)); q.addColorStop(1, css(t, 0)); return q; });
    g.fillRect(-R, -R, 2 * R, 2 * R); g.restore();
  }
  // the border's light with the beats, as the page's own (.px-light)
  function edges(g, c, a) {
    if (a < 0.01) return;
    g.save(); g.translate(c.w / 2, c.h / 2); g.scale(c.w * 0.74, c.h * 0.92); g.globalAlpha = clamp(a);
    g.fillStyle = kept(c, "edges", () => { const q = g.createRadialGradient(0, 0, 0.3, 0, 0, 1.35), t = mix(WHITE, tone(c, 0.5), 0.62); q.addColorStop(0, css(t, 0)); q.addColorStop(1, css(t, 1)); return q; });
    g.fillRect(-1, -1, 2, 2); g.restore();
  }
  const live = (d) => (d < 0 ? 0 : 1 - smooth(part(d, 1.7, 1.2)));        // the good part: sharp, and slowly as it was
  const spring = (t, w, f) => (t < 0 ? 1 : exp(-t * f) * cos(t * w));     // from 1 to 0, going past it
  const shake = (t, a) => (a < 0.05 ? [0, 0] : [(rnd(floor(t * 60) * 2 + 900) - 0.5) * a, (rnd(floor(t * 60) * 2 + 901) - 0.5) * a]);

  // Both answer, for a moment (d: seconds since the drop, < 0 before;  k: the tension,
  // 0..1;  c: the card), how the card is, what is drawn behind the text, what each piece
  // does and where the echoes of the text are ("Text only")

  // ── 13 · the speaker ─────────────────────────────────────────────────────
  function cone(d, k, c) {
    const { w, h } = c, tight = d < 0, pull = k ** 1.8, b = c.kick, f = live(d), P = c.power, on = tight ? 0 : smooth(part(d, 0.12, 0.2));        // on: the beats take over from the blow
    const hum = tight ? 0.045 * k ** 2.2 * sin(d * 2 * PI * 13) : 0;                  // it trembles before it lets go
    const deep = tight ? -0.46 * pull + hum : -0.50 * spring(d, 15, 7.5) + 0.24 * b * f;  // where the cone is, < 0: in
    const jit = shake(d + 9, tight ? 2.6 * k ** 3 : 8 * exp(-d * 6));
    const front = d * 2.7, wave = (r) => (tight ? 0 : exp(-(((r - front) / 0.20) ** 2)) * exp(-d * 2.2));
    const beat = 1 + c.swell * b * on, z = (r) => (1 + 0.04 * (tight ? 1 : f)) * beat + deep * max(0, 1 - r * r) * 0.85 + 0.42 * wave(r);
    return {
      fine: tight ? 0.55 : d < 0.7 ? 0.7 : 1,                                        // of its pixels: out of focus or so fast no one misses them
      key: d > 0.75 ? `${round(b * 220)}|${round(f * 220)}` : "",       // the same drawing as before
      hud: tight ? 1 - 0.05 * pull + hum * 0.15 : 1 + 0.014 * spring(d, 18, 5),
      draw(g) {
        const flat = d > 0.7, R = flat ? 1 : 9;                      // once the wave has left, the picture is one piece
        if (flat) { const Z = (1 + 0.04 * f) * beat; pic(g, c, c.sharp, Z); pic(g, c, c.soft, Z, 1 - f); }
        else {
          const im = tight ? c.tense : c.sharp, early = tight ? 1 - smooth(min(1, k * 2.2)) : 0;
          g.save(); g.translate(w / 2 + jit[0], h / 2 + jit[1]);
          for (let i = R; i >= 1; i--) {                             // rings of the picture, each at its depth
            const r = i / R, Z = z(r), e = r * 1.45 * (1 + 0.10 * wave(r));
            g.save();
            if (i < R) { g.beginPath(); g.ellipse(0, 0, (w / 2) * e, (h / 2) * e, 0, 0, 7); g.clip(); }
            g.drawImage(im, (-w / 2) * Z, (-h / 2) * Z, w * Z, h * Z);
            g.restore();
          }
          if (early > 0.004) { const Z = z(0.4); g.globalAlpha = early; g.drawImage(c.soft, (-w / 2) * Z, (-h / 2) * Z, w * Z, h * Z); }
          if (!tight && d < 0.26) for (const s of [0.16, 0.34]) { g.globalAlpha = 0.42 * (1 - d / 0.26); const Z = z(0.5) + s * exp(-d * 5); g.drawImage(im, (-w / 2) * Z, (-h / 2) * Z, w * Z, h * Z); }         // the dash
          g.globalAlpha = 1;
          // the light on the cone: its slopes, dark on the way in and bright on the way out
          const q = g.createRadialGradient(0, 0, 0, 0, 0, 1.45);
          for (let i = 0; i <= 14; i++) {
            const r = (i / 14) * 1.45, up = (z(r - 0.07) - z(r + 0.07)) * 2.6, pit = max(0, -deep) * max(0, 1 - r) * 1.5 + (tight ? 0.75 * pull * smooth(part(r, 0.5, 0.9)) : 0);
            const v = up - pit; q.addColorStop(i / 14, v > 0 ? css(mix(tone(c, r), WHITE, 0.55), min(0.5, v)) : css(BLACK, min(tight ? 0.9 : 0.42, -v)));
          }
          g.scale(w / 2, h / 2); g.fillStyle = q; g.fillRect(-1.2, -1.2, 2.4, 2.4); g.restore();
        }
        scrim(g, c, tight ? 1 - 0.15 * k : lerp(1, 0.52, f) * (1 - 0.42 * P * b * on)); edges(g, c, tight ? 0 : 0.8 * P * b * on);
        light(g, c, tight ? 0 : 0.8 * exp(-d * 7), 0.8);
      },
      el(e) {
        const r = min(1.1, hypot(e.x, e.y * 0.4)), m = c.bare ? 1.25 : 1;
        if (e.bars) return { sy: tight ? 1 - 0.9 * k : 1 + 0.6 * exp(-d * 2.6) + 0.15 * b, o: tight ? 1 - 0.5 * k : 1 };
        if (tight) return { x: (-e.x * w) / 2 * 0.20 * pull + jit[0], y: (-e.y * h) / 2 * 0.20 * pull + jit[1], s: 1 - 0.22 * pull * m + hum, o: e.emb ? 1 : 1 - (c.bare ? 0.45 : 0.62) * pull };
        const back = spring(d, 15, 7.5), out = (0.13 * wave(r) + 0.03 * b * f) * (1 - r) - 0.20 * back * (back > 0 ? 1 : max(0, 1 - r));        // (never past the edge)
        return { x: (e.x * w) / 2 * out + jit[0], y: (e.y * h) / 2 * out + jit[1], s: 1 - 0.22 * back * m + (e.emb ? 0.18 : 0.12) * wave(r) * m + (e.emb ? 0 : 0.025 * b * f), o: 1 };
      },
      echo(i) {                                                     // each one leaves a little later, and again with the beats
        const t = d - i * 0.085;
        if (t < 0) return null;
        const o = 0.6 * (1 - smooth(part(t, 0, 0.55))), v = 0.34 * b * (i ? 0.5 : 1) * (d > 0.5 ? 1 : 0);
        return o > v ? { s: 0.95 * (1 - exp(-t * 3.4)), o } : { s: (0.14 + 0.14 * i) * (1.2 - c.kick), o: v };
      },
    };
  }

  // ── 14 · the last lap ────────────────────────────────────────────────────
  // a rounded frame, by its length from the middle of the bottom (0) to the top (1)
  function track(w, h, ins, R) {
    const x1 = w - ins, y0 = ins, y1 = h - ins, cx = w / 2, L = [x1 - R - cx, (PI / 2) * R, y1 - y0 - 2 * R, (PI / 2) * R, x1 - R - cx], sum = L.reduce((a, b) => a + b);
    return (t) => {
      let s = clamp(t) * sum;
      if (s <= L[0]) return [cx + s, y1, 0, -1]; s -= L[0];
      if (s <= L[1]) { const a = s / R; return [x1 - R + sin(a) * R, y1 - R + cos(a) * R, -sin(a), -cos(a)]; } s -= L[1];
      if (s <= L[2]) return [x1, y1 - R - s, -1, 0]; s -= L[2];
      if (s <= L[3]) { const a = s / R; return [x1 - R + cos(a) * R, y0 + R - sin(a) * R, -cos(a), sin(a)]; } s -= L[3];
      return [x1 - R - s, y0, 0, 1];
    };
  }
  const SECTOR = [0, 0.12, 0.31, 0.58, 1];                 // where the lights are on each beat: every sector is longer
  function lap(d, k, c) {
    const { w, h } = c, s0 = h / 176, tight = d < 0, f = live(d), b = c.kick, P = c.power, on = tight ? 0 : smooth(part(d, 0.12, 0.2)), jit = shake(d + 9, tight ? 3.2 * k ** 3 : 8 * exp(-d * 5.5));
    const n = min(3, floor(k * 4)), u = k * 4 - n, p = tight ? lerp(SECTOR[n], SECTOR[n + 1], u ** 1.25) : 1, past = exp(-u * 4);      // past: a sector just done
    const speed = tight ? 0.16 * k ** 3 : 0.66 * exp(-d * 6), at = track(w, h, 2.5 * s0, 11);
    function run(g, a, z, op) {                                      // a light from a to z, and the same on the other side
      const N = 24;
      if (abs(z - a) < 0.003 || op < 0.01) return;
      for (const [lw, o, wh] of [[15, 0.08, 0], [8, 0.16, 0.1], [3.4, 1, 0.85]]) for (let i = 0; i < N; i++) {
        const v = (i + 1) / N, A = at(lerp(a, z, i / N)), M = at(lerp(a, z, (i + 0.5) / N)), B = at(lerp(a, z, v)), far = round(24 * abs(M[0] - w / 2) / (w / 2)), pale = round(24 * wh * v);
        g.strokeStyle = kept(c, `${far}|${pale}`, () => css(mix(tone(c, far / 24), WHITE, pale / 24))); g.globalAlpha = clamp(op * o * v ** 1.5); g.lineWidth = lw * s0 * (0.4 + 0.6 * v);
        for (const m of [0, 1]) { const X = (q) => (m ? w - q[0] : q[0]); g.beginPath(); g.moveTo(X(A), A[1]); g.lineTo(X(M), M[1]); g.lineTo(X(B), B[1]); g.stroke(); }
      }
      g.globalAlpha = 1;
    }
    return {
      key: d > 1.15 ? `${round(b * 220)}|${round(f * 220)}|${round(exp(-d * 2.4) * 160)}|${round(exp(-d * 7) * 700)}` : "",
      hud: tight ? 1 - 0.045 * k ** 2 + 0.006 * past * (n > 0 ? 1 : 0) : 1 + 0.015 * spring(d, 20, 5.5),
      draw(g) {
        if (!c.bare) {
          if (tight) {
            const z = 1.02 + 0.50 * k ** 2 + 0.035 * past * k, m = speed > 0.02 ? 4 : 1, early = 1 - smooth(min(1, k * 2.2));
            for (let i = 0; i < m; i++) pic(g, c, c.tense, z * (1 + (speed * i) / m), 1 / (i + 1), jit[0], jit[1]);
            pic(g, c, c.soft, z, early, jit[0], jit[1]);
            fill(g, c, BLACK, 0.62 * k ** 1.6); scrim(g, c, 1 - 0.35 * k);
          } else {
            const z = (1 + 0.03 * f) * (1 + c.swell * b * on) + 0.62 * exp(-d * 7), m = speed > 0.02 ? (d < 0.4 ? 7 : 4) : 1;
            for (let i = 0; i < m; i++) pic(g, c, c.sharp, z * (1 + (speed * i) / m), 1 / (i + 1), jit[0], jit[1]);        // the picture itself, nearer and nearer
            pic(g, c, c.soft, z, 1 - f); scrim(g, c, lerp(1, 0.52, f) * (1 - 0.42 * P * b * on)); edges(g, c, 0.8 * P * b * on * (1 - f)); light(g, c, 0.62 * exp(-d * 6), 0.85);
          }
        }
        g.lineCap = "butt"; g.lineJoin = "round";
        if (tight) {
          for (let i = 1; i < 4; i++) {                              // the marks of the sectors: they light up as they are passed
            const q = at(SECTOR[i]), done = i <= n, o = done ? (i === n ? lerp(0.6, 1, past) : 0.6) : 0.22 * smooth(min(1, k * 6)), len = (done && i === n ? 9 + 8 * past : 9) * s0;
            g.strokeStyle = css(mix(tone(c, abs(q[0] - w / 2) / (w / 2)), WHITE, done ? 0.5 : 0.7), o); g.lineWidth = 2.6 * s0;
            for (const m of [1, -1]) { const x = w / 2 + m * (q[0] - w / 2); g.beginPath(); g.moveTo(x, q[1]); g.lineTo(x + m * q[2] * len, q[1] + q[3] * len); g.stroke(); }
          }
          run(g, max(0, p - 0.08 - 0.34 * k), p, min(1, k * 8));
          return;
        }
        // the frame lights up behind them on their way back, and goes on with the beats
        const o = (exp(-d * 2.4) + 0.95 * b * on) * f, back = 1 - (1 - clamp(d / 0.42)) ** 2, fr = new Path2D(); fr.roundRect(2 * s0, 2 * s0, w - 4 * s0, h - 4 * s0, 11);
        g.strokeStyle = kept(c, "frame", () => both(g, c, 1, 0));
        for (const [lw, a] of [[20, 0.06], [13, 0.08], [7.5, 0.14]]) { g.lineWidth = lw * s0; g.globalAlpha = clamp(a * min(1.2, o)); g.stroke(fr); }
        g.globalAlpha = 1;
        g.lineWidth = 3 * s0; g.strokeStyle = both(g, c, min(1, o), 0.6 * exp(-d * 3)); g.stroke(fr);
        run(g, min(1, 1 - back + 0.30 * (1 - back) + 0.06), 1 - back, 1 - smooth(part(d, 0.30, 0.2)));
      },
      el(e) {
        const m = c.bare ? 1.5 : 1;
        if (e.ground) return tight ? { sy: 1 - 0.55 * k ** 2 + 0.10 * past * k * (n > 0 ? 1 : 0), o: 1 - 0.35 * k ** 1.5 } : { sy: 1 + 0.26 * exp(-d * 5.5) * cos(d * 9) + 0.05 * b * f, o: 1 };
        if (tight) { const q = k ** 2 - 0.10 * past * k * (n > 0 ? 1 : 0); return { x: (-e.x * w) / 2 * 0.10 * q + jit[0], y: (-e.y * h) / 2 * 0.10 * q + jit[1], s: 1 - 0.13 * q * m, o: e.emb ? 1 : 1 - (c.bare ? 0.4 : 0.55) * k ** 1.5 }; }
        const q = exp(-d * 5.5) * cos(d * 9); return { x: (e.x * w) / 2 * 0.03 * q + jit[0], y: (e.y * h) / 2 * 0.08 * q + jit[1], s: 1 + 0.24 * q * m + (e.emb ? 0 : 0.025 * b * f), o: min(1, 0.8 + d * 4) };
      },
      echo(i) { if (tight) return null; const q = exp(-d * 4.2); return { s: (0.45 + 0.55 * i) * q, o: (0.62 - 0.22 * i) * (1 - smooth(part(d, 0.05, 0.5))) }; },         // it comes from the camera
    };
  }
  const KINDS = { cone, lap };

  function create(o) {
    const at = KINDS[o.kind], hud = o.hud, cv = document.createElement("canvas"), g = cv.getContext("2d");
    cv.className = "drop-act"; cv.setAttribute("aria-hidden", "true"); cv.hidden = true; cv.width = cv.height = 0;
    o.under.before(cv);
    let list = [], chart = null, audio = null, img = null, c = null, made = null, parts = [], echoes = [], D = 1;
    let cur = null, from = 0, off = 0, drawn = "";          // the drop going on, when its tension began, and since when it is leaving
    const beatAt = (ms) => { let len = 500; for (const [t, l] of (chart && chart.timing) || []) if (+t <= ms + 5 && +l > 0) len = +l; return len; };
    // four beats, or the two or eight that last about as much
    const leadOf = (q) => { let l = (beatAt(q.ms) * 4) / (o.clock.speed || 1); if (!(l > 0)) return 1.6; while (l < 1150) l *= 2; while (l > 2400) l /= 2; return l / 1000; };
    const since = (q) => ((o.now() - q.ms) / (o.clock.speed || 1) + 12 - o.offsetMs()) / 1000;           // 12: it is on the screen a frame later
    const replan = () => { list = root.Drops.plan(chart, audio); };

    // ── what it needs, made while nothing moves ────────────────────────────
    const canvas = (w, h) => { const q = document.createElement("canvas"); q.width = max(2, round(w)); q.height = max(2, round(h)); return q; };
    function base(k) {                                      // the picture as the style sheet places it
      const q = canvas(c.w * k, c.h * k), x = q.getContext("2d", { willReadFrequently: true }), W = q.width, H = q.height;
      x.fillStyle = css(c.dark); x.fillRect(0, 0, W, H);
      return [q, x, (filter) => {
        x.filter = filter;
        if (img) { const e = 24 * k, s = max((W + e * 2) / img.naturalWidth, (H + e * 2) / img.naturalHeight), iw = img.naturalWidth * s, ih = img.naturalHeight * s; x.drawImage(img, (W - iw) / 2, (H - ih) / 2, iw, ih); }
        else {                                              // no picture: one made of the dan, its colours and its emblem
          for (const [px, r, a, t] of [[0.5, 0.95, 0.85, 0], [0.10, 0.7, 0.65, 0.75], [0.90, 0.7, 0.65, 0.75]]) { const R = r * H, y = x.createRadialGradient(px * W, H * 0.55, 0, px * W, H * 0.55, R); y.addColorStop(0, css(tone(c, t), a)); y.addColorStop(1, css(tone(c, t), 0)); x.fillStyle = y; x.fillRect(0, 0, W, H); }
          const em = c.img; if (em && em.naturalWidth) { const s = H * 1.5; x.globalAlpha = 0.5; x.drawImage(em, (W - s) / 2, (H - s) / 2, s, s); x.globalAlpha = 1; }
        }
        x.filter = "none";
      }];
    }
    const STEPS = [
      () => { const b = cfg("--cfg-blur", 12), k = b >= 5 ? 0.5 : min(1.5, D); const [q, , paint] = base(k); paint(`blur(${(b * k).toFixed(1)}px) brightness(${cfg("--cfg-brightness", 0.82)}) saturate(1.1)`); c.soft = q; },
      () => { const b = max(cfg("--cfg-blur", 12), 9) * 0.5; const [q, , paint] = base(0.5); paint(`blur(${b.toFixed(1)}px) brightness(${(0.72 * min(1, cfg("--cfg-brightness", 0.82) + 0.1)).toFixed(2)}) saturate(.35)`); c.tense = q; },
      () => {                                               // dark and pale pictures come out alike
        let l = 0.42;
        try { const [q, x, paint] = base(24 / c.w); paint("none"); const p = x.getImageData(0, 0, q.width, q.height).data; l = 0; for (let i = 0; i < p.length; i += 4) l += (0.2126 * p[i] + 0.7152 * p[i + 1] + 0.0722 * p[i + 2]) / 255 / (p.length / 4); drop(q); } catch (_) { }
        const [q, , paint] = base(min(1.5, max(1, D))); paint(`brightness(${clamp(0.40 / max(0.02, l), 0.78, 1.65).toFixed(2)}) saturate(1.3) contrast(1.06)`); c.sharp = q;
      },
    ];
    // copies of the emblem and the name: only for "Text only", where nothing else can show the hit
    function echoOf() {
      const list = [];
      for (const e of parts) {
        if (!e.emb && !e.name) continue;
        const q = e.el.cloneNode(true); q.classList.add("drop-echo"); q.setAttribute("aria-hidden", "true"); q.removeAttribute("id"); q.querySelectorAll("[id]").forEach((x) => x.removeAttribute("id"));
        // a canvas is copied without what is drawn on it
        const A = [e.el, ...e.el.querySelectorAll("*")], B = [q, ...q.querySelectorAll("*")]; A.forEach((a, i) => { if (a.tagName === "CANVAS" && a.width > 1) { B[i].width = a.width; B[i].height = a.height; B[i].getContext("2d").drawImage(a, 0, 0); } });
        const cs = getComputedStyle(e.el); q.style.cssText += `;position:absolute;grid-area:auto;margin:0;left:${e.l}px;top:${e.t}px;width:${e.w}px;height:${e.h}px;font-size:${cs.fontSize};visibility:hidden`;
        o.under.before(q); list.push({ el: q, far: e.emb ? 1 : 0.3 });
      }
      return list;
    }
    function prepare(all) {                                 // a step each time, or all of them
      if (!c) {
        const w = hud.clientWidth, h = hud.clientHeight; if (!w || !h) return false;
        const look = o.look(), b = hud.getBoundingClientRect(), Z = b.width / w || 1;
        c = { w, h, bare: bare(), kick: 0, power: 0, swell: 0, kept: {}, cols: look.cols.map(([t, v]) => [t, rgb(v)]), dark: rgb(look.dark), img: look.img }; made = 0;
        D = min(1.5, root.devicePixelRatio || 1, sqrt(250000 / (w * h)));
        parts = o.parts().filter((e) => e.el && e.el.offsetWidth).map((e) => { const r = e.el.getBoundingClientRect(), l = (r.left - b.left) / Z, t = (r.top - b.top) / Z, W = r.width / Z, H = r.height / Z; return { ...e, l, t, w: W, h: H, x: ((l + W / 2) / w) * 2 - 1, y: ((t + H / 2) / h) * 2 - 1 }; });
        if (!all) return false;
      }
      if (c.bare) { if (!echoes.length) { echoes = [echoOf(), echoOf()]; if (!all) return false; } return true; }
      const p = o.picture();
      if (p.loading) return false;
      img = p.image;
      while (made < STEPS.length) { STEPS[made++](); if (!all) return false; }
      return true;
    }
    // a canvas left behind keeps its memory until the browser cleans up, which can be
    // several drops later: made of nothing, it gives it back now
    const drop = (q) => { if (q) q.width = q.height = 0; };
    function free() { for (const q of [c.soft, c.tense, c.sharp]) drop(q); c = null; made = null; img = null; parts = []; for (const l of echoes) for (const e of l) e.el.remove(); echoes = []; }

    function stop() {
      if (cur) {
        cur = null; off = 0; drawn = ""; cv.hidden = true; cv.width = cv.height = 0;
        hud.style.transform = ""; card.transform = stage.opacity = ""; hud.classList.remove("covered");
        for (const e of parts) { const s = e.el.style; s.transform = s.opacity = s.willChange = s.transformOrigin = ""; }
      }
      if (c) free();
    }
    function begin(q, d) {
      cur = q; from = d; off = 0;
      cv.hidden = false;
      for (const e of parts) { e.el.style.willChange = "transform, opacity"; if (e.bars || e.ground) e.el.style.transformOrigin = "50% 100%"; }
    }
    // a piece that grows does not leave the card: it goes to the other side, or grows less
    function inside(at, size, room, move, s) {
      const a = min(at, 5), z = max(at + size, room - 5), k = min(s, (z - a) / size), mid = at + size / 2;
      return [clamp(mid + move, a + (size * k) / 2, z - (size * k) / 2) - mid, k];
    }
    // only what changed: the browser works out again, and leaves behind, each style written
    function write(e, name, value) { if (e[name] !== value) { e[name] = value; e.el.style[name] = value; } }
    const card = { el: hud }, stage = { el: cv };
    function draw(d, m) {                                   // m: how much of it, 1..0 when it is cut short
      const k = d < 0 ? clamp((d - from) / -from) : 1, M = at(d, k, c), f = D * (M.fine || 1), W = round(c.w * f);
      const paints = !c.bare || o.kind === "lap";
      if (paints && cv.width !== W) { cv.width = W; cv.height = round(c.h * f); drawn = ""; }
      if (paints && (!M.key || M.key !== drawn)) {      // between two beats nothing moves: it is there already
        g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, cv.width, cv.height); g.setTransform(cv.width / c.w, 0, 0, cv.height / c.h, 0, 0);
        g.save(); M.draw(g); g.restore(); drawn = M.key || "";
      }
      const seen = m * min(1, (d - from) / 0.12, (LAST - d) / 0.3);
      write(stage, "opacity", seen.toFixed(3));
      hud.classList.toggle("covered", !c.bare && seen > 0.999);                   // the background is not drawn under it
      write(card, "transform", `scale(${lerp(1, M.hud, m).toFixed(4)})`);
      for (const e of parts) {
        const q = M.el(e); let s = q.s ?? 1, x = q.x || 0, y = q.y || 0;
        if (!e.emb && !e.bars && s > 1) { let r = inside(e.l, e.w, c.w, x, s); s = r[1]; x = r[0]; r = inside(e.t, e.h, c.h, y, s); y = r[0]; }
        write(e, "transform", `translate(${(x * m).toFixed(2)}px, ${(y * m).toFixed(2)}px) scale(${lerp(1, s, m).toFixed(4)}, ${lerp(1, s * (q.sy ?? 1), m).toFixed(4)})`); write(e, "opacity", lerp(1, clamp(q.o ?? 1), m).toFixed(3));
      }
      echoes.forEach((l, i) => { const q = M.echo(i), v = q && q.o * m > 0.01; for (const e of l) { write(e, "visibility", v ? "visible" : "hidden"); if (v) { write(e, "transform", `scale(${(1 + q.s * e.far).toFixed(4)})`); write(e, "opacity", (q.o * m).toFixed(3)); } } });
    }
    // (not asked in every frame: that makes the browser work the whole page out twice)
    new ResizeObserver(() => { if (c && (hud.clientWidth !== c.w || hud.clientHeight !== c.h)) stop(); }).observe(hud);
    return {
      stop,
      setChart(p) { chart = p; if (!p) audio = null; stop(); replan(); },
      setAudio(p) { audio = p && Array.isArray(p.energy) ? { energy: p.energy, step: Number(p.step_ms) || 100 } : null; replan(); },
      planned: () => list.length > 0 && allowed(),
      waiting: () => allowed() && !!chart && !!chart.available && !audio && !(chart.kiai || []).length,         // for the song to be heard
      get list() { return list; },
      step(now) {
        if (!list.length && !cur && !c) return false;
        if (!allowed()) { stop(); return false; }
        if (c && bare() !== c.bare) stop();
        const on = root.Drops.heard(o.clock);
        let q = null, d = 0;
        if (on) for (const x of list) { const v = since(x), l = leadOf(x); if (v >= -l - 2.5 && v < LAST) { q = x; d = v; if (v < 0 || cur && cur.ms === x.ms) break; } }
        if (cur && (!q || q.ms !== cur.ms)) {               // paused, or the song jumped
          if (!off) { off = now; }
          const m = 1 - (now - off) / 200; if (m <= 0 || on && q) { stop(); return true; }
          draw(cur.d, m); return true;
        }
        if (cur && d > LAST - 0.03) { stop(); return true; }
        if (cur) { off = 0; cur.d = d; c.kick = o.kick(); c.power = root.BeatGrid.bgPower(); c.swell = root.BeatGrid.swells(c.power); draw(d, 1); return true; }
        if (!q || d > -0.35) { if (c && !q) free(); return false; }        // too late for a tension: it is left out
        const l = leadOf(q); if (!prepare(d >= -l)) return false;
        if (d < -l) return false;
        begin({ ...q, d }, max(-l, d)); draw(d, 1); return true;
      },
    };
  }
  root.DropAct = { KINDS, LAST, create };
})(window);
