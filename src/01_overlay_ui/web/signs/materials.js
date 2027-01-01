/* What the plus and the minus on a dan's icon are made of: the same square signs for all, and for each of the
 * 79 dans a material of its own that moves, taken from its letter and from the covers of its maps, in the
 * colours of its icon.  signs.js puts them on the icons.
 *
 * A sign lives in a square of 100 units with its middle at 0,0 and is painted for an instant t (ms).  The keys
 * are "4k-0" (1st) to "4k-19" (Kappa) and "4k-20" (the red Zeta), "cel-0" to "cel-6", "sig-0" to "sig-17",
 * "7k-0" to "7k-16" and "ln-0" to "ln-15". */
(function (root) {
  "use strict";
  const { sin, cos, PI, floor, max, min, abs, exp, hypot } = Math, TAU = PI * 2;
  const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v), lerp = (a, b, t) => a + (b - a) * t, rnd = (n) => {
    const v = sin(n * 127.1 + 311.7) * 43758.5453;
    return v - floor(v);
  };
  const rgb = (c) => (c.length === 4 ? [1, 2, 3].map((i) => parseInt(c[i] + c[i], 16)) : c[0] === "#" ?
    [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16)) : c.match(/[\d.]+/g).slice(0, 3).map(Number)), css = (c,
    a = 1) => `rgba(${rgb(c).map(Math.round)},${a})`;
  const mix = (a, b, t) => { const x = rgb(a), y = rgb(b); return `rgb(${x.map((v, i) => Math.round(lerp(v, y[i], t)))})`; };
  const DARK = "#07060d";
  // the canvases a sign is painted with, used again by the next one (a new one each time was memory thrown away)
  const pool = [];
  let taken = 0;
  function canvas(side) {
    const c = pool[taken] || (pool[taken] = document.createElement("canvas"));
    taken++;
    if (c.width === side && c.height === side) c.getContext("2d", { willReadFrequently: true }).reset(); else c.width = c.height = side;
    return c;
  }
  const rest = () => { for (const c of pool) c.width = c.height = 0; pool.length = 0; plate = null; };
  const pulse = (t, per = 1400) => exp(-(t % per) / (per * 0.28)), wave = (t, per) => 0.5 + 0.5 * sin((t / per) * TAU),
    hits = (t, per, len) => (t % per) / len;

  // dark, middle and light tone of each icon, and its colours from side to side
  const INK = Object.fromEntries(Object.entries({
    "4k-0": ["#315469", "#89aac2", "#ecf8ff", ["#32556d", "#6994b0", "#95b4ca", "#bed4e3", "#31546a"]],
    "4k-1": ["#2f4b6a", "#557ca7", "#d5f1fe", ["#5179a5", "#5d83ac", "#5d7e9e", "#314d6c", "#2f4c6a"]],
    "4k-10": ["#3c2023", "#754daa", "#ffe44d", ["#644dbd", "#dc4e64", "#fe824e", "#ffb54d", "#ffdf4d"]],
    "4k-11": ["#3e3312", "#ff9f4e", "#fff94e", ["#ffb34e", "#ffe64e", "#ffba4d", "#ffae4d", "#fff24d"]],
    "4k-12": ["#0d3d16", "#844264", "#64e0b3", ["#e54064", "#dc3d6a", "#1242de", "#0bdbd3", "#62e091"]],
    "4k-13": ["#503421", "#8b667c", "#f49f51", ["#795c84", "#966972", "#c68660", "#ee9b55", "#fba24f"]],
    "4k-14": ["#393873", "#a22e5d", "#f7e9d3", ["#ca305e", "#cb3c64", "#0f5c92", "#0c5f91", "#4985ad"]],
    "4k-15": ["#cc82ba", "#cd92bd", "#8dcaeb", ["#f88a6d", "#ea878e", "#c681c0", "#93bee5", "#78d8f5"]],
    "4k-16": ["#790001", "#7c0002", "#c10012", ["#9c0007", "#b90011", "#790000", "#9a0008", "#b00010"]],
    "4k-17": ["#5c0101", "#880302", "#ca0705", ["#d90805", "#bf0604", "#9c0303", "#8b0302", "#670101"]],
    "4k-18": ["#450608", "#6d0a0a", "#db100d", ["#ef0f0d", "#ca100e", "#9a0e0d", "#6e0a0b", "#440608"]],
    "4k-19": ["#434d48", "#bdc4de", "#ffffff", ["#d0ee48", "#bdc4ce", "#c0d9e1", "#96d6a8", "#3c5b4e"]],
    "4k-2": ["#30466c", "#5e7cab", "#cae9fe", ["#5070a5", "#5e7cae", "#32476e", "#cae9fe", "#32486d"]],
    "4k-3": ["#31416b", "#6e84b5", "#c2ddff", ["#c2ddff", "#c1ddff", "#9eb8df", "#5d73ac", "#afc9ef"]],
    "4k-4": ["#3a3f6a", "#7a81b4", "#e1e9ff", ["#3c416b", "#7e86b8", "#3d416d", "#3b406b", "#6068a5"]],
    "4k-5": ["#453d6b", "#7669a8", "#f2e8ff", ["#463e6c", "#857ab3", "#766aa9", "#7165a5", "#7165a5"]],
    "4k-6": ["#523d69", "#aa8fbc", "#ffe9f3", ["#543e6d", "#9477ae", "#523e6a", "#5b466f", "#523d69"]],
    "4k-7": ["#624430", "#9b6f52", "#ffe8be", ["#e7cca5", "#b6906f", "#d1b28c", "#9f7456", "#a07758"]],
    "4k-8": ["#6a4929", "#b2895a", "#fff0c3", ["#b08556", "#b58d5f", "#c7a677", "#f8e8ba", "#e2ca9c"]],
    "4k-9": ["#6a542e", "#a88a56", "#fdf8d5", ["#a88953", "#ab8e59", "#d3c195", "#6b542f", "#a89670"]],
    "7k-0": ["#474a4f", "#737880", "#080a0c", ["#737880", "#080a0c"]],
    "7k-1": ["#445465", "#6e87a3", "#a5b9d0", ["#6e87a3", "#a5b9d0"]],
    "7k-10": ["#6b2026", "#ad343e", "#e78a93", ["#ad343e", "#e78a93"]],
    "7k-11": ["#3c3578", "#6055c1", "#a7a0e6", ["#6055c1", "#a7a0e6"]],
    "7k-12": ["#51286e", "#8241b1", "#c79be7", ["#8241b1", "#c79be7"]],
    "7k-13": ["#6b255c", "#ad3c95", "#e792cf", ["#ad3c95", "#e792cf"]],
    "7k-14": ["#2b2f36", "#8b939c", "#e9edf0", ["#b8bcc1", "#f2f4f5"]],
    "7k-15": ["#221e2e", "#37304a", "#838dc5", ["#7fb2ff", "#78e6c8", "#ff8d7a", "#e58bff"]],
    "7k-16": ["#2f1a86", "#8456f5", "#dcc6ff", ["#8f6fff", "#cc94ff", "#ddaaff", "#c8c0ff"]],
    "7k-2": ["#2e4f65", "#4a7fa3", "#90bfdc", ["#4a7fa3", "#90bfdc"]],
    "7k-3": ["#22535b", "#378692", "#84cbd4", ["#378692", "#84cbd4"]],
    "7k-4": ["#285c48", "#419574", "#89d2b4", ["#419574", "#89d2b4"]],
    "7k-5": ["#2e592c", "#4a8f47", "#98d491", ["#4a8f47", "#98d491"]],
    "7k-6": ["#4c5e1f", "#7a9832", "#c2d97c", ["#7a9832", "#c2d97c"]],
    "7k-7": ["#715f1d", "#b7992f", "#ead380", ["#b7992f", "#ead380"]],
    "7k-8": ["#6c4518", "#ae6f26", "#e9b67f", ["#ae6f26", "#e9b67f"]],
    "7k-9": ["#71321e", "#b65131", "#e79d84", ["#b65131", "#e79d84"]],
    "cel-0": ["#39366a", "#5f5aa5", "#d8d5ff", ["#3b376c", "#706cb1", "#5d58a2", "#625ca7", "#5f5aa5"]],
    "cel-1": ["#1f4922", "#447b45", "#c8e7c9", ["#39753c", "#508752", "#5c915f", "#214b25", "#214a24"]],
    "cel-2": ["#6b5103", "#ac8a20", "#fff1b6", ["#6c5305", "#b4942f", "#a9861a", "#a9871a", "#b79933"]],
    "cel-3": ["#6b2f1d", "#ad5d44", "#ffd8c6", ["#ab593f", "#b76d56", "#bb735c", "#6d3120", "#6c311f"]],
    "cel-4": ["#5f1716", "#a2413f", "#ffbcbc", ["#9c3634", "#ab4a49", "#b95f5e", "#621a1a", "#de918f"]],
    "cel-5": ["#471e4e", "#773d80", "#edcbf4", ["#773c80", "#7b4184", "#97639f", "#492050", "#c49acb"]],
    "cel-6": ["#4a4d54", "#7d818c", "#feffff", ["#7a7f8b", "#80858f", "#6c7077", "#4b4d54", "#4b4d54"]],
    "ln-0": ["#3f6286", "#709ec7", "#d1eafe", ["#3f6286", "#aedcfc", "#a9d8fc", "#88b6df", "#3f6286"]],
    "ln-1": ["#3f6286", "#6f9ec6", "#d6ebfe", ["#3f6388", "#91bfe4", "#3f6286", "#a2d4fa", "#709fc7"]],
    "ln-10": ["#a59935", "#e7dc93", "#fdf3ae", ["#baaf40", "#beb142", "#ded289", "#c0b443", "#b3a73c"]],
    "ln-11": ["#c15324", "#f18d60", "#fec0a4", ["#de6430", "#fb9062", "#d85f2c", "#de6531", "#e66d39"]],
    "ln-12": ["#2f3b99", "#7580f2", "#8593fa", ["#8693fc", "#7f8bf8", "#7883f4", "#727df1", "#6874ee"]],
    "ln-13": ["#5f6066", "#b1b2b8", "#c2c1c9", ["#c4c2ca", "#bcbdc4", "#b4b4bb", "#adaeb5", "#a6a7ae"]],
    "ln-14": ["#5f3147", "#b76f90", "#c47f9f", ["#c77fa1", "#c17a9a", "#b87091", "#b26a8c", "#ab6385"]],
    "ln-15": ["#633a89", "#ad74e4", "#c591f4", ["#c08cf2", "#b178e8", "#a76be1", "#b77feb", "#a76be1"]],
    "ln-2": ["#245c35", "#6dc17e", "#c7fdd0", ["#b5fcbe", "#6abf7c", "#a4f0b0", "#275f38", "#92e4a0"]],
    "ln-3": ["#245c35", "#8cdb9a", "#bffdc8", ["#b6fdbe", "#aff9ba", "#acf8b7", "#9dedaa", "#9eeeaa"]],
    "ln-4": ["#737e2a", "#bec172", "#f8fba1", ["#dfe189", "#737e2a", "#f6f99b", "#75802b", "#e4e78d"]],
    "ln-5": ["#737e2a", "#bdbf70", "#f8fa9f", ["#737e2a", "#f7fa9c", "#737e2a", "#f4f898", "#f1f495"]],
    "ln-6": ["#895c20", "#c6852b", "#fedaa2", ["#8c5e21", "#feb54a", "#e9a33b", "#fcb042", "#f5af43"]],
    "ln-7": ["#895d20", "#c6862a", "#ffd088", ["#f4ab3f", "#f8b348", "#edad48", "#feb84d", "#feb346"]],
    "ln-8": ["#7e1f1f", "#bb1e1e", "#fe9392", ["#f82828", "#fe302e", "#f6302e", "#fe2d2b", "#df2322"]],
    "ln-9": ["#7e1f1f", "#bc1e1f", "#fe8886", ["#fd3634", "#fc3431", "#fd302f", "#bc1f20", "#fb2827"]],
    "sig-0": ["#4f4f4f", "#b6b6b6", "#d6d6d6", ["#525252", "#cbcbcb", "#c9c9c9", "#cacaca", "#515151"]],
    "sig-1": ["#3c5b50", "#67ceac", "#e1f3ec", ["#3d5b51", "#c1eade", "#94dcc6", "#5fcdaa", "#3bc49a"]],
    "sig-10": ["#5e00ba", "#fe2a33", "#ffc900", ["#5e00ba", "#fd2793", "#ff2f0a", "#ff6402", "#ffc500"]],
    "sig-11": ["#eea20f", "#f4c40a", "#fcf202", ["#f8d306", "#fdf701", "#fae204", "#fdf202", "#f5d009"]],
    "sig-12": ["#3135b5", "#58be94", "#77f280", ["#ff2d62", "#fd2b67", "#1e27c3", "#75ef81", "#54d455"]],
    "sig-13": ["#400081", "#73225c", "#eb730c", ["#400081", "#be5528", "#c75c22", "#400081", "#40017e"]],
    "sig-14": ["#4e4b95", "#3f87b2", "#ffffff", ["#6060a9", "#af5b9e", "#4a6eae", "#9540a8", "#0280c1"]],
    "sig-15": ["#b989f3", "#b992f4", "#84aefc", ["#ff8080", "#ff8aa1", "#aa85fd", "#7ab9fe", "#01ffff"]],
    "sig-16": ["#0c1d3d", "#111a3b", "#c50000", ["#01244c", "#072143", "#580000", "#870001", "#dc0000"]],
    "sig-17": ["#3b0238", "#3d0231", "#3e022d", ["#35023f", "#3e0238", "#1e013c", "#3f0226", "#40022f"]],
    "sig-2": ["#3e4c4f", "#7296a9", "#e4e9ed", ["#3f4d4f", "#c6d5dc", "#9cb7c3", "#6b95a8", "#4e7f97"]],
    "sig-3": ["#5b4d47", "#d8b9be", "#efcea8", ["#e9c98f", "#f5d4a1", "#e9c8af", "#dcbdbc", "#ceafca"]],
    "sig-4": ["#686051", "#fee6c8", "#fef6c4", ["#eff0b7", "#fefec1", "#fef3c5", "#fee7c8", "#fedccc"]],
    "sig-5": ["#5d4c58", "#e6c0d8", "#e6c0d9", ["#e1a6a8", "#f6bbc5", "#ebbed2", "#dec2e4", "#d2c5f2"]],
    "sig-6": ["#565233", "#fe6135", "#dbfea0", ["#fe7842", "#d7fd9c", "#fb9953", "#e2d477", "#fdb464"]],
    "sig-7": ["#2b2746", "#705a9f", "#bd7ab5", ["#d378b1", "#ae65a2", "#867add", "#4f70c7", "#185389"]],
    "sig-8": ["#4b4b4b", "#9a999a", "#e8e9e9", ["#b2a6ae", "#b2b2b2", "#7c7c7c", "#969696", "#e5e8e9"]],
    "sig-9": ["#552c3b", "#9c275f", "#fcc4c8", ["#991e5c", "#c3678a", "#f8bbc4", "#bd5e82", "#951757"]],
    "4k-20": ["#790001", "#7c0002", "#d8141c", ["#9c0007", "#b90011", "#790000", "#9a0008", "#b00010"]],
  }).map(([key, [d, m, l, run]]) => [key, { d, m, l, run }]));
  // the face of an LN letter: the brightest of its colours, but for four of them
  for (let n = 0; n < 16; n++) {
    const i = INK[`ln-${n}`], v = (c) => { const [r, g, b] = rgb(c); return r + g + b + 0.6 * max(r, g, b); };
    i.body = n === 8 || n === 9 ? "#ff3a36" : n === 6 || n === 7 ? "#ffab3c" : [...i.run, i.m].sort((a, b) => v(b) - v(a))[0];
  }

  // ── the shape ────────────────────────────────────────────────────────────
  const ARM = 14, LEN = 46;                    // half the width of an arm, and how far it goes
  const outline = (plus, w = 0) => {
    const a = ARM - w, b = LEN - w;
    return plus ? [[-a, -b], [a, -b], [a, -a], [b, -a], [b, a], [a, a], [a, b], [-a, b], [-a, a], [-b, a], [-b, -a], [-a, -a]] : [[-b, -a], [b, -a], [b, a], [-b, a]];
  };
  const poly = (g, P) => { P.forEach(([x, y], i) => g[i ? "lineTo" : "moveTo"](x, y)); g.closePath(); };

  /* one sign: a canvas of px * ROOM with it in the middle, good until the next one is painted.  k of n: which
   * one it is of the marks of its level, for the light that goes on from one to the other */
  const ROOM = 1.7;
  function paint(key, plus, px, t, k = 0, n = 1) {
    const S = Math.ceil(px * ROOM), z = px / 100, P = outline(plus), dirs = plus ? [0, 1, 2, 3] : [0, 2], x0 = -48 - k * 116, x1 = x0 + n * 116 - 20;
    const layer = () => { const c = canvas(S), q = c.getContext("2d", { willReadFrequently: true }); q.translate(S / 2, S / 2); q.scale(z, z); q.lineJoin = "round"; q.lineCap = "round"; return [c, q]; };
    const path = (q) => { q.beginPath(); poly(q, P); };
    taken = 0;
    let [L, g] = layer();
    const A = {
      t, k, n, px, plus, dirs, ic: INK[key], get g() { return g; },
      stops: (f, c) => {
        c.forEach((v, i) => (Array.isArray(v) ? f.addColorStop(clamp(v[0]), v[1]) : f.addColorStop(i / max(1, c.length - 1), v)));
        return f;
      },
      down: (c, y = 46) => A.stops(g.createLinearGradient(0, -y, 0, y), c),
      along: (c, a = x0, b = x1) => A.stops(g.createLinearGradient(a, 0, b, 0), c),
      diag: (c, r = 40) => A.stops(g.createLinearGradient(-r, -r, r, r), c),
      out: (c, r = 50) => A.stops(g.createRadialGradient(0, 0, 0, 0, 0, r), c),
      base: (w = 11, c = DARK) => { path(g); g.lineWidth = w; g.strokeStyle = c; g.stroke(); g.fillStyle = c; g.fill(); },
      fill: (s) => { path(g); g.fillStyle = s; g.fill(); },
      edge: (w, s) => { path(g); g.lineWidth = w; g.strokeStyle = s; g.stroke(); },
      glow: (c, r, fn) => { g.save(); g.shadowColor = c; g.shadowBlur = r * z; fn(); g.restore(); },
      inside: (fn, a = 1) => { g.save(); path(g); g.clip(); g.globalAlpha = a; fn(g); g.restore(); },
      rim: (w, s, a = 1) => A.inside((q) => { path(q); q.lineWidth = w * 2; q.strokeStyle = s; q.stroke(); }, a),
      // cut like metal: light from above on the left, shade below on the right
      bevel: (d, m, l, w = 4.5) => {
        A.fill(A.down([mix(m, l, 0.45), m, mix(m, d, 0.55)]));
        A.rim(w, A.diag([l, mix(l, m, 0.4), d, mix(d, DARK, 0.45)]));
      },
      dot: (x, y, r, c) => { g.beginPath(); g.arc(x, y, r, 0, TAU); g.fillStyle = c; g.fill(); },
      line: (pts, w, c) => {
        g.beginPath();
        pts.forEach(([x, y], i) => g[i ? "lineTo" : "moveTo"](x, y));
        g.lineWidth = w;
        g.strokeStyle = c;
        g.stroke();
      },
      // a light that goes across all the signs of the level
      shine: (per = 4600, a = 0.7, len = 800) => {
        const u = hits(t, per, len);
        if (u >= 1) return;
        const x = lerp(x0 - 40, x1 + 40, u);
        A.inside((q) => {
          q.fillStyle = A.stops(q.createLinearGradient(x - 16, -8, x + 16, 8),
            ["rgba(255,255,255,0)", `rgba(255,255,255,${a})`, "rgba(255,255,255,0)"]);
          q.fillRect(-90, -90, 180, 180);
        });
      },
      spark: (n, seed, c = "#fff", size = 8) => {
        for (let i = 0; i < n; i++) {
          const per = 1500 + rnd(seed + i) * 1400, f = (t / per + rnd(seed + i * 3) + k * 0.4) % 1,
            c0 = floor(t / per + rnd(seed + i * 3) + k * 0.4), a = sin(f * PI) ** 4, e = P[floor(rnd(seed + i * 7 + c0) * P.length)],
            r = size * a;
          if (a < 0.03) continue;
          g.beginPath();
          for (let j = 0; j < 8; j++) {
            const v = (j * PI) / 4, d = j % 2 ? r * 0.16 : r;
            g[j ? "lineTo" : "moveTo"](e[0] + cos(v) * d, e[1] + sin(v) * d);
          }
          g.closePath();
          g.fillStyle = css(c, 0.95);
          g.fill();
        }
      },
      facets: (d, m, l, seed, a = 0.8, s = 19) => A.inside((q) => {
        for (let i = -3; i < 4; i++) for (let j = -3; j < 4; j++) for (const h of [0, 1]) {
          const r = rnd(seed + i * 5.1 + j * 17 + h * 3), f = wave(t + r * 5000, 2600), x = i * s + (abs(j) % 2) * s * 0.5,
            y = j * s * 0.86;
          q.beginPath();
          if (h) poly(q, [[x, y], [x + s, y], [x + s / 2, y + s * 0.86]]);
          else poly(q, [[x + s, y], [x + s * 1.5, y + s * 0.86], [x + s / 2, y + s * 0.86]]);
          q.fillStyle = r > 0.55 ? css(l, 0.25 + 0.75 * f) : r > 0.25 ? css(m, 0.9) : css(d, 0.9);
          q.fill();
        }
      }, a),
      post: (fn) => { const old = L; [L, g] = layer(); g.save(); g.setTransform(1, 0, 0, 1, 0, 0); fn(g, old, z); g.restore(); },
      tint: (src, c) => {
        const o = canvas(S), q = o.getContext("2d", { willReadFrequently: true });
        q.drawImage(src, 0, 0);
        q.globalCompositeOperation = "source-in";
        q.fillStyle = c;
        q.fillRect(0, 0, S, S);
        return o;
      },
      // the screen's colours apart, under the sign
      split: (d, c = ["#ff2040", "#20e0ff"], a = 0.9) => A.post((q, o) => {
        q.globalAlpha = a;
        q.drawImage(A.tint(o, c[0]), -d * z, 0);
        q.drawImage(A.tint(o, c[1]), d * z, 0);
        q.globalAlpha = 1;
        q.drawImage(o, 0, 0);
      }),
      glitch: (amp, per = 1600, len = 380, h = 9) => {
        const c = floor((t + k * 90) / per), e = (t + k * 90) - c * per;
        if (e > len) return;
        const f = floor(e / 50) + c * 31;
        A.post((q, o) => {
          const hh = max(1, Math.round(h * z));
          for (let y = 0, b = 0; y < S; y += hh, b++) q.drawImage(o, 0, y, S, hh, rnd(b * 3.7 + f * 9.1) > 0.45 ?
            (rnd(b + f * 2.3) - 0.5) * 2 * amp * z : 0, y, S, hh);
        });
      },
    };
    MADE[key](A, INK[key]);
    return L;
  }

  // ── what they have in common ─────────────────────────────────────────────
  const TINT = (i, k = 0.42) => mix(i.d, DARK, k);
  // halo: the border has the colour of the icon's;  relief: light above on the left, shade below on the right
  const halo = (A, c, w = 15) => A.base(w, c || TINT(A.ic)),
    relief = (A, l, d, w = 4, a = 0.9) => A.rim(w, A.diag([l, css(l, 0.35), css(d, 0.35), d]), a);
  const all = (g, s) => { g.fillStyle = s; g.fillRect(-90, -90, 180, 180); }, loop = (v, n) => ((v % n) + n) % n;
  // soft clouds that move
  const clouds = (A, cols, n, seed, speed = 1, r = 34, a = 0.85) => A.inside((g) => {
    for (let i = 0; i < n; i++) {
      const p = A.t / 1000 * speed, x = sin(p * (0.35 + rnd(seed + i) * 0.5) + i * 2.1 + seed) * 46,
        y = cos(p * (0.3 + rnd(seed + i * 3) * 0.5) + i * 1.3) * 46, R = r * (0.6 + rnd(seed + i * 7) * 0.8), c = cols[i % cols.length];
      g.fillStyle = A.stops(g.createRadialGradient(x, y, 0, x, y, R), [css(c, a), css(c, 0)]);
      g.fillRect(x - R, y - R, R * 2, R * 2);
    }
  });
  // things that travel: fn(g, x, y, size 0..1, number)
  const travel = (A, n, seed, vx, vy, fn) => A.inside((g) => {
    for (let i = 0; i < n; i++) {
      const s = 0.6 + 0.8 * rnd(seed + i * 5), x = loop(rnd(seed + i) * 130 + (A.t / 1000) * vx * s, 130) - 65,
        y = loop(rnd(seed + i * 2.7) * 130 + (A.t / 1000) * vy * s, 130) - 65;
      fn(g, x, y, rnd(seed + i * 9), i);
    }
  });
  const wavy = (A, cols, h, amp, speed, len = 22) => A.inside((g) => {
    const n = Math.ceil(140 / h);
    for (let i = -1; i <= n; i++) {
      g.beginPath();
      const y0 = -66 + i * h;
      for (let x = -60; x <= 60; x += 5) g[x === -60 ? "moveTo" : "lineTo"](x, y0 + sin(x / len + A.t / speed + i * 0.8) * amp);
      for (let x = 60; x >= -60; x -= 5) g.lineTo(x, y0 + h + 1 + sin(x / len + A.t / speed + (i + 1) * 0.8) * amp);
      g.closePath();
      g.fillStyle = cols[loop(i, cols.length)];
      g.fill();
    }
  });
  const flash = (t, per, len) => { const e = (t % per) / len; return e < 1 ? sin(e * PI) : 0; };
  const W0 = "rgba(255,255,255,0)", white = (a) => `rgba(255,255,255,${a})`;
  const jag = (A, seed, k, amp, w, c, blur) => {
    const g = A.g, f = floor(A.t / 70) * 3.1 + seed;
    const pts = (r) => Array.from({ length: 9 }, (_, n) => [n * 13 - 52, (rnd(f + n * 1.7 + r) - 0.5) * amp]);
    A.inside(() => {
      for (const r of A.plus ? [0, 1] : [0]) {
        g.save();
        g.rotate(r * PI / 2);
        A.glow(blur, 10, () => A.line(pts(r * 9 + k), w, c));
        g.restore();
      }
    });
  };
  // a picture made point by point: fn(x, y, d) -> [r, g, b], d = how far inside of the border
  const deep = (x, y, plus) => {
    x = abs(x);
    y = abs(y);
    const a = min(14 - y, 46 - x);
    return plus ? max(a, min(14 - x, 46 - y)) : a;
  };
  let plate = null;
  const field = (A, fn, fine = 1, N = max(24, min(92 * fine, Math.ceil(A.px * 1.15 * fine))), R = 48) => {
    const c = canvas(N), q = c.getContext("2d", { willReadFrequently: true }), im = plate && plate.width === N ? plate : (plate = q.createImageData(N, N)), H = A.plus ? 48 : 17;
    for (let j = 0, o = 0; j < N; j++) for (let i = 0; i < N; i++, o += 4) {
      const x = ((i + 0.5) / N) * 2 * R - R, y = ((j + 0.5) / N) * 2 * R - R;
      if (abs(y) > H || (abs(x) > 17 && abs(y) > 17)) continue;
      const v = fn(x, y, deep(x, y, A.plus));
      im.data[o] = v[0];
      im.data[o + 1] = v[1];
      im.data[o + 2] = v[2];
      im.data[o + 3] = 255;
    }
    q.putImageData(im, 0, 0);
    A.inside((g) => { g.imageSmoothingQuality = "high"; g.drawImage(c, -R, -R, 2 * R, 2 * R); });
  };
  const ramp = (cols) => {
    const C = cols.map(rgb), n = C.length;
    return (u) => {
      u = loop(u, 1) * n;
      const i = floor(u) % n, f = u - floor(u), s = f * f * (3 - 2 * f), a = C[i], b = C[(i + 1) % n];
      return [lerp(a[0], b[0], s), lerp(a[1], b[1], s), lerp(a[2], b[2], s)];
    };
  };
  // light on a surface of height h(x, y), from above on the left
  const lit = (h, x, y, c, amb, dif, spc, pw) => {
    const e = 0.9, a = h(x, y), nx = a - h(x + e, y), ny = a - h(x, y + e), l = 1 / hypot(nx, ny, e), X = nx * l, Y = ny * l, Z = e * l,
      d = max(0, -0.5 * X - 0.62 * Y + 0.6 * Z), s = max(0, -0.29 * X - 0.36 * Y + 0.89 * Z) ** pw * 255 * spc, k = amb + dif * d;
    return [c[0] * k + s, c[1] * k + s, c[2] * k + s];
  };
  // soft noise, 0 to 1, and several sizes of it together
  const noise = (x, y, seed) => {
    const i = floor(x), j = floor(y), u = x - i, v = y - j, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v),
      at = (p, q) => rnd(p * 1.7 + q * 57.3 + seed);
    return lerp(lerp(at(i, j), at(i + 1, j), a), lerp(at(i, j + 1), at(i + 1, j + 1), a), b);
  };
  const fbm = (x, y, seed) => 0.55 * noise(x, y, seed) + 0.28 * noise(x * 2.1, y * 2.1, seed + 9) + 0.17 * noise(x * 4.3, y * 4.3, seed + 21);
  const dome = (d, r = 9) => { const v = clamp(d / r); return Math.sqrt(v * (2 - v)) * r; };
  const inset = (A, w) => { A.g.beginPath(); poly(A.g, outline(A.plus, w)); };
  // pieces of the picture that jump to the side and stay there a moment; some leave a colour behind
  const blocks = (A, n, amp, seed, hold, ghost, thin) => A.post((q, o, z) => {
    q.drawImage(o, 0, 0);
    const S = o.width, u = (v) => S / 2 + v * z;
    for (let i = 0; i < n; i++) {
      const per = hold * (0.7 + 0.7 * rnd(seed + i)), k = floor(A.t / per + rnd(seed + i * 5) + A.k * 0.4) + i * 37 + seed, H = A.plus ?
        46 : 14, h = 5 + rnd(k) * 7, y = lerp(-H, H - h, rnd(k * 1.7)),
        dx = (rnd(k * 2.3) > 0.5 ? 1 : -1) * amp * (0.45 + 0.55 * rnd(k * 3.1));
      if (rnd(k * 4.7) < 0.22) continue;
      const Y = Math.round(u(y)), T = max(1, Math.round(h * z));
      const slip = (src, d) => q.drawImage(src, 0, Y, S, T, Math.round(d * z), Y, S, T);
      if (ghost) slip(A.tint(o, ghost[i % ghost.length]), dx * 1.42);
      if (thin) slip(A.tint(o, thin), dx - Math.sign(dx) * 2.4);
      slip(o, dx);
    }
  });

  // ── the materials ────────────────────────────────────────────────────────
  const MADE = {};
  const add = (id, list) => list.forEach((fn, n) => { MADE[`${id}-${n}`] = fn; });

  // Reform: metals and stones, and from Alpha on what its letter and its covers do
  const IRI = ramp(["#ff2a3a", "#ff2f92", "#241ae0", "#2f7fae", "#78fa80", "#18962c", "#78fa80", "#2f7fae", "#241ae0", "#ff2f92"]),
    CHR = ramp(["#ffffff", "#ffd6ec", "#ff1f86", "#c21a78", "#2c5f9a", "#0b86bc", "#9ed6ee", "#ffffff"]);
  add("4k", [
    // smooth steel: a light crosses it
    (A, i) => { halo(A); A.bevel(i.d, i.m, i.l); A.shine(3800, 0.6); },
    // brushed steel: the light slides along its lines
    (A, i) => {
      halo(A);
      A.fill(i.m);
      A.inside((g) => {
        for (let n = 0; n < 34; n++) {
          const y = -50 + n * 3;
          g.fillStyle = css(rnd(n) > 0.5 ? i.l : i.d, 0.16 + 0.3 * rnd(n * 3));
          g.fillRect(-60, y, 120, 1.7);
        }
        const x = 60 * sin(A.t / 1100);
        g.fillStyle = A.stops(g.createLinearGradient(x - 34, 0, x + 34, 0), [css(i.l, 0), css(i.l, 0.95), css(i.l, 0)]);
        g.fillRect(-90, -90, 180, 180);
      });
      relief(A, i.l, i.d);
    },
    // mirror chrome: the horizon goes up and down
    (A, i) => {
      halo(A);
      const h = 0.5 + 0.13 * sin(A.t / 900);
      A.fill(A.down([[0, i.l], [h - 0.12, mix(i.l, i.m, 0.35)], [h - 0.01, i.m], [h, mix(i.d, DARK, 0.45)], [h + 0.16, i.m], [1, i.l]],
        A.plus ? 46 : 15));
      relief(A, "#ffffff", i.d, 3);
      A.shine(4600, 0.7);
    },
    // cut sapphire: its faces take turns in the light
    (A, i) => {
      halo(A);
      A.inside((g) => {
        for (const r of A.dirs) {
          g.save();
          g.rotate(r * PI / 2);
          const a = A.t / 1000 + r * 1.57, f = (o) => mix(mix(i.d, i.m, 0.4), i.l, 0.5 + 0.5 * sin(a + o));
          for (const [P, o] of [[[[0, 0], [46, 14], [46, 60], [-60, 60], [-60, 0]], 0],
            [[[0, 0], [46, -14], [46, -60], [-60, -60], [-60, 0]], 2.2], [[[30, 0], [60, 24], [60, -24]], 1.1]]) {
            g.beginPath();
            poly(g, P);
            g.save();
            g.beginPath();
            g.rect(0, -14.5, 60, 29);
            g.clip();
            g.beginPath();
            poly(g, P);
            g.fillStyle = f(o);
            g.fill();
            g.restore();
          }
          g.restore();
        }
      });
      relief(A, i.l, i.d, 2.5);
      A.spark(1, 4, "#fff", 9);
    },
    // damascus steel: the forged grain runs
    (A, i) => {
      halo(A);
      wavy(A, [i.l, mix(i.m, i.d, 0.4), i.m, mix(i.d, DARK, 0.15), mix(i.l, i.m, 0.4), i.d], 6.5, 6, 900, 13);
      relief(A, i.l, i.d);
      A.shine(5200, 0.45);
    },
    // amethyst: it shines from the inside
    (A, i) => {
      halo(A);
      A.fill(i.m);
      A.facets(mix(i.d, i.m, 0.3), i.m, i.l, 14, 1, 23);
      A.inside((g) => all(g, A.out([css(i.l, 0.55 * wave(A.t, 2600)), css(i.l, 0)], 34)));
      relief(A, i.l, i.d, 3);
      A.spark(2, 6, "#fff", 10);
    },
    // satin silver: folds of silk that move
    (A, i) => {
      halo(A);
      A.inside((g) => {
        const o = (A.t / 60) % 60;
        for (let x = -160; x < 120; x += 60) {
          g.fillStyle = A.stops(g.createLinearGradient(x + o, -20, x + o + 60, 20),
            [i.m, i.l, mix(i.m, i.l, 0.4), mix(i.d, i.m, 0.35), i.m]);
          g.beginPath();
          poly(g, [[x + o - 30, 90], [x + o + 31, 90], [x + o + 91, -90], [x + o + 30, -90]]);
          g.fill();
        }
      });
      relief(A, i.l, i.d, 3.5);
    },
    // hammered bronze: each dent has its own reflection
    (A, i) => {
      halo(A);
      A.fill(i.m);
      A.inside((g) => {
        for (let y = -4; y <= 4; y++) for (let x = -4; x <= 4; x++) {
          const X = x * 14 + (y & 1) * 7 + (rnd(x * 3 + y * 7) - 0.5) * 4, Y = y * 12.5, a = A.t / 800 + rnd(x + y * 5) * 1.5, r = 8.6;
          if (abs(Y) > 24 && (!A.plus || abs(X) > 24)) continue;
          g.beginPath();
          g.arc(X, Y, r, 0, TAU);
          g.fillStyle = A.stops(g.createRadialGradient(X + cos(a) * 4.5, Y + sin(a) * 4.5, 0.5, X, Y, r),
            [i.l, i.m, mix(i.m, i.d, 0.75)]);
          g.fill();
        }
      });
      relief(A, i.l, i.d);
    },
    // engraved brass: the engraving lights up across
    (A, i) => {
      halo(A);
      A.fill(mix(i.m, i.d, 0.25));
      A.inside((g) => {
        const p = (A.t / 3000) % 1 * 220 - 110;
        for (let n = -9; n <= 9; n++) for (const s of [1, -1]) {
          const c = n * 13, k = exp(-(((c * s * 0.9 + (s > 0 ? 0 : 0)) - p) ** 2) / 900);
          g.beginPath();
          g.moveTo(c - 60 * s, -60);
          g.lineTo(c + 60 * s, 60);
          g.lineWidth = 3.4;
          g.strokeStyle = mix(mix(i.m, i.l, 0.35), i.l, k);
          g.stroke();
        }
      });
      relief(A, i.l, i.d);
    },
    // liquid gold
    (A, i) => {
      halo(A);
      wavy(A, [i.l, mix(i.l, i.m, 0.45), i.m, mix(i.m, i.d, 0.45), i.m, mix(i.l, i.m, 0.3)], 9, 9, 620, 19);
      A.inside((g) => all(g, A.down([white(0.4), W0, css(i.d, 0.35)])));
      relief(A, "#fff6d2", i.d, 3.5);
      A.shine(3000, 0.8);
      A.spark(2, 17, "#fff6cf", 11);
    },
    // plasma: violet, red and yellow mixed
    (A, i) => {
      halo(A, "#3a1c40");
      A.fill(A.along(i.run));
      clouds(A, [i.run[0], i.run[1], i.run[2], i.run[4], i.run[3]], 11, 3, 1.5, 30, 0.95);
      relief(A, "#ffe6a0", "#3b1850", 3.5, 0.75);
    },
    // lightning that runs inside
    (A, i) => {
      halo(A, "#5a3404");
      A.fill(A.along([i.run[1], i.run[3], i.run[4], i.run[2]]));
      A.inside((g) => all(g, A.down([white(0.3), W0, "rgba(150,70,0,.45)"])));
      relief(A, "#fff8c0", "#a85a10", 3.5);
      const on = hits(A.t + A.k * 230, 1250, 480) < 1;
      if (on) { jag(A, 3, 1, 26, 6, "#ffffff", "#fff27a"); jag(A, 41, 5, 30, 2.6, "#fffbe0", "#ffd23e"); }
    },
    // three channels: red, blue and green come apart, with slices out of place as in its letter
    (A) => {
      halo(A, "#06060c", 17);
      const g = A.g, C = [["#ff0a20", [1, 1, 0.92, 0.42, 0.06, 0.05, 0.16], 0], ["#1020ff", [0.12, 0.3, 0.85, 1, 1, 0.62, 0.12], 2.1],
        ["#08f048", [0.03, 0.03, 0.05, 0.2, 0.72, 1, 1], 4.2]], r = 3 + 2.6 * wave(A.t, 3100);
      g.save();
      g.globalCompositeOperation = "screen";
      for (const [c, w, a] of C) {
        const f = A.along(w.map((v) => mix("#000000", c, v)), -48, 48);
        g.save();
        g.translate(cos(A.t / 620 + a) * r, sin(A.t / 620 + a) * r * 0.8);
        for (const [i, v] of [[-1.4, 0.5], [2.6, 1]]) { inset(A, i); g.globalAlpha = v; g.fillStyle = f; g.fill(); }
        g.restore();
      }
      g.restore();
      A.rim(2.2, A.diag([white(0.75), white(0.15), W0, "rgba(0,0,30,.5)"]));
      blocks(A, 4, 7, 11, 900);
    },
    // the contour lines of a sunset
    (A, i) => {
      halo(A, "#2c1a2a");
      A.fill(A.along(i.run));
      A.inside((g) => {
        for (let n = 0; n < 9; n++) {
          const r = loop(n * 9 + A.t / 110, 81);
          g.beginPath();
          for (let a = 0; a <= 40; a++) {
            const v = (a / 40) * TAU, q = r * (1 + 0.16 * sin(v * 3 + 1) + 0.1 * sin(v * 5 + A.t / 1500));
            g[a ? "lineTo" : "moveTo"](-14 + cos(v) * q, 12 + sin(v) * q * 0.9);
          }
          g.lineWidth = 2.6;
          g.strokeStyle = css("#ffe2b8", 0.75 * (1 - r / 85));
          g.stroke();
        }
      });
      relief(A, "#ffd9a0", "#4a2848", 3.5);
    },
    // corrupt ink: cream, crimson and blue, with blocks out of place
    (A, i) => {
      halo(A, "#0e0a16");
      A.fill(A.diag(["#fbeedd", "#d02a5e", "#1f6f9f", "#f7e9d8"], 60));
      clouds(A, ["#fdf3e6", "#c22258", "#0d5f90", "#e84a78", "#2c86b8", "#fdf3e6"], 10, 21, 0.9, 32, 0.95);
      relief(A, "#ffffff", "#0c2c4c", 3, 0.6);
      A.split(2.2, ["#18e048", "#e020e8"], 0.9);
      A.glitch(12, 1150, 420, 12);
    },
    // aurora: coral and sky in waves
    (A, i) => {
      halo(A, "#3b3050");
      A.fill(A.down(i.run, A.plus ? 46 : 15));
      wavy(A, [css(i.run[0], 0.55), css(i.run[2], 0.4), css(i.run[4], 0.6), css("#ffffff", 0.28)], 15, 11, 700, 26);
      relief(A, "#fff0f0", "#4f7fb8", 3.5, 0.8);
      A.shine(2800, 0.75);
      A.spark(1, 31, "#fff", 10);
    },
    // pixels that fall in columns
    (A, i) => {
      halo(A, "#1c0204");
      A.fill(A.down([i.l, i.run[1], i.d]));
      A.inside((g) => {
        for (let n = 0; n < 24; n++) {
          const x = -48 + n * 4.2, h = 18 + rnd(n) * 50, y = loop(rnd(n * 3) * 150 + A.t / (14 + rnd(n * 7) * 16), 150) - 75;
          g.fillStyle = A.stops(g.createLinearGradient(0, y - h, 0, y),
            ["rgba(255,60,50,0)", rnd(n * 5) > 0.7 ? "#ff8a70" : "#ff2a24"]);
          g.fillRect(x, y - h, 4.3, h);
        }
      });
      relief(A, "#ff7060", "#2a0002", 3);
      A.glitch(8, 1900, 240, 10);
    },
    // scratched film
    (A, i) => {
      halo(A, "#160203");
      A.fill(A.down([i.run[0], i.run[2], i.d]));
      A.inside((g) => all(g, A.out([css("#ff3a20", 0.55 * wave(A.t, 1700)), "rgba(255,40,20,0)"], 40)));
      const f = floor(A.t / 85);
      A.inside((g) => {
        for (let n = 0; n < 7; n++) {
          if (rnd(f * 1.3 + n * 7) < 0.45) continue;
          const x = rnd(f + n * 3) * 110 - 55, y = rnd(f * 2 + n) * 110 - 55, L = 12 + rnd(f + n * 11) * 40;
          g.beginPath();
          g.moveTo(x, y);
          g.lineTo(x + L * 0.55, y - L);
          g.lineWidth = 1.4 + rnd(n + f) * 2.4;
          g.strokeStyle = white(0.55 + 0.45 * rnd(n * 3 + f));
          g.stroke();
        }
      });
      relief(A, "#ff6a58", "#240001", 3.5);
    },
    // burnt film: it is overexposed and comes back
    (A, i) => {
      halo(A, "#140203");
      A.fill(A.down([i.run[0], i.run[1], i.d]));
      const u = (A.t % 2600) / 2600, x = lerp(-90, 120, u);
      A.inside((g) => {
        g.fillStyle = A.stops(g.createLinearGradient(x - 60, 20, x + 26, -20),
          ["rgba(255,40,20,0)", "#ff5a28", "#ffd890", "#ffffff", "rgba(255,255,255,0)"]);
        g.fillRect(-90, -90, 180, 180);
      });
      relief(A, "#ff8070", "#200001", 3.5);
      A.split(1.5 + 4 * flash(A.t, 2600, 1700), ["#ff2030", "#20c8ff"], 0.75);
    },
    // broken signal
    (A, i) => {
      A.base();
      A.fill(A.down(["#ffffff", "#ffffff", i.m, i.d]));
      A.split(5 + 3 * wave(A.t, 900), ["#ff2a6a", "#28f0ff"], 0.95);
      A.glitch(9, 520, 330, 7);
    },
    // corrupt image, the Zeta of Thaumiel's maps
    (A, i) => {
      halo(A, "#1a0203");
      A.fill(A.down([i.l, i.run[1], i.d]));
      const f = floor(A.t / 130);
      A.inside((g) => {
        for (let n = 0; n < 13; n++) {
          const k = floor(f / (2 + n % 4)) + n * 13;
          if (rnd(k) < 0.35) continue;
          const w = 10 + floor(rnd(k * 3) * 4) * 9, h = 6 + floor(rnd(k * 5) * 3) * 6;
          g.fillStyle = ["#ff3a2c", "#7a0004", "#ffb03a", "#2c0002", "#ff6a3a", "#c8e060"][floor(rnd(k * 7) * 6)];
          g.globalAlpha = 0.9;
          g.fillRect(floor(rnd(k * 9) * 12) * 9 - 54, floor(rnd(k * 11) * 18) * 6 - 54, w, h);
        }
        g.globalAlpha = 1;
      });
      relief(A, "#ff7a68", "#240002", 3);
      A.glitch(11, 900, 300, 12);
    },
  ]);

  // Celestial: what there is in the sky of each cover
  add("cel", [
    // a planet, with clouds and a side in the night
    (A, i) => {
      halo(A);
      A.fill(mix(i.m, i.d, 0.35));
      travel(A, 12, 4, 14, 0, (g, x, y, r, n) => {
        g.fillStyle = css(n % 3 ? i.l : i.m, n % 3 ? 0.8 : 0.95);
        g.beginPath();
        g.ellipse(x, y, 11 + r * 12, 4 + r * 4.5, r - 0.5, 0, TAU);
        g.fill();
      });
      const x = 26 * cos(A.t / 2600);
      A.inside((g) => all(g, A.along([css(i.d, 0), css(i.d, 0), css(mix(i.d, DARK, 0.7), 0.85)], x - 30, x + 62)));
      relief(A, i.l, i.d, 3.5);
    },
    // a gas giant: its bands run
    (A, i) => {
      halo(A);
      wavy(A, [i.m, i.l, mix(i.m, i.d, 0.5), mix(i.l, i.m, 0.5), i.d, mix(i.m, i.l, 0.3)], 8, 3.2, 480, 15);
      A.inside((g) => {
        const x = loop(A.t / 40, 150) - 75;
        g.fillStyle = i.l;
        g.beginPath();
        g.ellipse(x, 3, 11, 5, 0, 0, TAU);
        g.fill();
        g.fillStyle = i.d;
        g.beginPath();
        g.ellipse(x, 3, 6, 2.4, 0, 0, TAU);
        g.fill();
      });
      relief(A, i.l, i.d, 3.5);
    },
    // two suns: the surface boils
    (A, i) => {
      const p = wave(A.t, 1900);
      A.glow(i.l, 10 + 12 * p, () => halo(A, "#3a2a02"));
      A.fill(i.m);
      clouds(A, [i.l, "#fff6cf", i.m, mix(i.d, i.m, 0.4), i.l], 12, 8, 1.7, 21, 0.9);
      A.inside((g) => {
        for (const s of [-1, 1]) all(g,
          A.stops(g.createRadialGradient(s * 24, s * -6, 0, s * 24, s * -6, 22),
          [`rgba(255,253,235,${0.75 + 0.25 * p})`, "rgba(255,240,170,0)"]));
      });
      relief(A, "#fffbe0", i.d, 3, 0.8);
    },
    // a constellation: its stars are joined one by one
    (A, i) => {
      halo(A);
      A.fill(mix(i.d, DARK, 0.25));
      clouds(A, [i.m, i.d, mix(i.m, i.l, 0.3)], 7, 12, 0.6, 34, 0.75);
      const S = [[-42, 5], [-24, -7], [-6, 6], [9, -8], [26, 5], [42, -6]], V = [[5, -42], [-7, -24], [7, 26], [-4, 42]],
        u = (A.t % 4200) / 420, pts = A.plus ? [S, [V[0], V[1], S[2], V[2], V[3]]] : [S];
      A.inside(() => {
        for (const P of pts) {
          P.forEach((p, n) => {
            if (n && u > n) A.line([P[n - 1], [lerp(P[n - 1][0], p[0], clamp(u - n)), lerp(P[n - 1][1], p[1], clamp(u - n))]], 2.6,
              css(i.l, 0.95));
          });
          P.forEach(([x, y], n) => A.dot(x, y, 3.4 + 2.2 * flash(A.t + n * 700, 2100, 900), "#fff"));
        }
      });
      relief(A, i.l, i.d, 3);
    },
    // a red nebula
    (A, i) => {
      halo(A);
      A.fill(i.d);
      clouds(A, [i.m, "#d8343a", i.l, i.d, "#f07078", mix(i.d, DARK, 0.5)], 14, 33, 1, 27, 0.9);
      travel(A, 9, 71, 3, -2, (g, x, y, r, n) => A.dot(x, y, 1.6 + r * 1.8, white(0.4 + 0.6 * wave(A.t + n * 300, 1200))));
      relief(A, i.l, i.d, 3.5);
    },
    // astral crystal, broken and put together again
    (A, i) => {
      halo(A);
      A.fill(mix(i.d, DARK, 0.3));
      A.inside((g) => {
        const o = A.t / 1300;
        for (let n = 0; n < 15; n++) {
          const a = n * 0.9 + sin(o + n) * 0.25, x = -52 + n * 7.4, f = wave(A.t + n * 420, 2200);
          g.save();
          g.translate(x, 10 * sin(o * 1.4 + n * 2));
          g.rotate(a * 0.12 - 0.5);
          g.beginPath();
          poly(g, [[-5, -70], [6, -60], [9, 66], [-3, 72]]);
          g.fillStyle = A.stops(g.createLinearGradient(-5, 0, 9, 0), [mix(i.d, i.m, f), mix(i.m, i.l, f), i.d]);
          g.globalAlpha = 0.92;
          g.fill();
          g.restore();
        }
      });
      relief(A, i.l, i.d, 3);
      A.spark(2, 44, i.l, 10);
    },
    // a black hole: the light falls to the middle
    (A, i) => {
      A.glow("#ffffff", 8, () => halo(A, "#1c1d22"));
      A.fill("#08080b");
      A.inside((g) => {
        for (let n = 0; n < 26; n++) {
          const u = 1 - ((A.t / 2300 + rnd(n)) % 1), a = rnd(n * 3) * TAU + (1 - u) * 3.2, r = u * 62 + 5;
          g.beginPath();
          g.arc(0, 0, r, a, a + 0.55 + 0.5 * (1 - u));
          g.lineWidth = 1.6 + 2.6 * (1 - u);
          g.strokeStyle = css(n % 4 ? i.l : i.m, 0.95 * (1 - u) + 0.12);
          g.stroke();
        }
        A.dot(0, 0, 9, "#000");
        g.beginPath();
        g.arc(0, 0, 10, 0, TAU);
        g.lineWidth = 2.6;
        g.strokeStyle = "#ffffff";
        g.stroke();
        const f = floor(A.t / 60);
        for (let n = 0; n < 34; n++) {
          g.fillStyle = white(0.35 * rnd(f + n * 3));
          g.fillRect(rnd(f + n) * 100 - 50, rnd(f * 2 + n * 5) * 100 - 50, 2.4, 2.4);
        }
      });
      A.rim(3.4, A.diag(["#ffffff", i.m, "#3a3b42", i.l]));
    },
  ]);

  // Signicial: the scene of each cover
  add("sig", [
    // the light of a window
    (A, i) => {
      halo(A);
      A.bevel(i.d, i.m, i.l, 3.5);
      A.inside((g) => {
        const o = (A.t / 55) % 46;
        for (let x = -140; x < 100; x += 46) {
          g.beginPath();
          poly(g, [[x + o, 80], [x + o + 17, 80], [x + o + 77, -80], [x + o + 60, -80]]);
          g.fillStyle = white(0.42);
          g.fill();
        }
      });
    },
    // under water
    (A, i) => {
      halo(A);
      A.fill(A.down([i.l, i.run[2], i.run[4]], A.plus ? 46 : 16));
      A.inside((g) => {
        for (let n = 0; n < 7; n++) {
          g.beginPath();
          for (let x = -56; x <= 56; x += 5) {
            const y = -44 + n * 15 + sin(x / 9 + A.t / 520 + n * 1.7) * 5 + sin(x / 17 - A.t / 760 + n) * 5;
            g[x === -56 ? "moveTo" : "lineTo"](x, y);
          }
          g.lineWidth = 2.6;
          g.strokeStyle = white(0.42);
          g.stroke();
        }
      });
      travel(A, 8, 9, 0, -26, (g, x, y, r) => {
        g.beginPath();
        g.arc(x + sin(A.t / 300 + r * 9) * 3, y, 2.4 + r * 3.4, 0, TAU);
        g.lineWidth = 1.6;
        g.strokeStyle = white(0.9);
        g.stroke();
      });
      relief(A, "#ffffff", i.run[4], 3);
    },
    // snow over the steel
    (A, i) => {
      halo(A);
      A.bevel(i.d, i.m, mix(i.m, i.l, 0.4), 3.5);
      travel(A, 22, 15, -9, 30, (g, x, y, r) => A.dot(x, y, 1.7 + r * 2.5, white(0.95)));
    },
    // an old mosaic that advances
    (A, i) => {
      halo(A);
      A.fill(i.run[1]);
      A.inside((g) => {
        const o = (A.t / 75) % 26;
        for (let y = -70; y < 70; y += 13) for (let x = -80; x < 80; x += 26) {
          const k = floor((y + 70) / 13);
          g.beginPath();
          poly(g, [[x + o, y + 13], [x + o + 13, y], [x + o + 26, y + 13], [x + o + 20, y + 13], [x + o + 13, y + 6],
            [x + o + 6, y + 13]]);
          g.fillStyle = [i.run[3], mix(i.d, i.run[0], 0.35), i.run[4]][k % 3];
          g.fill();
        }
      });
      relief(A, i.l, i.d, 3.5);
    },
    // feathers in the wind
    (A, i) => {
      halo(A);
      A.fill(A.along([i.run[0], i.run[2], i.run[4]], -48, 48));
      travel(A, 9, 22, 46, 15, (g, x, y, r, n) => {
        g.save();
        g.translate(x, y);
        g.rotate(0.5 + sin(A.t / 320 + n * 2) * 0.55);
        g.beginPath();
        g.ellipse(0, 0, 10 + r * 5, 3, 0, 0, TAU);
        g.fillStyle = n % 2 ? "#ffffff" : css("#8d7a62", 0.85);
        g.fill();
        g.restore();
      });
      relief(A, "#ffffff", i.d, 3.5);
    },
    // a reactor: the energy goes up in pulses
    (A, i) => {
      halo(A);
      A.fill(mix(i.d, i.m, 0.45));
      A.inside((g) => {
        for (let n = 0; n < 4; n++) {
          const y = 70 - loop(A.t / 13 + n * 36, 144);
          g.fillStyle = A.stops(g.createLinearGradient(0, y - 15, 0, y + 15),
            [css(i.l, 0), "#fff2ee", css("#ff8a78", 0.9), css("#ff8a78", 0)]);
          g.fillRect(-60, y - 15, 120, 30);
        }
      });
      relief(A, i.l, i.d, 4);
    },
    // a whirl of its colours
    (A, i) => {
      halo(A, "#3a1c0c");
      const g = A.g, c = ["#f0452a", "#ff9a3c", "#ffd94a", "#b8ee6a", "#62d8a4", "#ffd94a", "#f0452a"];
      A.inside(() => {
        for (let k = 0; k < 5; k++) {
          const q = g.createConicGradient(A.t / 900 + k * 0.5, 0, 0);
          c.forEach((v, n) => q.addColorStop(n / 6, v));
          g.beginPath();
          g.arc(0, 0, 72 - k * 15, 0, TAU);
          g.fillStyle = q;
          g.fill();
        }
      });
      relief(A, "#fffbe0", "#7a2c10", 3.5);
    },
    // rain, and a thunder now and then
    (A, i) => {
      halo(A);
      A.fill(A.along([i.run[0], i.run[1], i.run[3], i.run[4]], -48, 48));
      travel(A, 18, 31, -22, 150, (g, x, y, r) => {
        g.beginPath();
        g.moveTo(x, y);
        g.lineTo(x + 3, y - 15 - r * 8);
        g.lineWidth = 2;
        g.strokeStyle = css("#dcd2ff", 0.8);
        g.stroke();
      });
      const f = flash(A.t + A.k * 60, 2700, 260);
      if (f) A.inside((g) => all(g, white(0.8 * f)));
      relief(A, "#e6c8ff", i.d, 3.5);
    },
    // a meteor that leaves the stone burning
    (A, i) => {
      halo(A, "#101013");
      A.bevel("#38383c", i.m, i.l, 3.5);
      const u = (A.t % 2100) / 900;
      if (u < 1.2) A.inside((g) => {
        const x = lerp(75, -75, u), y = lerp(-75, 75, u);
        g.lineCap = "round";
        g.beginPath();
        g.moveTo(x, y);
        g.lineTo(x + 62, y - 62);
        g.lineWidth = 11;
        g.strokeStyle = A.stops(g.createLinearGradient(x, y, x + 62, y - 62), ["#ffffff", "#ffe0a8", "rgba(255,120,40,0)"]);
        g.stroke();
      });
      const h = clamp(1 - ((A.t % 2100) - 700) / 1200) * ((A.t % 2100) > 700 ? 1 : 0);
      if (h) A.inside((g) => all(g, A.out([css("#ff9a50", 0.75 * h), "rgba(255,90,20,0)"], 46)));
    },
    // a velvet curtain
    (A, i) => {
      halo(A);
      A.fill(i.m);
      A.inside((g) => {
        for (let n = -6; n < 7; n++) {
          const x = n * 11 + sin(A.t / 800 + n * 0.6) * 3.4;
          g.fillStyle = A.stops(g.createLinearGradient(x, 0, x + 11, 0),
            [mix(i.m, "#2a0512", 0.62), i.m, mix(i.l, i.m, 0.25), mix(i.m, "#2a0512", 0.62)]);
          g.fillRect(x, -70, 11.6, 140);
        }
        const s = sin(A.t / 1000) * 34;
        all(g, A.stops(g.createRadialGradient(s, -26, 2, s, 0, 40), ["rgba(255,236,226,.6)", "rgba(255,220,220,0)"]));
      });
      relief(A, i.l, i.d, 3.5);
    },
    // a retro sun
    (A, i) => {
      halo(A, "#2a0a4a");
      A.fill(A.along(i.run));
      A.inside((g) => {
        const o = (A.t / 75) % 14;
        for (let n = 0; n < 9; n++) {
          const y = -60 + n * 14 + o;
          g.fillStyle = css("#2a0a5a", 0.72);
          g.fillRect(-60, y, 120, clamp((y + 50) / 13, 0.6, 7));
        }
      });
      relief(A, "#fff2a0", "#5a0aa0", 3.5);
      A.glow("#ff3a90", 8, () => A.edge(1.2, "rgba(255,120,190,.8)"));
    },
    // drops on golden water
    (A, i) => {
      halo(A, "#5a3a02");
      A.fill(A.down(["#ffef3a", i.run[2], "#e88c10"], A.plus ? 46 : 16));
      A.inside((g) => {
        for (let n = 0; n < 3; n++) {
          const T = A.t / 2100 + n / 3, u = T % 1, k = floor(T) + n * 7, x = rnd(k) * 60 - 30, y = A.plus ? rnd(k * 3) * 60 - 30 : 0;
          for (const q of [0, 0.16]) {
            const v = u - q;
            if (v <= 0) continue;
            g.beginPath();
            g.ellipse(x, y, v * 56, v * 38, 0, 0, TAU);
            g.lineWidth = 4 * (1 - v);
            g.strokeStyle = `rgba(255,255,235,${0.95 * (1 - v)})`;
            g.stroke();
          }
        }
      });
      relief(A, "#fffbd0", "#b8700a", 3.5);
    },
    // living enamel: red, blue and green, liquid
    (A) => {
      halo(A, "#090a1c", 15);
      const T = A.t / 1000 + A.k * 0.6, w = (x, y) => {
        const a = x / 19, b = y / 19;
        return sin(a * 1.15 + T * 0.75 + 1.7 * sin(b * 1.3 - T * 0.55)) * 0.5 + cos(b * 1.4 - T * 0.6 + 1.6 * sin(a * 1.1 + T * 0.45)) * 0.5;
      };
      field(A, (x, y, d) => lit((X, Y) => dome(deep(X, Y, A.plus), 8) * 1.1 + w(X, Y) * 3.2, x, y,
        IRI(0.24 + w(x, y) * 0.19 + (x - y * 0.45) / 132 + T * 0.045), 0.42, 0.86, 0.95, 34));
      A.edge(1.4, css("#05060f", 0.8));
    },
    // petals over the sunset
    (A, i) => {
      halo(A, "#25083a");
      A.fill(A.down(["#f07a10", "#a82c58", "#4a0f8c"], A.plus ? 46 : 16));
      travel(A, 11, 51, 13, 34, (g, x, y, r, n) => {
        g.save();
        g.translate(x, y);
        g.rotate(A.t / 500 + n * 2);
        g.scale(1, 0.45 + 0.55 * abs(sin(A.t / 420 + n)));
        g.beginPath();
        g.ellipse(0, 0, 6 + r * 2.5, 3.6, 0, 0, TAU);
        g.fillStyle = n % 3 ? "#ffc4d8" : "#ff7a9c";
        g.fill();
        g.restore();
      });
      relief(A, "#ffc890", "#2a0650", 3.5);
    },
    // corrupt chrome, with pieces that jump as in its letter
    (A) => {
      halo(A, "#0c0818", 15);
      const T = A.t / 1000 + A.k * 0.5,
        w = (x, y) => sin(x / 13 + T * 0.8 + 1.4 * sin(y / 15 - T * 0.6)) * 0.5 + sin(y / 11 - T * 0.5 + 1.2 * sin(x / 17)) * 0.5,
        st = floor(A.t / 170);
      field(A, (x, y) => {
        const by = floor((y + 60) / 6.5), bx = floor((x + 60) / 13), k = by * 17 + bx * 5 + floor(st / (2 + (by % 3))) * 3.3,
          j = rnd(k) > 0.8 ? 1 : 0, X = x + j * (rnd(k * 3) - 0.5) * 44;
        return lit((a, b) => dome(deep(a, b, A.plus), 7) * 1.05 + w(a + X - x, b) * 2.2, x, y,
          CHR((X * 0.62 + y * 0.78) / 76 + w(X, y) * 0.13 - T * 0.16), 0.55, 0.66, 0.75, 30);
      });
      blocks(A, 5, 9, 23, 620, ["#7a08e8", "#ff00d0", "#2a08d0"], "#12e020");
    },
    // an accretion disc
    (A, i) => {
      halo(A, "#20183c");
      A.fill(A.down(i.run, A.plus ? 46 : 16));
      const g = A.g;
      A.inside(() => {
        for (let k = 0; k < 4; k++) {
          const q = g.createConicGradient(A.t / (520 + k * 160) + k, 0, 0);
          q.addColorStop(0, W0);
          q.addColorStop(0.42, W0);
          q.addColorStop(0.62, white(0.85));
          q.addColorStop(0.7, W0);
          q.addColorStop(1, W0);
          g.beginPath();
          g.arc(0, 0, 16 + k * 13, 0, TAU);
          g.lineWidth = 9;
          g.strokeStyle = q;
          g.stroke();
        }
        A.dot(0, 0, 8, "#150c28");
      });
      relief(A, "#ffe0f0", "#2a6ab0", 3);
    },
    // the echo of a city
    (A, i) => {
      halo(A, "#0a0a16");
      A.fill(A.along(["#12477e", "#3a2448", "#b00a10", "#ee1014"], -48, 48));
      relief(A, "#7ab4f0", "#3a0408", 3.5);
      const e = 0.35 + 0.65 * wave(A.t, 2300);
      A.post((q, o, z) => {
        for (let n = 4; n; n--) {
          q.globalAlpha = 0.34;
          q.drawImage(o, (n % 2 ? 1 : -1) * n * 4.6 * e * z, floor(sin(A.t / 300 + n) * 2) * z);
        }
        q.globalAlpha = 1;
        q.drawImage(o, 0, 0);
      });
      A.glitch(5, 1900, 220, 11);
    },
    // interference
    (A, i) => {
      halo(A, "#120518");
      A.fill(A.down(["#5a0a30", "#2c0a48", "#1a1560"], A.plus ? 46 : 16));
      travel(A, 24, 61, 130, 0, (g, x, y, r, n) => {
        const Y = -50 + n * 4.3, L = 18 + r * 46, c = n % 3 ? "#6a4cff" : "#ff2a68";
        g.fillStyle = A.stops(g.createLinearGradient(x - L, 0, x, 0), [css(c, 0), css(c, 0.95)]);
        g.fillRect(x - L, Y, L, 2.6);
      });
      relief(A, "#d84a80", "#2a2ac0", 3.5);
    },
  ]);

  // 7K: the screens and lights of a machine, with the ring of their medals
  const ring = (A, i, w = 5) => A.rim(w, A.diag([mix(i.l, "#ffffff", 0.25), i.l, i.l, i.m]));
  add("7k", [
    // on standby
    (A, i) => {
      halo(A, "#15161a");
      A.fill("#2a2d33");
      A.inside((g) => all(g, A.out([css("#c3c8d1", 0.2 + 0.5 * wave(A.t, 3200)), "rgba(195,200,209,.05)"], 52)));
      A.rim(5, "#aab0ba");
    },
    // it loads
    (A, i) => {
      halo(A, "#0e131a");
      A.fill(mix(i.d, "#0c1016", 0.55));
      A.inside((g) => {
        const u = min(1, (A.t % 2800) / 2200), x = -48 + 98 * u;
        g.fillStyle = A.down([i.l, i.m, i.d]);
        g.fillRect(-60, -60, x + 60, 120);
        g.fillStyle = "#ffffff";
        g.fillRect(x - 3, -60, 3.4, 120);
        for (let v = -36; v < 50; v += 12) { g.fillStyle = css("#0c1016", 0.65); g.fillRect(v, -60, 2.2, 120); }
      });
      ring(A, i);
    },
    // a tank of water
    (A, i) => {
      halo(A, "#08121c");
      A.fill(mix(i.d, "#060d14", 0.5));
      A.inside((g) => {
        const lv = A.plus ? -8 : -3;
        for (const [o, c] of [[1.4, css(i.m, 0.6)], [0, i.m]]) {
          g.beginPath();
          g.moveTo(-60, 70);
          for (let x = -60; x <= 60; x += 4) g.lineTo(x, lv + x * 0.13 * sin(A.t / 800) + sin(x / 11 + A.t / 260 + o) * 3.6 - o * 3);
          g.lineTo(60, 70);
          g.closePath();
          g.fillStyle = c;
          g.fill();
        }
      });
      travel(A, 6, 3, 0, -20, (g, x, y, r) => { if (y > 0) A.dot(x, y, 1.6 + r * 2, css(i.l, 0.9)); });
      ring(A, i);
    },
    // a sonar
    (A, i) => {
      halo(A, "#06161a");
      A.fill(mix(i.d, "#04100f", 0.35));
      A.inside((g) => {
        for (let n = 0; n < 3; n++) {
          const u = (A.t / 2100 + n / 3) % 1;
          g.beginPath();
          g.arc(0, 0, u * 58, 0, TAU);
          g.lineWidth = 6 * (1 - u) + 1;
          g.strokeStyle = css(i.l, 1 - u);
          g.stroke();
        }
        A.dot(0, 0, 5.4, "#ffffff");
      });
      ring(A, i);
    },
    // a circuit: pulses along its tracks
    (A, i) => {
      halo(A, "#071710");
      A.fill(mix(i.m, i.d, 0.6));
      const T = [[[-60, -7], [-20, -7], [-10, 3], [60, 3]], [[-60, 8], [-30, 8], [-22, 0], [60, -8]]].concat(A.plus ?
        [[[-7, -60], [-7, -20], [4, -9], [4, 60]], [[8, -60], [8, -28], [-2, -18], [-8, 60]]] : []);
      A.inside(() => {
        T.forEach((P, n) => {
          A.line(P, 2.6, css(i.l, 0.55));
          const u = ((A.t / 1300 + n * 0.37) % 1) * 3, k = min(2, floor(u)), f = u - k;
          A.glow(i.l, 9, () => A.dot(lerp(P[k][0], P[k + 1][0], f), lerp(P[k][1], P[k + 1][1], f), 4, "#ffffff"));
        });
      });
      ring(A, i, 4.5);
    },
    // code that falls
    (A, i) => {
      halo(A, "#08170a");
      A.fill(mix(i.d, "#030a04", 0.5));
      A.inside((g) => {
        for (let c = 0; c < 12; c++) {
          const v = 26 + rnd(c) * 34, y0 = loop(rnd(c * 5) * 160 + (A.t / 1000) * v, 160) - 80;
          for (const o of [0, 80]) for (let k = 0; k < 8; k++) {
            const y = floor((loop(y0 + o + 80, 160) - 80 - k * 8.4) / 8.4) * 8.4;
            if (rnd(c * 7 + y + floor(A.t / 260)) < 0.16) continue;
            g.fillStyle = k ? css(i.l, 1 - k * 0.1) : "#ffffff";
            g.fillRect(-52 + c * 9, y, 6, 6.2);
          }
        }
      });
      ring(A, i);
    },
    // stripes of a belt
    (A, i) => {
      halo(A, "#141a04");
      A.fill(mix(i.d, "#0a0e02", 0.35));
      A.inside((g) => {
        const o = (A.t / 38) % 22;
        g.lineWidth = 9.4;
        for (let x = -130; x < 110; x += 22) {
          g.strokeStyle = A.down([i.l, i.m]);
          g.beginPath();
          g.moveTo(x + o, 60);
          g.lineTo(x + o + 60, -60);
          g.stroke();
        }
      });
      ring(A, i);
    },
    // a scanner
    (A, i) => {
      halo(A, "#1c1604");
      A.fill(A.down([mix(i.m, i.l, 0.2), i.m, i.d]));
      A.inside((g) => {
        g.fillStyle = "rgba(30,22,0,.34)";
        for (let v = -50; v < 50; v += 6.5) g.fillRect(-60, v, 120, 2.6);
        const h = A.plus ? 52 : 18, y = h * sin(A.t / 560);
        g.fillStyle = A.stops(g.createLinearGradient(0, y - 13, 0, y + 13), [css(i.l, 0), "#ffffff", css(i.l, 0)]);
        g.fillRect(-60, y - 13, 120, 26);
      });
      ring(A, i);
    },
    // a honeycomb whose cells light up
    (A, i) => {
      halo(A, "#1e1202");
      A.fill(mix(i.d, "#140a00", 0.4));
      A.inside((g) => {
        const r = 9.6;
        for (let y = -4; y <= 4; y++) for (let x = -4; x <= 4; x++) {
          const X = x * r * 1.74 + (y & 1) * r * 0.87, Y = y * r * 1.5, f = wave(A.t + rnd(x * 5 + y * 11) * 4000, 1900);
          g.beginPath();
          for (let k = 0; k < 6; k++) g.lineTo(X + cos(k * PI / 3 + PI / 6) * r * 0.86, Y + sin(k * PI / 3 + PI / 6) * r * 0.86);
          g.closePath();
          g.fillStyle = mix(i.d, f > 0.8 ? "#fff0cc" : i.l, f);
          g.fill();
        }
      });
      ring(A, i, 4.5);
    },
    // a furnace
    (A, i) => {
      halo(A, "#200a04");
      const v = 0.35 + 0.65 * pulse(A.t, 1200);
      A.fill(A.out([[0, mix(i.l, "#ffffff", v)], [0.25 + 0.25 * v, i.l], [0.7, i.m], [1, i.d]], 54));
      travel(A, 9, 23, 5, -44, (g, x, y, r) => A.dot(x, y, 1.6 + r * 1.8, css("#fff0d0", 0.9)));
      ring(A, i, 4.5);
    },
    // an alarm that turns
    (A, i) => {
      halo(A, "#22060a");
      A.fill(i.m);
      const g = A.g;
      A.inside(() => {
        const q = g.createConicGradient(A.t / 330, 0, 0);
        for (const [p, c] of [[0, css("#fff0f0", 0)], [0.1, "#fff0f0"], [0.24, css("#fff0f0", 0)], [0.5, css("#fff0f0", 0)],
          [0.6, "#fff0f0"], [0.74, css("#fff0f0", 0)], [1, css("#fff0f0", 0)]]) q.addColorStop(p, c);
        all(g, q);
        all(g, A.out([W0, css(i.d, 0.55)], 60));
      });
      ring(A, i);
    },
    // a hologram out of focus now and then
    (A, i) => {
      halo(A, "#0e0c2c");
      A.fill(A.down([i.l, i.m, i.d]));
      A.inside((g) => {
        const o = (A.t / 60) % 7;
        g.fillStyle = css("#14104a", 0.5);
        for (let v = -56; v < 56; v += 7) g.fillRect(-60, v + o, 120, 2.8);
        all(g, `rgba(255,255,255,${0.14 * (floor(A.t / 70) % 3 === 0 ? 1 : 0)})`);
      });
      ring(A, i);
      A.split(1.6, ["#ff5ad8", "#5ae8ff"], 0.5);
      A.glitch(7, 1800, 260, 9);
    },
    // a radar
    (A, i) => {
      halo(A, "#170a26");
      A.fill(mix(i.d, "#0c0418", 0.35));
      const g = A.g;
      A.inside(() => {
        const a = A.t / 640, q = g.createConicGradient(a, 0, 0);
        q.addColorStop(0, css(i.l, 0));
        q.addColorStop(0.55, css(i.l, 0));
        q.addColorStop(0.995, css(i.l, 1));
        q.addColorStop(1, "#ffffff");
        all(g, q);
        for (const r of [18, 36]) {
          g.beginPath();
          g.arc(0, 0, r, 0, TAU);
          g.lineWidth = 1.6;
          g.strokeStyle = css(i.l, 0.55);
          g.stroke();
        }
        for (let n = 0; n < 4; n++) {
          const b = rnd(n * 3) * TAU, r = 16 + rnd(n) * 26, f = 1 - loop(a - b, TAU) / TAU;
          A.dot(cos(b) * r, sin(b) * r * (A.plus ? 1 : 0.25), 3.6, white(f ** 2));
        }
      });
      ring(A, i);
    },
    // beams that go up
    (A, i) => {
      A.glow(i.m, 12, () => halo(A, "#240a20"));
      A.fill(A.down([i.l, i.m, i.d], A.plus ? 46 : 16));
      travel(A, 15, 81, 0, -95, (g, x, y, r) => {
        const L = 24 + r * 30;
        g.fillStyle = A.stops(g.createLinearGradient(0, y, 0, y + L), ["#ffffff", css(i.l, 0)]);
        g.fillRect(x - 1.7, y, 3.4, L);
      });
      ring(A, i, 4.5);
      A.spark(1, 91, "#fff", 10);
    },
    // Aphelion, the wind of the sun: threads of light that go away from it, gold where they begin
    (A) => {
      A.glow("#d6e2f6", 9, () => halo(A, "#0a0d15"));
      const T = A.t / 1000 + A.k * 0.4;
      field(A, (x, y) => {
        const z = y + 5 * sin(x / 27 - T * 0.9) + 14 * (fbm(x / 34 - T * 0.5, y / 30, 61) - 0.5), n = fbm(x / 46 - T * 1.05, z / 3.4, 67),
          m = fbm(x / 30 - T * 1.7, z / 7.5 + 9, 71), v = clamp((n * 0.62 + m * 0.5 - 0.34) * 2.5), gold = clamp(1.25 - (x + 48) / 52), h = v ** 3.2;
        return [min(255, 20 + v * lerp(168, 255, gold) + 120 * h), min(255, 26 + v * lerp(190, 178, gold) + 118 * h),
          min(255, 44 + v * lerp(236, 72, gold) + 105 * h * (1 - gold * 0.5))];
      });
      travel(A, 8, 83, 74, 0, (g, x, y, r) => {
        g.fillStyle = A.stops(g.createLinearGradient(x - 13, 0, x, 0), [W0, white(0.9)]);
        g.fillRect(x - 13, y, 13, 1.1 + r);
      });
      A.rim(3.4, A.along(["#ffdfae", "#ffffff", "#aab6c8", "#dbe0e3"], -48, 48));
    },
    // Stellium: black, with a rainbow that goes round its border
    (A) => {
      const c = ["#ff4d6d", "#ff9d4d", "#ffe45c", "#5be88a", "#4dc8ff", "#7f7bff", "#e07bff", "#ff4d6d"], a = A.t / 800, g = A.g,
        q = g.createConicGradient(a, 0, 0);
      c.forEach((v, n) => q.addColorStop(n / 7, v));
      g.save();
      g.globalAlpha = 0.6;
      A.glow("#8f7bff", 18, () => A.edge(6, q));
      g.restore();
      A.base(13, "#000");
      A.edge(8, q);
      A.fill("#050507");
      travel(A, 16, 7, 5, 3, (h, x, y, r, n) => A.dot(x, y, 1.3 + r * 2, white(0.25 + 0.75 * wave(A.t + n * 400, 1300))));
      const u = (A.t % 2600) / 620;
      if (u < 1) A.inside((h) => {
        const x = lerp(-70, 70, u);
        h.beginPath();
        h.moveTo(x, x * 0.4);
        h.lineTo(x - 34, x * 0.4 - 13.6);
        h.lineWidth = 3;
        h.strokeStyle = A.stops(h.createLinearGradient(x, 0, x - 34, 0), ["#ffffff", W0]);
        h.stroke();
      });
    },
    // Aeternium, a nebula that folds on itself, with veins of light
    (A) => {
      A.glow("#a060ff", 12, () => halo(A, "#14063a"));
      const T = A.t / 1000 + A.k * 0.6, c = ramp(["#2a1290", "#6a3cf0", "#c05cf0", "#ff86dc", "#8a6cff", "#3a6cff"]);
      field(A, (x, y, d) => {
        const a = x / 40, b = y / 40, u = fbm(a + T * 0.16, b - T * 0.1, 11), v = fbm(a + 2.6 * u + 3, b + 2.3 * u - T * 0.13, 17),
          w = fbm(a + 2.2 * v, b + 2.2 * u + T * 0.11, 23), q = c(w * 1.9 + T * 0.05), vein = clamp(1 - abs(v - 0.5) * 17) ** 1.6,
          dark = 0.62 + 0.8 * u, e = dome(d, 5) / 5;
        return [min(255, q[0] * dark * (0.7 + 0.3 * e) + 215 * vein), min(255, q[1] * dark * (0.7 + 0.3 * e) + 190 * vein),
          min(255, q[2] * dark * (0.75 + 0.25 * e) + 205 * vein)];
      });
      A.rim(3.4, A.diag(["#ffffff", "#ddaaff", "#7a50f0", "#ffc0ec"]));
    },
  ]);

  // 4K LN: a held note, and what each name means
  const note = (A, i) => {
    halo(A, mix(i.d, DARK, 0.22), 17);
    A.fill(A.down([i.l, i.body, mix(i.body, i.m, 0.6)], A.plus ? 46 : 16));
  }, glossy = (A, i) => { relief(A, "#ffffff", mix(i.m, i.d, 0.5), 3.5, 0.85); };
  add("ln", [
    // a held note: the light goes along it
    (A, i) => {
      note(A, i);
      const u = min(1, (A.t % 2600) / 2100), x = -50 + 102 * u;
      A.inside((g) => {
        g.fillStyle = white(0.5);
        g.fillRect(-60, -60, x + 60, 120);
        A.glow("#ffffff", 12, () => { g.fillStyle = "#ffffff"; g.fillRect(x - 3, -60, 4.4, 120); });
      });
      glossy(A, i);
    },
    // two currents in opposite ways
    (A, i) => {
      note(A, i);
      A.inside((g) => {
        for (const [s, c] of [[1, white(0.62)], [-1, css(i.d, 0.55)]]) for (let n = -4; n < 5; n++) {
          const P = [];
          for (let x = -56; x <= 56; x += 5) P.push([x, n * 15 + (s > 0 ? 0 : 7) + sin(x / 10 + s * A.t / 330) * 4]);
          A.line(P, 3.8, c);
        }
      });
      glossy(A, i);
    },
    // three pulses
    (A, i) => {
      note(A, i);
      A.inside((g) => {
        const o = (A.t / 22) % 60;
        for (let b = -2; b < 3; b++) for (let n = 0; n < 3; n++) {
          const y = 60 - o - b * 60 - n * 11;
          g.beginPath();
          poly(g, [[-60, y + 26], [0, y - 4], [60, y + 26], [60, y + 32], [0, y + 2], [-60, y + 32]]);
          g.fillStyle = white(0.72 - n * 0.2);
          g.fill();
        }
      });
      glossy(A, i);
    },
    // four squares that take turns
    (A, i) => {
      note(A, i);
      const k = floor(A.t / 330) % 4, f = 1 - ((A.t % 330) / 330) * 0.5;
      A.inside((g) => {
        [[-1, -1], [0, -1], [0, 0], [-1, 0]].forEach(([x, y], n) => {
          g.fillStyle = n === k ? white(0.85 * f) : n === (k + 3) % 4 ? white(0.35 * f) : css(i.d, 0.26);
          g.fillRect(x * 60, y * 60, 60, 60);
        });
        g.fillStyle = css(i.d, 0.8);
        g.fillRect(-1.4, -60, 2.8, 120);
        g.fillRect(-60, -1.4, 120, 2.8);
      });
      glossy(A, i);
    },
    // rays of a sun
    (A, i) => {
      note(A, i);
      A.inside((g) => {
        for (let n = 0; n < 10; n++) {
          const a = A.t / 1900 + n * TAU / 10;
          g.beginPath();
          g.moveTo(0, 0);
          g.arc(0, 0, 80, a, a + TAU / 20);
          g.closePath();
          g.fillStyle = css(i.m, 0.6);
          g.fill();
        }
        all(g, A.out([white(0.95), W0], 24));
      });
      glossy(A, i);
    },
    // pollen
    (A, i) => {
      note(A, i);
      travel(A, 15, 5, 7, -13, (g, x, y, r, n) => {
        const X = x + sin(A.t / 600 + n) * 4, R = 3 + r * 4.6;
        g.fillStyle = A.stops(g.createRadialGradient(X, y, 0, X, y, R), n % 3 ? ["#ffffff", white(0.75), W0]
          : [i.d, css(i.d, 0.7), css(i.d, 0)]);
        g.fillRect(X - R, y - R, R * 2, R * 2);
      });
      glossy(A, i);
    },
    // a city at night
    (A, i) => {
      halo(A, mix(i.d, DARK, 0.3), 17);
      A.fill(A.down([mix(i.m, i.d, 0.55), i.d], A.plus ? 46 : 16));
      A.inside((g) => {
        for (let y = 0; y < 12; y++) for (let x = 0; x < 11; x++) {
          const k = x * 13 + y * 7, f = floor(A.t / (500 + rnd(k) * 1500) + rnd(k * 3) * 9);
          if (rnd(k + f) < 0.42) continue;
          g.fillStyle = rnd(k * 5) > 0.75 ? "#ffffff" : rnd(k * 9) > 0.4 ? i.l : i.body;
          g.fillRect(-51 + x * 9.6, -51 + y * 8.8, 6, 5);
        }
      });
      relief(A, i.l, i.d, 3.5);
    },
    // wheat in the wind
    (A, i) => {
      note(A, i);
      A.inside((g) => {
        for (let n = 0; n < 24; n++) {
          const x = -56 + n * 5, s = sin(A.t / 520 - n * 0.36) * 9;
          for (const [y0, y1] of A.plus ? [[56, 6], [6, -52]] : [[20, -18]]) {
            g.beginPath();
            g.moveTo(x, y0);
            g.quadraticCurveTo(x, (y0 + y1) / 2, x + s + 5, y1);
            g.lineWidth = 2.7;
            g.strokeStyle = n % 3 ? css(i.d, 0.6) : white(0.8);
            g.stroke();
          }
        }
      });
      glossy(A, i);
    },
    // crimson lightning
    (A, i) => {
      halo(A, mix(i.d, DARK, 0.3), 17);
      A.fill(A.down([i.body, i.m, i.d], A.plus ? 46 : 16));
      const on = hits(A.t + A.k * 170, 1050, 520) < 1;
      relief(A, "#ffc0b4", i.d, 3.5);
      if (on) { jag(A, 7, 2, 28, 5, "#ffffff", "#ff6a5a"); jag(A, 53, 8, 34, 2.4, "#ffd8d0", "#ff3020"); }
    },
    // lacquer: a beat goes through it
    (A, i) => {
      note(A, i);
      const u = (A.t % 1500) / 1500;
      A.inside((g) => {
        for (const o of [0, 0.17]) {
          const v = u - o;
          if (v > 0 && v < 0.75) {
            g.beginPath();
            g.arc(0, 0, v * 78, 0, TAU);
            g.lineWidth = 13 * (1 - v);
            g.strokeStyle = white(0.85 * (1 - v / 0.75));
            g.stroke();
          }
        }
        all(g, A.stops(g.createLinearGradient(0, -46, 0, 10), [white(0.4), W0]));
      });
      glossy(A, i);
    },
    // dawn
    (A, i) => {
      const v = 0.5 - 0.5 * cos(A.t / 1500), h = A.plus ? 46 : 16;
      halo(A, "#2c3440", 17);
      A.fill(A.down([[0, mix("#3a5a78", i.body, v)], [0.55 - 0.35 * v, mix(i.m, i.body, v)], [1, "#fffbe0"]], h));
      A.inside((g) => {
        const y = h - v * h * 1.1;
        all(g, A.stops(g.createRadialGradient(0, y, 1, 0, y, 30), ["#ffffff", css("#fff6b8", 0.8), css("#fff6b8", 0)]));
      });
      glossy(A, i);
    },
    // sunset
    (A, i) => {
      const h = A.plus ? 46 : 16;
      halo(A, mix(i.d, DARK, 0.4), 17);
      A.fill(A.down([i.l, i.body, i.m, mix(i.d, "#401020", 0.5)], h));
      A.inside((g) => {
        const y = lerp(-h * 0.55, h * 0.35, 0.5 - 0.5 * cos(A.t / 1700));
        A.dot(0, y, 13, "#fff2d0");
        g.fillStyle = css("#5a1a18", 0.55);
        g.fillRect(-60, h * 0.12, 120, 90);
        for (let n = 0; n < 7; n++) {
          const w = 26 + 10 * sin(A.t / 300 + n * 1.4) - n * 1.5;
          g.fillStyle = css("#ffe0b0", 0.85 - n * 0.09);
          g.fillRect(-w / 2, h * 0.17 + n * 5.4, w, 2.3);
        }
      });
      glossy(A, i);
    },
    // night, with a shooting star
    (A, i) => {
      halo(A, mix(i.d, DARK, 0.45), 17);
      A.fill(A.down([mix(i.d, "#0a0c38", 0.5), mix(i.m, i.d, 0.4), i.body], A.plus ? 46 : 16));
      travel(A, 17, 19, 3, 0, (g, x, y, r, n) => A.dot(x, y, 1.5 + r * 2.5, white(0.3 + 0.7 * wave(A.t + n * 420, 1400))));
      const u = ((A.t + A.k * 500) % 2400) / 560;
      if (u < 1) A.inside((g) => {
        const x = lerp(60, -70, u), y = lerp(-34, 26, u);
        g.beginPath();
        g.moveTo(x, y);
        g.lineTo(x + 40, y - 18);
        g.lineWidth = 4;
        g.strokeStyle = A.stops(g.createLinearGradient(x, y, x + 40, y - 18), ["#ffffff", W0]);
        g.stroke();
      });
      relief(A, i.l, i.d, 3.5);
    },
    // darkness: the shadow eats the moon
    (A, i) => {
      halo(A, "#0c0c10", 17);
      A.fill(A.down(["#e4e5ec", i.body, i.m], A.plus ? 46 : 16));
      const x = 34 * sin(A.t / 1500);
      A.inside((g) => {
        for (let n = 0; n < 9; n++) {
          const a = A.t / 900 + n * 1.3, X = x + sin(a) * 20 + (n - 4) * 5, Y = cos(a * 0.8 + n) * 30, R = 17 + 7 * rnd(n);
          g.fillStyle = A.stops(g.createRadialGradient(X, Y, 0, X, Y, R), ["rgba(8,8,14,.95)", "rgba(8,8,14,.6)", "rgba(8,8,14,0)"]);
          g.fillRect(X - R, Y - R, R * 2, R * 2);
        }
      });
      relief(A, "#ffffff", "#2a2a32", 4);
    },
    // a dream, out of focus
    (A, i) => {
      note(A, i);
      travel(A, 8, 29, 6, -8, (g, x, y, r, n) => {
        g.beginPath();
        g.arc(x, y, 6 + r * 7, 0, TAU);
        g.fillStyle = white(0.16 + 0.24 * wave(A.t + n * 500, 2100));
        g.fill();
      });
      glossy(A, i);
      const v = 3 + 6 * wave(A.t, 2600);
      A.split(v, ["#ff5aa0", "#60d8ff"], 0.5);
      A.glitch(6, 2300, 240, 10);
    },
    // snow and gusts at night
    (A, i) => {
      note(A, i);
      travel(A, 9, 37, 120, 9, (g, x, y, r) => {
        const L = 26 + r * 26;
        g.fillStyle = A.stops(g.createLinearGradient(x - L, 0, x, 0), [W0, white(0.85)]);
        g.fillRect(x - L, y, L, 2.4);
      });
      travel(A, 11, 43, 34, 17, (g, x, y, r) => A.dot(x, y, 1.7 + r * 2.1, "#ffffff"));
      glossy(A, i);
    },
  ]);

  root.DanMaterials = { has: (key) => !!MADE[key], paint, rest };
})(window);
