/* The Reform dans: names, colours and sublevels, shared by Course (ui-14) and
 * the result splash (result-splash.js).  DP 1-20.99 = 1st Dan to Kappa. */
(function (root) {
  "use strict";
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
  const DAN = ["1st", "2nd", "3rd", "4th", "5th", "6th", "7th", "8th", "9th", "10th",
    "Alpha", "Beta", "Gamma", "Delta", "Epsilon", "Zeta", "Eta", "Theta", "Iota", "Kappa"];
  const FILE = (i) => (i < 10 ? `d${i + 1}` : DAN[i].toLowerCase());
  // dans 1-10: the overlay's DAN_PALETTES; Greek dans: the website's dans.js
  const NUM = [["#76c7ff", "#e7f4ff"], ["#71b4ff", "#c4ecff"], ["#73a6ff", "#b4e0ff"], ["#789bff", "#a8cdff"], ["#8b98ff", "#d3e0ff"],
    ["#a692ff", "#eeddff"], ["#c48fff", "#ffe2ef"], ["#eba072", "#ffe0a3"], ["#ffaf63", "#ffebaa"], ["#ffc76c", "#fff8c8"]];
  const GREEK = [
    ["#ff8560", "#7d54d6, #e5484d 42%, #ff9a4d 72%, #ffd84d"], ["#ffd84f", "#ff9247, #ffe851"],
    ["#57e6b7", "#ff2d55, #8a2be2 26%, #2b6bff 48%, #57e6b7 76%, #58c04f"], ["#fea54b", "#fea54b, #c77b5e 45%, #8a5aa6"],
    ["#ff7aa5", "#fdf0d8, #e8346c 34%, #a33a94 58%, #8fc0e6 82%, #fdf5e4"], ["#79dbf6", "#fc937c, #c9a6cf 48%, #79dbf6"],
    ["#ff5a4c", "#ff7a64, #c01c14"], ["#f8434b", "#ff5a4f, #a00a0d"], ["#ff3d3d", "#ff3a30, #8a0a0a"],
    ["#eef6f6", "#ffffff, #b9fbfd 40%, #9aa0a6 70%, #fcfdd7"]];
  const LOOK = DAN.map((_, i) => (i < 10
    ? { a: NUM[i][0], stops: `${NUM[i][0]}, ${NUM[i][1]}`, fx: "shine" }
    : { a: GREEK[i - 10][0], stops: GREEK[i - 10][1], fx: i >= 16 && i <= 18 ? "smear" : i === 19 ? "rgb" : "shine" }));
  const QUINT = [[0.2, "LOW", ["minus", "minus"]], [0.4, "MID-LOW", ["minus"]], [0.6, "MID", []],
    [0.8, "MID-HIGH", ["plus"]], [9, "HIGH", ["plus", "plus"]]];

  function level(dp) {
    dp = clamp(dp, 1, 20.999);
    const i = Math.floor(dp) - 1, f = dp - Math.floor(dp);
    const q = QUINT.findIndex((x) => f < x[0]);
    return { i, q, key: i * 5 + q, dan: DAN[i], sub: QUINT[q][1], dp };
  }
  const lvName = (lv) => `${lv.dan.toUpperCase()} ${lv.sub}`;
  const courseName = (i) => `${DAN[i].toUpperCase()} DAN`;
  // the accuracy a Reform dan is cleared with: it is played at the map's own level
  const CLEAR_ACC = 96;
  /* An accuracy as the game shows it.  w: what the n judgements are worth in ScoreV1;
   * g: how many of them are rainbow 300s, which are worth `best`: 300 in ScoreV1 and 305
   * in ScoreV2 and osu!lazer.  Without g and best it is ScoreV1's, the one that says the
   * dan it was played at: the same play has to be worth the same in both games. */
  const accOf = (w, n, g = 0, best = 300) => (n > 0 ? ((w + (best - 300) * g) / (best * n)) * 100 : 0);
  /* What says CLEAR, OVER CLEAR... is what the dan courses ask for, whatever is on screen:
   *   - 96 % in ScoreV1, where a 300 is as good as a rainbow one, as osu!stable would write it
   *   - on an LN map, 97 % in ScoreV2 (LN Dan Courses v2)
   * o: { v1, v2 }, the same play in both;  tierAt: 0 no clear, 1 CLEAR, 2 OVER, 3 HARD, 4 PERFECT */
  const lnMap = () => typeof _lnOverrideActive !== "undefined" && !!_lnOverrideActive;
  const goesBy = (o) => (lnMap() && o.v2 > 0 ? Math.floor(o.v2 * 100 + 1e-6) / 100 : forClear(o.v1));
  const steps = () => (lnMap() ? [97, 98, 99, 100] : [96, 97, 98, 100]);
  const tierAt = (v) => steps().filter((at) => v >= at).length;
  const forClear = (v1) => (v1 >= 100 ? 100 : Math.min(99.99, Math.round(v1 * 100) / 100));
  /* What tells the word apart from the accuracy on screen (seen, as it is written): the one
   * it goes by, if that would say another word.  An LN map without a clear also says what it
   * asks for: 96.37 % in ScoreV1 looks like a clear, and there it takes 97 % in ScoreV2.
   * brief: only the accuracy, and only if the one on screen would be a clear elsewhere */
  function why(o, seen, brief) {
    const v = goesBy(o), it = `${lnMap() ? "SCOREV2" : "STABLE"} ${v.toFixed(2)}%`, short = lnMap() && o.v2 > 0 && !tierAt(v);
    if (short && !brief) return `${Math.abs(seen - v) < 0.015 ? "" : `${it} · `}CLEAR AT ${steps()[0]}%`;
    return tierAt(seen) !== tierAt(v) || (short && seen >= CLEAR_ACC && Math.abs(seen - v) >= 0.015) ? it : "";
  }
  /* osu!lazer cuts the decimals it does not show, osu!stable rounds them */
  const shown = (v, cut) => (cut ? Math.floor(v * 100 + 1e-6) / 100 : v).toFixed(2);

  /* How many dans over (+) or under (-) the map's an accuracy is worth.
   *
   * Measured on 2026-12-29, not guessed: the osu!mania plays that ended in one day on 4K
   * rice maps whose dan the engine gives (30512 of them, of 3144 players whose level is
   * known by their other maps of that day, those of 94.5 to 97.3 %).
   *   - under the clear line: the accuracy lost grows about 40 % per dan (ln slope 0.35);
   *     from 7th Dan up it says what those players show elsewhere, within half a dan
   *   - over it: 97, 98 and 99 % are worth 0.22, 0.87 and 1.51 dans, the same within 0.1
   *     in any half of the players, and nearer for the other half than what was here
   *     before (0.5, 1.1, 1.75).  100 % would be worth more than what is given: an easy
   *     map without a mistake says little about how far its player goes
   * An estimate: one play also depends on its patterns, and few of them were over Gamma. */
  const UNDER = 0.35;
  const OVER = [0, 0.25, 0.85, 1.55, 2.5];        // at 96, 97, 98, 99 and 100 %
  function accWorth(acc) {
    const a = clamp(acc, 0, 100);
    if (a < CLEAR_ACC) return -Math.log((100 - a) / (100 - CLEAR_ACC)) / UNDER;
    const i = Math.min(OVER.length - 2, Math.floor(a - CLEAR_ACC)), f = a - CLEAR_ACC - i;
    return OVER[i] + (OVER[i + 1] - OVER[i]) * f;
  }
  /* What is still to come of a map, for a play that is going on.  Maps begin easy: with
   * the accuracy so far taken for that of the end, the level said 0.8 dans too much when a
   * fifth of the map had been played (123 real plays, note by note, on 2026-12-29).
   *
   * So the notes are not worth the same: how much accuracy one is expected to cost goes
   * with the strain of the chart where it is (to the 6th power) and with how far into the
   * map it comes (tired hands).  With both, the middle of a play says what its end will.
   *
   * nps(ms), strain ({ times, values }, times as they are heard at `speed`), and the
   * stretch of the song.  Gives share(x): of what the whole stretch is expected to cost,
   * the part that lies in its first x of the notes, 0..1. */
  const BINS = 240, STEEP = 6, TIRED = 0.5;
  function road(nps, strain, start, end, speed) {
    const T = (strain && strain.times) || [], V = (strain && strain.values) || [];
    if (T.length < 8 || T.length !== V.length || !(end > start)) return null;
    const n = [], s = [];
    for (let b = 0, k = 0; b < BINS; b++) {
      const ms = start + ((b + 0.5) / BINS) * (end - start), t = ms / (speed || 1);
      while (k < T.length - 2 && T[k + 1] < t) k++;
      const f = clamp((t - T[k]) / Math.max(1e-6, T[k + 1] - T[k]), 0, 1);
      n.push(Math.max(0, nps(ms))); s.push(V[k] + (V[k + 1] - V[k]) * f);
    }
    const all = n.reduce((a, v) => a + v, 0);
    if (!(all > 0)) return null;
    // the strain half of the notes are under
    let half = 0, mid = 0;
    for (const b of s.map((_, i) => i).sort((a, c) => s[a] - s[c])) { half += n[b]; mid = s[b]; if (half >= all / 2) break; }
    if (!(mid > 0)) return null;
    const at = [0], cost = [0];                 // up to each bin: the notes, and what they cost
    for (let b = 0; b < BINS; b++) {
      const w = Math.max(s[b] / mid, 0.2) ** STEEP * Math.exp(TIRED * ((at[b] + n[b] / 2) / all));
      at.push(at[b] + n[b]); cost.push(cost[b] + n[b] * w);
    }
    return (x) => {
      const v = clamp(x, 0, 1) * all;
      let lo = 0, hi = BINS;
      while (hi - lo > 1) { const m = (lo + hi) >> 1; if (at[m] <= v) lo = m; else hi = m; }
      return (cost[lo] + (cost[hi] - cost[lo]) * clamp((v - at[lo]) / Math.max(1e-9, at[hi] - at[lo]), 0, 1)) / cost[BINS];
    };
  }
  /* The level a map was played at.  notes: how many were judged, while a play is still
   * going: with few of them the accuracy says little, so it is pulled toward the clear
   * line.  way: { share, total } of what is being played (road), to look at its end. */
  const FEW = 150, FEW_ON_ROAD = 200;
  function playedAt(dp, acc, notes, way) {
    if (notes === undefined) return level(dp + accWorth(acc));
    if (!way || !way.share || !(way.total > 0)) return level(dp + accWorth((notes * acc + FEW * CLEAR_ACC) / (notes + FEW)));
    // seen: as many notes of the usual cost.  What is lost stays lost, and the rest of the
    // map goes on as so far: at its last note this is the accuracy of the results screen
    const all = Math.max(way.total, notes), seen = way.share(notes / all) * all, lost = notes * (100 - acc);
    const pace = (lost + FEW_ON_ROAD * (100 - CLEAR_ACC)) / (seen + FEW_ON_ROAD);
    return level(dp + accWorth(100 - (lost + (all - seen) * pace) / all));
  }
  /* A play, or a song of a marathon, that has ended: what the results screen says.  Of
   * total notes only some may have been seen (the page came late): then with caution. */
  const playedOut = (dp, acc, notes, total) => (notes >= total * 0.9 ? playedAt(dp, acc) : playedAt(dp, acc, notes));
  /* The stages of a marathon that the page did not see, from the counts that the
   * program keeps at the end of each one (stage_marks.py: [judgements, worth, rainbows]
   * or null).  best: as in accOf; a stage has its accuracy as shown (acc) and ScoreV1's (v1) */
  function fillStages(st, marks, best) {
    marks = marks || [];                        // the first stage starts at nothing: always known
    st.forEach((s, k) => {
      const a = k ? marks[k - 1] : [0, 0, 0], b = marks[k];
      if (a && !s.done && (s.partial || s.late)) { [s.n0, s.w0, s.g0 = 0] = a; s.partial = s.late = false; }
      if (!a || !b || !s.unknown || !(b[0] > a[0])) return;
      const n = b[0] - a[0], w = b[1] - a[1], g = (b[2] || 0) - (a[2] || 0);
      Object.assign(s, { n0: a[0], w0: a[1], g0: a[2] || 0, n, acc: accOf(w, n, g, best), v1: accOf(w, n), v2: accOf(w, n, g, 305), done: true, unknown: false, partial: false, late: false });
    });
  }
  /* The Zeta of [GB]Thaumiel is red: on a map of theirs that dan has their letter and
   * its colours (overlay.js says when, with every result) */
  const ZETA = DAN.indexOf("Zeta"), OWN = LOOK[ZETA], RED = { a: "#ff5468", stops: "#ff7a88, #b01028", fx: OWN.fx };
  const redZeta = (on) => { if (!LOOK[ZETA].gold) LOOK[ZETA] = on ? RED : OWN; };      // (gold: ../ai)
  const isRed = (i) => i === ZETA && LOOK[i] === RED;
  const image = (i) => `../images/reform/${FILE(i)}${isRed(i) ? "-red" : ""}.png`;
  const large = (i) => `../images/reform/large/${FILE(i)}${isRed(i) ? "-red" : ""}.webp`;

  root.DanLevels = { DAN, LOOK, QUINT, CLEAR_ACC, level, lvName, courseName, accWorth, road, playedAt, playedOut, accOf, forClear, lnMap, goesBy, steps, tierAt, why, shown, fillStages, image, large, redZeta, isRed };
})(window);
