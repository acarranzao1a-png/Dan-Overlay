/* obs-menu.js: the menu of the OBS source, used by the setup page and by the
 * OBS dock.  Every choice is saved in the app and the /obs page changes live.
 *
 *   ObsMenu.mount(element)                                                    */
(function () {
  "use strict";
  var TEXT = {
    background: ["Background", {
      transparent: ["Transparent", "The skin with its panel, no map behind"],
      text: ["Text only", "No panel either: only letters and numbers"],
      map: ["Map", "With the map's background"] }],
    layout: ["Format", { "default": ["Normal"], expanded: ["Wide"], simplified: ["Simple"], compact: ["Compact"] }],
    scale: ["Size", {
      free: ["Exact", "The skin's own size"],
      locked: ["Fit", "As big as the source, same proportions"],
      fill: ["Stretch", "Fills the whole source"] }],
  };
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
    ".om-h{min-height:1.3em;margin-top:7px;font-size:.8438rem;line-height:1.35;color:var(--dim)}.om-e{color:var(--err);font-size:.9375rem}";

  function call(name, args) {
    return fetch("/api/call/" + name, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(args || []), cache: "no-store" }).then(function (r) {
      return r.json().then(function (b) { if (!r.ok) throw new Error(b.error || r.status); return b.result; });
    });
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }

  function mount(host) {
    if (!document.getElementById("om-css")) {
      var st = el("style"); st.id = "om-css"; st.textContent = CSS; document.head.appendChild(st);
    }
    var state = null, appSkin = "1", build = "", retry = null;
    host.classList.add("om");

    function set(key, value) {
      var ch = {}; ch[key] = value;
      if (key === "skin" && layoutsOf(value === "app" ? appSkin : value).indexOf(state.options.layout) === -1) ch.layout = "default";
      call("set_obs", [ch]).then(function (o) { state.options = o; draw(); }).catch(fail);
    }
    function fail() {
      state = null;                  // one retry at a time, however long it takes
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
        b.setAttribute("aria-pressed", String(v === cur));
        b.onclick = function () { set(key, v); };
        seg.appendChild(b);
      });
      box.appendChild(seg);
      if (names[cur][1]) box.appendChild(el("p", "om-h", names[cur][1]));
      return box;
    }
    function draw() {
      host.textContent = "";
      var box = el("label"), sel = el("select");
      box.appendChild(el("span", "om-l", "Skin"));
      [["app", ""]].concat(state.skins).forEach(function (s) {
        var o = el("option", "", s[0] === "app" ? "Same as DanOverlay" : s[0] + " · " + (s[1] || "Skin " + s[0]));
        o.value = s[0]; o.selected = s[0] === state.options.skin; sel.appendChild(o);
      });
      sel.onchange = function () { set("skin", sel.value); };
      box.appendChild(sel); host.appendChild(box);
      ["background", "layout", "scale"].forEach(function (k) { var s = segment(k); if (s) host.appendChild(s); });
    }
    function load() {
      Promise.all([call("get_obs"), fetch("/api/status", { cache: "no-store" }).then(function (r) { return r.json(); })])
        .then(function (r) {
          if (build && r[1].build !== build) { location.reload(); return; }   // updated meanwhile
          state = r[0]; build = r[1].build || ""; appSkin = String(r[1].skin || "1"); draw(); }).catch(fail);
    }
    load();
    // changed somewhere else (the other copy of this menu, or the app's skin)
    setInterval(function () {
      if (!state || document.hidden || host.contains(document.activeElement) && document.activeElement.tagName === "SELECT") return;
      Promise.all([call("get_obs"), fetch("/api/status", { cache: "no-store" }).then(function (r) { return r.json(); })]).then(function (r) {
        // DanOverlay was updated while this page was open
        if (build && r[1].build && r[1].build !== build) { location.reload(); return; }
        var skin = String(r[1].skin || "1");
        if (JSON.stringify(r[0].options) !== JSON.stringify(state.options) || skin !== appSkin) { state = r[0]; appSkin = skin; draw(); }
      }).catch(fail);
    }, 4000);
  }
  window.ObsMenu = { mount: mount, call: call };
})();
