/* The kicks of a song that has no usable timing, heard in its spectrum: what
 * BeatGrid (beat-grid.js) cannot place, for the skins that pulse.
 *
 *   const ear = Kicks.create({ offsetMs, onKick })
 *   ear.feed(active, p)     the frames of __danSkinViz (audio_service.py)
 *   ear.step(now, dt)       once per drawn frame: calls onKick(strength 0..1)
 *   ear.waiting()           there are frames still to be heard
 *   ear.clear()
 *
 * The frames come 1/60 s apart, stamped with the wall-clock time they play;
 * each is heard at that time. */
(function (root) {
  "use strict";
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
  const NB = 128, F0 = 30, F1 = Math.min(16000, 22050 / 2 * 0.98), PAINT_MS = 12;
  const MID = Array.from({ length: NB }, (_, i) => F0 * (F1 / F0) ** ((i + 0.5) / NB));
  const TILT = MID.map((f) => 3 * Math.log2(f / 1000));
  const KICK = MID.map((f, i) => (f > 40 && f < 140 ? i : -1)).filter((i) => i >= 0);
  const BASS = MID.map((f, i) => (f < 160 ? i : -1)).filter((i) => i >= 0);

  root.Kicks = { create({ offsetMs, onKick }) {
    const avg = new Float32Array(NB).fill(-200), level = new Float32Array(NB);
    let queue = [], ages = [], clockOff = 0, ceil = -60, before = 0, mean = 0, dev = 0, top = 1e-4, last = -1e9;
    const showTime = () => Date.now() + PAINT_MS - offsetMs() - clockOff;

    function feed(active, p) {
      const list = p ? (Array.isArray(p.spectra) ? p.spectra : p.spectrum ? [p.spectrum] : null) : null;
      if (active && list && list.length && Number.isFinite(p.at)) {
        if (Number.isFinite(p.now)) {               // another computer's clock
          ages.push(Date.now() - p.now);
          if (ages.length > 90) ages.shift();
          const lo = Math.min(...ages);
          clockOff = Math.abs(lo) < 60 ? 0 : lo;
        }
        const at = p.at + clockOff, step = Number(p.step) || 16.667;
        while (queue.length && queue[queue.length - 1].at >= at) queue.pop();
        list.forEach((db, k) => { if (db && db.length === NB) queue.push({ at: at + k * step, db, seen: false }); });
        if (queue.length > 40) queue.splice(0, queue.length - 40);
      } else if (!active) {
        const t = showTime();
        while (queue.length && queue[queue.length - 1].at > t) queue.pop();
      }
    }
    function hear(now, db, dt) {
      let peak = -200;
      for (let i = 0; i < NB; i++) peak = Math.max(peak, db[i] + TILT[i]);
      ceil = peak > ceil ? ceil + (peak - ceil) * Math.min(1, dt * 25) : Math.max(-75, ceil - 5 * dt);
      const slow = 1 - Math.exp(-dt / 0.8), up = 1 - Math.exp(-dt / 0.019), down = 1 - Math.exp(-dt / 0.184);
      let bass = 0, e = 0;
      for (const i of BASS) {
        const d = db[i] + TILT[i], v = clamp((d - (ceil - 38)) / 38, 0, 1);
        avg[i] = avg[i] < -110 ? d : avg[i] + (d - avg[i]) * slow;
        const aim = Math.min(1, 0.5 * v ** 1.6 + 0.75 * (Math.max(0, d - avg[i]) / 11) * (0.4 + 0.6 * v));
        level[i] += (aim - level[i]) * (aim > level[i] ? up : down);
        bass += level[i] / BASS.length;
      }
      for (const i of KICK) e += 10 ** (db[i] / 20);
      const rise = Math.max(0, e - before), a = 1 - Math.exp(-dt / 0.45);
      const hit = rise > mean + 1.6 * Math.sqrt(dev) && rise > 1e-4 && now - last > 140;
      before = e; mean += (rise - mean) * a; dev += ((rise - mean) ** 2 - dev) * a;
      top = Math.max(e, top * Math.exp(-dt / 8));
      if (!hit) return;
      last = now;
      const s = clamp((e / top) ** 0.8 * (0.55 + 0.6 * bass), 0, 1);
      if (s > 0.12) onKick(s);
    }
    function step(now) {
      const t = showTime();
      while (queue.length > 1 && queue[1].at <= t) queue.shift();
      const f = queue[0], g = queue[1];
      if (!f || f.at > t) return;
      if (t - f.at >= (g ? 250 : 120)) { queue.shift(); return; }      // the music stopped
      if (f.seen) return;
      f.seen = true;
      hear(now, f.db, g ? Math.max(0.016, (g.at - f.at) / 1000) : 0.033);
    }
    return { feed, step, waiting: () => queue.length > 0, clear: () => { queue = []; } };
  } };
})(window);
