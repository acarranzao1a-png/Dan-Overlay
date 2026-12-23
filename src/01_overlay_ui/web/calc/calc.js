/* What the skins that draw the dan themselves share for the wait for a result:
 * Pulse (ui-13), Course (ui-14) and Josh Type Shit v2 (ui-15).  How each of them
 * looks while it waits is its own; this is only what would be the same in all.
 *
 *   passing(category, seed)  which grey emblems of ghosts.webp go by in a mode
 *   set(category)            the same, in order
 *   ghosts()                 that sheet, one grey emblem at a time
 *   filtered(canvas, im, f, room)  a picture with a filter, worked out once
 *   timing(o)                when it starts, aims, lands and ends
 *   readout(o)               numbers that count, over the page's own
 *   letters(el, host)        where each letter of a text is
 *   lines(list, o)           lines of text that change
 *   card(o)                  the picture behind the card that changes */
(function (root) {
  "use strict";
  const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v), lerp = (a, b, t) => a + (b - a) * t;
  const part = (t, from, dur) => clamp((t - from) / dur), smooth = (t) => t * t * (3 - 2 * t);
  const outExpo = (t) => (t >= 1 ? 1 : 1 - 2 ** (-10 * t)), inOut = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
  const outBack = (t, s = 1.7) => 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2;

  // ── the sheet of emblems (tools/skins/make_mode_emblems.py --sheet) ──────
  const COLS = 8, HERE = document.currentScript ? document.currentScript.src.replace(/[^/]*$/, "") : "../calc/";
  // where the emblems of each mode start, how many there are, and a step that goes through all of them
  const SETS = { reform: [0, 20, 7], celestial: [20, 7, 3], signicial: [27, 10, 3], ln: [37, 16, 5] };
  const TIERS = ["beginner", "intermediate", "expert", "mastery", "ascension", "transcendence", "singularity"];
  const setOf = (category) => { const c = String(category || "").toLowerCase(); return SETS[Object.keys(SETS).find((k) => c.startsWith(k)) || "reform"]; };
  function passing(category, seed) {
    const [at, n, step] = setOf(category);
    return (i) => at + (((seed + i * step) % n) + n) % n;
  }
  // which of its set an emblem is, from 0 ("../result/emblems/ln-12.webp" -> 11);  -1: none
  function place(url) {
    const m = /([a-z]+)(?:-(\d+))?\.webp$/.exec(String(url || ""));
    return !m ? -1 : m[2] ? +m[2] - 1 : TIERS.indexOf(m[1]);
  }
  function ghosts() {
    const N = 160, made = new Map();
    let sheet = null, want = "", have = -1, timer = 0;
    // opening the sheet takes some 70 ms the first time: done when nothing moves, a set at a time
    function prepare() {
      timer = 0;
      const [at, n] = setOf(want);
      if (!sheet || at === have) return;
      have = at;
      for (let k = at; k < at + n; k++) grey(k);
    }
    setTimeout(() => { const im = new Image(); im.onload = () => { sheet = im; prepare(); }; im.src = `${HERE}ghosts.webp`; }, 200);
    const grey = (k) => {
      if (made.has(k)) return made.get(k);
      if (!sheet) return null;
      const cv = document.createElement("canvas"), c = cv.getContext("2d"), s = sheet.naturalWidth / COLS;
      cv.width = cv.height = N;
      c.imageSmoothingQuality = "high"; c.filter = "grayscale(1) brightness(1.12)";
      c.drawImage(sheet, (k % COLS) * s, Math.floor(k / COLS) * s, s, s, 0, 0, N, N);
      made.set(k, cv);
      return cv;
    };
    // the mode of the last result: its emblems will be the next ones
    grey.of = (category) => { want = category; if (!timer) timer = setTimeout(prepare, 1500); };
    return grey;
  }

  // A picture drawn once with a filter, in a canvas `room` times as large as it, so that
  // the blur has where to end.  In the style sheet the same filter is worked out again
  // in every frame that the emblem moves
  function filtered(cv, im, filter, room) {
    const n = 150, m = n / room;
    cv.width = cv.height = n;                                // (and empty)
    if (!im || !im.complete || !im.naturalWidth) return;
    const c = cv.getContext("2d", { willReadFrequently: true }), r = Math.min(m / im.naturalWidth, m / im.naturalHeight), w = im.naturalWidth * r, h = im.naturalHeight * r;
    c.filter = filter;
    try { c.drawImage(im, (n - w) / 2, (n - h) / 2, w, h); } catch (_) { }
  }

  // ── when ─────────────────────────────────────────────────────────────────
  /* o: { still()    nothing may move now
   *      wake()     there is something to draw
   *      begin()    the wait starts, from what is seen, whatever that is
   *      show(d)    the result d at once
   *      aim(d)     the result d is here: everything goes towards it.  -> in how many ms it gets there
   *      hit()      it got there
   *      draw(now, a, b)  a: ms since it started;  b: ms since the hit, below 0 on the way to it,
   *                 null while there is no result.  -> something still moves
   *      end()      everything as it is at rest
   *      none()     there is no result, and there was none before } */
  function timing(o) {
    const LEAST = 430, GIVE_UP = 15000;                      // it is seen at least this long
    let st = 0, t0 = 0, tr = 0, th = 0, next = null, last = null, was = "";      // st: 0 off, 1 waiting, 2 aiming, 3 landed
    const begin = () => { st = 1; t0 = performance.now(); next = null; o.begin(); o.wake(); };
    const me = {
      get on() { return st > 0; }, get busy() { return st === 1; },
      start() { if (st === 1) next = null; else if (!o.still()) begin(); },
      // -> true: it will be shown when its time comes;  false: the caller shows it
      result(d) {
        const key = JSON.stringify(d), same = key === was;
        last = d; was = key;
        if (st > 1) { if (same) return true; me.stop(); }    // the same one again, while it is still landing
        if (!st) return false;
        if (o.still()) { me.stop(); return false; }
        next = d; tr = Math.max(performance.now(), t0 + LEAST); o.wake();
        return true;
      },
      cancel() { if (st !== 1 || next) return; if (last) me.result(last); else { me.stop(); o.none(); } },
      step(now) {
        if (!st) return false;
        if (o.still()) { const d = next; me.stop(); if (d) o.show(d); return false; }
        if (st === 1 && now - t0 > GIVE_UP) { me.cancel(); if (!st) return false; }
        if (st === 1 && next && now >= tr) { const d = next; next = null; st = 2; th = now + o.aim(d); }
        if (st === 2 && now >= th) { st = 3; th = now; o.hit(); }
        if (!o.draw(now, now - t0, st === 1 ? null : now - th) && st === 3) { st = 0; o.end(); return false; }
        return true;
      },
      stop() { if (!st) return; st = 0; next = null; o.end(); },
      // the layout changed: the pieces are not where the text is any more
      relayout() {
        if (!st) return;
        const d = next, waiting = st === 1 && !d;
        me.stop();
        if (d) o.show(d); else if (waiting) begin();
      },
    };
    return me;
  }

  // ── numbers ──────────────────────────────────────────────────────────────
  /* els: elements with a number in them ("25.09", "6.01★", "2:33", "--.--").  The
   * page may write its new one at any moment: it is kept, and written at the end.
   * skip(el): leave it alone;  form(el): how to write its value, if not as it was.
   *   begin()      from what they show
   *   each(fn, now)  fn({ i, el, v0, goal, at }) -> the value to show;  goal: the page's new one (at: since when), or null
   *   end()        what the page wrote last */
  function readout(els, skip, form) {
    let on = [];
    function read(text) {
      const m = /(\d+):(\d\d)/.exec(text);
      if (m) return { v: +m[1] * 60 + +m[2], say: (v) => { const s = Math.max(0, Math.round(v)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; } };
      const n = /(\d+|-+)(?:([.:])(\d+|-+))?/.exec(text);
      if (!n) return null;
      const dec = n[3] ? n[3].length : 0, a = text.slice(0, n.index), z = text.slice(n.index + n[0].length);
      if (n[2] === ":") return { v: 0, say: (v) => `${Math.floor(v / 60)}:${String(Math.round(v) % 60).padStart(2, "0")}` };
      return { v: /\d/.test(n[1]) ? parseFloat(n[0]) : 0, say: (v) => a + Math.max(0, v).toFixed(dec) + z };
    }
    const readAs = (el, text) => { const r = read(text), say = form && form(el); return r && say ? { ...r, say } : r; };
    return {
      begin() {
        const old = on; on = [];
        for (const el of els) {
          if (!el || !el.offsetParent || (skip && skip(el))) continue;
          const was = old.find((q) => q.el === el), r = readAs(el, el.textContent);
          if (r) on.push({ el, i: on.length, v0: r.v, say: r.say, goal: null, text: was ? was.text : el.textContent, wrote: el.textContent });
        }
      },
      each(fn, now) {
        for (const q of on) {
          const t = q.el.textContent;
          if (t !== q.wrote) { const r = readAs(q.el, t); q.text = t; q.goal = r && /\d/.test(t) ? r.v : null; q.at = now; if (r) q.say = r.say; }      // the page's new one
          q.now = fn(q); q.wrote = q.say(q.now);
          if (t !== q.wrote) q.el.textContent = q.wrote;
        }
      },
      end() { for (const q of on) if (q.el.textContent === q.wrote) q.el.textContent = q.text; on = []; },
    };
  }

  // ── letters ──────────────────────────────────────────────────────────────
  // -> [{ c, x, y, w, h, base }] in the px of `host` (Locked zooms the page);  base: the line they stand on
  let pen = null;
  function letters(el, host) {
    const out = [], h = host.getBoundingClientRect(), k = h.width / Math.max(1, host.offsetWidth) || 1, r = document.createRange(), css = getComputedStyle(el);
    pen = pen || document.createElement("canvas").getContext("2d");
    pen.font = `${css.fontWeight} ${css.fontSize} ${css.fontFamily}`;
    const m = pen.measureText("H"), up = m.fontBoundingBoxAscent / Math.max(1, m.fontBoundingBoxAscent + m.fontBoundingBoxDescent) || 0.8;
    for (const n of el.childNodes) {
      if (n.nodeType !== 3) continue;
      for (let i = 0; i < n.length; i++) {
        r.setStart(n, i); r.setEnd(n, i + 1);
        const b = r.getBoundingClientRect();
        if (b.width) out.push({ c: css.textTransform === "uppercase" ? n.data[i].toUpperCase() : n.data[i], x: (b.left - h.left) / k, y: (b.top - h.top) / k, w: b.width / k, h: b.height / k, base: (b.top - h.top + b.height * up) / k });
      }
    }
    return out;
  }

  // ── lines of text ────────────────────────────────────────────────────────
  /* list: [{ el, key() }]: el changes when key() does.  Its parent is where the old
   * one is laid, so it has to be positioned.
   * o: { moves(), out, in: keyframes, ms: [out, in, the wait of the second, between lines] } */
  function lines(list, o) {
    const [OUT_MS, IN_MS, LATER, EACH] = o.ms;
    list.forEach((it, n) => {
      let key = it.key(), snap = null, ghost = null, late = 0;
      const keep = () => {
        late = 0; snap = it.el.cloneNode(true);
        for (const e of [snap, ...snap.querySelectorAll("*")]) { e.removeAttribute("id"); e.removeAttribute("data-bind"); }      // the page must not write in it
      };
      const later = () => { if (!late) late = setTimeout(keep, 60); };
      keep();
      new MutationObserver(() => {
        const now = it.key();
        if (now === key) { later(); return; }
        const had = !!key.trim(); key = now;
        if (o.moves() && had && it.el.offsetParent) {
          if (ghost) ghost.remove();
          const g = ghost = snap, e = it.el;
          g.style.cssText = `position:absolute;margin:0;left:${e.offsetLeft}px;top:${e.offsetTop}px;width:${e.offsetWidth}px;height:${e.offsetHeight}px;pointer-events:none`;
          g.setAttribute("aria-hidden", "true"); e.after(g);
          g.animate(o.out, { duration: OUT_MS, delay: n * EACH, easing: "cubic-bezier(.5,0,.75,0)", fill: "both" }).finished.then(() => { g.remove(); if (ghost === g) ghost = null; }, () => g.remove());
          e.animate(o.in, { duration: IN_MS, delay: LATER + n * EACH, easing: "cubic-bezier(.16,1,.3,1)", fill: "backwards" });
        }
        later();
      }).observe(it.el, { childList: true, characterData: true, subtree: true });
    });
  }

  // ── the picture behind the card ──────────────────────────────────────────
  /* o: { hud, bg, still(), bare(), wake(), ms, soft, mix(c, w, h, A, B, u, k) }.  bg has the
   * picture, blurred and dimmed by the style sheet.  When the next one is loaded both
   * are painted once as they look, mix() draws every frame of the change on a canvas
   * over it, and the page's own picture is changed underneath, unseen.
   *   mix: u 0..1;  w, h: the canvas;  k: its px per px of the card;  soft: it draws no sharp edge
   *   show(url)   another map's picture ("" for none) */
  function card(o) {
    const EDGE = 24, WIDEST = 1100;                          // EDGE: how far the picture goes past the card (skin.css)
    const css = (k, d) => { const v = parseFloat(getComputedStyle(document.documentElement).getPropertyValue(k)); return Number.isFinite(v) ? v : d; };
    const cv = document.createElement("canvas"), c = cv.getContext("2d", { alpha: false });
    cv.className = "calc-pic"; cv.style.visibility = "hidden"; o.bg.after(cv);
    let url = null, turn = 0, img = null, A = null, B = null, t0 = 0, on = false, k = 1;
    function size() {
      const W = o.hud.clientWidth, H = o.hud.clientHeight;
      k = Math.min(Math.max(1, Math.min(2, window.devicePixelRatio || 1)), WIDEST / Math.max(1, W));
      if (o.soft && css("--cfg-blur", 12) >= 5) k *= 0.5;    // it is frosted: half of its pixels say the same
      return [Math.max(2, Math.round(W * k)), Math.max(2, Math.round(H * k))];
    }
    // as the style sheet shows it.  Not on the graphics card: asking it for a blur this
    // large made it stop for some 100 ms, and here it takes 3 at half the size, which is
    // all that a frosted picture has
    function paint(w, h) {
      const half = css("--cfg-blur", 12) >= 5 && !o.soft ? 0.5 : 1, k0 = k;
      k *= half; w = Math.max(2, Math.round(w * half)); h = Math.max(2, Math.round(h * half));
      const p = document.createElement("canvas"), g = p.getContext("2d", { alpha: false, willReadFrequently: true });
      p.width = w; p.height = h;
      g.fillStyle = getComputedStyle(o.hud).backgroundColor; g.fillRect(0, 0, w, h);
      if (!img) { k = k0; return p; }
      const e = EDGE * k, iw = img.naturalWidth, ih = img.naturalHeight, s = Math.max((w + e * 2) / iw, (h + e * 2) / ih);
      g.filter = `blur(${(css("--cfg-blur", 12) * k).toFixed(2)}px) brightness(${css("--cfg-brightness", 0.82)}) saturate(1.1)`;
      g.drawImage(img, (w - iw * s) / 2, (h - ih * s) / 2, iw * s, ih * s);
      k = k0;
      return p;
    }
    const load = (u) => new Promise((ok) => {
      if (!u) { ok(null); return; }
      const im = new Image();
      if (/^https?:/.test(u)) im.crossOrigin = "anonymous";
      im.onload = () => (im.decode ? im.decode().then(() => ok(im), () => ok(im)) : ok(im));
      im.onerror = () => { if (im.crossOrigin) { const again = new Image(); again.onload = () => ok(again); again.onerror = () => ok(null); again.src = u; } else ok(null); };
      im.src = u;
    });
    function stop() { on = false; A = B = null; cv.style.visibility = "hidden"; }
    async function show(u) {
      u = u || "";
      if (u === url) return;                                 // another difficulty of the same song
      const first = url === null; url = u;
      const my = ++turn, im = await load(u);
      if (my !== turn) return;
      const go = !(first && !u) && !o.still() && !o.bare(), s = o.bg.style;
      if (go) {
        const [w, h] = size();
        if (on && B) { A = document.createElement("canvas"); A.width = w; A.height = h; A.getContext("2d").drawImage(cv, 0, 0, w, h); } else A = paint(w, h);
        img = im; B = paint(w, h);
        cv.width = w; cv.height = h; c.drawImage(A, 0, 0, w, h); cv.style.visibility = "visible";
        on = true; t0 = performance.now(); o.wake();
      } else { stop(); img = im; }
      s.transition = "none"; s.backgroundImage = im ? `url("${u}")` : "none"; s.opacity = im ? 1 : 0;
    }
    return {
      show, stop,
      draw(now) {
        if (!on) return false;
        const u = part(now - t0, 0, o.ms);
        if (u >= 1 || o.still()) { stop(); return false; }
        o.mix(c, cv.width, cv.height, A, B, u, k);
        return true;
      },
    };
  }

  root.Calc = { passing, set: setOf, place, ghosts, filtered, timing, readout, letters, lines, card, fns: { clamp, lerp, part, smooth, outExpo, inOut, outBack } };
})(window);
