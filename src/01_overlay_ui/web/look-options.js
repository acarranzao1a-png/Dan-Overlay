/* The look settings and the skins each one works in, checked skin by skin
 * (every option moved from end to end, and the picture compared).  The settings
 * of the window (overlay.js) and the menus of OBS, tosu and the control panel
 * (web_compat/obs-menu.js) are both made from this list: an option is only
 * shown where it does something.
 *
 *   key, label, min, max, step, value it starts with, skins, more
 *
 * A switch has null as min, max and step; a choice too, and more.choices: [[value, label]].  A skin with a "w" ("5w") has the
 * option in its wide format only.  more.map: it needs the map's picture (not
 * shown for "Text only");  more.hint: a line under the label;  more.size: it is
 * a size, [a, b] for a + b * value, that can move together with the skin's others;
 * more.needs: the switch it is a part of (with that one off it does nothing). */
(function (root) {
  "use strict";
  var GREEK = "Shown from Alpha Dan up and in the other modes";
  var ROWS = [
    ["blur", "Background blur", 0, 100, 0.5, 40, "1 2 3 4 5w 6 9 13 14", { map: 1 }],
    ["brightness", "Background brightness", 0, 100, 0.5, 82.35, "1 2 3 4 5w 6 9 13 14", { map: 1 }],
    ["logoSize", "Logo size", 0, 100, 1, 50, "1 2 3", { hint: GREEK, size: [100, 4] }],
    ["logoOpacity", "Logo opacity", 0, 100, 1, 14, "1 2 3", { hint: GREEK }],
    ["danScale", "Dan size", 0, 100, 1, 50, "1", { size: [50, 1] }],
    ["broadcastBorderBright", "Border brightness", 0, 100, 1, 75, "5"],
    ["broadcastBorderThick", "Border thickness", 0, 20, 1, 1, "5"],
    // skin 15 has its own: the others' values are made for a small window
    ["j2Logo", "Logo size (%)", 50, 150, 1, 100, "15", { size: [0, 1] }],
    ["j2Msd", "MSD size (%)", 50, 150, 1, 100, "15", { size: [0, 1] }],
    ["j2Dan", "Dan size (%)", 50, 150, 1, 100, "15", { size: [0, 1] }],
    ["j2Tier", "Tier size (%)", 50, 150, 1, 100, "15", { size: [0, 1] }],
    ["j2Opacity", "Logo opacity", 0, 100, 1, 74, "15"],
    ["j2Blur", "Background blur", 0, 100, 1, 0, "15", { map: 1 }],
    ["j2Bright", "Background brightness", 0, 100, 1, 100, "15", { map: 1 }],
    ["j2Pulse", "Logo pulse", null, null, null, false, "15", { music: 1 }],
    ["j2PulseBg", "Background pulse", null, null, null, false, "15", { music: 1, map: 1 }],
    ["j2Drop", "Drop effect", null, null, null, "off", "15", { music: 1, hint: "What the picture does where the song drops", choices: [["off", "Off"], ["prism", "Prism"], ["melt", "Melt"], ["glass", "Glass"]] }],
    ["j2Marathon", "Marathon mode", null, null, null, true, "15", { hint: "While playing a marathon: your accuracy and a ring with its songs; at the end, the total and each song" }],
    ["kForm", "Format", null, null, null, "dan", "16", { format: 1, hint: "L goes through them", choices: [["icon", "Only the picture", "Picture"], ["dan", "With the dan", "Dan"], ["full", "Complete"], ["words", "Only words", "Words"]] }],
    ["kFrame", "Song on the border", null, null, null, true, "16", { hint: "The border lights up as the song goes, with a sign at each pause" }],
    ["kBright", "Background brightness", 0, 100, 1, 100, "16", { map: 1 }],
    ["showGraph", "Density graph", null, null, null, true, "14"],
    ["resultFx", "Results screen", null, null, null, true, "1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16", { hint: "How it went, at the end of each map" }],
    ["resultPerf", "Estimated performance", null, null, null, true, "13 14 16", { needs: "resultFx", hint: "On the results screen: the map's dan and the level you played at" }],
    ["livePerf", "Live performance", null, null, null, "whole", "14 16", { hint: "While playing: your accuracy added to the dan of the whole map, or of the part played so far", choices: [["off", "Off"], ["whole", "Whole map"], ["part", "Played part"]] }],
    ["accFrom", "Accuracy", null, null, null, "game", "14 16", { hint: "In osu!lazer and with ScoreV2. A clear goes by what the dan courses ask for", choices: [["game", "Same as the game"], ["stable", "Stable (ScoreV1)"]] }],
    ["accShow", "Accuracy in marathons", null, null, null, "stage", "14 16", { hint: "The large number: of the song being played, or of the whole course, as in the game", choices: [["stage", "This stage"], ["total", "Whole course"]] }],
    ["pulseBeat", "Beat pulse", null, null, null, true, "13 14 16"],
    ["pulseBars", "Audio visualizer", null, null, null, true, "13"],
    ["pulseBg", "Background pulse", null, null, null, true, "13 14 16", { map: 1 }],
    ["pulseBgPower", "Background pulse strength", 0, 100, 5, 50, "13 14 15 16", { map: 1, music: 1 }],
    ["dropFx", "Drop effect", null, null, null, true, "13 14 16", { hint: "The card tenses and hits where the song drops" }],
    ["pulseOffset", "Sync offset (ms)", -250, 250, 5, 0, "13 14 15 16", { music: 1 }],
    ["ui6_no_vignette", "Hide vignette background", null, null, null, false, "6"],
    ["ui6_simple_mode", "Solid colors", null, null, null, false, "6"],
    ["ui6_outlines", "Show outlines", null, null, null, false, "6"],
    ["displayMetric", "Difficulty metric", null, null, null, "both", "1 2 3 4w 5w 6w 7 8w 9 10w 11w 12w 13 14 15 16", { window: 1 }],
    ["dpScale", "DP scale", null, null, null, "standard", "1 2 3 4 5 6 8 10 11 12 13 14", { hint: "Only the number: a mid is 12.50, or 12.00 in Leo_Black's", choices: [["standard", "Standard"], ["leoblack", "Leo_Black"]] }],
    ["scale7k", "7K dan scale", null, null, null, "course", "1 2 3 4 5 6 8 9 10 11 12 13 14 15 16", { hint: "The new course is Jinjin's rework, still being made: it adds Aphelion and Aeternium, and moves the others", choices: [["course", "Current course"], ["rework", "New course"]] }],
    ["reduceMotion", "Reduce motion", null, null, null, false, "13 14 15 16"],
  ];
  // The dan scales each engine gives, with a level of each as its sign.  Every page and
  // menu offers them from here (the setting danLadder)
  var LADDERS = [
    ["reform", "Reform", "/images/reform/epsilon.png", "Dan Reform: 1st to 10th, Alpha to Kappa"],
    ["celestial", "Celestial", "/images/celestial/singularity.webp", "Celestial: Beginner to Singularity"],
    ["signicial", "Signicial", "/images/signicial/sig-10.webp", "Dan Signicial: 1st to 10th, Alpha to Theta, with its own logos"],
    ["shoegazer", "Shoegazer", "", "Shoegazer: 1st to 10th, Luminal and Tachyon"],
  ];
  function ladders(engine) { return LADDERS.filter(function (l) { return l[0] !== "shoegazer" || engine === "legacy"; }); }
  function where(row, skin) {
    var list = row[6].split(" ");
    return list.indexOf(String(skin)) !== -1 ? "all" : list.indexOf(skin + "w") !== -1 ? "wide" : "";
  }
  function find(key) { for (var i = 0; i < ROWS.length; i++) if (ROWS[i][0] === key) return ROWS[i]; return null; }
  function sizes(skin) { return ROWS.filter(function (r) { return r[7] && r[7].size && where(r, skin); }); }
  // Moving the size `key` to v, with the ones linked to it (the setting linkedSizes):
  // they keep their proportion to what they were at the start of the move.
  //   from: { key: value } then;  -> { key: value } of all that change
  function resize(skin, from, links, key, v) {
    var out = {}, me = find(key)[7].size, f = (me[0] + me[1] * v) / (me[0] + me[1] * from[key]);
    out[key] = v;
    if (links.indexOf(key) === -1 || !isFinite(f)) return out;
    sizes(skin).forEach(function (r) {
      var s = r[7].size;
      if (r[0] === key || links.indexOf(r[0]) === -1) return;
      out[r[0]] = Math.max(r[2], Math.min(r[3], Math.round(((s[0] + s[1] * from[r[0]]) * f - s[0]) / s[1])));
    });
    return out;
  }
  // the choice of which ones: a button each, and one for all if they are more than two.
  //   make(tag, class, text), links: the ones now, save(links)
  function linker(skin, names, make, links, save) {
    var rows = sizes(skin), box = make("div", names.box), now = links.filter(function (k) { return find(k); }), all = rows.map(function (r) { return r[0]; });
    var mine = function () { return all.filter(function (k) { return now.indexOf(k) !== -1; }); };
    var toggle = function (keys, on) {
      now = now.filter(function (k) { return keys.indexOf(k) === -1; }).concat(on ? keys : []);
      show(); save(now.slice());
    };
    box.setAttribute("role", "group"); box.setAttribute("aria-label", "Sizes that move together");
    var button = function (text, title, keys) {
      var b = make("button", names.chip, text); b.type = "button"; b.title = title;
      b.onclick = function () { toggle(keys, b.getAttribute("aria-pressed") !== "true"); };
      b.keys = keys; box.appendChild(b); return b;
    };
    rows.forEach(function (r) { button(r[1].replace(/ size.*/, ""), "Move the " + r[1].replace(/ \(.*/, "").toLowerCase() + " with the other ones chosen", [r[0]]); });
    if (rows.length > 2) button("All", "Move all the sizes at the same time", all);
    function show() { [].forEach.call(box.children, function (b) { b.setAttribute("aria-pressed", String(b.keys.every(function (k) { return now.indexOf(k) !== -1; }))); }); }
    show();
    return box;
  }
  root.LookOptions = {
    ladders: ladders,
    hasLadders: function (skin) { return String(skin) !== "7"; },        // it only shows the star rating
    sizes: sizes, resize: resize, linker: linker,
    rows: ROWS,
    find: find,
    where: function (key, skin) { var r = find(key); return r ? where(r, skin) : ""; },
    // for a menu: o.map, a map picture shows; o.layout, the format if it is known
    list: function (skin, o) {
      return ROWS.filter(function (r) {
        var more = r[7] || {}, w = where(r, skin);
        return w && !more.window && !(more.map && o && o.map === false) &&
          !(w === "wide" && o && o.layout && o.layout !== "expanded");
      });
    },
  };
})(window);
