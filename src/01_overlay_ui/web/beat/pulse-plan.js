/* Pulse (ui-13) and Course (ui-14): where the pulses go.
 *
 * The chart's own timing says when the beats are, and its BPM is the starting
 * point: every beat pulses unless the song is clearly slower there.  The whole
 * chart and the whole song are known beforehand, so that is decided bar by bar
 * in advance and every change lands exactly on a bar line:
 *
 *   div 1  every beat          the normal case
 *   div 2  every other beat    a fast song's build-up, or a calm passage
 *   div 4  every fourth beat   a fast song's quiet passage
 *
 * Calm is measured against the song itself (each song of a marathon has its own
 * level): the notes per second next to its busy parts and the low end of the
 * audio next to its loud parts, and BOTH have to say so.  How fast the beats
 * are matters too: 100 BPM is never too fast to follow, 200 BPM can be.
 *   - Fast song, before its first busy part: half from a moderate density (the
 *     intro of a 200 BPM song is felt at 100).
 *   - After it, the tempo has been set: only a clear drop slows the pulse, and
 *     it comes back as soon as the song does.
 * Slow passages shorter than MIN_CALM_MS are ignored, so the pulse does not
 * keep changing its mind.
 *
 * The song has the last word (listen): where its drums hit every beat of a
 * passage that seemed calm, every beat pulses (a build-up stays at half: it is
 * felt so, drums and all); where only some
 * beats pulse, they are the ones that are hit, whichever the chart counts from;
 * and each pulse is as strong as its hit.  The beats stay where the chart has them.
 *
 * cleanGrid() comes first: mania charts also use red lines for scroll effects
 * (4580 BPM for a few ms, the BPM doubled for one section).  Those are not the
 * music's tempo.
 *
 * No DOM and no state, so it also runs under node (tests).
 */
