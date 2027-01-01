/* The plus and the minus on the icon of a dan: LOW −−, MID-LOW −, MID none, MID-HIGH +, HIGH ++.
 * Each dan has its own, of a material that moves (materials.js).
 *
 * Drawing one takes 1 to 6 ms, too much to do it in every frame.  So each picture of its loop is drawn the
 * first time it is needed and kept, and from the second turn on it is only copied.  Nothing is
 * drawn while the overlay is not seen, and with "Reduce Motion" there is one still picture.
 *
 *   DanSigns.key(url)        the dan an icon is of, or "" (an icon without marks of its own)
 *   DanSigns.html(kinds)     the marks of a level: ["plus", "plus"]
 *   DanSigns.start(box, key) draws those inside of the icon's box */
(function (root) {
  "use strict";
  const M = root.DanMaterials, html = document.documentElement;
  const GREEK = ["alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta", "iota", "kappa"];
  const SKY = ["beginner", "intermediate", "expert", "mastery", "ascension", "transcendence", "singularity"];
  // where the marks begin on each icon: from the middle of its box, in widths and heights of it
  const PLACE = {
    "4k-0": [0.144, -0.331], "4k-1": [0.227, -0.348], "4k-2": [0.21, -0.36], "4k-3": [0.24, -0.356], "4k-4": [0.273, -0.431],
    "4k-5": [0.281, -0.423], "4k-6": [0.29, -0.431], "4k-7": [0.223, -0.369], "4k-8": [0.223, -0.356], "4k-9": [0.36, -0.327],
    "4k-10": [0.415, -0.444], "4k-11": [0.19, -0.402], "4k-12": [0.373, -0.485], "4k-13": [0.277, -0.431], "4k-14": [0.331, -0.427],
    "4k-15": [0.223, -0.485], "4k-16": [0.277, -0.435], "4k-17": [0.235, -0.381], "4k-18": [0.269, -0.49], "4k-19": [0.406, -0.431],
    "4k-20": [0.169, -0.373], "cel-0": [0.162, -0.187], "cel-1": [0.162, -0.187], "cel-2": [0.21, -0.259], "cel-3": [0.21, -0.259],
    "cel-4": [0.298, -0.329], "cel-5": [0.298, -0.329], "cel-6": [0.304, -0.277], "sig-0": [0.204, -0.416], "sig-1": [0.371, -0.423],
    "sig-2": [0.423, -0.335], "sig-3": [0.42, -0.305], "sig-4": [0.418, -0.412], "sig-5": [0.42, -0.304], "sig-6": [0.427, -0.245],
    "sig-7": [0.434, -0.205], "sig-8": [0.413, -0.296], "sig-9": [0.409, -0.399], "sig-10": [0.352, -0.31], "sig-11": [0.174, -0.365],
    "sig-12": [0.282, -0.445], "sig-13": [0.26, -0.398], "sig-14": [0.343, -0.376], "sig-15": [0.213, -0.445], "sig-16": [0.282, -0.395],
    "sig-17": [0.19, -0.31], "7k-0": [0.328, -0.357], "7k-1": [0.328, -0.359], "7k-2": [0.328, -0.359], "7k-3": [0.328, -0.357],
    "7k-4": [0.328, -0.357], "7k-5": [0.328, -0.359], "7k-6": [0.328, -0.359], "7k-7": [0.328, -0.359], "7k-8": [0.328, -0.359],
    "7k-9": [0.328, -0.359], "7k-10": [0.328, -0.357], "7k-11": [0.328, -0.359], "7k-12": [0.328, -0.359], "7k-13": [0.328, -0.357],
    "7k-14": [0.328, -0.357], "7k-15": [0.328, -0.357], "7k-16": [0.328, -0.357], "ln-0": [0.447, -0.299], "ln-1": [0.376, -0.395], "ln-2": [0.395, -0.433], "ln-3": [0.443, -0.428],
    "ln-4": [0.42, -0.382], "ln-5": [0.259, -0.284], "ln-6": [0.195, -0.234], "ln-7": [0.234, -0.23], "ln-8": [0.214, -0.249],
    "ln-9": [0.109, -0.422], "ln-10": [0.428, -0.324], "ln-11": [0.39, -0.243], "ln-12": [0.311, -0.328], "ln-13": [0.393, -0.416],
    "ln-14": [0.336, -0.368], "ln-15": [0.395, -0.324],
  };

  // ".../reform/d7.png" -> "4k-6", ".../ln/ln-12.webp" -> "ln-11"
  function key(url) {
    const m = /\/images\/(?:reform|7k|ln|signicial|celestial)\/([a-z]+)(\d*)(?:-(\w+))?\.(?:png|webp)$/.exec(String(url || ""));
    if (!m) return "";
    const [, name, digits, tail] = m, n = Number(tail);
    const at = name === "d" ? `4k-${digits - 1}` : name === "k" ? `7k-${n}` : name === "ln" || name === "sig" ? `${name}-${n - 1}`
      : name === "zeta" && tail === "red" ? "4k-20" : GREEK.includes(name) ? `4k-${10 + GREEK.indexOf(name)}` : `cel-${SKY.indexOf(name)}`;
    return M.has(at) ? at : "";
  }
  const markup = (kinds) => (kinds.length ? `<span class="dan-signs" style="--n:${kinds.length}">${kinds.map((k) => `<i class="sign ${k}"><canvas></canvas></i>`).join("")}</span>` : "");

  // ── a loop of pictures ───────────────────────────────────────────────────
  // those with a turn of their own last as long as it (ms), and what is slow needs fewer pictures
  const TURN = {
    "4k-0": 3800, "4k-1": 6912, "4k-2": 5655, "4k-3": 6283, "cel-3": 4200, "sig-8": 4200, "sig-9": 6283, "7k-1": 5600, "7k-2": 5027,
    "7k-3": 6300, "7k-12": 4021, "7k-15": 5027, "ln-0": 5200, "ln-10": 9425, "ln-11": 10681, "ln-13": 9425,
  };
  const FROM = 24000, BLEND = 330;                         // the end goes into the beginning in this time (ms)
  const live = new Set(), mix = document.createElement("canvas"), ink = mix.getContext("2d", { willReadFrequently: true });
  let raf = 0, timer = 0, looked = 0, rest = 0, drew = 0;

  const still = () => html.classList.contains("reduce-motion");
  const away = () => document.hidden || html.classList.contains("dan-away");
  // seen: it and all that it is inside of (one view of the skin hides the others)
  function seen(el) {
    if (!el.offsetWidth) return false;
    for (let e = el; e && e !== html; e = e.parentElement) { const c = getComputedStyle(e); if (c.visibility === "hidden" || c.opacity === "0") return false; }
    return true;
  }
  function shape(s) {
    const px = Math.round(s.el.offsetWidth * (window.devicePixelRatio || 1) * (parseFloat(html.style.zoom) || 1));
    if (!px || Math.abs(px - s.px) < 2) return;
    s.px = px; s.last = -1; s.kept = [];
    s.w = Math.round(px * 1.4); s.h = Math.round(px * (s.plus ? 1.4 : 0.7));       // (as in signs.css)
    s.cv.width = s.w; s.cv.height = s.h; s.out = s.cv.getContext("2d", { willReadFrequently: true });
    s.im = s.out.createImageData(s.w, s.h); s.all = new Uint32Array(s.im.data.buffer);
  }
  // the picture number i.  Pixels, and not one canvas with all of them: reading from a canvas
  // that is being written makes a copy of all of it each time
  function draw(s, i, alone) {
    const put = (at, a) => {
      const c = M.paint(s.key, s.plus, s.px, at, s.k, s.n);
      ink.globalAlpha = a; ink.drawImage(c, (c.width - s.w) / 2, (c.height - s.h) / 2, s.w, s.h, 0, 0, s.w, s.h);
    };
    const t = FROM + i * s.step, u = alone ? 0 : Math.max(0, 1 - ((s.count - i) * s.step) / BLEND);
    if (mix.width !== s.w || mix.height !== s.h) { mix.width = s.w; mix.height = s.h; }
    ink.globalCompositeOperation = "copy"; put(t, 1 - u);
    if (u) { ink.globalCompositeOperation = "lighter"; put(t - s.count * s.step, u); }
    drew = performance.now();
    return ink.getImageData(0, 0, s.w, s.h);
  }
  // kept without what is empty around it, which is more than half of a plus: of each row, where it begins and its pixels
  function pack(im) {
    const { width: w, height: h } = im, all = new Uint32Array(im.data.buffer), rows = new Uint16Array(h * 2);
    let n = 0;
    for (let y = 0; y < h; y++) {
      let a = y * w, b = a + w;
      while (a < b && !all[a]) a++;
      while (b > a && !all[b - 1]) b--;
      rows[y * 2] = a - y * w; rows[y * 2 + 1] = b - a; n += b - a;
    }
    const px = new Uint32Array(n);
    for (let y = 0, o = 0; y < h; y++) { const a = y * w + rows[y * 2], m = rows[y * 2 + 1]; px.set(all.subarray(a, a + m), o); o += m; }
    return { rows, px };
  }
  function unpack(s, { rows, px }) {
    const all = s.all.fill(0);
    for (let y = 0, o = 0; y < s.h; y++) { const m = rows[y * 2 + 1]; if (m) all.set(px.subarray(o, o + m), y * s.w + rows[y * 2]); o += m; }
    s.out.putImageData(s.im, 0, 0);
  }
  function show(s, i, now) {
    if (!s.kept[i]) {
      if (now < rest) return;                              // one at a time, and with time for the rest of the page
      const t0 = performance.now();
      s.kept[i] = pack(draw(s, i));
      rest = now + (performance.now() - t0) * 3;
    }
    s.last = i;
    unpack(s, s.kept[i]);
  }
  function frame(now) {
    raf = 0;
    if (away() || still()) return;                         // (wake() starts it again)
    const look = now - looked > 400;
    let due = Infinity;
    if (look) looked = now;
    for (const s of live) {
      if (!s.el.isConnected) { live.delete(s); s.kept = null; continue; }
      if (look) { s.on = seen(s.el); if (s.on) shape(s); }
      if (!s.on || !s.px) continue;
      const n = Math.floor((now - s.t0) / s.step), i = n % s.count;
      if (i !== s.last) show(s, i, now);
      due = Math.min(due, i === s.last ? s.t0 + (n + 1) * s.step : now);
    }
    if (drew && now - drew > 1500) { drew = 0; M.rest(); mix.width = mix.height = 0; }        // the loops are complete
    if (live.size) next(due === Infinity ? 420 : due - now);
  }
  // no frame of the page is asked for before there is another picture to show
  const next = (ms) => { if (ms > 24) timer = setTimeout(() => { timer = 0; raf = requestAnimationFrame(frame); }, ms - 12); else raf = requestAnimationFrame(frame); };
  function wake() {
    if (still()) for (const s of live) if (s.el.isConnected && s.px) { s.out.putImageData(draw(s, 21, true), 0, 0); s.last = -1; }
    if (!raf && !timer && live.size) raf = requestAnimationFrame(frame);
  }
  new MutationObserver(wake).observe(html, { attributes: true, attributeFilter: ["class"] });
  document.addEventListener("visibilitychange", wake);

  function start(box, at) {
    const marks = box.querySelector(".dan-signs");
    if (!marks || !at) return;
    marks.classList.toggle("wide", root.Calc ? root.Calc.shape(box.querySelector("img").src) > 1 : false);
    marks.style.setProperty("--sx", PLACE[at][0]); marks.style.setProperty("--sy", PLACE[at][1]);
    const all = [...marks.querySelectorAll(".sign")], t0 = performance.now(), turn = TURN[at] || 6000, count = Math.round(turn / (turn > 7000 ? 50 : 33.3));
    all.forEach((el, k) => {
      const s = { el, cv: el.firstChild, key: at, plus: el.classList.contains("plus"), k, n: all.length, count, step: turn / count, px: 0, last: -1, on: true, kept: [], t0 };
      live.add(s); shape(s);
      if (s.px) s.out.putImageData(draw(s, still() ? 21 : 0, true), 0, 0);
    });
    wake();
  }

  root.DanSigns = { key, html: markup, start };
})(window);
