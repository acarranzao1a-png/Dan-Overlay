/* What the drop of the song does to skin 15 (Settings > Music > Drop effect;
 * off until it is chosen).  Where the drops are: ../beat/drops.js.
 *
 *   prism   the picture slides apart in strips, and its colours with them
 *   melt    everything turns to liquid and sets again
 *   glass   it breaks, holds in the air and closes
 *
 *   DropFx.NUM[kind]    its number in the shader of melt.js (graphics card)
 *   DropFx.LAST[kind]   seconds it lasts;  LEAD: and it is felt this long before
 *   DropFx.lead(d)      how close it is, 0..1  (d: seconds since the drop, < 0 before)
 *   DropFx.text(kind, d)   what the text does: { x, scale }
 *   DropFx.soft(view)   the same without a graphics card, on a canvas of its own:
 *       prepare()  the page as it is now;  draw(kind, d, tint) -> it covers;  stop()
 */
(function (root) {
  "use strict";
  const NUM = { prism: 2, melt: 3, glass: 5 }, LAST = { prism: 0.95, melt: 1.9, glass: 0.8 }, LEAD = 0.8;
  const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v), smooth = (t) => t * t * (3 - 2 * t);
  const rnd = (n) => { const v = Math.sin(n * 127.1 + 11.7) * 43758.5453; return v - Math.floor(v); };
  const lead = (d) => (d < 0 ? clamp(1 + d / LEAD) ** 2 : 0);
  // the effects end at exactly nothing: the page takes over unseen
  const ending = (kind, d) => 1 - smooth(clamp((d / LAST[kind] - 0.72) / 0.28));
  function text(kind, d) {
    if (d < 0) return { x: 0, scale: 1 - 0.05 * lead(d) };
    const e = ending(kind, d), a = kind === "prism" ? Math.exp(-d * 4.6) * e : 0;
    return { x: a > 0.06 ? (rnd(Math.floor(d * 24)) - 0.5) * 9 * a : 0, scale: 1 + 0.115 * Math.exp(-d * 7) * Math.cos(d * 17) * e };
  }

  // ── without a graphics card ──────────────────────────────────────────────
  const canvas = () => { const c = document.createElement("canvas"); c.width = c.height = 1; return c; };
  function soft(view) {
    const cv = canvas(), ctx = cv.getContext("2d"), page = canvas(), rgb = [canvas(), canvas(), canvas()], small = canvas(), out = canvas();
    let w = 0, h = 0, kind = "", ready = false, on = false, src = null, img = null, cells = null, cellsOf = "", field = null, seen = false;
    cv.style.visibility = "hidden";
    view.host.append(cv);

    // the page without its text: picture, shade and emblem
    function prepare(k) {
      kind = k; ready = false;
      w = Math.max(2, Math.round(Math.min(960, view.W * view.D))); h = Math.max(2, Math.round((w * view.H) / view.W));
      for (const c of [cv, page]) { c.width = w; c.height = h; }
      const c = page.getContext("2d", { willReadFrequently: k === "melt" }), u = w / view.W, e = view.size * u * view.spread();
      if (!view.bare()) { c.drawImage(view.art, 0, 0, w, h); c.drawImage(view.shadeCv, 0, 0, w, h); }
      c.globalAlpha = view.S.opacity; c.drawImage(view.emb, (w - e) / 2, (h - e) / 2 - 1.2 * view.U * u, e, e); c.globalAlpha = 1;
      if (k === "prism") rgb.forEach((r, i) => {              // its three colours apart
        r.width = w; r.height = h;
        const x = r.getContext("2d");
        x.drawImage(page, 0, 0); x.globalCompositeOperation = "multiply"; x.fillStyle = ["#f00", "#0f0", "#00f"][i]; x.fillRect(0, 0, w, h);
        x.globalCompositeOperation = "destination-in"; x.drawImage(page, 0, 0);
      });
      if (k === "melt") {
        const sw = Math.min(320, w), sh = Math.max(2, Math.round((sw * h) / w));
        small.width = out.width = sw; small.height = out.height = sh;
        const x = small.getContext("2d", { willReadFrequently: true }); x.imageSmoothingQuality = "medium"; x.drawImage(page, 0, 0, sw, sh);
        try { src = new Uint32Array(x.getImageData(0, 0, sw, sh).data.buffer); } catch (_) { return; }        // a picture this page may not read
        img = out.getContext("2d").createImageData(sw, sh);
        field = { n: view.noise(), gw: ((sw - 1) >> 3) + 2, gh: ((sh - 1) >> 3) + 2 };
        field.x = new Float32Array(field.gw * field.gh); field.y = new Float32Array(field.gw * field.gh);
      }
      if (k === "glass" && cellsOf !== `${w}x${h}`) { cells = shards(w, h); cellsOf = `${w}x${h}`; }
      ready = true;
    }

    // the pieces: each point of a loose grid takes what is nearest to it
    function shards(W, H) {
      const step = H / 3.2, pts = [];
      for (let y = -1, n = 0; y * step < H + step; y++) for (let x = -1; x * step < W + step; x++, n++) pts.push([(x + 0.1 + 0.8 * rnd(n * 3 + 1)) * step, (y + 0.1 + 0.8 * rnd(n * 3 + 2)) * step]);
      const list = [];
      pts.forEach((p, i) => {
        let poly = [[0, 0], [W, 0], [W, H], [0, H]];
        for (const q of pts) {
          if (q === p || !poly.length) continue;
          const nx = q[0] - p[0], ny = q[1] - p[1], c = (nx * (p[0] + q[0]) + ny * (p[1] + q[1])) / 2, side = (v) => nx * v[0] + ny * v[1] - c, next = [];
          poly.forEach((a, j) => {
            const b = poly[(j + 1) % poly.length], s = side(a), t = side(b);
            if (s <= 0) next.push(a);
            if (s < 0 && t > 0 || s > 0 && t < 0) { const k = s / (s - t); next.push([a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k]); }
          });
          poly = next;
        }
        if (poly.length < 3) return;
        const x = poly.reduce((s, v) => s + v[0], 0) / poly.length, y = poly.reduce((s, v) => s + v[1], 0) / poly.length, dx = x - W / 2, dy = y - H / 2, l = Math.hypot(dx, dy) || 1;
        const path = new Path2D(); poly.forEach((v, j) => (j ? path.lineTo(v[0], v[1]) : path.moveTo(v[0], v[1]))); path.closePath();
        const xs = poly.map((v) => v[0]), ys = poly.map((v) => v[1]), x0 = Math.max(0, Math.floor(Math.min(...xs)) - 1), y0 = Math.max(0, Math.floor(Math.min(...ys)) - 1);
        list.push({ path, x, y, dx: dx / l, dy: dy / l, z: rnd(i * 5 + 3), box: [x0, y0, Math.min(W, Math.ceil(Math.max(...xs)) + 1) - x0, Math.min(H, Math.ceil(Math.max(...ys)) + 1) - y0] });
      });
      return list.sort((a, b) => a.z - b.z);
    }

    function prism(d) {
      const a = Math.exp(-d * 4.6) * ending("prism", d), st = Math.floor(d * 24), zoom = 1 + 0.05 * Math.exp(-d * 6) * ending("prism", d), split = 0.034 * a * h * 1.25;
      const zh = h * zoom, zw = w * zoom, ox = (w - zw) / 2, oy = (h - zh) / 2, rows = [];
      for (let y = 0; y < h;) {                                // thick strips, and thin ones within
        const hh = Math.max(4, Math.round((0.05 + 0.11 * rnd(st * 7 + rows.length)) * h)), far = rnd(st + rows.length * 13) > 0.45 ? (rnd(st * 3 + rows.length) - 0.5) * 0.34 : (rnd(st * 5 + rows.length) - 0.5) * 0.05;
        rows.push([y, Math.min(hh, h - y), far * a * h]); y += hh;
      }
      ctx.globalCompositeOperation = "lighter";
      [split, 0, -split].forEach((s, i) => { for (const [y, hh, x] of rows) {
        const sy = (y - oy) / zoom, at = ox + x + s;
        ctx.drawImage(rgb[i], 0, sy, w, hh / zoom, at, y, zw, hh);
        // the end of a strip that slid away: its other side
        if (!view.bare()) { if (at > 0) ctx.drawImage(rgb[i], w - at / zoom, sy, at / zoom, hh / zoom, 0, y, at, hh); else if (at + zw < w) { const r = w - at - zw; ctx.drawImage(rgb[i], 0, sy, r / zoom, hh / zoom, at + zw, y, r, hh); } }
      } });
      ctx.globalCompositeOperation = "source-over";
    }

    function glass(d) {
      const a = (1 - smooth(clamp((d - 0.2) / 0.58))) * (1 - Math.exp(-d * 34)), bare = view.bare();
      if (!bare) { ctx.fillStyle = "#04060c"; ctx.fillRect(0, 0, w, h); }
      ctx.lineWidth = Math.max(1, h * 0.004);
      for (const s of cells) {
        const far = (0.02 + 0.062 * s.z) * a * h, k = 1 + 0.10 * (s.z - 0.35) * a;
        ctx.setTransform(1, 0, 0, 1, s.x + s.dx * far, s.y + s.dy * far); ctx.rotate((s.z - 0.5) * 0.30 * a); ctx.scale(k, k); ctx.translate(-s.x, -s.y);
        ctx.save(); ctx.clip(s.path); const [x, y, bw, bh] = s.box; ctx.drawImage(page, x, y, bw, bh, x, y, bw, bh);
        if (!bare) { const l = (s.z - 0.45) * 0.55 * a; ctx.fillStyle = l > 0 ? `rgba(255,255,255,${(l * 0.6).toFixed(3)})` : `rgba(0,0,0,${(-l * 1.2).toFixed(3)})`; ctx.fillRect(x, y, bw, bh); }
        ctx.restore();
        ctx.strokeStyle = `rgba(255,255,255,${(0.42 * a).toFixed(3)})`; ctx.stroke(s.path);
      }
      ctx.setTransform(1, 0, 0, 1, 0, 0);
    }

    function melt(d) {
      const sw = small.width, sh = small.height, { n, gw, gh, x: FX, y: FY } = field, M = 255, dst = new Uint32Array(img.data.buffer);
      const a = Math.exp(-d * 2.5) * (1 - Math.exp(-d * 26)) * ending("melt", d), z = 1 / (1 + 0.06 * a), t = d * 1.5, k = 118 / sh, o1 = t * 24, o2 = t * 15;
      const at = (f, x, y) => f[((y & M) << 8) + (x & M)];
      for (let y = 0, i = 0; y < gh; y++) for (let x = 0; x < gw; x++, i++) {
        const X = (x * 8 * k) | 0, Y = (y * 8 * k) | 0, u = at(n[0], X + o1, Y + o1), v = at(n[1], X - o2, Y + 70 - o2);
        FX[i] = (at(n[1], X + u * 130, Y + v * 130) - 0.47) * 0.62 * a * sh; FY[i] = (at(n[1], X + v * 130 + 90, Y + u * 130 + 40) - 0.47) * 0.62 * a * sh;
      }
      const cx = sw / 2, cy = sh / 2, edge = view.bare();
      for (let y = 0, i = 0; y < sh; y++) {
        const g = (y >> 3) * gw, ty = (y & 7) / 8, by = cy + (y - cy) * z;
        for (let x = 0; x < sw; x++, i++) {
          const j = g + (x >> 3), tx = (x & 7) / 8, p = FX[j] + (FX[j + 1] - FX[j]) * tx, q = FX[j + gw] + (FX[j + gw + 1] - FX[j + gw]) * tx, r = FY[j] + (FY[j + 1] - FY[j]) * tx, s = FY[j + gw] + (FY[j + gw + 1] - FY[j + gw]) * tx;
          let u = cx + (x - cx) * z - p - (q - p) * ty, v = by - r - (s - r) * ty;
          if (edge && (u < 0 || v < 0 || u >= sw || v >= sh)) { dst[i] = 0; continue; }
          u = u < 0 ? -u : u; u = u > sw - 1.01 ? 2 * (sw - 1.01) - u : u; v = v < 0 ? -v : v; v = v > sh - 1.01 ? 2 * (sh - 1.01) - v : v;        // the picture goes on as in a mirror
          u = u < 0 ? 0 : u; v = v < 0 ? 0 : v;
          // between four pixels, in quarters: two channels at a time
          const ui = u | 0, vi = v | 0, m = vi * sw + ui, fu = ((u - ui) * 4) | 0, fv = ((v - vi) * 4) | 0, w3 = fu * fv, w1 = fu * 4 - w3, w2 = fv * 4 - w3, w0 = 16 - fu * 4 - w2;
          const A = src[m], B = src[m + 1], C = src[m + sw], D = src[m + sw + 1], K = 0xff00ff;
          dst[i] = ((((A & K) * w0 + (B & K) * w1 + (C & K) * w2 + (D & K) * w3) >>> 4) & K) | (((((A >>> 8) & K) * w0 + ((B >>> 8) & K) * w1 + ((C >>> 8) & K) * w2 + ((D >>> 8) & K) * w3) << 4) & 0xff00ff00);
        }
      }
      out.getContext("2d").putImageData(img, 0, 0);
      ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = "medium"; ctx.drawImage(out, 0, 0, w, h);
      return a;
    }

    function stop() {
      if (on) { on = false; cv.style.visibility = "hidden"; cv.style.opacity = 1; view.pic.style.visibility = view.logo.style.visibility = ""; }
      if (w) { for (const c of [cv, page, small, out, ...rgb]) c.width = c.height = 1; w = 0; src = img = field = null; }         // its memory goes back
      ready = false; kind = ""; cellsOf = ""; cells = null;
    }
    return {
      stop,
      get canvas() { return cv; },
      draw(k, d, tint, beat = 1) {
        if (d >= LAST[k]) { stop(); return false; }
        if (k !== kind) { if (kind) stop(); prepare(k); }
        if (d < 0 || !ready) return false;
        ctx.clearRect(0, 0, w, h);
        let shown = 1;
        if (k === "prism") prism(d); else if (k === "glass") glass(d);
        // small and stretched, which a liquid does not show; it hands over while it sets
        else { melt(d); shown = 1 - smooth(clamp((d - LAST.melt * 0.62) / (LAST.melt * 0.38))); }
        const light = Math.exp(-d * 6) * 0.12;
        if (light > 0.01 && !view.bare()) { ctx.globalCompositeOperation = "lighter"; ctx.globalAlpha = light; ctx.fillStyle = tint; ctx.fillRect(0, 0, w, h); ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over"; }
        cv.style.opacity = shown.toFixed(3); cv.style.transform = beat > 1.001 ? `scale(${beat.toFixed(4)})` : "";      // it goes on with the beats
        const whole = shown > 0.995;
        if (!on || whole !== seen) { on = true; seen = whole; cv.style.visibility = "visible"; view.pic.style.visibility = view.logo.style.visibility = whole ? "hidden" : ""; }
        return whole;
      },
    };
  }

  root.DropFx = { NUM, LAST, LEAD, lead, ending, text, soft };
})(window);