(function (root) {
  "use strict";
  const FULL = 0.72;                       // density / busy level: the song is at full tempo
  const BUILD = 0.64;                      // a fast song's build-up, below this: half
  const CALM = 0.42, CALM_LOW = 0.50;      // density and low end of a calm passage
  const QUIET = 0.30, QUIET_LOW = 0.30;    // density and low end of a quiet one
  const BACK = 0.50;                       // density that ends a calm passage
  const FAST_MS = 350;                     // beats shorter than this can be halved in a build-up
  const MID_MS = 430;                      // beats longer than this are never quartered
  const MIN_CALM_MS = 6000, MIN_FULL_MS = 3000;
  const MIN_BAR_MS = 800;                  // gimmick timing: several "bars" as one
  const FASTEST_MS = 199, SLOWEST_MS = 2500;
  const PHRASE_MS = 7000;                  // the hits are judged over passages about this long

  const pct = (arr, q) => {
    if (!arr.length) return 0;
    const s = Array.from(arr).sort((a, b) => a - b);
    return s[Math.min(s.length - 1, Math.floor(s.length * q))];
  };
  const slice = (arr, step, a, b) => arr.slice(Math.max(0, Math.floor(a / step)), Math.max(0, Math.ceil(b / step)));
  const mean = (arr) => { let s = 0; for (const v of arr) s += v; return arr.length ? s / arr.length : 0; };

  const songList = (stages, first, last) =>
    (stages && stages.length ? stages : [{ start: first, end: last }]).map((s, i, all) => ({
      from: i ? all[i - 1].end : -Infinity, start: s.start, end: s.end,
    }));
  const songAt = (songs, t) => { let r = songs[0]; for (const s of songs) if (t >= s.from) r = s; return r; };

  /* The music's tempo, without the red lines that only change the scroll speed.
   * grid: [{t, len, m}] as in the .osu  ->  the same, fewer and steadier.
   *   - a section at twice, half, four times... the song's main BPM is the same
   *     tempo written differently: it keeps the main one
   *   - a section shorter than one bar whose BPM is unrelated is an effect: the
   *     beat goes on as it was.  Small changes are a live recording's drift and
   *     stay, however short */
  function cleanGrid(grid, stages, first, last) {
    const g = grid.filter((x, i) => x.len > 0 && Number.isFinite(x.len) && (i + 1 >= grid.length || grid[i + 1].t - x.t > 1));
    if (g.length < 2) return g.length ? g : grid;
    const songs = songList(stages, first, last);
    const till = (i) => (i + 1 < g.length ? g[i + 1].t : Math.max(last, g[i].t + 1));
    // main BPM of every song: the one most of its time is spent at (drift of a
    // few % counts together)
    for (const s of songs) {
      const seen = [];
      g.forEach((x, i) => {
        const ms = Math.min(till(i), s.end) - Math.max(i ? x.t : -Infinity, s.from, first);
        const bpm = 60000 / x.len;
        if (ms <= 0 || bpm < 30 || bpm > 1000) return;
        const k = seen.find((y) => Math.abs(y.len / x.len - 1) < 0.06);
        if (k) k.ms += ms; else seen.push({ len: x.len, ms });
      });
      seen.sort((a, b) => b.ms - a.ms);
      s.main = seen.length ? seen[0].len : 0;
    }
    const out = [];
    g.forEach((x, i) => {
      const mid = Math.max(x.t, Math.min((x.t + till(i)) / 2, x.t + 2000));
      const main = songAt(songs, mid).main;
      if (!main) { out.push(x); return; }
      const r = main / x.len, oct = 2 ** Math.round(Math.log2(r));
      let len = x.len, m = x.m;
      const same = Math.abs(r / oct - 1) < 0.06 && oct >= 1 / 8 && oct <= 8;
      if (same && oct !== 1) { len = x.len * oct; m = 4; }
      const drift = Math.abs(main / len - 1) < 0.25, bpm = 60000 / x.len;
      if (!drift && out.length && (till(i) - x.t < main * 4 || bpm < 30 || bpm > 1000)) return;
      const p = out[out.length - 1];
      // a repeated line on a beat of the running grid changes nothing but the bar
      out.push(p && Math.abs(p.len / len - 1) < 1e-4 && m !== p.m && same ? { t: x.t, len, m: p.m } : { t: x.t, len, m });
    });
    return out.length ? out : g;
  }

  /* o: { curve, step, first, last, stages, grid: [{t, len, m}], kiai: [[a, b]],
   *      speed, env: { step, low, hits, hitsStep } | null }
   *   ->  [{ t, z, div, loud, shift, hits }], one per bar.  shift: which beat of
   *   the group pulses;  hits: how hard each of its beats is hit, 0..1 (or null) */
  function build(o) {
    const { curve, step, grid } = o;
    if (!curve || !curve.length || !grid.length) return [];
    const env = o.env && o.env.low && o.env.low.length ? o.env : null;
    const end = Math.max(o.last, env ? env.low.length * env.step : 0), speed = o.speed || 1;
    // each song of a marathon is measured against itself; a rest belongs to the
    // song that follows it
    const songs = songList(o.stages, o.first, o.last);
    for (const s of songs) {
      s.busy = Math.max(3, pct(slice(curve, step, s.start, s.end).filter((v) => v > 0.5), 0.85));
      s.loud = env ? Math.max(1e-6, pct(slice(env.low, env.step, s.start, s.end), 0.95)) : 0;
    }

    const bars = [];
    for (let i = 0; i < grid.length; i++) {
      const g = grid[i], to = i + 1 < grid.length ? grid[i + 1].t : end;
      let bar = g.len * g.m;
      if (bar < MIN_BAR_MS) bar *= Math.ceil(MIN_BAR_MS / bar);
      let beat = g.len / speed;
      while (beat < FASTEST_MS) beat *= 2;
      for (let t = i ? g.t : g.t - Math.ceil(g.t / bar) * bar; t < to - 1; t += bar) {
        const z = Math.min(t + bar, to), mid = (t + z) / 2;
        bars.push({ t, z, beat, g, shift: 0, hits: null, song: songAt(songs, mid), kiai: (o.kiai || []).some(([x, y]) => mid >= x && mid < y) });
      }
    }
    for (const b of bars) {
      // a bar is judged with its neighbours: one empty bar is a fill, not a calm part
      const pad = Math.max(0, (2400 - (b.z - b.t)) / 2);
      b.d = mean(slice(curve, step, b.t - pad, b.z + pad)) / b.song.busy;
      b.a = env ? mean(slice(env.low, env.step, b.t - pad, b.z + pad)) / b.song.loud : null;
      b.loud = env ? Math.min(1, mean(slice(env.low, env.step, b.t, b.z)) / b.song.loud) : 1;
    }
    let song = null, started = false, calm = false, building = false;
    for (const b of bars) {
      if (b.song !== song) { song = b.song; started = false; calm = false; building = false; }
      const outside = b.z <= o.first || b.t >= o.last;
      // outside the chart only the audio knows
      const d = outside ? (b.a === null ? BUILD : b.a) : b.d, a = b.a === null ? d : b.a;
      if (!outside && (d >= FULL || b.kiai)) started = true;
      if (b.kiai) calm = false;
      else if (calm) calm = d < BACK && a < CALM_LOW + 0.1;
      else calm = d < CALM && a < CALM_LOW;
      // a build-up lasts until the song reaches its full tempo, not until the
      // first bar that is a little busier
      const build = !started && d < (building && !outside ? FULL : BUILD);
      if (!outside) building = build;
      const quiet = calm && d < QUIET && a < QUIET_LOW;
      if (quiet) b.div = b.beat < MID_MS ? 4 : 2;
      else if (b.beat < FAST_MS && build) { b.div = 2; b.rising = true; }
      else if (calm) b.div = b.beat < MID_MS ? 2 : 1;
      else b.div = 1;
    }
    settle(bars);
    if (env && env.hits && env.hits.length) { listen(bars, env, speed); settle(bars); }
    return bars.map(({ t, div, loud, z, shift, hits }) => ({ t, z, div, loud, shift, hits }));
  }

  const beatOf = (b, t) => Math.round((t - b.g.t) / b.g.len);
  /* env.hits: how hard the drums hit, 0..1 every hitsStep ms (audio_visualizer.py) */
  function listen(bars, env, speed) {
    const H = env.hits, S = env.hitsStep, near = (t) => { const i = Math.round(t / S); return Math.max(H[i - 1] || 0, H[i] || 0, H[i + 1] || 0); };
    // the audio file and the chart may be some ms apart, not the same in every song
    // of a marathon: the distance at which most beats are hit
    const songs = new Map();
    for (const b of bars) { if (!songs.has(b.song)) songs.set(b.song, []); songs.get(b.song).push(b); }
    for (const list of songs.values()) {
      const beats = [];
      for (const b of list) for (let t = b.t; t < b.z - 1; t += b.g.len) if (t > 0) beats.push(t);
      let best = 0, lag = 30, all = 0, n = 0;
      for (let d = -40; d <= 90; d += 10) { let s = 0; for (const t of beats) s += H[Math.round((t + d) / S)] || 0; all += s; n++; if (s > best) { best = s; lag = d; } }
      if (best < (all / n) * 1.12) lag = 30;               // nothing stands out
      for (const b of list) { b.hits = []; for (let t = b.t; t < b.z - 1; t += b.g.len) b.hits.push(near(t + lag)); }
    }
    let i = 0;
    while (i < bars.length) {                              // a passage: bars alike, one after the other
      const a = bars[i]; let k = i;
      while (k < bars.length && bars[k].g === a.g && bars[k].song === a.song && bars[k].div === a.div && !bars[k].rising === !a.rising && (bars[k].t - a.t) < PHRASE_MS) k++;
      const part = bars.slice(i, k), before = i && bars[i - 1].g === a.g && bars[i - 1].div === a.div ? bars[i - 1].shift : 0;
      i = k;
      const base = beatsPerPulse(a.g, 1, speed), n = beatsPerPulse(a.g, a.div, speed);
      if (n < 2) continue;
      const sum = new Array(n).fill(0), cnt = new Array(n).fill(0), hit = new Array(n).fill(0);
      for (const b of part) b.hits.forEach((v, j) => { const q = (((beatOf(b, b.t) + j) % n) + n) % n; sum[q] += v; cnt[q]++; if (v > 0.3) hit[q]++; });
      const avg = sum.map((s, q) => (cnt[q] ? s / cnt[q] : 0));
      let top = before % n;
      avg.forEach((v, q) => { if (v > avg[top] * 1.25 + 0.04) top = q; });
      if (a.div > 1 && !part.every((b) => b.rising)) {     // the beats that would be left out
        const rest = avg.filter((_, q) => (q - top) % base === 0 && q !== top), hits = hit.filter((_, q) => (q - top) % base === 0 && q !== top), of = cnt.filter((_, q) => (q - top) % base === 0 && q !== top);
        const share = hits.reduce((x, y) => x + y, 0) / Math.max(1, of.reduce((x, y) => x + y, 0));
        if (rest.length && mean(rest) > avg[top] * 0.8 && share > 0.65) { for (const b of part) { b.div = 1; b.shift = ((top % base) + base) % base; } continue; }
      }
      for (const b of part) b.shift = top;
    }
  }

  // too short to be a section: a brief calm joins its faster neighbour, a brief
  // burst inside a calm part stays calm
  function settle(bars) {
    for (;;) {
      const runs = [];
      bars.forEach((b, i) => {
        const r = runs[runs.length - 1];
        if (r && r.div === b.div) { r.to = i; r.ms += b.z - b.t; } else runs.push({ div: b.div, from: i, to: i, ms: b.z - b.t });
      });
      if (runs.length < 2) return;
      let k = -1;
      runs.forEach((r, i) => { if (r.ms < (r.div > 1 ? MIN_CALM_MS : MIN_FULL_MS) && (k < 0 || r.ms < runs[k].ms)) k = i; });
      if (k < 0) return;
      const p = runs[k - 1], n = runs[k + 1];
      const to = !p ? n : !n ? p : runs[k].div > 1 ? (p.div <= n.div ? p : n) : (p.ms >= n.ms ? p : n);
      for (let i = runs[k].from; i <= runs[k].to; i++) bars[i].div = to.div;
    }
  }

  /* Beats between pulses.  Timing above any tempo that can be followed (a 476
   * BPM grid) is halved first, and a slow song does not wait longer than
   * SLOWEST_MS. */
  function beatsPerPulse(g, div, speed) {
    const len = g.len / (speed || 1);
    let base = 1;
    while (len * base < FASTEST_MS && base < 64) base *= 2;
    let n = base * div;
    while (n > base && len * n > SLOWEST_MS) n /= 2;
    // odd meters (3/4) have no half bar: they pulse on the bar
    return n > 1 && g.m % 2 ? g.m * Math.max(1, Math.round(n / 4)) : n;
  }

  const api = { build, beatsPerPulse, cleanGrid };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.PulsePlan = api;
})(typeof window !== "undefined" ? window : globalThis);
