/* obs-menu.js: the menu of the OBS source and the one of the tosu overlay,
 * used by the setup page and by the OBS dock.  Every choice is saved in the
 * app and the /obs (or /tosu) page changes live.
 *
 *   ObsMenu.mount(element)                      the OBS source
 *   ObsMenu.mount(element, { profile: "tosu" }) the tosu overlay
 *   ObsMenu.mount(element, { profile: "window", panel: true }) the window's skin
 *   { panel: true }  wide, for the control panel: preview beside the choices,
 *                    skins by picture, fine-tuning folded; without it, one
 *                    narrow column (the dock inside OBS)                       */
(function () {
  "use strict";
  var TEXT = {
    background: ["Background", {
      text: ["Text only", "Only letters and numbers, over the game"],
      map: ["Map", "The skin with the map's background"] }],
    layout: ["Format", { "default": ["Normal"], expanded: ["Wide"], simplified: ["Simple"], compact: ["Compact"] }],
    scale: ["Size", {
      locked: ["Locked", "Keeps its shape and grows with the source, sharp, like Locked in the app"],
      fill: ["Free", "Stretches with the source, like a picture"] }],
    show: ["When it shows", {
      always: ["Always", "Always on screen"],
      select: ["Songs + play", "While choosing a song and playing; hidden in the menus"],
      play: ["Only playing", "Only while playing, through its results"] }],
  };
  // the overlay's own settings (the same as in the window), by skin
  var LOOK = [
    ["blur", "Background blur", 0, 100, 0.5, 40, "map"], ["brightness", "Background brightness", 0, 100, 0.5, 82.35, "map"],
    ["logoSize", "Logo size", 0, 100, 1, 50], ["logoOpacity", "Logo opacity", 0, 100, 1, 14],
    ["danScale", "Dan size", 0, 100, 1, 50],
    ["broadcastBorderBright", "Border brightness", 0, 100, 1, 75, "", "5"], ["broadcastBorderThick", "Border thickness", 0, 20, 1, 1, "", "5"],
    ["showGraph", "Density graph", null, null, null, true, "", "14"],
    ["pulseBeat", "Beat pulse", null, null, null, true, "", "13 14"], ["pulseBars", "Audio visualizer", null, null, null, true, "", "13"],
    ["pulseBg", "Background pulse", null, null, null, true, "map", "13 14"],
    ["pulseBgPower", "Background pulse strength", 0, 100, 5, 50, "map", "13 14"],
    ["dropFx", "Drop sparks", null, null, null, true, "", "13 14"],
    ["pulseOffset", "Sync offset (ms)", -250, 250, 5, 0, "", "13 14"],
    ["ui6_no_vignette", "No vignette", null, null, null, false, "", "6"], ["ui6_simple_mode", "Simple mode", null, null, null, false, "", "6"],
    ["ui6_outlines", "Outlines", null, null, null, false, "", "6"],
    ["reduceMotion", "Reduce motion", null, null, null, false],
  ];
  var DIMS = { "default": ["collapsed", "complete", "default", "compact"], expanded: ["expanded"],
               simplified: ["simplified"], compact: ["compact"] };
  // what each skin can do (the L key in the app)
  function layoutsOf(skin) {
    if (/^(1|3|9)$/.test(skin)) return ["default", "simplified", "compact"];
    if (/^(2|7)$/.test(skin)) return ["default"];
    return ["default", "expanded"];
  }
  var CSS =
    ".om{display:grid;gap:20px}.om-l{display:block;margin-bottom:9px;font-size:.875rem;font-weight:700;color:var(--dim)}" +
    ".om select{width:100%;height:46px;padding:0 14px;border:0;border-radius:6px;font:inherit;font-weight:650;color:var(--ink);background:var(--up2);box-shadow:inset 0 0 0 1px var(--line),inset 0 -2px 0 var(--a)}" +
    ".om select option{background:var(--base);color:var(--ink)}" +
    ".om-s{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;gap:3px;padding:4px;border-radius:7px;background:var(--up2)}" +
    ".om-s button{min-height:42px;padding:0 8px;border-radius:5px;font:inherit;font-size:.9375rem;font-weight:700;color:var(--dim);background:none;border:0;cursor:pointer;transition:background .15s,color .15s}" +
    ".om-s button:hover{color:var(--ink)}.om-s [aria-pressed=true],.om-s [aria-pressed=true]:hover{background:var(--a);color:var(--on)}" +
    ".om-h{min-height:1.3em;margin-top:7px;font-size:.8438rem;line-height:1.35;color:var(--dim)}.om-e{color:var(--err);font-size:.9375rem}" +
    ".om-h b{color:var(--ink);font-variant-numeric:tabular-nums}" +
    ".om-pv{display:grid;gap:9px}.om-pv-top{display:flex;align-items:center;justify-content:space-between;gap:12px}" +
    ".om-pv-top .om-l{margin:0}.om-sw{position:relative;width:44px;height:24px;flex:none;border:0;border-radius:99px;background:var(--line);cursor:pointer;transition:background .15s}" +
    ".om-sw::after{content:'';position:absolute;left:3px;top:3px;width:18px;height:18px;border-radius:50%;background:var(--ink);transition:transform .15s}" +
    ".om-sw[aria-checked=true]{background:var(--a)}.om-sw[aria-checked=true]::after{transform:translateX(20px);background:var(--on)}" +
    ".om-box{position:relative;overflow:hidden;border-radius:6px;box-shadow:inset 0 0 0 1px var(--line);" +
    "background:repeating-conic-gradient(#1b2030 0 25%,#141826 0 50%) 0 0/18px 18px}" +
    ".om-box iframe{position:absolute;left:0;top:0;border:0;transform-origin:0 0;pointer-events:none;background:transparent}" +
    ".om-look{display:grid;gap:14px}.om-row{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:6px 14px}" +
    ".om-row span{font-size:.9375rem;font-weight:650}.om-row output{font-size:.875rem;font-weight:700;color:var(--dim);font-variant-numeric:tabular-nums;min-width:3ch;text-align:right}" +
    // sliders drawn the same in every browser: a thin track filled up to the value (--p)
    ".om-row input[type=range]{grid-column:1/-1;width:100%;height:22px;margin:0;background:none;-webkit-appearance:none;appearance:none;cursor:pointer}" +
    ".om-row input[type=range]:focus{outline:none}" +
    ".om-row input[type=range]::-webkit-slider-runnable-track{height:4px;border-radius:99px;background:linear-gradient(90deg,var(--a) var(--p,50%),var(--line) var(--p,50%))}" +
    ".om-row input[type=range]::-moz-range-track{height:4px;border-radius:99px;background:var(--line)}" +
    ".om-row input[type=range]::-moz-range-progress{height:4px;border-radius:99px;background:var(--a)}" +
    ".om-row input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:16px;height:16px;margin-top:-6px;border:0;border-radius:50%;background:var(--ink);box-shadow:0 0 0 4px color-mix(in oklab,var(--a) 0%,transparent);transition:box-shadow .15s,transform .15s}" +
    ".om-row input[type=range]::-moz-range-thumb{width:16px;height:16px;border:0;border-radius:50%;background:var(--ink);transition:box-shadow .15s}" +
    ".om-row input[type=range]:hover::-webkit-slider-thumb,.om-row input[type=range]:focus-visible::-webkit-slider-thumb{box-shadow:0 0 0 5px color-mix(in oklab,var(--a) 35%,transparent)}" +
    ".om-row input[type=range]:hover::-moz-range-thumb,.om-row input[type=range]:focus-visible::-moz-range-thumb{box-shadow:0 0 0 5px color-mix(in oklab,var(--a) 35%,transparent)}" +
    ".om-row input[type=range]:active::-webkit-slider-thumb{transform:scale(1.15)}" +
    ".om-look{gap:18px}.om-row output{color:var(--ink)}" +
    ".om-btn{justify-self:start;min-height:44px;padding:0 20px;border:0;border-radius:6px;font:inherit;font-size:.9375rem;font-weight:750;color:var(--on);background:var(--a);cursor:pointer}" +
    ".om-btn:disabled{opacity:.55;cursor:default}.om-chart{display:grid;gap:9px}" +
    // the control panel's wide form
    ".om.om-wide{gap:34px}.om-main{display:grid;grid-template-columns:minmax(0,1.28fr) minmax(0,1fr);gap:28px clamp(24px,3.4vw,44px);align-items:start}" +
    ".om-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:14px}" +
    ".om-skin{display:grid;gap:7px;padding:0;border:0;font:inherit;text-align:left;color:var(--dim);background:none;cursor:pointer}" +
    ".om-skin i{position:relative;display:block;aspect-ratio:18/7;overflow:hidden;border-radius:6px;background:#0c1120;box-shadow:0 0 0 1px var(--line);transition:box-shadow .15s}" +
    ".om-skin img{display:block;width:100%;height:100%;object-fit:cover}" +
    ".om-skin span{overflow:hidden;font-size:.875rem;font-weight:650;line-height:1.3;white-space:nowrap;text-overflow:ellipsis;transition:color .15s}" +
    ".om-skin:hover{color:var(--ink)}.om-skin:hover i{box-shadow:0 0 0 1px var(--low,var(--dim))}" +
    ".om-skin[aria-pressed=true]{color:var(--ink)}.om-skin[aria-pressed=true] i{box-shadow:0 0 0 3px var(--a)}" +
    ".om-fine{border-top:1px solid var(--line);border-bottom:1px solid var(--line)}" +
    ".om-fine summary{display:flex;align-items:center;gap:12px;padding:16px 2px;font-weight:700;cursor:pointer;list-style:none}" +
    ".om-fine summary::-webkit-details-marker{display:none}.om-fine summary::after{content:'';width:9px;height:9px;margin:-4px 4px 0 auto;border:solid var(--a);border-width:0 2px 2px 0;transform:rotate(45deg);transition:transform .2s}" +
    ".om-fine[open] summary::after{transform:translateY(4px) rotate(-135deg)}.om-fine summary small{font-size:.875rem;font-weight:500;color:var(--dim)}" +
    ".om-fine .om-look{padding:6px 2px 26px}.om-cols{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:20px clamp(24px,3.4vw,44px);align-items:start}" +
    "@media (max-width:860px){.om-main{grid-template-columns:minmax(0,1fr)}.om-grid{grid-template-columns:repeat(3,minmax(0,1fr))}.om-cols{grid-template-columns:repeat(2,minmax(0,1fr))}}" +
    "@media (max-width:560px){.om-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.om-cols{grid-template-columns:minmax(0,1fr)}.om-fine summary small{display:none}}";

  function call(name, args) {
    return fetch("/api/call/" + name, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(args || []), cache: "no-store" }).then(function (r) {
      return r.json().then(function (b) { if (!r.ok) throw new Error(b.error || r.status); return b.result; });
    });
  }
  // The overlay's settings file is one for the window and every menu: only what
  // changed here is written, over what is saved at that moment.
  function readSettings() {
    return call("load_settings").then(function (raw) { try { return JSON.parse(raw || "{}") || {}; } catch (_) { return {}; } });
  }
  var writing = Promise.resolve();
  function changeSettings(changes) {
    var next = writing.then(readSettings).then(function (now) {
      Object.keys(changes).forEach(function (k) { now[k] = changes[k]; });
      return call("save_settings", [JSON.stringify(now)]).then(function () { return now; });
    });
    writing = next.catch(function () { });
    return next;
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }

  // The chart PNG (the G key of the window), drawn here by the same renderer
  // and saved by the app in "DanOverlay Charts" on the desktop
  var renderer = null;
  function loadRenderer() {
    if (typeof window.renderExportChart === "function") return Promise.resolve();
    if (!renderer) {
      renderer = new Promise(function (ok, bad) {
        var s = document.createElement("script");
        s.src = "/graph/chart_renderer.js"; s.onload = ok; s.onerror = bad;
        document.head.appendChild(s);
      });
    }
    return renderer;
  }
  function makeChart(btn, note) {
    var say = function (text) { note.textContent = text; };
    btn.disabled = true; say("Making the chart…");
    // what the renderer reports through (it was written for the window)
    if (!window.pywebview) {
      window.pywebview = { api: {
        save_chart: function (b64, name) { return call("save_chart", [b64, name]); },
        log_js_error: function (msg) { return call("log_js_error", [String(msg)]); } } };
    }
    window.showToast = function (text) { say(text); };
    window.setChartGenerating = function (busy) { btn.disabled = !!busy; };
    call("on_generate_chart").then(function (res) {
      if (!res || res.status !== "ok" || !res.payload) {
        btn.disabled = false; say((res && res.message) || "Could not make the chart");
        return;
      }
      return loadRenderer().then(function () { window.renderExportChart(res.payload); });
    }).catch(function (e) { btn.disabled = false; say(String(e && e.message || e)); });
  }

  function mount(host, opts) {
    var profile = opts && opts.profile || "obs", wide = !!(opts && opts.panel);
    var own = profile === "window";      // the window: its skin and look only
    if (!document.getElementById("om-css")) {
      var st = el("style"); st.id = "om-css"; st.textContent = CSS; document.head.appendChild(st);
    }
    var state = null, appSkin = "1", build = "", retry = null;
    host.classList.add("om");
    if (wide) host.classList.add("om-wide");

    function set(key, value) {
      var ch = {}; ch[key] = value;
      if (own) {
        changeSettings(ch).then(function (now) { look = now; appSkin = state.options.skin = value; draw(); }).catch(fail);
        return;
      }
      if (key === "skin" && layoutsOf(value === "app" ? appSkin : value).indexOf(state.options.layout) === -1) ch.layout = "default";
      call("set_obs", [ch, profile]).then(function (o) { state.options = o; draw(); }).catch(fail);
    }
    function fail() {
      state = null;                  // one retry at a time, however long it takes
      if (pvFrame) { pvFrame.remove(); pvFrame = null; }
      host.textContent = "";
      host.appendChild(el("p", "om-e", "DanOverlay is closed, or OBS / tosu are off in it. This menu comes back by itself."));
      clearTimeout(retry);
      retry = setTimeout(load, 3000);
    }
    function segment(key) {
      var box = el("div"), seg = el("div", "om-s"), names = TEXT[key][1], cur = state.options[key];
      var skin = state.options.skin === "app" ? appSkin : state.options.skin;
      var list = key === "layout" ? layoutsOf(skin) : state.choices[key];
      if (list.length < 2) return null;
      if (list.indexOf(cur) === -1) cur = list[0];
      box.appendChild(el("span", "om-l", TEXT[key][0]));
      seg.setAttribute("role", "group"); seg.setAttribute("aria-label", TEXT[key][0]);
      list.forEach(function (v) {
        var b = el("button", "", names[v][0]);
        b.type = "button"; b.title = names[v][1] || "";
        b.setAttribute("aria-pressed", String(v === cur)); b.setAttribute("data-k", key + v);
        b.onclick = function () { set(key, v); };
        seg.appendChild(b);
      });
      box.appendChild(seg);
      if (names[cur] && names[cur][1]) box.appendChild(el("p", "om-h", names[cur][1]));
      return box;
    }
    // The overlay's own settings for the skin OBS shows (the window uses the
    // same ones): saved a moment after the last move, every page follows.
    var look = null, lookTimer = null, lookChanged = {};
    function saveLook(key) {
      lookChanged[key] = look[key];
      clearTimeout(lookTimer);
      lookTimer = setTimeout(function () {
        var changes = lookChanged; lookChanged = {}; lookTimer = null;
        changeSettings(changes).catch(fail);
      }, 250);
    }
    function lookSection(skin) {
      var box = el("div", "om-look"), bars = el("div", "om-cols"), marks = el("div", "om-cols");
      if (!wide) box.appendChild(el("span", "om-l", "Look"));
      LOOK.forEach(function (o) {
        var key = o[0], skins = o[7];
        if (skins && skins.split(" ").indexOf(skin) === -1) return;
        if (o[6] === "map" && state.options.background !== "map") return;
        var value = look[key] === undefined ? o[5] : look[key];
        var row = el("label", "om-row");
        row.appendChild(el("span", "", o[1]));
        if (o[2] === null) {
          var sw = el("button", "om-sw"); sw.type = "button"; sw.setAttribute("role", "switch");
          sw.setAttribute("aria-checked", String(!!value)); sw.setAttribute("aria-label", o[1]);
          sw.onclick = function () {
            look[key] = sw.getAttribute("aria-checked") !== "true";
            sw.setAttribute("aria-checked", String(look[key])); saveLook(key);
          };
          row.appendChild(sw);
        } else {
          var out = el("output", "", String(Math.round(value)));
          var range = el("input"); range.type = "range";
          range.min = o[2]; range.max = o[3]; range.step = o[4]; range.value = value;
          var fill = function () { range.style.setProperty("--p", ((range.value - o[2]) / (o[3] - o[2]) * 100) + "%"); };
          fill();
          range.oninput = function () { look[key] = Number(range.value); out.textContent = String(Math.round(range.value)); fill(); saveLook(key); };
          row.appendChild(out); row.appendChild(range);
        }
        (!wide ? box : o[2] === null ? marks : bars).appendChild(row);
      });
      if (wide) { box.appendChild(bars); box.appendChild(marks); }
      else box.appendChild(el("p", "om-h", "The same settings as the window's."));
      return box;
    }

    // What OBS shows, small and live.  Off by default: it is one more copy of
    // the skin running; it also stops while the page is hidden or scrolled away.
    // It is made once and kept: the page inside follows the menu by itself
    // (shim.js, "obs_updated"), and a frame made anew flashed white.
    var PV_W = 800, PV_H = 450;          // a 16:9 source, so Locked and Free differ
    var pv = el("div", "om-pv"), pvTop = el("div", "om-pv-top"), pvSwitch = el("button", "om-sw");
    var pvBox = el("div", "om-box"), pvNote = el("p", "om-h", wide ? "" : profile === "tosu"
      ? "As tosu shows it in an " + PV_W + " × " + PV_H + " overlay box."
      : "As OBS shows it in a " + PV_W + " × " + PV_H + " source.");
    var pvFrame = null, pvSeen = true;
    pvTop.appendChild(el("span", "om-l", "Live preview"));
    pvSwitch.type = "button"; pvSwitch.setAttribute("role", "switch"); pvSwitch.setAttribute("aria-label", "Live preview");
    // the panel keeps its own switch, on from the start: only the open tab's runs
    function previewOn() {
      if (!wide) return !!state.options.preview;
      try { return localStorage.getItem("dan_preview") !== "off"; } catch (_) { return true; }
    }
    pvSwitch.onclick = function () {
      if (!wide) { set("preview", !state.options.preview); return; }
      try { localStorage.setItem("dan_preview", previewOn() ? "off" : "on"); } catch (_) { }
      syncPreview();
    };
    pvTop.appendChild(pvSwitch); pv.appendChild(pvTop);
    pvBox.style.aspectRatio = PV_W + " / " + PV_H;
    pv.appendChild(pvBox); pv.appendChild(pvNote);
    function fitPreview() { if (pvFrame) pvFrame.style.transform = "scale(" + (pvBox.clientWidth / PV_W) + ")"; }
    window.addEventListener("resize", fitPreview);
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (es) { pvSeen = es[0].isIntersecting; fitPreview(); runPreview(); }).observe(pvBox);
    }
    function syncPreview() {
      var on = previewOn();
      pvSwitch.setAttribute("aria-checked", String(on));
      pvBox.hidden = !on; pvNote.hidden = !on && !wide;
      if (on && !pvFrame) {
        pvFrame = el("iframe"); pvFrame.title = "Preview of what " + (profile === "tosu" ? "tosu" : "OBS") + " shows";
        pvFrame.setAttribute("allowtransparency", "true");
        pvFrame.style.width = PV_W + "px"; pvFrame.style.height = PV_H + "px";
        pvFrame.style.opacity = "0";            // shown once its first page has painted
        pvFrame.onload = function () { if (pvFrame && pvFrame.getAttribute("src") !== "about:blank") setTimeout(function () { if (pvFrame) pvFrame.style.opacity = "1"; }, 250); };
        pvBox.appendChild(pvFrame);
        requestAnimationFrame(fitPreview);
      } else if (!on && pvFrame) {
        pvFrame.remove(); pvFrame = null;
      }
      runPreview();
    }
    function runPreview() {
      if (!pvFrame) return;
      var want = pvSeen && host.offsetParent && !document.hidden ? "/" + profile + "?preview=1" : "about:blank";
      if (pvFrame.getAttribute("src") !== want) { pvFrame.style.opacity = "0"; pvFrame.setAttribute("src", want); }
    }
    document.addEventListener("visibilitychange", runPreview);

    function sourceSize(skin) {
      var all = (state.sizes || {})[skin] || {}, names = DIMS[state.options.layout] || DIMS["default"];
      for (var i = 0; i < names.length; i++) if (all[names[i]]) return all[names[i]];
      var k = Object.keys(all)[0];
      return k ? all[k] : null;
    }
    function sizeHint(skin) {
      var size = sourceSize(skin), p = el("p", "om-h");
      if (size) {
        p.appendChild(document.createTextNode("This skin is "));
        p.appendChild(el("b", "", size[0] + " × " + size[1]));
        p.appendChild(document.createTextNode(profile === "tosu"
          ? ". Give tosu's overlay box that size, or any size with the same shape, and Locked fills it with nothing left over."
          : ". Give the OBS source that size, or any size with the same shape, and Locked fills it with nothing left over."));
      }
      return p;
    }

    // Skins by picture (skins/N.webp), the newest first
    var tiles = null;
    function skinGrid() {
      var box = el("div"), grid = el("div", "om-grid");
      tiles = {};
      box.appendChild(el("span", "om-l", "Skin"));
      grid.setAttribute("role", "group"); grid.setAttribute("aria-label", "Skin");
      (own ? [] : [["app", "Same as the window"]]).concat(state.skins.slice().sort(function (a, b) { return b[0] - a[0]; })).forEach(function (s) {
        var b = el("button", "om-skin"), pic = el("i"), img = el("img");
        b.type = "button"; img.alt = ""; img.decoding = "async";
        pic.appendChild(img); b.appendChild(pic);
        b.appendChild(el("span", "", s[1] || "Skin " + s[0]));
        b.onclick = function () { set("skin", s[0]); };
        tiles[s[0]] = { b: b, img: img }; grid.appendChild(b);
      });
      box.appendChild(grid);
      return box;
    }
    function markSkins() {
      Object.keys(tiles).forEach(function (k) {
        var src = "/__compat/skins/" + (k === "app" ? appSkin : k) + ".webp";
        if (tiles[k].img.getAttribute("src") !== src) tiles[k].img.setAttribute("src", src);
        tiles[k].b.setAttribute("aria-pressed", String(k === state.options.skin));
      });
    }
    function nameOf(skin) {
      for (var i = 0; i < state.skins.length; i++) if (state.skins[i][0] === skin) return state.skins[i][1] || "Skin " + skin;
      return "this skin";
    }
    var fine = el("details", "om-fine"), main = el("div", "om-main"), skinsBox = null;
    (function () {
      var s = el("summary", "", "Fine-tune");
      s.appendChild(el("small", "", "Sizes, blur and effects. Shared by the window, OBS and tosu."));
      fine.appendChild(s);
    })();
    function drawWide() {
      var held = host.contains(document.activeElement) && document.activeElement.getAttribute("data-k");
      if (!host.contains(fine)) {
        host.textContent = ""; main.textContent = "";
        skinsBox = skinGrid();
        main.appendChild(pv); main.appendChild(top);
        if (!own) host.appendChild(main);
        host.appendChild(skinsBox); fine.appendChild(lookBox); host.appendChild(fine);
      }
      var skin = state.options.skin === "app" ? appSkin : state.options.skin;
      top.textContent = ""; lookBox.textContent = "";
      markSkins();
      if (!own) {
        ["background", "show", "layout", "scale"].forEach(function (k) { var s = segment(k); if (s) top.appendChild(s); });
        if (held) { var again = top.querySelector('[data-k="' + held + '"]'); if (again) again.focus(); }
        var size = sourceSize(skin);
        pvNote.textContent = PV_W + " × " + PV_H + " fits every skin." + (size ? " " + nameOf(skin) + " alone is " + size[0] + " × " + size[1] + "." : "");
        syncPreview();
      }
      if (look) lookBox.appendChild(lookSection(skin));
    }

    var top = el("div", "om"), lookBox = el("div"), chart = el("div", "om-chart");
    (function () {
      var btn = el("button", "om-btn", "Make the chart"), note = el("p", "om-h",
        "The PNG of the selected map, as the G key makes it in the window: saved in DanOverlay Charts on your desktop.");
      btn.type = "button";
      btn.onclick = function () { makeChart(btn, note); };
      chart.appendChild(el("span", "om-l", "Chart"));
      chart.appendChild(btn); chart.appendChild(note);
    })();
    function draw() {
      if (wide) { drawWide(); return; }
      if (!host.contains(pv)) {            // after "DanOverlay is closed" the parts come back
        host.textContent = "";
        host.appendChild(top); host.appendChild(pv); host.appendChild(lookBox); host.appendChild(chart);
      }
      top.textContent = ""; lookBox.textContent = "";
      var box = el("label"), sel = el("select");
      box.appendChild(el("span", "om-l", "Skin"));
      [["app", ""]].concat(state.skins).forEach(function (s) {
        var o = el("option", "", s[0] === "app" ? "Same as DanOverlay" : s[0] + " · " + (s[1] || "Skin " + s[0]));
        o.value = s[0]; o.selected = s[0] === state.options.skin; sel.appendChild(o);
      });
      sel.onchange = function () { set("skin", sel.value); };
      box.appendChild(sel); top.appendChild(box);
      ["background", "layout", "scale"].forEach(function (k) { var s = segment(k); if (s) top.appendChild(s); });
      var skin = state.options.skin === "app" ? appSkin : state.options.skin;
      top.lastChild.appendChild(sizeHint(skin));
      var show = segment("show");
      if (show) top.appendChild(show);
      syncPreview();
      if (look) lookBox.appendChild(lookSection(skin));
    }
    function ask() {
      return Promise.all([call("get_obs", [own ? "obs" : profile]),
        fetch("/api/status", { cache: "no-store" }).then(function (r) { return r.json(); }), readSettings()]).then(function (r) {
        // the window has one choice here, its skin; its look settings all apply
        if (own) r[0].options = { skin: String(r[1].skin || "1"), background: "map" };
        return r;
      });
    }
    function load() {
      ask().then(function (r) {
        look = r[2];
        if (build && r[1].build !== build) { location.reload(); return; }   // updated meanwhile
        state = r[0]; build = r[1].build || ""; appSkin = String(r[1].skin || "1"); draw(); }).catch(fail);
    }
    load();
    // changed somewhere else (another menu, or the window itself)
    function follow() {
      if (!state || document.hidden || !host.offsetParent || host.contains(document.activeElement) && document.activeElement.tagName === "SELECT") return;
      ask().then(function (r) {
        // DanOverlay was updated while this page was open
        if (build && r[1].build && r[1].build !== build) { location.reload(); return; }
        if (lookTimer) return;             // a slider is being moved here
        var skin = String(r[1].skin || "1"), other = JSON.stringify(r[2]) !== JSON.stringify(look);
        look = r[2];
        if (JSON.stringify(r[0].options) !== JSON.stringify(state.options) || skin !== appSkin ||
            other && !lookBox.contains(document.activeElement)) { state = r[0]; appSkin = skin; draw(); }
      }).catch(fail);
    }
    setInterval(follow, 4000);
    return { refresh: follow };
  }
  window.ObsMenu = { mount: mount, call: call, makeChart: makeChart, readSettings: readSettings };
})();
