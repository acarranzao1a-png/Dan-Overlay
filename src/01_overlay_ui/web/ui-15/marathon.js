/* The marathon mode of skin 15 (Settings > Visual > Marathon mode).
 *
 *   it starts   the letters of the dan fold away, the emblem steps back and a ring
 *               is drawn round it, one arc for each song; the course's name opens
 *   a play      the arc of the song that sounds fills with its time; under the name,
 *               the accuracy of the whole play (ScoreV1's).  A song that
 *               ended under 96 % leaves its arc red
 *   it ends     each arc flies to its line of a list and leaves there the accuracy
 *               of that song; the total grows out of the number of the play
 *
 * Nothing else is shown: what the skin is, simple, with the picture behind.
 * The counts of a song are the play's minus those it started with, as in Course
 * (ui-14/skin.js).
 *
 *   JoshMarathon.create(o) ->
 *     on              it is on the screen (the skin's own text is not)
 *     grow            the size of the emblem now, 1 as always
 *     setCourse(p)    the chart's timeline (course_data.py), or null: another map
 *     songs(p)        the dan of each song alone (live_levels.py): while it is played, the
 *                     name and the emblem are its own; the total goes by the marathon's
 *     report(p)       time, state and judgements (~7 times a second)
 *     step(now)       one frame -> something still moves
 *     layout()        the page or the settings changed;   leave()   back to the dan
 *     follow(t)       the transform of the skin's text in a drop
 */
