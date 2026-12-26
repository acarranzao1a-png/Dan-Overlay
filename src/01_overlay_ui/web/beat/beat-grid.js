/* The beat of the song, shared by the skins that pulse: Pulse (ui-13), Course
 * (ui-14) and Josh type shit v2 (ui-15).
 *
 *   const beat = BeatGrid.create({ offsetMs, onPulse, dataset })
 *   beat.reset()          another map was selected
 *   beat.setChart(p)      its timeline (__danSkinCourse)
 *   (after a drop every beat pulses for a while: the plan is told where they are)
 *   beat.setEnvelope(p)   the song's low end (__danSkinEnvelope)
 *   beat.report(p)        tosu's song time (__danSkinPlay)
 *   beat.heard(now)       the skin heard a kick in the audio
 *   beat.step(now)        once per frame: calls onPulse when a beat pulses
 *
 * The pulses fall on the beats of the chart's own timing, on the song's clock.
 * pulse-plan.js decides, bar by bar, whether every beat pulses or every other
 * or every fourth.  Calm parts pulse softer and let go more gently.  Without a
 * timeline active() is false and the skin pulses on the kicks it hears.
 *
 *   const swell = BeatGrid.swell()      how a pulse looks, the same in every skin
 *   const anim = BeatGrid.loop(frame)   the skin's one animation loop
 */
