/* Result splash of Pulse (ui-13) and Course (ui-14) for normal maps.  (The
 * marathons of Course have their own, with every stage.)
 *
 *   map's dan  |  PASS / CLEAR / OVER CLEAR / HARD CLEAR / PERFECT  |  played at
 *
 * "Played at" is the dan the accuracy is worth on this map (DanLevels.playedAt):
 * a Zeta HIGH with 93 % was played at Epsilon MID-LOW, with 98 % at Theta LOW.  It only appears here,
 * at the end.  Only Reform has that scale: the other modes, Etterna's grades, a
 * failed map and anything under MIN_ACC show the result alone.
 *
 *   const splash = ResultSplash.create(hud)
 *   splash.show({ acc, failed, grade, map, dan, pauses, mod, id })   grade: { text, color, judge } (Etterna)
 *     id: which score this is, while the results screen can open another
 *     dan: "ready"; "waiting": still being worked out, the result opens alone and says
 *     so; "none": this map has none
 *     mod: what the play was at ("HT", "DT 1.3×"); the map's dan is the one with it
 *     pauses: how many times the play was paused (Course); left out: not shown
 *     map: { reform, dp, q, title, sub, img | text, look: { a, stops, fx } }
 *   splash.dan({ map, dan, mod })   the dan a result was waiting for (or there is none)
 *   splash.update(acc, id, even, v2)   the results screen corrected the accuracy
 *   splash.leave()       the player left the results screen
 *   splash.hide()        another play or another map
 */
