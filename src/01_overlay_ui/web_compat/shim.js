/* shim.js — runs the unchanged skins in any browser (OBS, tosu, a tab).
 *
 * Injected by web_server.py before anything else on the page.  It provides
 * the same `window.pywebview.api` the desktop window offers, backed by HTTP
 * calls to the local DanOverlay app, and feeds `window.__overlayFromPython`
 * from a Server-Sent Events stream carrying the very same payloads.
 *
 * The page normally runs inside stage.html (?frame=1), which plays the part
 * of the desktop window: window-size and resize-mode calls go to it, so each
 * skin keeps its own dimensions and the free / locked modes of the app.
 *
 * URL options (per page, so two OBS sources can differ):
 *   ?transparent=1     no page / map background
 *   ?transparent=text  text only (the skins' panels and glows removed too)
 *   ?scale=locked      handled by stage.html (fixed aspect, more resolution)
 *   ?obs=1             the /obs page: follows the OBS menu (panel or OBS dock)
 *   ?desk=1            the Linux window (qt_window.py): there is no stage, the
 *                      page is the window and asks it for sizes and "on top"
 */
(function () {
  "use strict";

  var params = new URLSearchParams(window.location.search);
  var transparentArg = (params.get("transparent") || "").toLowerCase();
  var TRANSPARENT_TEXT = /^(text|2|full)$/.test(transparentArg);
  var TRANSPARENT = TRANSPARENT_TEXT || /^(1|true|yes|on|bg)$/.test(transparentArg);
  var LAYOUT_ARG = (params.get("layout") || "").toLowerCase();
  var FRAMED = params.get("frame") === "1" && window.parent !== window;
  var DESK = params.get("desk") === "1" && window.parent === window;
  function desk(ask) {
    return window.__danDesk ? window.__danDesk.then(ask) : Promise.resolve(null);
  }
  // the menu this page follows: "obs" (/obs) or "tosu" (/tosu), else none
  var MENU = params.get("obs") === "1" ? "obs" : (params.get("menu") === "tosu" ? "tosu" : "");

  var SKIN_PAGES = { "1": "/index.html" };
  for (var n = 2; n <= 15; n++) SKIN_PAGES[String(n)] = "/ui-" + n + "/index.html";

  function call(name, args) {
    return fetch("/api/call/" + encodeURIComponent(name), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(args || []),
      cache: "no-store",
    }).then(function (r) {
      return r.json().then(function (body) {
        if (!r.ok) throw new Error(body && body.error ? body.error : ("HTTP " + r.status));
        return body.result;
      });
    });
  }

  function resolved(value) { return Promise.resolve(value); }

  // Messages to stage.html, the page that plays the desktop window.
  function toStage(msg) {
    if (FRAMED) {
      try { window.parent.postMessage(msg, window.location.origin); } catch (_) { }
    }
  }

  // Go to another skin with the same options, replacing the whole stage.
  function goToSkin(skinId) {
    var page = SKIN_PAGES[String(skinId)] || SKIN_PAGES["1"];
    var q = new URLSearchParams(window.location.search);
    if (!DESK) q.delete("frame");
    var qs = q.toString();
    // Always target the direct parent (stage.html on this origin), never window.top:
    // inside tosu, window.top is tosu's own loader page on port 24050.
    var target = FRAMED ? window.parent : window;
    if (DESK) {                       // the window takes the new skin's size first
      call("get_skin_dimensions").then(function (d) {
        var l = d.skins[String(skinId)].layouts, v = (l.collapsed || l.complete || l["default"] || l.compact).viewport;
        return desk(function (w) { w.resize(v.w, v.h); });
      }).catch(function () { }).then(function () { window.location.href = page + (qs ? "?" + qs : ""); });
      return;
    }
    target.location.href = page + (qs ? "?" + qs : "");
  }

  // ── chart export: the payload comes back in the HTTP answer ──────────────
  var rendererLoading = null;
  function loadRenderer() {
    if (typeof window.renderExportChart === "function") return resolved();
    if (!rendererLoading) {
      rendererLoading = new Promise(function (ok, fail) {
        var s = document.createElement("script");
        s.src = "/graph/chart_renderer.js";
        s.onload = ok;
        s.onerror = fail;
        document.head.appendChild(s);
      });
    }
    return rendererLoading;
  }

  var api = {
    load_settings: function () { return call("load_settings"); },
    save_settings: function (json) { return call("save_settings", [json]); },
    get_skin_dimensions: function () { return call("get_skin_dimensions"); },
    // the setup page's small preview does not keep the 128-band spectrum busy
    get_map_picture: function (w, h) { return call("get_map_picture", [w, h]); },
    want_spectrum: function (kind) { return params.get("preview") === "1" ? resolved(false) : call("want_spectrum", kind ? [kind] : []); },
    want_hits: function (on) { return params.get("preview") === "1" ? resolved(false) : call("want_hits", [on !== false]); },
    want_levels: function (part) { return params.get("preview") === "1" ? resolved(false) : call("want_levels", [part !== false]); },
    check_osu_running: function () { return call("check_osu_running"); },
    log_js_error: function (msg) { return call("log_js_error", [String(msg)]); },
    get_update_state: function () { return call("get_update_state"); },
    check_for_updates: function (manual) { return call("check_for_updates", [manual !== false]); },
    start_update_download: function () { return call("start_update_download"); },
    cancel_update_download: function () { return call("cancel_update_download"); },
    skip_update_version: function (ver) { return call("skip_update_version", [String(ver || "")]); },
    set_update_prefs: function (changes) { return call("set_update_prefs", [changes || {}]); },
    get_run_mode: function () { return call("get_run_mode"); },
    set_run_mode: function (mode) { return call("set_run_mode", [String(mode)]); },
    open_control_panel: function () { return call("open_control_panel"); },
    open_release_page: function (url) { return call("open_release_page", [String(url || "")]); },
    save_chart: function (b64, name) { return call("save_chart", [b64, name]); },
    on_generate_chart: function () {
      return call("on_generate_chart").then(function (res) {
        if (res && res.status === "ok" && res.payload) {
          var payload = res.payload;
          setTimeout(function () {
            loadRenderer().then(function () {
              window.__chartPayload = payload;
              window.renderExportChart(window.__chartPayload);
            }).catch(function (e) { console.error("[compat] chart renderer", e); });
          }, 50);
        }
        return res ? { status: res.status, message: res.message } : res;
      });
    },
    switch_skin: function (skinId) {
      // A skin picked by hand: on a page that follows a menu it is saved in
      // that menu; otherwise the stage tells tosu, so every copy of the
      // overlay (in-game, dashboard, Interact) changes with it.
      if (MENU) call("set_obs", [{ skin: String(skinId) }, MENU]).catch(function () { });
      else toStage({ compat: "user-skin", skin: String(skinId) });
      setTimeout(function () { goToSkin(skinId); }, 50);
      return resolved(null);
    },
    // Window management: the stage is the window.  Sizes are client sizes,
    // as in the desktop app (skin_dimensions.json "viewport").
    set_window_size: function (w, h) {
      var nw = Number(w), nh = Number(h);
      setTimeout(function () {
        var cfg = document.getElementById("cfgOverlay");
        var isModal = !!(cfg && (cfg.classList.contains("is-open") || cfg.classList.contains("open") || cfg.getAttribute("aria-hidden") === "false"));
        toStage({
          compat: "size",
          w: nw,
          h: nh,
          modal: isModal,
          locked: typeof _resizeMode !== "undefined" && _resizeMode === "locked"
        });
        // overlay.js resets documentElement.style.zoom right before calling
        // set_window_size on bridge-init; re-apply locked zoom if already locked.
        if (typeof _resizeMode !== "undefined" && _resizeMode === "locked" && typeof adaptZoom === "function") {
          setTimeout(function () { adaptZoom(); }, 30);
        }
      }, 0);
      return resolved(null);
    },
    set_window_size_outer: function (w, h) {
      toStage({ compat: "size", w: Number(w), h: Number(h) });
      if (typeof _resizeMode !== "undefined" && _resizeMode === "locked" && typeof adaptZoom === "function") {
        setTimeout(function () { adaptZoom(); }, 0);
      }
      return resolved(null);
    },
    set_resize_mode: function (mode) {
      var m = String(mode);
      toStage({ compat: "mode", mode: m });
      if (m === "locked" && typeof adaptZoom === "function") {
        setTimeout(function () { adaptZoom(); }, 40);
      }
      return resolved(null);
    },
    reset_window_size: function () {
      toStage({ compat: "reset" });
      return resolved(null);
    },
    toggle_overlay_pin: function () { return resolved(false); },
    get_window_height: function () { return resolved(window.innerHeight); },
    get_window_width: function () { return resolved(window.innerWidth); },
  };

  if (DESK) {
    // Qt's sizes are the page's own already, whatever the screen's scale
    api.set_window_size = api.set_window_size_outer = function (w, h, _scale, whole, leastW, leastH) {
      return desk(function (d) {
        if (leastW > 0 && leastH > 0) d.setLeast(Math.round(leastW), Math.round(leastH));
        d.resize(Math.round(Number(w)) || -1, Math.round(Number(h)) || -1);
      });
    };
    api.set_resize_mode = function (mode) {
      // the sizes here have no title bar in them, so the ratio is the content's
      var r = typeof _lockedBaseWidth === "number" && _lockedBaseHeight > 0 ? _lockedBaseWidth / _lockedBaseHeight : 0;
      return desk(function (d) { d.setMode(String(mode), r); });
    };
    api.window_size_of = function (skin) { return call("window_size_of", [String(skin)]); };
    api.keep_window_size = function (skin, w, h, zoom) { return call("keep_window_size", [String(skin), w || 0, h || 0, zoom || 1]); };
    api.report_action = function (name) { return call("report_action", [String(name)]); };
    api.reset_window_size = function () { return desk(function (d) { d.setMode("free", 0); d.resize(700, 320); }); };
    api.toggle_overlay_pin = function () {
      return desk(function (d) { return new Promise(function (ok) { d.togglePin(ok); }); });
    };
  }

  // the Linux window shows updates and error reports itself, like the Windows one
  window.pywebview = { api: api, __compat: !DESK };
  if (params.get("preview") === "1") document.documentElement.style.colorScheme = "dark";   // see stage.html
  if (!DESK) document.documentElement.classList.add("compat-browser");
  if (!DESK) (function () {
    var css = document.createElement("link");
    css.rel = "stylesheet";
    css.href = "/__compat/browser.css";
    document.head.appendChild(css);
  })();
  // A reload asked by the tosu loader (a setting changed): no intro screens.
  if (params.get("skipintro") === "1") {
    try { localStorage.setItem("danOverlay_skipIntro", "1"); } catch (_) { }
  }

  // ── locked / unlock / zoom reset / layout messages from stage.html ────────
  // the format asked in the address: applied without its "Layout: ..." notice,
  // which would show on stream every time OBS opens the page
  function cycleQuietly() {
    _cycleLayout();
    try { ui.toast.classList.remove("visible"); } catch (_) { }
  }
  function applyRequestedLayout() {
    if (!LAYOUT_ARG || LAYOUT_ARG === "default") return;
    try {
      var sid = currentSkinId();
      if (sid === "4" || sid === "5" || sid === "6" || sid === "8") {
        var panel = document.getElementById("overlay") || document.getElementById("danPanel");
        if (!panel) return;
        var wantExp = LAYOUT_ARG === "expanded";
        var isExp = panel.classList.contains("is-expanded") || panel.classList.contains("expanded");
        if (wantExp !== isExp && typeof _cycleLayout === "function") {
          cycleQuietly();
        }
      } else if (sid === "10" || sid === "11" || sid === "12" || sid === "13" || sid === "14") {
        var hud = document.querySelector(".proposal-hud");
        if (!hud) return;
        var wantHudExp = LAYOUT_ARG === "expanded";
        var isHudExp = hud.classList.contains("expanded");
        if (wantHudExp !== isHudExp && typeof _cycleLayout === "function") {
          cycleQuietly();
        }
      } else if (sid === "1" || sid === "3" || sid === "9") {
        var mapped = LAYOUT_ARG === "expanded" ? "complete"
          : (LAYOUT_ARG === "collapsed" ? "compact" : LAYOUT_ARG);
        if ((mapped === "complete" || mapped === "simplified" || mapped === "compact")
            && typeof _applyLayoutMode === "function") {
          // eslint-disable-next-line no-global-assign
          _layoutMode = mapped;
          _applyLayoutMode(false);
        }
      }
    } catch (e) {
      console.error("[compat] layout", e);
    }
  }

  function resetCanonicalZoom() {
    try {
      if (typeof _syncLockedBaseForCurrentSkin === "function" && typeof _applyZoom === "function") {
        var info = _syncLockedBaseForCurrentSkin(false);
        if (info && typeof info.canonicalZoom === "number") {
          _applyZoom(info.canonicalZoom);
        }
      }
    } catch (_) { }
  }

  window.addEventListener("message", function (ev) {
    if (!FRAMED || ev.source !== window.parent || !ev.data || !ev.data.compat) return;
    var kind = ev.data.compat;
    if (kind === "sync_zoom") {
      try {
        if (typeof _resizeMode !== "undefined" && _resizeMode === "locked" && typeof adaptZoom === "function") {
          adaptZoom();
        }
      } catch (e) {
        console.error("[compat] sync_zoom", e);
      }
    } else if (kind === "lock") {
      try {
        /* global _syncLockedBaseForCurrentSkin, adaptZoom, _updateHintLabel */
        if (typeof _syncLockedBaseForCurrentSkin === "function" && typeof adaptZoom === "function") {
          _syncLockedBaseForCurrentSkin(false);
          // eslint-disable-next-line no-global-assign
          _resizeMode = "locked";
          if (typeof _updateHintLabel === "function") _updateHintLabel();
          // auto: asked by the stage itself, not a choice to pass on to tosu
          toStage({ compat: "mode", mode: "locked", auto: true });
          adaptZoom();
          setTimeout(function () { adaptZoom(); }, 40);
        }
      } catch (e) {
        console.error("[compat] lock", e);
      }
    } else if (kind === "unlock") {
      try {
        // eslint-disable-next-line no-global-assign
        _resizeMode = "free";
        if (typeof _updateHintLabel === "function") _updateHintLabel();
        resetCanonicalZoom();
      } catch (e) {
        console.error("[compat] unlock", e);
      }
    } else if (kind === "reset_zoom") {
      resetCanonicalZoom();
    }
  });

  // ── transparent background ───────────────────────────────────────────────
  if (TRANSPARENT) {
    document.documentElement.classList.add("compat-transparent");
    if (TRANSPARENT_TEXT) document.documentElement.classList.add("compat-transparent-text");
    var link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = "/__compat/transparent.css";
    document.head.appendChild(link);
  }

  // ── data stream ──────────────────────────────────────────────────────────
  // overlay.js exposes its receiver as soon as it loads, but runs boot() only
  // after reading the settings.  boot() resets the intro screens and the map
  // ticker, so anything delivered before it would be wiped.  In the window
  // the data happens to arrive later; here it arrives in milliseconds, so the
  // stream is held until boot() has run (or 6 s, whichever comes first).
  var receiver = null;
  var booted = false;
  var backlog = [];

  function currentReceiver() {
    return typeof receiver === "function" ? receiver : window.__overlayFromPython;
  }

  function flush() {
    if (!booted || typeof currentReceiver() !== "function") return;
    var queued = backlog;
    backlog = [];
    queued.forEach(deliver);
  }

  var stageReadyQueued = false;
  var stageLoaded = document.readyState === "complete";
  function maybeAnnounceStage() {
    if (!stageReadyQueued || !stageLoaded || !booted) return;
    stageReadyQueued = false;
    setTimeout(function () {
      applyRequestedLayout();
      toStage({ compat: "ready" });
    }, 320);
  }

  function wrapBoot() {
    var original = window.boot;
    if (typeof original !== "function" || original.__compatWrapped) return;
    var wrapped = function () {
      var out = original.apply(this, arguments);
      booted = true;
      setTimeout(flush, 0);
      maybeAnnounceStage();
      return out;
    };
    wrapped.__compatWrapped = true;
    window.boot = wrapped;
  }

  try {
    Object.defineProperty(window, "__overlayFromPython", {
      configurable: true,
      get: function () { return receiver; },
      // overlay.js assigns its receiver while loading: boot() exists by then
      // (function declarations are hoisted), so it can be wrapped right here.
      set: function (fn) { receiver = fn; wrapBoot(); flush(); },
    });
  } catch (_) {
    booted = true;  // cannot observe: deliver as soon as the receiver exists
  }
  setTimeout(function () { booted = true; flush(); maybeAnnounceStage(); }, 6000);

  // "OBS / tosu off" in the app: the page goes blank until it is on again,
  // instead of leaving an old map on the stream.
  var isOff = false;
  function setOff(off) {
    if (off === isOff) return;
    isOff = off;
    document.documentElement.style.opacity = off ? "0" : "";
    toStage({ compat: "off", off: off });
  }

  // DanOverlay was updated while this page was open: load the new design.
  var build = null;
  function isNewBuild(id) {
    if (!id) return false;
    if (build === null) build = id;
    if (id === build) return false;
    try { localStorage.setItem("danOverlay_skipIntro", "1"); } catch (_) { }
    (FRAMED ? window.parent : window).location.reload();
    return true;
  }

  function deliver(payload) {
    if (payload && payload.type === "server_off") { setOff(true); return; }
    if (payload && payload.type === "bridge-init") {
      setOff(false);
      if (isNewBuild(payload.build)) return;
    }
    if (payload && payload.type === "stage_updated") {
      toStage({ compat: "stage_updated", skin: payload.skin, spec: payload.spec });
      return;
    }
    if (payload && payload.type === "obs_updated") {
      // A menu of the setup page changed: the pages that follow it (/obs, or
      // /tosu in the tosu overlay) open their address again with the new choices
      if (MENU && MENU === (payload.profile || "obs")) {
        try { localStorage.setItem("danOverlay_skipIntro", "1"); } catch (_) { }
        (FRAMED ? window.parent : window).location.replace("/" + MENU + (params.get("preview") === "1" ? "?preview=1" : ""));
      }
      return;
    }
    if (payload && payload.type === "settings_updated" && payload.settings && FOLLOW) {
      var want = String(payload.settings.skin || "");
      if (SKIN_PAGES[want] && want !== currentSkinId()) {
        try { localStorage.setItem("danOverlay_skipIntro", "1"); } catch (_) { }
        goToSkin(want);
        return;
      }
    }
    var fn = currentReceiver();
    if (booted && typeof fn === "function") {
      try { fn(payload); } catch (e) { console.error("[compat]", e); }
    } else {
      backlog.push(payload);
    }
  }

  var source = null;
  var downTimer = null;
  function open() {
    // where this page is, for the control panel's "Showing now"
    var place = params.get("preview") === "1" ? "preview" : MENU || (params.get("tosu") === "1" ? "tosu" : "");
    source = new EventSource("/events" + (place ? "?from=" + place : ""));
    source.onopen = function () {
      if (downTimer) { clearTimeout(downTimer); downTimer = null; }
    };
    source.onmessage = function (ev) {
      try { deliver(JSON.parse(ev.data)); } catch (e) { console.error("[compat] bad payload", e); }
    };
    source.onerror = function () {
      // EventSource reconnects by itself; tell the page only if it stays down.
      if (!downTimer) {
        downTimer = setTimeout(function () {
          deliver({ type: "state", state: "waiting_tosu", message: "Waiting for DanOverlay..." });
        }, 3000);
      }
    };
  }

  // ── "/" pages follow the skin chosen in the app (window, panel or tab) ─────
  var FOLLOW = params.get("follow") === "1";
  function currentSkinId() {
    var m = /\/ui-(\d+)\//.exec(window.location.pathname);
    return m ? m[1] : "1";
  }
  function watchSkin() {
    fetch("/api/status", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (st) {
        var want = String(st && st.skin || "1");
        if (SKIN_PAGES[want] && want !== currentSkinId()) {
          try { localStorage.setItem("danOverlay_skipIntro", "1"); } catch (_) { }
          goToSkin(want);
        }
      })
      .catch(function () { })
      .then(function () { setTimeout(watchSkin, 3000); });
  }

  function ready() {
    try { window.dispatchEvent(new Event("pywebviewready")); } catch (_) { }
    open();
    if (FOLLOW) setTimeout(watchSkin, 3000);
    // Tell the stage the skin is up once both page load and overlay.js boot() ran.
    stageReadyQueued = true;
    if (stageLoaded) {
      maybeAnnounceStage();
    } else {
      window.addEventListener("load", function () {
        stageLoaded = true;
        maybeAnnounceStage();
      });
    }
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", ready);
  } else {
    ready();
  }
})();
