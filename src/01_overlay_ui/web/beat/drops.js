/* The drops of the song: a puff of dots from the bottom edge.  A short burst
 * that brakes at once, then the dots float up slowly and fade.  Shared by Pulse
 * (ui-13) and Course (ui-14).
 *
 *   const drops = Drops.create({ before, look, offsetMs, onDrop, wake })
 *   drops.setChart(p)     the chart's timeline (__danSkinCourse), or null
 *   drops.setAudio(p)     the song's energy (__danSkinEnvelope)
 *   drops.step(ms, play)  once per frame: the song's time, and if it is a play
 *   drops.active()        dots in the air: the skin's loop has to go on
 *   drops.fire(strength)  a drop now;  drops.pop(x, y, r): a small one, anywhere
 *
 * Where: the mapper marks the loud parts (kiai), and osu! fires where each one
 * starts.  Few charts have them, so the others are searched: the bars where the
 * song's energy and the notes jump together (find()).
 * Settings > Music > Drop Sparks.  The canvas has no memory while it is empty.
 */
(function (root) {
  "use strict";
  const html = document.documentElement;
  const MIN_GAP_MS = 4000, LATE_MS = 260;
  const moves = () => !html.classList.contains("reduce-motion");
  const allowed = () => html.dataset.dropFx !== "off" && moves();
  const rnd = (a, b) => a + Math.random() * (b - a);

  // ── where the song drops ─────────────────────────────────────────────────
  const FIND = { long: 8000, near: 2000, apart: 15000, min: 0.8, rel: 0.75 };
  function sums(v) { const c = new Float64Array(v.length + 1); for (let i = 0; i < v.length; i++) c[i + 1] = c[i] + v[i]; return c; }
  function find(p, audio) {
    const notes = Array.isArray(p.nps) ? p.nps : [], grid = Array.isArray(p.timing) ? p.timing : [];
    if (notes.length < 100 || !grid.length || !audio || !audio.energy || audio.energy.length < 100) return [];
    let mean = 0, dev = 0;
    for (const v of notes) mean += v / notes.length;
    for (const v of notes) dev += (v - mean) ** 2 / notes.length;
    dev = Math.sqrt(dev) || 1;
    // both curves in deviations from their own average
    const E = sums(audio.energy), N = sums(notes), eStep = audio.step, nStep = Number(p.step_ms) || 100;
    const avg = (c, step, a, b) => {
      const n = c.length - 1, i = Math.min(n - 1, Math.max(0, Math.floor(a / step))), j = Math.min(n, Math.max(i + 1, Math.floor(b / step)));
      return (c[j] - c[i]) / (j - i);
    };
    const jump = (c, step, t) => {
      const after = avg(c, step, t, t + FIND.long);
      return 0.5 * (after - avg(c, step, t - FIND.long, t)) + 0.3 * (avg(c, step, t, t + FIND.near) - avg(c, step, t - FIND.near, t)) + 0.35 * after;
    };
    const first = p.first_ms + 6000, last = p.last_ms - 8000, starts = p.marathon ? (p.stages || []).map((s) => s.start) : [];
    const found = [];
    grid.forEach(([t0, beat], k) => {
      let bar = beat * 4;
      const end = Math.min(last, k + 1 < grid.length ? grid[k + 1][0] - 1 : last);
      if (!(bar >= 10 && bar < 60000)) return;
      while (bar < 900) bar *= 2;
      while (bar > 4000) bar /= 2;
      for (let t = t0 + Math.max(0, Math.ceil((first - t0) / bar)) * bar; t < end; t += bar) {
        if (starts.some((s) => Math.abs(t - s) < 3000)) continue;       // a marathon's stage begins: not a drop
        const nj = jump(N, nStep, t);
        found.push({ ms: t, v: 0.625 * jump(E, eStep, t) / 100 + 0.375 * (nj - 0.35 * mean) / dev });
      }
    });
    found.sort((a, b) => b.v - a.v);
    const out = [], most = Math.max(3, Math.round((p.last_ms - p.first_ms) / 80000));
    for (const f of found) {
      if (out.length >= most || f.v < FIND.min || f.v < FIND.rel * found[0].v) break;
      if (out.every((o) => Math.abs(o.ms - f.ms) > FIND.apart)) out.push(f);
    }
    return out.map((o) => o.ms).sort((a, b) => a - b);
  }

  function plan(p, audio) {
    if (!p || !p.available) return [];
    const usable = (list) => {
      const out = [];
      for (const d of list.sort((a, b) => a.ms - b.ms)) {
        if (d.ms < p.first_ms - 100 || d.ms > p.last_ms - 1500) continue;
        if (out.length && d.ms - out[out.length - 1].ms < MIN_GAP_MS) continue;   // a mark that flickers
        out.push(d);
      }
      return out;
    };
    const marked = usable((Array.isArray(p.kiai) ? p.kiai : []).map((k) => ({ ms: +k[0], s: 1 })));
    if (marked.length) return marked;
    // until the song is decoded: the sharp jumps of density alone (course_data.py)
    const heard = find(p, audio);
    return usable((heard.length ? heard : Array.isArray(p.drops) ? p.drops : []).map((ms) => ({ ms: +ms, s: 0.85 })));
  }

  // ── the dots ─────────────────────────────────────────────────────────────
  // One small picture per colour, drawn at every size: no gradient per frame
  const sprites = new Map();
  function sprite(color, soft) {
    const key = color + (soft ? "~" : "");
    let s = sprites.get(key);
    if (s) return s;
    if (sprites.size > 24) sprites.clear();
    s = document.createElement("canvas");
    s.width = s.height = 48;
    const g = s.getContext("2d"), q = g.createRadialGradient(24, 24, 0, 24, 24, 24);
    if (soft) { q.addColorStop(0, "rgba(0,0,0,1)"); q.addColorStop(0.45, "rgba(0,0,0,.36)"); q.addColorStop(1, "rgba(0,0,0,0)"); }
    else { q.addColorStop(0, "#000"); q.addColorStop(0.34, "#000"); q.addColorStop(0.42, "rgba(0,0,0,.28)"); q.addColorStop(1, "rgba(0,0,0,0)"); }
    g.fillStyle = q; g.fillRect(0, 0, 48, 48);
    g.globalCompositeOperation = "source-in";
    g.fillStyle = color; g.fillRect(0, 0, 48, 48);
    sprites.set(key, s);
    return s;
  }
  const PUFFS = [[0.5, 48, 0, 1], [0.2, 29, 0.09, 0.8], [0.8, 29, 0.09, 0.8]];   // x, dots, delay, height

  function create({ before, look, offsetMs, onDrop, wake }) {
    const cv = document.createElement("canvas");
    cv.className = "drop-sparks";
    cv.setAttribute("aria-hidden", "true");
    cv.width = cv.height = 0;
    cv.hidden = true;
    before.before(cv);
    const ctx = cv.getContext("2d");
    let list = [], last = null, dots = [], lights = [], W = 0, H = 0, D = 1, L = 0, T = 0, chart = null, audio = null;

    // area: the part of the card that is needed ([left, top, right, bottom]);  none: all of it
    function open(area) {
      if (leaving) { leaving.onfinish = null; leaving.cancel(); leaving = null; dots = []; lights = []; }
      const host = cv.parentElement, d = Math.min(2, root.devicePixelRatio || 1);
      const same = !cv.hidden && W === host.clientWidth && H === host.clientHeight && D === d;
      W = host.clientWidth; H = host.clientHeight; D = d;
      let l = 0, t = 0, r = W, b = H;
      if (area) { l = Math.max(0, Math.floor(area[0])); t = Math.max(0, Math.floor(area[1])); r = Math.min(W, Math.ceil(area[2])); b = Math.min(H, Math.ceil(area[3])); }
      if (same) { l = Math.min(l, L); t = Math.min(t, T); r = Math.max(r, L + cv.width / D); b = Math.max(b, T + cv.height / D); }      // with what is already in the air
      const w = Math.round((r - l) * D), h = Math.round((b - t) * D);
      if (same && l === L && t === T && w === cv.width && h === cv.height) return;
      L = l; T = t; cv.width = w; cv.height = h;
      Object.assign(cv.style, { left: `${l}px`, top: `${t}px`, width: `${w / D}px`, height: `${h / D}px` });
      cv.hidden = false;
    }
    function close() { dots = []; lights = []; cv.width = cv.height = 0; cv.hidden = true; }
    function add(o) {
      const now = performance.now() / 1000;
      if (dots.length + o.n > 260) dots.splice(0, dots.length + o.n - 260);
      for (let i = 0; i < o.n; i++) {
        const big = Math.random() < 0.16, [dx, dy] = o.aim();
        dots.push({ t: now + o.at + rnd(0, 0.07), x: o.x + rnd(-o.w, o.w), y: o.y, dx, dy, brake: rnd(3, 4.4), rise: rnd(9, 26),
          sway: rnd(3, 10), ph: rnd(0, 6.3), f: rnd(0.9, 1.9), r: (big ? rnd(2.6, 3.8) : rnd(1.1, 2.3)) / 0.34,
          life: rnd(1.5, 3.1), a: big ? 0.72 : 0.92, pic: sprite(!big && Math.random() < 0.2 ? "#ffffff" : o.cols[i % o.cols.length]) });
      }
    }
    function fire(s) {
      if (!allowed()) return;
      open();
      const cols = look(), now = performance.now() / 1000, power = 0.72 + 0.28 * s;
      for (const [px, n, at, tall] of PUFFS) {
        add({ x: W * px, y: H + 3, w: W * 0.045, n: Math.round(n * power), at, cols,
          aim: () => { const h = H * tall * power * (0.12 + 0.72 * Math.random() ** 1.25); return [rnd(-1, 1) * W * 0.15 * (0.5 + h / H), -h]; } });
        lights.push({ t: now + at, x: W * px, r: W * 0.24 * tall, pic: sprite(cols[cols.length >> 1], true) });
      }
      if (onDrop) onDrop(s);
      if (wake) wake();
    }
    // the small one: a result lands
    function pop(x, y, r) {
      if (!moves() || document.hidden) return;
      open([x - r * 1.35 - 28, y - r * 1.15 - 90, x + r * 1.35 + 28, y + r * 1.15 + 18]);
      add({ x, y, w: 2, n: 28, at: 0.1, cols: look(), aim: () => { const a = rnd(0, 6.283), d = r * rnd(0.75, 1.35); return [Math.cos(a) * d, Math.sin(a) * d * 0.85]; } });
      if (wake) wake();
    }

    function draw(now) {
      const t = now / 1000;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, cv.width, cv.height);
      ctx.setTransform(D, 0, 0, D, -L * D, -T * D);
      let keep = 0;
      for (const l of lights) {
        const u = t - l.t;
        if (u >= 1.1) continue;
        lights[keep++] = l;
        if (u < 0) continue;
        const r = l.r * (0.55 + 0.6 * (1 - Math.exp(-u * 7)));
        ctx.globalAlpha = 0.62 * Math.min(1, u / 0.05) * Math.exp(-u * 3.6);
        ctx.drawImage(l.pic, l.x - r, H - r, 2 * r, 2 * r);
      }
      lights.length = keep; keep = 0;
      for (const b of dots) {
        const u = t - b.t;
        if (u >= b.life) continue;
        dots[keep++] = b;
        if (u < 0) continue;
        const e = 1 - Math.exp(-b.brake * u), z = u / b.life, q = Math.max(0, (z - 0.3) / 0.7);
        const x = b.x + b.dx * e + b.sway * Math.sin(b.ph + b.f * u) * Math.min(1, u), y = b.y + b.dy * e - b.rise * u, r = b.r * (1.25 - 0.6 * z);
        ctx.globalAlpha = b.a * Math.min(1, u / 0.05) * (1 - q * q * (3 - 2 * q));
        ctx.drawImage(b.pic, x - r, y - r, 2 * r, 2 * r);
      }
      dots.length = keep;
      ctx.globalAlpha = 1;
      if (!keep && !lights.length) close();
    }

    // whatever is in the air goes away at once, softly
    let leaving = null;
    function fade() {
      if (cv.hidden || leaving) return;
      if (!moves()) return close();
      leaving = cv.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 220, easing: "ease-out", fill: "forwards" });
      leaving.onfinish = () => { close(); leaving.cancel(); leaving = null; };
    }

    const active = () => dots.length > 0 || lights.length > 0;
    const replan = () => { list = plan(chart, audio); };
    return {
      fire, pop, fade, active,
      planned: () => list.length > 0 && allowed(),
      // a chart without marks, and its song not heard yet
      waiting: () => allowed() && !!chart && !!chart.available && !audio && !(chart.kiai || []).length,
      setChart(p) { chart = p; if (!p) audio = null; replan(); last = null; },
      setAudio(p) { audio = p && Array.isArray(p.energy) ? { energy: p.energy, step: Number(p.step_ms) || 100 } : null; replan(); },
      step(ms, play) {
        const at = ms - (offsetMs ? offsetMs() : 0);
        if (play && last !== null && at > last) {
          // crossed since the last frame, and not by a jump of a replay
          for (const d of list) if (last < d.ms && at >= d.ms && at - d.ms < LATE_MS) fire(d.s);
        }
        last = play ? at : null;
        if (active()) { if (moves()) draw(performance.now()); else close(); }
      },
    };
  }

  root.Drops = { create, plan, find };
})(window);
