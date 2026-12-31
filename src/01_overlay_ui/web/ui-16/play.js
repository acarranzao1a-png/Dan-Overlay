/* A play while it goes on, for Kaleido (ui-16): what its accuracy is, what dan that is worth, its pauses and, in a
 * marathon, its stages.  The sums are those of dan-levels.js, the same as in Course (ui-14); here nothing is drawn.
 *
 *   const play = KaleidoPlay.create({ dan, map, ask, songNow })
 *       dan(): { reform, dp }, the map's;  map(): { md5, rate };  ask(part): the dans of its stages, please;
 *       songNow(): the song's time, ms
 *   play.setCourse(p)   the timeline of the map (__danSkinCourse), or null: another map
 *   play.levels(p)      the dans of its stages (__danSkinLevels)
 *   play.report(p)      tosu's report (__danSkinPlay)
 *   play.on             it is being played
 *   play.now()          { acc, lv, diff, at, pauses, paused, stages, done, k, rest, n } or null
 *   play.total()        the whole of it: { v1, v2, acc, n }
 *   play.level(o, k)    the dan a finished play (k: a stage of it) was played at
 */
(function (root) {
  "use strict";
  const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v);

  root.KaleidoPlay = { create(o) {
    const L = root.DanLevels, data = document.documentElement.dataset;
    let course = null, curve = null, step = 100, P = null, how = { best: 300, cut: false };
    let parts = null, asked = "", askedAt = 0, ways = { key: "", list: [] };
    const stages = () => (course && course.stages) || [], single = () => !course || !course.marathon;
    const byPart = () => data.livePerf === "part", key = () => `${o.map().md5}|${o.map().rate}`;
    const notesOf = (s) => (P && P.v2 ? s.n_lazer : s.n), ends = () => { let c = 0; return stages().map((s) => (c += notesOf(s))); };

    // on screen: the game's accuracy, or ScoreV1's (Settings > Accuracy);  the dan goes by ScoreV1's
    const stable = () => data.accFrom === "stable", seen = (a) => (stable() ? a.v1 : a.acc), two = (v) => Number(L.shown(v, how.cut && !stable()));
    const sums = (w, n, g) => ({ n, acc: L.accOf(w, n, g, how.best), v1: L.accOf(w, n), v2: L.accOf(w, n, g, 305) });

    // ── the counts of the judgements: one after the other, each stage has its own ──
    function begin(v2, N = 0, W = 0, R = 0) {
      P = { v2: !!v2, N, W, R, ms: 0, pauses: [], paused: 0, results: false, et: null, endAt: 0, st: stages().map(() => ({ n0: 0, w0: 0, g0: 0, done: false, unknown: false, at: -1e9, n: 0, acc: 0, v1: 0, v2: 0 })) };
      if (!(N > 0) || single() || !P.st.length) return;
      // the page came late: the stages that are over cannot be told apart
      const B = ends(); let k = 0;
      while (k < B.length - 1 && N >= B[k]) { P.st[k].done = P.st[k].unknown = true; k++; }
      Object.assign(P.st[k], { n0: N, w0: W, g0: R, late: N - (k ? B[k - 1] : 0) > 40 });
    }
    // marks: the counts at the end of each stage, kept by the program (stage_marks.py)
    function count(h, v2, ms, ended, marks) {
      const n = (k) => Number(h[k]) || 0, N = n("geki") + n("300") + n("katu") + n("100") + n("50") + n("0"), R = n("geki");
      const W = 300 * (R + n("300")) + 200 * n("katu") + 100 * n("100") + 50 * n("50");
      if (!P) begin(v2, N, W, R);
      else if (N < P.N) {
        // a retry starts the counts again, and the song;  an empty score on the way to the results is the same play
        if (ended || ms > P.ms - 50) return;
        begin(v2);
      }
      Object.assign(P, { v2: !!v2, N, W, R, ms });
      if (single()) return;
      const B = ends();
      for (let k = current(); k < B.length && !P.st[k].done && (N >= B[k] || (ended && k === B.length - 1 && N > P.st[k].n0)); k++) {
        const s = P.st[k], next = P.st[k + 1];
        s.done = true; s.at = performance.now();
        // the report came long after it ended: its own counts are lost
        if (s.late || (next && N - B[k] > 40)) s.unknown = true; else Object.assign(s, sums(W - s.w0, N - s.n0, R - s.g0));
        if (next) Object.assign(next, { n0: N, w0: W, g0: R, late: N - B[k] > 40 }); else P.endAt = performance.now();
      }
      if (P.st.some((s) => s.unknown || s.late)) L.fillStages(P.st, marks, how.best);
    }
    const current = () => { const k = P ? P.st.findIndex((s) => !s.done) : 0; return k < 0 ? P.st.length - 1 : k; };
    function running() {                                     // what is being played now: the map, or a stage of it
      if (!P) return sums(0, 0, 0);
      if (single()) return sums(P.W, P.N, P.R);
      const s = P.st[current()];
      return s && !s.done ? sums(P.W - s.w0, P.N - s.n0, P.R - s.g0) : sums(0, 0, 0);
    }
    // Settings > Accuracy in marathons: of the whole course so far, as the game's, and not of the stage
    const whole = () => data.accShow === "total" && !single();
    const total = () => (P ? sums(P.W, P.N, P.R) : sums(0, 0, 0));

    // ── the dan it is worth (see Course, ui-14, for why each of these) ───────
    const ownDan = (k) => (!single() && parts && parts.key === key() && parts.own[k]) || 0;
    function ground(k, ms) {                                 // the dan the accuracy of stage k is added to;  null: not known yet
      const dp = o.dan().dp, late = performance.now() - askedAt > 6000 || (parts && parts.done);
      if (k < 0) return dp;
      if (!single()) { const own = ownDan(k); if (!byPart() || ms === undefined) return own || (late ? dp : null); } else if (!byPart()) return dp;
      const list = parts && parts.key === key() ? parts.stages[k] : null;
      if (!list || !list.length) return late ? dp : null;
      const last = list[list.length - 1][1], fix = single() && parts.done ? dp / last : 1, i = ms === undefined ? -1 : list.findIndex(([t]) => t >= ms);
      if (i < 0) return last * fix;
      if (i === 0) return list[0][1] * fix;
      const [t0, a] = list[i - 1], [t1, b] = list[i];
      return (a + (b - a) * ((ms - t0) / Math.max(1, t1 - t0))) * fix;
    }
    const nps = (t) => { if (!curve) return 0; const f = t / step, k = Math.floor(f); return k < 0 || k >= curve.length - 1 ? 0 : curve[k] + (curve[k + 1] - curve[k]) * (f - k); };
    function wayOf(k) {                                      // what is still to come of it
      const s = stages()[k], a = typeof _lastAnalysisPayload === "undefined" ? null : _lastAnalysisPayload, g = a && a.strain_graph, { md5, rate } = o.map();
      if (!s || !curve || !g || a.md5 !== md5 || Math.abs((Number(a.mod_speed) || 1) - rate) > 0.002) return null;
      const id = `${key()}|${curve.length}|${stages().length}`;
      if (ways.key !== id) ways = { key: id, list: [] };
      if (ways.list[k] === undefined) {
        const at = a.engine === "isor" ? (course.first_ms || 0) / (rate || 1) : 0;             // ISOR counts its times from the first note
        ways.list[k] = L.road(nps, at ? { values: g.values, times: (g.times || []).map((t) => t + at) } : g, s.start, s.end, rate);
      }
      return ways.list[k] && { share: ways.list[k], total: notesOf(s) };
    }
    function level(a, k = -1, ms) {                          // ms: it is being played, and there is more to come
      const dp = ground(k, ms) ?? o.dan().dp, st = stages();
      if (ms !== undefined) return L.playedAt(dp, a.v1, a.n, byPart() ? null : wayOf(k));
      return L.playedOut(dp, a.v1, a.n, k < 0 ? st.reduce((c, s) => c + notesOf(s), 0) : st[k] ? notesOf(st[k]) : Infinity);
    }
    function askLevels() {
      const want = `${key()}|${byPart()}`;
      if ((!byPart() && single()) || !o.dan().reform || !o.map().md5 || asked === want) return;
      asked = want; askedAt = performance.now(); if (parts && parts.key !== key()) parts = null;
      o.ask(byPart());
    }

    // ── what the card shows ──────────────────────────────────────────────────
    // the level on screen follows once the estimate has been elsewhere for 0.7 s
    let held = null, since = 0;
    function steady(lv, now) {
      if (!held || held.key === lv.key) { since = 0; held = lv; return lv; }
      if (!since) since = now; else if (now - since > 700) { since = 0; held = lv; }
      return held;
    }
    function span() {
      const st = stages(), last = course && course.last_ms > 0 ? course.last_ms : 0, first = (course && course.first_ms) || 0;
      return !single() && st.length > 1 ? [st[0].start, st[st.length - 1].end] : [first, last];
    }
    const along = (ms) => { const [a, b] = span(); return b > a ? clamp((ms - a) / (b - a)) : 0; };
    function now() {
      if (!P) return null;
      const t = performance.now(), k = current(), all = whole(), a = all ? total() : running(), et = P.et && single() ? P.et : null, st = stages(), many = !single() && st.length > 1;
      const out = { n: a.n, acc: et ? et.wife : two(seen(a)), et, at: along(o.songNow()), pauses: P.pauses.map(along), paused: P.paused ? t - P.paused : 0, k, of: many ? st.length : 0, lv: null, diff: 0, low: false, rest: null, cut: 1e9 };
      if (many) {
        // a stage ends where the rest before the next one does
        out.stages = st.map((s, i) => [i ? along(s.start) : 0, i < st.length - 1 ? along(st[i + 1].start) : 1]);
        out.done = P.st.map((s, i) => (s.done && !s.unknown ? { acc: two(seen(s)), a: s, lv: o.dan().reform ? level(s, i) : null } : null));
        const last = P.st[k - 1];
        // its result stays during the rest;  then the card folds, and the next one opens
        if (!all && k > 0 && last && last.done && !last.unknown && !P.st[k].done && a.n === 0 && t - last.at < 2600) out.rest = { k: k - 1, ...out.done[k - 1] };
      }
      if (!o.dan().reform || a.n === 0) return out;
      const g = all ? 0 : ground(many ? k : single() ? 0 : k, P.ms); if (g === null) return out;
      if (single() && a.v1 < 90 && a.n > 150) { out.low = true; return out; }                   // it would say nothing
      const real = all ? level(a) : level(a, k, P.ms); out.lv = steady(real, t);
      if (out.lv.key === real.key) out.lv = held = real;
      out.diff = Math.round((out.lv.dp - ((!all && ownDan(k)) || o.dan().dp)) * 10) / 10;
      return out;
    }

    return {
      now, total, level, seen, two, single, stages, ownDan, span: () => span(), get on() { return !!P && !P.results; }, get P() { return P; }, get cut() { return how.cut; },
      setCourse(p) {
        course = p && p.available ? p : null; curve = course && Array.isArray(p.nps) ? Float32Array.from(p.nps, (v) => v / 10) : null; step = Number(p && p.step_ms) || 100;
        if (P && !single() && P.st.length !== stages().length) P = null;                         // it had begun before its timeline came
        if (!p) { P = null; held = null; }
      },
      levels(p) { const { md5, rate } = o.map(); if (p.md5 === md5 && Math.abs((Number(p.mod_speed) || 1) - rate) < 0.002) parts = { key: key(), stages: p.stages || [], own: p.own || [], done: p.done }; },
      report(p) {
        const state = Number(p.game_state) || 0;
        if (p.hits) how = { best: Number(p.max_weight) || 300, cut: !!p.lazer };
        if (state === 2) {
          if (p.hits) {
            const wife = Number(p.wife); count(p.hits, p.score_v2, Number(p.ms) || 0, false, p.marks);
            P.et = p.wife != null && Number.isFinite(wife) ? { wife, grade: p.grade, judge: Number(p.judge) || 0 } : null;
          } else if (!P) begin(p.score_v2);
          P.results = false; askLevels();
        } else if (state === 7) { if (P && p.hits) count(p.hits, p.score_v2, P.ms, true, p.marks); if (P) P.results = true; } else { P = null; held = null; }
        if (!P) return;
        if (Array.isArray(p.pauses)) { const from = span()[0]; P.pauses = p.pauses.filter((ms) => ms >= from); }
        P.paused = p.paused && state === 2 ? P.paused || performance.now() : 0;
      },
    };
  } };
})(window);