(function (root) {
  "use strict";
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
  const PAINT_MS = 12;           // rendering lands on screen about a frame later
  const LATE_MS = 90, MIN_GAP_MS = 170;
  const FEEL = { 1: 1, 2: 0.95, 4: 0.82 };                   // strength of a pulse on every beat, every other, every fourth
  // a pulse, in ms: there at once and in full on its beat, half gone after 94 and
  // over before the next one, so each is a hit of its own.  FALL_CALM: pulses far apart
  const FALL = 135, FALL_CALM = 175, OVER = 0.006;

  function create({ offsetMs, onPulse, dataset }) {
    const Plan = root.PulsePlan;
    const clock = { ms: 0, wall: 0, speed: 1, playing: false, lastRaw: -1, stallSince: 0, state: 0 };
    let chart = null, curve = null, grid = [], env = null, energy = null, plan = [];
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
    let starts = [];             // [when, song time minus the wall's] of the last reports
    function trip(wall) {
      if (!Number.isFinite(wall)) return 0;
      const age = Date.now() - wall * 1000;
      ages.push(age);
      if (ages.length > 60) ages.shift();
      const lo = Math.min(...ages);
      return clamp(age - (lo < -5 || lo > 250 ? lo : 0), 0, 400);
    }
    // the clock is carried forward between reports and nudged toward them
    // (the song in play, or the preview in the menus).  A report is as old as
    // its trip from tosu_source, so the song has moved on since.
    // -> { moving, stalled: ms the song has been standing still }
    function report(p) {
      const ms = Number(p.ms) || 0, speed = Number(p.speed) || 1, now = performance.now();
      const moving = ms !== clock.lastRaw && !p.paused;
      if (moving) {
        const here = ms + trip(p.wall) * speed;
        const pred = songNow(), err = here - pred, start = here - now * speed;
        // a report can be late (tosu reads the game every 100-150 ms and sends it on
        // its own time) but never early: of the last ones, the one furthest ahead is
        // right.  Unless all the latest are far behind it: then the game stuttered
        if (clock.playing && clock.speed === speed && err > -260 && err < 160) {
          starts.push([now, start]);
          while (now - starts[0][0] > 8000) starts.shift();
          const top = (list) => Math.max(...list.map((x) => x[1])), fresh = starts.slice(-7);
          if (fresh.length === 7 && top(starts) - top(fresh) > 110) starts = fresh;
          clock.ms = pred + (top(starts) + now * speed - pred) * 0.5;
        } else { starts = [[now, start]]; clock.ms = here; }
        clock.playing = true; clock.stallSince = 0; clock.wall = now;
      } else {
        // the same time twice is a pause only if it goes on: tosu repeats itself
        if (!clock.stallSince) clock.stallSince = now;
        if (!clock.playing || now - clock.stallSince > 190) { clock.playing = false; clock.ms = ms; clock.wall = now; }
      }
      const rateChanged = speed !== clock.speed;
      clock.speed = speed; clock.lastRaw = ms; clock.state = Number(p.game_state) || 0;
      if (rateChanged) build();                    // DT: the same beats, faster
      return { moving, stalled: clock.stallSince ? now - clock.stallSince : 0 };
    }

    // ── the chart and the song ───────────────────────────────────────────────
    // the good part of the song: what follows each of its drops
    const GOOD_MS = 8000;
    function good() { return root.Drops ? root.Drops.plan(chart, energy).map((d) => [d.ms - 1, d.ms + GOOD_MS]) : []; }
    function build() {
      plan = chart && Plan ? Plan.build({
        curve, step: Number(chart.step_ms) || 100, first: chart.first_ms, last: chart.last_ms,
        stages: chart.marathon ? chart.stages : null, grid, kiai: [...(chart.kiai || []), ...good()], env, speed: clock.speed }) : [];
    }
    function reset() { chart = null; curve = null; grid = []; env = null; energy = null; plan = []; lastBeat = null; }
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
      env = { step: Number(p.step_ms) || 100, low: p.low, hits: typeof p.hits === "string" ? Array.from(p.hits, (c) => parseInt(c, 36) / 35) : null, hitsStep: Number(p.hits_ms) || 20 };
      energy = Array.isArray(p.energy) ? { energy: p.energy, step: Number(p.step_ms) || 100 } : null;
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
    function onBeat(gb, now, late) {
      const at = gb.r.t + gb.b * gb.r.len, bar = barAt(at + 1), n = Plan.beatsPerPulse(gb.r, bar.div, clock.speed);
      if (dataset) dataset.beatDiv = String(bar.div);
      if ((((gb.b - bar.shift) % n) + n) % n || bar.loud < 0.04) return;      // between pulses, or silence
      if (now - lastPulse < MIN_GAP_MS) return;                 // two red lines almost together
      lastPulse = now;
      const down = gb.inBar === 0, gap = (gb.r.len * n) / clock.speed;
      // as strong as the drums hit this beat; until the song has been read, by the bar
      const hit = bar.hits ? Math.min(1, (bar.hits[Math.round((at - bar.t) / gb.r.len)] || 0) / 0.5) : down ? 1 : 0.7;
      let s = FEEL[bar.div] * (0.82 + 0.18 * hit) * (0.88 + 0.12 * bar.loud);
      if (bar.hits || now - lastHeard < 110) s = Math.min(1, s * 1.05);
      // at: when it began, a part of a frame ago;  gap: ms to the next one;  light:
      // softer when they come fast;  ring: on the first beat of a loud bar
      onPulse({ s, at: now - late / clock.speed, gap, light: clamp(gap / 333, 0.5, 1), ring: down && bar.div === 1 && bar.loud > 0.6 });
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
        if (next && late < LATE_MS) onBeat(gb, now, late);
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

  /* How a pulse goes: a hit, there at once and in full, that falls quickly at first
   * and then less and less (exp(-t / FALL)).  A soft way up or a long tail runs one
   * into the next, and the picture only breathes.  It goes by the clock and not by
   * the frames: it takes the same time however many there are.
   *   hit(when, s, gap)  s: 0..1;  gap: ms to the next one, if it is known
   *   at(now)            the pulse now, 0..1, and exactly 0 when it is over */
  function swell() {
    let t0 = -1e9, top = 0, fall = FALL;
    const at = (now) => {
      const k = top * Math.exp(-Math.max(0, now - t0) / fall);
      return k > OVER ? k : 0;
    };
    return {
      at,
      hit(now, s, gap) {
        if (!gap) s = 0.5 + 0.5 * s;                              // as firm as a planned one, the loud ones more
        top = Math.max(s, at(now)); fall = gap > 700 ? FALL_CALM : FALL; t0 = now;
      },
      stop() { t0 = -1e9; },
    };
  }

  /* The animation loop of a skin.  step(now, dt) draws one frame and answers
   * whether there is more to come.  wake() starts it, from anywhere: called from
   * inside a frame it asks for the next one and never starts a second loop. */
  function loop(step) {
    let id = 0, prev = 0, inside = false, again = false;
    function run(now) {
      const dt = clamp((now - prev) / 1000, 0.001, 0.1);
      id = 0; prev = now; inside = true; again = false;
      let more = false;
      try { more = step(now, dt); } finally { inside = false; }
      if ((more || again) && !id) id = requestAnimationFrame(run);
    }
    return {
      wake() {
        if (inside) { again = true; return; }
        if (id) return;
        prev = performance.now(); id = requestAnimationFrame(run);
      },
      stop() { again = false; if (id) cancelAnimationFrame(id); id = 0; },
      get on() { return id !== 0 || inside; },
    };
  }

  /* Background Pulse: the picture swells, shows through a little more, and the
   * borders light up (what is left to see on a dark or blurred picture).
   * k: the pulse now, 0..1;  power: Background Pulse Intensity, 0..1 */
  const swells = (power) => (0.02 + 0.07 * power) * power * 1.4;        // how much the picture grows
  function background({ art, scrim, light }) {
    const html = document.documentElement;
    let shown = "";
    return (k, power, gain) => {
      const b = power > 0 && k > 0.004 ? Math.min(1, k) : 0;
      const t = b ? `scale(${(1 + swells(power) * b).toFixed(4)})` : "";
      if (t === shown) return;
      shown = t;
      art.style.transform = t;
      // nothing behind the scrim but the game (transparent) or the key colour
      const solid = !html.classList.contains("compat-transparent");
      scrim.style.opacity = b && solid ? (1 - 0.42 * power * b).toFixed(3) : "";
      light.style.opacity = b ? (0.8 * power * b * gain).toFixed(3) : "";
    };
  }
  const bgPower = () => {
    const d = document.documentElement.dataset;
    if (d.pulseBg === "off") return 0;
    const v = Number(d.pulseBgPower);
    return Number.isFinite(v) ? clamp(v / 100, 0, 1) : 0.5;
  };

  root.BeatGrid = { create, swell, loop, background, bgPower, swells };
})(window);
