/* What melts while a map changes and its dan is worked out.
 *
 *   picture(o)   the picture of a map turns into the next one like a liquid, from
 *                the centre out.  Worked out 192 pixels wide and stretched: a
 *                frosted picture has no detail to lose, and it takes about 2 ms a
 *                frame without a graphics card
 *   emblem(o)    grey emblems flow into each other, 160 pixels wide
 *   Melt.create(view)   one shader draws both on the graphics card (OBS, tosu);
 *                without one, the two above.  Its canvas looks exactly like the page
 *                at both ends, so it comes and goes unseen.  It answers:
 *       leave(d)  arrive(d)      the calculation starts from d;  its result is d
 *       keep(moving)  next()     hold on to the picture that is seen;  the next one is baked
 *       sharper()                the same picture came again, larger
 *       draw(f)                  one frame
 *       rest()  stop()           everything is still (hand over to the page);  at once
 *       resize()  sheet()        the page changed size;  the grey emblems were loaded
 */
(function (root) {
  "use strict";
  const N_PIC = 192, N_EMB = 160;
  const COLS = 8, ROWS = 7;                 // of the sheet of emblems (tools/skins/make_mode_emblems.py)
  const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v), part = (t, from, dur) => clamp((t - from) / dur);
  const smooth = (t) => t * t * (3 - 2 * t), hexRgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const shade = (x, y) => {
    const r = Math.hypot(x, y), s = Math.max(0, Math.min(1, (r - 0.45) / 0.7));
    return (1 - 0.34 * Math.exp(-(x * x * 2.4 + (y + 0.02) * (y + 0.02) * 7))) * (1 - 0.3 * s * s * (3 - 2 * s));
  };

  /* The emblems of one moment: up to two, one melting into the other.
   * -> [[which, melt 0..1, colour 0..1, scale, opacity], ...], where "which" is
   * an emblem (canvas or image) or the number of a grey one.  A wide name is drawn
   * over a larger square (view.spread) */
  function layers(f, view) {
    return melting(f, view).map((l) => l && [l[0], l[1], l[2], l[3] * view.spread(l[0]), l[4]]);
  }
  function melting(f, view) {
    const { part, lerp, outExpo, outBack } = view.fns, op = view.S.opacity, grey = Math.min(1, (view.OPACITY_GHOST * op) / 0.74), { a, b, ghost } = f;
    if (a > 1e8 || b >= 600) return [[(b >= 600 && b < 1e8 ? f.to : f.from).em, 0, 1, 1, op]];
    if (b >= 0) {
      const e = a - b, i = Math.floor(e / view.GHOST), half = (e % view.GHOST) / view.GHOST < 0.5, y = part(b, 0, 260);
      const g = i === 0 && half ? f.from.em : ghost(half ? i : i + 1);
      return [[g, y, 0, 1 - 0.1 * y, grey],
        [f.to.em, 1 - outExpo(part(b, 0, 420)), outExpo(part(b, 60, 420)), lerp(1.55, 1, outBack(part(b, 0, 520), 2.1)), op]];
    }
    const { i, x } = f.ghosts(a);
    return i === 0 ? [[f.from.em, x, 1 - part(a, 0, 120), 1 + 0.04 * x, lerp(op, grey, x)], [ghost(1), 1 - x, 0, 1, grey]]
      : [[ghost(i), x, 0, 1, grey], [ghost(i + 1), 1 - x, 0, 1, grey]];
  }

  // ── with a graphics card ─────────────────────────────────────────────────
  const VS = "#version 300 es\nout vec2 v;void main(){v=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(v*2.-1.,0,1);}";
  const FS = `#version 300 es
precision highp float;
uniform sampler2D A, B, E1, E2;
uniform vec2 span;                     // the page, in hundredths of the text's unit: 1.78 x 1 for 16:9
uniform float rk, m, cloud, T, rip, bgK, emK, flash, calm, bare, raw, es;
uniform vec4 l1, l2, c1, c2;           // melt, colour, scale, opacity;  its place in the sheet
uniform vec3 tA, tB;
uniform float fx, fd, lead, fin;        // the drop (drop.js): which, seconds since it, how close it is, 1 until it ends
in vec2 v; out vec4 o;
float h(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
// whole numbers: a float hash is rounded differently on each side of a cell and leaves seams
float hi(ivec2 p) { uint n = uint(p.x) * 1597334677u ^ uint(p.y) * 3812015801u; n = (n ^ (n >> 15)) * 2246822519u; return float((n ^ (n >> 13)) & 0xffffffu) / 16777215.; }
float n2(vec2 p) { vec2 l = floor(p), f = p - l; ivec2 i = ivec2(l); f = f * f * (3. - 2. * f);
  return mix(mix(hi(i), hi(i + ivec2(1, 0)), f.x), mix(hi(i + ivec2(0, 1)), hi(i + ivec2(1, 1)), f.x), f.y); }
float fbm(vec2 p) { float s = 0., a = .5; for (int i = 0; i < 3; i++) { s += a * n2(p); p = p * 2.03 + 17.1; a *= .5; } return s * 1.0714; }
// k: how frosted, 0..1
vec3 pic(sampler2D t, vec2 u, float k) {
  if (k < .01) return texture(t, u).rgb;
  vec3 c = vec3(0.); float a0 = h(gl_FragCoord.xy) * 6.283, lod = k * 4.2;
  for (int i = 0; i < 8; i++) { float a = a0 + float(i) * 2.39996, r = sqrt((float(i) + .5) / 8.) * k * .042; c += textureLod(t, u + vec2(cos(a) / span.x * span.y, sin(a)) * r, lod).rgb; }
  return c / 8.;
}
// an emblem that melts into the stream of the noise (premultiplied)
vec4 emb(sampler2D t, vec2 q, vec4 l, vec4 cell, vec2 flow, float n) {
  if (l.x >= .999 || l.w <= 0.) return vec4(0.);
  vec2 p = q / (es * l.z) + flow * l.x * .55;
  p = p * vec2(1., -1.) + .5;
  if (p.x < 0. || p.y < 0. || p.x > 1. || p.y > 1.) return vec4(0.);
  vec4 c = textureLod(t, cell.xy + p * cell.zw, l.x * 3.);
  c.rgb = mix(vec3(dot(c.rgb, vec3(.3, .59, .11)) * .85 + .12 * c.a), c.rgb, l.y);
  return (l.x <= 0. ? c : c * (1. - smoothstep(n - .22, n + .22, l.x * 1.44 - .22))) * l.w;
}
void main() {
  vec2 q = (v - .5) * span;
  float r = length(q), ring = 0.;
  if (rip > 0.) { float d = r - 1.55 * (1. - exp(-rip * 1.9)); ring = exp(-d * d * 130.) * exp(-rip * 2.6); }   // the wave of a result
  vec2 dir = q / max(r, 1e-3), push = dir * ring * .052, flow = vec2(0.);
  float n = 0., n3 = 0.;
  if (m < 1. || l1.x > 0. && l1.x < 1. || l2.x > 0. && l2.x < 1.) {          // still: no noise to work out
    n = fbm(q * 2.7 + 40. + T * .22); n3 = fbm(q * 5.2 + 40. - T * .3);
    flow = vec2(fbm(q * 2.1 + 47.3 + n * 1.4 + T * .12), fbm(q * 2.1 + 36.9 - n * 1.4)) - .47;
  }
  float hit = fd >= 0. ? fin : 0., t = max(fd, 0.), zoom = 1., split = 0., gap = 0., lit = 0.;
  if (fx > .5) {
    vec2 bend = vec2(0.);
    if (fx < 2.5) {                                              // prism: strips slide apart, and the colours with them
      float a = hit * exp(-t * 4.6) + .10 * lead * lead, st = floor((fd >= 0. ? t : fd + 9.) * 24.), y = floor(v.y * 7. + 3. * h(vec2(st, 3.))), y2 = floor(v.y * 26.);
      bend.x = ((h(vec2(y, st)) - .5) * .34 * step(.45, h(vec2(y, st + 5.))) + (h(vec2(y2, st)) - .5) * .05) * a;
      split = .034 * a; zoom = 1. + .05 * hit * exp(-t * 6.); lit = .10 * a;
    } else if (fx < 3.5) {                                       // melt: it all turns to liquid and sets again
      float a = hit * exp(-t * 2.5) * (1. - exp(-t * 26.)) + .10 * lead * lead, w = t * 1.5;
      vec2 k = q * 2.3 + 30.; float x = fbm(k + w), y = fbm(k - w + 5.2);
      vec2 f = vec2(fbm(k + 3. * vec2(x, y) + 1.7), fbm(k + 3. * vec2(y, x) + 8.3)) - .47;
      bend = f * .62 * a; split = .012 * a; lit = a * pow(clamp(.5 + f.x * 1.9, 0., 1.), 3.) * .5; zoom = 1. + .06 * a;
    } else {                                                     // glass: it breaks, holds in the air and closes
      float a = (fd >= 0. ? 1. : 0.) * (1. - smoothstep(.20, .78, t)) * (1. - exp(-t * 34.)), best = 9., sec = 9.; vec2 id = vec2(0.), g0 = q * 3.4 / (1. + .5 * r), cp = vec2(0.);
      for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { vec2 c0 = floor(g0) + vec2(x, y), p = c0 + .5 + .42 * (vec2(h(c0 + 3.1), h(c0 + 7.7)) * 2. - 1.); float l = length(g0 - p); if (l < best) { sec = best; best = l; id = c0; cp = p; } else if (l < sec) sec = l; }
      float e = sec - best, z = h(id + 1.3); vec2 rr = g0 - cp;
      bend = (normalize(cp + 1e-3) * (.05 + .13 * z) + rr * .10 * (z - .3) + vec2(-rr.y, rr.x) * (z - .5) * .14) * a;
      gap = (1. - smoothstep(0., .055 + .06 * a, e)) * a; lit = (z - .45) * .55 * a + (1. - smoothstep(.02, .10, e)) * a * .28; split = .007 * a;
    }
    push += bend;
  }
  vec2 eq = (q - vec2(0., .012) - push * 1.1) / ((1. + .105 * emK) * (fx > .5 ? 1. - .12 * lead + .16 * hit * exp(-t * 5.5) : 1.));
  float nn = clamp((n3 - .22) * 1.8, 0., 1.);
  vec4 e1 = emb(E1, eq, l1, c1, flow, nn), e = e1 + emb(E2, eq, l2, c2, flow, 1. - nn) * (1. - e1.a);
  if (split > .0008) {                                           // its colours come apart too
    vec2 s = vec2(split * 1.3, 0.); vec4 x = emb(E1, eq + s, l1, c1, flow, nn), y = emb(E1, eq - s, l1, c1, flow, nn);
    e = vec4(x.r, e.g, y.b, max(e.a, max(x.a, y.a) * .75));
  }
  e *= 1. - gap;
  vec2 g = fx > .5 ? vec2(0.) : vec2(dFdx(e.a), dFdy(e.a));      // (across a strip or a crack it would be noise)
  float halo = exp(-dot(q, q) * 7.);
  float edge = clamp(dot(g, vec2(-.6, .8)) * 5., 0., 1.) * step(.001, max(l1.x * (1. - l1.x), l2.x * (1. - l2.x)));
  vec3 ec = e.rgb * (1. + emK * .38 + flash * .75) + e.a * (flash * .16 * mix(tB, vec3(1.), .4) + edge * .22);
  if (bare > .5) { float ha = halo * (flash * .75 + emK * .16); o = vec4(min(ec + tB * ha * (1. - e.a), 1.), min(1., e.a + ha * (1. - e.a))); return; }
  // the picture; the edge of the emblem bends it, like glass
  vec2 bu = .5 + (v - push / span - .5) / ((1. + .05 * bgK) * zoom) - clamp(g, -.2, .2) * .06;
  vec3 c;
  if (m >= 1.) c = pic(B, bu, 0.);
  else {
    float w = m * 2.5 - r * rk * .82 - n * .9, k = m <= 0. ? 0. : smoothstep(0., 1., w), pre = smoothstep(-.75, .6, w) * step(1e-4, m);
    float fr = max(cloud, smoothstep(0., .30, m));
    vec2 sw = vec2(-dir.y, dir.x) * .10;
    vec2 f1 = (flow * .42 + sw * .6) * (pre * .85 + fr * .15), f2 = (flow * .46 - sw) * pow(1. - k, 1.5);
    vec3 a = k < .995 ? pic(A, bu + f1, fr * .9) : vec3(0.), b = k > .005 ? pic(B, bu - f2, (1. - k) * .8) : vec3(0.);
    a *= 1. - .42 * fr;                                          // first it clouds over...
    c = mix(a, b, k);                                            // ...then it turns into the next one
    float ed = k * (1. - k) * 4.; c += mix(tA, vec3(1.), .55) * pow(ed, 3.) * .30 * (1. - m * .55);
  }
  if (raw > .5) { o = vec4(c, 1.); return; }
  if (ring > .002) { vec2 s = dir * ring * .012 / span; c = vec3(texture(B, bu + s).r, c.g, texture(B, bu - s).b) + tB * ring * .34; }
  if (fx > .5) {
    if (split > .0004) { vec2 s = vec2(split / span.x, 0.); c = vec3(texture(B, bu + s).r, c.g, texture(B, bu - s).b); }
    c = (c + mix(tB, vec3(1.), .35) * lit) * (1. - gap * .92) * (1. - .22 * lead);
  }
  // quieter behind the text, and at the corners (JoshMelt.shade)
  float sh = (1. - .34 * exp(-(q.x * q.x * 2.4 + (q.y + .02) * (q.y + .02) * 7.))) * (1. - .30 * smoothstep(.45, 1.15, r));
  c *= mix(sh, 1., .5 * bgK) * (1. - .22 * calm);
  c += tB * halo * (flash * .75 + emK * .16);
  o = vec4(c * (1. - e.a) + ec + (h(gl_FragCoord.xy + T) - .5) / 255., 1.);
}`;

  function gpu(view) {
    const cv = document.createElement("canvas");
    const gl = cv.getContext("webgl2", { alpha: true, premultipliedAlpha: true, antialias: false, depth: false, stencil: false, failIfMajorPerformanceCaveat: true });
    if (!gl) return null;
    const info = gl.getExtension("WEBGL_debug_renderer_info");
    if (info && /swiftshader|llvmpipe|softpipe|software|basic render/i.test(gl.getParameter(info.UNMASKED_RENDERER_WEBGL))) return null;
    const par = gl.getExtension("KHR_parallel_shader_compile"), pr = gl.createProgram();
    for (const [t, s] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]]) { const x = gl.createShader(t); gl.shaderSource(x, s); gl.compileShader(x); gl.attachShader(pr, x); }
    gl.linkProgram(pr);                                   // it goes on by itself; asked for when it is first needed
    let state = 0, lost = false;                          // 1 ready, -1 the driver would not take it
    const loc = {}, at = (k) => (k in loc ? loc[k] : (loc[k] = gl.getUniformLocation(pr, k)));
    const un = (k, ...x) => gl[`uniform${x.length}f`](at(k), ...x);
    function usable() {
      if (lost || state < 0) return false;
      if (state > 0) return true;
      if (par && !gl.getProgramParameter(pr, par.COMPLETION_STATUS_KHR)) return false;
      if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) { console.warn("[melt]", gl.getProgramInfoLog(pr)); state = -1; return false; }
      gl.useProgram(pr); ["A", "B", "E1", "E2"].forEach((k, i) => gl.uniform1i(at(k), i));
      return !!(state = 1);
    }
    cv.addEventListener("webglcontextlost", (e) => { e.preventDefault(); lost = true; stop(); });

    // textures: two pictures, the last two emblems, the sheet of grey ones
    const newTex = () => {
      const t = { id: gl.createTexture(), src: null, used: 0 };
      gl.activeTexture(gl.TEXTURE4); gl.bindTexture(gl.TEXTURE_2D, t.id);
      for (const [k, x] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.MIRRORED_REPEAT], [gl.TEXTURE_WRAP_T, gl.MIRRORED_REPEAT]]) gl.texParameteri(gl.TEXTURE_2D, k, x);
      return t;
    };
    const fill = (t, src, isPic) => {
      gl.activeTexture(gl.TEXTURE4); gl.bindTexture(gl.TEXTURE_2D, t.id);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, isPic); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, !isPic);
      try { gl.texImage2D(gl.TEXTURE_2D, 0, isPic ? gl.RGB : gl.RGBA, isPic ? gl.RGB : gl.RGBA, gl.UNSIGNED_BYTE, src); }
      catch (_) { gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(isPic ? [16, 20, 34, 255] : 4)); }   // a picture this page may not read
      gl.generateMipmap(gl.TEXTURE_2D); t.src = src;
    };
    const bind = (i, t) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t.id); };
    let A = newTex(), B = newTex(), fresh = false;         // fresh: B is the picture of the page
    const em = [newTex(), newTex()], none = newTex(), sheet = newTex();
    let uses = 0;
    fill(none, new ImageData(1, 1), false);
    function emblem(src) {
      if (!src) return none;
      let t = em.find((x) => x.src === src);
      if (!t) { t = em[0].used <= em[1].used ? em[0] : em[1]; fill(t, src, false); }
      t.used = ++uses;
      return t;
    }

    let on = false, hiding = 0, last = null, q = 1, gaps = [], before = 0, tried = false, prev = 0;
    function size() {
      const w = Math.round(Math.min(1280, view.W * view.D) * q), hh = Math.max(2, Math.round((w * view.H) / view.W));
      if (cv.width !== w || cv.height !== hh) { cv.width = w; cv.height = hh; }
      gl.viewport(0, 0, w, hh);
    }
    function pass(f, raw) {
      const { fromHex } = view.fns, k = 100 * view.U, sx = view.W / k, sy = view.H / k, [x, y] = layers(f, view), rgb = (d) => fromHex(d.look.a).map((c) => c / 255);
      un("span", sx, sy); un("rk", 1.02 / (Math.hypot(sx, sy) / 2)); un("m", f.m); un("cloud", f.cloud); un("T", (f.now / 1000) % 600);
      un("rip", f.b > 0 && f.b < 1700 ? f.b / 1000 : 0); un("bgK", view.S.bg ? f.kick * Math.min(1.4, view.S.power) : 0); un("emK", view.S.beat ? f.kick : 0);
      un("flash", f.b >= 0 && f.b < 1e8 ? Math.exp(-f.b / 150) : 0); un("calm", f.calc); un("raw", raw ? 1 : 0);
      un("bare", view.bare() ? 1 : 0); un("es", 0.8 * view.S.logo * view.grow);
      const dr = f.drop; un("fx", dr ? root.DropFx.NUM[dr.kind] : 0); un("fd", dr ? dr.d : -9); un("lead", dr ? root.DropFx.lead(dr.d) : 0); un("fin", dr ? root.DropFx.ending(dr.kind, dr.d) : 0);
      un("tA", ...rgb(f.from)); un("tB", ...rgb(f.b >= 0 ? f.to : f.from));
      bind(0, A); bind(1, B);
      [x, y].forEach((l, i) => {
        const cell = [0, 0, 1, 1];
        let t = none, o = l;
        if (!l) o = [0, 0, 1, 1, 0];
        else if (typeof l[0] === "number") { if (sheet.src) { t = sheet; cell.splice(0, 4, (l[0] % COLS) / COLS, Math.floor(l[0] / COLS) / ROWS, 1 / COLS, 1 / ROWS); } }
        else t = emblem(l[0]);
        bind(2 + i, t); un(`l${i + 1}`, ...o.slice(1)); un(`c${i + 1}`, ...cell);
      });
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    const shown = (yes) => {
      clearTimeout(hiding); hiding = 0; on = yes;
      cv.style.transition = "none"; cv.style.opacity = 1; cv.style.visibility = yes ? "visible" : "hidden";
      view.pic.style.visibility = view.emb.style.visibility = yes ? "hidden" : "";
      if (!yes) { cv.width = cv.height = 2; prev = 0; }                                  // its memory goes back
    };
    function stop() { if (on || hiding) shown(false); }
    // slower than the screen: fewer pixels next time.  If that changes nothing it
    // was not the drawing (OBS set to 30 FPS) and the full size comes back
    function judge() {
      const g = gaps.sort((a, b) => a - b), mid = g[g.length >> 1]; gaps = [];
      if (g.length < 25) return;
      if (tried && before) { if (mid > before * 0.8) { q = 1; before = 0; } else before = mid > 22 && q > 0.5 ? mid : 0; if (before) q *= 0.75; return; }
      if (!tried && mid > 22) { tried = true; before = mid; q = 0.7; }
    }
    view.host.append(cv);
    return {
      kind: "gpu", hold: 40, usable, get quality() { return q; }, canvas: cv,
      leave(d) { if (usable()) emblem(d.em); }, arrive(d) { if (usable()) emblem(d.em); },
      keep(moving) {
        if (!usable() || view.bare()) return;
        if (moving && last && on) { size(); pass(last, true); bind(4, A); gl.copyTexImage2D(gl.TEXTURE_2D, 0, gl.RGB, 0, 0, cv.width, cv.height, 0); gl.generateMipmap(gl.TEXTURE_2D); pass(last, false); }
        else { if (!fresh) fill(B, view.art, true); [A, B] = [B, A]; }
        fresh = false;
      },
      next() { if (usable()) { fill(B, view.art, true); fresh = true; } },
      sharper() { if (on && usable()) { fill(B, view.art, true); fresh = true; } else fresh = false; },
      sheet() { if (view.sheet) { if (usable()) fill(sheet, view.sheet, false); else setTimeout(() => { if (usable()) fill(sheet, view.sheet, false); }, 1500); } },
      resize() { fresh = false; stop(); },
      draw(f) {
        if (!usable()) return false;
        if (!f.moving && !fresh && !view.bare()) { fill(B, view.art, true); fresh = true; }
        if (!on || hiding) shown(true);
        if (prev && f.now - prev < 200) gaps.push(f.now - prev);
        prev = f.now; last = f;
        size(); pass(f, false);
        return true;
      },
      rest() {
        judge(); last = null;
        if (!on) return;
        if (view.bare()) { shown(false); return; }           // see-through: two of them would add up
        view.pic.style.visibility = view.emb.style.visibility = "";
        cv.style.transition = "opacity .16s linear"; cv.style.opacity = 0;
        clearTimeout(hiding); hiding = setTimeout(() => shown(false), 190);
      },
      stop, fading: () => false,
    };
  }

  // ── without one ──────────────────────────────────────────────────────────
  function noise(n, cells, seed) {                          // n x n, repeats at its borders, 0..1
    const out = new Float32Array(n * n);
    const hash = (x, y) => { let k = Math.imul(x, 1597334677) ^ Math.imul(y, 3812015801) ^ seed; k = Math.imul(k ^ (k >>> 15), 2246822519); return ((k ^ (k >>> 13)) & 0xffffff) / 16777215; };
    for (let o = 0, c = cells, amp = 0.536; o < 3; o++, c *= 2, amp /= 2) for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      const px = (x / n) * c, py = (y / n) * c, ix = px | 0, iy = py | 0;
      let fx = px - ix, fy = py - iy; fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy);
      const a = hash(ix, iy + o * 97), b = hash((ix + 1) % c, iy + o * 97), d = hash(ix, ((iy + 1) % c) + o * 97), e = hash((ix + 1) % c, ((iy + 1) % c) + o * 97);
      out[y * n + x] += amp * ((a + (b - a) * fx) * (1 - fy) + (d + (e - d) * fx) * fy);
    }
    return out;
  }
  const NN = 256, MASK = 255;
  let n1 = null, n2 = null, n3 = null;                       // made when first needed
  function warm() { if (!n1) { n1 = noise(NN, 5, 11); n2 = noise(NN, 4, 23); n3 = noise(NN, 9, 37); } }
  const canvas = (w, h) => { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; };
  const show = (el, yes) => { const v = yes ? "visible" : "hidden"; if (el.style.visibility !== v) el.style.visibility = v; };

  /* o: { into, W(), H(), U(), shade, paint(ctx, w, h) }
   *   U: a hundredth of the height, less in a narrow page;  shade: quieter behind
   *   the text;  paint: draws the picture as the page shows it now, in w x h */
  function picture(o) {
    const pc = canvas(2, 2), tmp = canvas(2, 2), tiny = canvas(2, 2);
    pc.className = "melt-pic"; pc.style.visibility = "hidden";
    o.into.append(pc);
    const pctx = pc.getContext("2d", { alpha: false }), tctx = tmp.getContext("2d", { willReadFrequently: true });
    let w = 0, h = 0, R = null, X, Y, SH, SWX, SWY, GW, GH, FX, FY, img, A = null, B = null, out = null, op0 = 0, opNow = 0, any = false;
    function ready() {
      warm();
      const W = Math.max(1, o.W()), H = Math.max(1, o.H());
      const nw = W >= H ? N_PIC : Math.max(48, Math.round((N_PIC * W) / H)), nh = W >= H ? Math.max(24, Math.round((N_PIC * H) / W)) : N_PIC;
      if (nw === w && nh === h && R) return;
      w = nw; h = nh; pc.width = tmp.width = w; pc.height = tmp.height = h;
      R = new Float32Array(w * h); X = new Uint16Array(w * h); Y = new Uint16Array(w * h); SH = new Float32Array(w * h); SWX = new Float32Array(w * h); SWY = new Float32Array(w * h);
      GW = ((w - 1) >> 3) + 2; GH = ((h - 1) >> 3) + 2; FX = new Float32Array(GW * GH); FY = new Float32Array(GW * GH);
      const k = 100 * o.U(), sx = W / k, sy = H / k, rk = 1.02 / (Math.hypot(sx, sy) / 2);
      for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i++) {
        const qx = ((x + 0.5) / w - 0.5) * sx, qy = (0.5 - (y + 0.5) / h) * sy, r = Math.hypot(qx, qy) || 1e-3;
        R[i] = r * rk; X[i] = Math.round((qx + 4) * 138) & MASK; Y[i] = Math.round((qy + 4) * 138) & MASK;
        SH[i] = o.shade ? shade(qx, qy) : 1; SWX[i] = (qy / r) * 0.1; SWY[i] = (qx / r) * 0.1;
      }
      img = pctx.createImageData(w, h); new Uint32Array(img.data.buffer).fill(0xff000000); out = new Uint8ClampedArray(w * h * 4);
    }
    // the picture of the page, small, and the same one frosted
    function take() {
      ready(); tctx.imageSmoothingQuality = "medium"; o.paint(tctx, w, h);
      try {
        const sharp = tctx.getImageData(0, 0, w, h).data;
        tiny.width = Math.max(3, w >> 3); tiny.height = Math.max(3, h >> 3);
        const c = tiny.getContext("2d"); c.imageSmoothingQuality = "high"; c.drawImage(tmp, 0, 0, tiny.width, tiny.height);
        tctx.imageSmoothingQuality = "high"; tctx.drawImage(tiny, 0, 0, w, h);
        return { sharp, soft: tctx.getImageData(0, 0, w, h).data };
      } catch (_) { return null; }                           // a picture this page may not read
    }
    function melt(f) {
      const m = f.m, a0 = A.sharp, a1 = A.soft, b0 = B ? B.sharp : a0, b1 = B ? B.soft : a1, d = img.data;
      const cl = Math.max(f.cloud, smooth(clamp(m / 0.3))), ka = Math.min(1, cl * 0.9), dark = 1 - 0.42 * cl, calm = 1 - 0.22 * f.calc, edge = 0.3 * 255 * (1 - m * 0.55);
      const t = f.now / 1000, o1 = Math.round(t * 13) & MASK, o2 = Math.round(t * 7) & MASK, [er, eg, eb] = hexRgb(f.a).map((c) => 0.55 + (0.45 * c) / 255);
      // where things flow to: worked out every 8 pixels, a straight line in between
      for (let y = 0, i = 0; y < GH; y++) for (let x = 0; x < GW; x++, i++) {
        const p = Math.min(h - 1, y * 8) * w + Math.min(w - 1, x * 8), nx = X[p], ny = Y[p], v = (n1[((ny + o1) & MASK) * NN + ((nx + o1) & MASK)] * 60) | 0;
        FX[i] = n2[((ny + o2) & MASK) * NN + ((nx + v) & MASK)] - 0.47; FY[i] = n2[((nx + 90 - o2) & MASK) * NN + ((ny + v) & MASK)] - 0.47;
      }
      for (let i = 0, j = 0, y = 0; y < h; y++) for (let x = 0, gy = (y >> 3) * GW, ty = (y & 7) / 8; x < w; x++, i++, j += 4) {
        const n = n1[((Y[i] + o1) & MASK) * NN + ((X[i] + o1) & MASK)], gx = gy + (x >> 3), tx = (x & 7) / 8;
        const fa = FX[gx] + (FX[gx + 1] - FX[gx]) * tx, fc = FY[gx] + (FY[gx + 1] - FY[gx]) * tx;
        const fx = fa + (FX[gx + GW] + (FX[gx + GW + 1] - FX[gx + GW]) * tx - fa) * ty, fy = fc + (FY[gx + GW] + (FY[gx + GW + 1] - FY[gx + GW]) * tx - fc) * ty;
        const g = m * 2.5 - R[i] * 0.82 - n * 0.9;
        let k = m <= 0 || g <= 0 ? 0 : g >= 1 ? 1 : g * g * (3 - 2 * g), pre = m <= 0 ? 0 : (g + 0.75) / 1.35;
        pre = pre <= 0 ? 0 : pre >= 1 ? 1 : pre * pre * (3 - 2 * pre);
        let r = 0, gg = 0, b = 0;
        if (k < 0.996) {
          const s = pre * 0.85 + cl * 0.15;
          let px = (x + (fx * 0.42 - SWX[i] * 0.6) * s * w) | 0, py = (y - (fy * 0.42 + SWY[i] * 0.6) * s * h) | 0;
          px = px < 0 ? 0 : px >= w ? w - 1 : px; py = py < 0 ? 0 : py >= h ? h - 1 : py;
          const p = (py * w + px) * 4, u = (1 - k) * dark;
          r = (a0[p] + (a1[p] - a0[p]) * ka) * u; gg = (a0[p + 1] + (a1[p + 1] - a0[p + 1]) * ka) * u; b = (a0[p + 2] + (a1[p + 2] - a0[p + 2]) * ka) * u;
        }
        if (k > 0.004) {
          const s = (1 - k) * Math.sqrt(1 - k);
          let u = x - (fx * 0.46 + SWX[i]) * s * w, v = y + (fy * 0.46 - SWY[i]) * s * h;
          u = u < 0 ? 0 : u > w - 1.01 ? w - 1.01 : u; v = v < 0 ? 0 : v > h - 1.01 ? h - 1.01 : v;
          const px = u | 0, py = v | 0, p = (py * w + px) * 4, q = p + w * 4, z = (1 - k) * 0.9 * k, l = k - z;
          u -= px; v -= py;                                  // between four pixels: this one is seen sharp
          const c11 = u * v * l, c10 = u * l - c11, c01 = v * l - c11, c00 = l - c10 - c01 - c11;
          r += b0[p] * c00 + b0[p + 4] * c10 + b0[q] * c01 + b0[q + 4] * c11 + b1[p] * z;
          gg += b0[p + 1] * c00 + b0[p + 5] * c10 + b0[q + 1] * c01 + b0[q + 5] * c11 + b1[p + 1] * z;
          b += b0[p + 2] * c00 + b0[p + 6] * c10 + b0[q + 2] * c01 + b0[q + 6] * c11 + b1[p + 2] * z;
          const e = k * (1 - k) * 4, t = e * e * e * edge; r += t * er; gg += t * eg; b += t * eb;
        }
        out[j] = r; out[j + 1] = gg; out[j + 2] = b;
        const s = SH[i] * calm; d[j] = r * s; d[j + 1] = gg * s; d[j + 2] = b * s;
      }
      pctx.putImageData(img, 0, 0);
    }
    function stop() { show(pc, false); opNow = 0; A = B = null; any = false; }
    return {
      canvas: pc, stop,
      get covers() { return any && opNow > 0.996; },
      // what is seen now is where it starts from, also in the middle of a change
      keep(moving) {
        op0 = moving ? opNow : 0;
        if (moving && any && out) { const c = new Uint8ClampedArray(out); A = { sharp: c, soft: c }; } else A = take();
        B = null;
      },
      next() { B = take(); },
      resize() { R = null; w = 0; stop(); },
      // f: { now, m: how far 0..1, cloud: how frosted 0..1, calc: how quiet 0..1, moving, a: "#rrggbb" of its edge }
      draw(f) {
        if (!f.moving || !A) { show(pc, false); return; }
        melt(f); any = true;
        opNow = Math.max(op0, clamp(f.cloud * 2.4)) * (1 - smooth(part(f.m, 0.7, 0.3)));
        pc.style.opacity = opNow.toFixed(3); show(pc, opNow > 0.004);
      },
    };
  }

  /* o: { canvas, sheet() }: grey emblems on that canvas.  An emblem is a canvas,
   * an image or the number of one in the sheet */
  function emblem(o) {
    const gc = o.canvas; gc.width = gc.height = N_EMB; gc.style.visibility = "hidden";
    const gctx = gc.getContext("2d");
    let gimg = null;
    const read = canvas(N_EMB, N_EMB), rctx = read.getContext("2d", { willReadFrequently: true }), greys = new Map();
    function greyOf(which) {
      if (greys.has(which)) return greys.get(which);
      const sheet = o.sheet();
      if (typeof which === "number" && !sheet) return null;
      rctx.clearRect(0, 0, N_EMB, N_EMB); rctx.imageSmoothingQuality = "medium";
      if (typeof which === "number") { const s = sheet.width / COLS; rctx.drawImage(sheet, (which % COLS) * s, Math.floor(which / COLS) * s, s, s, 0, 0, N_EMB, N_EMB); }
      else if (which) rctx.drawImage(which, 0, 0, N_EMB, N_EMB);
      let px = null;
      try {
        const d = rctx.getImageData(0, 0, N_EMB, N_EMB).data; px = new Uint8Array(N_EMB * N_EMB * 2);
        for (let i = 0, j = 0; j < px.length; i += 4, j += 2) { px[j] = (d[i] * 0.3 + d[i + 1] * 0.59 + d[i + 2] * 0.11) * 0.85 + 30; px[j + 1] = d[i + 3]; }
      } catch (_) { }
      if (typeof which !== "number") for (const k of greys.keys()) if (typeof k !== "number") greys.delete(k);
      greys.set(which, px);
      return px;
    }
    // one and two: [which, melt 0..1, colour, scale, opacity]
    function flowInto(now, one, two) {
      warm();
      if (!gimg) gimg = gctx.createImageData(N_EMB, N_EMB);
      const d = gimg.data, t = now / 1000, s1 = Math.round(t * 16) & MASK, s2 = Math.round(t * 9) & MASK;
      const L = [one, two].map((l, i) => l && l[4] > 0 && l[1] < 0.999 && { px: greyOf(l[0]), melt: l[1], cut: l[1] * 1.44 - 0.22, z: 1 / l[3], op: l[4], flip: i });
      for (let y = 0, j = 0, i = 0; y < N_EMB; y++) for (let x = 0; x < N_EMB; x++, i++, j += 4) {
        const n = n3[((y + s1) & MASK) * NN + x], v = Math.max(0, Math.min(1, (n - 0.22) * 1.8));
        const fx = (n2[((y + s2) & MASK) * NN + ((x + 40) & MASK)] - 0.47) * 0.55 * N_EMB, fy = (n2[((x + 130) & MASK) * NN + ((y + s2) & MASK)] - 0.47) * 0.55 * N_EMB;
        let c = 0, a = 0;
        for (const l of L) {
          if (!l || !l.px) continue;
          const px = ((x - 80) * l.z + 80 + fx * l.melt) | 0, py = ((y - 80) * l.z + 80 + fy * l.melt) | 0;
          if (px < 0 || py < 0 || px >= N_EMB || py >= N_EMB) continue;
          const p = (py * N_EMB + px) * 2, al = l.px[p + 1];
          if (!al) continue;
          const th = l.flip ? 1 - v : v;
          let k = l.melt <= 0 ? 0 : (l.cut - th + 0.22) / 0.44; k = k <= 0 ? 0 : k >= 1 ? 1 : k * k * (3 - 2 * k);
          const q = al * (1 - k) * l.op * (1 - a / 255);
          c += l.px[p] * q; a += q;
        }
        d[j] = d[j + 1] = d[j + 2] = a ? c / a : 0; d[j + 3] = a;
      }
      gctx.putImageData(gimg, 0, 0);
    }
    return { greyOf, flow: flowInto, show: (yes) => show(gc, yes) };
  }

  // ── both, for ui-15 without a graphics card ──────────────────────────────
  function cpu(view) {
    const gc = canvas(N_EMB, N_EMB);
    view.emb.before(gc);
    const pic = picture({ into: view.pic, W: () => view.W, H: () => view.H, U: () => view.U, shade: true, paint: (c, w, h) => c.drawImage(view.art, 0, 0, w, h) });
    const grey = emblem({ canvas: gc, sheet: () => view.sheet });
    let landed = null;
    // the grey ones go exactly where the emblem is
    // (with a wide one among them the canvas is as large as it, and the others smaller in it)
    let room = 1;
    const fit = (to = 1) => { const c = gc.style, e = view.side * (room = to); c.width = c.height = `${e.toFixed(2)}px`; c.left = c.top = `${(-e / 2).toFixed(2)}px`; c.marginTop = view.emb.style.marginTop; };
    const within = (l) => l && (room === 1 ? l : [l[0], l[1], l[2], l[3] / room, l[4]]);
    // under a picture that covers it, the page's own is not drawn
    let under = true;
    const own = (yes) => { if (yes === under) return; under = yes; view.art.style.visibility = view.shadeCv.style.visibility = yes ? "" : "hidden"; };
    function stop() { own(true); pic.stop(); grey.show(false); landed = null; view.ring.style.visibility = "hidden"; }
    return {
      kind: "cpu", hold: 170, usable: () => true, quality: 1,
      warm, leave(d) { landed = null; warm(); fit(view.spread(d.em)); grey.greyOf(d.em); }, arrive() { },
      keep(moving) { if (!view.bare()) pic.keep(moving); },
      next() { if (!view.bare()) pic.next(); },
      sharper() { }, sheet() { }, fading: () => false, stop,
      resize() { pic.resize(); fit(); stop(); },
      draw(f) {
        const { outExpo, outBack, lerp } = view.fns, op = view.S.opacity;
        const melts = f.moving && !view.bare();
        pic.draw({ ...f, a: f.from.look.a, moving: melts });
        own(!(melts && pic.covers));
        if (f.a > 1e8) { grey.show(false); return true; }
        const [one, two] = layers(f, view).map(within), e = view.emb.style;
        if (f.b < 0) {                                       // the coloured one goes, grey ones flow
          grey.flow(f.now, one, two); grey.show(true);
          e.opacity = (op * (1 - part(f.a, 0, 140))).toFixed(3); e.transform = "";
          view.halo.style.opacity = 0;
          return true;
        }
        if (landed !== f.to) { landed = f.to; view.drawEmblem(f.to.em); }
        if (f.b < 270) { grey.flow(f.now, one, null); grey.show(true); } else grey.show(false);
        const k = lerp(1.55, 1, outBack(part(f.b, 0, 520), 2.1)), r = part(f.b, 0, 950);
        e.opacity = (op * outExpo(part(f.b, 0, 420))).toFixed(3); e.transform = f.b < 520 ? `scale(${k.toFixed(4)})` : "";
        view.halo.style.opacity = (0.95 * Math.exp(-f.b / 190)).toFixed(3);
        const g = view.ring.style;
        if (r < 1) { g.visibility = "visible"; g.transform = `scale(${(0.5 + 2.6 * outExpo(r * 0.9)).toFixed(4)})`; g.opacity = (0.5 * (1 - r) ** 2).toFixed(3); } else g.visibility = "hidden";
        return true;
      },
      rest() { stop(); },
    };
  }

  root.Melt = {
    shade, noise: () => { warm(); return [n1, n2]; },
    create(view) {
      const p = new URLSearchParams(location.search), want = p.get("melt");
      // the desktop windows: Windows' has no graphics card (overlay_host.py) and
      // Linux' leaves it to the game
      const desktop = (window.pywebview && !window.pywebview.__compat && location.protocol === "file:") || p.get("desk") === "1";
      const soft = cpu(view);
      let hard = null;
      if (want === "gpu" || (want !== "cpu" && !desktop)) { try { hard = gpu(view); } catch (e) { console.warn("[melt]", e); } }
      if (!hard) { setTimeout(soft.warm, 300); return soft; }
      // until its shader is ready, or if the driver drops it, the other one draws
      let now = hard.usable() ? hard : soft;
      const swap = () => { const w = hard.usable() ? hard : soft; if (w !== now) { now.stop(); now = w; view.hud.classList.toggle("lite", now === soft); } return now; };
      const out = { get kind() { return hard.usable() ? "gpu" : "cpu"; }, get hold() { return now.hold; }, hard, soft };
      for (const k of ["leave", "keep"]) out[k] = (x) => { if (!out.busy) swap(); now[k](x); };
      for (const k of ["arrive", "next", "sharper"]) out[k] = (x) => now[k](x);
      for (const k of ["sheet", "resize", "stop"]) out[k] = () => { hard[k](); soft[k](); if (k === "stop") out.busy = false; };
      out.fading = () => false;
      out.draw = (f) => { if (!out.busy) swap(); out.busy = true; if (now === hard && !hard.usable()) { hard.stop(); now = soft; } return now.draw(f); };
      out.rest = () => { out.busy = false; now.rest(); };
      return out;
    },
  };
})(window);
