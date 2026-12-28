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
    return { i, q, key: i * 5 + q, dan: DAN[i], sub: QUINT[q][1] };
  }
  const lvName = (lv) => `${lv.dan.toUpperCase()} ${lv.sub}`;
  const courseName = (i) => `${DAN[i].toUpperCase()} DAN`;
  // the accuracy a Reform dan is cleared with: it is played at the map's own level
  const CLEAR_ACC = 96;
  /* How many dans over (+) or under (-) the map's an accuracy is worth.
   *
   * Calibrated on 2026-12-19, not guessed:
   *   - 341 real plays of two players on 4K rice maps from 3rd Dan to Gamma: the
   *     accuracy lost grows about 40 % per dan of difficulty (ln slope 0.36,
   *     bootstrap 0.24-0.40), which gives the branch under the clear line
   *   - the rework pp formula (the star rating whose 96 % is worth the same pp),
   *     over 229 charts: 93 % = -1.2 dans and 98 % = +0.8 from Gamma up
   * Over the line the plays say little (easy maps are not played seriously), so
   * that branch sits between both, closer to the pp.  An estimate: one play also
   * depends on the patterns, and no play above Gamma was in the data. */
  const UNDER = 0.35;
  const OVER = [0, 0.5, 1.1, 1.75, 2.5];          // at 96, 97, 98, 99 and 100 %
  function accWorth(acc) {
    const a = clamp(acc, 0, 100);
    if (a < CLEAR_ACC) return -Math.log((100 - a) / (100 - CLEAR_ACC)) / UNDER;
    const i = Math.min(OVER.length - 2, Math.floor(a - CLEAR_ACC)), f = a - CLEAR_ACC - i;
    return OVER[i] + (OVER[i + 1] - OVER[i]) * f;
  }
  /* The level a map was played at.  notes: how many were judged, while a play is
   * still going: with few of them the accuracy says little, so it is pulled
   * toward the clear line. */
  const FEW = 150;
  function playedAt(dp, acc, notes) {
    const a = notes === undefined ? acc : (notes * acc + FEW * CLEAR_ACC) / (notes + FEW);
    return level(dp + accWorth(a));
  }
  /* The stages of a marathon that the page did not see, from the counts that the
   * program keeps at the end of each one (stage_marks.py: [judgements, worth] or null). */
  function fillStages(st, marks) {
    marks = marks || [];                        // the first stage starts at nothing: always known
    st.forEach((s, k) => {
      const a = k ? marks[k - 1] : [0, 0], b = marks[k];
      if (a && !s.done && (s.partial || s.late)) { [s.n0, s.w0] = a; s.partial = s.late = false; }
      if (!a || !b || !s.unknown || !(b[0] > a[0])) return;
      Object.assign(s, { n0: a[0], w0: a[1], n: b[0] - a[0], acc: ((b[1] - a[1]) / (300 * (b[0] - a[0]))) * 100, done: true, unknown: false, partial: false, late: false });
    });
  }
  const image = (i) => `../ui-13/emblems/${FILE(i)}.png`;

  root.DanLevels = { DAN, LOOK, QUINT, CLEAR_ACC, level, lvName, courseName, accWorth, playedAt, fillStages, image };
})(window);
