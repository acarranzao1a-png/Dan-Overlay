/* DanOverlay chart card (G key / "Generate chart"): one 1920x1080 image of the
 * selected map, for sharing and for presenting a map on stream or in a
 * tournament video.
 *
 * Look: the website and the Pulse skin.  Flat bands and 1px rules instead of
 * cards, the website's slant on chips and ticks, the per-dan gradients of
 * dans.js, Archivo for names and numbers, the white logo of the website.
 *
 * Layout (top half: two columns on one grid; bottom half: the density):
 *   header       logo                                        mode, rate, family
 *   hero row     art + title, artist, difficulty, mapper  |  emblem + DP + dan
 *   stats row    six map stats                            |  MSD + 7 skillsets
 *   ───────────── the dan's gradient, edge to edge ─────────────────────────
 *   note density across the full width (the main element)
 * osu!mania: the background as the art; star rating, OD.
 * Etterna: the song's banner over the pack's banner, the background as the
 * card behind them; rate, keys, the pack's name.
 *
 * Input: the payload of chart_export.generate_chart_from_state().  Images come
 * as data URLs so the canvas stays exportable inside the desktop window.
 * Output: PNG via pywebview.api.save_chart (unchanged).
 */
function renderExportChart(payload) {
  "use strict";
  const W = 1920, H = 1080;

  // ── fonts: Archivo + JetBrains Mono when reachable, system fallbacks else ──
  const F_WIDE = "Archivo, 'Arial Black', 'Segoe UI', 'Noto Sans', 'DejaVu Sans', sans-serif";
  const F_TEXT = "Archivo, 'Segoe UI', 'Noto Sans', 'DejaVu Sans', sans-serif";
  const F_MONO = "'JetBrains Mono', Consolas, 'DejaVu Sans Mono', monospace";
  const F_GREEK = "'Segoe UI', 'Noto Sans', 'DejaVu Sans', Arial, sans-serif";

  // The faces must be loaded before drawing (a canvas does not redraw when a
  // font arrives later): first the stylesheet, then each face actually used.
  function ensureFonts() {
    try {
      if (!document.fonts || !document.fonts.load) return Promise.resolve();
      let link = document.querySelector("link[data-chart-fonts]");
      const sheet = link && link.sheet ? Promise.resolve() : new Promise((resolve) => {
        if (!link) {
          link = document.createElement("link");
          link.rel = "stylesheet";
          link.dataset.chartFonts = "1";
          link.href = "https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,500..900&family=JetBrains+Mono:wght@500;600;700;800&display=swap";
          document.head.appendChild(link);
        }
        link.addEventListener("load", resolve, { once: true });
        link.addEventListener("error", resolve, { once: true });
      });
      const faces = () => Promise.all([
        "expanded 900 60px Archivo", "expanded 800 24px Archivo", "900 60px Archivo", "800 20px Archivo",
        "700 20px Archivo", "600 20px Archivo", "500 20px Archivo",
        "800 16px 'JetBrains Mono'", "700 16px 'JetBrains Mono'", "600 16px 'JetBrains Mono'",
      ].map((f) => document.fonts.load(f)));
      return Promise.race([sheet.then(faces), new Promise((r) => setTimeout(r, 4000))]).catch(() => {});
    } catch (_) {
      return Promise.resolve();
    }
  }

  function loadImg(src) {
    if (!src) return Promise.resolve(null);
    return new Promise((resolve) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => resolve(null);
      img.src = src;
    });
  }

  function fail(err) {
    console.error("[CHART]", err);
    try { window.pywebview?.api?.log_js_error?.("renderExportChart: " + (err && err.stack || err)); } catch (_) { }
    if (typeof showToast === "function") showToast("Chart error: " + (err && err.message || err), 4000);
    if (typeof setChartGenerating === "function") setChartGenerating(false);
  }

  Promise.all([
    ensureFonts(),
    loadImg(payload.bg_image),
    loadImg(payload.banner_image),
    loadImg(payload.dan_emblem),
    loadImg(payload.pack_banner),
  ]).then(([, bg, banner, emblem, packBanner]) => {
    try { draw(bg, banner, emblem, packBanner); } catch (e) { fail(e); }
  }).catch(fail);

  function draw(bgImg, bannerImg, emblemImg, packBannerImg) {
    const canvas = document.createElement("canvas");
    canvas.width = W;
    canvas.height = H;
    const ctx = canvas.getContext("2d");
    const wide = (on) => { if ("fontStretch" in ctx) ctx.fontStretch = on ? "expanded" : "normal"; };

    // ── data ───────────────────────────────────────────────────────────────
    const meta = payload.parsed_meta || {};
    const nps = payload.nps_data || [];
    if (!nps.length) throw new Error("no density data");
    const isEtterna = !!(payload.is_etterna || meta.format === "sm" || meta.format === "ssc");
    const title = String(meta.title || "").trim() || "Untitled";
    const artist = String(meta.artist || "").trim() || "Unknown artist";
    const version = String(meta.version || "").trim().replace(/^\[(.*)\]$/, "$1").trim();
    const creator = String(meta.creator || "").trim();
    const pack = String(payload.pack || meta.pack || "").trim();
    const realPack = pack && !/^(\.|test|unknown$)/i.test(pack) ? pack : "";
    const notes = meta.note_count || 0, lns = meta.ln_count || 0;
    const drain = meta.drain_time_s || 0;
    const lenS = meta.total_time_ms ? Math.round(meta.total_time_ms / 1000) : Math.round(drain);
    const bpm = Math.round(meta.bpm || 0);
    const od = Number(meta.od || 0);
    const sr = Number(meta.sr_official || 0);
    const danShort = String(payload.dan_short || "").trim();
    const danLabel = String(payload.dan_label || danShort).trim();
    const danSub = String(payload.dan_sublevel || "").trim();
    const dp = Number(payload.dp || 0);
    const family = String(payload.family || "").trim();
    const overall = Number(payload.overall_msd || 0);
    const ss = payload.skillsets || {};

    const fmtT = (s) => { s = Math.max(0, Math.floor(s || 0)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
    const fmtTT = (s) => { s = Math.max(0, Math.floor(s || 0)); return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`; };
    const fmtInt = (n) => Math.round(n || 0).toLocaleString("en-US");
    const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);

    // ── the dan's colours (website dans.js; dans 1-10: the overlay's palette) ──
    const GREEK = {
      alpha: { l: "α", a: "#ff8560", a2: "#5f50dc", base: "#130f1e", g: [["#7d54d6", 0], ["#e5484d", .42], ["#ff9a4d", .72], ["#ffd84d", 1]] },
      beta: { l: "β", a: "#ffd84f", a2: "#f07f2e", base: "#17120a", g: [["#ff9247", 0], ["#ffe851", 1]] },
      gamma: { l: "γ", a: "#57e6b7", a2: "#4a63ff", base: "#0a1416", g: [["#ff2d55", 0], ["#8a2be2", .26], ["#2b6bff", .48], ["#57e6b7", .76], ["#58c04f", 1]] },
      delta: { l: "δ", a: "#fea54b", a2: "#9a63b4", base: "#160f17", g: [["#fea54b", 0], ["#c77b5e", .45], ["#8a5aa6", 1]] },
      epsilon: { l: "ε", a: "#ff7aa5", a2: "#6fa3d8", base: "#190c16", g: [["#fdf0d8", 0], ["#e8346c", .34], ["#a33a94", .58], ["#8fc0e6", .82], ["#fdf5e4", 1]] },
      zeta: { l: "ζ", a: "#79dbf6", a2: "#fc937c", base: "#0b131b", g: [["#fc937c", 0], ["#c9a6cf", .48], ["#79dbf6", 1]] },
      eta: { l: "η", a: "#ff5a4c", a2: "#a3160f", base: "#190a0a", g: [["#ff7a64", 0], ["#c01c14", 1]] },
      theta: { l: "θ", a: "#f8434b", a2: "#7c0508", base: "#140506", g: [["#ff5a4f", 0], ["#a00a0d", 1]] },
      iota: { l: "ι", a: "#ff3d3d", a2: "#4d0606", base: "#0e0405", g: [["#ff3a30", 0], ["#8a0a0a", 1]] },
      kappa: { l: "κ", a: "#eef6f6", a2: "#8d9aa0", base: "#0d0e10", g: [["#ffffff", 0], ["#b9fbfd", .4], ["#9aa0a6", .7], ["#fcfdd7", 1]] },
    };
    const NUMERIC = {
      1: ["#76c7ff", "#e7f4ff"], 2: ["#71b4ff", "#c4ecff"], 3: ["#73a6ff", "#b4e0ff"], 4: ["#789bff", "#a8cdff"],
      5: ["#8b98ff", "#d3e0ff"], 6: ["#a692ff", "#eeddff"], 7: ["#c48fff", "#ffe2ef"], 8: ["#eba072", "#ffe0a3"],
      9: ["#ffaf63", "#ffebaa"], 10: ["#ffc76c", "#fff8c8"],
    };
    const BRAND = { l: "", a: "#ff6a3d", a2: "#19bdf0", base: "#050a18", g: [["#19bdf0", 0], ["#6a4ff0", .3], ["#ff2468", .58], ["#ff6a3d", .78], ["#ffbe78", 1]] };
    const hex = (h) => { const n = parseInt(h.slice(1, 7), 16); return [n >> 16, (n >> 8) & 255, n & 255]; };
    const rgba = (h, a) => { const [r, g, b] = hex(h); return `rgba(${r},${g},${b},${a})`; };
    const mixHex = (h1, h2, t) => { const a = hex(h1), b = hex(h2); return "#" + a.map((v, i) => Math.round(v + (b[i] - v) * t).toString(16).padStart(2, "0")).join(""); };

    const key = danLabel.toLowerCase();
    const numMatch = danLabel.match(/^(\d+)/);
    let look = BRAND, danName = "", danSym = "";
    if (GREEK[key]) {
      look = GREEK[key];
      danName = danLabel.toUpperCase();
      danSym = look.l;
    } else if (numMatch && NUMERIC[+numMatch[1]]) {
      const [c0, c1] = NUMERIC[+numMatch[1]];
      look = { a: c0, a2: mixHex(c0, "#2a2350", 0.45), base: mixHex("#070910", c0, 0.10), g: [[c0, 0], [c1, 1]] };
      danName = danLabel.toUpperCase();
      danSym = numMatch[1];
    } else if (danLabel) {
      danName = danLabel.toUpperCase();
      danSym = danLabel.slice(0, 3).toUpperCase();
    }
    const hasDan = !!danName;
    const gradAcross = (x0, y0, x1, y1, alpha = 1) => {
      const gr = ctx.createLinearGradient(x0, y0, x1, y1);
      for (const [c, o] of look.g) gr.addColorStop(o, alpha === 1 ? c : rgba(c, alpha));
      return gr;
    };

    // ── shapes and text ─────────────────────────────────────────────────────
    const SL = 0.36;                                   // the website's slant (ticks, chips)
    function slab(x, y, w, h) {                        // a slanted box
      const s = h * SL;
      ctx.beginPath();
      ctx.moveTo(x + s, y);
      ctx.lineTo(x + w, y);
      ctx.lineTo(x + w - s, y + h);
      ctx.lineTo(x, y + h);
      ctx.closePath();
    }
    function hair(x0, y0, x1, y1, a = 0.12) {         // 1px rule, horizontal or vertical
      ctx.fillStyle = `rgba(255,255,255,${a})`;
      if (y0 === y1) ctx.fillRect(Math.round(x0), Math.round(y0), Math.round(x1 - x0), 1);
      else ctx.fillRect(Math.round(x0), Math.round(y0), 1, Math.round(y1 - y0));
    }
    function font(weight, size, fam, stretch = false) {
      ctx.font = `${weight} ${size}px ${fam}`;
      wide(stretch);
    }
    function fit(text, maxW) {
      let s = String(text);
      if (ctx.measureText(s).width <= maxW) return s;
      while (s.length > 1 && ctx.measureText(s + "…").width > maxW) s = s.slice(0, -1);
      return s.trimEnd() + "…";
    }
    function wrap(text, maxW, maxLines) {
      const words = String(text).split(/\s+/);
      const lines = [];
      let cur = "";
      for (let i = 0; i < words.length; i++) {
        const t = cur ? cur + " " + words[i] : words[i];
        if (ctx.measureText(t).width <= maxW) { cur = t; continue; }
        if (cur) lines.push(cur);
        cur = words[i];
        if (lines.length === maxLines - 1) {
          cur = words.slice(i).join(" ");
          break;
        }
      }
      if (cur) lines.push(cur);
      if (lines.length > maxLines) lines.length = maxLines;
      lines[lines.length - 1] = fit(lines[lines.length - 1], maxW);
      return lines;
    }
    const MUTED = "rgba(246,247,251,0.50)";
    function label(text, x, y, align = "left", col = MUTED, size = 14) {
      font(700, size, F_MONO);
      ctx.textAlign = align;
      ctx.fillStyle = col;
      if ("letterSpacing" in ctx) ctx.letterSpacing = "2px";
      // letter-spacing adds a trailing gap: shift right-aligned labels back
      ctx.fillText(text, align === "right" && "letterSpacing" in ctx ? x + 2 : x, y);
      if ("letterSpacing" in ctx) ctx.letterSpacing = "0px";
      ctx.textAlign = "left";
    }
    function ticks(x, y, count, on, w = 30, h = 14, gap = 8) {
      for (let i = 0; i < count; i++) {
        ctx.save();
        ctx.translate(x + i * (w + gap), y);
        ctx.transform(1, 0, -SL, 1, 0, 0);
        ctx.fillStyle = i < on ? look.a : "rgba(255,255,255,0.14)";
        ctx.fillRect(0, 0, w, h);
        ctx.restore();
      }
    }
    // a slanted chip (header); returns its width
    function tag(x, y, text, opts = {}) {
      const size = opts.size || 15, h = opts.h || 34, s = h * SL;
      font(700, size, F_MONO);
      if ("letterSpacing" in ctx) ctx.letterSpacing = "1px";
      const w = Math.ceil(ctx.measureText(text).width + 30 + s);
      const x0 = opts.right ? x - w : x;
      slab(x0, y, w, h);
      if (opts.fill) { ctx.fillStyle = opts.fill === "grad" ? gradAcross(x0, 0, x0 + w, 0) : opts.fill; ctx.fill(); }
      if (opts.stroke) { ctx.lineWidth = 1.5; ctx.strokeStyle = opts.stroke; ctx.stroke(); }
      ctx.fillStyle = opts.ink || "#eef1f6";
      ctx.textAlign = "center";
      ctx.fillText(text, x0 + w / 2 + 1, y + h / 2 + size * 0.36);
      if ("letterSpacing" in ctx) ctx.letterSpacing = "0px";
      ctx.textAlign = "left";
      return w;
    }
    const cover = (img, x, y, w, h) => {
      const iw = img.naturalWidth, ih = img.naturalHeight, sc = Math.max(w / iw, h / ih);
      ctx.drawImage(img, x + (w - iw * sc) / 2, y + (h - ih * sc) / 2, iw * sc, ih * sc);
    };
    // an image in a sharp frame with a soft drop shadow
    function framed(x, y, w, h, paint) {
      ctx.save();
      ctx.shadowColor = "rgba(0,0,0,0.55)";
      ctx.shadowBlur = 26;
      ctx.shadowOffsetY = 10;
      ctx.fillStyle = "#05060a";
      ctx.fillRect(x, y, w, h);
      ctx.restore();
      ctx.save();
      ctx.beginPath();
      ctx.rect(x, y, w, h);
      ctx.clip();
      paint();
      ctx.restore();
      ctx.lineWidth = 1;
      ctx.strokeStyle = "rgba(255,255,255,0.24)";
      ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
    }

    // ── grid ────────────────────────────────────────────────────────────────
    // Top band: map | dan on one row, map stats | MSD on the next, the same
    // rule under both.  Bottom half: the note density across the full width.
    const M = 72, CX1 = W - M;
    const RW = 600, RX = CX1 - RW;                    // right column: dan, MSD
    const LX = M, LW = RX - 64 - LX;                  // left column: map, stats
    const COL = LX + LW + 32;                         // the rule between them
    const TOP = 116, HERO_H = 232;                    // hero row
    const RULE = TOP + HERO_H + 22;                   // rule under the hero row
    const STAT_Y = RULE + 14, STAT_H = 100;           // stats / MSD row
    const BAND = STAT_Y + STAT_H + 26;                // end of the top band
    const G_Y = BAND + 30;                            // density section

    // ── 1. backdrop: the map's art, then the dan's colours ───────────────────
    ctx.fillStyle = look.base;
    ctx.fillRect(0, 0, W, H);
    const hasBg = !!(bgImg && bgImg.naturalWidth);
    const [br, bgc, bb] = hex(look.base);
    const baseA = (a) => `rgba(${br},${bgc},${bb},${a})`;
    if (hasBg) {
      const iw = bgImg.naturalWidth, ih = bgImg.naturalHeight;
      // the whole card: blurred and dim
      let sc = Math.max((W + 120) / iw, (H + 120) / ih);
      ctx.save();
      if ("filter" in ctx) ctx.filter = "blur(30px) saturate(1.1)";
      ctx.globalAlpha = 0.42;
      ctx.drawImage(bgImg, (W - iw * sc) / 2, (H - ih * sc) / 2, iw * sc, ih * sc);
      ctx.restore();
      // the top band: the art itself, barely softened
      sc = Math.max(W / iw, (BAND + 40) / ih);
      ctx.save();
      ctx.beginPath();
      ctx.rect(0, 0, W, BAND);
      ctx.clip();
      if ("filter" in ctx) ctx.filter = "blur(3px)";
      ctx.drawImage(bgImg, (W - iw * sc) / 2, (BAND - ih * sc) * 0.42, iw * sc, ih * sc);
      ctx.restore();
    }
    // the top band: darkened for the text, the art showing through
    let sh = ctx.createLinearGradient(0, 0, W, 0);
    sh.addColorStop(0, baseA(0.90));
    sh.addColorStop(0.34, baseA(0.74));
    sh.addColorStop(0.62, baseA(0.70));
    sh.addColorStop(1, baseA(0.88));
    ctx.fillStyle = sh;
    ctx.fillRect(0, 0, W, BAND);
    sh = ctx.createLinearGradient(0, 0, 0, BAND);
    sh.addColorStop(0, "rgba(0,0,0,0.30)");
    sh.addColorStop(0.3, "rgba(0,0,0,0)");
    sh.addColorStop(1, "rgba(0,0,0,0.25)");
    ctx.fillStyle = sh;
    ctx.fillRect(0, 0, W, BAND);
    // the bottom half: the stage for the density
    sh = ctx.createLinearGradient(0, BAND, 0, H);
    sh.addColorStop(0, baseA(0.82));
    sh.addColorStop(1, baseA(0.94));
    ctx.fillStyle = sh;
    ctx.fillRect(0, BAND, W, H - BAND);
    const glowA = ctx.createRadialGradient(RX + 100, TOP + HERO_H / 2, 0, RX + 100, TOP + HERO_H / 2, 560);
    glowA.addColorStop(0, rgba(look.a, 0.24));
    glowA.addColorStop(1, rgba(look.a, 0));
    ctx.fillStyle = glowA;
    ctx.fillRect(0, 0, W, BAND);
    const glowB = ctx.createRadialGradient(W / 2, H + 120, 0, W / 2, H + 120, 900);
    glowB.addColorStop(0, rgba(look.a2, 0.16));
    glowB.addColorStop(1, rgba(look.a2, 0));
    ctx.fillStyle = glowB;
    ctx.fillRect(0, BAND, W, H - BAND);
    // the seam: the dan's gradient, edge to edge
    ctx.fillStyle = gradAcross(0, 0, W, 0);
    ctx.fillRect(0, BAND - 1, W, 3);

    // ── 2. header: the logo (white, as on the website) and the mode ──────────
    const LOGO = new Path2D("M54 88Q54 54 88 54H180L144 90H100Q90 90 90 100V144L54 180Z" +
      "M202 168Q202 202 168 202H76L112 166H156Q166 166 166 156V112L202 76Z" +
      "M123 105.8Q128 100.8 133 105.8L150.2 123Q155.2 128 150.2 133L133 150.2Q128 155.2 123 150.2L105.8 133Q100.8 128 105.8 123Z");
    const HDR = 44;
    ctx.save();
    ctx.translate(M, HDR);
    ctx.scale(34 / 156, 34 / 156);
    ctx.translate(-50, -50);
    ctx.fillStyle = "#ffffff";
    ctx.fill(LOGO);
    ctx.restore();
    font(800, 25, F_WIDE, true);
    ctx.textAlign = "left";
    ctx.fillStyle = "#ffffff";
    if ("letterSpacing" in ctx) ctx.letterSpacing = "-0.5px";
    ctx.fillText("DanOverlay", M + 48, HDR + 26);
    if ("letterSpacing" in ctx) ctx.letterSpacing = "0px";
    wide(false);

    const rate = Number(payload.mod_speed || meta.mod_speed || 1);
    const rateLbl = String(payload.rate_label || "").trim();
    const chips = [{ t: isEtterna ? "ETTERNA · 4K" : "OSU!MANIA · 4K", stroke: "rgba(255,255,255,0.34)", fill: "rgba(0,0,0,0.28)" }];
    const hot = { fill: rgba(look.a, 0.20), stroke: rgba(look.a, 0.85) };
    if (isEtterna) {
      if (Math.abs(rate - 1) > 0.004) chips.push({ t: `${rate.toFixed(2)}x`, ...hot });
    } else {
      if (rateLbl) chips.push({ t: rateLbl.toUpperCase(), ...hot });
      for (const m of (payload.mods || [])) {
        const u = String(m).toUpperCase();
        if (u && u !== rateLbl.toUpperCase() && u !== "NM") chips.push({ t: u, ...hot });
      }
    }
    if (family) chips.push({ t: family.toUpperCase(), fill: "grad", ink: "#0b0c12" });
    let hx = CX1;
    for (const c of chips.slice().reverse()) hx -= tag(hx, HDR, c.t, { ...c, right: true }) - 34 * SL + 8;

    // ── 3. hero, left: the map ───────────────────────────────────────────────
    // osu!: the background.  Etterna: the song's banner over the pack's banner
    // (the background is the card itself).
    const okImg = (im) => !!(im && im.naturalWidth);
    const banners = isEtterna ? [bannerImg, packBannerImg].filter(okImg) : [];
    let mediaW = Math.round(HERO_H * 16 / 9);
    if (banners.length) {
      const BG = 14;
      const inv = banners.reduce((s, im) => s + im.naturalHeight / im.naturalWidth, 0);
      mediaW = Math.round(Math.min(470, (HERO_H - BG * (banners.length - 1)) / inv));
      const hs = banners.map((im) => Math.round(mediaW * im.naturalHeight / im.naturalWidth));
      let y = TOP + (HERO_H - hs.reduce((a, b) => a + b, 0) - BG * (banners.length - 1)) / 2;
      banners.forEach((im, i) => {
        const h = hs[i];
        framed(LX, y, mediaW, h, () => ctx.drawImage(im, LX, y, mediaW, h));
        if (im === packBannerImg) {
          const ph = 24;
          slab(LX - 1, y + h - ph, 92, ph);
          ctx.fillStyle = "rgba(6,7,12,0.88)";
          ctx.fill();
          label("PACK", LX + 14, y + h - 7, "left", look.a, 12);
        }
        y += h + BG;
      });
    } else if (hasBg) {
      framed(LX, TOP, mediaW, HERO_H, () => cover(bgImg, LX, TOP, mediaW, HERO_H));
    } else {
      framed(LX, TOP, mediaW, HERO_H, () => {
        ctx.fillStyle = gradAcross(LX, TOP, LX + mediaW, TOP + HERO_H, 0.30);
        ctx.fillRect(LX, TOP, mediaW, HERO_H);
        const ls = HERO_H * 0.42;
        ctx.translate(LX + (mediaW - ls) / 2, TOP + (HERO_H - ls) / 2);
        ctx.scale(ls / 156, ls / 156);
        ctx.translate(-50, -50);
        ctx.fillStyle = "rgba(255,255,255,0.22)";
        ctx.fill(LOGO);
      });
    }

    const TX = LX + mediaW + 44, TW = LX + LW - TX;
    let tSize = 58, tLines;
    for (;;) {
      font(900, tSize, F_WIDE);
      tLines = wrap(title, TW, 2);
      if (tSize <= 38) break;
      if (tLines.length === 1) break;
      if (tLines.every((l) => !l.endsWith("…")) && tSize <= 52) break;
      tSize -= 2;
    }
    const lineH = Math.round(tSize * 1.06);
    const blockH = 14 + 16 + lineH * tLines.length + 12 + 28 + 24 + 38;
    let ty = TOP + (HERO_H - blockH) / 2 + 14;
    label(isEtterna ? (realPack ? realPack.toUpperCase() : "SIMFILE") : "BEATMAP", TX, ty, "left", look.a);
    ty += 16;
    font(900, tSize, F_WIDE);
    ctx.textAlign = "left";
    ctx.fillStyle = "#ffffff";
    ctx.shadowColor = "rgba(0,0,0,0.55)";
    ctx.shadowBlur = 16;
    ctx.shadowOffsetY = 3;
    for (const l of tLines) { ty += lineH; ctx.fillText(l, TX - 2, ty - Math.round(tSize * 0.2)); }
    ty += 12;
    font(600, 26, F_TEXT);
    ctx.fillStyle = "rgba(246,247,251,0.80)";
    ctx.fillText(fit(artist, TW), TX, ty + 22);
    ctx.shadowBlur = 0; ctx.shadowOffsetY = 0;
    ty += 28 + 24;
    // difficulty (a slanted chip in the dan's gradient) + mapper / charter
    font(800, 20, F_TEXT);
    const diffTxt = fit(version || "—", Math.min(TW * 0.6, 420));
    const dH = 38, dW = Math.ceil(ctx.measureText(diffTxt).width + 34 + dH * SL);
    slab(TX, ty, dW, dH);
    ctx.fillStyle = "rgba(6,8,15,0.80)";
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = gradAcross(TX, 0, TX + dW, 0);
    ctx.stroke();
    ctx.fillStyle = "#ffffff";
    ctx.textAlign = "center";
    ctx.fillText(diffTxt, TX + dW / 2, ty + 26);
    ctx.textAlign = "left";
    if (creator) {
      const lead = isEtterna ? "charted by " : "mapped by ";
      font(500, 19, F_TEXT);
      let x = TX + dW + 20;
      ctx.fillStyle = "rgba(246,247,251,0.55)";
      ctx.fillText(lead, x, ty + 26);
      x += ctx.measureText(lead).width;
      font(700, 19, F_TEXT);
      ctx.fillStyle = "#f6f7fb";
      ctx.fillText(fit(creator, LX + LW - x), x, ty + 26);
    }

    // ── 4. hero, right: the dan (website hero) ───────────────────────────────
    const EMB = 196;
    const ex = RX, ey = TOP + (HERO_H - EMB) / 2;
    const halo = ctx.createRadialGradient(ex + EMB / 2, ey + EMB / 2, 0, ex + EMB / 2, ey + EMB / 2, EMB * 0.8);
    halo.addColorStop(0, rgba(look.a, 0.38));
    halo.addColorStop(0.6, rgba(look.a2, 0.10));
    halo.addColorStop(1, rgba(look.a2, 0));
    ctx.fillStyle = halo;
    ctx.fillRect(ex - EMB * 0.4, ey - EMB * 0.4, EMB * 1.8, EMB * 1.8);
    if (emblemImg) {
      ctx.save();
      ctx.shadowColor = "rgba(0,0,0,0.55)";
      ctx.shadowBlur = 24;
      ctx.shadowOffsetY = 8;
      ctx.drawImage(emblemImg, ex, ey, EMB, EMB);
      ctx.restore();
    } else if (hasDan) {
      const big = danSym.length <= 1 ? 160 : danSym.length === 2 ? 124 : 86;
      font(900, big, /[\u0370-\u03ff]/.test(danSym) ? F_GREEK : F_WIDE);
      ctx.textAlign = "center";
      ctx.lineJoin = "round";
      ctx.lineWidth = big * 0.16;
      ctx.strokeStyle = "#000";
      ctx.strokeText(danSym, ex + EMB / 2, ey + EMB / 2 + big * 0.36);
      ctx.fillStyle = gradAcross(ex, ey, ex + EMB, ey + EMB);
      ctx.fillText(danSym, ex + EMB / 2, ey + EMB / 2 + big * 0.36);
      ctx.textAlign = "left";
    } else {
      ctx.save();
      ctx.translate(ex + 38, ey + 38);
      ctx.scale((EMB - 76) / 156, (EMB - 76) / 156);
      ctx.translate(-50, -50);
      ctx.fillStyle = "rgba(255,255,255,0.85)";
      ctx.fill(LOGO);
      ctx.restore();
    }

    const dx = ex + EMB + 34, dW2 = CX1 - dx;
    if (hasDan && dp > 0) {
      label("ESTIMATED DAN", dx, TOP + 30);
      const [ip, dec] = (dp - Number(payload.dp_less || 0)).toFixed(2).split(".");
      font(900, 100, F_WIDE, true);
      ctx.fillStyle = "#ffffff";
      ctx.shadowColor = "rgba(0,0,0,0.45)";
      ctx.shadowOffsetY = 5;
      const ipW = ctx.measureText(ip).width;
      ctx.fillText(ip, dx - 5, TOP + 124);
      font(900, 52, F_WIDE, true);
      ctx.fillStyle = look.a;
      ctx.fillText("." + dec, dx - 5 + ipW + 2, TOP + 124);
      ctx.shadowOffsetY = 0;
      let nSize = 44;
      font(900, nSize, F_WIDE, true);
      while (nSize > 26 && ctx.measureText(danName).width > dW2) { nSize -= 2; font(900, nSize, F_WIDE, true); }
      ctx.fillStyle = gradAcross(dx, 0, dx + Math.min(dW2, ctx.measureText(danName).width), 0);
      ctx.fillText(danName, dx - 2, TOP + 176);
      wide(false);
      const subIdx = ["low", "mid-low", "mid", "mid-high", "high"].indexOf(danSub.toLowerCase());
      ticks(dx + 5, TOP + 198, 5, subIdx >= 0 ? subIdx + 1 : 0, 28, 13, 7);
      label(danSub.toUpperCase(), dx + 5 + 5 * 35 + 12, TOP + 210, "left", "rgba(246,247,251,0.78)", 13);
    } else {
      label(isEtterna ? "OVERALL MSD" : "MSD · MINACALC", dx, TOP + 60);
      font(900, 96, F_WIDE, true);
      ctx.fillStyle = look.a;
      ctx.fillText(overall > 0 ? overall.toFixed(2) : "--", dx - 5, TOP + 158);
      wide(false);
    }

    // ── 5. rules: under the hero row, between the columns ────────────────────
    hair(LX, RULE, CX1, RULE, 0.16);
    hair(COL, TOP, COL, STAT_Y + STAT_H, 0.12);

    // ── 6. stats row, left: six equal cells ──────────────────────────────────
    const lnPct = notes > 0 ? (lns / notes) * 100 : 0;
    const hp = Number(meta.hp || 0);
    const cells = isEtterna ? [
      { l: "RATE", v: `${rate.toFixed(2)}x` },
      { l: "BPM", v: bpm > 0 ? String(bpm) : "--" },
      { l: "KEYS", v: "4K" },
      { l: "LENGTH", v: fmtT(lenS) },
      { l: "NOTES", v: fmtInt(notes) },
      { l: "LONG NOTES", v: fmtInt(lns), s: lns ? `${lnPct.toFixed(1)}%` : "" },
    ] : [
      { l: "STAR RATING", v: sr > 0 ? sr.toFixed(2) : "--", star: sr > 0 },
      { l: "OD", v: od ? od.toFixed(1) : "--", s: hp ? `HP ${hp.toFixed(1)}` : "" },
      { l: "BPM", v: bpm > 0 ? String(bpm) : "--" },
      { l: "LENGTH", v: fmtT(lenS) },
      { l: "NOTES", v: fmtInt(notes) },
      { l: "LONG NOTES", v: fmtInt(lns), s: lns ? `${lnPct.toFixed(1)}%` : "" },
    ];
    const cw = LW / cells.length;
    cells.forEach((c, i) => {
      const x0 = LX + i * cw, x = x0 + (i ? 26 : 0);
      if (i) hair(x0, STAT_Y + 8, x0, STAT_Y + STAT_H - 8, 0.12);
      label(c.l, x, STAT_Y + 24);
      const room = x0 + cw - 14 - x;
      let vs = 40;
      font(900, vs, F_WIDE, true);
      while (vs > 26 && ctx.measureText(c.v).width + (c.star ? 30 : 0) > room) { vs -= 2; font(900, vs, F_WIDE, true); }
      ctx.fillStyle = "#ffffff";
      ctx.fillText(c.v, x - 2, STAT_Y + 84);
      const vW = ctx.measureText(c.v).width;
      wide(false);
      if (c.star) {
        font(900, Math.round(vs * 0.75), F_TEXT);
        ctx.fillStyle = look.a;
        ctx.fillText("★", x + vW + 4, STAT_Y + 82);
      }
      if (c.s) {
        font(600, 15, F_MONO);
        if (vW + 12 + ctx.measureText(c.s).width <= room) {
          ctx.fillStyle = "rgba(246,247,251,0.46)";
          ctx.fillText(c.s, x + vW + 12, STAT_Y + 83);
        }
      }
    });

    // ── 7. MSD row, right: the overall, then the seven skillsets as bars ─────
    const SK = [["stream", "STREAM"], ["jumpstream", "JS"], ["handstream", "HS"], ["stamina", "STAMINA"],
      ["jackspeed", "JACK"], ["chordjack", "CJ"], ["technical", "TECH"]];
    let topK = "", topV = 0, maxV = overall > 0 ? overall : 10;
    for (const [k2] of SK) { const v = Number(ss[k2] || 0); if (v > topV) { topV = v; topK = k2; } if (v > maxV) maxV = v; }
    const scaleMax = Math.max(10, Math.ceil(maxV / 5) * 5);
    label(isEtterna ? "OVERALL MSD" : "MSD", RX, STAT_Y + 24);
    font(900, 40, F_WIDE, true);
    ctx.fillStyle = look.a;
    ctx.fillText(overall > 0 ? overall.toFixed(2) : "--", RX - 2, STAT_Y + 84);
    wide(false);
    const EQX = RX + 196, EQW = CX1 - EQX, colW = EQW / SK.length;
    hair(EQX - 22, STAT_Y + 8, EQX - 22, STAT_Y + STAT_H - 8, 0.12);
    const eqTop = STAT_Y + 26, eqBot = STAT_Y + 78, eqH = eqBot - eqTop;
    hair(EQX - 4, eqBot, CX1, eqBot, 0.18);
    SK.forEach(([k2, name], i) => {
      const v = Number(ss[k2] || 0);
      const cx = EQX + colW * i + colW / 2;
      const isTop = k2 === topK && v > 0;
      font(isTop ? 800 : 700, 14, F_MONO);
      ctx.textAlign = "center";
      ctx.fillStyle = isTop ? look.a : "rgba(246,247,251,0.86)";
      ctx.fillText(v > 0 ? v.toFixed(2) : "--", cx, STAT_Y + 14);
      const bw = Math.round(Math.min(22, colW * 0.36));
      const bh = Math.round(clamp(v / scaleMax, 0, 1) * eqH);
      if (bh > 0) {
        if (isTop) {
          const gr = ctx.createLinearGradient(0, eqBot, 0, eqBot - bh);
          gr.addColorStop(0, look.a2);
          gr.addColorStop(1, look.a);
          ctx.fillStyle = gr;
        } else {
          ctx.fillStyle = "rgba(246,247,251,0.30)";
        }
        ctx.fillRect(Math.round(cx - bw / 2), eqBot - bh, bw, bh);
      }
      label(name, cx, STAT_Y + 98, "center", isTop ? look.a : "rgba(246,247,251,0.46)", 11);
    });

    // ── 8. note density: the bottom half, full width ─────────────────────────
    font(800, 24, F_WIDE, true);
    ctx.textAlign = "left";
    ctx.fillStyle = "#ffffff";
    ctx.fillText("NOTE DENSITY", LX, G_Y + 26);
    const ndW = ctx.measureText("NOTE DENSITY").width;
    wide(false);
    font(500, 18, F_TEXT);
    ctx.fillStyle = "rgba(246,247,251,0.48)";
    ctx.fillText("notes per second", LX + ndW + 16, G_Y + 25);

    // profile (per-pixel maxima, light smoothing)
    const cX = LX + 46, cW = Math.round(CX1 - 82 - cX);
    const cY = G_Y + 74, bot = H - 92, cH = bot - cY;
    const tS = nps[0][0], tE = nps[nps.length - 1][0], span = Math.max(1, tE - tS), spanS = span / 1000;
    const prof = new Float64Array(cW), seen = new Uint8Array(cW);
    let pk = 0, sum = 0, sum2 = 0;
    for (const [t, v] of nps) {
      const x = clamp(Math.round(((t - tS) / span) * (cW - 1)), 0, cW - 1);
      if (!seen[x] || v > prof[x]) { prof[x] = v; seen[x] = 1; }
      if (v > pk) pk = v;
      sum += v; sum2 += v * v;
    }
    let last = 0;
    for (let i = 0; i < cW; i++) { if (seen[i]) last = prof[i]; else prof[i] = last; }
    const rad = Math.max(3, Math.floor(cW / 260));
    const pre = new Float64Array(cW + 1);
    for (let i = 0; i < cW; i++) pre[i + 1] = pre[i] + prof[i];
    const sp = new Float64Array(cW);
    let spMax = 0, spMaxI = 0;
    for (let i = 0; i < cW; i++) {
      const lo = Math.max(0, i - rad), hi = Math.min(cW, i + rad + 1);
      sp[i] = (pre[hi] - pre[lo]) / (hi - lo);
      if (sp[i] > spMax) { spMax = sp[i]; spMaxI = i; }
    }
    const k = spMax > 0 ? pk / spMax : 1;
    for (let i = 0; i < cW; i++) sp[i] *= k;
    const avg = nps.length ? sum / nps.length : 0;
    let dom = Number(payload.dominant_nps || 0);
    if (!(dom > 0)) dom = sum > 0 ? sum2 / sum : 0;
    let hard = 0;
    for (let i = 0; i < cW; i++) if (sp[i] >= dom && sp[i] >= 5) hard++;
    const hardS = (hard / cW) * spanS, hardPct = Math.round((hard / cW) * 100);
    const yStep = pk * 1.1 > 30 ? 10 : 5;
    const maxY = Math.max(10, Math.ceil((pk * 1.1) / yStep) * yStep);
    const yOf = (v) => bot - (v / maxY) * cH;

    // KPIs on the title line, right-aligned: label, value, detail
    function kpi(rightX, lbl, val, extra, col) {
      font(600, 15, F_MONO);
      const xw = extra ? ctx.measureText(extra).width : 0;
      font(900, 26, F_WIDE, true);
      const vw = ctx.measureText(val).width;
      wide(false);
      font(700, 14, F_MONO);
      if ("letterSpacing" in ctx) ctx.letterSpacing = "2px";
      const lw = ctx.measureText(lbl).width;
      if ("letterSpacing" in ctx) ctx.letterSpacing = "0px";
      const x = rightX - (lw + 12 + vw + (extra ? 12 + xw : 0));
      label(lbl, x, G_Y + 24);
      font(900, 26, F_WIDE, true);
      ctx.fillStyle = col;
      ctx.fillText(val, x + lw + 12, G_Y + 27);
      wide(false);
      if (extra) {
        font(600, 15, F_MONO);
        ctx.fillStyle = "rgba(246,247,251,0.50)";
        ctx.fillText(extra, x + lw + 12 + vw + 12, G_Y + 25);
      }
      return x - 26;
    }
    let kx = CX1;
    const pkAtS = (spMaxI / Math.max(1, cW - 1)) * spanS;
    kx = kpi(kx, "PEAK", pk.toFixed(1), `@ ${fmtTT(pkAtS)}`, "#ff5a6e");
    hair(kx + 12, G_Y + 4, kx + 12, G_Y + 32, 0.16);
    kx = kpi(kx - 12, "SUSTAINED", dom.toFixed(1), hardS > 0 ? `${fmtTT(hardS)} · ${hardPct}%` : "", look.a);
    hair(kx + 12, G_Y + 4, kx + 12, G_Y + 32, 0.16);
    kpi(kx - 12, "AVG", avg.toFixed(1), "", "#ffffff");

    // grid + axes
    for (let v = 0; v <= maxY; v += yStep) {
      const y = Math.round(yOf(v));
      hair(cX, y, cX + cW, y, v === 0 ? 0.24 : 0.06);
      font(600, 14, F_MONO);
      ctx.textAlign = "right";
      ctx.fillStyle = "rgba(246,247,251,0.42)";
      ctx.fillText(String(v), cX - 14, y + 5);
    }
    const tStep = spanS > 600 ? 120 : spanS > 300 ? 60 : spanS > 120 ? 30 : spanS > 60 ? 15 : 10;
    for (let s = 0; s <= spanS; s += tStep) {
      const x = cX + (s / spanS) * cW;
      if (s && cX + cW - x < 70) continue;
      if (s) hair(x, cY, x, bot, 0.04);
      font(600, 14, F_MONO);
      ctx.textAlign = s ? "center" : "left";
      ctx.fillStyle = "rgba(246,247,251,0.45)";
      ctx.fillText(fmtTT(s), x, bot + 30);
    }
    font(700, 14, F_MONO);
    ctx.textAlign = "right";
    ctx.fillStyle = "#ffffff";
    ctx.fillText(fmtTT(spanS), cX + cW, bot + 30);
    ctx.textAlign = "left";

    // the curve, coloured by density along the time axis (heat scale) on an
    // offscreen layer, faded towards the base
    const HEAT = [[0, [24, 92, 122]], [4, [16, 152, 173]], [8, [0, 210, 190]], [12, [64, 212, 110]], [16, [168, 224, 48]],
      [20, [245, 196, 28]], [24, [250, 140, 22]], [30, [245, 78, 32]], [38, [235, 28, 62]], [48, [255, 85, 115]], [60, [255, 230, 215]]];
    const heat = (v) => {
      v = Math.max(0, v);
      for (let i = 0; i < HEAT.length - 1; i++) {
        if (v <= HEAT[i + 1][0]) {
          const t = (v - HEAT[i][0]) / (HEAT[i + 1][0] - HEAT[i][0]);
          return HEAT[i][1].map((c, j) => Math.round(c + (HEAT[i + 1][1][j] - c) * t));
        }
      }
      return HEAT[HEAT.length - 1][1];
    };
    const along = (c, alpha) => {
      const gr = c.createLinearGradient(cX, 0, cX + cW, 0);
      const n = Math.min(200, cW);
      for (let j = 0; j <= n; j++) {
        const i = Math.min(cW - 1, Math.round((j / n) * (cW - 1)));
        const [r, g, b] = heat(sp[i]);
        gr.addColorStop(j / n, `rgba(${r},${g},${b},${alpha})`);
      }
      return gr;
    };
    const layer = document.createElement("canvas");
    layer.width = W; layer.height = H;
    const lc = layer.getContext("2d");
    lc.beginPath();
    lc.moveTo(cX, bot);
    for (let i = 0; i < cW; i++) lc.lineTo(cX + i, yOf(sp[i]));
    lc.lineTo(cX + cW - 1, bot);
    lc.closePath();
    lc.fillStyle = along(lc, 0.66);
    lc.fill();
    lc.globalCompositeOperation = "destination-in";
    const fade = lc.createLinearGradient(0, cY, 0, bot);
    fade.addColorStop(0, "rgba(0,0,0,1)");
    fade.addColorStop(0.7, "rgba(0,0,0,0.36)");
    fade.addColorStop(1, "rgba(0,0,0,0.06)");
    lc.fillStyle = fade;
    lc.fillRect(cX, cY - 10, cW, cH + 12);
    ctx.drawImage(layer, 0, 0);
    layer.width = 0; layer.height = 0;

    ctx.save();
    ctx.beginPath();
    for (let i = 0; i < cW; i++) { const y = yOf(sp[i]); if (i) ctx.lineTo(cX + i, y); else ctx.moveTo(cX, y); }
    ctx.lineJoin = "round";
    ctx.lineWidth = 3;
    ctx.strokeStyle = along(ctx, 1);
    ctx.shadowColor = rgba(look.a, 0.5);
    ctx.shadowBlur = 12;
    ctx.stroke();
    ctx.restore();

    // sustained level
    if (dom > 0.1) {
      const y = Math.round(yOf(dom)) + 0.5;
      ctx.save();
      ctx.setLineDash([8, 7]);
      ctx.strokeStyle = rgba(look.a, 0.85);
      ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(cX, y); ctx.lineTo(cX + cW, y); ctx.stroke();
      ctx.restore();
      font(800, 15, F_MONO);
      const tx = dom.toFixed(1), th = 28, tw = ctx.measureText(tx).width + 22 + th * SL;
      slab(cX + cW + 12, y - th / 2, tw, th);
      ctx.fillStyle = look.a;
      ctx.fill();
      ctx.fillStyle = "#0a0b10";
      ctx.textAlign = "center";
      ctx.fillText(tx, cX + cW + 12 + tw / 2, y + 5);
      ctx.textAlign = "left";
    }
    // peak
    if (pk > 0) {
      const px = cX + spMaxI, py = yOf(sp[spMaxI]);
      ctx.save();
      ctx.setLineDash([4, 5]);
      ctx.strokeStyle = "rgba(255,90,110,0.45)";
      ctx.beginPath(); ctx.moveTo(px + 0.5, py + 8); ctx.lineTo(px + 0.5, bot); ctx.stroke();
      ctx.restore();
      ctx.save();
      ctx.translate(px, py);
      ctx.rotate(Math.PI / 4);
      ctx.fillStyle = "#ff5a6e";
      ctx.fillRect(-6, -6, 12, 12);
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = 2;
      ctx.strokeRect(-6, -6, 12, 12);
      ctx.restore();
      font(800, 16, F_MONO);
      const pt = pk.toFixed(1), th = 28, ptw = ctx.measureText(pt).width + 22 + th * SL;
      const tx = clamp(px - ptw / 2, cX, cX + cW - ptw), ty2 = Math.max(cY - 8, py - 44);
      slab(tx, ty2, ptw, th);
      ctx.fillStyle = "rgba(6,8,15,0.92)";
      ctx.fill();
      ctx.strokeStyle = "#ff5a6e";
      ctx.lineWidth = 1.5;
      ctx.stroke();
      ctx.fillStyle = "#ffffff";
      ctx.textAlign = "center";
      ctx.fillText(pt, tx + ptw / 2, ty2 + 19);
      ctx.textAlign = "left";
    }

    // ── 9. footer ────────────────────────────────────────────────────────────
    label("DAN-OVERLAY.PAGES.DEV", LX, H - 26, "left", "rgba(246,247,251,0.34)", 12);
    label(isEtterna ? "ETTERNA · ISOR · MINACALC MSD" : "OSU!MANIA 4K · ISOR · MINACALC MSD", CX1, H - 26, "right", "rgba(246,247,251,0.34)", 12);

    capture(canvas);
  }

  // ── export (unchanged behaviour) ───────────────────────────────────────────
  function capture(canvas) {
    try {
      const meta = payload.parsed_meta || {};
      const fn = `${meta.artist || ""} - ${meta.title || ""} [${meta.version || ""}]`;
      const b64 = canvas.toDataURL("image/png");
      canvas.width = 0;
      canvas.height = 0;
      if (typeof setChartGenerating === "function") setChartGenerating(false);
      if (window.pywebview && window.pywebview.api && window.pywebview.api.save_chart) {
        window.pywebview.api.save_chart(b64, fn).then((res) => {
          if (typeof showToast === "function") {
            if (res && res.status === "ok") showToast(res.message || "Chart saved", 2000);
            else showToast((res && res.message) || "Could not save the chart", 3000);
          }
        }).catch(() => { if (typeof showToast === "function") showToast("Could not save the chart", 3000); });
      } else if (typeof showToast === "function") {
        showToast("save_chart not available", 3000);
      }
    } catch (err) {
      fail(err);
    }
  }
}