(function (root) {
  "use strict";
  const HOLD_MS = 10000, LEAVE_MS = 5000;      // on screen; at least, if the player leaves
  const WAIT_MS = 60000;                       // on screen while its dan is being worked out
  const NOTE = { waiting: "CALCULATING DAN", none: "NO DAN FOR THIS MAP" };
  const MIN_ACC = 90;                          // below it a level would say nothing
  const EASE = "cubic-bezier(0.16, 1, 0.3, 1)";
  const TIERS = [
    [100, "PERFECT", "perfect", 3], [98, "HARD CLEAR", "hard", 2], [97, "OVER CLEAR", "over", 1],
    [96, "CLEAR", "clear", 1], [-1, "PASS", "pass", 0]];
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  function create(hud) {
    const L = root.DanLevels;
    const canAnimateNow = () => !document.documentElement.classList.contains("reduce-motion");
    const el = document.createElement("div");
    el.className = "rs";
    el.setAttribute("aria-hidden", "true");
    const side = (cls, k) => `<div class="rs-side ${cls}"><span class="rs-k">${k}</span>` +
      `<div class="rs-embwrap"><span class="rs-glow"></span><span class="rs-ring"></span><span class="rs-ring"></span><div class="rs-emb"></div></div>` +
      `<b class="rs-dan"></b><span class="rs-sub"></span></div>`;
    el.innerHTML = `<div class="rs-flash"></div>${side("rs-map", "MAP")}` +
      `<div class="rs-mid"><div class="rs-word"></div><div class="rs-acc"></div><div class="rs-pz"></div><div class="rs-note"></div><div class="rs-bits"></div></div>` +
      `${side("rs-you", "PLAYED AT")}`;
    hud.appendChild(el);
    const $ = (s) => el.querySelector(s);
    const mapEl = $(".rs-map"), you = $(".rs-you"), word = $(".rs-word"), accEl = $(".rs-acc"), bits = $(".rs-bits"), flash = $(".rs-flash");
    const pzEl = $(".rs-pz"), noteEl = $(".rs-note"), mid = $(".rs-mid");
    let timers = [], shownAt = 0, cur = null, run = 0, ends = 0;
    const later = (fn, ms) => timers.push(setTimeout(fn, ms));
    const hideIn = (ms) => { clearTimeout(ends); ends = setTimeout(hide, ms); };
    function note(state) {
      noteEl.hidden = !NOTE[state];
      noteEl.textContent = NOTE[state] || "";
      noteEl.dataset.s = state || "";
    }

    function paint(box, spec) {
      box.style.setProperty("--a", spec.look.a);
      box.style.setProperty("--stops", spec.look.stops);
      box.style.setProperty("--ar", root.Calc ? root.Calc.shape(spec.img) : 1);
      const kinds = spec.q >= 0 ? L.QUINT[spec.q][2] : [];
      const e = box.querySelector(".rs-emb"), own = root.DanSigns && kinds.length ? root.DanSigns.key(spec.img) : "";
      e.dataset.fx = spec.look.fx || "shine";
      const t = String(spec.text || "?").trim() || "?";
      e.innerHTML = (spec.img ? `<img src="${spec.img}" alt="">`
        : `<span class="rs-etxt" data-len="${Math.min(6, Array.from(t).length)}"><span class="o">${esc(t)}</span><span class="f">${esc(t)}</span></span>`) +
        (own ? root.DanSigns.html(kinds) : kinds.length ? `<span class="rs-marks">${kinds.map((k) => `<i class="${k}"></i>`).join("")}</span>` : "");
      if (own) root.DanSigns.start(e, own);               // (a skin with the signs of each dan)
      const dan = box.querySelector(".rs-dan");
      dan.textContent = spec.title || "";
      dan.dataset.len = Array.from(spec.title || "").length > 9 ? "l" : "";
      // a name longer than its column is made smaller, never cut ("AETERNIUM")
      dan.style.fontSize = "";
      const fit = () => { const room = dan.parentElement.clientWidth, need = dan.scrollWidth; if (room && need > dan.clientWidth + 0.5) dan.style.fontSize = `${Math.floor(parseFloat(getComputedStyle(dan).fontSize) * Math.min(room, dan.clientWidth) / need * 4) / 4}px`; };
      fit(); requestAnimationFrame(fit);
      box.querySelector(".rs-sub").textContent = spec.sub || "";
    }
    const reform = (i, q) => ({ img: L.image(i), look: L.LOOK[i], q, title: i < 10 ? `${L.DAN[i].toUpperCase()} DAN` : L.DAN[i].toUpperCase(), sub: q >= 0 ? L.QUINT[q][1] : "" });

    function land(box, strong) {
      if (!canAnimateNow()) return;
      box.querySelector(".rs-emb").animate([
        { transform: "scale(1.7)", filter: "blur(8px) brightness(2.6)", opacity: 0 },
        { transform: "scale(.9)", filter: "blur(0) brightness(1.7)", opacity: 1, offset: 0.5 },
        { transform: "scale(1.04)", filter: "brightness(1.15)", offset: 0.75 },
        { transform: "none", filter: "none", opacity: 1 }], { duration: 680, easing: "ease-out" });
      if (!strong) return;
      box.querySelector(".rs-glow").animate([{ opacity: 1, transform: "scale(1.7)" }, { opacity: 0.3, transform: "none" }], { duration: 950, easing: EASE });
      box.querySelectorAll(".rs-ring").forEach((r, i) => r.animate([{ opacity: 0.9, transform: "scale(.55)" }, { opacity: 0, transform: `scale(${2 + i * 0.6})` }],
        { duration: 700 + i * 120, delay: 40 + i * 110, easing: EASE, fill: "backwards" }));
    }
    // slanted ticks burst out of the word: more of them the better the result
    function burst(power) {
      bits.textContent = "";
      if (!canAnimateNow() || !power) return;
      const n = 8 * power + 4, w = el.clientWidth;
      for (let i = 0; i < n; i++) {
        const b = document.createElement("i"), ang = (i / n) * Math.PI * 2 + Math.random() * 0.4;
        const x = Math.cos(ang) * w * (0.14 + Math.random() * 0.12), y = Math.sin(ang) * w * (0.06 + Math.random() * 0.08);
        b.style.setProperty("--p", `${Math.round((i / n) * 100)}%`);
        bits.appendChild(b);
        b.animate([{ opacity: 1, transform: "skewX(-20deg) scale(.5)" },
          { opacity: 1, transform: `translate(${x * 0.75}px, ${y * 0.75}px) skewX(-20deg)`, offset: 0.55 },
          { opacity: 0, transform: `translate(${x}px, ${y + 12}px) skewX(-20deg) scale(.4)` }],
          { duration: 760 + Math.random() * 260, easing: "ease-out", fill: "both" });
      }
    }
    // on screen: the game's accuracy, or osu!stable's if Settings > Accuracy says so.  The word
    // goes by stable's; if the one on screen would say another word, stable's is told under it
    const seen = (r) => (document.documentElement.dataset.accFrom === "stable" && !r.grade && r.even ? r.even : r.acc);
    const counts = (r) => L.goesBy({ v1: worth(r), v2: r.v2 });
    const told = (r) => {
      const t = r && !r.grade && !r.failed && r.even && r.acc > 0 ? L.why({ v1: worth(r), v2: r.v2 }, Number(seen(r).toFixed(2))) : "";
      return t && `<span class="rs-v1">${t}</span>`;
    };
    const writeAcc = (v) => { accEl.innerHTML = `${v.toFixed(2)}<small>%${cur && cur.grade && cur.grade.judge ? ` · J${cur.grade.judge}` : ""}</small>${told(cur)}`; };
    function countAcc(to, id) {
      if (!canAnimateNow()) { writeAcc(to); return; }
      const t0 = performance.now(), from = Math.max(0, to - 12);
      const tick = (t) => {
        if (id !== run) return;
        const f = Math.min(1, Math.max(0, (t - t0) / 900));
        writeAcc(from + (seen(cur) - from) * (1 - Math.pow(1 - f, 3)));
        if (f < 1) requestAnimationFrame(tick);
      };
      writeAcc(from);
      requestAnimationFrame(tick);
    }
    const perf = () => document.documentElement.dataset.resultPerf !== "off";      // Settings > Estimated Performance
    // (r.even: the same hits as ScoreV1 reads them; the percentage of Etterna is stricter, and
    // osu!lazer's and ScoreV2's some tenths lower)
    const worth = (r) => r.even || (r.grade ? 0 : r.acc);
    const levelOf = (r) => (perf() && r.map && r.map.reform && r.map.dp > 0 && !r.failed && worth(r) >= MIN_ACC ? L.playedAt(r.map.dp, worth(r)) : null);
    const tierOf = (r) => (r.failed ? [0, "FAILED", "fail", 0] : r.grade ? [0, r.grade.text, "grade", 1] : TIERS[4 - L.tierAt(counts(r))]);
    function writeWord(r) {
      const t = tierOf(r);
      el.dataset.tier = t[2];
      if (r.grade) el.style.setProperty("--t", r.grade.color); else el.style.removeProperty("--t");
      word.textContent = t[1];
      word.dataset.len = t[1].length > 7 ? "l" : "";
      return t;
    }

    function show(r) {
      hide();
      if (document.documentElement.dataset.resultFx === "off") return;       // Settings > Results Screen
      const id = ++run, t = ((cur = r), writeWord(r)), lv = levelOf(r);
      shownAt = performance.now();
      const known = hasMap(r);
      mapEl.hidden = !known;
      you.hidden = !lv;
      el.classList.toggle("solo", !lv);
      note(known || !perf() ? "" : r.dan === "waiting" ? "waiting" : "none");
      accEl.hidden = !(r.acc > 0);
      const pz = typeof r.pauses === "number" ? r.pauses : -1;
      pzEl.hidden = pz < 0;
      pzEl.classList.toggle("bad", pz > 0);
      pzEl.textContent = pz > 0 ? `‖ ${pz} PAUSE${pz > 1 ? "S" : ""}` : "NO PAUSES";
      if (known) paint(mapEl, r.map);
      mapEl.querySelector(".rs-k").textContent = r.mod ? `MAP · ${r.mod}` : "MAP";
      el.classList.add("show");
      el.removeAttribute("aria-hidden");
      if (canAnimateNow()) {
        word.animate(r.failed
          ? [{ opacity: 0, transform: "translateX(-9px)" }, { opacity: 1, transform: "translateX(8px)", offset: 0.25 }, { transform: "translateX(-5px)", offset: 0.5 }, { transform: "translateX(3px)", offset: 0.75 }, { transform: "none" }]
          : [{ opacity: 0, transform: "scale(1.7)", filter: "blur(10px) brightness(2.2)" }, { opacity: 1, transform: "scale(.96)", filter: "blur(0) brightness(1.5)", offset: 0.55 }, { opacity: 1, transform: "none", filter: "none" }],
          { duration: 560, delay: 160, easing: "ease-out", fill: "backwards" });
        flash.animate([{ opacity: 0 }, { opacity: 0.35 + 0.2 * t[3], offset: 0.3 }, { opacity: 0 }], { duration: 1100, delay: 320, easing: "ease-out" });
      }
      later(() => burst(t[3]), 420);
      if (r.acc > 0) countAcc(seen(r), id);
      if (known) land(mapEl, false);
      if (lv) travel(r, lv, id);
      hideIn(!known && perf() && r.dan === "waiting" ? WAIT_MS : HOLD_MS);
    }
    const hasMap = (r) => !!(perf() && r.map && r.map.look && r.map.title);

    // The dan came after the result: the word makes room and the dans come in at its sides
    function dan(d) {
      if (!cur || !perf() || hasMap(cur)) return;
      const from = word.getBoundingClientRect();
      Object.assign(cur, { map: d.map, dan: d.dan, mod: d.mod });
      const known = hasMap(cur), lv = levelOf(cur);
      if (!cur.failed && !cur.grade) { writeWord(cur); if (performance.now() - shownAt > 1000) writeAcc(seen(cur)); }      // an LN map asks for more
      note(known ? "" : "none");
      hideIn(leaving === run ? LEAVE_MS : HOLD_MS);              // from now: this is what was waited for
      if (!known) return;
      paint(mapEl, cur.map);
      mapEl.querySelector(".rs-k").textContent = cur.mod ? `MAP · ${cur.mod}` : "MAP";
      mapEl.hidden = false;
      you.hidden = !lv;
      el.classList.toggle("solo", !lv);
      if (canAnimateNow()) {
        const to = word.getBoundingClientRect(), k = mid.getBoundingClientRect().width / (mid.offsetWidth || 1) || 1;       // the card may be zoomed
        const dx = (from.left + from.width / 2 - to.left - to.width / 2) / k, dy = (from.top - to.top) / k;
        mid.animate([{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "none" }], { duration: 420, easing: EASE });
        [[mapEl, 18], [you, -18]].forEach(([b, x]) => b.animate([{ opacity: 0, transform: `translateX(${x}px)` }, { opacity: 1, transform: "none" }], { duration: 420, easing: EASE }));
      }
      land(mapEl, false);
      if (lv) travel(cur, lv, run);
    }
    // the right emblem starts at the map's dan and climbs (or falls), dan by
    // dan, to the one it was played at
    function travel(r, lv, id) {
      const from = L.level(r.map.dp).i, dir = Math.sign(lv.i - from), steps = Math.abs(lv.i - from);
      you.classList.add("moving");
      paint(you, reform(from, -1));
      const end = () => {
        if (id !== run) return;
        const now = levelOf(cur) || lv;
        you.classList.remove("moving");
        paint(you, reform(now.i, now.q));
        land(you, true);
      };
      if (!canAnimateNow() || !steps) { later(end, canAnimateNow() ? 900 : 0); return; }
      for (let k = 1; k < steps; k++) later(() => { if (id === run) paint(you, reform(from + dir * k, -1)); }, 900 + k * 130);
      later(end, 900 + steps * 130);
    }

    function update(acc, id, even, v2) {
      if (cur && id && cur.id && id !== cur.id) { hide(); return; }        // another score was opened: it brings its own
      if (cur && id) cur.id = id;
      if (!cur || !(acc > 0) || cur.failed || cur.grade) return;
      const news = even > 0 && Math.abs(even - (cur.even || 0)) >= 0.005;
      if (even > 0) { cur.even = even; cur.v2 = v2 || 0; }
      if (!news && Math.abs(acc - cur.acc) < 0.005) return;
      const late = performance.now() - shownAt > 1000, had = !you.hidden;
      cur.acc = acc;
      writeWord(cur);
      accEl.hidden = false;
      if (late) writeAcc(seen(cur));
      const lv = levelOf(cur);
      you.hidden = !lv;
      el.classList.toggle("solo", !lv);
      if (lv && !had) travel(cur, lv, run);
      else if (lv && !you.classList.contains("moving")) paint(you, reform(lv.i, lv.q));
    }
    // Etterna: the judge was changed on the results screen
    function regrade(r) {
      if (!cur || !cur.grade || cur.failed) return false;        // nothing of it is on screen
      if (r.acc === cur.acc && r.grade.text === cur.grade.text && r.grade.judge === cur.grade.judge && r.even === cur.even) return true;
      Object.assign(cur, r);
      writeWord(cur);
      accEl.hidden = false;
      if (performance.now() - shownAt > 1000) { writeAcc(r.acc); hideIn(HOLD_MS); }
      const lv = levelOf(cur);                                   // its hits came a moment after it
      if (lv && you.hidden) { you.hidden = false; el.classList.remove("solo"); travel(cur, lv, run); }
      return true;
    }
    function hide() {
      timers.forEach(clearTimeout);
      timers = [];
      clearTimeout(ends);
      run++;
      cur = null;
      you.classList.remove("moving");
      el.classList.remove("show");
      el.setAttribute("aria-hidden", "true");
    }
    let leaving = 0;
    function leave() {
      if (!cur || leaving === run) return;
      leaving = run;
      hideIn(Math.max(0, shownAt + LEAVE_MS - performance.now()));
    }
    return { show, dan, update, regrade, leave, hide };
  }
  // tosu and the bridges send the accuracy as 0-1 or as 0-100
  const percent = (a) => { const v = Number(a); return Number.isFinite(v) && v > 0 ? (v <= 1 ? v * 100 : Math.min(100, v)) : 0; };
  root.ResultSplash = { create, percent };
})(window);
