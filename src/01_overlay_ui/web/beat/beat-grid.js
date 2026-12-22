/* The beat of the song, shared by the skins that pulse: Pulse (ui-13) and
 * Course (ui-14).
 *
 *   const beat = BeatGrid.create({ offsetMs, onPulse, dataset })
 *   beat.reset()          another map was selected
 *   beat.setChart(p)      its timeline (__danSkinCourse)
 *   beat.setEnvelope(p)   the song's low end (__danSkinEnvelope)
 *   beat.report(p)        tosu's song time (__danSkinPlay)
 *   beat.heard(now)       the skin heard a kick in the audio
 *   beat.step(now)        once per frame: calls onPulse when a beat pulses
 *
 * The pulses fall on the beats of the .osu's own timing, on the song's clock.
 * pulse-plan.js decides, bar by bar, whether every beat pulses or every other
 * or every fourth.  Calm parts pulse softer and let go more gently.  Without a
 * chart (Etterna) active() is false and the skin pulses on the kicks it hears.
 */
(function (root) {
  "use strict";
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
  const PAINT_MS = 12;           // rendering lands on screen about a frame later
  const LATE_MS = 90, MIN_GAP_MS = 170;
  const FEEL = { 1: { s: 0.85, decay: 0.13 }, 2: { s: 0.62, decay: 0.19 }, 4: { s: 0.42, decay: 0.30 } };

  function create({ offsetMs, onPulse, dataset }) {
    const Plan = root.PulsePlan;
    const clock = { ms: 0, wall: 0, speed: 1, playing: false, lastRaw: -1, stallSince: 0, state: 0 };
    let chart = null, curve = null, grid = [], env = null, plan = [];
    let lastBeat = null, lastPulse = -1e9, lastHeard = -1e9;

    // ── the song's clock ─────────────────────────────────────────────────────
    // song time now: tosu's last report carried forward at the song's speed
    function songNow() {
      if (!clock.playing) return clock.ms;
      return clock.ms + Math.min(400, performance.now() - clock.wall) * clock.speed;
    }
    // how long ago a report was read, in ms.  Another machine's clock (a browser
    // source on a second PC) differs: its offset is the smallest age ever seen
    const ages = [];
    function trip(wall) {
      if (!Number.isFinite(wall)) return 0;
      const age = Date.now() - wall * 1000;
      ages.push(age);
      if (ages.length > 60) ages.shift();
      const lo = Math.min(...ages);
      return clamp(age - (lo < -5 || lo > 250 ? lo : 0), 0, 400);
    }
    // the clock is carried forward between reports and nudged toward each one
    // (the song in play, or the preview in the menus).  A report is as old as
    // its trip from tosu_source, so the song has moved on since.
    // -> { moving, stalled: ms the song has been standing still }
    function report(p) {
      const ms = Number(p.ms) || 0, speed = Number(p.speed) || 1, now = performance.now();
      const moving = ms !== clock.lastRaw;
      if (moving) {
        const here = ms + trip(p.wall) * speed;
        const pred = songNow(), err = here - pred;
        if (clock.playing && clock.speed === speed && Math.abs(err) < 120) clock.ms = pred + err * 0.25;
        else clock.ms = here;
        clock.playing = true; clock.stallSince = 0; clock.wall = now;
      } else {
        if (!clock.stallSince) clock.stallSince = now;
        if (p.paused || now - clock.stallSince > 250) { clock.playing = false; clock.ms = ms; clock.wall = now; }
      }
      const rateChanged = speed !== clock.speed;
      clock.speed = speed; clock.lastRaw = ms; clock.state = Number(p.game_state) || 0;
      if (rateChanged) build();                    // DT: the same beats, faster
      return { moving, stalled: clock.stallSince ? now - clock.stallSince : 0 };
    }

    // ── the chart and the song ───────────────────────────────────────────────
    function build() {
      plan = chart && Plan ? Plan.build({
        curve, step: Number(chart.step_ms) || 100, first: chart.first_ms, last: chart.last_ms,
        stages: chart.marathon ? chart.stages : null, grid, kiai: chart.kiai, env, speed: clock.speed }) : [];
    }
    function reset() { chart = null; curve = null; grid = []; env = null; plan = []; lastBeat = null; }
    function setChart(p) {
      lastBeat = null;
      if (!p || !p.available || !Array.isArray(p.nps)) { chart = null; grid = []; plan = []; return; }
      chart = p;
      curve = p.nps.map((v) => v / 10);
      grid = (Array.isArray(p.timing) ? p.timing : []).map(([t, len, m]) => ({ t: +t, len: +len, m: +m || 4 })).filter((g) => g.len > 0);
      if (Plan) grid = Plan.cleanGrid(grid, p.marathon ? p.stages : null, p.first_ms, p.last_ms);
      build();
    }
    function setEnvelope(p) {
      if (!p || !Array.isArray(p.low)) return;
      env = { step: Number(p.step_ms) || 100, low: p.low };
      build();
    }

    // ── the beats ────────────────────────────────────────────────────────────
    function barAt(ms) {
      let a = 0, z = plan.length - 1;
      while (a < z) { const m = (a + z + 1) >> 1; if (plan[m].t <= ms) a = m; else z = m - 1; }
      return plan[a];
    }
    function gridAt(ms) {
      let r = grid[0];
      for (const g of grid) { if (g.t <= ms) r = g; else break; }
      const b = Math.floor((ms - r.t) / r.len + 1e-6);
      return { r, b, inBar: ((b % r.m) + r.m) % r.m };
    }
    function onBeat(gb, now) {
      const bar = barAt(gb.r.t + gb.b * gb.r.len + 1), n = Plan.beatsPerPulse(gb.r, bar.div, clock.speed);
      if (dataset) dataset.beatDiv = String(bar.div);
      if (((gb.b % n) + n) % n || bar.loud < 0.04) return;      // between pulses, or silence
      if (now - lastPulse < MIN_GAP_MS) return;                 // two red lines almost together
      lastPulse = now;
      const f = FEEL[bar.div], down = gb.inBar === 0;
      let s = f.s * (down ? 1 : 0.85) * (0.55 + 0.45 * bar.loud);
      if (now - lastHeard < 110) s = Math.min(1, s * 1.1);      // the song hits on this beat too
      // light: softer when the pulses come fast
      onPulse({ s, decay: f.decay, light: clamp((gb.r.len * n / clock.speed) / 333, 0.5, 1), ring: down && s > 0.7 });
    }
    const active = () => plan.length > 0 && clock.playing;
    function step(now) {
      if (!active()) { lastBeat = null; return; }
      const ms = songNow() + (PAINT_MS - offsetMs()) * clock.speed;
      const gb = gridAt(ms);
      if (lastBeat) {
        const next = gb.r === lastBeat.r ? gb.b === lastBeat.b + 1 : ms - gb.r.t < gb.r.len;
        // a beat noticed late (the clock caught up after a hiccup) is skipped:
        // a missing pulse reads better than one off the beat
        const late = ms - (gb.r.t + gb.b * gb.r.len);
        if (next && late < LATE_MS) onBeat(gb, now);
      }
      lastBeat = gb;
    }
    return {
      clock, songNow, report, reset, setChart, setEnvelope, step, active,
      planned: () => plan.length > 0,
      heard: (now) => { lastHeard = now; },
      forget: () => { lastBeat = null; },
    };
  }

  /* Background Pulse: the picture swells, shows through a little more, and the
   * borders light up (what is left to see on a dark or blurred picture).
   * k: the pulse now, 0..1;  power: Background Pulse Intensity, 0..1 */
  function background({ art, scrim, light }) {
    const html = document.documentElement;
    let shown = "";
    return (k, power, gain) => {
      const b = power > 0 && k > 0.004 ? Math.min(1, k) : 0;
      const t = b ? `scale(${(1 + (0.02 + 0.07 * power) * power * 1.4 * b).toFixed(4)})` : "";
      if (t === shown) return;
      shown = t;
      art.style.transform = t;
      // nothing behind the scrim but the game (transparent) or the key colour
      const solid = !html.classList.contains("compat-transparent") && !document.body.classList.contains("green-screen");
      scrim.style.opacity = b && solid ? (1 - 0.42 * power * b).toFixed(3) : "";
      light.style.opacity = b ? (0.95 * power * b * gain).toFixed(3) : "";
    };
  }
  const bgPower = () => {
    const d = document.documentElement.dataset;
    if (d.pulseBg === "off") return 0;
    const v = Number(d.pulseBgPower);
    return Number.isFinite(v) ? clamp(v / 100, 0, 1) : 0.5;
  };

  root.BeatGrid = { create, background, bgPower };
})(window);