(function (root) {
  "use strict";
  const BAD = "#ff4d5e", INK = "#06080e", TAU = Math.PI * 2, GAP = 0.07;       // GAP: half of what is left between two arcs
  const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v), px = (v) => `${v.toFixed(2)}px`;
  const OUT = "cubic-bezier(.5,0,.75,0)", IN = "cubic-bezier(.16,1,.3,1)", BACK = "cubic-bezier(.3,1.5,.5,1)", GLIDE = "cubic-bezier(.6,0,.12,1)";
  const box = (cls, into) => { const e = document.createElement("div"); e.className = cls; if (into) into.append(e); return e; };

  function create(o) {
    const { hud, S } = o;
    const ring = document.createElement("canvas"), ctx = ring.getContext("2d"), layer = box("jt-text jt-mt");
    ring.className = "jt-mr"; ring.setAttribute("aria-hidden", "true");
    o.text.before(ring); o.text.after(layer);
    // an item: a point of the page, and what stands on it, which is what moves
    const item = (cls) => { const at = box(`m-at ${cls}`, layer), el = box("m-in", at); return { at, el }; };
    const name = item("m-name"), acc = item("m-acc"), title = item("m-title"), total = item("m-total"), list = box("m-list", layer);
    const put = (it, x, y) => { it.at.style.left = px(x); it.at.style.top = px(y); };

    let course = null, P = null, phase = 0, turn = 0, leftAt = 0;       // phase: 0 the dan, 1 the ring, 2 the end
    let t0 = -1e9, shown = 0, target = 0, written = "", drawn = "", G = null, nameWord = null, totalWord = null, grow = 1, rows = [];
    const stages = () => (course && course.stages) || [];
    const quick = () => o.still();
    const move = (el, frames, ms, more = {}) => el.animate(frames, { easing: IN, fill: "backwards", ...more, duration: quick() ? 1 : ms, delay: quick() ? 0 : more.delay || 0 });
    const later = (ms, fn) => { const my = turn; setTimeout(() => { if (my === turn) fn(); }, quick() ? 0 : ms); };

    // ── the play: judgements -> accuracy of each song and of all ─────────────
    // as the game shows it (`how`: what a rainbow 300 is worth, and whether it cuts the
    // decimals);  v1: as ScoreV1, for the dan it was played at
    let how = { best: 300, cut: false };
    const worth = (w, n, g) => L.accOf(w, n, g, how.best), v1 = (w, n) => L.accOf(w, n);
    const two = (v) => L.shown(v, how.cut);
    const notesOf = (s) => (P.v2 ? s.n_lazer : s.n);
    const ends = () => { let c = 0; return stages().map((s) => (c += notesOf(s))); };
    function newPlay(v2, N = 0, W = 0, R = 0) {
      P = { v2: !!v2, N, W, R, ms: 0, over: false, game: 0, results: false, st: stages().map(() => ({ n0: 0, w0: 0, g0: 0, done: false, unknown: false, acc: 0, v1: 0, at: -1e9 })) };
      // joined late: the songs that are over cannot be told apart
      const B = ends();
      let k = 0;
      while (N > 0 && k < B.length - 1 && N >= B[k]) { P.st[k].done = P.st[k].unknown = true; k++; }
      if (N > 0 && P.st[k]) { P.st[k].n0 = N; P.st[k].w0 = W; P.st[k].g0 = R; P.st[k].late = N - (k ? B[k - 1] : 0) > 40; }
      shown = target = worth(W, N, R);
      if (phase === 2) { turn++; clear(); phase = 0; enter(); }                          // played again from the results
    }
    // marks: the counts at the end of each song, kept by the program (stage_marks.py)
    function count(h, v2, ms, ended, marks) {
      const n = (k) => Number(h[k]) || 0, N = n("geki") + n("300") + n("katu") + n("100") + n("50") + n("0");
      const W = 300 * (n("geki") + n("300")) + 200 * n("katu") + 100 * n("100") + 50 * n("50"), R = n("geki");
      // a retry starts the counts again, and the song with them; an empty score on the way to the results is the same play
      if (P ? N < P.N && (ended || ms > P.ms - 50) : ended) return;
      if (!P) newPlay(v2, N, W, R); else if (N < P.N) newPlay(v2);
      Object.assign(P, { v2: !!v2, N, W, R, ms });
      const B = ends();
      for (let k = P.st.findIndex((s) => !s.done); k >= 0 && k < B.length && N >= B[k]; k++) {
        const s = P.st[k], next = P.st[k + 1];
        s.done = true; s.at = performance.now(); s.n = N - s.n0;
        if (next && phase === 1) traceRing(k);
        if (s.late || (N - B[k] > 40 && next)) s.unknown = true; else { s.acc = worth(W - s.w0, N - s.n0, R - s.g0); s.v1 = v1(W - s.w0, N - s.n0); }
        if (next) { next.n0 = N; next.w0 = W; next.g0 = R; next.late = N - B[k] > 40; }
      }
      if (P.st.some((s) => s.unknown || s.late)) L.fillStages(P.st, marks, how.best);
      target = worth(W, N, R);
    }
    function over() {                                       // the last note was played, or the game shows the results
      if (!P || P.over || phase !== 1) return;
      P.over = true;
      for (const s of P.st) if (!s.done) { s.done = true; if (P.N > s.n0 && !s.late && s === P.st.find((x) => x.last)) { s.acc = worth(P.W - s.w0, P.N - s.n0, P.R - s.g0); s.v1 = v1(P.W - s.w0, P.N - s.n0); } else s.unknown = true; }
      if (document.documentElement.dataset.resultFx !== "off") later(P.results ? 250 : 800, finale);
    }

    // ── where everything goes: U is a hundredth of the height, less if it is narrow ──
    const span = (cls, t) => { const e = document.createElement("span"); e.className = cls; e.textContent = t; return e; };
    const flat = (text, cls = "") => { const e = span(`m-w ${cls}`, ""); e.append(span("o", text), span("f", text)); return e; };
    function measure() {
      const { W, H, D, U } = o.size(), whole = 41.7 * U * S.logo, w = 1.67 * U, r = Math.min(whole, 0.475 * Math.min(W, H) - w), n = stages().length;
      const fit = Math.min(1, 84 / (n * 12.25));
      return { W, H, D, U, r, w, n, grow: (0.868 * r) / Math.max(1, whole), side: 30.2 * U, listX: W / 2 + 28.9 * U, rowFs: 8.05 * U * fit, step: 12.25 * U * fit, X: W / 2, Y: H / 2 };
    }
    // the dan that is seen: the one of the song that is played, and the marathon's at the end
    let own = [], asked = null, song = null, songK = -1, since = 0;
    const d = () => song || o.dan();
    const nowK = () => { const k = P ? P.st.findIndex((s) => !s.done) : 0; return k < 0 ? P.st.length - 1 : k; };
    // it goes to the next song's when its rest is ending, not over the result of the last one
    async function toSong() {
      const k = nowK(), dp = own[k], s = stages()[k];
      if (phase !== 1 || !dp || k === songK || !o.dan().course || performance.now() - since < (o.ai() ? 2100 : 1100) || (k > 0 && s && o.songNow() < s.start - 2200)) return;
      songK = k;
      const next = await o.danOf(dp);
      if (phase !== 1 || songK !== k || !next.em) return;
      const same = d().i === next.i; song = next; layer.style.setProperty("--ma", next.look.a); drawn = "";
      if (same) { o.wake(); return; }
      const old = nameWord; setName(old); o.redraw(next.em);
      if (old) { fold(old); setTimeout(() => old.el.remove(), quick() ? 0 : 420); }
      open(nameWord, 180);
      move(o.emb, [{ opacity: 0, transform: "scale(.86)" }, { opacity: getComputedStyle(o.emb).opacity, transform: "none" }], 460, { easing: BACK });
      o.wake();
    }
    const whole = () => { if (!song) return; song = null; songK = -1; o.redraw(null); layer.style.setProperty("--ma", o.dan().look.a); };
    function setName(keep) {
      if (nameWord && nameWord !== keep) nameWord.el.remove();
      nameWord = o.word({ look: d().look, name: Array.from(d().course || d().name.join("")) }, box("jt-name", null), 17.2 * G.U * S.dan, 0.93 * G.W, name.el);
      const a = 11.1 * G.U * S.msd, gap = 3.6 * G.U, h = nameWord.fs + gap + a;
      layer.style.setProperty("--acc", px(a));
      put(name, G.X, G.Y - h / 2 + nameWord.fs / 2); put(acc, G.X, G.Y + h / 2 - a / 2); G.accY = G.Y + h / 2 - a / 2; G.acc = a;
    }
    function write(v) {                                     // the accuracy, each figure in a place of its own: it does not shake
      const t = P && P.N ? two(v) : "";
      if (t === written) return;
      if (t.length !== written.length) {
        acc.el.textContent = "";
        for (const c of t) { const e = flat(c, c === "." ? "dot" : "fig"); acc.el.append(e); }
        if (t) acc.el.append(flat("%", "pc"));
        if (t && !written && phase === 1) move(acc.el, [{ opacity: 0, transform: `translateY(${px(3 * G.U)})` }, { opacity: 1, transform: "none" }], 420);
      } else for (let i = 0; i < t.length; i++) if (t[i] !== written[i]) for (const e of acc.el.children[i].children) e.textContent = t[i];
      written = t;
    }

    // ── the ring ─────────────────────────────────────────────────────────────
    const reach = (k) => {                                  // how much of the song k has gone by
      const s = stages()[k], x = P && P.st[k];
      return x && x.done ? 1 : !P ? 0 : clamp((o.songNow() - s.start) / Math.max(1, s.end - s.start));
    };
    function drawRing(now) {
      const come = quick() ? 1 : clamp((now - t0 - 140) / 760), q = TAU / G.n, gap = Math.min(GAP, q * 0.12), full = q - gap * 2;
      const to = 1 - (1 - come) ** 3, parts = stages().map((_, k) => reach(k)), lit = P ? P.st.map((s) => (quick() ? 0 : clamp(1 - (now - s.at) / 620))) : [];
      const key = `${to.toFixed(3)}|${parts.map((v) => Math.round(v * full * G.r * 3))}|${lit.map((v) => Math.round(v * 30))}|${P ? P.st.map((s) => (s.done && !s.unknown && !L.tierAt(L.goesBy(s)) ? 1 : 0)) : ""}`;
      if (key === drawn) return come < 1;
      drawn = key;
      const n = Math.ceil((G.r + G.w * 2.4) * 2 * G.D), c = n / 2, R = G.r * G.D, a = d().look.a;
      if (ring.width !== n) { ring.width = ring.height = n; ring.style.width = ring.style.height = px(n / G.D); ring.style.left = px(G.X - n / G.D / 2); ring.style.top = px(G.Y - n / G.D / 2); }
      ctx.clearRect(0, 0, n, n); ctx.lineCap = "round";
      const arc = (k, part, color, w) => {
        const from = k * q + gap - TAU / 4, end = from + full * part;
        ctx.strokeStyle = color; ctx.lineWidth = w * G.D; ctx.beginPath(); ctx.arc(c, c, R, from, Math.max(from + 0.001, end)); ctx.stroke();
      };
      for (let k = 0; k < G.n; k++) {
        const seen = clamp(to * G.n * 1.15 - k), s = P && P.st[k], bad = s && s.done && !s.unknown && !L.tierAt(L.goesBy(s));       // the hand that draws it goes round once
        if (seen <= 0) continue;
        arc(k, seen, INK, G.w * 1.85); arc(k, seen, "rgba(255,255,255,.2)", G.w);
        if (parts[k] > 0) arc(k, Math.min(seen, parts[k]), bad ? BAD : a, G.w);
        if (lit[k] > 0) { ctx.globalAlpha = lit[k]; arc(k, 1, "#fff", G.w * (1 + 0.7 * lit[k])); ctx.globalAlpha = 1; }                 // a song ended
      }
      return come < 1 || lit.some((v) => v > 0);
    }

    // ── the changes ──────────────────────────────────────────────────────────
    let still = "";
    function emblem(x, y, k, ms, delay = 0) {               // it goes from where it is seen
      const to = `translate(${px(x)}, ${px(y)}) scale(${k.toFixed(4)})`, from = getComputedStyle(o.logo).transform;
      for (const a of o.logo.getAnimations()) a.cancel();
      grow = k; o.logo.style.transform = k === 1 && !x && !y ? "" : to;
      move(o.logo, [{ transform: from === "none" ? "translate(0px, 0px) scale(1)" : from }, { transform: to }], ms, { easing: GLIDE, delay });
    }
    const fold = (word, ms = 240) => word.on.forEach((q, i) => {
      const far = Math.abs(i - (word.on.length - 1) / 2);
      move(q.l, [{ transform: "none", opacity: 1 }, { transform: "scale(.1, 1)", opacity: 0 }], ms, { delay: far * 14, easing: OUT, fill: "both" });
    });
    function open(word, delay) {                            // as the skin opens a name: from bars, the middle first
      word.on.forEach((q, i) => {
        const at = delay + Math.abs(i - (word.on.length - 1) / 2) * Math.min(38, 190 / word.on.length);
        move(q.l, [{ transform: "scale(.105, 1.1)", opacity: 0 }, { transform: "scale(.105, 1.1)", opacity: 1, offset: 0.05 }, { transform: "none", opacity: 1 }], 470, { delay: at, easing: BACK });
        move(q.hi, [{ opacity: 1 }, { opacity: 0 }], 480, { delay: at + 90, easing: "ease-out" });
      });
    }
    function clear() {                                      // the page of the end, gone
      for (const e of [title.el, total.el, list]) e.textContent = "";
      layer.querySelectorAll(".m-dot, .m-lvl").forEach((e) => e.remove());
      totalWord = null; rows = []; still = "";
    }
    // ── a dan made with AI (../ai/ai-dan.js): its eyes draw what the marathon shows ──
    const L = window.DanLevels;
    const face = () => ({ i: d().i, host: hud, emb: { x: G.X, y: G.Y, s: o.size().U * 80 * S.logo * grow }, u: G.U * 34 });
    const onRing = (turns) => { const a = turns * TAU - TAU / 4; return [G.X + G.r * Math.cos(a), G.Y + G.r * Math.sin(a)]; };
    function traceRing(k) {                                 // the whole ring as it is drawn, or the arc of a song that ended
      const ai = o.ai(); if (!ai || quick() || !G || phase !== 1 || (k >= 0 && ai.playing)) return;
      ai.engrave({ ...face(), hits: [{ at: 200, ms: k >= 0 ? 520 : 700, path: (u) => onRing(k >= 0 ? (k + 0.08 + 0.84 * u) / G.n : Math.min(1, 1.15 * (1 - (1 - u) ** 3))) }] });
    }
    let halted = false, mending = 0;
    function halt(on) {                                     // a pause: it stops generating
      const ai = o.ai(); if (on === halted) return;
      halted = on; clearInterval(mending);
      if (!ai || quick() || !d().em) { if (!on) o.redraw(song && song.em); return; }
      let q = on ? 1 : 0.3; const to = on ? 0.3 : 1, cv = document.createElement("canvas");
      mending = setInterval(() => {
        q += Math.sign(to - q) * 0.12;
        if (on ? q <= to : q >= to) { clearInterval(mending); if (!on) { o.redraw(song && song.em); return; } q = to; }
        o.redraw(ai.unmade(d().em, 0.12 + 0.8 * q, Math.round(q * 40), cv));
      }, 55);
    }
    function enter() {
      if (phase || !S.marathon || !P || !course || !course.marathon || stages().length < 2 || !o.ready()) return;
      const my = ++turn, was = o.shown();
      phase = 1; t0 = since = performance.now(); drawn = written = ""; G = measure();
      clear(); hud.classList.add("mara");
      layer.style.setProperty("--ma", d().look.a);
      for (const it of [name, acc]) for (const a of it.el.getAnimations()) a.cancel();
      acc.el.textContent = ""; setName();
      ring.getAnimations().forEach((a) => a.cancel());
      if (!hud.classList.contains("run")) {
        fold(was);
        for (const e of o.extras) move(e, [{ opacity: getComputedStyle(e).opacity }, { opacity: 0 }], 200, { easing: "ease-in", fill: "both" });
        later(330, () => { hud.classList.add("run"); for (const e of [...was.on.map((q) => q.l), ...o.extras]) e.getAnimations().forEach((a) => a.cancel()); });
      }
      open(nameWord, 330);
      emblem(0, 1.04 * G.U, G.grow, 760);
      shown = target; write(shown); drawRing(t0);
      if (written) move(acc.el, [{ opacity: 0, transform: `translateY(${px(3 * G.U)})` }, { opacity: 1, transform: "none" }], 460, { delay: 620 });
      if (o.ai() && !quick()) { t0 += 1000; later(940, () => traceRing(-1)); }
      if (my === turn) o.wake();
    }
    const said = () => two(P.game || worth(P.W, P.N, P.R));
    function setTotal() {
      if (totalWord) totalWord.el.remove();
      still = said();
      totalWord = o.word({ look: d().look, name: Array.from(`${still}%`) }, box("jt-name", null), 20.6 * G.U * S.dan, 98 * G.U, total.el);
    }
    // what stands at the end
    function page() {
      const x = G.X - G.side, half = ((G.n - 1) * G.step) / 2;
      clear(); setTotal();
      layer.style.setProperty("--title", px(7.8 * G.U)); layer.style.setProperty("--row", px(G.rowFs));
      const h = 7.8 * G.U + 3.6 * G.U + totalWord.fs;
      const w = flat(d().course || d().name.join("")); title.el.append(w);
      if (w.offsetWidth > 92 * G.U) layer.style.setProperty("--title", px((7.8 * G.U * 92 * G.U) / w.offsetWidth));
      put(title, x, G.Y - h / 2 + 3.9 * G.U); put(total, x, G.Y + h / 2 - totalWord.fs / 2); G.totalY = G.Y + h / 2 - totalWord.fs / 2;
      rows = P.st.map((s, k) => {
        const at = box("m-row", list), num = flat(String(k + 1), "no"), val = flat(s.unknown ? "—" : two(s.acc)), bad = !s.unknown && !L.tierAt(L.goesBy(s)), y = G.Y - half + k * G.step;
        at.style.left = px(G.listX); at.style.top = px(y); at.append(num, val); if (bad) at.classList.add("bad");
        if (!s.unknown && d().course && d().dp) {           // the dan each song was played at, from its own
          const im = new Image(); im.src = o.icon(L.playedOut(own[k] || d().dp, s.v1, s.n, notesOf(stages()[k])).i); im.className = "m-dan"; at.append(im);
        }
        return { num, val, bad, y, at };
      });
      if (d().course && d().dp && P.N) {
        const e = box("m-at m-lvl", layer), all = P.game || worth(P.W, P.N, P.R); e.style.left = px(x); e.style.top = px(G.Y + h / 2 + 5.4 * G.U);
        e.append(flat(all >= 90 ? `PLAYED AT ${L.lvName(L.playedOut(d().dp, v1(P.W, P.N), P.N, ends().pop()))}` : "UNDER 90%"));
      }
    }
    function finale() {
      if (phase !== 1 || !P) return;
      whole(); phase = 2; turn++; G = { ...measure(), accY: G.accY, acc: G.acc };
      const old = nameWord, from = G.accY, small = G.acc;
      page();
      fold(old);
      move(ring, [{ opacity: 1 }, { opacity: 0 }], 420, { delay: 120, easing: "ease-in", fill: "both" });
      // each song goes to its line
      rows.forEach((r, k) => {
        const a = ((k + 0.5) / G.n) * TAU, x0 = G.X + G.r * Math.sin(a), y0 = G.Y - G.r * Math.cos(a), x1 = G.listX + G.rowFs * 0.25, at = 140 + k * 85, e = box("m-dot", layer), go = 620;
        e.style.width = e.style.height = px(G.w * 2.1); e.style.marginLeft = e.style.marginTop = px(-G.w * 1.05); if (r.bad) e.style.background = BAD;
        move(e, [{ transform: `translate(${px(x0)}, ${px(y0)}) scale(.4)`, opacity: 0 }, { transform: `translate(${px(x0)}, ${px(y0)}) scale(1)`, opacity: 1, offset: 0.14, easing: GLIDE },
          { transform: `translate(${px(x1)}, ${px(r.y)}) scale(1)`, opacity: 1, offset: 0.92 }, { transform: `translate(${px(x1)}, ${px(r.y)}) scale(1.7)`, opacity: 0 }], go, { delay: at, easing: "linear", fill: "both" })
          .finished.then(() => e.remove(), () => e.remove());
        move(r.num, [{ opacity: 0, transform: "scale(.4)" }, { opacity: 1, transform: "none" }], 300, { delay: at + go * 0.9, easing: BACK });
        move(r.val, [{ opacity: 0, transform: `translateX(${px(-4 * G.U)})` }, { opacity: 1, transform: "none" }], 460, { delay: at + go * 0.95 });
      });
      emblem(-G.side, 0, 1, 820, 60);
      // the total comes out of the number of the play, and the name over it
      move(acc.el, [{ opacity: 1 }, { opacity: 0 }], 130, { delay: 70, easing: "linear", fill: "both" });
      move(total.el, [{ opacity: 0, transform: `translate(${px(G.side)}, ${px(from - G.totalY)}) scale(${(small / totalWord.fs).toFixed(4)})` }, { opacity: 1, offset: 0.16 }, { opacity: 1, transform: "none" }], 820, { delay: 60, easing: GLIDE });
      move(title.el, [{ opacity: 0, transform: `translateY(${px(3 * G.U)})` }, { opacity: 1, transform: "none" }], 480, { delay: 620 });
      const ai = o.ai();
      if (ai && !quick()) {                                 // each line comes out as the eyes get to it
        const list = [...rows.map((r) => [r.at, r.y, G.rowFs * 1.3, G.listX, 46 * G.U]), ...[...layer.querySelectorAll(".m-lvl")].map((e) => [e, G.Y + 14 * G.U, 5 * G.U, G.X - G.side - 28 * G.U, 56 * G.U])];
        for (const [e] of list) e.style.opacity = 0;
        later(1000, () => {
          if (phase !== 2) return;
          const f = face(); f.emb.x -= G.side;
          ai.engrave({ ...f, hits: list.map(([e, y, h, x, w], k) => ({ at: 180 + k * 330, ms: 270, box: { x, y: y - h / 2, w, h }, cover: e, x: k < rows.length ? x : G.X - G.side })) });
        });
      }
      later(900, () => { if (nameWord) { nameWord.el.remove(); nameWord = null; } acc.el.textContent = ""; written = ""; for (const it of [name, acc]) it.el.getAnimations().forEach((a) => a.cancel()); });
      o.wake();
    }
    // back to the dan, from whatever is seen
    function leave() {
      if (!phase) return;
      whole();
      const my = ++turn, words = phase === 1 ? [ring, layer] : [layer];
      phase = 0; hud.classList.remove("run");
      for (const e of [...o.extras, ...o.shown().on.map((q) => q.l)]) e.getAnimations().forEach((a) => a.cancel());
      const gone = words.map((e) => move(e, [{ opacity: 1 }, { opacity: 0 }], 200, { easing: "ease-in", fill: "both" }));
      emblem(0, 0, 1, 460);
      o.back();
      Promise.all(gone.map((a) => a.finished)).then(() => {
        if (my !== turn) return;
        hud.classList.remove("mara"); clear();
        if (nameWord) { nameWord.el.remove(); nameWord = null; }
        acc.el.textContent = ""; written = drawn = ""; ring.width = ring.height = 0;
        gone.forEach((a) => a.cancel());
      }, () => { });
    }

    // Neither a play nor its results: the menu.  It waits a moment first, for the results
    // or because the game only said so by mistake
    let leaveTimer = 0;
    function leaving() {
      clearTimeout(leaveTimer);
      if (!leftAt || !(P || phase)) return;
      const rest = (!P || P.results ? 0 : P.over ? 4000 : 900) - (performance.now() - leftAt);
      if (rest > 0) leaveTimer = setTimeout(leaving, rest + 5); else { P = null; leave(); }
    }

    return {
      get on() { return phase > 0; }, get phase() { return phase; }, get grow() { return grow; }, get play() { return P; },
      leave,
      setCourse(p) {
        const same = p && course && p.md5 === course.md5 && (p.stages || []).length === stages().length && !!p.marathon === !!course.marathon;
        if (same) { course = p; return; }
        leave(); P = null; course = p && p.available ? p : null; own = []; asked = null;
      },
      forget() { own = []; asked = null; },                 // another rate
      songs(p) { own = p.own || []; void toSong(); },
      report(p) {
        const state = Number(p.game_state) || 0;
        if (p.hits) how = { best: Number(p.max_weight) || 300, cut: !!p.lazer };
        if (o.ai()) halt(state === 2 && !!p.paused && phase === 1);
        if (!course || !course.marathon) { P = null; if (phase) leave(); return; }
        if (state === 2) {
          leftAt = 0;
          if (p.hits) count(p.hits, p.score_v2, Number(p.ms) || 0, false, p.marks); else if (!P) newPlay(p.score_v2);
          if (asked !== course) { asked = course; o.askSongs(); }
          enter(); void toSong();
          if (P.st.length && P.st[P.st.length - 1].done) over();
        } else if (state === 7) {
          leftAt = 0;
          if (!P) return;
          if (p.hits) count(p.hits, p.score_v2, P.ms, true, p.marks);
          P.results = true;
          if (p.results_ready !== false) P.game = root.ResultSplash ? root.ResultSplash.percent(p.results_accuracy) : (Number(p.results_accuracy) || 0) * (Number(p.results_accuracy) <= 1 ? 100 : 1);
          const s = P.st.find((x) => !x.done); if (s) s.last = true;
          over();
          if (phase === 2 && still !== said()) setTotal();
        } else if (P || phase) {
          if (!leftAt) leftAt = performance.now();
          leaving();
        }
        if (phase && quick()) this.step(performance.now());
      },
      step(now) {
        if (phase !== 1) return false;
        const far = target - shown;
        shown = Math.abs(far) < 0.004 || quick() ? target : shown + far * 0.18;
        write(shown);
        return drawRing(now) || shown !== target;
      },
      layout() {
        if (!phase) return;
        turn++; G = { ...measure() }; drawn = "";
        for (const e of [layer, o.logo, ring]) e.getAnimations({ subtree: true }).forEach((a) => a.cancel());
        hud.classList.add("run"); layer.style.setProperty("--ma", d().look.a);
        if (phase === 1) {
          if (!S.marathon) { leave(); return; }
          if (song) o.redraw(song.em);
          setName(); written = ""; write(shown); t0 = -1e9; ring.width = 0; drawRing(performance.now());
          grow = G.grow; o.logo.style.transform = `translate(0px, ${px(1.04 * G.U)}) scale(${grow.toFixed(4)})`;
          if (P && P.over && document.documentElement.dataset.resultFx !== "off") later(300, finale);
        } else {
          if (!S.marathon) { leave(); return; }
          if (nameWord) { nameWord.el.remove(); nameWord = null; }
          acc.el.textContent = ""; written = ""; ring.width = ring.height = 0;
          page(); grow = 1; o.logo.style.transform = `translate(${px(-G.side)}, 0px) scale(1)`;
        }
      },
      follow(t) { layer.style.transform = t; },
    };
  }
  root.JoshMarathon = { create };
})(window);
