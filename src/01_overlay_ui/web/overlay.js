const WS_URL = "ws://localhost:24050/ws";

const DAN_PALETTES = {
  "1st Dan": ["rgb(118,199,255)", "rgb(231,244,255)"],
  "2nd Dan": ["rgb(113,180,255)", "rgb(196,236,255)"],
  "3rd Dan": ["rgb(115,166,255)", "rgb(180,224,255)"],
  "4th Dan": ["rgb(120,155,255)", "rgb(168,205,255)"],
  "5th Dan": ["rgb(139,152,255)", "rgb(211,224,255)"],
  "6th Dan": ["rgb(166,146,255)", "rgb(238,221,255)"],
  "7th Dan": ["rgb(196,143,255)", "rgb(255,226,239)"],
  "8th Dan": ["rgb(235,160,114)", "rgb(255,224,163)"],
  "9th Dan": ["rgb(255,175,99)", "rgb(255,235,170)"],
  "10th Dan": ["rgb(255,199,108)", "rgb(255,248,200)"],
  Alpha: ["rgb(70,60,180)", "rgb(220,65,80)", "rgb(245,225,45)"],
  Beta: ["rgb(255,245,180)", "rgb(255,165,0)"],
  Gamma: ["rgb(255,0,0)", "rgb(0,60,255)", "rgb(0,255,90)"],
  Delta: ["rgb(95,60,125)", "rgb(215,130,50)"],
  Epsilon: ["rgb(215,45,95)", "rgb(30,80,150)", "rgb(245,240,215)"],
  Zeta: ["rgb(240,130,105)", "rgb(130,190,225)"],
  Eta: ["rgb(145,0,0)", "rgb(200,80,70)"],
  Theta: ["rgb(105,5,5)", "rgb(170,65,55)"],
  Iota: ["rgb(75,10,10)", "rgb(145,50,50)"],
  Kappa: ["rgb(125,125,125)", "rgb(190,190,200)"]
};

const PALETTES_7K = {
  "0th Dan": ["rgb(180,185,210)", "rgb(130,135,185)", "rgb(200,210,240)"],
  "1st Dan": ["rgb(0,75,100)", "rgb(0,180,180)", "rgb(100,245,185)"],
  "2nd Dan": ["rgb(160,40,240)", "rgb(255,20,147)", "rgb(40,10,80)"],
  "3rd Dan": ["rgb(100,10,30)", "rgb(220,80,20)", "rgb(255,160,50)"],
  "4th Dan": ["rgb(5,60,45)", "rgb(0,255,120)", "rgb(180,255,50)"],
  "5th Dan": ["rgb(15,15,110)", "rgb(115,20,180)", "rgb(255,40,150)"],
  "6th Dan": ["rgb(140,40,10)", "rgb(255,190,0)", "rgb(255,250,220)"],
  "7th Dan": ["rgb(15,15,20)", "rgb(180,185,200)", "rgb(120,40,255)"],
  "8th Dan": ["rgb(60,5,30)", "rgb(220,10,70)", "rgb(0,240,255)"],
  "9th Dan": ["rgb(10,5,5)", "rgb(255,60,0)", "rgb(255,210,0)"],
  "10th Dan": ["rgb(100,0,220)", "rgb(0,255,150)", "rgb(240,245,255)"],
  "Gamma": ["rgb(0,255,170)", "rgb(10,50,120)", "rgb(180,0,255)"],
  "Azimuth": ["rgb(255,90,0)", "rgb(200,20,60)", "rgb(255,230,150)"],
  "Zenith": ["rgb(240,245,255)", "rgb(100,110,130)", "rgb(0,100,255)"],
  "Stellium": ["rgb(255,0,128)", "rgb(140,50,255)", "rgb(0,255,255)"],
  "Beyond Stellium": ["rgb(255,0,128)", "rgb(140,50,255)", "rgb(0,255,255)"]
};

const DAN_NAMES = Object.keys(DAN_PALETTES).sort((a, b) => b.length - a.length);

// ── Celestial tiers ───────────────────────────────────────────────────────────
const CELESTIAL_PALETTES = {
  "Beginner": ["rgb(138,130,255)", "rgb(200,197,255)"],
  "Intermediate": ["rgb(76,175,80)", "rgb(178,223,180)"],
  "Expert": ["rgb(255,193,7)", "rgb(255,235,150)"],
  "Mastery": ["rgb(255,112,67)", "rgb(255,200,175)"],
  "Ascension": ["rgb(229,57,53)", "rgb(255,160,158)"],
  "Transcendence": ["rgb(171,71,188)", "rgb(230,180,238)"],
  "Singularity": ["rgb(220,220,220)", "rgb(255,255,255)"],
};

const CELESTIAL_PNG = {
  "Beginner": "Beginner",
  "Intermediate": "Intermediate",
  "Expert": "Expert",
  "Mastery": "Mastery",
  "Ascension": "Ascension",
  "Transcendence": "Transcendence",
  "Singularity": "Singularity",
};

const GREEK_PNG = {
  "Alpha": "11-alpha", "Beta": "12-beta", "Gamma": "13-gamma",
  "Delta": "14-delta", "Epsilon": "15-epsilon", "Zeta": "16-zeta",
  "Eta": "17-eta", "Theta": "18-theta", "Iota": "19-iota", "Kappa": "20-kappa",
};

// Signicial Greek symbol images (background for stages XI+)
const SIGNICIAL_PNG = {
  "XI": "Stage11icon",           // Alpha
  "XII": "Stage12icon",          // Beta
  "XIII": "Stage13icon",         // Gamma
  "XIV": "Stage14icon",          // Delta
  "LastStage": "Stage15icon",    // Epsilon
  "ExtraStageI": "EX1icon",      // Zeta
  "ExtraStageII": "EtaIcon",     // Eta
  "ExtraStageIII": "ThetaIcon",  // Theta
};

// ── Signicial stages ──────────────────────────────────────────────────────────
// HSL-based saturation boost helper (for Alpha-Zeta: Reform colors +5% sat)
function _saturateColor(colorStr, deltaPct) {
  const [r, g, b] = parseRGB(colorStr);
  const rn = r / 255, gn = g / 255, bn = b / 255;
  const max = Math.max(rn, gn, bn), min = Math.min(rn, gn, bn), d = max - min;
  let h = 0, s = 0;
  const l = (max + min) / 2;
  if (d > 0) {
    s = d / (1 - Math.abs(2 * l - 1));
    if (max === rn) h = (((gn - bn) / d) % 6) * 60;
    else if (max === gn) h = ((bn - rn) / d + 2) * 60;
    else h = ((rn - gn) / d + 4) * 60;
    if (h < 0) h += 360;
  }
  s = Math.min(1, s + deltaPct / 100);
  const c = (1 - Math.abs(2 * l - 1)) * s;
  const x = c * (1 - Math.abs((h / 60) % 2 - 1));
  const m = l - c / 2;
  let r1 = 0, g1 = 0, b1 = 0;
  const sec = Math.floor(h / 60) % 6;
  if (sec === 0) { r1 = c; g1 = x; b1 = 0; }
  else if (sec === 1) { r1 = x; g1 = c; b1 = 0; }
  else if (sec === 2) { r1 = 0; g1 = c; b1 = x; }
  else if (sec === 3) { r1 = 0; g1 = x; b1 = c; }
  else if (sec === 4) { r1 = x; g1 = 0; b1 = c; }
  else { r1 = c; g1 = 0; b1 = x; }
  return `rgb(${Math.round((r1 + m) * 255)},${Math.round((g1 + m) * 255)},${Math.round((b1 + m) * 255)})`;
}

// Stage I-X: exact colors from the official CSS gradients
// Stage XI-XVI (Alpha-Zeta): taken from their logos
const SIGNICIAL_PALETTES = {
  "I": ["rgb(232,232,232)", "rgb(154,154,154)"],   // Prelude
  "II": ["rgb(165,242,211)", "rgb(0,128,128)"],     // Abnormality
  "III": ["rgb(220,232,245)", "rgb(49,97,139)"],     // Termination
  "IV": ["rgb(217,191,255)", "rgb(74,0,130)"],      // Resuscitation
  "V": ["rgb(255,248,178)", "rgb(214,123,30)"],    // Disturbance
  "VI": ["rgb(186,205,255)", "rgb(56,41,122)"],     // Revitalization
  "VII": ["rgb(255,69,0)", "rgb(255,215,0)", "rgb(50,205,50)", "rgb(0,255,255)"],  // Motivation
  "VIII": ["rgb(92,147,255)", "rgb(20,0,64)"],        // Misfortune
  "IX": ["rgb(255,255,255)", "rgb(92,92,92)"],      // Catastrophe
  "X": ["rgb(255,102,178)", "rgb(139,0,42)"],      // Finale
  // Greek stages: the hues of their logos (signicial_images), more vivid than Reform's
  "XI": ["rgb(125,59,240)", "rgb(255,61,134)", "rgb(255,90,42)", "rgb(255,165,38)"],
  "XII": ["rgb(255,233,46)", "rgb(255,178,28)"],
  "XIII": ["rgb(255,61,110)", "rgb(138,92,255)", "rgb(65,214,176)", "rgb(116,240,124)"],
  "XIV": ["rgb(255,147,38)", "rgb(224,80,124)", "rgb(154,75,240)"],
  "LastStage": ["rgb(255,95,174)", "rgb(255,240,248)", "rgb(108,198,245)", "rgb(58,162,236)"],
  "ExtraStageI": ["rgb(255,134,134)", "rgb(244,143,220)", "rgb(170,144,255)", "rgb(56,222,255)"],
  // Signicial Eta: royal blue → red;  Theta: crimson → cobalt blue.  Their own hues,
  // lighter than on the logos: the name and the marks (+, -) are read on a dark card
  "ExtraStageII": ["rgb(58,118,255)", "rgb(255,52,52)"],
  "ExtraStageIII": ["rgb(240,40,66)", "rgb(88,98,255)"],
};

// ── Shoegazer palettes (12 stages: 1st-10th Dan, Luminal, Tachyon) ──────────
const SHOEGAZER_PALETTES = {
  "1st": ["rgb(255,183,197)", "rgb(135,206,235)"],           // Pastel pink → sky blue
  "2nd": ["rgb(144,238,144)", "rgb(34,139,34)"],            // Light green → forest
  "3rd": ["rgb(180,160,220)", "rgb(75,0,130)"],             // Lavender → indigo
  "4th": ["rgb(255,223,128)", "rgb(204,102,0)"],            // Gold → burnt orange
  "5th": ["rgb(135,206,250)", "rgb(0,51,102)"],             // Light blue → deep navy
  "6th": ["rgb(255,120,120)", "rgb(139,0,0)"],              // Salmon → dark red
  "7th": ["rgb(0,230,230)", "rgb(0,80,80)"],                // Teal → dark teal
  "8th": ["rgb(180,130,255)", "rgb(60,0,100)"],             // Violet → deep purple
  "9th": ["rgb(210,210,210)", "rgb(60,60,60)"],             // Silver → charcoal
  "10th": ["rgb(200,50,80)", "rgb(60,0,20)"],                // Crimson → deep maroon
  "Luminal": ["rgb(220,240,255)", "rgb(100,180,255)", "rgb(200,200,200)"],  // Ethereal white-blue
  "Tachyon": ["rgb(100,120,255)", "rgb(40,0,80)", "rgb(0,0,0)"],            // Deep blue-purple → void
};

// ── LN Course palettes (16 stages: 1st-10th Dan, Yoake-Yokaze) ─────────────
// The colours these levels have on the maps of "4K LN Dan Courses v2":
// [saturated, light], the same as their emblems (tools/skins/make_ln_emblems.py)
const LN_COURSE_PALETTES = {
  "1st": ["rgb(104,176,238)", "rgb(214,238,255)"],
  "2nd": ["rgb(104,176,238)", "rgb(214,238,255)"],
  "3rd": ["rgb(92,200,124)", "rgb(206,255,214)"],
  "4th": ["rgb(92,200,124)", "rgb(206,255,214)"],
  "5th": ["rgb(214,212,84)", "rgb(255,255,196)"],
  "6th": ["rgb(214,212,84)", "rgb(255,255,196)"],
  "7th": ["rgb(255,164,48)", "rgb(255,226,160)"],
  "8th": ["rgb(255,164,48)", "rgb(255,226,160)"],
  "9th": ["rgb(246,52,52)", "rgb(255,172,160)"],
  "10th": ["rgb(246,52,52)", "rgb(255,172,160)"],
  "Yoake": ["rgb(226,206,92)", "rgb(255,250,200)"],
  "Yuugure": ["rgb(255,118,62)", "rgb(255,206,170)"],
  "Yoru": ["rgb(96,112,244)", "rgb(190,200,255)"],
  "Yami": ["rgb(150,152,166)", "rgb(238,240,248)"],
  "Yume": ["rgb(188,84,138)", "rgb(255,190,220)"],
  "Yokaze": ["rgb(166,100,232)", "rgb(228,200,255)"],
};

// ── Sunny Star Rating Color Interpolation (osu! standard) ───────────────────
const STAR_BG_STOPS = [
  { sr: 0.0, color: [170, 170, 170] },
  { sr: 0.9, color: [75, 179, 253] },
  { sr: 2.0, color: [79, 255, 213] },
  { sr: 3.0, color: [211, 245, 87] },
  { sr: 4.0, color: [253, 162, 101] },
  { sr: 5.0, color: [249, 77, 121] },
  { sr: 6.0, color: [182, 76, 193] },
  { sr: 7.0, color: [86, 84, 202] },
  { sr: 8.0, color: [20, 17, 125] },
  { sr: 9.0, color: [0, 0, 0] },
  { sr: 15.0, color: [0, 0, 0] }
];

function getStarBgColor(sr) {
  const n = Number(sr) || 0;
  if (n <= 0) return 'rgb(170, 170, 170)';
  if (n >= 9) return 'rgb(0, 0, 0)';
  for (let i = 0; i < STAR_BG_STOPS.length - 1; i++) {
    const s1 = STAR_BG_STOPS[i];
    const s2 = STAR_BG_STOPS[i + 1];
    if (n >= s1.sr && n <= s2.sr) {
      const t = (n - s1.sr) / (s2.sr - s1.sr);
      const r = Math.round(s1.color[0] + t * (s2.color[0] - s1.color[0]));
      const g = Math.round(s1.color[1] + t * (s2.color[1] - s1.color[1]));
      const b = Math.round(s1.color[2] + t * (s2.color[2] - s1.color[2]));
      return `rgb(${r}, ${g}, ${b})`;
    }
  }
  return 'rgb(0, 0, 0)';
}

function getStarTextColor(sr) {
  const n = Number(sr) || 0;
  if (n < 6.5) return '#000000';
  if (n < 9.0) return '#ffd966';
  if (n < 10.0) return '#f6f05c';
  if (n < 11.0) return '#ff7a69';
  if (n < 12.0) return '#e74a95';
  return '#6563de';
}

const ui = {
  panel: document.getElementById("danPanel") || document.getElementById("overlay"),
  line: document.getElementById("danLine"),
  bg: document.getElementById("danBg"),
  badgeLeft: document.getElementById("badgeLeft"),
  badgeCenter: document.getElementById("badgeCenter"),
  badgeRight: document.getElementById("badgeRight"),
  loadingText: document.getElementById("loadingText"),
  danName: document.getElementById("danName"),
  danSub: document.getElementById("danSub"),
  danGreekBg: document.getElementById("danGreekBg"),
  dpTooltip: document.getElementById("dpTooltip"),
  danDpRow: document.getElementById("danDpRow"),
  danDpValue: document.getElementById("danDpValue"),
  intensityBar: document.getElementById("intensityBar"),
  intensityFill: document.getElementById("intensityFill"),
  intensityThumb: document.getElementById("intensityThumb"),
  chartFamily: document.getElementById("chartFamily"),
  modBadge: document.getElementById("modBadge"),
  metrics: document.getElementById("danMetrics"),
  details: document.getElementById("danDetails"),
  bands: document.getElementById("danBands"),
  density: document.getElementById("danDensity"),
  mapTicker: document.getElementById("mapTicker"),
  statsTicker: document.getElementById("statsTicker"),
  chartBtn: document.getElementById("chartBtn"),
  toast: document.getElementById("toast"),
  progressWrap: document.getElementById("progressWrap"),
  progressBar: document.getElementById("progressBar"),
  progressTime: document.getElementById("progressTime"),
  progressTrack: document.getElementById("progressTrack"),
  progressResult: document.getElementById("progressResult"),
  vizCanvas: document.getElementById("vizCanvas"),
  pausedOverlay: document.getElementById("pausedOverlay"),
  // New compact-bar elements
  mapTitle: document.getElementById("mapTitle"),
  mapTitleWrap: document.getElementById("mapTitleWrap"),
  mapTitleTrack: document.getElementById("mapTitleTrack"),
  mapTitleGhost: document.getElementById("mapTitleGhost"),
  mapArtist: document.getElementById("mapArtist"),
  mapDuration: document.getElementById("mapDuration"),
  mapBpm: document.getElementById("mapBpm"),
  mapOd: document.getElementById("mapOd"),
  mapSr: document.getElementById("mapSr"),
  mapTransition: document.getElementById("mapTransitionScreen"),
  drainBar: document.getElementById("drainBar"),
  skinMapTitle: document.getElementById("skinMapTitle"),
  skinMapTitleWrap: document.getElementById("skinMapTitleWrap"),
  skinMapTitleTrack: document.getElementById("skinMapTitleTrack"),
  skinMapTitleGhost: document.getElementById("skinMapTitleGhost"),
  danDpDec: document.getElementById("danDpDec"),
};

let ws = null;
let reconnectTimer = null;
let bridgeMode = false;

// Progress bar state variables
let prog_wasPlaying = false;
let prog_lastMs = 0;
let prog_lastAcc = 0;
let prog_finishTimeout = null;
// The finish splash shows once per play.  On the results screen tosu keeps
// reporting state 7, and every report used to show it again (and stack
// timers that hid it), so it blinked in a loop.
let prog_resultShown = false;
let prog_resultId = "";     // the score on the results screen: another one shows its own

// The splash compares the play with the map's dan at the rate it was played.  A
// score opened from song select can have another rate than the menu, and its dan
// takes a moment to compute, longer on a slow computer.  The splash gives it that
// moment, to open with everything; past it, the result opens alone and its dans come
// in when they are known (_resultOpen).  _danRate: map and rate of the last dan that
// arrived, _danWanted: those of the map selected now.  Never another map's dan.
const _RESULT_WAIT_MS = 1200;
let _danRate = "", _danWanted = "", _danFailed = false;
let _resultWaiting = null, _resultTimer = 0, _resultOpen = null, _resultLast = null;
const _danState = () => (_danFailed ? "none" : _danRate === _danWanted ? "ready" : "waiting");
function _showSkinResult(r) {
  clearTimeout(_resultTimer);
  _resultWaiting = null;
  _resultLast = r;
  if (!r) return;
  if (_danState() === "waiting" && _settings.resultPerf !== false && _settings.resultFx !== false) {
    _resultWaiting = r;
    _resultTimer = setTimeout(() => _openSkinResult(_resultWaiting), _RESULT_WAIT_MS);
  } else _openSkinResult(r);
}
// Etterna: the game sends its grade ("AA", or "AA:" with midgrades) and the judge; the
// same cut-offs for all the judges, it is the percentage that changes with them
const _GRADE_COLORS = { AAAAA: "#ffffff", AAAA: "#00f0ff", AAA: "#ffd700", AA: "#22c55e", A: "#ef4444", B: "#3b82f6", C: "#a855f7", D: "#b45309" };
function _etternaGrade(payload, acc) {
  const text = acc > 0 ? String(payload.grade || "") : "", judge = Number(payload.judge) || 0;
  return { text: text || "Pass!", color: _GRADE_COLORS[text.replace(/[.:]$/, "")] || "#22c55e", judge: judge >= 4 && judge <= 9 ? judge : 0 };
}
// The judge was changed on the results screen: the same result, counted again; shown
// again if it had already gone
function _regrade(payload) {
  const v = Number(payload.results_accuracy), acc = v > 0 && v <= 1 ? v * 100 : v;
  if (!(acc > 0) || !payload.grade) return;
  const grade = _etternaGrade(payload, acc), even = Number(payload.osu_accuracy) || 0;
  const key = `${acc.toFixed(4)} ${grade.text} ${grade.judge} ${even.toFixed(4)}`;
  if (key === _regraded || payload.game_state !== 7) return;
  const first = !_regraded;
  _regraded = key;
  if (_resultWaiting?.grade) { Object.assign(_resultWaiting, { acc, grade, even }); return; }
  if (window.__danSkinResult) {
    if (!window.__danSkinRegrade?.({ acc, grade, even }) && !first && _resultLast?.grade) _showSkinResult({ ..._resultLast, acc, grade, even });
    return;
  }
  if (_settings.resultFx === false || ui.progressResult.classList.contains("failed")) return;
  ui.progressResult.innerText = `${grade.text}  ${acc.toFixed(2)}%${grade.judge ? ` · J${grade.judge}` : ""}`;
  ui.progressResult.style.color = grade.color;
  if (first) return;
  ui.progressWrap.classList.add("finished", "showing");
  clearTimeout(prog_finishTimeout);
  prog_finishTimeout = setTimeout(() => ui.progressWrap.classList.remove("showing"), 4000);
}
let _regraded = "";                      // the result that is told: "" before the first report of it
function _openSkinResult(r) {
  _resultWaiting = null;
  const dan = _danState();
  _resultOpen = dan === "waiting" ? _danWanted : null;
  try { window.__danSkinResult({ ...r, dan, mod: _modText(_lastMapPayload) }); } catch (err) { console.error(err); }
}
// The rate of a map as the skins write it.  A mod at its usual speed is only its
// name ("DT"); at another one (osu!lazer) it says which ("DT 1.3×").  Etterna has
// rates and no mods for them ("1.3×").  "" at the normal speed
function _modText(map) {
  const speed = Number(map?.mod_speed) || 1, label = String(map?.mod_label || ""), value = `${+speed.toFixed(2)}×`;
  if (map?.game === "etterna") return Math.abs(speed - 1) > 0.001 ? value : "";
  if (!label || label === "NM") return "";
  const usual = { HT: 0.75, DT: 1.5, NC: 1.5 }[label];
  return usual && Math.abs(speed - usual) > 0.001 ? `${label} ${value}` : label;
}
// The dan of the map selected now is here, or there will be none (failed)
function _danArrived(failed = false) {
  _danFailed = failed;
  if (!failed) _danRate = _danWanted;
  if (_resultWaiting) { clearTimeout(_resultTimer); _openSkinResult(_resultWaiting); return; }
  if (_resultOpen === null) return;
  const same = _resultOpen === _danWanted;
  _resultOpen = null;
  if (!same || typeof window.__danSkinResultDan !== "function") return;
  try { window.__danSkinResultDan({ dan: _danState(), mod: _modText(_lastMapPayload) }); } catch (err) { console.error(err); }
}
// "2 PAUSES" under PAUSED, in every skin: the pauses of this play so far
function _pauseCount(n) {
  const text = n > 0 ? `${n} PAUSE${n > 1 ? "S" : ""}` : "";
  let el = ui.pausedOverlay.querySelector(".paused-overlay-count");
  if (!el) {
    el = document.createElement("span");
    el.className = "paused-overlay-count";
    ui.pausedOverlay.appendChild(el);
  }
  if (el.textContent !== text) el.textContent = text;
}
let prog_isPaused = false;
// Pauses come from the bridge (tosu_source.py, _PauseWatch).  Without it (tosu's
// own JSON) a song that stands still for a while is taken for one.
let prog_pauses = null;     // how many this play has; null: no play
let prog_lastSeenMs = -1;   // last currentMs value we received
let prog_playingAt = 0;    // performance.now() when currentMs last changed
const PAUSE_STALL_MS = 700;  // ms of no time advance before treating as paused

// BPM range cache — tosu sometimes sends a plain number (e.g. the instantaneous
// BPM at the current timing point) instead of a {min,max,common} object.
// We cache the last seen proper range so the display stays correct mid-play.
let _cachedBpmRange = null;

// ── Audio visualizer state ──────────────────────────────────────────
let vizTarget = new Float32Array(32);
let vizSmooth = new Float32Array(32);
let vizActive = false;
let vizCtx = null;
let vizPrimary = "rgb(120, 155, 255)";
let vizSecondary = "rgb(168, 205, 255)";
let vizGradient = null;
let vizLogicalW = 0;
let vizLogicalH = 0;
let vizRenderScale = 1;
let vizLastFrameAt = 0;

// Render-on-demand: the rAF loop stays alive only while there is something to
// animate.  With no music playing the bars decay to zero and the loop stops,
// so an idle overlay costs zero frames instead of 60/s forever.
let vizRunning = false;

function vizKick() {
  if (vizRunning || !vizCtx || document.hidden) return;
  vizRunning = true;
  vizLastFrameAt = 0;
  requestAnimationFrame(vizRender);
}

// ── Mini-viz (small bars beside duration) ───────────────────────────
const MINI_VIZ_BARS = 12;
let miniVizEls = [];
let miniVizLastH = [];

function initVisualizer() {
  if (!ui.vizCanvas) return;
  vizCtx = ui.vizCanvas.getContext("2d", { alpha: true, desynchronized: true });
  if (vizCtx) vizCtx.imageSmoothingEnabled = true;

  // Use ResizeObserver to track canvas dimensions so vizRender never has
  // to touch clientWidth/clientHeight (both flush style/layout every call).
  const ro = new ResizeObserver((entries) => {
    const rect = entries[0].contentRect;
    const w = Math.round(rect.width);
    const h = Math.round(rect.height);
    if (!w || !h) return;
    const isLargeOverlay = w >= 900;
    const maxPixels = isLargeOverlay ? 220000 : 320000;
    const targetScale = Math.min(1, Math.sqrt(maxPixels / (w * h)));
    if (vizLogicalW !== w || vizLogicalH !== h || Math.abs(vizRenderScale - targetScale) > 0.001) {
      vizLogicalW = w;
      vizLogicalH = h;
      vizRenderScale = targetScale;
      ui.vizCanvas.width = Math.max(1, Math.round(w * vizRenderScale));
      ui.vizCanvas.height = Math.max(1, Math.round(h * vizRenderScale));
      vizGradient = null;
      vizKick();
    }
  });
  ro.observe(ui.vizCanvas);

  vizKick();
}

// The song is decoded only while a page draws it (audio_service.py): the skins with bars say so here, those with a spectrum on their own.  Most skins
// keep the bars off screen, for this file's sake: those need no audio
function _barsShown(el) {
  if (!el || (el.checkVisibility && !el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }))) return false;
  const r = el.getBoundingClientRect();
  return r.width > 1 && r.height > 1 && r.right > 0 && r.bottom > 0 && r.left < innerWidth && r.top < innerHeight;
}
async function _askBars() {
  if (document.hidden) return;
  if (!_barsShown(ui.vizCanvas) && !_barsShown(document.getElementById("miniViz"))) return;
  try { const fn = await _waitForPywebviewMethod("want_spectrum", 3000); if (fn) await fn("bands"); } catch (_) { }
}
setInterval(_askBars, 3000);
setTimeout(_askBars, 600);

function initMiniViz() {
  const container = document.getElementById("miniViz");
  if (!container) return;
  for (let i = 0; i < MINI_VIZ_BARS; i++) {
    const bar = document.createElement("div");
    bar.className = "viz-bar";
    container.appendChild(bar);
    miniVizEls.push(bar);
  }
}

function updateMiniViz() {
  if (!miniVizEls.length) return;
  const step = Math.max(1, Math.floor(vizSmooth.length / MINI_VIZ_BARS));
  for (let i = 0; i < MINI_VIZ_BARS; i++) {
    const val = vizSmooth[Math.min(i * step, vizSmooth.length - 1)] || 0;
    const h = Math.round(2 + val * 10);
    if (miniVizLastH[i] !== h) {
      miniVizLastH[i] = h;
      miniVizEls[i].style.height = h + "px";
    }
  }
}

function syncVisualizerCanvasSize() {
  // Dimensions are now kept up-to-date by the ResizeObserver in initVisualizer.
  // This function is retained only for its return value; no layout reads needed.
  return { w: vizLogicalW, h: vizLogicalH };
}

function vizRender(now = 0) {
  if (!vizCtx || document.hidden) { vizRunning = false; return; }

  const { w, h } = syncVisualizerCanvasSize();
  if (!w || !h) { vizRunning = false; return; }

  const maxFps = w >= 900 ? 45 : 60;
  const frameInterval = 1000 / maxFps;
  if (now - vizLastFrameAt < frameInterval) { requestAnimationFrame(vizRender); return; }
  vizLastFrameAt = now;

  // ─ lerp smoothing ─────────────────────────────────────────────
  const lerpUp = 0.70;  // fast but smooth rise — masks the 30fps data rate cleanly at 60fps rAF
  const lerpDown = 0.25;  // fast decay — tight without flickering
  let animating = false;
  for (let i = 0; i < vizSmooth.length; i++) {
    const t = vizTarget[i];
    const rate = t > vizSmooth[i] ? lerpUp : lerpDown;
    vizSmooth[i] += (t - vizSmooth[i]) * rate;
    if (vizSmooth[i] < 0.002) vizSmooth[i] = 0;
    if (vizSmooth[i] > 0 || t > 0) animating = true;
  }

  if (!animating) {
    // Nothing left to animate: wipe the canvas once and let the loop die.
    // vizKick() revives it when new band data arrives or the canvas resizes.
    updateMiniViz();
    vizCtx.setTransform(1, 0, 0, 1, 0, 0);
    vizCtx.clearRect(0, 0, ui.vizCanvas.width, ui.vizCanvas.height);
    vizRunning = false;
    return;
  }

  requestAnimationFrame(vizRender);

  // Update mini-viz sidebar bars from the same smooth data
  updateMiniViz();

  vizCtx.setTransform(1, 0, 0, 1, 0, 0);
  vizCtx.clearRect(0, 0, ui.vizCanvas.width, ui.vizCanvas.height);

  let hasSignal = false;
  for (let i = 0; i < vizSmooth.length; i++) {
    if (vizSmooth[i] > 0.005) { hasSignal = true; break; }
  }
  if (!hasSignal) return;

  vizCtx.setTransform(vizRenderScale, 0, 0, vizRenderScale, 0, 0);

  const n = vizSmooth.length;
  const gap = 2;
  const barW = Math.max(1, (w - gap * (n - 1)) / n);
  const maxH = h * 0.75;

  if (!vizGradient) {
    vizGradient = vizCtx.createLinearGradient(0, h, 0, 0);
    vizGradient.addColorStop(0, vizPrimary);
    vizGradient.addColorStop(1, vizSecondary);
  }

  // ─ pass 1: cheap glow for loud bars (replaces expensive shadowBlur) ──
  vizCtx.shadowBlur = 0;
  for (let i = 0; i < n; i++) {
    const val = vizSmooth[i];
    if (val <= 0.55) continue;
    const barH = val * maxH;
    const x = i * (barW + gap);
    const y = h - barH;
    const spread = 5;
    vizCtx.globalAlpha = (val - 0.55) * 0.5;
    vizCtx.fillStyle = vizSecondary;
    vizCtx.fillRect(x - spread * 0.5, y - spread, barW + spread, barH + spread);
  }

  // ─ pass 2: all bars with gradient ─────────────────────────────────
  vizCtx.fillStyle = vizGradient;
  for (let i = 0; i < n; i++) {
    const val = vizSmooth[i];
    const barH = val >= 0.003 ? val * maxH : 2;
    const x = i * (barW + gap);
    const y = h - barH;

    vizCtx.globalAlpha = val >= 0.003 ? 0.42 + val * 0.38 : 0.10;

    if (barH > 4 && vizCtx.roundRect) {
      const r = Math.min(barW / 2, 3);
      vizCtx.beginPath();
      vizCtx.roundRect(x, y, barW, barH, [r, r, 0, 0]);
      vizCtx.fill();
    } else {
      vizCtx.fillRect(x, y, barW, barH);
    }
  }

  vizCtx.globalAlpha = 1;
}
// payloads.  We remember the last dan string and the current beatmap key so we
// only reset when the map changes.
let lastDanRaw = "";
let lastMapKey = "";
let _lastMapPayload = null;
let _osuRunning = false;
let _etternaRunning = false;
let _tosuConnected = false;
let _osuCheckInterval = null;
let _bgGeneration = 0;
let currentPlaybackMs = 0;
let currentTotalMs = 0;
let isMapTransitioning = false;
let _transitionSafetyTimer = 0;

// ── Settings system ──────────────────────────────────────────────────
const _SETTINGS_KEY = "dan_overlay_settings";

const _DEFAULT_KEYBINDS = {
  generate_chart: { key: "g", ctrl: false, alt: false },
  resize_toggle: { key: "r", ctrl: false, alt: false },
  resize_reset: { key: "r", ctrl: true, alt: false },
  overlay_pin: { key: "Tab", ctrl: false, alt: false },
  mode_reform: { key: "1", ctrl: true, alt: false },
  mode_celestial: { key: "2", ctrl: true, alt: false },
  mode_signicial: { key: "3", ctrl: true, alt: false },
  mode_shoegazer: { key: "4", ctrl: true, alt: false },
  mode_ln_course: { key: "5", ctrl: true, alt: false },
  open_settings: { key: ",", ctrl: true, alt: false },
  layout_cycle: { key: "l", ctrl: false, alt: false },
};

const _KEYBIND_LABELS = {
  generate_chart: "Generate chart PNG",
  resize_toggle: "Toggle resize mode",
  resize_reset: "Reset window size",
  overlay_pin: "Pin overlay above osu",
  mode_reform: "Scoring mode: Reform",
  mode_celestial: "Scoring mode: Celestial",
  mode_signicial: "Scoring mode: Signicial",
  mode_shoegazer: "Scoring mode: Shoegazer",
  mode_ln_course: "Scoring mode: LN Course",
  open_settings: "Open settings panel",
  layout_cycle: "Cycle layout density",
};

// Default slider values (0–100 scale)
// blur:  value × 0.3 → px  (40 → 12px)
// bright: value/100 → brightness filter (85 → 0.85)
const _DEF_BLUR = 40;
const _DEF_BRIGHT = 82.35;

const _CURRENT_SKIN = window.location.href.includes("/ui-15/") ? "15"
  : window.location.href.includes("/ui-14/") ? "14"
  : window.location.href.includes("/ui-13/") ? "13"
  : window.location.href.includes("/ui-12/") ? "12"
  : window.location.href.includes("/ui-11/") ? "11"
    : window.location.href.includes("/ui-10/") ? "10"
      : window.location.href.includes("/ui-9/") ? "9"
        : window.location.href.includes("/ui-8/") ? "8"
          : window.location.href.includes("/ui-7/") ? "7"
            : window.location.href.includes("/ui-6/") ? "6"
              : window.location.href.includes("/ui-5/") ? "5"
                : window.location.href.includes("/ui-4/") ? "4"
                  : window.location.href.includes("/ui-3/") ? "3"
                    : window.location.href.includes("/ui-2/") ? "2"
                      : "1";

let _settings = {
  danLadder: "reform",   // the dan scale shown: "reform", "celestial", "signicial" or "shoegazer" (look-options.js)
  engine: "isor", // "isor" (Isotonic Strain Organic Residual) | "legacy" (Sunny + MinaCalc v3)
  // Which difficulty number fills the MSD slot: "msd" (MinaCalc v527, the build
  // Etterna ships), "qsr" (Quaver Skill Rating) or "both" (MSD in the slot, QSR
  // as a secondary badge).  The engine's own estimate never changes.
  displayMetric: "both",
  dpScale: "standard",   // how the DP number is written: "standard" (a mid is x.50) or "leoblack" (x.00)
  blur: _DEF_BLUR,
  brightness: _DEF_BRIGHT,
  layout: "complete",
  skin: _CURRENT_SKIN,
  logoSize: 50,   // 0-100; maps to 100-500px for Reform, 74-370px for Celestial
  logoOpacity: 14,   // 0-100; maps directly to 0.00-1.00 opacity
  danScale: 50,   // 0-100; maps to 0.5x-1.5x scale for dan name, DP, intensity bar
  broadcastBorderBright: 75, // 0-100; border opacity in broadcast skin
  broadcastBorderThick: 1,   // 0-10px; border width in broadcast skin
  ui6_no_vignette: false,
  ui6_simple_mode: false,
  ui6_outlines: false,
  pulseBeat: true,   // skin 13: glow that follows the song's kicks
  pulseBars: true,   // skin 13: spectrum strip along the bottom
  pulseOffset: 0,    // skin 13: ms the visualizer is shown later (+) or earlier (-)
  pulseBg: true,     // skins 13 and 14: the map background pulses with the beat
  pulseBgPower: 50,  // skins 13 and 14: how strong that pulse is, 0-100
  dropFx: true,      // skins 13 and 14: what they do where the song drops (beat/drop-act.js)
  showGraph: true,   // skin 14: note density graph in the normal view
  resultFx: true,    // the result at the end of a play, in every skin
  resultPerf: true,  // skins 13 and 14: with the map's dan and the level it was played at
  // skin 14: the live view on every map ("off": only on marathons), and the dan its level
  // starts from: the "whole" map's, or the one of the "part" played (live_levels.py)
  livePerf: "whole",
  // skin 15: sizes in per cent of the design, and its own background values
  // (the others' are chosen for a small window); both pulses start off
  j2Logo: 100, j2Msd: 100, j2Dan: 100, j2Tier: 100,
  j2Opacity: 74, j2Blur: 0, j2Bright: 100,
  j2Pulse: false, j2PulseBg: false, j2Drop: "off", j2Marathon: true,
  linkedSizes: [],   // the sizes that move together, keeping their proportion
  // Off: every animation plays.  Windows' "best performance" setting asks
  // pages for less motion; that is no reason to drop the overlay's own.
  reduceMotion: false,
  // When the overlay is on screen: "always", "select" (song select and
  // playing) or "play" (only while playing, through its results).  OBS and
  // tosu pages bring their own choice (?show=), set in their menus.
  showWhen: "always",
  neverShowTutorial: false,
  windowWidth: null,   // explicit window width in px (null = use default / drag resize)
  windowHeight: null,  // explicit window height in px
  keybinds: JSON.parse(JSON.stringify(_DEFAULT_KEYBINDS)),
};

// ── When the overlay shows ──────────────────────────────────────────────
// osu! states (tosu's menu.state): 2 playing, 7 results, 14 multiplayer
// results; 4 / 5 / 12 / 13 song select (also edit and multiplayer).  Etterna
// and an unknown state always show.  The settings panel stays reachable.
const _SHOW_PARAM = new URLSearchParams(window.location.search).get("show");
const _PLAY_STATES = new Set([2, 7, 14]);
const _SELECT_STATES = new Set([4, 5, 12, 13]);
let _showState = null;
let _showGame = "osu";
(function () {
  const st = document.createElement("style");
  // the whole page fades; with the settings open it stays (cfg-shown)
  st.textContent = "html body { transition: opacity .45s ease; }" +
    "html.dan-away:not(.cfg-shown) body { opacity: 0 !important; }";
  document.head.appendChild(st);
})();
function _applyShowWhen(state, game) {
  if (state !== undefined && state !== null && state !== "" && !isNaN(Number(state))) _showState = Number(state);
  if (game) _showGame = String(game);
  const raw = _SHOW_PARAM || _settings.showWhen;
  const mode = raw === "select" || raw === "play" ? raw : "always";
  let visible = true;
  if (mode !== "always" && _showState !== null && _showGame !== "etterna") {
    visible = _PLAY_STATES.has(_showState) || (mode === "select" && _SELECT_STATES.has(_showState));
  }
  document.documentElement.classList.toggle("dan-away", !visible);
}

async function _waitForPywebviewMethod(methodName, timeoutMs = 2000) {
  if (!window.pywebview) return null;
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const method = window.pywebview?.api?.[methodName];
    if (typeof method === "function") {
      return method.bind(window.pywebview.api);
    }
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
  return null;
}

// ── Window sizes ────────────────────────────────────────────────────────
// Window sizes come from config/skin_dimensions.json; the values
// under the "viewport" key are the viewport sizes the frame is added to.
// The callers keep their inline numbers as fallbacks, so an install without the
// config file still sizes the window exactly as it always did.
let _SKIN_DIMS = null;

async function _loadSkinDimensions() {
  try {
    const api = await _waitForPywebviewMethod("get_skin_dimensions");
    if (!api) return;
    const data = await api();
    _SKIN_DIMS = (data && data.skins) ? data.skins : null;
  } catch (_) { }
}

// Size for one skin layout in a specific window style, or null when unknown.
function _dimsFor(skin, layout, style) {
  if (!_SKIN_DIMS) return null;
  const entry = _SKIN_DIMS[String(skin)];
  const dims = entry && entry.layouts && entry.layouts[layout];
  const chosen = dims && dims[style];
  return chosen ? [chosen.w, chosen.h] : null;
}

// Size for a skin layout.  Always the viewport size: the window's frame is added
// on the host side (AdjustWindowRectEx), so the same number is correct whether
// the window has chrome or not.
// Course (14): 572x188 compact, 572x320 wide (L), for normal maps and marathons alike
function _courseLayoutKey() {
  return document.getElementById("hud-14")?.classList.contains("expanded") ? "expanded" : "collapsed";
}

function _windowSize(skin, layout, fallbackW, fallbackH) {
  return _dimsFor(skin, layout, "viewport") || [fallbackW, fallbackH];
}

// The page measures itself in its own pixels and the window is made of the screen's:
// with Windows' scale at 125 % there are 1.25 of those in each.  Without that number
// the window opened too small for its skin, and lost a fifth more each time the
// settings closed.  Its smallest size goes with it: half the skin's own.  Skins 13, 14 and
// 15 are kept in a corner of the game, and can be as small as they were in 4.0: 250 x 100
// with the frame (the tall layouts of 13 and 14, no lower than what can still be read).
const _LEAST = 0.5, _TINY = { w: 234, h: 61, part: 0.35 };
function _leastSize() {
  const info = _getCanonicalSkinInfo();
  if (_CURRENT_SKIN === "15") return [_TINY.w, _TINY.h];
  if (_CURRENT_SKIN === "13" || _CURRENT_SKIN === "14") return [_TINY.w, Math.max(_TINY.h, Math.round(info.baseH * _TINY.part))];
  return [Math.round(info.baseW * _LEAST), Math.max(36, Math.round(info.baseH * _LEAST))];
}
function _sizeWindow(w, h, wholeOnScreen = false) {
  window.pywebview?.api?.set_window_size?.(w, h, window.devicePixelRatio || 1, wholeOnScreen, ..._leastSize());
}

// The window opens at the size it was left in each skin.  Only in the layout a skin opens
// with, and only the desktop window: OBS and tosu have a size of their own.  Back at the
// skin's own size (Reset) there is nothing to remember.
const _SIZE_KEEP = { on: false, timer: 0, last: "" };
async function _openAtItsSize(w, h) {
  _SIZE_KEEP.on = false;
  let size = null;
  try {
    const mine = window.pywebview?.api?.window_size_of;
    size = mine ? await mine(_CURRENT_SKIN) : null;
  } catch (_) { }
  if (Array.isArray(size) && size.length === 3) {
    const [lw, lh] = _leastSize(), zoom = _getCanonicalSkinInfo().canonicalZoom;
    // it was made larger in Locked: the skin as large as it was
    if (_CURRENT_SKIN !== "15" && size[2] > zoom + 0.01) _freeZoom = size[2];
    _sizeWindow(Math.max(lw, Math.min(size[0], screen.availWidth || size[0])), Math.max(lh, Math.min(size[1], screen.availHeight || size[1])));
    _SIZE_KEEP.last = `${size[0]}x${size[1]}`;
  } else {
    _SIZE_KEEP.last = `${w}x${h}`;
    _sizeWindow(w, h);
  }
  setTimeout(() => { _SIZE_KEEP.on = true; }, 1500);
}
function _keepSize() {
  clearTimeout(_SIZE_KEEP.timer);
  if (!_SIZE_KEEP.on || !window.pywebview?.api?.keep_window_size) return;
  _SIZE_KEEP.timer = setTimeout(() => {
    const info = _getCanonicalSkinInfo(), w = window.innerWidth, h = window.innerHeight, key = `${w}x${h}`;
    if (_cfgIsOpen() || document.hidden || w < 30 || h < 30 || key === _SIZE_KEEP.last) return;
    if (/^(expanded|simplified|compact)$/.test(info.layoutKey)) return;
    if (window.outerWidth >= screen.availWidth && window.outerHeight >= screen.availHeight) return;      // maximised
    _SIZE_KEEP.last = key;
    const own = Math.abs(w - info.baseW) < 2 && Math.abs(h - info.baseH) < 2;
    window.pywebview.api.keep_window_size(_CURRENT_SKIN, own ? 0 : w, own ? 0 : h, _currentZoomFactor());
  }, 600);
}
window.addEventListener("resize", _keepSize);

async function _loadSettings() {
  let raw = null;
  try {
    const loadSettingsApi = await _waitForPywebviewMethod("load_settings");
    if (loadSettingsApi) {
      raw = await loadSettingsApi();
    }
  } catch (_) { }
  if (!raw) {
    // Fallback: localStorage (dev mode or migration from older install)
    try { raw = localStorage.getItem(_SETTINGS_KEY); } catch (_) { }
  }
  if (!raw) return;
  try {
    const saved = JSON.parse(raw);
    if (typeof saved.engine === "string" && ["isor", "legacy"].includes(saved.engine.toLowerCase())) {
      _settings.engine = saved.engine.toLowerCase();
    }
    if (["reform", "celestial", "signicial", "shoegazer"].includes(saved.danLadder)) _settings.danLadder = saved.danLadder;
    if (["standard", "leoblack"].includes(saved.dpScale)) _settings.dpScale = saved.dpScale;
    if (typeof saved.displayMetric === "string" && ["msd", "qsr", "both", "off"].includes(saved.displayMetric)) {
      _settings.displayMetric = saved.displayMetric;
    }
    if (typeof saved.blur === "number") _settings.blur = saved.blur;
    if (typeof saved.brightness === "number") _settings.brightness = saved.brightness;
    if (typeof saved.logoSize === "number") _settings.logoSize = Math.max(0, Math.min(100, saved.logoSize));
    if (typeof saved.logoOpacity === "number") _settings.logoOpacity = Math.max(0, Math.min(100, saved.logoOpacity));
    if (typeof saved.danScale === "number") _settings.danScale = Math.max(0, Math.min(100, saved.danScale));
    if (typeof saved.broadcastBorderBright === "number") _settings.broadcastBorderBright = Math.max(0, Math.min(100, saved.broadcastBorderBright));
    if (typeof saved.broadcastBorderThick === "number") _settings.broadcastBorderThick = Math.max(0, Math.min(20, saved.broadcastBorderThick));
      if (typeof saved.ui6_no_vignette === "boolean") _settings.ui6_no_vignette = saved.ui6_no_vignette;
    if (typeof saved.ui6_simple_mode === "boolean") _settings.ui6_simple_mode = saved.ui6_simple_mode;
    if (typeof saved.ui6_outlines === "boolean") _settings.ui6_outlines = saved.ui6_outlines;
    if (typeof saved.pulseBeat === "boolean") _settings.pulseBeat = saved.pulseBeat;
    if (typeof saved.pulseBars === "boolean") _settings.pulseBars = saved.pulseBars;
    if (typeof saved.pulseOffset === "number") _settings.pulseOffset = Math.max(-250, Math.min(250, Math.round(saved.pulseOffset)));
    if (typeof saved.pulseBg === "boolean") _settings.pulseBg = saved.pulseBg;
    if (typeof saved.dropFx === "boolean") _settings.dropFx = saved.dropFx;
    if (typeof saved.pulseBgPower === "number") _settings.pulseBgPower = Math.max(0, Math.min(100, Math.round(saved.pulseBgPower)));
    if (typeof saved.showGraph === "boolean") _settings.showGraph = saved.showGraph;
    if (typeof saved.resultFx === "boolean") _settings.resultFx = saved.resultFx;
    if (typeof saved.resultPerf === "boolean") _settings.resultPerf = saved.resultPerf;
    if (["off", "whole", "part"].includes(saved.livePerf)) _settings.livePerf = saved.livePerf;
    else if (typeof saved.livePerf === "boolean") _settings.livePerf = saved.livePerf ? "whole" : "off";      // 4.0's switch
    for (const [key, , lo, hi, , , , more] of window.LookOptions ? LookOptions.rows : []) {
      if (!key.startsWith("j2")) continue;
      if (more?.choices) { if (more.choices.some(([v]) => v === saved[key])) _settings[key] = saved[key]; }
      else if (lo === null) { if (typeof saved[key] === "boolean") _settings[key] = saved[key]; }
      else if (Number.isFinite(saved[key])) _settings[key] = Math.max(lo, Math.min(hi, saved[key]));
    }
    if (Array.isArray(saved.linkedSizes)) _settings.linkedSizes = saved.linkedSizes.filter((k) => window.LookOptions && LookOptions.find(k)?.[7]?.size);
    if (typeof saved.reduceMotion === "boolean") _settings.reduceMotion = saved.reduceMotion;
    if (["always", "select", "play"].includes(saved.showWhen)) _settings.showWhen = saved.showWhen;
    if (typeof saved.neverShowTutorial === "boolean") _settings.neverShowTutorial = saved.neverShowTutorial;
    if (typeof saved.windowWidth === "number") _settings.windowWidth = saved.windowWidth;
    if (typeof saved.windowHeight === "number") _settings.windowHeight = saved.windowHeight;
    if (typeof saved.layout === "string" && ["complete", "simplified", "compact"].includes(saved.layout))
      _settings.layout = saved.layout;
    if (saved.keybinds && typeof saved.keybinds === "object") {
      for (const action of Object.keys(_DEFAULT_KEYBINDS)) {
        if (saved.keybinds[action]) {
          _settings.keybinds[action] = { ..._DEFAULT_KEYBINDS[action], ...saved.keybinds[action] };
        }
      }
    }
    if (typeof saved.skin === "string" && ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15"].includes(saved.skin)) {
      _settings.skin = saved.skin;
    }
  } catch (_) { }
}

async function _saveSettings() {
  const json = JSON.stringify(_settings);
  // Always mirror to localStorage (dev/fallback)
  try { localStorage.setItem(_SETTINGS_KEY, json); } catch (_) { }
  // Primary: persist via Python to %APPDATA%\DanOverlay\settings.json
  try {
    const saveSettingsApi = await _waitForPywebviewMethod("save_settings");
    if (saveSettingsApi) {
      await saveSettingsApi(json);
    }
  } catch (_) { }
}

function _applySettings() {
  const blurPx = (_settings.blur * 0.3).toFixed(2);
  document.documentElement.style.setProperty("--cfg-blur", blurPx + "px");
  const bright = (_settings.brightness / 100).toFixed(4);
  document.documentElement.style.setProperty("--cfg-brightness", bright);
  // Logo watermark: size 0-100 → reform 100-500px / celestial 74-370px; opacity 0-100 → 0.00-1.00
  const logoSizePx = Math.round(100 + _settings.logoSize * 4);   // 100px at 0, 500px at 100
  const logoSizeCelPx = Math.round(74 + _settings.logoSize * 2.96); // proportional for celestial
  const logoOpacityVal = (_settings.logoOpacity / 100).toFixed(3);
  document.documentElement.style.setProperty("--logo-size", logoSizePx + "px");
  document.documentElement.style.setProperty("--logo-size-cel", logoSizeCelPx + "px");
  document.documentElement.style.setProperty("--logo-opacity", logoOpacityVal);
  // Dan display scale: 0→0.5x, 50→1.0x, 100→1.5x
  const danScaleVal = (0.5 + _settings.danScale / 100).toFixed(3);
  document.documentElement.style.setProperty("--dan-scale", danScaleVal);

  // Broadcast border settings
  const bcastThick = typeof _settings.broadcastBorderThick === "number" ? _settings.broadcastBorderThick : 1;
  const bcastBright = typeof _settings.broadcastBorderBright === "number" ? _settings.broadcastBorderBright : 75;
  document.documentElement.style.setProperty("--cfg-bcast-border-thick", bcastThick + "px");
  document.documentElement.style.setProperty("--cfg-bcast-border-bright", (bcastBright / 100).toFixed(2));

  // Skin 13 (Pulse): beat glow and spectrum strip switches
  document.documentElement.dataset.pulseBeat = _settings.pulseBeat === false ? "off" : "on";
  document.documentElement.dataset.pulseBars = _settings.pulseBars === false ? "off" : "on";
  document.documentElement.dataset.pulseOffset = String(Number(_settings.pulseOffset) || 0);
  // Skins 13 and 14: background pulse;  skin 14: density graph
  document.documentElement.dataset.pulseBg = _settings.pulseBg === false ? "off" : "on";
  document.documentElement.dataset.pulseBgPower = String(_settings.pulseBgPower ?? 50);
  document.documentElement.dataset.dropFx = _settings.dropFx === false ? "off" : "on";
  document.documentElement.dataset.graph = _settings.showGraph === false ? "off" : "on";
  document.documentElement.dataset.resultFx = _settings.resultFx === false ? "off" : "on";
  document.documentElement.dataset.resultPerf = _settings.resultPerf === false ? "off" : "on";
  // turned off while one is on screen: it goes now
  if (_settings.resultFx === false && ui.progressWrap?.classList.contains("finished")) ui.progressWrap.classList.remove("showing", "finished");
  document.documentElement.dataset.livePerf = _settings.livePerf;
  document.documentElement.classList.toggle("reduce-motion", _settings.reduceMotion === true);
  _applyShowWhen();
  _applyLadder();
  if (typeof window.__danSkinVizRefresh === "function") window.__danSkinVizRefresh();

  const ui6SettingsWrap = document.getElementById("cfgUi6Settings");
  if (ui6SettingsWrap) {
    ui6SettingsWrap.style.display = _settings.skin === "6" ? "block" : "none";
  }

  const panel = document.getElementById("danPanel") || document.getElementById("overlay");
  if (_settings.skin === "6" && panel) {
    if (_settings.ui6_no_vignette) panel.classList.add("ui6-no-vignette");
    else panel.classList.remove("ui6-no-vignette");

    if (_settings.ui6_simple_mode) panel.classList.add("ui6-simple-mode");
    else panel.classList.remove("ui6-simple-mode");

    if (_settings.ui6_outlines) panel.classList.add("ui6-outlines");
    else panel.classList.remove("ui6-outlines");
  } else if (panel) {
    panel.classList.remove("ui6-no-vignette", "ui6-simple-mode", "ui6-outlines");
  }
}

/* ── Layout density modes ───────────────────────────────────────────── */
const _LAYOUT_MODES = ["complete", "simplified", "compact"];
const _LAYOUT_HEIGHTS = { complete: 320, simplified: 220, compact: 76 };
let _layoutMode = "complete";

function _applyLayoutMode(skipResize) {
  // Classic skin, new skins (4-8) and proposal skins (10-12) have fixed or specialized layouts.
  if (_CURRENT_SKIN === "2" || _CURRENT_SKIN === "4" || _CURRENT_SKIN === "5" || _CURRENT_SKIN === "6" || _CURRENT_SKIN === "7" || _CURRENT_SKIN === "8" || _CURRENT_SKIN === "10" || _CURRENT_SKIN === "11" || _CURRENT_SKIN === "12" || _CURRENT_SKIN === "13" || _CURRENT_SKIN === "14" || _CURRENT_SKIN === "15") return;

  if (_CURRENT_SKIN === "9") {
    const overlayEl = document.getElementById("overlay");
    const viewClass = _layoutMode === "complete" ? "view-full" : (_layoutMode === "simplified" ? "view-compact" : "view-symbol");
    if (overlayEl) {
      overlayEl.classList.remove("view-full", "view-compact", "view-symbol", "layout-complete", "layout-simplified", "layout-compact");
      overlayEl.classList.add(viewClass);
      overlayEl.classList.add("layout-" + _layoutMode);
    }
    const fallbackH = _layoutMode === "complete" ? 146 : (_layoutMode === "simplified" ? 129 : 93);
    const fallbackW = _layoutMode === "complete" ? 524 : (_layoutMode === "simplified" ? 409 : 323);
    const [targetW, targetH] = _windowSize("9", _layoutMode, fallbackW, fallbackH);
    _lockedBaseWidth = targetW;
    _lockedBaseHeight = targetH;
    _lockedBaseZoom = 1;
    if (skipResize) return;
    if (window.pywebview?.api?.set_window_size) {
      _sizeWindow(targetW, targetH);
    }
    if (_resizeMode === "locked" && window.pywebview?.api?.set_resize_mode) {
      const outerRatio = (targetW + 16) / (targetH + 39);
      window.pywebview.api.set_resize_mode("locked", outerRatio);
    }
    return;
  }

  const panel = document.getElementById("danPanel");
  if (!panel) return;
  panel.classList.remove("layout-simplified", "layout-compact");
  if (_layoutMode !== "complete") panel.classList.add("layout-" + _layoutMode);
  if (skipResize) return;
  const defaultFallbackH = _layoutMode === "complete" ? 281 : (_layoutMode === "simplified" ? 181 : 37);
  const [targetW, targetH] = _windowSize(_CURRENT_SKIN, _layoutMode, 684, defaultFallbackH);
  _lockedBaseWidth = targetW;
  _lockedBaseHeight = targetH;
  _lockedBaseZoom = 1;

  if (window.pywebview?.api?.set_window_size) {
    _sizeWindow(targetW, targetH);
  }
  if (_resizeMode === "locked" && window.pywebview?.api?.set_resize_mode) {
    const outerRatio = (targetW + 16) / (targetH + 39);
    window.pywebview.api.set_resize_mode("locked", outerRatio);
  }
}

function _cycleLayout() {
  _freeZoom = 0;
  if (_CURRENT_SKIN === "2" || _CURRENT_SKIN === "15") {
    showToast(_CURRENT_SKIN === "2" ? "Classic skin — layout is fixed" : "This skin has one layout: resize it freely", 1600);
    return;
  }

  if (_CURRENT_SKIN === "4" || _CURRENT_SKIN === "5" || _CURRENT_SKIN === "6" || _CURRENT_SKIN === "8") {
    const panel = document.getElementById("overlay") || document.getElementById("danPanel");
    if (!panel) return;
    const willExpand = !(panel.classList.contains("is-expanded") || panel.classList.contains("expanded"));
    // skin 8 is styled from #overlay; 4, 5 and 6 from #danPanel (their map info
    // stayed closed while only #overlay was marked)
    [panel, document.getElementById("danPanel")].forEach((el) => {
      if (!el) return;
      el.classList.toggle("expanded", willExpand);
      el.classList.toggle("is-expanded", willExpand);
    });
    const isExp = willExpand;
    if (typeof showToast === "function") showToast(isExp ? "Map info: Expanded" : "Map info: Hidden", 1600);

    // Ignore the programmatic resize to prevent double-stretching the UI
    window._ignoreNextP2Resize = true;
    if (typeof window._resetP2ResizeStates === "function") window._resetP2ResizeStates();

    const layoutKey = isExp ? "expanded" : "collapsed";
    let targetW = 578, targetH = isExp ? 195 : 99, targetZoom = 1;
    if (_CURRENT_SKIN === "4") {
      [targetW, targetH] = _windowSize("4", layoutKey, 268, isExp ? 427 : 296);
      targetZoom = 0.61;
    } else if (_CURRENT_SKIN === "5") {
      [targetW, targetH] = _windowSize("5", layoutKey, 573, isExp ? 233 : 131);
      targetZoom = 0.75;
    } else if (_CURRENT_SKIN === "6") {
      [targetW, targetH] = _windowSize("6", layoutKey, 629, isExp ? 258 : 172);
      targetZoom = 0.73;
    } else if (_CURRENT_SKIN === "8") {
      [targetW, targetH] = _windowSize("8", layoutKey, 578, isExp ? 195 : 99);
      targetZoom = 0.94;
    }

    if (window.pywebview?.api?.set_window_size) {
      _sizeWindow(targetW, targetH);
    }
    document.documentElement.style.zoom = targetZoom;
    _lockedBaseWidth = targetW;
    _lockedBaseHeight = targetH;
    _lockedBaseZoom = targetZoom;
    if (_resizeMode === "locked" && window.pywebview?.api?.set_resize_mode) {
      const outerRatio = (targetW + 16) / (targetH + 39);
      window.pywebview.api.set_resize_mode("locked", outerRatio);
    }
    return;
  }

  if (_CURRENT_SKIN === "10" || _CURRENT_SKIN === "11" || _CURRENT_SKIN === "12" || _CURRENT_SKIN === "13" || _CURRENT_SKIN === "14" || _CURRENT_SKIN === "15") {
    const hud = document.querySelector(".proposal-hud");
    if (!hud) return;
    const isExp = !hud.classList.contains("expanded");
    hud.classList.toggle("expanded", isExp);
    if (typeof showToast === "function") {
      if (_CURRENT_SKIN === "13") showToast(isExp ? "Layout: Stage (vertical stream)" : "Layout: Desk", 1600);
      else if (_CURRENT_SKIN === "14") showToast(isExp ? "Layout: Wide" : "Layout: Compact", 1600);
      else showToast(isExp ? "Drawer: Expanded" : "Drawer: Hidden", 1600);
    }
    const layoutKey = isExp ? "expanded" : "collapsed";

    let targetW = 630, targetH = isExp ? 163 : 132, targetZoom = 1;
    if (_CURRENT_SKIN === "10") {
      [targetW, targetH] = _windowSize("10", layoutKey, 661, isExp ? 252 : 122);
      targetZoom = 1;
    } else if (_CURRENT_SKIN === "11") {
      [targetW, targetH] = _windowSize("11", layoutKey, 784, isExp ? 213 : 197);
      targetZoom = 1;
    } else if (_CURRENT_SKIN === "12") {
      [targetW, targetH] = _windowSize("12", layoutKey, 630, isExp ? 163 : 132);
      targetZoom = 0.77;
    } else if (_CURRENT_SKIN === "13") {
      [targetW, targetH] = _windowSize("13", layoutKey, 540, isExp ? 340 : 176);
      targetZoom = 1;
    } else if (_CURRENT_SKIN === "14") {
      [targetW, targetH] = _windowSize("14", layoutKey, 572, layoutKey === "expanded" ? 320 : 188);
      targetZoom = 1;
    }

    if (window.pywebview?.api?.set_window_size) {
      _sizeWindow(targetW, targetH);
    }
    document.documentElement.style.zoom = targetZoom;
    _lockedBaseWidth = targetW;
    _lockedBaseHeight = targetH;
    _lockedBaseZoom = targetZoom;
    if (_resizeMode === "locked" && window.pywebview?.api?.set_resize_mode) {
      const outerRatio = (targetW + 16) / (targetH + 39);
      window.pywebview.api.set_resize_mode("locked", outerRatio);
    }
    return;
  }

  const idx = _LAYOUT_MODES.indexOf(_layoutMode);
  _layoutMode = _LAYOUT_MODES[(idx + 1) % _LAYOUT_MODES.length];
  _settings.layout = _layoutMode;
  void _saveSettings();
  _applyLayoutMode(false);
  const labels = { complete: "Layout: Full ◱", simplified: "Layout: Simplified ◇", compact: "Layout: Compact ▪" };
  if (typeof showToast === "function") showToast(labels[_layoutMode], 1600);
}

function isKeybind(action, e) {
  if (e.metaKey) return false;
  const kb = _settings.keybinds[action] || _DEFAULT_KEYBINDS[action];
  if (!kb) return false;
  return e.key.toLowerCase() === kb.key.toLowerCase() &&
    !!e.ctrlKey === !!kb.ctrl &&
    !!e.altKey === !!kb.alt;
}

function _cfgIsOpen() {
  return document.getElementById("cfgOverlay")?.classList.contains("is-open") === true;
}

// ── Scoring mode: "reform" (default) or "celestial" ───────────────────────────
let _scoringMode = "reform";
// LN auto-override: true when current map is LN-routed, reverts on next rice map
let _lnOverrideActive = false;
// LN manual pin: when true, LN Course mode stays forced regardless of pipeline
let _lnModePinned = false;
// Cache of the last received analysis payload so we can re-render when
// the user toggles mode without waiting for a new analysis result.
let _lastAnalysisPayload = null;

// The DP as it is written.  In Leo_Black's scale the middle of each dan is its whole
// number, half a point under ours; the dan, its level and the bars never change
function _dpShown(dp) {
  return _settings.dpScale === "leoblack" ? dp - 0.5 : dp;
}

// The scale of the settings, or Reform if the engine does not have it
function _ladderNow() {
  return _settings.danLadder === "shoegazer" && _settings.engine === "isor" ? "reform" : _settings.danLadder || "reform";
}
// Shows the dan in the scale of the settings (all the pages follow the same one)
function _applyLadder() {
  const mode = _ladderNow();
  if (mode === _scoringMode) return;
  _scoringMode = mode;
  _lnModePinned = false;
  _lnOverrideActive = false;
  _updateScoringModeBadge();
  if (_lastAnalysisPayload) _renderAnalysisPayload(_lastAnalysisPayload);
}
// Chosen here, by key or in the settings: shown at once and remembered
function _chooseLadder(mode) {
  _settings.danLadder = mode;
  _lnModePinned = false;
  _lnOverrideActive = false;
  _applyLadder();
  _updateScoringModeBadge();
  if (_lastAnalysisPayload) _renderAnalysisPayload(_lastAnalysisPayload);
  void _saveSettings();
}

function _updateScoringModeBadge() {
  const badge = document.getElementById("scoringModeBadge");
  if (!badge) return;
  if (_lnOverrideActive) {
    badge.textContent = "Mode: LN Course";
    badge.dataset.mode = "ln_course";
  } else if (_scoringMode === "celestial") {
    badge.textContent = "Mode: Celestial";
    badge.dataset.mode = "celestial";
  } else if (_scoringMode === "signicial") {
    badge.textContent = "◆ Mode: Signicial";
    badge.dataset.mode = "signicial";
  } else if (_scoringMode === "shoegazer") {
    badge.textContent = "Mode: Shoegazer";
    badge.dataset.mode = "shoegazer";
  } else {
    badge.textContent = "◇ Mode: Reform";
    badge.dataset.mode = "reform";
  }
}
let mapTitleSyncRaf = 0;

function modeToLabel(modeValue) {
  if (modeValue == null) {
    return "Unknown";
  }

  if (typeof modeValue === "number" || /^\d+$/.test(String(modeValue))) {
    const modeNum = Number(modeValue);
    if (modeNum === 0) return "osu!standard";
    if (modeNum === 1) return "osu!taiko";
    if (modeNum === 2) return "osu!catch";
    if (modeNum === 3) return "osu!mania";
    return `mode ${modeNum}`;
  }

  const text = String(modeValue).trim();
  if (!text) return "Unknown";
  if (/mania/i.test(text)) return "osu!mania";
  return text;
}

function extractMapSupportInfo(payload) {
  const modeCandidates = [
    safeGet(payload, "menu.gameMode", null),
    safeGet(payload, "menu.bm.mode", null),
    safeGet(payload, "menu.bm.metadata.mode", null)
  ];
  const modeRaw = modeCandidates.find((value) => value != null && String(value).trim() !== "");

  const modeNum = Number(modeRaw);
  const modeText = String(modeRaw || "").toLowerCase();
  const isMania = (!Number.isNaN(modeNum) && modeNum === 3) || modeText.includes("mania");

  const keyCandidates = [
    safeGet(payload, "menu.bm.stats.keys", null),
    safeGet(payload, "menu.bm.stats.keyCount", null),
    safeGet(payload, "menu.bm.metadata.keyCount", null),
    safeGet(payload, "menu.bm.metadata.keys", null)
  ];
  const keyRaw = keyCandidates.find((value) => value != null && String(value).trim() !== "");
  const keyCount = Number.isFinite(Number(keyRaw)) ? Number(keyRaw) : null;

  let supported = true;
  let reason = "";

  if (!isMania) {
    supported = false;
    reason = `Unsupported mode: ${modeToLabel(modeRaw)}. Please select an osu!mania 4K map.`;
  } else if (keyCount != null && keyCount !== 4) {
    supported = false;
    reason = `Unsupported key mode: ${keyCount}K. Please select an osu!mania 4K map.`;
  }

  return {
    supported,
    reason,
    modeLabel: modeToLabel(modeRaw),
    keyCount
  };
}

function applyUnsupportedMapWarning(info) {
  finishMapTransition();
  ui.panel.classList.remove("is-loading");
  setChartButtonReady(false);
  setAnimatedText(ui.badgeLeft, "WARNING");
  setAnimatedText(ui.badgeCenter, "UNSUPPORTED MAP");
  setAnimatedText(ui.badgeRight, "MANIA 4K ONLY");

  setAnimatedText(ui.danName, "---");
  setAnimatedText(ui.danSub, info.keyCount != null ? `${info.keyCount}K` : info.modeLabel);
  if (ui.chartFamily) { ui.chartFamily.textContent = ""; ui.chartFamily.removeAttribute("data-family"); }
  if (ui.metrics) ui.metrics.textContent = "--.-";
  setOptionalText(ui.details, "Unsupported map type");
  setOptionalText(ui.bands, `Mode: ${info.modeLabel}${info.keyCount != null ? ` · Keys: ${info.keyCount}K` : ""}`);

  // Update compact-bar left column with the warning message
  if (ui.mapTitle) ui.mapTitle.textContent = `${info.modeLabel}${info.keyCount != null ? ` ${info.keyCount}K` : ""} — Unsupported`;
  if (ui.mapArtist) ui.mapArtist.textContent = "Please select an osu!mania 4K map";

  if (ui.progressWrap) {
    ui.progressWrap.classList.remove("showing", "paused", "finished");
  }
}


function safeGet(obj, path, fallback = undefined) {
  try {
    return path.split(".").reduce((acc, key) => (acc == null ? undefined : acc[key]), obj) ?? fallback;
  } catch (_err) {
    return fallback;
  }
}

function normalizeText(text) {
  const compact = String(text || "").replace(/\s+/g, " ").trim();
  return compact || "Waiting for data...";
}

// Skins 13 to 15 animate everything themselves: the common elements are out of sight in
// them, and to restart the animation of one the browser lays out the whole page again
const _OWN_MOTION = ["13", "14", "15"].includes(_CURRENT_SKIN);

function withEnterAnimation(el) {
  if (_OWN_MOTION) return;
  el.classList.remove("entering");
  // Force reflow for restart.
  void el.offsetWidth;
  el.classList.add("entering");
}

function setAnimatedText(el, text) {
  const value = normalizeText(text);
  if (el.dataset.lastText === value) {
    return;
  }
  el.dataset.lastText = value;
  el.textContent = value;
  withEnterAnimation(el);
}

function setOptionalText(el, text) {
  if (!el || text == null) {
    return;
  }

  const value = String(text).replace(/\s+/g, " ").trim();
  if (!value) {
    el.dataset.lastText = "";
    el.textContent = "";
    return;
  }

  setAnimatedText(el, value);
}

let _chartReady = false;

function setChartButtonReady(isReady) {
  _chartReady = !!isReady;
}

function setChartGenerating(isGenerating) {
  chartGenerating = !!isGenerating;
}

function setChartDone() {
  chartGenerating = false;
  showToast("Chart generated", 2000);
}

function setTickerText(tickerEl, text) {
  const value = normalizeText(text);
  if (tickerEl.dataset.lastText === value) {
    return;
  }
  tickerEl.dataset.lastText = value;

  const track = tickerEl.querySelector(".marquee-track");
  const spans = track.querySelectorAll("span");
  const repeated = `${value}     •     ${value}     •     `;
  spans[0].textContent = repeated;
  spans[1].textContent = repeated;

  const approxPixels = Math.max(460, value.length * 18);
  const duration = Math.max(9, approxPixels / 78);
  track.style.setProperty("--duration", `${duration.toFixed(2)}s`);

  if (_OWN_MOTION) return;
  tickerEl.classList.remove("enter");
  void tickerEl.offsetWidth;
  tickerEl.classList.add("enter");
}

function bpmToString(bpmObj) {
  if (typeof bpmObj === "number") {
    return `${Math.round(bpmObj)}`;
  }
  if (!bpmObj || typeof bpmObj !== "object") {
    return "--";
  }
  const min = Math.round(Number(bpmObj.min || 0));
  const max = Math.round(Number(bpmObj.max || 0));
  const common = Math.round(Number(bpmObj.common || min || 0));
  if (!min && !max && !common) {
    return "--";
  }
  if (min && max && min !== max) {
    return `${min}-${max} (${common})`;
  }
  return `${common || min || max}`;
}

function msToClock(ms) {
  const value = Number(ms || 0);
  if (!value || Number.isNaN(value)) {
    return "--:--";
  }
  const total = Math.floor(value / 1000);
  const minutes = Math.floor(total / 60);
  const seconds = total % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

function buildMapKey(artist, title, version) {
  return [artist || "", title || "", version || ""].join("|");
}

function normalizeMapDurationMs(ms) {
  const value = Number(ms || 0);
  if (!Number.isFinite(value) || value <= 0) {
    return 0;
  }
  return Math.max(1000, Math.round(value / 1000) * 1000);
}

function updateStableMapDuration(rawMs, force = false) {
  const normalized = normalizeMapDurationMs(rawMs);
  if (!normalized) {
    return currentTotalMs;
  }

  if (force || currentTotalMs <= 0) {
    currentTotalMs = normalized;
    return currentTotalMs;
  }

  if (currentPlaybackMs <= 0) {
    currentTotalMs = Math.max(currentTotalMs, normalized);
    return currentTotalMs;
  }

  if (Math.abs(normalized - currentTotalMs) >= 2500) {
    currentTotalMs = normalized;
  }

  return currentTotalMs;
}

function renderMapDuration(currentMs = 0, fullMs = 0, hasPlayback = false) {
  // Bail only when there is nothing to update: skins without #mapDuration
  // (e.g. ui-8) still mirror the timer into #ui-len, and the playback
  // globals (currentPlaybackMs/currentTotalMs) must keep advancing.
  const uiLenEl = document.getElementById("ui-len");
  if (!ui.mapDuration && !uiLenEl) return;

  const newMs = Number(currentMs) || 0;
  const stableTotalMs = updateStableMapDuration(fullMs);

  // Monotonic guard: ignore small backwards jumps (< 2 s) to prevent flicker
  if (newMs >= 0) {
    const delta = newMs - currentPlaybackMs;
    if (delta >= 0 || delta < -2000 || currentPlaybackMs <= 0) {
      currentPlaybackMs = newMs;
    }
  }

  // Sync progress bar
  if (ui.drainBar) {
    if (stableTotalMs > 0) {
      const clampedPlaybackMs = Math.max(0, Math.min(currentPlaybackMs, stableTotalMs));
      const pct = Math.max(0, Math.min(100, (clampedPlaybackMs / stableTotalMs) * 100));
      ui.drainBar.style.width = pct.toFixed(2) + "%";
    } else {
      ui.drainBar.style.width = "0%";
    }
  }

  if (!stableTotalMs) {
    if (ui.mapDuration && ui.mapDuration.textContent !== "--:--") {
      ui.mapDuration.textContent = "--:--";
    }
    const lenEl = document.getElementById("ui-len");
    if (lenEl && lenEl.textContent !== "--:--") {
      lenEl.textContent = "--:--";
    }
    return;
  }

  const left = hasPlayback || currentPlaybackMs > 0
    ? (currentPlaybackMs > 0 ? msToClock(currentPlaybackMs) : "0:00")
    : "0:00";
  const text = left + " / " + msToClock(stableTotalMs);
  if (ui.mapDuration && ui.mapDuration.textContent !== text) {
    ui.mapDuration.textContent = text;
  }
  const lenEl = document.getElementById("ui-len");
  if (lenEl && lenEl.textContent !== text) {
    lenEl.textContent = text;
  }
}

function syncMapTitleMarquee() {
  if (_OWN_MOTION) return;
  if (mapTitleSyncRaf) {
    cancelAnimationFrame(mapTitleSyncRaf);
  }

  mapTitleSyncRaf = requestAnimationFrame(() => {
    // 1. Sync main title marquee
    if (ui.mapTitleWrap && ui.mapTitleTrack && ui.mapTitle && ui.mapTitleGhost) {
      syncSingleMarquee(ui.mapTitleWrap, ui.mapTitleTrack, ui.mapTitle, ui.mapTitleGhost);
    }
    // 2. Sync skin drawer title marquee
    if (ui.skinMapTitleWrap && ui.skinMapTitleTrack && ui.skinMapTitle && ui.skinMapTitleGhost) {
      syncSingleMarquee(ui.skinMapTitleWrap, ui.skinMapTitleTrack, ui.skinMapTitle, ui.skinMapTitleGhost);
    }
  });
}

function syncSingleMarquee(wrap, track, title, ghost) {
  const wrapWidth = wrap.clientWidth;
  const titleWidth = title.scrollWidth;
  const gap = 40;

  wrap.classList.remove("has-marquee");
  track.classList.remove("is-marquee");
  track.style.removeProperty("--title-shift");
  track.style.removeProperty("--title-duration");

  if (!wrapWidth || !titleWidth || titleWidth <= wrapWidth + 6) {
    return;
  }

  const shift = titleWidth + gap;
  const duration = Math.max(10, shift / 38);
  track.style.setProperty("--title-shift", `${shift}px`);
  track.style.setProperty("--title-duration", `${duration.toFixed(2)}s`);
  track.classList.add("is-marquee");
  wrap.classList.add("has-marquee");
}

function setMapTitleText(text) {
  const value = String(text || "Waiting for beatmap...").replace(/\s+/g, " ").trim() || "Waiting for beatmap...";
  if (ui.mapTitle) {
    ui.mapTitle.textContent = value;
  }
  if (ui.mapTitleGhost) {
    ui.mapTitleGhost.textContent = value;
  }
  // Mirror to the skinMapTitle used in ui-4/5/6 expanded drawers
  if (ui.skinMapTitle) {
    ui.skinMapTitle.textContent = value;
  }
  if (ui.skinMapTitleGhost) {
    ui.skinMapTitleGhost.textContent = value;
  }
  syncMapTitleMarquee();
}

function hasDanResultOnScreen() {
  return !!String(lastDanRaw || "").trim();
}

function startMapTransition() {
  setChartGenerating(false);
  setChartButtonReady(false);
  clearTimeout(prog_finishTimeout);
  clearTimeout(_transitionSafetyTimer);
  prog_wasPlaying = false;
  prog_lastMs = 0;
  prog_lastAcc = 0;
  prog_isPaused = false;
  prog_lastSeenMs = -1;
  prog_playingAt = 0;
  _cachedBpmRange = null;
  if (ui.pausedOverlay) ui.pausedOverlay.classList.remove("is-visible");
  currentPlaybackMs = 0;
  currentTotalMs = 0;
  ui.panel.classList.remove("is-loading");
  ui.panel.classList.add("is-map-transition");
  if (ui.progressWrap) {
    ui.progressWrap.classList.remove("showing", "paused", "finished");
  }
  if (ui.drainBar) {
    ui.drainBar.style.width = "0%";
  }

  if (_CURRENT_SKIN === "10" || _CURRENT_SKIN === "11" || _CURRENT_SKIN === "12" || _CURRENT_SKIN === "13" || _CURRENT_SKIN === "14" || _CURRENT_SKIN === "15") {
    _startProposalsComputingAnimation();
  }

  // Only use the full blackout transition when we are replacing an existing
  // dan result. On first load there is nothing stale to hide, so keep the
  // normal loading screen visible instead of masking the whole overlay.
  if (!hasDanResultOnScreen()) {
    isMapTransitioning = false;
    ui.panel.classList.remove("is-loading", "is-map-transition");
    return;
  }

  isMapTransitioning = true;
  ui.panel.classList.remove("is-loading");
  ui.panel.classList.add("is-map-transition");

  // Safety: if no result arrives in 10 s, stop hiding the overlay.
  _transitionSafetyTimer = setTimeout(() => {
    if (isMapTransitioning) {
      finishMapTransition();
      applyLoading("Computing");
    }
  }, 10000);
}

function finishMapTransition() {
  clearTimeout(_transitionSafetyTimer);
  isMapTransitioning = false;
  ui.panel.classList.remove("is-map-transition");
  const activeHud = document.querySelector(".proposal-hud");
  if (activeHud) activeHud.classList.remove("map-transition");
}

function extractTimeState(payload) {
  const currentMs = Number(
    safeGet(payload, "menu.bm.time.current", safeGet(payload, "ms", 0)) || 0
  );
  const fullMs = Number(
    safeGet(
      payload,
      "menu.bm.time.mp3",
      safeGet(payload, "total_ms", safeGet(payload, "menu.bm.time.full", 0))
    ) || 0
  );
  const state = Number(safeGet(payload, "menu.state", safeGet(payload, "game_state", 0)) || 0);
  const playing = state === 2 || !!safeGet(payload, "playing", false);
  return { currentMs, fullMs, state, playing };
}

function parseDanOverlay(raw) {
  const lines = String(raw || "")
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);

  if (!lines.length) {
    return null;
  }

  // strip the common prefix; allow optional space before colon in case the
  // string is formatted "Est. Dan :" or similar
  const first = lines[0].replace(/^Est\.\s*Dan\s*:\s*/i, "").trim();
  let danName = first;
  let danSuffix = "";

  for (const candidate of DAN_NAMES) {
    if (first.startsWith(candidate)) {
      danName = candidate;
      danSuffix = first
        .slice(candidate.length)
        .replace(/^[\s\u00b7:|\-]+/, "")
        .trim();
      break;
    }
  }

  const metrics = lines[1] || "No metrics available";
  const details = lines[2] || "Chart: - | Mapper: -";
  const bands = lines[3] || "";
  const density = lines[4] || "";

  const chartMatch = details.match(/Chart:\s*([^|\u00b7]+)/i);
  const chart = chartMatch ? chartMatch[1].trim().toUpperCase() : "PATTERN";

  return {
    danName,
    danSuffix,
    metrics,
    details,
    bands,
    density,
    chart
  };
}

function paletteForDan(danName) {
  return DAN_PALETTES[danName] || DAN_PALETTES["4th Dan"];
}

function paletteToGradient(palette) {
  if (!palette || !palette.length) {
    return "linear-gradient(90deg, rgb(120,155,255), rgb(168,205,255))";
  }
  return `linear-gradient(90deg, ${palette.join(", ")})`;
}

function paletteMidColor(palette) {
  if (!palette || !palette.length) {
    return "rgb(120,155,255)";
  }
  return palette[Math.floor(palette.length / 2)];
}

function parseRGB(colorStr) {
  const m = String(colorStr).match(/(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/);
  return m ? [+m[1], +m[2], +m[3]] : [120, 155, 255];
}

// Relative luminance (0 = black, 1 = white) per WCAG formula
function relativeLuminance(rgb) {
  const [r, g, b] = rgb.map(c => {
    c /= 255;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/* ── Analysis rendering (shared by WS handler + mode toggle) ─────────── */
// Which difficulty number the MSD slot shows.
//
// "msd"  MinaCalc v527 (the build Etterna ships, computed by tools/bin/msd527.exe)
// "qsr"  Quaver Skill Rating (tools/bin/qsr/qsr.exe)
// "both" MSD in the slot and QSR in a secondary badge
//
// `payload.overall_msd` is the value the engine itself uses and is always
// present, so it is the last-resort fallback when the optional binaries are
// missing or the conversion was rejected.
//
// `payload.display_pending`: one of the two is still being worked out and comes
// on its own (_paintExtras).  Its place is kept, so nothing moves when it does.
let _qsrSeen = false;            // this PC gets a QSR (it needs .NET)
function _metricDisplay(payload) {
  const mode = _settings.displayMetric || "both";
  const dm = payload ? payload.display_msd : null;
  const dq = payload ? payload.display_qsr : null;
  const engineMsd = Number((payload && payload.overall_msd) || 0);
  const pending = !!(payload && payload.display_pending);
  const msd = dm && Number(dm.overall) > 0 ? Number(dm.overall) : pending && mode !== "off" ? 0 : engineMsd;
  const qsr = dq && Number(dq.qsr) > 0 ? Number(dq.qsr) : 0;
  if (qsr > 0) _qsrSeen = true;
  else if (payload && !pending && payload.mode !== "7k") _qsrSeen = false;
  const due = pending && _qsrSeen;

  if (mode === "qsr" && (qsr > 0 || due)) return { value: qsr, unit: "QSR", secondary: 0, secondaryUnit: "" };
  if (mode === "both" && (qsr > 0 || due)) return { value: msd, unit: "MSD", secondary: qsr > 0 ? qsr : -1, secondaryUnit: "QSR" };
  return { value: msd, unit: "MSD", secondary: 0, secondaryUnit: "" };
}

function _updateMetricLabels(unit) {
  const isQsr = (unit === "QSR");

  // Skin 1: .msd-unit
  document.querySelectorAll(".msd-unit").forEach(el => {
    el.textContent = isQsr ? "QSR" : "MSD";
  });

  // Skin 2: .c2-msd-unit
  document.querySelectorAll(".c2-msd-unit").forEach(el => {
    el.textContent = isQsr ? "QSR" : "MSD";
  });

  // Skin 3: .g3-stat-badge small (normal & ghost)
  document.querySelectorAll("#msdStatLbl, .msd-ghost-lbl, .g3-stat-badge:has(#danMetrics) small, .g3-stat-badge:has([data-mirror='danMetrics']) small").forEach(el => {
    el.textContent = isQsr ? "QSR" : "MSD";
  });

  // Skins with full-name headers
  document.querySelectorAll("#msdStatLbl").forEach(el => {
    if (_CURRENT_SKIN === "4" || _CURRENT_SKIN === "5" || _CURRENT_SKIN === "6") {
      el.textContent = isQsr ? "Quaver QSR" : "Etterna MSD";
    } else if (_CURRENT_SKIN === "7" || _CURRENT_SKIN === "10" || _CURRENT_SKIN === "11") {
      el.textContent = isQsr ? "QUAVER QSR" : "MINACALC MSD";
    } else if (_CURRENT_SKIN === "12") {
      el.textContent = isQsr ? "QUAVER_QSR" : "MINACALC_MSD";
    }
  });

  // Query by skin-specific parent selectors as backup
  document.querySelectorAll(".stat-box:has(#danMetrics) .stat-lbl, .p2-stat-box:has(#danMetrics) .p2-stat-lbl, .p3-stat-box:has(#danMetrics) .p3-stat-lbl").forEach(el => {
    el.textContent = isQsr ? "Quaver QSR" : "Etterna MSD";
  });
  document.querySelectorAll(".foot-item:has(#danMetrics) .foot-label, .p3-bento-card:has(#danMetrics) .k, .p4-rpm-box:has(#danMetrics) .k").forEach(el => {
    el.textContent = isQsr ? "QUAVER QSR" : "MINACALC MSD";
  });
  document.querySelectorAll(".p5-tcell:has(#danMetrics) .k").forEach(el => {
    el.textContent = isQsr ? "QUAVER_QSR" : "MINACALC_MSD";
  });

  // Skin 8: .stat-pill:has(#danMetrics) .lbl
  document.querySelectorAll(".stat-pill:has(#danMetrics) .lbl").forEach(el => {
    el.textContent = isQsr ? "QSR" : "MSD";
  });

  // Skin 9: .msd-label
  document.querySelectorAll(".msd-label").forEach(el => {
    el.textContent = isQsr ? "QSR" : "MSD";
  });

  // Generic data-bind="msd-lbl"
  document.querySelectorAll('[data-bind="msd-lbl"]').forEach(el => {
    el.textContent = isQsr ? "QSR" : "MSD";
  });
}

function _renderSecondaryMetric(secondary, secondaryUnit) {
  const el = document.getElementById("danSecondaryMetric");
  const ghostEl = document.getElementById("danSecondaryMetricGhost");
  const dotEl = document.getElementById("danSecDot");
  const valEl = document.getElementById("danSecondaryVal");
  const fallback = document.getElementById("danSecondaryMetricFallback");

  if (!(secondary > 0) && secondary !== -1) {          // -1: on its way
    if (el) el.style.display = "none";
    if (ghostEl) ghostEl.style.display = "none";
    if (dotEl) dotEl.style.display = "none";
    if (fallback) fallback.style.display = "none";
    return;
  }

  const unit = secondaryUnit || "QSR";
  const formattedVal = secondary > 0 ? secondary.toFixed(2) : "--.--";
  const textContent = `${unit} ${formattedVal}`;

  if (valEl) {
    valEl.textContent = formattedVal;
  }

  if (el) {
    if (!el.querySelector("#danSecondaryVal")) {
      el.textContent = textContent;
    }
    el.style.display = "";
  } else {
    let fb = fallback;
    if (!fb) {
      fb = document.createElement("div");
      fb.id = "danSecondaryMetricFallback";
      fb.style.cssText = [
        "position:fixed", "right:10px", "bottom:8px", "z-index:9999",
        "font:600 12px/1.2 system-ui,sans-serif", "letter-spacing:.06em",
        "color:rgba(255,255,255,.82)", "background:rgba(0,0,0,.42)",
        "padding:3px 7px", "border-radius:4px", "pointer-events:none",
        "text-shadow:0 1px 2px rgba(0,0,0,.7)",
      ].join(";");
      document.body.appendChild(fb);
    }
    fb.textContent = textContent;
    fb.style.display = "block";
  }

  if (ghostEl) {
    const ghostVal = ghostEl.querySelector('[data-mirror="danSecondaryVal"]');
    if (ghostVal) ghostVal.textContent = formattedVal;
    else if (!ghostEl.querySelector("#danSecondaryVal")) ghostEl.textContent = textContent;
    ghostEl.style.display = "";
  }

  if (dotEl) {
    dotEl.style.display = "";
  }
}

let _lastPayload = null;

// What a chart asks for, from its MSD skillsets: JACK, TECH, SPEED, STAMINA, or
// HYBRID when the best two are practically tied.  The small weights and the tie
// were fitted on packs whose name says the type (half of them kept apart: 84 %
// right without HYBRID, 94 % with it).
function _chartType(skillsets) {
  const v = (k) => Number(skillsets && skillsets[k]) || 0;
  const kinds = [
    ["JACK", Math.max(v("jackspeed"), v("chordjack")) * 1.03],
    ["TECH", v("technical") * 1.02],
    ["SPEED", v("stream")],
    ["STAMINA", Math.max(v("jumpstream"), v("handstream"), v("stamina"))],
  ].sort((a, b) => b[1] - a[1]);
  if (!(kinds[0][1] > 0)) return "";
  return kinds[0][1] - kinds[1][1] < 0.02 * kinds[0][1] ? "HYBRID" : kinds[0][0];
}

const _SKILLSET_LABELS = {
  stream: "STREAM", jumpstream: "JS", handstream: "HS",
  stamina: "STAM", jackspeed: "JACK", chordjack: "CJ", technical: "TECH",
};

// The best two MinaCalc skillsets, as the chart type label of skins 1-6 and 8
function _patternOf(skillsets) {
  const SKILLSET_FAMILY = {
    stream: "STREAM", jumpstream: "STREAM",
    handstream: "STAMINA", stamina: "STAMINA",
    jackspeed: "JACK", chordjack: "JACK",
    technical: "TECH",
  };
  const [top1, top2] = Object.entries(skillsets || {})
    .filter(([, v]) => Number(v) > 0)
    .sort((a, b) => Number(b[1]) - Number(a[1]));
  const lbl1 = top1 ? (_SKILLSET_LABELS[top1[0]] || top1[0].toUpperCase()) : "";
  const lbl2 = top2 ? (_SKILLSET_LABELS[top2[0]] || top2[0].toUpperCase()) : "";
  const showBoth = top2 && (Number(top2[1]) / Number(top1[1])) > 0.55;
  return {
    familyText: showBoth ? `${lbl1} · ${lbl2}` : (lbl1 || "PATTERN"),
    primaryFamily: top1 ? (SKILLSET_FAMILY[top1[0]] || "HYBRID") : "HYBRID",
  };
}

// The same for skins 10-15: the best one, and the J / P / X / A mini bars
function _paintSkillsets(skillsets) {
  const best = Object.entries(skillsets)
    .filter(([, v]) => Number(v) > 0)
    .sort((a, b) => Number(b[1]) - Number(a[1]))[0];
  const label = best ? (_SKILLSET_LABELS[best[0]] || best[0].toUpperCase()) : "PATTERN";
  document.querySelectorAll('[data-bind="skillset"], #ui-skillset').forEach(el => el.textContent = label);
  for (const [bar, key] of [["j", "jumpstream"], ["p", "handstream"], ["x", "stream"], ["a", "stamina"]]) {
    const el = document.getElementById(`jpxa-${bar}`) || document.querySelector(`[data-bar="${bar}"]`);
    if (el) el.style.width = `${Math.min(95, Math.max(15, Math.round(Number(skillsets[key] || 15) * 3.5)))}%`;
  }
}

// MSD or QSR that came after the dan (extra_scores.py, a busy PC): only their
// own places change.  The dan, its colours and its animation are left alone.
function _paintExtras(payload, before) {
  const now = _metricDisplay(payload), ms = _settings.reduceMotion === true ? 1 : 320;
  const fade = (el) => el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: ms, easing: "ease-out" });
  const msdNow = now.value !== before.value || now.unit !== before.unit;
  _updateMetricLabels(now.unit);
  _renderSecondaryMetric(now.secondary, now.secondaryUnit);
  if (now.secondary > 0 && before.secondary !== now.secondary) document.querySelectorAll("#danSecondaryVal, [data-mirror='danSecondaryVal']").forEach(fade);
  if (msdNow && (_CURRENT_SKIN === "7" || _CURRENT_SKIN === "8")) _animateSunnyMetric("danMetrics", before.value, now.value, ms * 2.5, 1);
  else if (msdNow) document.querySelectorAll('[data-bind="msd"], #danMetrics, [data-mirror="danMetrics"]').forEach((el) => {
    el.textContent = now.value > 0 ? now.value.toFixed(2) : "--.--";
    if (el.dataset.lastText != null) el.dataset.lastText = el.textContent;
    fade(el);
  });
  if (payload.mode === "7k") return;
  if (Number(_CURRENT_SKIN) >= 10) _paintSkillsets(payload.skillsets || {});
  else if (ui.chartFamily) {
    const p = _patternOf(payload.skillsets);
    if (ui.chartFamily.textContent !== p.familyText) {
      ui.chartFamily.textContent = p.familyText;
      ui.chartFamily.setAttribute("data-family", p.primaryFamily);
      setAnimatedText(ui.badgeRight, p.familyText);
      fade(ui.chartFamily);
    }
  }
  if (typeof window.__danSkinExtras === "function") {
    try { window.__danSkinExtras({ chartType: _chartType(payload.skillsets), msd: now, pending: !!payload.display_pending }); } catch (err) { console.error(err); }
  }
}

// ── A map without a dan ─────────────────────────────────────────────────
// 6K, osu!taiko (map_format.py), or one the engine turned down: the same screen
// in every skin, as big and as round as its card.  It used to say "1st Dan, DP 0".
const _NO_DAN_CSS = `
  .no-dan { position: fixed; z-index: 14; box-sizing: border-box; container-type: size; overflow: hidden; pointer-events: none; background: #0a0d15; color: #f6f7fb; font-family: Archivo, 'Segoe UI', 'Noto Sans', system-ui, sans-serif; text-shadow: none; box-shadow: inset 0 0 0 1px rgba(255,255,255,.12); animation: noDanIn .22s ease-out both; }
  .no-dan-in { box-sizing: border-box; height: 100%; padding: 4px 14px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: clamp(3px, 6cqh, 16px); text-align: center; }
  .no-dan-k { padding: .3em .7em; border-radius: .4em; box-shadow: inset 0 0 0 1.5px #ff6a3d; color: #ff8a62; font-size: clamp(9px, min(3.6cqw, 11cqh), 22px); line-height: 1; font-weight: 800; white-space: nowrap; }
  .no-dan-k:empty { display: none; }
  .no-dan-t { font-size: clamp(12px, min(7.4cqw, 22cqh), 48px); line-height: 1; font-weight: 900; letter-spacing: -.02em; white-space: nowrap; }
  .no-dan-s { font-size: clamp(9px, min(2.9cqw, 9cqh), 18px); line-height: 1.3; font-weight: 500; color: #aeb6c8; }
  @container (max-aspect-ratio: 1.2) { .no-dan-t { font-size: clamp(14px, 11cqw, 48px); white-space: normal; } .no-dan-k { font-size: clamp(11px, 7cqw, 24px); } .no-dan-s { font-size: clamp(10px, 5.4cqw, 18px); } }
  @container (max-height: 84px) { .no-dan-s { display: none; } }
  @container (max-height: 60px) { .no-dan-in { flex-direction: row; gap: 12px; } .no-dan-t { font-size: clamp(11px, min(4.6cqw, 48cqh), 24px); } }
  .reduce-motion .no-dan { animation: none; }
  .in-intro .no-dan { display: none; }
  html:not(.in-intro) .has-no-dan :is(.proposal-hud, #danPanel) { visibility: hidden; }
  @keyframes noDanIn { from { opacity: 0; } }
`;
let _noDanEl = null, _noDanWatch = null;

function _placeNoDan() {
  if (!_noDanEl) return;
  const box = (el) => { const r = el?.getBoundingClientRect(); return r && r.width > innerWidth * 0.5 && r.height > innerHeight * 0.3 ? r : null; };
  const card = [document.querySelector(".proposal-hud"), document.getElementById("danPanel"), document.getElementById("overlay")].find(box);
  const r = card ? box(card) : { left: 0, top: 0, width: innerWidth, height: innerHeight };
  _noDanEl.style.width = "100px";
  const z = _noDanEl.getBoundingClientRect().width / 100 || 1;        // the zoom some skins put on the page
  const px = (v) => `${v / z}px`;
  Object.assign(_noDanEl.style, { left: px(r.left), top: px(r.top), width: px(r.width), height: px(r.height),
    borderRadius: card ? getComputedStyle(card).borderRadius : "12px" });
}

// what: "6K", "osu!taiko"; "" for a 4K or 7K map that could not be rated; null: this one has a dan
function _showNoDan(what) {
  document.body.classList.toggle("has-no-dan", what !== null);
  if (what === null) {
    _noDanWatch?.disconnect();
    _noDanEl?.remove();
    _noDanEl = _noDanWatch = null;
    return;
  }
  finishMapTransition();
  _stopProposalsComputingAnimation();
  ui.panel.classList.remove("is-loading");
  setChartButtonReady(false);
  if (!_noDanEl) {
    if (!document.getElementById("noDanStyle")) {
      document.head.appendChild(Object.assign(document.createElement("style"), { id: "noDanStyle", textContent: _NO_DAN_CSS }));
    }
    _noDanEl = document.createElement("div");
    _noDanEl.className = "no-dan";
    _noDanEl.innerHTML = '<div class="no-dan-in"><div class="no-dan-k"></div><div class="no-dan-t"></div><div class="no-dan-s"></div></div>';
    document.documentElement.appendChild(_noDanEl);          // (out of the body, which some skins zoom)
    _noDanWatch = new ResizeObserver(_placeNoDan);
    [document.documentElement, ui.panel, document.querySelector(".proposal-hud")].forEach((el) => el && _noDanWatch.observe(el));
  }
  const say = (part, text) => { _noDanEl.querySelector(`.no-dan-${part}`).textContent = text; };
  say("k", what);
  say("t", what ? "Format not supported" : "No dan for this map");
  say("s", what ? "Only 4K and 7K maps have a dan" : "It could not be rated");
  _placeNoDan();
}

function _renderAnalysisPayload(payload) {
  _lastPayload = payload;
  const metricInfo = _metricDisplay(payload);
  try {
    _updateMetricLabels(metricInfo.unit);
    _renderSecondaryMetric(metricInfo.secondary, metricInfo.secondaryUnit);
  } catch (_) { }
  if (!payload) return;

  // ── Top-2 MinaCalc skillsets for chart type label ──────────────
  const { familyText, primaryFamily } = _patternOf(payload.skillsets);

  // ── Mod badge ──────────────────────────────────────────────────
  const modLabel = String(payload.mod || "");
  if (ui.modBadge) {
    ui.modBadge.textContent = modLabel;
    ui.modBadge.dataset.mod = modLabel;
    ui.modBadge.classList.remove("recalculating");
  }

  // ── Sunny Rebirth skin (ui-7) ──────────────────────────────────
  // Runs before the LN/7K/mode-specific early returns so the SR badge,
  // strain bars, map title and MANIA 4K/7K badge always update for
  // every map type (4K, 7K, LN) and every scoring mode.
  _updateSunnyRebirthSkin(payload);
  _updateHeroDanLazerSkin(payload);

  // ── Sunny Rebirth skin is SR-only ──────────────────────────────
  // No mode result screens (LN Course, Celestial, Signicial,
  // Shoegazer, 7K tier card) — the skin shows the map's Sunny SR and
  // nothing else.  Keep only the pieces the skin needs: metrics value,
  // chart readiness and map-transition cleanup.
  if (_CURRENT_SKIN === "7") {
    finishMapTransition();
    const metricsEl = document.getElementById("danMetrics");
    if (metricsEl) {
      const metricInfo = _metricDisplay(payload);
      _updateMetricLabels(metricInfo.unit);
      _renderSecondaryMetric(metricInfo.secondary, metricInfo.secondaryUnit);
      const msd = metricInfo.value;
      metricsEl.textContent = msd > 0 ? msd.toFixed(2) : "--.-";
    }
    setChartButtonReady(true);
    if (ui.density) { ui.density.innerHTML = ""; ui.density.classList.remove("has-data"); }
    return;
  }

  // ── Josh type shit skin (ui-9) ─────────────────────────────────
  if (_CURRENT_SKIN === "9") {
    finishMapTransition();
    _updateChromaStreamSkin(payload);
    setChartButtonReady(true);
    if (ui.density) { ui.density.innerHTML = ""; ui.density.classList.remove("has-data"); }
    return;
  }

  // ── Top 3 Selected Proposals (ui-10, ui-11, ui-12) + Pulse (ui-13) ──
  if (_CURRENT_SKIN === "10" || _CURRENT_SKIN === "11" || _CURRENT_SKIN === "12" || _CURRENT_SKIN === "13" || _CURRENT_SKIN === "14" || _CURRENT_SKIN === "15") {
    finishMapTransition();
    _updateProposalsSkin(payload);
    setChartButtonReady(true);
    if (ui.density) { ui.density.innerHTML = ""; ui.density.classList.remove("has-data"); }
    return;
  }

  // ── LN Course auto-override ─────────────────────────────────────
  // When the pipeline detects an LN map, ln_course takes priority over
  // whatever rice mode the user has selected.
  const lnCourse = payload.ln_course;
  if (_lnOverrideActive && lnCourse && lnCourse.label) {
    const lBeyond = Boolean(lnCourse.beyond);
    const lLabel = _lnName(lnCourse);
    const lShort = lBeyond ? "∞" : String(lnCourse.short || "");
    const lKey = String(lnCourse.stage_key || "1st");
    const lDp = Number(lnCourse.dp_ln || 0);
    const lFrac = lDp - Math.floor(lDp);
    const lSublevel = lFrac <= 0.20 ? "Low" : lFrac <= 0.40 ? "Mid-Low" : lFrac <= 0.60 ? "Mid" : lFrac <= 0.80 ? "Mid-High" : "High";
    const displayMsd = _metricDisplay(payload).value;

    lastDanRaw = `LN Course: ${lLabel}${lBeyond ? " (Beyond)" : ""}`;
    applyDanResult({
      danName: lLabel,
      danShort: lShort,
      dp: lDp,
      danSuffix: lBeyond ? "Beyond" : lSublevel,
      metrics: displayMsd > 0 ? displayMsd.toFixed(2) : "--.-",
      chart: familyText,
      chartColor: primaryFamily,
      lnCourseMode: true,
      lnCourseStage: lKey,
    });
    setChartButtonReady(true);
    if (ui.density) { ui.density.innerHTML = ""; ui.density.classList.remove("has-data"); }
    return;
  }

  // ── MSD unavailable guard ────────────────────────────────────────
  // Celestial / Signicial / Shoegazer all depend on MinaCalc skillsets.
  // When MSD failed the payload will have null for those fields. Instead of
  // silently falling through and showing Reform dans, show the reform result
  // with an "MSD error" annotation and the correct mode palette/badge.
  const celestial = payload.celestial;
  const _signicialRaw = payload.signicial;
  const _shoegazerRaw = payload.shoegazer;

  // ISOR Engine supports Reform, Celestial, and Signicial scoring modes
  const isIsorEngine = (payload.engine === "isor" || _settings.engine === "isor");
  if (isIsorEngine && _scoringMode !== "celestial" && _scoringMode !== "reform" && _scoringMode !== "signicial") {
    _scoringMode = "reform";
    _lnModePinned = false;
    _lnOverrideActive = false;
    _updateScoringModeBadge();
  }

  if (payload.mode === "7k" && payload.tier_7k) {
    const tDp = Number(payload.dp_7k || 0);
    lastDanRaw = "7K Tier: " + payload.tier_7k;
    applyDanResult({
      danName: payload.tier_7k,
      danShort: payload.tier_7k.substring(0, 3).toUpperCase(),
      dp: tDp,
      danSuffix: payload.sublevel_7k || "-",
      metrics: payload.sr > 0 ? payload.sr.toFixed(2) : "--.-",
      chart: "7K",
      chartColor: "HYBRID",
      mode7k: true,
      tier7k: payload.tier_7k,
    });
    setChartButtonReady(true);
    if (ui.density) { ui.density.innerHTML = ""; ui.density.classList.remove("has-data"); }
    return;
  }

  const _modeNeedsData = _scoringMode === "celestial" || _scoringMode === "signicial" || _scoringMode === "shoegazer";
  const _modeDataMissing =
    (_scoringMode === "celestial" && (!celestial || !celestial.label)) ||
    (_scoringMode === "signicial" && (!_signicialRaw || !_signicialRaw.label)) ||
    (_scoringMode === "shoegazer" && (!_shoegazerRaw || !_shoegazerRaw.label));

  if (_modeNeedsData && _modeDataMissing) {
    const _msdErrResult = {
      danName: String(payload.dan_label || "\u2013"),
      danShort: String(payload.dan_short || ""),
      dp: Number(payload.dp || 0),
      danSuffix: "MSD error",
      metrics: "--.-",
      chart: familyText,
      chartColor: primaryFamily,
    };
    if (_scoringMode === "celestial") {
      _msdErrResult.celestialMode = true;
      _msdErrResult.celestialTier = "Beginner";
    } else if (_scoringMode === "signicial") {
      _msdErrResult.signicialMode = true;
      _msdErrResult.signicialStage = "I";
    } else if (_scoringMode === "shoegazer") {
      _msdErrResult.shoegazerMode = true;
      _msdErrResult.shoegazerStage = "1st";
    }
    lastDanRaw = `Est. Dan: ${_msdErrResult.danName}`;
    applyDanResult(_msdErrResult);
    setChartButtonReady(false);
    if (ui.density) { ui.density.innerHTML = ""; ui.density.classList.remove("has-data"); }
    return;
  }

  // ── Celestial mode override ──────────────────────────────────────
  if (_scoringMode === "celestial" && celestial && celestial.label) {
    const cBeyond = Boolean(celestial.beyond);
    const cLabel = String(celestial.label);
    const cShort = cBeyond ? "∞" : String(celestial.short);
    const cConf = Number(celestial.confidence || 0);
    const confPct = Math.round(cConf * 100);
    const displayMsd = _metricDisplay(payload).value;

    const cDp = Number(celestial.dp_celestial || 0);
    const cFrac = cDp - Math.floor(cDp);
    const cSublevel = cFrac <= 0.20 ? "Low" : cFrac <= 0.40 ? "Mid-Low" : cFrac <= 0.60 ? "Mid" : cFrac <= 0.80 ? "Mid-High" : "High";

    lastDanRaw = `Celestial: ${cLabel}${cBeyond ? " (Beyond)" : ""}`;
    applyDanResult({
      danName: cLabel,
      danShort: cShort,
      dp: cDp,
      danSuffix: cBeyond ? "Beyond" : cSublevel,
      metrics: displayMsd > 0 ? displayMsd.toFixed(2) : "--.-",
      chart: familyText,
      chartColor: primaryFamily,
      celestialMode: true,
      celestialTier: String(celestial.tier || ""),
    });
    setChartButtonReady(true);
    if (ui.density) { ui.density.innerHTML = ""; ui.density.classList.remove("has-data"); }
    return;
  }

  // ── Signicial mode override ──────────────────────────────────────
  const signicial = _signicialRaw;
  if (_scoringMode === "signicial" && signicial && signicial.label) {
    const sBeyond = Boolean(signicial.beyond);
    const sLabel = _sigName(signicial);
    const sShort = sBeyond ? "∞" : String(signicial.short || "");
    const sKey = String(signicial.stage_key || "");
    const sDp = Number(signicial.dp_signicial || 0);
    const sFrac = sDp - Math.floor(sDp);
    const sSublevel = sFrac <= 0.20 ? "Low" : sFrac <= 0.40 ? "Mid-Low" : sFrac <= 0.60 ? "Mid" : sFrac <= 0.80 ? "Mid-High" : "High";
    const sSuffix = sBeyond ? "Beyond" : sSublevel;
    const displayMsd = _metricDisplay(payload).value;

    lastDanRaw = `Signicial: ${sLabel}${sBeyond ? " (Beyond)" : ""}`;
    applyDanResult({
      danName: sLabel,
      danShort: sShort,
      dp: sDp,
      danSuffix: sSuffix,
      metrics: displayMsd > 0 ? displayMsd.toFixed(2) : "--.-",
      chart: familyText,
      chartColor: primaryFamily,
      signicialMode: true,
      signicialStage: sKey,
    });
    setChartButtonReady(true);
    if (ui.density) { ui.density.innerHTML = ""; ui.density.classList.remove("has-data"); }
    return;
  }

  // ── Shoegazer mode override ──────────────────────────────────────
  const shoegazer = _shoegazerRaw;
  if (_scoringMode === "shoegazer" && shoegazer && shoegazer.label) {
    const gBeyond = Boolean(shoegazer.beyond);
    const gLabel = String(shoegazer.label);
    const gShort = gBeyond ? "∞" : String(shoegazer.short || "");
    const gKey = String(shoegazer.stage_key || "");
    const gDp = Number(shoegazer.dp_shoegazer || 0);
    const displayMsd = _metricDisplay(payload).value;
    const gFrac = gDp - Math.floor(gDp);
    const gSublevel = gFrac <= 0.20 ? "Low" : gFrac <= 0.40 ? "Mid-Low" : gFrac <= 0.60 ? "Mid" : gFrac <= 0.80 ? "Mid-High" : "High";
    const gSuffix = gBeyond ? "Beyond" : gSublevel;

    lastDanRaw = `Shoegazer: ${gLabel}${gBeyond ? " (Beyond)" : ""}`;
    applyDanResult({
      danName: gLabel,
      danShort: gShort,
      dp: gDp,
      danSuffix: gSuffix,
      metrics: displayMsd > 0 ? displayMsd.toFixed(2) : "--.-",
      chart: familyText,
      chartColor: primaryFamily,
      shoegazerMode: true,
      shoegazerStage: gKey,
    });
    setChartButtonReady(true);
    if (ui.density) { ui.density.innerHTML = ""; ui.density.classList.remove("has-data"); }
    return;
  }

  // ── Reform mode (default) ────────────────────────────────────────
  const label = String(payload.dan_label || "Unknown");
  const sublevel = String(payload.sublevel || "");
  const rBeyond = Boolean(payload.beyond);
  const displayMsd = _metricDisplay(payload).value;
  const displayName = label;
  const displaySuffix = rBeyond ? "Beyond" : (sublevel || "-");

  lastDanRaw = `Est. Dan: ${displayName}${rBeyond ? " (Beyond)" : ""}`;
  applyDanResult({
    danName: displayName,
    danShort: String(payload.dan_short || ""),
    dp: Number(payload.dp || 0),
    danSuffix: displaySuffix,
    metrics: displayMsd > 0 ? displayMsd.toFixed(2) : "--.-",
    chart: familyText,
    chartColor: primaryFamily,
  });
  setChartButtonReady(true);
  if (ui.density) { ui.density.innerHTML = ""; ui.density.classList.remove("has-data"); }
}

let _sunnyAnimReqs = {};
let _sunnyDotsInterval = null;

function _startSunnyDotsAnimation() {
  // skins 13 and 14 animate the wait themselves: these dots would land on their MSD
  if (_CURRENT_SKIN === "13" || _CURRENT_SKIN === "14" || _CURRENT_SKIN === "15") return;
  _stopSunnyDotsAnimation();
  let count = 1;
  const updateDots = () => {
    const dots = ".".repeat(count);
    const srEl = document.getElementById("ui-sr-num");
    if (srEl) srEl.textContent = dots;
    ["jbar", "pbar", "xbar", "abar"].forEach(bar => {
      const valEl = document.getElementById("val-" + bar);
      if (valEl) valEl.textContent = dots;
      const fillEl = document.getElementById("fill-" + bar);
      if (fillEl) fillEl.style.width = "0%";
    });
    const skillsetEl = document.getElementById("ui-skillset");
    if (skillsetEl) skillsetEl.textContent = dots;
    const msdEl = document.getElementById("danMetrics");
    if (msdEl) msdEl.textContent = dots;
    const statusEl = document.getElementById("ui-status");
    if (statusEl) {
      statusEl.textContent = "SCANNING" + dots;
      statusEl.style.color = "#aaaaaa";
    }
    count = (count % 3) + 1;
  };
  updateDots();
  _sunnyDotsInterval = setInterval(updateDots, 400);
}

function _stopSunnyDotsAnimation() {
  if (_sunnyDotsInterval) {
    clearInterval(_sunnyDotsInterval);
    _sunnyDotsInterval = null;
  }
}

function _animateSunnyMetric(id, start, end, duration = 800, decimals = 1, isWidth = false) {
  if (_sunnyAnimReqs[id]) window.cancelAnimationFrame(_sunnyAnimReqs[id]);
  let startTimestamp = null;
  const step = (timestamp) => {
    if (!startTimestamp) startTimestamp = timestamp;
    const progress = Math.min((timestamp - startTimestamp) / duration, 1);
    const ease = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
    const current = start + (end - start) * ease;
    const el = document.getElementById(id);
    if (el) {
      if (isWidth) {
        el.style.width = `${Math.min(100, Math.max(0, current))}%`;
      } else {
        el.textContent = current.toFixed(decimals);
      }
    }
    if (progress < 1) {
      _sunnyAnimReqs[id] = window.requestAnimationFrame(step);
    }
  };
  _sunnyAnimReqs[id] = window.requestAnimationFrame(step);
}

function _noSunnyMetric(id) {                       // not known, or not yet
  if (_sunnyAnimReqs[id]) window.cancelAnimationFrame(_sunnyAnimReqs[id]);
  const el = document.getElementById(id);
  if (el) el.textContent = "--.-";
}

function _updateSunnyRebirthSkin(payload) {
  _stopSunnyDotsAnimation();
  const srNumEl = document.getElementById("ui-sr-num");
  const overlay = document.getElementById("overlay");
  if (overlay) overlay.classList.remove("computing-mode");
  if (!srNumEl || !payload) return;

  const srVal = _starRating(payload);
  const prevSR = parseFloat(srNumEl.textContent) || 0;

  if (typeof window.__applySunnyPalette === "function") {
    window.__applySunnyPalette(srVal);
  }

  _animateSunnyMetric("ui-sr-num", prevSR, srVal, 800, 2);

  const debugData = payload.debug?.sr_result || payload.debug || {};
  const jbar = Number(payload.jbar_max ?? debugData.jbar_max ?? debugData.jbar ?? 0);
  const pbar = Number(payload.pbar_max ?? debugData.pbar_max ?? debugData.pbar ?? 0);
  const xbar = Number(payload.xbar_max ?? debugData.xbar_max ?? debugData.xbar ?? 0);
  const abar = Number(payload.abar_mean ?? debugData.abar_mean ?? debugData.abar ?? 0);

  const curJ = parseFloat(document.getElementById("val-jbar")?.textContent) || 0;
  const curP = parseFloat(document.getElementById("val-pbar")?.textContent) || 0;
  const curX = parseFloat(document.getElementById("val-xbar")?.textContent) || 0;
  const curA = parseFloat(document.getElementById("val-abar")?.textContent) || 0;

  _animateSunnyMetric("val-jbar", curJ, jbar, 800, 1);
  _animateSunnyMetric("fill-jbar", curJ, jbar, 800, 1, true);

  _animateSunnyMetric("val-pbar", curP, pbar, 800, 1);
  _animateSunnyMetric("fill-pbar", curP, pbar, 800, 1, true);

  _animateSunnyMetric("val-xbar", curX, xbar, 800, 1);
  _animateSunnyMetric("fill-xbar", curX, xbar, 800, 1, true);

  _animateSunnyMetric("val-abar", curA, abar, 800, 1);
  _animateSunnyMetric("fill-abar", curA, abar, 800, 1, true);

  const metricInfo = _metricDisplay(payload);
  _updateMetricLabels(metricInfo.unit);
  _renderSecondaryMetric(metricInfo.secondary, metricInfo.secondaryUnit);
  const msdVal = metricInfo.value;
  const curMsd = parseFloat(document.getElementById("danMetrics")?.textContent) || 0;
  if (msdVal > 0) _animateSunnyMetric("danMetrics", curMsd, msdVal, 800, 1);
  else _noSunnyMetric("danMetrics");

  const skillsetEl = document.getElementById("ui-skillset");
  if (skillsetEl) {
    const role = (payload.primary_role || payload.family || "RICE / GENERALIST").toUpperCase();
    skillsetEl.textContent = role;
  }

  const statusEl = document.getElementById("ui-status");
  if (statusEl) {
    statusEl.textContent = "READY";
    statusEl.style.color = "var(--star-accent)";
  }

  const mapTitleEl = document.getElementById("skinMapTitle");
  const mapGhostEl = document.getElementById("skinMapTitleGhost");
  if (mapTitleEl && payload) {
    const title = payload.title || payload.artist || "";
    const ver = payload.version ? ` [${payload.version}]` : "";
    if (title) {
      const fullTitle = title + ver;
      mapTitleEl.textContent = fullTitle;
      if (mapGhostEl) mapGhostEl.textContent = fullTitle;
      syncMapTitleMarquee();
    }
  }

  const keyModeEl = document.getElementById("ui-key-mode");
  if (keyModeEl && payload) {
    keyModeEl.textContent = payload.mode === "7k" ? "MANIA 7K" : "MANIA 4K";
  }
}

let _skin8DotsInterval = null;

function _startSkin8DotsAnimation() {
  if (_CURRENT_SKIN === "13" || _CURRENT_SKIN === "14" || _CURRENT_SKIN === "15") return;   // as above
  _stopSkin8DotsAnimation();
  let count = 1;
  const updateDots = () => {
    const dots = ".".repeat(count);
    const danEl = document.getElementById("ui-dan-name");
    if (danEl) {
      danEl.textContent = dots;
      danEl.style.fontSize = "";
      danEl.style.letterSpacing = "";
    }
    const intEl = document.getElementById("ui-dp-int");
    if (intEl) intEl.textContent = dots;
    const decEl = document.getElementById("ui-dp-dec");
    if (decEl) decEl.textContent = ".";
    const tierEl = document.getElementById("ui-tier");
    if (tierEl) tierEl.textContent = "SYS_PROC";
    const pillsContainer = document.getElementById("ui-pills");
    if (pillsContainer) {
      pillsContainer.innerHTML = "";
      for (let i = 1; i <= 5; i++) {
        const p = document.createElement("div");
        p.className = "pill";
        pillsContainer.appendChild(p);
      }
    }
    const msdEl = document.getElementById("danMetrics");
    if (msdEl) msdEl.textContent = dots;
    const srEl = document.getElementById("ui-sr");
    if (srEl) srEl.textContent = dots;
    const bpmEl = document.getElementById("ui-bpm");
    if (bpmEl) bpmEl.textContent = dots;
    const lenEl = document.getElementById("ui-len");
    if (lenEl) lenEl.textContent = dots;

    count = (count % 3) + 1;
  };
  updateDots();
  _skin8DotsInterval = setInterval(updateDots, 400);
}

function _stopSkin8DotsAnimation() {
  if (_skin8DotsInterval) {
    clearInterval(_skin8DotsInterval);
    _skin8DotsInterval = null;
  }
}

function _animateHeroDP(startDP, endDP, duration = 800) {
  if (_sunnyAnimReqs["hero_dp"]) window.cancelAnimationFrame(_sunnyAnimReqs["hero_dp"]);
  let startTimestamp = null;
  const step = (timestamp) => {
    if (!startTimestamp) startTimestamp = timestamp;
    const progress = Math.min((timestamp - startTimestamp) / duration, 1);
    const ease = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
    const current = startDP + (endDP - startDP) * ease;
    const splitStr = current.toFixed(2).split(".");
    const intEl = document.getElementById("ui-dp-int");
    const decEl = document.getElementById("ui-dp-dec");
    if (intEl) intEl.textContent = splitStr[0];
    if (decEl) decEl.textContent = "." + (splitStr[1] || "00");
    if (progress < 1) {
      _sunnyAnimReqs["hero_dp"] = window.requestAnimationFrame(step);
    }
  };
  _sunnyAnimReqs["hero_dp"] = window.requestAnimationFrame(step);
}

function _updateHeroDanLazerSkin(payload) {
  _stopSkin8DotsAnimation();
  _stopSunnyDotsAnimation();
  const overlay = document.getElementById("overlay");
  if (overlay) overlay.classList.remove("computing-mode");
  const danNameEl = document.getElementById("ui-dan-name");
  if (!danNameEl || !payload) return;

  let category = "REFORM 4K";
  let danName = String(payload.dan_label || "1st Dan").toUpperCase();
  let dpVal = Number(payload.dp || 0);
  let palette = null;

  if (payload.mode === "7k" && payload.tier_7k) {
    category = "7K";
    danName = String(payload.tier_7k).toUpperCase();
    dpVal = Number(payload.dp_7k || 0);
    const tier7k = payload.tier_7k;
    palette = PALETTES_7K[tier7k] || PALETTES_7K[payload.dan_label] || paletteForDan(payload.dan_label) || PALETTES_7K["Gamma"];
  } else if (_lnOverrideActive && payload.ln_course && payload.ln_course.label) {
    category = "LN COURSE";
    danName = _lnName(payload.ln_course).toUpperCase();
    dpVal = Number(payload.ln_course.dp_ln || payload.ln_course.dp || 0);
    const stageKey = String(payload.ln_course.stage_key || "1st");
    palette = LN_COURSE_PALETTES[stageKey] || LN_COURSE_PALETTES["1st"];
  } else if (_scoringMode === "celestial" && payload.celestial && payload.celestial.label) {
    category = "CELESTIAL 4K";
    danName = String(payload.celestial.label).toUpperCase();
    dpVal = Number(payload.celestial.dp_celestial || payload.celestial.dp || 0);
    const tierKey = String(payload.celestial.tier || "Beginner");
    palette = CELESTIAL_PALETTES[tierKey] || CELESTIAL_PALETTES["Beginner"];
  } else if (_scoringMode === "signicial" && payload.signicial && payload.signicial.label) {
    category = "SIGNICIAL 4K";
    danName = _sigName(payload.signicial).toUpperCase();
    dpVal = Number(payload.signicial.dp_signicial || payload.signicial.dp || 0);
    const stageKey = String(payload.signicial.stage_key || "I");
    palette = SIGNICIAL_PALETTES[stageKey] || SIGNICIAL_PALETTES["I"];
  } else if (_scoringMode === "shoegazer" && payload.shoegazer && payload.shoegazer.label) {
    category = "SHOEGAZER 4K";
    danName = String(payload.shoegazer.label).toUpperCase();
    dpVal = Number(payload.shoegazer.dp_shoegazer || payload.shoegazer.dp || 0);
    const stageKey = String(payload.shoegazer.stage_key || "1st");
    palette = SHOEGAZER_PALETTES[stageKey] || SHOEGAZER_PALETTES["1st"];
  } else {
    category = "REFORM 4K";
    danName = String(payload.dan_label || "1st Dan").toUpperCase();
    dpVal = Number(payload.dp || 0);
    palette = paletteForDan(payload.dan_label || danName) || DAN_PALETTES["1st Dan"];
  }

  window.__currentPalette = palette;

  const catEl = document.getElementById("ui-category");
  if (catEl) catEl.textContent = category;

  danNameEl.textContent = danName;

  // Dynamic font scaling for long tier names (e.g. Celestial TRANSCENDENCE, INTERMEDIATE, GRANDMASTER)
  if (danName.length >= 13) {
    danNameEl.style.fontSize = "22px";
    danNameEl.style.letterSpacing = "0.5px";
  } else if (danName.length >= 11) {
    danNameEl.style.fontSize = "26px";
    danNameEl.style.letterSpacing = "1px";
  } else if (danName.length >= 9) {
    danNameEl.style.fontSize = "31px";
    danNameEl.style.letterSpacing = "1.5px";
  } else {
    danNameEl.style.fontSize = "";
    danNameEl.style.letterSpacing = "";
  }

  const isBeyond = (
    (_scoringMode === "signicial" && Boolean(payload.signicial?.beyond)) ||
    (_scoringMode === "celestial" && Boolean(payload.celestial?.beyond)) ||
    (_scoringMode === "shoegazer" && Boolean(payload.shoegazer?.beyond)) ||
    (_scoringMode === "ln_course" && Boolean(payload.ln_course?.beyond))
  );
  const decPart = Math.abs(dpVal % 1);
  let tierName = "LOW";
  let pillCount = 1;
  if (isBeyond) { tierName = "BEYOND"; pillCount = 5; }
  else if (decPart > 0.80) { tierName = "HIGH"; pillCount = 5; }
  else if (decPart > 0.60) { tierName = "MID-HIGH"; pillCount = 4; }
  else if (decPart > 0.40) { tierName = "MID"; pillCount = 3; }
  else if (decPart > 0.20) { tierName = "MID-LOW"; pillCount = 2; }

  const tierEl = document.getElementById("ui-tier");
  if (tierEl) tierEl.textContent = tierName;

  const pillsContainer = document.getElementById("ui-pills");
  if (pillsContainer) {
    pillsContainer.innerHTML = "";
    for (let i = 1; i <= 5; i++) {
      const p = document.createElement("div");
      const isAct = i <= pillCount;
      p.className = `pill ${isAct ? "active" : ""}`;
      if (isAct) {
        const t = pillCount > 1 ? (i - 1) / (pillCount - 1) : 1.0;
        const pColor = palette
          ? (palette.length > 1
            ? palette[Math.min(palette.length - 1, Math.floor(t * (palette.length - 1)))]
            : palette[0])
          : c1;
        const alpha = (0.5 + t * 0.5).toFixed(2);
        p.style.backgroundColor = pColor;
        p.style.opacity = alpha;
        p.style.boxShadow = `0 0 ${Math.round(3 + t * 9)}px ${pColor}`;
      }
      pillsContainer.appendChild(p);
    }
  }

  const curInt = parseInt(document.getElementById("ui-dp-int")?.textContent) || 0;
  const curDecStr = (document.getElementById("ui-dp-dec")?.textContent || ".00").replace(".", "");
  const curDec = parseFloat("0." + curDecStr) || 0;
  const prevDP = curInt + curDec;
  _animateHeroDP(prevDP, _dpShown(dpVal), 800);

  const c1 = palette ? palette[0] : "#f94d79";
  const c2 = palette ? (palette[palette.length - 1] || palette[0]) : "#3080f0";
  const pillarGrad = palette
    ? `linear-gradient(180deg, ${[...palette, palette[0]].join(", ")})`
    : "linear-gradient(180deg, var(--c1), var(--c2), var(--c1))";
  document.documentElement.style.setProperty("--c1", c1);
  document.documentElement.style.setProperty("--c2", c2);
  document.documentElement.style.setProperty("--c-pillar-grad", pillarGrad);

  const mapTitleEl = document.getElementById("skinMapTitle");
  const mapGhostEl = document.getElementById("skinMapTitleGhost");
  if (mapTitleEl && payload) {
    const title = payload.title || payload.artist || "";
    const ver = payload.version ? ` [${payload.version}]` : "";
    if (title) {
      const fullTitle = title + ver;
      mapTitleEl.textContent = fullTitle;
      if (mapGhostEl) mapGhostEl.textContent = fullTitle;
      syncMapTitleMarquee();
    }
  }

  const metricInfo = _metricDisplay(payload);
  _updateMetricLabels(metricInfo.unit);
  _renderSecondaryMetric(metricInfo.secondary, metricInfo.secondaryUnit);
  const msdVal = metricInfo.value;
  const curMsd = parseFloat(document.getElementById("danMetrics")?.textContent) || 0;
  if (msdVal > 0) _animateSunnyMetric("danMetrics", curMsd, msdVal, 800, 1);
  else _noSunnyMetric("danMetrics");

  const srVal = Number(payload.osu_sr || 0) || _starRating(payload);
  const curSr = parseFloat(document.getElementById("ui-sr")?.textContent) || 0;
  _animateSunnyMetric("ui-sr", curSr, srVal, 800, 2);

  const bpmEl = document.getElementById("ui-bpm");
  if (bpmEl) bpmEl.textContent = payload.bpm ? Math.round(Number(payload.bpm)) : "--";

  const lenEl = document.getElementById("ui-len");
  if (lenEl) {
    const totalMs = payload.duration_s ? payload.duration_s * 1000 : (stableTotalMs || 0);
    const leftMs = (currentPlaybackMs > 0) ? currentPlaybackMs : 0;
    if (totalMs > 0) {
      const leftStr = msToClock(leftMs);
      const totalStr = msToClock(totalMs);
      lenEl.textContent = `${leftStr} / ${totalStr}`;
    } else {
      lenEl.textContent = "--:--";
    }
  }
}

// ── Skin 9 (Josh type shit) Logic & Computing Animation ──────────────
const GREEK_DAN_SYMBOLS = {
  "Alpha": "α",
  "Beta": "β",
  "Gamma": "γ",
  "Delta": "δ",
  "Epsilon": "ε",
  "Zeta": "ζ",
  "Eta": "η",
  "Theta": "θ",
  "Iota": "ι",
  "Kappa": "κ",
};

const NUMERIC_DAN_MAP = {
  "1st Dan": "1ST",
  "2nd Dan": "2ND",
  "3rd Dan": "3RD",
  "4th Dan": "4TH",
  "5th Dan": "5TH",
  "6th Dan": "6TH",
  "7th Dan": "7TH",
  "8th Dan": "8TH",
  "9th Dan": "9TH",
  "10th Dan": "10TH",
};

const CELESTIAL_SYMBOLS = {
  "Beginner": "BEG",
  "Intermediate": "INT",
  "Expert": "EXP",
  "Mastery": "MAS",
  "Ascension": "ASC",
  "Transcendence": "TRA",
  "Singularity": "SNG",
};

const SIGNICIAL_SYMBOLS = {
  "I": "I", "II": "II", "III": "III", "IV": "IV", "V": "V",
  "VI": "VI", "VII": "VII", "VIII": "VIII", "IX": "IX", "X": "X",
  "XI": "α", "XII": "β", "XIII": "γ", "XIV": "δ",
  "LastStage": "ε", "ExtraStageI": "ζ", "ExtraStageII": "η", "ExtraStageIII": "θ",
};

// The dans of Signicial are named as Reform's: "Stage VII" is the 7th Dan, and from
// XI up they are already Alpha, Beta...  ("Motivation" and the like are only subtitles)
const _sigNumeral = (key) => ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"].indexOf(String(key || "")) + 1;      // 0: a Greek one
function _sigName(sig) {
  const n = _sigNumeral(sig.stage_key);
  return n ? `${n}${["st", "nd", "rd"][n - 1] || "th"} Dan` : String(sig.label || "");
}

const SHOEGAZER_SYMBOLS = {
  "1st": "1ST", "2nd": "2ND", "3rd": "3RD", "4th": "4TH", "5th": "5TH",
  "6th": "6TH", "7th": "7TH", "8th": "8TH", "9th": "9TH", "10th": "10TH",
  "Luminal": "LUM", "Tachyon": "TAC",
};

// The level in its own characters, as it is written on the maps
const LN_COURSE_SYMBOLS = {
  "1st": "一", "2nd": "二", "3rd": "三", "4th": "四", "5th": "五", "6th": "六", "7th": "七", "8th": "八", "9th": "九", "10th": "十",
  "Yoake": "夜明", "Yuugure": "夕暮", "Yoru": "夜", "Yami": "闇", "Yume": "夢", "Yokaze": "夜風",
};

// "夕暮れ Yuugure" -> "Yuugure": the characters are the emblem, the name is only text
function _lnName(ln) {
  const key = String(ln.stage_key || "");
  return LN_COURSE_SYMBOLS[key] && !/^\d/.test(key) ? key : String(ln.label || "");
}
function _lnEmblem(key) {
  const at = Object.keys(LN_COURSE_SYMBOLS).indexOf(String(key));
  return at < 0 ? "" : `result/emblems/ln-${at + 1}.webp`;
}

function _getDanColorForSkin9(danLabel, pal) {
  if (!pal || !pal.length) return "#F74080";
  // Select the vibrant signature color from the system's DAN_PALETTES
  if (danLabel === "Alpha" && pal[1]) return pal[1];
  if (danLabel === "Beta" && pal[1]) return pal[1];
  if (danLabel === "Gamma" && pal[1]) return pal[1];
  if (danLabel === "Delta" && pal[1]) return pal[1];
  if (danLabel === "Zeta" && pal[1]) return pal[1];
  if (danLabel === "Theta" && pal[1]) return pal[1];
  if (danLabel === "Iota" && pal[1]) return pal[1];
  if (danLabel === "Kappa" && pal[0]) return pal[0];
  return pal[0];
}

function _getSkin9SublevelInfo(sublevelStr) {
  if (!sublevelStr) return { tag: "MID", mod: "" };
  const s = String(sublevelStr).toUpperCase().trim();
  if (s.includes("MID-LOW") || s === "MID LOW") return { tag: "MID-LOW", mod: "-" };
  if (s.includes("MID-HIGH") || s === "MID HIGH") return { tag: "MID-HIGH", mod: "+" };
  if (s.includes("LOW")) return { tag: "LOW", mod: "--" };
  if (s.includes("HIGH")) return { tag: "HIGH", mod: "++" };
  if (s.includes("BEYOND")) return { tag: "BEYOND", mod: "∞" };
  return { tag: "MID", mod: "" };
}

let _skin9SymbolInterval = null;
let _skin9ScrambleInterval = null;
let _skin9IsComputing = false;

function _startSkin9ComputingAnimation() {
  if (_CURRENT_SKIN !== "9") return;
  if (_skin9IsComputing) return;
  _skin9IsComputing = true;

  const overlayEl = document.getElementById("overlay");
  if (overlayEl) overlayEl.classList.add("computing-mode");
  document.documentElement.style.setProperty("--dan-color", "#888888");

  const uiSymbol = document.getElementById("ui-symbol");
  const uiDanName = document.getElementById("ui-dan-name");
  const uiTierTag = document.getElementById("ui-tier-tag");
  const msdEl = document.getElementById("danMetrics");

  if (uiSymbol) uiSymbol.classList.add("computing-jitter");
  if (uiDanName) uiDanName.textContent = "CALCULATING...";
  if (uiTierTag) uiTierTag.textContent = "PROC";

  const GLITCH_SYMBOLS = ['1ST', '2ND', '3RD', '4TH', '5TH', '6TH', '7TH', '8TH', '9TH', '10TH', 'α', 'β', 'γ', 'δ', 'ε', 'ζ', 'η', 'θ', 'ι', 'κ'];
  const MODS = ['--', '-', '', '+', '++'];

  clearInterval(_skin9SymbolInterval);
  _skin9SymbolInterval = setInterval(() => {
    if (uiSymbol) {
      const randSym = GLITCH_SYMBOLS[Math.floor(Math.random() * GLITCH_SYMBOLS.length)];
      const randMod = MODS[Math.floor(Math.random() * MODS.length)];
      uiSymbol.textContent = `${randSym}${randMod}`;
    }
  }, 60);

  clearInterval(_skin9ScrambleInterval);
  _skin9ScrambleInterval = setInterval(() => {
    if (msdEl) {
      msdEl.textContent = (Math.random() * 30 + 10).toFixed(2);
    }
  }, 60);
}

function _stopSkin9ComputingAnimation() {
  if (_CURRENT_SKIN !== "9") return;
  _skin9IsComputing = false;
  clearInterval(_skin9SymbolInterval);
  clearInterval(_skin9ScrambleInterval);
  _skin9SymbolInterval = null;
  _skin9ScrambleInterval = null;

  const overlayEl = document.getElementById("overlay");
  if (overlayEl) overlayEl.classList.remove("computing-mode");

  const uiSymbol = document.getElementById("ui-symbol");
  if (uiSymbol) uiSymbol.classList.remove("computing-jitter");
}

function _updateChromaStreamSkin(payload) {
  if (!payload || typeof payload !== "object") return;

  const uiSymbol = document.getElementById("ui-symbol");
  const uiDanName = document.getElementById("ui-dan-name");
  const uiTierTag = document.getElementById("ui-tier-tag");
  const msdEl = document.getElementById("danMetrics");
  if (!uiSymbol || !uiDanName || !uiTierTag) return;

  _stopSkin9ComputingAnimation();

  let symbol = "--";
  let title = "DAN";
  let tierTag = "MID";
  let mod = "";
  let danColor = "#F74080";

  const celestial = payload.celestial;
  const signicial = payload.signicial;
  const shoegazer = payload.shoegazer;
  const lnCourse = payload.ln_course;

  if (payload.mode === "7k" && payload.tier_7k) {
    const tier7k = String(payload.tier_7k);
    const subInfo = _getSkin9SublevelInfo(payload.sublevel_7k);
    tierTag = subInfo.tag;
    mod = subInfo.mod;
    if (tier7k.includes("Dan")) {
      const numMatch = tier7k.match(/\d+/);
      const num = numMatch ? numMatch[0] : "1";
      const suf = num === "1" ? "ST" : num === "2" ? "ND" : num === "3" ? "RD" : "TH";
      symbol = `${num}${suf}${mod}`;
      title = "7K DAN";
    } else if (tier7k === "Gamma") {
      symbol = `γ${mod}`;
      title = "GAMMA";
    } else if (tier7k === "Azimuth") {
      symbol = `AZI${mod}`;
      title = "AZIMUTH";
    } else if (tier7k === "Zenith") {
      symbol = `ZEN${mod}`;
      title = "ZENITH";
    } else if (tier7k.includes("Stellium")) {
      symbol = tier7k.includes("Beyond") ? `+STE${mod}` : `STE${mod}`;
      title = "STELLIUM";
    } else {
      symbol = `${tier7k.substring(0, 3).toUpperCase()}${mod}`;
      title = tier7k.toUpperCase();
    }
    const pal = PALETTES_7K[tier7k] || PALETTES_7K["Gamma"];
    danColor = pal[0];
  } else if (_lnOverrideActive && lnCourse && lnCourse.label) {
    const lKey = String(lnCourse.stage_key || "1st");
    const lBeyond = Boolean(lnCourse.beyond);
    const subInfo = lBeyond ? { tag: "BEYOND", mod: "∞" } : _getSkin9SublevelInfo(lnCourse.sublevel);
    tierTag = subInfo.tag;
    mod = subInfo.mod;
    const baseSym = LN_COURSE_SYMBOLS[lKey] || lKey.substring(0, 3).toUpperCase();
    symbol = `${baseSym}${mod}`;
    title = "LN COURSE";
    const pal = LN_COURSE_PALETTES[lKey] || LN_COURSE_PALETTES["1st"];
    danColor = pal[0];
  } else if (_scoringMode === "celestial" && celestial && celestial.label) {
    const tier = String(celestial.tier || celestial.label).split(" ")[0];        // the label is "Ascension I"
    const subInfo = _getSkin9SublevelInfo(celestial.sublevel);
    tierTag = subInfo.tag;
    mod = subInfo.mod;
    const baseSym = CELESTIAL_SYMBOLS[tier] || tier.substring(0, 3).toUpperCase();
    symbol = `${baseSym}${mod}`;
    title = tier.toUpperCase();
    const pal = CELESTIAL_PALETTES[tier] || CELESTIAL_PALETTES["Beginner"];
    danColor = pal[0];
  } else if (_scoringMode === "signicial" && signicial && signicial.label) {
    const stage = String(signicial.stage_key || signicial.label);
    const subInfo = _getSkin9SublevelInfo(["Low", "Mid-Low", "Mid", "Mid-High", "High"][Math.min(4, Math.floor((Number(signicial.dp_signicial || 0) % 1) * 5))]);
    tierTag = subInfo.tag;
    mod = subInfo.mod;
    const baseSym = SIGNICIAL_SYMBOLS[stage] || stage;
    symbol = `${baseSym}${mod}`;
    title = _sigNumeral(stage) ? "DAN" : _sigName(signicial).toUpperCase();      // as Reform: "β- BETA"
    const pal = SIGNICIAL_PALETTES[stage] || SIGNICIAL_PALETTES["I"];
    danColor = pal[0];
  } else if (_scoringMode === "shoegazer" && shoegazer && shoegazer.label) {
    const stage = String(shoegazer.stage_key || shoegazer.label);
    const subInfo = _getSkin9SublevelInfo(shoegazer.sublevel);
    tierTag = subInfo.tag;
    mod = subInfo.mod;
    const baseSym = SHOEGAZER_SYMBOLS[stage] || stage.substring(0, 3).toUpperCase();
    symbol = `${baseSym}${mod}`;
    title = "SHOEGAZER";
    const pal = SHOEGAZER_PALETTES[stage] || SHOEGAZER_PALETTES["1st"];
    danColor = pal[0];
  } else {
    // Reform Mode (Default)
    const danLabel = String(payload.dan_label || "1st Dan");
    const subInfo = _getSkin9SublevelInfo(payload.dan_sublevel || payload.sublevel);
    tierTag = subInfo.tag;
    mod = subInfo.mod;

    if (NUMERIC_DAN_MAP[danLabel]) {
      symbol = `${NUMERIC_DAN_MAP[danLabel]}${mod}`;
      title = "DAN";
    } else if (GREEK_DAN_SYMBOLS[danLabel]) {
      symbol = `${GREEK_DAN_SYMBOLS[danLabel]}${mod}`;
      title = danLabel.toUpperCase();
    } else {
      symbol = `${danLabel.substring(0, 3).toUpperCase()}${mod}`;
      title = danLabel.toUpperCase();
    }
    const pal = DAN_PALETTES[danLabel] || DAN_PALETTES["1st Dan"];
    danColor = _getDanColorForSkin9(danLabel, pal);
  }

  uiSymbol.textContent = symbol;
  uiDanName.textContent = title;
  uiTierTag.textContent = tierTag;

  document.documentElement.style.setProperty("--dan-color", danColor);

  // Trigger cyberGlitch animation on change
  const hudMain = document.getElementById("hud-main");
  if (hudMain) {
    hudMain.classList.remove("glitch");
    void hudMain.offsetWidth;
    hudMain.classList.add("glitch");
  }

  // Update map title in skinMapTitle for marquee
  const mapTitleEl = document.getElementById("skinMapTitle");
  const mapGhostEl = document.getElementById("skinMapTitleGhost");
  if (mapTitleEl && payload) {
    const title = payload.title || payload.artist || "";
    const ver = payload.version ? ` [${payload.version}]` : "";
    if (title) {
      const fullTitle = title + ver;
      mapTitleEl.textContent = fullTitle;
      if (mapGhostEl) mapGhostEl.textContent = fullTitle;
      syncMapTitleMarquee();
    }
  }

  // Update MSD
  if (msdEl) {
    const metricInfo = _metricDisplay(payload);
    _updateMetricLabels(metricInfo.unit);
    _renderSecondaryMetric(metricInfo.secondary, metricInfo.secondaryUnit);
    const msd = metricInfo.value;
    const osuSr = Number(payload.osu_sr || 0) || _starRating(payload);
    const displayVal = msd > 0 ? msd.toFixed(2) : (osuSr > 0 && !payload.display_pending ? osuSr.toFixed(2) : "--.--");
    msdEl.textContent = displayVal;
  }
}

// Title, difficulty and artist as separate fields ([data-bind="map-title"],
// "map-diff", "map-artist"), for skins that lay them out apart (ui-13).
function _bindMapParts(src) {
  if (!src || !(src.title || src.artist)) return;
  const title = String(src.title || "").trim();
  const artist = String(src.artist || "").trim();
  let diff = String(src.version || src.diff_name || "").trim();
  if (diff.startsWith("[") && diff.endsWith("]")) diff = diff.slice(1, -1).trim();
  document.querySelectorAll('[data-bind="map-title"]').forEach(el => { el.textContent = title || artist; });
  document.querySelectorAll('[data-bind="map-artist"]').forEach(el => { el.textContent = title ? artist : ""; });
  document.querySelectorAll('[data-bind="map-diff"]').forEach(el => { el.textContent = diff; });
}

// ── Top 3 Selected Proposals (ui-10, ui-11, ui-12) ──────────────────
let _proposalsCalcInterval = null;
let _proposalsIsComputing = false;
let _lastDisplayedProposalDP = 11.98;

function _animateProposalDP(startDP, endDP, duration = 240) {
  if (_sunnyAnimReqs["prop_dp"]) window.cancelAnimationFrame(_sunnyAnimReqs["prop_dp"]);
  let startTimestamp = null;
  const intEls = Array.from(document.querySelectorAll('[data-bind="dp-int"], #ui-dp-int'));
  const decEls = Array.from(document.querySelectorAll('[data-bind="dp-dec"], #ui-dp-dec'));
  const step = (timestamp) => {
    if (!startTimestamp) startTimestamp = timestamp;
    const progress = Math.min((timestamp - startTimestamp) / duration, 1);
    const ease = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
    const current = startDP + (endDP - startDP) * ease;
    const splitStr = current.toFixed(2).split(".");
    const intVal = splitStr[0];
    const decVal = "." + (splitStr[1] || "00");
    for (let i = 0; i < intEls.length; i++) intEls[i].textContent = intVal;
    for (let i = 0; i < decEls.length; i++) decEls[i].textContent = decVal;
    if (progress < 1) {
      _sunnyAnimReqs["prop_dp"] = window.requestAnimationFrame(step);
    }
  };
  _sunnyAnimReqs["prop_dp"] = window.requestAnimationFrame(step);
}

function _startProposalsComputingAnimation() {
  if (_CURRENT_SKIN !== "10" && _CURRENT_SKIN !== "11" && _CURRENT_SKIN !== "12" && _CURRENT_SKIN !== "13" && _CURRENT_SKIN !== "14" && _CURRENT_SKIN !== "15") return;
  if (_proposalsIsComputing) return;
  _proposalsIsComputing = true;

  const hud = document.querySelector(".proposal-hud");
  if (hud) hud.classList.add("is-computing");

  // skins 13 to 15 animate the wait themselves, from what is seen (their skin.js)
  if (_CURRENT_SKIN === "13" || _CURRENT_SKIN === "14" || _CURRENT_SKIN === "15") return;
  document.querySelectorAll('[data-bind="tier-name"], #ui-tier').forEach(el => el.textContent = "SCANNING");

  const GLITCH_SYMBOLS = ['1ST', '2ND', '3RD', '4TH', '5TH', '6TH', '7TH', '8TH', '9TH', '10TH', 'α', 'β', 'γ', 'δ', 'ε', 'ζ', 'η', 'θ', 'ι', 'κ'];
  let pct = 0;

  const dpIntEls = Array.from(document.querySelectorAll('[data-bind="dp-int"], #ui-dp-int'));
  const dpDecEls = Array.from(document.querySelectorAll('[data-bind="dp-dec"], #ui-dp-dec'));
  const symEls = Array.from(document.querySelectorAll('[data-bind="symbol-mod"], [data-bind="symbol"], #ui-symbol'));
  const danEl10 = document.querySelector('#hud-10 [data-bind="dan-title"], #hud-10 #ui-dan-name');
  const danEl11 = document.querySelector('#hud-11 [data-bind="dan-title"], #hud-11 #ui-dan-name');
  const danEl12 = document.querySelector('#hud-12 [data-bind="dan-title"], #hud-12 #ui-dan-name');

  clearInterval(_proposalsCalcInterval);
  _proposalsCalcInterval = setInterval(() => {
    pct = Math.min(99, pct + Math.floor(Math.random() * 12 + 4));
    const randInt = Math.floor(Math.random() * 20 + 1).toString().padStart(2, '0');
    const randDec = Math.floor(Math.random() * 99).toString().padStart(2, '0');
    const randSym = GLITCH_SYMBOLS[Math.floor(Math.random() * GLITCH_SYMBOLS.length)];

    for (let i = 0; i < dpIntEls.length; i++) dpIntEls[i].textContent = randInt;
    for (let i = 0; i < dpDecEls.length; i++) dpDecEls[i].textContent = `.${randDec}`;
    for (let i = 0; i < symEls.length; i++) {
      symEls[i].textContent = randSym;
      if (symEls[i].dataset.bind === "symbol") symEls[i].dataset.len = String(Array.from(randSym).length);
    }

    if (_CURRENT_SKIN === "10" && danEl10) {
      danEl10.textContent = `SYNC ${pct}%`;
    } else if (_CURRENT_SKIN === "11" && danEl11) {
      const fakeRPM = Math.floor(6500 + Math.random() * 5500);
      danEl11.textContent = `${fakeRPM} RPM`;
    } else if (_CURRENT_SKIN === "12" && danEl12) {
      danEl12.textContent = `MSD_${randInt}.${randDec}`;
    }
  }, 75);
}

function _stopProposalsComputingAnimation() {
  if (_CURRENT_SKIN !== "10" && _CURRENT_SKIN !== "11" && _CURRENT_SKIN !== "12" && _CURRENT_SKIN !== "13" && _CURRENT_SKIN !== "14" && _CURRENT_SKIN !== "15") return;
  _proposalsIsComputing = false;
  if (_proposalsCalcInterval) {
    clearInterval(_proposalsCalcInterval);
    _proposalsCalcInterval = null;
  }
  if (_splitFlapTimer) {
    clearInterval(_splitFlapTimer);
    _splitFlapTimer = null;
  }
  const hud = document.querySelector(".proposal-hud");
  if (hud) hud.classList.remove("is-computing");
}

let _splitFlapTimer = null;
function _runSplitFlapText(targetText) {
  if (_splitFlapTimer) {
    clearInterval(_splitFlapTimer);
    _splitFlapTimer = null;
  }
  const chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#/_";
  const el = document.querySelector('#hud-11 [data-bind="dan-title"], #hud-11 #ui-dan-name');
  if (!el) return;
  let step = 0;
  const len = targetText.length;
  _splitFlapTimer = setInterval(() => {
    let out = "";
    for (let i = 0; i < len; i++) {
      if (i < Math.floor(step)) {
        out += targetText[i];
      } else {
        out += chars[Math.floor(Math.random() * chars.length)];
      }
    }
    el.textContent = out;
    step += 1.6;
    if (step >= len) {
      clearInterval(_splitFlapTimer);
      _splitFlapTimer = null;
      el.textContent = targetText;
    }
  }, 28);
}

let _lastProposalPayload = null;

function _updateProposalsSkin(payload) {
  if (!payload || typeof payload !== "object") return;
  _lastProposalPayload = payload;

  _stopProposalsComputingAnimation();

  // Trigger map transition animation
  const activeHud = document.querySelector(".proposal-hud");
  if (activeHud) {
    activeHud.classList.remove("map-transition");
    void activeHud.offsetWidth;
    activeHud.classList.add("map-transition");
    setTimeout(() => {
      if (activeHud) activeHud.classList.remove("map-transition");
    }, 650);
  }

  let category = "REFORM 4K";
  let danTitle = "ALPHA";
  let symbol = "α";
  let dpVal = 11.98;
  let palette = DAN_PALETTES["Alpha"] || ["rgb(70,60,180)", "rgb(220,65,80)", "rgb(245,225,45)"];
  let emblem = "";                        // skins 13-15: the icon of the tier, stage or LN level

  const celestial = payload.celestial;
  const signicial = payload.signicial;
  const shoegazer = payload.shoegazer;
  const lnCourse = payload.ln_course;

  if (payload.mode === "7k" && payload.tier_7k) {
    category = "7K MANIA";
    danTitle = String(payload.tier_7k).toUpperCase();
    dpVal = Number(payload.dp_7k || payload.dp || 0);
    palette = PALETTES_7K[payload.tier_7k] || PALETTES_7K["Gamma"];
    const tier7k = String(payload.tier_7k);
    if (tier7k.includes("Dan")) {
      const numMatch = tier7k.match(/\d+/);
      const num = numMatch ? numMatch[0] : "1";
      const suf = num === "1" ? "ST" : num === "2" ? "ND" : num === "3" ? "RD" : "TH";
      symbol = `${num}${suf}`;
    } else if (tier7k === "Gamma") symbol = "γ";
    else if (tier7k === "Azimuth") symbol = "AZI";
    else if (tier7k === "Zenith") symbol = "ZEN";
    else if (tier7k.includes("Stellium")) symbol = "STE";
    else symbol = tier7k.substring(0, 3).toUpperCase();
    const at7k = tier7k.includes("Dan") ? Number(tier7k.match(/\d+/)) : 11 + ["Gamma", "Azimuth", "Zenith", "Stellium"].findIndex((t) => tier7k.includes(t));
    if (at7k !== 10 || tier7k.includes("Dan")) emblem = `../result/emblems/k7-${at7k}.webp`;       // 10: a name that is not one of them
  } else if (_lnOverrideActive && lnCourse && lnCourse.label) {
    category = "LN COURSE";
    danTitle = _lnName(lnCourse).toUpperCase();
    dpVal = Number(lnCourse.dp_ln || lnCourse.dp || 0);
    const lKey = String(lnCourse.stage_key || "1st");
    palette = LN_COURSE_PALETTES[lKey] || LN_COURSE_PALETTES["1st"];
    symbol = LN_COURSE_SYMBOLS[lKey] || lKey.substring(0, 3).toUpperCase();
    if (_lnEmblem(lKey)) emblem = `../${_lnEmblem(lKey)}`;
  } else if (_scoringMode === "celestial" && celestial && celestial.label) {
    category = "CELESTIAL 4K";
    danTitle = String(celestial.label).toUpperCase();
    dpVal = Number(celestial.dp_celestial || celestial.dp || 0);
    const tier = String(celestial.tier || celestial.label).split(" ")[0];        // the label is "Ascension I"
    if (CELESTIAL_PNG[tier]) emblem = `../result/emblems/${tier.toLowerCase()}.webp`;
    palette = CELESTIAL_PALETTES[tier] || CELESTIAL_PALETTES["Beginner"];
    symbol = CELESTIAL_SYMBOLS[tier] || tier.substring(0, 3).toUpperCase();
  } else if (_scoringMode === "signicial" && signicial && signicial.label) {
    category = "SIGNICIAL 4K";
    danTitle = _sigName(signicial).toUpperCase();
    dpVal = Number(signicial.dp_signicial || signicial.dp || 0);
    const stage = String(signicial.stage_key || signicial.label), at = Object.keys(SIGNICIAL_SYMBOLS).indexOf(stage);
    if (at >= 0) emblem = `../result/emblems/sig-${at + 1}.webp`;
    palette = SIGNICIAL_PALETTES[stage] || SIGNICIAL_PALETTES["I"];
    symbol = SIGNICIAL_SYMBOLS[stage] || stage;
  } else if (_scoringMode === "shoegazer" && shoegazer && shoegazer.label) {
    category = "SHOEGAZER 4K";
    danTitle = String(shoegazer.label).toUpperCase();
    dpVal = Number(shoegazer.dp_shoegazer || shoegazer.dp || 0);
    const stage = String(shoegazer.stage_key || shoegazer.label);
    palette = SHOEGAZER_PALETTES[stage] || SHOEGAZER_PALETTES["1st"];
    symbol = SHOEGAZER_SYMBOLS[stage] || stage.substring(0, 3).toUpperCase();
  } else {
    // Reform Mode
    category = "REFORM 4K";
    const danLabel = String(payload.dan_label || "1st Dan");
    danTitle = danLabel.toUpperCase();
    dpVal = Number(payload.dp || 0);
    palette = paletteForDan(danLabel) || DAN_PALETTES["1st Dan"];
    if (NUMERIC_DAN_MAP[danLabel]) {
      symbol = NUMERIC_DAN_MAP[danLabel];
    } else if (GREEK_DAN_SYMBOLS[danLabel]) {
      symbol = GREEK_DAN_SYMBOLS[danLabel];
    } else {
      symbol = danLabel.substring(0, 3).toUpperCase();
    }
  }

  // Calculate decimal fraction and subtier
  const isBeyondMode = (
    (_scoringMode === "signicial" && Boolean(signicial?.beyond)) ||
    (_scoringMode === "celestial" && Boolean(celestial?.beyond)) ||
    (_scoringMode === "shoegazer" && Boolean(shoegazer?.beyond)) ||
    (_scoringMode === "ln_course" && Boolean(lnCourse?.beyond))
  );
  const decimalVal = isBeyondMode ? 1.0 : Math.max(0, dpVal - Math.floor(dpVal));
  let tierInfo = { name: "HIGH", mod: "++", count: 5 };
  if (isBeyondMode) tierInfo = { name: "BEYOND", mod: "++", count: 5 };
  else if (decimalVal < 0.20) tierInfo = { name: "LOW", mod: "--", count: 1 };
  else if (decimalVal < 0.40) tierInfo = { name: "MID-LOW", mod: "-", count: 2 };
  else if (decimalVal < 0.60) tierInfo = { name: "MID", mod: "", count: 3 };
  else if (decimalVal < 0.80) tierInfo = { name: "MID-HIGH", mod: "+", count: 4 };

  const symbolMod = `${symbol}${tierInfo.mod}`;

  // Parse palette colors to "r, g, b" strings
  function toRgbString(c) {
    if (!c) return "70, 60, 180";
    if (typeof c === "string" && c.startsWith("rgb")) {
      const match = c.match(/\d+[\s,]+\d+[\s,]+\d+/);
      return match ? match[0].replace(/\s+/g, ',') : "70, 60, 180";
    }
    return c;
  }
  const c1 = toRgbString(palette[0]);
  const c2 = toRgbString(palette[1] || palette[0]);
  const c3 = toRgbString(palette[2] || palette[1] || palette[0]);

  // Luminance for text contrast
  const parts1 = c1.split(',').map(Number);
  const lum1 = (0.299 * (parts1[0] || 0) + 0.587 * (parts1[1] || 0) + 0.114 * (parts1[2] || 0)) / 255;
  const contrastOnC1 = lum1 > 0.62 ? "#08090d" : "#ffffff";

  // Sunny Star Rating dynamic colors
  const srVal = _starRating(payload);
  const srColorBg = getStarBgColor(srVal);
  const srColorTxt = getStarTextColor(srVal);

  const applyData = () => {
    const root = document.documentElement;
    root.style.setProperty('--c1', c1);
    root.style.setProperty('--c2', c2);
    root.style.setProperty('--c3', c3);
    root.style.setProperty('--contrast-on-c1', contrastOnC1);
    root.style.setProperty('--sr-bg', srColorBg);
    root.style.setProperty('--sr-txt', srColorTxt);
    root.style.setProperty('--sr-accent', srColorBg);
    root.style.setProperty('--dec-prog', decimalVal.toFixed(3));
    root.style.setProperty('--tier-pct', (tierInfo.count * 20).toString());

    // SVG stops for UI-11
    const stop1 = document.getElementById('svg-stop-1');
    const stop2 = document.getElementById('svg-stop-2');
    if (stop1) stop1.setAttribute('stop-color', `rgb(${c1})`);
    if (stop2) stop2.setAttribute('stop-color', `rgb(${c2})`);

    // DOM text bindings
    document.querySelectorAll('[data-bind="dan-title"], #ui-dan-name').forEach(el => el.textContent = danTitle);

    // Symbol element with responsive font sizing in UI-10
    const symEl = document.getElementById("ui-symbol");
    if (symEl) {
      symEl.textContent = symbolMod;
      if (_CURRENT_SKIN === "10") {
        if (symbolMod.length >= 5) {
          symEl.style.fontSize = "12px";
          symEl.style.letterSpacing = "-0.6px";
        } else if (symbolMod.length === 4) {
          symEl.style.fontSize = "14px";
          symEl.style.letterSpacing = "-0.4px";
        } else if (symbolMod.length === 3) {
          symEl.style.fontSize = "17px";
          symEl.style.letterSpacing = "-0.2px";
        } else {
          symEl.style.fontSize = "20px";
          symEl.style.letterSpacing = "-0.5px";
        }
      }
    }
    document.querySelectorAll('[data-bind="symbol-mod"]').forEach(el => {
      if (el !== symEl) el.textContent = symbolMod;
    });
    // Symbol without the sublevel marks (skin 13 shows the sublevel as ticks)
    document.querySelectorAll('[data-bind="symbol"]').forEach(el => {
      el.textContent = symbol;
      el.dataset.len = String(Array.from(String(symbol)).length);
    });
    document.querySelectorAll("[data-ticks]").forEach(el => {
      Array.from(el.children).forEach((t, i) => t.classList.toggle("on", i < tierInfo.count));
    });

    document.querySelectorAll('[data-bind="tier-name"], #ui-tier').forEach(el => el.textContent = tierInfo.name);
    const catEl = document.getElementById('ui-category');
    if (catEl) catEl.textContent = category;

    // Animated DP
    if (_CURRENT_SKIN === "13" || _CURRENT_SKIN === "14" || _CURRENT_SKIN === "15") {       // 13 moves it with its ruler
      const [whole, rest] = _dpShown(dpVal).toFixed(2).split(".");
      document.querySelectorAll('[data-bind="dp-int"]').forEach(el => el.textContent = whole);
      document.querySelectorAll('[data-bind="dp-dec"]').forEach(el => el.textContent = `.${rest}`);
    } else _animateProposalDP(_lastDisplayedProposalDP || 0, _dpShown(dpVal), 600);
    _lastDisplayedProposalDP = _dpShown(dpVal);
    // skin 12's little ruler says the decimals too
    document.querySelectorAll(".p5-ruler-lbls span").forEach((el, i) => {
      el.textContent = (_settings.dpScale === "leoblack" ? ["−.50", ".00", "+.49"] : [".00", ".50", ".99"])[i];
    });

    // Etterna mode detection & sync
    const isEtterna = (payload.game === "etterna")
      || (_lastMapPayload && _lastMapPayload.game === "etterna")
      || (typeof _etternaRunning !== "undefined" && _etternaRunning)
      || document.body.classList.contains("game-etterna");
    document.body.classList.toggle("game-etterna", isEtterna);
    document.body.classList.toggle("game-osu", !isEtterna);

    // Map info (preserves metadata from map_info when analysis result arrives)
    let fullMap = "";
    if (payload.title || payload.artist) {
      const t = payload.title || "";
      const a = payload.artist || "";
      let ver = payload.version || payload.diff_name || "";
      if (ver) {
        const vTrim = String(ver).trim();
        ver = vTrim.startsWith("[") && vTrim.endsWith("]") ? ` ${vTrim}` : ` [${vTrim}]`;
      }
      fullMap = [a, t].filter(Boolean).join(" — ");
      if (!fullMap) fullMap = t || a || "";
      if (fullMap && ver) fullMap += ver;
    } else if (_lastMapPayload && (_lastMapPayload.title || _lastMapPayload.artist)) {
      const t = _lastMapPayload.title || "";
      const a = _lastMapPayload.artist || "";
      let ver = _lastMapPayload.version || _lastMapPayload.diff_name || "";
      if (ver) {
        const vTrim = String(ver).trim();
        ver = vTrim.startsWith("[") && vTrim.endsWith("]") ? ` ${vTrim}` : ` [${vTrim}]`;
      }
      fullMap = [a, t].filter(Boolean).join(" — ");
      if (!fullMap) fullMap = t || a || "";
      if (fullMap && ver) fullMap += ver;
    } else {
      const existing = document.getElementById("skinMapTitle")?.textContent;
      if (existing && existing !== "Waiting for beatmap..." && existing !== "Waiting for beatmap from tosu...") {
        fullMap = existing;
      }
    }
    if (!fullMap) fullMap = "Waiting for beatmap...";
    document.querySelectorAll('[data-bind="map-full"], #skinMapTitle').forEach(el => el.textContent = fullMap);
    _bindMapParts((payload.title || payload.artist) ? payload : _lastMapPayload);

    // Skillset & stats
    _paintSkillsets(payload.skillsets || {});

    const metricInfo = _metricDisplay(payload);
    _updateMetricLabels(metricInfo.unit);
    _renderSecondaryMetric(metricInfo.secondary, metricInfo.secondaryUnit);
    const msdVal = metricInfo.value;
    document.querySelectorAll('[data-bind="msd"], #danMetrics').forEach(el => el.textContent = msdVal > 0 ? msdVal.toFixed(2) : "--.--");
    document.querySelectorAll('[data-bind="sr"], #ui-sr, #ui-sr-stat').forEach(el => el.textContent = srVal > 0 ? `${srVal.toFixed(2)}★` : "--.-★");

    // BPM & Length.  These used to fall back to a `mapObj` that was never
    // declared anywhere in this scope: `mapObj && ...` does not protect against a
    // missing binding, so evaluating it threw ReferenceError on skins 10-12.
    // The payload already carries the values.
    const bpm = Math.round(Number(payload.bpm || payload.max_bpm || payload.bpm_common || 0));
    if (bpm > 0) document.querySelectorAll('[data-bind="bpm"], #ui-bpm').forEach(el => el.textContent = bpm);
    // a skin may be counting the time left in it (data-live): it puts data-len back
    const writeLen = (text) => document.querySelectorAll('[data-bind="len"], #ui-len').forEach(el => {
      el.dataset.len = text;
      if (!el.dataset.live) el.textContent = text;
    });
    {
      // The analysis carries the chart's length (duration_s, in song time), not
      // total_ms: without this LEN never showed on the skins that have it
      const rate = Number(_lastMapPayload?.mod_speed) || 1;
      const totalS = Math.floor(Number(payload.total_ms || 0) / 1000) || Math.round((Number(payload.duration_s) || 0) / rate);
      if (totalS > 0) {
        const m = Math.floor(totalS / 60);
        const s = String(totalS % 60).padStart(2, "0");
        writeLen(`${m}:${s}`);
      } else if (isEtterna) writeLen("--:--");
    }

    // Shift LEDs (UI-11) & Barcode (UI-12)
    document.querySelectorAll('#p4-leds .p4-led').forEach((el, i) => {
      const colorCls = i < 2 ? 'g' : (i < 4 ? 'y' : 'r');
      el.className = `p4-led ${i < tierInfo.count ? 'active ' + colorCls : ''}`;
    });
    document.querySelectorAll('#p5-bars .p5-bbar').forEach((el, i) => {
      el.classList.toggle('active', i < tierInfo.count);
    });

    lastDanRaw = danTitle;

    // Skins that draw the dan themselves (ui-13: emblem, dan ruler, gradients)
    if (typeof window.__danSkinData === "function") {
      try {
        window.__danSkinData({
          category, danTitle, symbol, emblem, dp: dpVal,
          tierCount: tierInfo.count, tierName: tierInfo.name,
          palette: Array.isArray(palette) ? palette.slice() : [],
          reformLabel: category === "REFORM 4K" ? String(payload.dan_label || "") : "",
          chartType: _chartType(payload.skillsets),
          msdDue: !!payload.display_pending && !(msdVal > 0),      // it comes later (__danSkinExtras)
          mod: _modText(_lastMapPayload),
        });
      } catch (_) { }
    }
  };

  if (_CURRENT_SKIN === "12") {
    // Swiss Brutalist: update text at 60ms when mechanical shutters cover the cells
    setTimeout(applyData, 60);
  } else {
    applyData();
    if (_CURRENT_SKIN === "11") {
      _runSplitFlapText(danTitle);
    }
  }
}

function applyDanResult(result) {
  finishMapTransition();
  // Palette: Celestial → per-tier; Signicial → per-stage; Shoegazer → per-stage; LN Course → per-stage; Reform → per-dan
  let palette;
  if (result.lnCourseMode) {
    palette = LN_COURSE_PALETTES[result.lnCourseStage] || LN_COURSE_PALETTES["1st"];
  } else if (result.celestialMode) {
    palette = CELESTIAL_PALETTES[result.celestialTier] || CELESTIAL_PALETTES["Beginner"];
  } else if (result.signicialMode) {
    palette = SIGNICIAL_PALETTES[result.signicialStage] || SIGNICIAL_PALETTES["I"];
  } else if (result.shoegazerMode) {
    palette = SHOEGAZER_PALETTES[result.shoegazerStage] || SHOEGAZER_PALETTES["1st"];
  } else if (result.mode7k) {
    palette = PALETTES_7K[result.tier7k] || PALETTES_7K["Gamma"];
  } else {
    palette = paletteForDan(result.danName);
  }
  const gradient = paletteToGradient(palette);
  const lineColor = paletteMidColor(palette);

  // Extract individual colors for theming the entire overlay
  const primary = parseRGB(palette[0]);
  const isSkin4or5or6 = (_CURRENT_SKIN === "4" || _CURRENT_SKIN === "5" || _CURRENT_SKIN === "6");
  const secondaryIdx = (isSkin4or5or6 && palette.length >= 3) ? 1 : (palette.length - 1);
  const secondary = parseRGB(palette[secondaryIdx]);

  // Check if the dan colors are dark; if so, the ticker panels need a
  // lighter background so the text remains readable.
  const avgLum = (relativeLuminance(primary) + relativeLuminance(secondary)) / 2;
  const isDark = avgLum < 0.18;

  const root = document.documentElement.style;
  root.setProperty("--dan-gradient", gradient);
  // Looping gradient: palette doubled + close → background-position 0%→100% is seamless
  // At 0%: shows first full cycle; at 100% (offset = 1×element): shows second full cycle
  // (identical visual pattern) so the loop restarts invisibly.
  const loopGradient = `linear-gradient(90deg, ${[...palette, ...palette, palette[0]].join(", ")})`;
  root.setProperty("--dan-gradient-anim", loopGradient);
  root.setProperty("--line-color", lineColor);
  root.setProperty("--dan-primary", `rgb(${primary.join(",")})`);
  root.setProperty("--dan-secondary", `rgb(${secondary.join(",")})`);
  root.setProperty("--dan-primary-raw", primary.join(","));
  root.setProperty("--dan-secondary-raw", secondary.join(","));
  root.setProperty("--dan-glow", `rgba(${primary.join(",")}, 0.45)`);
  root.setProperty("--dan-border", `rgba(${primary.join(",")}, 0.35)`);
  root.setProperty("--dan-bg-tint", `rgba(${primary.join(",")}, 0.08)`);

  const midRGB = parseRGB(lineColor);
  const solidColor = midRGB.map(c => Math.min(255, Math.round(c * 1.3)));
  root.setProperty("--dan-solid", `rgb(${solidColor.join(",")})`);
  vizPrimary = `rgb(${primary.join(",")})`;
  vizSecondary = `rgb(${secondary.join(",")})`;
  vizGradient = null;

  // ── Skin 4/5/6 dynamic elements ──────────────────────────────────
  // SVG ring gradient stops (ui-4 Vertical Monolith)
  const ringStop1 = document.getElementById("p1-stop-1");
  const ringStop2 = document.getElementById("p1-stop-2");
  if (ringStop1) ringStop1.setAttribute("stop-color", `rgb(${primary.join(",")})`);
  if (ringStop2) ringStop2.setAttribute("stop-color", `rgb(${secondary.join(",")})`);

  // Update ring fill glow
  const ringFill = document.getElementById("intensityFill");
  if (ringFill && ringFill.tagName === "circle") {
    ringFill.style.filter = `drop-shadow(0 0 15px rgba(${primary.join(",")}, 0.8))`;
  }

  // Colored sub-bars for skins 4/5/6 — progressive lighting based on DP fraction
  // Thresholds match the sublevel text labels (Low/Mid-Low/Mid/Mid-High/High)
  const subBarSelectors = [".p1-bar", ".p2-sbar", ".p3-sbar", ".sbar"];
  const dp = Number(result.dp || 0);
  const dpFrac = dp - Math.floor(dp);
  let subCount = 1;                       // Low:      dpFrac <= 0.20 → 1 bar
  if (result.danSuffix === "Beyond" || dpFrac > 0.80) subCount = 5;  // Beyond / High → 5 bars
  else if (dpFrac > 0.60) subCount = 4;   // Mid-High: dpFrac > 0.60  → 4 bars
  else if (dpFrac > 0.40) subCount = 3;   // Mid:      dpFrac > 0.40  → 3 bars
  else if (dpFrac > 0.20) subCount = 2;   // Mid-Low:  dpFrac > 0.20  → 2 bars

  let subBarColor = primary;
  if (relativeLuminance(primary) < 0.15) {
    let maxLum = -1;
    let brightest = primary;
    palette.forEach(cStr => {
      const rgb = parseRGB(cStr);
      const lum = relativeLuminance(rgb);
      if (lum > maxLum) {
        maxLum = lum;
        brightest = rgb;
      }
    });
    subBarColor = brightest;
  }

  subBarSelectors.forEach(selector => {
    document.querySelectorAll(selector).forEach((bar, idx) => {
      if (idx < subCount) {
        bar.style.backgroundColor = `rgb(${subBarColor.join(",")})`;
        bar.style.boxShadow = `0 0 15px rgba(${subBarColor.join(",")}, 0.8)`;
      } else {
        if (_settings.skin === "6" && _settings.ui6_simple_mode) {
          bar.style.backgroundColor = "rgba(0,0,0,0.6)";
        } else {
          bar.style.backgroundColor = "rgba(255,255,255,0.08)";
        }
        bar.style.boxShadow = "none";
      }
    });
  });

  // Skin 5 (Broadcast Bar) — left panel gradient background
  const leftPanel = document.querySelector(".left-panel");
  if (leftPanel) {
    leftPanel.style.background = `linear-gradient(135deg, rgb(${primary.join(",")}), rgb(${secondary.join(",")}))`;
  }


  // Toggle dark-dan mode for ticker readability
  const overlay = document.getElementById("overlay");
  if (isDark) {
    overlay.classList.add("dan-dark");
    root.setProperty("--ticker-bg", "rgba(200, 210, 230, 0.18)");
  } else {
    overlay.classList.remove("dan-dark");
    root.setProperty("--ticker-bg", "var(--bg-panel-alt)");
  }

  ui.panel.classList.remove("is-loading");

  // Trigger sweep-reveal animation on new data
  ui.panel.classList.remove("revealing");
  void ui.panel.offsetWidth;
  ui.panel.classList.add("revealing");
  ui.panel.addEventListener("animationend", () => {
    ui.panel.classList.remove("revealing");
  }, { once: true });

  setAnimatedText(ui.badgeLeft, "PRONOSTICO");
  setAnimatedText(ui.badgeCenter, "DAN OVERLAY");
  setAnimatedText(ui.badgeRight, result.chart || "LIVE");

  if (ui.danName) setAnimatedText(ui.danName, result.danName);
  setAnimatedText(ui.danSub, result.danSuffix || "-");
  ui.danSub?.classList.toggle("is-beyond", result.danSuffix === "Beyond");

  if (ui.chartFamily) {
    const famText = result.chart || "";
    const famColor = (result.chartColor || famText).toUpperCase();
    ui.chartFamily.textContent = famText;
    ui.chartFamily.setAttribute("data-family", famColor);
  }

  if ("metrics" in result) {
    setOptionalText(ui.metrics, result.metrics);
  }
  if ("details" in result) {
    setOptionalText(ui.details, result.details);
  }
  if ("bands" in result) {
    setOptionalText(ui.bands, result.bands);
  }

  // Background image: Celestial tier PNG, Reform greek letter, or hidden for Signicial/Shoegazer
  // Paths are relative to the HTML document: sub-skins (ui-2/, ui-3/) need ../ prefix.
  const _imgBase = (_CURRENT_SKIN !== "1") ? "../" : "";
  if (ui.danGreekBg) {
    if (result.celestialMode) {
      const celFile = CELESTIAL_PNG[result.celestialTier || ""];
      ui.danGreekBg.src = celFile ? `${_imgBase}celestial_images/${celFile}.png` : "";
      ui.danGreekBg.style.opacity = celFile ? "" : "0";
    } else if (result.signicialMode) {
      // I to X: the numeral alone, without the title that its icon has under it
      const sigFile = _sigNumeral(result.signicialStage) ? `result/emblems/sig-${_sigNumeral(result.signicialStage)}.webp`
        : SIGNICIAL_PNG[result.signicialStage || ""] ? `signicial_images/${SIGNICIAL_PNG[result.signicialStage]}.png` : "";
      ui.danGreekBg.src = sigFile ? `${_imgBase}${sigFile}` : "";
      ui.danGreekBg.style.opacity = sigFile ? "" : "0";
    } else if (result.lnCourseMode) {
      const lnFile = _lnEmblem(result.lnCourseStage);
      ui.danGreekBg.src = lnFile ? `${_imgBase}${lnFile}` : "";
      ui.danGreekBg.style.opacity = lnFile ? "" : "0";
    } else if (result.shoegazerMode) {
      ui.danGreekBg.src = "";
      ui.danGreekBg.style.opacity = "0";
    } else {
      const greekFile = GREEK_PNG[result.danShort || ""];
      ui.danGreekBg.src = greekFile ? `${_imgBase}images/${greekFile}.webp` : "";
      ui.danGreekBg.style.opacity = greekFile ? "" : "0";
    }
  }

  // Toggle class so CSS can shrink the name for long Celestial tier words
  if (ui.danName) ui.danName.classList.toggle("is-celestial", !!result.celestialMode);

  // DP tooltip + intensity bar — hidden in Shoegazer mode
  if (result.shoegazerMode) {
    if (ui.dpTooltip) { ui.dpTooltip.textContent = ""; }
    if (ui.danDpRow) { ui.danDpRow.style.display = "none"; }
    if (ui.intensityBar) { ui.intensityBar.style.display = "none"; }
  } else {
    if (ui.intensityBar) { ui.intensityBar.style.display = ""; }
    if (ui.danDpRow) { ui.danDpRow.style.display = ""; }
    if (ui.dpTooltip) {
      const dpVal = typeof result.dp === "number" ? result.dp : 0;
      ui.dpTooltip.textContent = dpVal > 0 ? `DP ${_dpShown(dpVal).toFixed(2)}` : "";
    }
    if (ui.danDpValue) {
      const dpVal = typeof result.dp === "number" ? result.dp : 0;
      if (dpVal > 0 && ui.danDpDec) {
        // Split DP into integer + decimal for skins 4/5/6
        const parts = _dpShown(dpVal).toFixed(2).split(".");
        ui.danDpValue.textContent = parts[0];
        ui.danDpDec.textContent = "." + parts[1];
      } else if (dpVal > 0) {
        ui.danDpValue.textContent = _dpShown(dpVal).toFixed(2);
      } else {
        ui.danDpValue.textContent = "--";
        if (ui.danDpDec) ui.danDpDec.textContent = "";
      }
    }
    // SVG ring (ui-4 Monolith): update always — ring has no intensityThumb element
    if (ui.intensityFill && ui.intensityFill.tagName.toLowerCase() === "circle") {
      const dpVal = typeof result.dp === "number" ? result.dp : 0;
      const frac = dpVal > 0 ? Math.min(1, Math.max(0, dpVal - Math.floor(dpVal))) : 0;
      const circumference = 816.8; // 2π × 130
      ui.intensityFill.style.strokeDashoffset = String(circumference - frac * circumference);
    }
    // Div-based intensity bar + thumb (skins 1/2/3/5/6)
    if (ui.intensityThumb) {
      const dpVal = typeof result.dp === "number" ? result.dp : 0;
      const frac = dpVal > 0 ? Math.min(1, Math.max(0, dpVal - Math.floor(dpVal))) : 0;
      const pct = `${frac * 100}%`;
      ui.intensityThumb.style.left = pct;
      if (ui.intensityFill && ui.intensityFill.tagName.toLowerCase() !== "circle") {
        ui.intensityFill.style.width = pct;
      }
    }
  }

}


function applyLoading(message = "Computing") {
  if (!isMapTransitioning) {
    ui.panel.classList.add("is-loading");
  } else {
    ui.panel.classList.remove("is-loading");
  }
  const overlayEl = document.getElementById("overlay");
  if (overlayEl) {
    overlayEl.classList.add("computing-mode");
    const root = document.documentElement;
    root.style.setProperty("--star-bg", "rgb(45, 45, 45)");
    root.style.setProperty("--star-text", "#ffffff");
    root.style.setProperty("--star-accent", "rgb(140, 140, 140)");
    root.style.setProperty("--c1", "85, 85, 85");
    root.style.setProperty("--c2", "50, 50, 50");
    root.style.setProperty("--c3", "200, 200, 200");
    _startSunnyDotsAnimation();
    _startSkin8DotsAnimation();
    _startSkin9ComputingAnimation();
    _startProposalsComputingAnimation();
    // The glitch is declared by skins 7 and 8.  The prototype wrapped the HUD in
    // `<div id="ui-content">`; the shipped skins use `<main id="overlay">`, so
    // looking only for ui-content meant the animation never fired.
    const uiContent = document.getElementById("ui-content") ||
                      document.getElementById("overlay");
    if (uiContent && !_OWN_MOTION) {
      uiContent.classList.remove("glitch-active");
      void uiContent.offsetWidth;
      uiContent.classList.add("glitch-active");
    }
  }
  setChartButtonReady(false);
  setAnimatedText(ui.badgeLeft, "SYNC");
  setAnimatedText(ui.badgeCenter, "DAN OVERLAY");
  setAnimatedText(ui.badgeRight, "WAIT");
  if (ui.chartFamily) { ui.chartFamily.textContent = ""; ui.chartFamily.removeAttribute("data-family"); }
  if (ui.modBadge) ui.modBadge.classList.remove("recalculating");
  setAnimatedText(ui.loadingText, message.replace(/\.+$/, "") || "Computing");
  if (ui.density) {
    ui.density.innerHTML = "";
    ui.density.classList.remove("has-data");
  }
}

// ── MSD Skill Bars ────────────────────────────────────────────────────
const MSD_ROLE_LABELS = {
  stream: "STREAM",
  jumpstream: "JS",
  handstream: "HS",
  stamina: "STAM",
  jackspeed: "JACK",
  chordjack: "CJ",
  technical: "TECH",
};

function renderMsdBars(estimates, overallMsd) {
  if (!ui.density) return;

  const entries = Object.entries(estimates || {})
    .filter(([, v]) => Number(v) > 0)
    .sort((a, b) => Number(b[1]) - Number(a[1]))
    .slice(0, 4);

  if (!entries.length || !overallMsd) {
    ui.density.innerHTML = "";
    ui.density.classList.remove("has-data");
    return;
  }

  const maxVal = Number(entries[0][1]) || 1;
  ui.density.innerHTML = entries.map(([key, val]) => {
    const v = Number(val);
    const pct = Math.min(100, (v / maxVal) * 100).toFixed(1);
    const lbl = MSD_ROLE_LABELS[key] || key.toUpperCase().slice(0, 5);
    return `<div class="msd-row">` +
      `<span class="msd-label">${lbl}</span>` +
      `<div class="msd-track"><div class="msd-fill" style="width:${pct}%"></div></div>` +
      `<span class="msd-val">${v.toFixed(1)}</span>` +
      `</div>`;
  }).join("");
  ui.density.classList.add("has-data");
}

function findDanOverlay(payload) {
  if (!payload || typeof payload !== "object") {
    return "";
  }

  const directCandidates = [
    payload.danOverlay,
    safeGet(payload, "overlay.danOverlay"),
    safeGet(payload, "menu.danOverlay"),
    safeGet(payload, "gameplay.danOverlay"),
    safeGet(payload, "results.danOverlay")
  ];

  for (const candidate of directCandidates) {
    if (typeof candidate === "string" && candidate.trim()) {
      return candidate;
    }
  }

  return "";
}

// Fades the BG out, waits for the image to load AND the fade to finish,
// then sets the new image and fades it back in. On rapid map changes only
// the latest generation actually reveals — stale ones are discarded.
function crossfadeBackground(url) {
  // Skins 13 to 15 change one picture for the next themselves (calc/calc.js, ui-15/melt.js)
  if (typeof window.__danSkinBackground === "function") {
    window.__danSkinBackground(url);
    return;
  }

  const gen = ++_bgGeneration;
  const bg = ui.bg;

  // Kick off the fade-out. If the element is already at opacity 0 (initial
  // boot state), skip the 520ms wait — there is nothing to fade out, and
  // the delay creates a race window where an incoming "no background" clear
  // increments _bgGeneration and silently cancels this crossfade.
  const alreadyHidden = !bg.style.opacity || bg.style.opacity === "0";
  bg.style.opacity = "0";

  const imagePromise = new Promise((resolve) => {
    const img = new Image();
    img.onload = img.onerror = () => resolve();
    img.src = url;
  });

  // Wait at least as long as the CSS fade-out transition (500ms), but skip
  // that wait entirely if there was nothing visible to fade out.
  const fadePromise = alreadyHidden
    ? Promise.resolve()
    : new Promise((resolve) => setTimeout(resolve, 520));

  Promise.all([imagePromise, fadePromise]).then(() => {
    if (gen !== _bgGeneration) return; // superseded by a newer map change
    bg.style.backgroundImage = `url("${url}")`;
    // rAF ensures the browser has committed the image change at opacity:0
    // before we trigger the fade-in transition
    requestAnimationFrame(() => {
      if (gen === _bgGeneration) bg.style.opacity = "1";
    });
  });
}

// The picture of the selected map (not in ?transparent= modes, where #danBg is display:none)
function _showMapPicture(payload, mapKey) {
  if (document.documentElement.classList.contains("compat-transparent")) {
    ui.bg.dataset.mapKey = "";
  } else if (payload.bg_data && mapKey && ui.bg.dataset.mapKey !== mapKey) {
    ui.bg.dataset.mapKey = mapKey;
    crossfadeBackground(payload.bg_data);
  } else if (!payload.bg_data && payload.has_bg && mapKey && ui.bg.dataset.mapKey !== mapKey) {
    ui.bg.dataset.mapKey = mapKey;
    const bgUrl = `http://127.0.0.1:24050/files/beatmap/background?_t=${Date.now()}`;
    crossfadeBackground(bgUrl);
  } else if (!payload.bg_data && !payload.has_bg && ui.bg.dataset.mapKey) {
    ui.bg.dataset.mapKey = "";
    crossfadeBackground("");
  } else if (!payload.bg_data && !payload.has_bg) {
    ui.bg.dataset.mapKey = "";
  }
}

function resolveBackgroundUrl(payload) {
  // Use tosu's built-in HTTP endpoint to serve the beatmap background.
  // This avoids all issues with file:/// URLs, special characters in paths,
  // and browser security restrictions.
  const bgRaw = safeGet(payload, "menu.bm.path.bg", "");
  if (!bgRaw || !String(bgRaw).trim()) {
    return "";
  }

  // tosu serves the current beatmap's background image at this endpoint
  return "http://localhost:24050/files/beatmap/background";
}

function applyProgressData(payload) {
  if (!ui.progressWrap) return;

  const { currentMs, fullMs: rawFullMs, state, playing } = extractTimeState(payload);
  const fullMs = rawFullMs > 0 ? rawFullMs : currentTotalMs;

  if (fullMs > 0 || currentMs > 0) {
    renderMapDuration(currentMs, fullMs, playing || currentMs > 0);
  }

  if (!fullMs) {
    if (!ui.progressWrap.classList.contains("finished")) {
      ui.progressWrap.classList.remove("showing", "paused");
    }
    return;
  }

  // Track accuracy during gameplay. When on results screen (state 7) also read
  // resultsScreen.accuracy which is the definitive final value.
  if (state === 2) {
    const gAcc = payload.gameplay_accuracy;
    if (gAcc != null && Number.isFinite(Number(gAcc))) {
      const normalized = Number(gAcc);
      // Ignore values that are exactly 1.0 (100 %) — tosu sometimes sends
      // this as a default/placeholder at the start of a play, and it's not
      // a real accuracy reading.  Wait for the results screen instead.
      if (normalized !== 1.0) {
        prog_lastAcc = normalized;
      }
    } else {
      const fallback = Number(safeGet(payload, "gameplay.accuracy", 0));
      if (fallback !== 1.0 && Number.isFinite(fallback)) {
        prog_lastAcc = fallback;
      }
    }
  } else if (state === 7) {
    const rAcc = payload.results_accuracy ?? payload.gameplay_accuracy;
    if (rAcc != null && Number.isFinite(Number(rAcc)) && Number(rAcc) > 0) {
      prog_lastAcc = Number(rAcc);
    } else {
      const resultAcc = Number(safeGet(payload, "resultsScreen.accuracy", -1));
      if (resultAcc >= 0) {
        prog_lastAcc = resultAcc;
      }
    }
  }

  const isEtternaMode = (_lastMapPayload && _lastMapPayload.game === "etterna")
    || (payload && payload.game === "etterna")
    || (typeof _etternaRunning !== "undefined" && _etternaRunning)
    || document.body.classList.contains("game-etterna");

  // ── In-game pause (osu! only — in Etterna there is no in-game pause) ──
  if (currentMs !== prog_lastSeenMs) {
    prog_lastSeenMs = currentMs;
    prog_playingAt = performance.now();
  }
  const isStalled = !isEtternaMode
    && state === 2
    && prog_wasPlaying
    && (typeof payload.paused === "boolean" ? payload.paused
      : currentMs > 0 && (performance.now() - prog_playingAt) > PAUSE_STALL_MS);
  prog_pauses = !isEtternaMode && Array.isArray(payload.pauses) ? payload.pauses.length : null;

  const isPlaying = playing && !isStalled;

  if (isPlaying) {
    clearTimeout(prog_finishTimeout);
    if (!prog_wasPlaying) {
      prog_wasPlaying = true;
      prog_resultShown = false;   // a new play may show its own result
      prog_lastAcc = 0; // Reset accuracy at the start of a new play
    }
    prog_lastMs = currentMs;
    // Resume from pause → hide the paused overlay
    if (prog_isPaused) {
      prog_isPaused = false;
      if (ui.pausedOverlay) ui.pausedOverlay.classList.remove("is-visible");
    }
    // During active play: no overlay — drain bar + timer show progress
    if (!ui.progressWrap.classList.contains("finished")) {
      ui.progressWrap.classList.remove("showing", "paused");
    }
  } else if (isStalled) {
    // Player paused mid-song!
    // Since they are still in the session, we DO NOT set prog_wasPlaying to false.
    prog_isPaused = true;
    if (ui.pausedOverlay) {
      ui.pausedOverlay.classList.add("is-visible");
      _pauseCount(prog_pauses || 0);
    }
    ui.progressWrap.classList.remove("showing", "finished");
    ui.progressResult.classList.remove("failed");
  } else {
    // Not playing and not stalled -> Game exited, finished, or failed
    if (state !== 7 && !prog_wasPlaying) {                           // left the results
      prog_resultShown = false;
      prog_lastAcc = 0;                                              // the next score opened is another one's
    }
    if (state !== 7) { prog_resultId = ""; _regraded = ""; _showSkinResult(null); }
    else {
      if (payload.results_ready === false) return;                   // tosu is still reading the score
      const id = String(payload.result_id || "");
      if (id && prog_resultId && id !== prog_resultId) prog_resultShown = false;
      if (id) prog_resultId = id;
      if (isEtternaMode && prog_resultShown) _regrade(payload);
      // a score opened before its accuracy could be read: with it, not with a guess
      if (!prog_wasPlaying && !(prog_lastAcc > 0)) return;
    }
    if (prog_wasPlaying || (state === 7 && !prog_resultShown)) {
      prog_wasPlaying = false;
      const remainingMs = Math.max(0, fullMs - currentMs);
      // The remainingMs fallback only applies while actually in gameplay
      // (state 2). Menu previews (Etterna) must never trigger a finish flash.
      const isFinished = (state === 7 || (state === 2 && remainingMs <= 1000));
      const isFailed = (state === 3);

      if (isFinished || isFailed) {
        prog_isPaused = false;
        if (ui.pausedOverlay) ui.pausedOverlay.classList.remove("is-visible");
        let resultText = "Pass!";
        let resultColor = "#b7c8e6";
        let finalAcc = 0, finalGrade = null;     // for the skins with their own splash

        ui.progressResult.classList.remove("failed");

        if (isFailed) {
          resultText = "FAILED!";
          resultColor = "#ff3333";
          ui.progressResult.classList.add("failed");
        } else {
          // Normalise: tosu/bridges sometimes send accuracy as fraction (0.00-1.00)
          // and sometimes as percentage (0.00-100.00).
          let acc = prog_lastAcc;
          if (acc > 1 && acc <= 100) {
            // already a percentage
          } else if (acc > 0 && acc <= 1) {
            acc *= 100;   // fraction -> percentage
          } else {
            acc = 0;      // invalid / unset -> fall back to "Pass!"
          }
          finalAcc = acc;

          const isEtternaMode = (_lastMapPayload && _lastMapPayload.game === "etterna")
            || (payload && payload.game === "etterna")
            || (typeof _etternaRunning !== "undefined" && _etternaRunning)
            || document.body.classList.contains("game-etterna");

          if (isEtternaMode) {
            // the grade the game gives, and the judge it was counted with
            finalGrade = _etternaGrade(payload, acc);
            ({ text: resultText, color: resultColor } = finalGrade);
            if (acc > 0) {
              resultText += `  ${acc.toFixed(2)}%${finalGrade.judge ? ` · J${finalGrade.judge}` : ""}`;
            }
          } else {
            // osu!mania cleartypes standard
            if (acc >= 100) {
              resultText = "Perfect!";
              resultColor = "#ffeb3b";
            } else if (acc >= 98) {
              resultText = "Hard Clear!";
              resultColor = "#ff9800";
            } else if (acc >= 97) {
              resultText = "Over Clear!";
              resultColor = "#4caf50";
            } else if (acc >= 96) {
              resultText = "Clear!";
              resultColor = "#8bc34a";
            } else {
              resultText = "Pass!";
              resultColor = "#b7c8e6";
            }
          }
        }

        prog_resultShown = true;
        // Skins 13 and 14 draw their own result splash (web/result/)
        if (typeof window.__danSkinResult === "function") {
          _showSkinResult({ id: prog_resultId, acc: finalAcc, failed: isFailed, grade: finalGrade, even: Number(payload.osu_accuracy) || 0, pauses: prog_pauses ?? undefined });
          return;
        }

        // ... or the skin shows the end itself (skin 15, a marathon)
        if (_settings.resultFx === false || window.__danSkinCourseActive?.()) {                  // Settings > Results Screen
          ui.progressWrap.classList.remove("showing", "paused", "finished");
          return;
        }
        ui.progressResult.innerText = resultText;
        ui.progressResult.style.color = resultColor;

        ui.progressWrap.classList.remove("paused");
        ui.progressWrap.classList.add("finished");
        ui.progressWrap.classList.add("showing");

        clearTimeout(prog_finishTimeout);
        prog_finishTimeout = setTimeout(() => {
          ui.progressWrap.classList.remove("showing");
          setTimeout(() => ui.progressResult.classList.remove("failed"), 1000);
        }, isFailed ? 3000 : 4000);
      } else {
        // Player exited the song (went to menu, edit, etc)
        prog_isPaused = false;
        if (ui.pausedOverlay) ui.pausedOverlay.classList.remove("is-visible");
      }
    } else if (prog_isPaused) {
      // If we left gameplay entirely (menu / edit), clear the paused overlay.
      if (state !== 2) {
        prog_isPaused = false;
        if (ui.pausedOverlay) ui.pausedOverlay.classList.remove("is-visible");
      }
    } else if (!ui.progressWrap.classList.contains("finished")) {
      ui.progressWrap.classList.remove("showing", "paused");
    }
  }

}

function applyBeatmapData(payload) {
  const artist = safeGet(payload, "menu.bm.metadata.artist", "Unknown Artist");
  const title = safeGet(payload, "menu.bm.metadata.title", "Unknown Title");
  // prefer 'version' (same field Python reads) then 'difficulty' as fallback
  const diff = safeGet(payload, "menu.bm.metadata.version",
    safeGet(payload, "menu.bm.metadata.difficulty", "Unknown Diff"));

  // Use md5 as the primary map key — it is unambiguous and always matches the
  // Python bridge key (which also receives md5 from tosu).  Fall back to the
  // string combo only when md5 is absent (e.g. no map loaded).
  const md5 = safeGet(payload, "menu.bm.md5", "");
  const mapKey = md5 || buildMapKey(artist, title, diff);
  if (mapKey !== lastMapKey) {
    lastMapKey = mapKey;
    lastDanRaw = "";
    startMapTransition();
  }

  setTickerText(ui.mapTicker, `${artist} - ${title} [${diff}]`);

  const sr = Number(safeGet(payload, "menu.bm.stats.fullSR", safeGet(payload, "menu.bm.stats.SR", 0)) || 0);
  const od = Number(safeGet(payload, "menu.bm.stats.OD", 0) || 0);
  const hp = Number(safeGet(payload, "menu.bm.stats.HP", 0) || 0);
  const bpmRaw = safeGet(payload, "menu.bm.stats.BPM", null);
  if (bpmRaw && typeof bpmRaw === "object") {
    _cachedBpmRange = bpmRaw; // cache the full range for later
  }
  // tosu sometimes sends a plain number (instantaneous / rate-adjusted BPM)
  // instead of the range object; fall back to the cached range when that happens.
  const bpmForDisplay = (typeof bpmRaw === "number" && _cachedBpmRange) ? _cachedBpmRange : bpmRaw;
  const bpm = bpmToString(bpmForDisplay);
  const currentMs = Number(safeGet(payload, "menu.bm.time.current", 0) || 0);
  const totalMs = Number(safeGet(payload, "menu.bm.time.mp3", safeGet(payload, "menu.bm.time.full", 0)) || 0);
  const duration = msToClock(totalMs);
  const circles = Number(safeGet(payload, "menu.bm.stats.circles", 0) || 0);
  const holds = Number(safeGet(payload, "menu.bm.stats.holds", 0) || 0);
  const total = circles + holds;
  const mapper = safeGet(payload, "menu.bm.metadata.mapper", "-");
  const supportInfo = extractMapSupportInfo(payload);

  const statsLine = [
    `BPM ${bpm}`,
    `TIME ${duration}`,
    `NOTES ${total || "--"}`,
    `LN ${holds || 0}`,
    `OD ${od ? od.toFixed(1) : "--"}`,
    `HP ${hp ? hp.toFixed(1) : "--"}`,
    `MAPPER ${mapper}`
  ].join("   ·   ");

  setTickerText(ui.statsTicker, statsLine);
  setOptionalText(ui.details, `BPM ${bpm} · ${duration} · ${total || "--"} notes · ${holds || 0} LN`);
  setOptionalText(ui.bands, `Mapper ${mapper} · Base SR ${sr ? sr.toFixed(2) : "--"} · OD ${od ? od.toFixed(1) : "--"} · HP ${hp ? hp.toFixed(1) : "--"}`);

  // Populate compact-bar left column and right duration
  let titleText = `${artist} — ${title}`;
  if (diff && diff !== "Unknown Diff") {
    const dTrim = diff.trim();
    if (dTrim.startsWith("[") && dTrim.endsWith("]")) {
      titleText += ` ${dTrim}`;
    } else {
      titleText += ` [${dTrim}]`;
    }
  }
  setMapTitleText(titleText);
  if (ui.mapArtist) ui.mapArtist.textContent = `Mapped by ${mapper}`;
  if (ui.mapBpm) ui.mapBpm.textContent = bpm ? `${bpm} BPM` : "-- BPM";
  if (ui.mapOd) ui.mapOd.textContent = od ? `OD ${od.toFixed(1)}` : "OD --";
  renderMapDuration(currentMs, totalMs, currentMs > 0);

  const bgUrl = resolveBackgroundUrl(payload);
  if (bgUrl) {
    // Compare against mapKey (not bgUrl) because the tosu endpoint URL is
    // always the same; append a cache-busting timestamp so the browser
    // actually fetches the new image when the map changes.
    if (ui.bg && ui.bg.dataset && ui.bg.dataset.mapKey !== mapKey) {
      ui.bg.dataset.mapKey = mapKey;
      const cacheBust = `${bgUrl}?t=${Date.now()}`;
      crossfadeBackground(cacheBust);
      // when an actual background is shown, mute the panel's own fill so the
      // art comes through more clearly; the scrim will still provide shade.
      ui.panel.style.background = "rgba(7, 14, 26, 0.3)";
    }
  } else {
    // no background available → restore default panel color
    ui.panel.style.background = "var(--bg-panel)";
  }

  return supportInfo;
}

function applyFromPythonBridge(payload) {
  try {
    if (!payload || typeof payload !== "object") {
      return;
    }

    if (payload.type === "bridge-init") {
      bridgeMode = true;
      if (!_pythonBridgeReady) {
        _pythonBridgeReady = true;
        // In bridge mode we KEEP the connect screen visible and show a
        // "Waiting for tosu" spinner. The screen will advance to "Connected"
        // (green check) only when the first real state/data arrives from tosu.
        // This gives the user proper visual feedback instead of a blank overlay.
        if (introStage === "connecting") {
          _showSearching();                     // ensure spinner + download btn visible
          if (connectEl) connectEl.classList.remove("hidden", "fading");
          _startOsuCheck();                     // start polling osu! status
        }
        // Re-load settings from Python file now that the API is reachable.
        _loadSettings().then(() => _loadSkinDimensions()).then(() => {
          _applySettings();
          // Skins that use layout modes open on `complete`; otherwise the
          // last saved layout is kept.
          const forcedLayout = (_CURRENT_SKIN === "9" || _CURRENT_SKIN === "1") ? "complete" : null;
          const savedLayout = forcedLayout || _settings.layout || "complete";
          if (savedLayout !== _layoutMode) {
            _layoutMode = savedLayout;
            _applyLayoutMode(true);
          }
          // Canonical startup layout per skin.  Each skin opens in its natural
          // format (Josh opens fully expanded, Hero-Dan collapsed, ...), and the
          // size comes from the shared dimensions table rather than a second copy
          // of the numbers.  This runs on every page load, so switching skins
          // always lands on that skin's own default instead of inheriting the
          // window size of the previous one.
          const startupLayout = {
            "1": "complete", "2": "complete", "3": "complete", "4": "collapsed",
            "5": "collapsed", "6": "collapsed", "7": "default", "8": "collapsed",
            "9": "complete", "10": "collapsed", "11": "collapsed", "12": "collapsed",
            "13": "collapsed", "14": "collapsed", "15": "default",
          };
          const startupFallback = {
            "1": [684, 281], "2": [684, 281], "3": [684, 281], "4": [268, 296],
            "5": [573, 131], "6": [629, 172], "7": [784, 301], "8": [578, 99],
            "9": [524, 146], "10": [661, 122], "11": [784, 197], "12": [630, 132],
            "13": [540, 176], "14": [572, 188], "15": [640, 360],
          };
          const startupLayoutKey = startupLayout[_CURRENT_SKIN] || "complete";
          const fb = startupFallback[_CURRENT_SKIN] || [700, 320];
          const [sw, sh] = _dimsFor(_CURRENT_SKIN, startupLayoutKey, "viewport") || fb;
          const skinZoom = (_SKIN_DIMS && _SKIN_DIMS[_CURRENT_SKIN] &&
                            typeof _SKIN_DIMS[_CURRENT_SKIN].zoom === "number")
            ? _SKIN_DIMS[_CURRENT_SKIN].zoom : 1.0;
          document.documentElement.style.zoom = skinZoom;
          _lockedBaseWidth = sw;
          _lockedBaseHeight = sh;
          _lockedBaseZoom = skinZoom;
          if (window.pywebview?.api?.set_window_size) void _openAtItsSize(sw, sh);
        });
      }
      return;
    }

    if (payload.type === "notification") {
      showToast(payload.message || "Done", 3500);
      setChartDone();
      return;
    }

    if (payload.type === "error_report") {
      _showErrorReport(payload);
      return;
    }

    if (payload.type === "update_available") {
      _onUpdatePayload(payload.update, true);
      return;
    }

    if (payload.type === "update_status") {
      _onUpdatePayload(payload.update, false);
      return;
    }

    if (payload.type === "settings_updated") {
      _loadSettings().then(() => {
        _applySettings();
        if (_settings.layout && _settings.layout !== _layoutMode &&
            (_CURRENT_SKIN === "1" || _CURRENT_SKIN === "3" || _CURRENT_SKIN === "9")) {
          _layoutMode = _settings.layout;
          _applyLayoutMode(false);
        }
        if (_cfgIsOpen()) _renderCfgPanel();
        const latest = _lastAnalysisPayload || _lastPayload;
        if (latest) {
          try { _renderAnalysisPayload(latest); } catch (_) { }
        }
      });
      return;
    }

    if (payload.type === "visualizer") {
      vizActive = !!payload.active;
      if (payload.bands && Array.isArray(payload.bands)) {
        for (let i = 0; i < vizTarget.length; i++) {
          vizTarget[i] = payload.bands[i] || 0;
        }
      }
      if (!vizActive) vizTarget.fill(0);
      // Skins with their own audio-reactive drawing (ui-13 pulse.js)
      if (typeof window.__danSkinViz === "function") {
        try { window.__danSkinViz(vizTarget, vizActive, payload); } catch (_) { }
      }
      // Only wake the render loop when the bars actually carry signal.  The
      // Python side emits a "visualizer" payload at 30 fps even when idle
      // (bands: null), so kicking on every payload would keep restarting it.
      if (Array.isArray(payload.bands) && payload.bands.some((v) => v > 0.001)) vizKick();
      return;
    }

    // The song's whole low-end curve (audio_service.py): which parts are calm (ui-14)
    if (payload.type === "envelope") {
      if (typeof window.__danSkinEnvelope === "function") {
        try { window.__danSkinEnvelope(payload); } catch (err) { console.error(err); }
      }
      return;
    }

    // MSD and QSR that the dan did not wait for (extra_scores.py)
    if (payload.type === "analysis_extras") {
      const map = _lastMapPayload || {};
      if (payload.md5 !== map.md5 || payload.mod_speed !== map.mod_speed || !_lastAnalysisPayload) return;
      const before = _metricDisplay(_lastAnalysisPayload);
      Object.assign(_lastAnalysisPayload, payload.values);
      _paintExtras(_lastAnalysisPayload, before);
      return;
    }

    // Etterna's star rating comes a moment after the dan (analysis_coordinator.py)
    if (payload.type === "star_rating") {
      const map = _lastMapPayload || {};
      if (payload.md5 !== map.md5 || payload.mod_speed !== map.mod_speed || !_lastAnalysisPayload) return;
      _lastAnalysisPayload.sunny_sr = payload.sr;
      if (_CURRENT_SKIN === "7" || _CURRENT_SKIN === "8") _renderAnalysisPayload(_lastAnalysisPayload);
      else document.querySelectorAll('[data-bind="sr"]').forEach((el) => {
        el.textContent = `${Number(payload.sr).toFixed(2)}★`;
        el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: _settings.reduceMotion === true ? 1 : 320, easing: "ease-out" });
      });
      return;
    }

    // The dan of the part played so far (live_levels.py), for the live view (ui-14)
    if (payload.type === "live_levels") {
      window.__danSkinLevels?.(payload);
      return;
    }

    // Chart timeline (course_data.py): note density and marathon stages (ui-14)
    if (payload.type === "course") {
      if (typeof window.__danSkinCourse === "function") {
        try { window.__danSkinCourse(payload); } catch (err) { console.error(err); }
      }
      return;
    }

    // When real game data (osu or Etterna) arrives while still on the connect screen,
    // advance immediately to connected state so the overlay displays the chart.
    if (_pythonBridgeReady && introStage === "connecting") {
      const incomingState = (payload.type === "state") ? (payload.state || "") : "";
      const isRealData = payload.type === "analysis" || payload.type === "map_info" || payload.type === "map-changed" ||
        (payload.type === "state" && incomingState !== "waiting_tosu" && incomingState !== "");
      if (isRealData) {
        if (payload.type === "map_info" && (payload.game === "etterna" || _etternaRunning)) {
          _etternaRunning = true;
        }
        _tosuConnected = true;
        setIntroStage("connected");
      } else if (incomingState === "waiting_tosu") {
        if (!_etternaRunning) {
          _tosuConnected = false;
        }
      }
      _checkAndAdvanceConnection();
    }

    // ── Overlay state changes (waiting_tosu, analyzing, ready, error) ──
    if (payload.type === "state") {
      const state = payload.state || "";
      const msg = payload.message || "";
      const isEtternaState = (payload.game === "etterna") || _etternaRunning;
      if (state === "waiting_tosu" && !isEtternaState) _showNoDan(null);
      else if (_lastMapPayload?.unsupported) return;      // there is nothing to wait for
      if (state === "analyzing") {
        if (isMapTransitioning) {
          setAnimatedText(ui.loadingText, msg || "Computing");
        } else if (lastDanRaw) {
          // Mod change on already-analyzed map: keep display, show pulse on badge
          if (ui.modBadge) ui.modBadge.classList.add("recalculating");
        } else {
          applyLoading(msg || "Computing");
        }
      } else if (state === "idle") {
        if (!lastDanRaw && !isMapTransitioning) {
          applyLoading(msg || "Waiting for a map");
        }
      } else if (state === "waiting_tosu") {
        if (!isEtternaState) {
          finishMapTransition();
          applyLoading(msg || "Waiting for tosu...");
        }
      } else if (state === "error") {
        finishMapTransition();
        applyLoading(msg || "Error");
        _danArrived(true);
      }
      // "idle" and "ready" don't change the display (ready comes via "analysis")
      return;
    }

    // ── Map metadata (ticker update) ─────────────────────────────────
    if (payload.type === "map_info") {
      _applyShowWhen(payload.game_state, payload.game);
      // Skins that track the selected chart themselves (ui-14)
      if (typeof window.__danSkinMap === "function") {
        try { window.__danSkinMap(payload); } catch (err) { console.error(err); }
      }
      if (connectEl) {
        connectEl.classList.add("hidden");
        connectEl.classList.remove("fading");
      }
      if (introStage === "connecting" || introStage === "connected") {
        setIntroStage("done");
      }
      _lastMapPayload = payload;
      _danWanted = `${payload.md5 || payload.title}|${payload.version}|${payload.mod_label}|${payload.mod_speed}`;
      _danFailed = false;
      lastDanRaw = "";
      // Use md5 as primary key so this always agrees with applyBeatmapData
      const mapKey = payload.md5 || buildMapKey(payload.artist, payload.title, payload.version);
      if (mapKey !== lastMapKey) {
        lastMapKey = mapKey;
        startMapTransition();
      }
      const mapText = [
        payload.artist, payload.title, payload.version, payload.mapper
      ].filter(Boolean).join(" — ") || "Waiting for beatmap...";
      setTickerText(ui.mapTicker, mapText);
      // Update compact-bar left column
      let titleLine = [payload.artist, payload.title].filter(Boolean).join(" — ") || "Waiting for beatmap...";
      if (payload.version) {
        const vTrim = payload.version.trim();
        if (vTrim.startsWith("[") && vTrim.endsWith("]")) {
          titleLine += ` ${vTrim}`;
        } else {
          titleLine += ` [${vTrim}]`;
        }
      }
      const isEtterna = (payload.game === "etterna") || _etternaRunning;
      document.body.classList.toggle("game-etterna", isEtterna);
      document.body.classList.toggle("game-osu", !isEtterna);

      setMapTitleText(titleLine);
      document.querySelectorAll('[data-bind="map-full"], #skinMapTitle').forEach(el => el.textContent = titleLine);
      _bindMapParts(payload);
      if (ui.mapArtist) {
        if (payload.mapper) {
          ui.mapArtist.textContent = isEtterna ? `Charter: ${payload.mapper}` : `Mapped by ${payload.mapper}`;
          ui.mapArtist.style.display = "";
        } else {
          ui.mapArtist.textContent = "";
          ui.mapArtist.style.display = "none";
        }
      if (isEtterna) {
        if (ui.mapDuration) ui.mapDuration.style.display = "none";
        const uiLenEl = document.getElementById("ui-len");
        if (uiLenEl) uiLenEl.style.display = "none";
      } else {
        if (ui.mapDuration) ui.mapDuration.style.display = "";
        const uiLenEl = document.getElementById("ui-len");
        if (uiLenEl) uiLenEl.style.display = "";
        renderMapDuration(Number(payload.current_ms || 0), Number(payload.total_ms || 0), Number(payload.current_ms || 0) > 0);
      }
        const modLbl = String(payload.mod_label || "");
        ui.modBadge.textContent = modLbl;
        ui.modBadge.dataset.mod = modLbl;
        ui.modBadge.classList.remove("recalculating");
      }
      // (going through the song list, it comes when the player stops at a map: map_picture)
      if (!payload.picture_due) _showMapPicture(payload, mapKey);
      _showNoDan(payload.unsupported || null);
      if (payload.unsupported) _danArrived(true);
      return;
    }

    if (payload.type === "map_picture") {
      const mapKey = payload.md5 || buildMapKey(payload.artist, payload.title, payload.version);
      if (mapKey === lastMapKey) _showMapPicture(payload, mapKey);
      return;
    }

    // ── Music time (progress bar) ────────────────────────────────────
    if (payload.type === "music_time") {
      _applyShowWhen(payload.game_state);
      // Skins that follow the play itself: time, state, judgement counts (ui-14)
      if (typeof window.__danSkinPlay === "function") {
        try { window.__danSkinPlay(payload); } catch (err) { console.error(err); }
      }
      applyProgressData(payload);
      _updateDensityProgress(payload.ms || 0);
      return;
    }

    // ── Structured analysis result ───────────────────────────────────
    if (payload.type === "analysis") {
      if (connectEl) {
        connectEl.classList.add("hidden");
        connectEl.classList.remove("fading");
      }
      if (introStage === "connecting" || introStage === "connected") {
        setIntroStage("done");
      }
      // Turned down by the engine: nothing to draw
      if (payload.state === "error") { _showNoDan(""); _danArrived(true); return; }
      // LN auto-override: activate/deactivate based on pipeline ln_route.
      // When _lnModePinned is true the user pressed Ctrl+5 to prefer LN Course;
      // still respect whether the map actually has LN Course data — if the
      // pipeline returns rice (ln_course == null) the badge must show the rice
      // mode so the display matches what is actually being scored.
      const lnRoute = String(payload.ln_route || "rice");
      const wasLn = _lnOverrideActive;
      _lnOverrideActive = (lnRoute === "ln" && payload.ln_course != null);
      if (_lnOverrideActive !== wasLn) {
        _updateScoringModeBadge();
        if (_lnOverrideActive) {
          showModeAnnounce(_lnModePinned ? "LN Course \u25C8" : "LN Course", "ln_course");
        } else {
          // Reverted to rice mode — announce the user's preferred mode
          const restoreName = _scoringMode === "celestial" ? "Celestial"
            : _scoringMode === "signicial" ? "Signicial"
              : _scoringMode === "shoegazer" ? "Shoegazer"
                : "Reform";
          showModeAnnounce(restoreName, _scoringMode);
        }
      }
      _lastAnalysisPayload = payload;
      _renderAnalysisPayload(payload);
      _danArrived();
      setChartButtonReady(true);
      // ── Density graph (ui-3 skin) ───────────────────────────────────
      const durationMs = (payload.duration_s || 0) * 1000;
      if (payload.strain_graph && payload.strain_graph.values) {
        _storeStrainData(payload.strain_graph, payload.duration_s || 0);
      }
      if (durationMs > 0) {
        renderMapDuration(currentPlaybackMs, durationMs, currentPlaybackMs > 0);
      }
      // Populate BPM / OD / SR spans from pipeline-parsed stats
      const isEtternaActive = (_lastMapPayload && _lastMapPayload.game === "etterna") || _etternaRunning || document.body.classList.contains("game-etterna");
      if (ui.mapBpm) {
        const bMin = payload.bpm_min || 0;
        const bMax = payload.bpm_max || 0;
        const bCommon = payload.bpm_common || Math.round(payload.bpm || 0);
        const bpmStr = bpmToString({ min: bMin || bCommon, max: bMax || bCommon, common: bCommon });
        ui.mapBpm.textContent = bpmStr ? `${bpmStr} BPM` : "-- BPM";
      }
      if (ui.mapOd) {
        const parentBadge = ui.mapOd.closest(".g3-stat-badge, .stat-box, .map-stat-item");
        if (isEtternaActive) {
          ui.mapOd.textContent = "";
          ui.mapOd.style.display = "none";
          if (parentBadge) parentBadge.style.display = "none";
        } else {
          ui.mapOd.style.display = "";
          ui.mapOd.textContent = (payload.od > 0) ? `OD ${Number(payload.od).toFixed(1)}` : "OD --";
          if (parentBadge) parentBadge.style.display = "";
        }
      }
      if (ui.mapSr) {
        const parentBadge = ui.mapSr.closest(".g3-stat-badge, .stat-box, .map-stat-item");
        if (isEtternaActive) {
          ui.mapSr.textContent = "";
          ui.mapSr.style.display = "none";
          if (parentBadge) parentBadge.style.display = "none";
        } else {
          ui.mapSr.style.display = "";
          ui.mapSr.textContent = (payload.osu_sr > 0) ? `${Number(payload.osu_sr).toFixed(2)}★` : "--★";
          if (parentBadge) parentBadge.style.display = "";
        }
      }
      document.querySelectorAll('[data-mirror="mapOd"], [data-mirror="mapSr"]').forEach(el => {
        const parent = el.closest(".g3-stat-badge, .stat-box");
        if (isEtternaActive) {
          el.textContent = "";
          el.style.display = "none";
          if (parent) parent.style.display = "none";
        } else {
          el.style.display = "";
          if (parent) parent.style.display = "";
        }
      });
      return;
    }
  } catch (err) {
    finishMapTransition();
    applyLoading(`Bridge error: ${err && err.message ? err.message : err}`);
    showToast(`Bridge error: ${err && err.message ? err.message : err}`, 5000);
  }

  // ── Legacy structured DP result (backwards compat) ────────────────
  if (payload.type === "dan_result") {
    const dp = Number(payload.dp || 0);
    const label = String(payload.label || "Unknown");
    const subLabel = String(payload.sub_label || "");
    const chart = String(payload.chart_type || "PATTERN").toUpperCase();
    const mod = payload.mod ? `[${payload.mod}]` : "";
    const sr = Number(payload.sunny_sr || 0);
    const nps = Number(payload.nps || 0);
    const peak = Number(payload.peak_nps || 0);

    lastDanRaw = `Est. Dan: ${label}${subLabel ? ` · ${subLabel}` : ""}`;
    applyDanResult({
      danName: label,
      danSuffix: subLabel || "-",
      metrics: sr > 0 ? sr.toFixed(2) : nps > 0 ? nps.toFixed(1) : "--.-",
      details: `Chart: ${chart} · DP: ${dp.toFixed(2)} / 20`,
      bands: `${mod ? `${mod} · ` : ""}Low ━━━ Mid ━━━ High`,
      density: "",
      chart: chart,
    });
    return;
  }

  // ── Export Chart Rendering ───────────────────────────────────────────────
  if (payload.type === "render_export_chart") {
    renderExportChart(payload);
    return;
  }

  // ── Legacy text payloads (backwards compat with old observer) ─────
  if (payload.type !== "text") {
    return;
  }

  if (payload.target === "map") {
    lastDanRaw = "";
    setTickerText(ui.mapTicker, payload.value || "Waiting for beatmap...");
    setMapTitleText(payload.value || "Waiting for beatmap...");
    return;
  }

  if (payload.target === "stats") {
    setTickerText(ui.statsTicker, payload.value || "No stats available");
    return;
  }

  if (payload.target === "dan") {
    const raw = String(payload.value || "");
    if (raw.trim().startsWith("Est. Dan:")) {
      lastDanRaw = raw;
      const parsed = parseDanOverlay(raw);
      if (parsed) {
        applyDanResult(parsed);
      }
      return;
    }

    if (!lastDanRaw) {
      applyLoading(raw || "Computing");
    }
  }
}

// (old renderExportChart removed — see bottom of file for current version)

// Expose the Python bridge callback as soon as the script loads so startup
// events that arrive before boot() do not kill the bridge.
window.__overlayFromPython = applyFromPythonBridge;

function connect() {
  // Bridge mode: Python owns the tosu connection. This guard also lives here
  // (not only in boot()) so a reconnect loop that started before the pywebview
  // bridge was injected dies on the next tick instead of flooding tosu with
  // "Blocked external WebSocket request" (Origin: file://) attempts.
  if (window.pywebview) return;
  clearTimeout(reconnectTimer);

  try {
    ws = new WebSocket(WS_URL);
  } catch (_err) {
    scheduleReconnect();
    return;
  }

  ws.addEventListener("open", () => {
    if (introStage === "splash" || introStage === "tutorial_prompt" ||
      introStage === "whats_new" || introStage === "hint" || introStage === "hint2" ||
      introStage === "hint3" || introStage === "hint4" || introStage === "hint_settings" || introStage === "hint_settings") {
      _wsOpenedEarly = true;              // intro screens will skip connecting on exit
    } else if (introStage === "connecting") {
      setIntroStage("connected");
    } else if (!_pythonBridgeReady) {
      // Only update display on reconnect when Python bridge isn't the real source.
      // In bridge mode the WS is used by Python-side; JS side silently reconnects.
      applyLoading("Computing");
    }
  });

  ws.addEventListener("message", (event) => {
    let payload;
    try {
      payload = JSON.parse(event.data);
    } catch (_err) {
      return;
    }

    const supportInfo = applyBeatmapData(payload);
    if (!supportInfo.supported) {
      lastDanRaw = "";
      applyUnsupportedMapWarning(supportInfo);
      return;
    }

    applyProgressData(payload);

    // In bridge mode the Python pipeline is the authoritative dan source.
    // The `danOverlay` field in tosu's JSON belongs to a DIFFERENT overlay
    // (e.g. ManiaMapAnalyser) installed in tosu; honouring it here would
    // overwrite our correct result with theirs.  Skip it entirely.
    const danRaw = _pythonBridgeReady ? "" : findDanOverlay(payload);
    if (danRaw) {
      // remember what we got so later updates without the property don't
      // overwrite the result with a loading state.
      lastDanRaw = danRaw;

      const parsed = parseDanOverlay(danRaw);
      if (parsed) {
        applyDanResult(parsed);
        return;
      }
    }

    // only show a loading state if we haven't received any dan result yet; once
    // we have one we keep showing it until the map changes (handled above).
    if (!lastDanRaw && !isMapTransitioning) {
      const menuState = Number(safeGet(payload, "menu.state", 0));
      const loadingText = menuState === 2 ? "Playing" : "Computing";
      applyLoading(loadingText);
    }
  });

  ws.addEventListener("close", () => {
    _wsOpenedEarly = false;
    if (introStage === "done") {
      if (!_pythonBridgeReady) {
        // Only show reconnecting screen when Python bridge isn't handling the data.
        finishMapTransition();
        applyLoading("Reconnecting");
      }
      scheduleReconnect();
    } else if (introStage === "hint" || introStage === "hint2" ||
      introStage === "hint3" || introStage === "hint4" || introStage === "hint_settings" ||
      introStage === "whats_new" || introStage === "tutorial_prompt") {
      // WS dropped while intro screen is showing — keep the screen, just retry in background
      scheduleReconnect();
    } else {
      // Dropped during intro (splash/connecting/connected)
      if (_pythonBridgeReady) {
        // Python bridge is the real data source — never reset the intro state machine.
        // Just retry WS silently in background.
        scheduleReconnect();
      } else {
        if (introStage === "connecting" || introStage === "connected") {
          setIntroStage("connecting");
        }
        scheduleReconnect();
      }
    }
  });

  ws.addEventListener("error", () => {
    if (introStage === "done") {
      if (!_pythonBridgeReady) {
        finishMapTransition();
        applyLoading("tosu offline");
      }
    }
    // In intro stages the close event fires next and handles reconnect
  });
}

function scheduleReconnect() {
  clearTimeout(reconnectTimer);
  reconnectTimer = setTimeout(connect, 1300);
}

/* ── Toast notification ──────────────────────────────────────────── */

let toastTimer = null;

// Errors of this page go to the app's report (src/error_report.py): a text file
// next to the settings.
let _jsErrorsSent = 0;
function _reportJsError(text) {
  if (_jsErrorsSent >= 5 || /ResizeObserver loop|-extension:\/\//.test(text)) return;
  _jsErrorsSent++;
  try { window.pywebview?.api?.log_js_error?.(`${location.pathname}\n${text}`); } catch (_) { }
}
window.addEventListener("error", (e) => {
  if (e.message) _reportJsError(`${e.message}\n${(e.error && e.error.stack) || `${e.filename}:${e.lineno}`}`);
});
window.addEventListener("unhandledrejection", (e) => {
  _reportJsError(`unhandled rejection: ${(e.reason && (e.reason.stack || e.reason.message)) || e.reason}`);
});

// "An error was saved": only in the app's own window.  OBS and tosu copies are
// on stream, so there the setup page and the OBS dock say it.
function _showErrorReport(p) {
  if (window.pywebview?.__compat || document.getElementById("errReport")) return;
  const box = document.createElement("div");
  box.id = "errReport";
  box.style.cssText = "position:fixed;left:8px;right:8px;bottom:8px;z-index:99999;display:flex;flex-wrap:wrap;align-items:center;gap:6px 14px;" +
    "padding:9px 12px;border-radius:8px;background:#10162a;box-shadow:inset 3px 0 0 #ff5a5a,0 6px 20px rgba(0,0,0,.6);" +
    "font:600 12px/1.35 Archivo,'Segoe UI',sans-serif;color:#f6f7fb;text-align:left;text-shadow:none";
  const text = document.createElement("span");
  text.style.cssText = "flex:1 1 180px";
  text.textContent = "Something failed. A report was saved.";
  text.title = p.file || "";
  box.appendChild(text);
  const button = (label, fn) => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = label;
    b.style.cssText = "padding:0;border:0;background:none;font:inherit;font-weight:800;color:#ff6a3d;cursor:pointer";
    b.onclick = () => fn(b);
    box.appendChild(b);
  };
  const act = (name) => async () => {
    try { const m = await window.pywebview.api.report_action(name); if (m) text.textContent = m; } catch (_) { }
  };
  button("Send on Discord", act("discord"));
  button("Copy path", act("path"));
  button("Show file", act("folder"));
  button("✕", () => box.remove());
  document.body.appendChild(box);
  setTimeout(() => box.remove(), 45000);
}

// ── Auto-updater UI (shared across all the skins) ─────────────────────────
let _updateStateCache = null;
let _updWaiting = null;          // found while playing: shown when the play ends

function _formatBytes(bytes) {
  const n = Number(bytes) || 0;
  if (n <= 0) return "";
  if (n >= 1024 * 1024) return (n / (1024 * 1024)).toFixed(1) + " MB";
  if (n >= 1024) return (n / 1024).toFixed(0) + " KB";
  return n + " B";
}

// The notes of a release, already taken apart by updater.py (note_blocks)
function _drawNotes(el, u) {
  const blocks = Array.isArray(u.release_blocks) ? u.release_blocks : [], key = JSON.stringify(blocks) || u.release_notes;
  if (el.dataset.notes === key) return;                     // still the same: where it was scrolled to stays
  el.dataset.notes = key;
  if (!blocks.length) { el.textContent = u.release_notes; return; }
  el.replaceChildren(...blocks.map(([kind, runs]) => {
    const line = document.createElement("div");
    line.className = `upd-${kind}`;
    for (const [text, bold] of runs) line.append(bold ? Object.assign(document.createElement("b"), { textContent: text }) : text);
    return line;
  }));
}

function _ensureUpdaterStyles() {
  if (document.getElementById("danUpdaterStyles")) return;
  const st = document.createElement("style");
  st.id = "danUpdaterStyles";
  st.textContent = `
    .upd-box { margin-top: 8px; padding: 10px 12px; border-radius: 8px; background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.10); font-size: 12px; line-height: 1.45; color: #e8ecf8; }
    .upd-box.is-avail { border-color: rgba(255,106,61,0.55); background: rgba(255,106,61,0.09); }
    .upd-box.is-ok { border-color: rgba(60,212,131,0.40); background: rgba(60,212,131,0.07); }
    .upd-box.is-err { border-color: rgba(255,90,90,0.48); background: rgba(255,90,90,0.09); }
    .upd-status-line { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-weight: 600; }
    .upd-meta { font-size: 11px; color: rgba(232,236,248,0.68); margin-top: 3px; }
    .upd-notes { margin-top: 7px; padding: 7px 9px; max-height: 92px; overflow-y: auto; border-radius: 6px; background: rgba(0,0,0,0.28); font-size: 11px; white-space: pre-wrap; color: rgba(232,236,248,0.82); }
    .upd-notes .upd-h { margin: 9px 0 3px; font-weight: 800; color: #fff; }
    .upd-notes .upd-h:first-child { margin-top: 0; }
    .upd-notes .upd-p { margin: 0 0 5px; }
    .upd-notes .upd-li { position: relative; margin: 0 0 4px; padding-left: 13px; }
    .upd-notes .upd-li::before { content: ""; position: absolute; left: 2px; top: 0.56em; width: 4px; height: 4px; border-radius: 50%; background: #ff6a3d; }
    .upd-notes b { color: #fff; font-weight: 700; }
    .upd-bar-wrap { margin-top: 8px; height: 6px; border-radius: 99px; background: rgba(255,255,255,0.12); overflow: hidden; }
    .upd-bar-fill { height: 100%; width: 0%; border-radius: 99px; background: linear-gradient(90deg, #19bdf0, #ff6a3d); transition: width 150ms linear; }
    .upd-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 9px; }
    .upd-btn { padding: 6px 12px; border-radius: 6px; border: 1px solid rgba(255,255,255,0.16); background: rgba(255,255,255,0.08); color: #f6f7fb; font: 600 11.5px/1.2 'Segoe UI',system-ui,sans-serif; cursor: pointer; transition: background 140ms ease, border-color 140ms ease; }
    .upd-btn:hover:not(:disabled) { background: rgba(255,255,255,0.16); border-color: rgba(255,255,255,0.32); }
    .upd-btn:disabled { opacity: 0.48; cursor: default; }
    .upd-btn-primary { background: #ff6a3d; border-color: #ff6a3d; color: #160c08; font-weight: 700; }
    .upd-btn-primary:hover:not(:disabled) { background: #ff825c; border-color: #ff825c; }
    .upd-btn-ghost { background: transparent; border-color: transparent; color: rgba(232,236,248,0.72); }
    .upd-btn-ghost:hover:not(:disabled) { color: #ffffff; background: rgba(255,255,255,0.07); }
    /* The update screen fills the window as it is, in any skin and size: the
       window never changes (it may be captured by OBS).  Everything is measured
       from the window, the same screen as the notice of OBS and tosu; what is new
       is only shown where there is room for it. */
    .upd-prompt-backdrop { position: fixed; inset: 0; z-index: 99999; container-type: size; color-scheme: dark; background: #060b19; font-family: Archivo, 'Segoe UI', 'Noto Sans', system-ui, sans-serif; color: #f6f7fb; text-shadow: none; }
    .upd-prompt-backdrop::before { content: ""; position: absolute; inset: 0 0 auto; height: 3px; background: linear-gradient(90deg, #19bdf0, #6a4ff0 30%, #ff2468 58%, #ff6a3d 78%, #ffbe78); }
    .upd-prompt-card { box-sizing: border-box; width: 100%; height: 100%; padding: 6px 14px 4px; display: flex; flex-direction: column; align-items: center; justify-content: safe center; gap: clamp(4px, 5.5cqh, 16px); overflow: hidden auto; scrollbar-width: thin; text-align: center; animation: updIn .35s cubic-bezier(.16,1,.3,1) both; }
    @keyframes updIn { from { opacity: 0; transform: translateY(8px); } }
    .upd-prompt-head { display: flex; flex-direction: column; align-items: center; gap: clamp(3px, 3.6cqh, 11px); min-width: 0; }
    .upd-prompt-title { font-size: clamp(13px, min(6.6cqw, 17cqh), 36px); line-height: 1.05; font-weight: 900; letter-spacing: -.025em; white-space: nowrap; }
    .upd-prompt-badge { display: flex; align-items: center; gap: .5em; font-size: clamp(10px, min(2.9cqw, 8cqh), 17px); line-height: 1; font-weight: 800; white-space: nowrap; font-variant-numeric: tabular-nums; }
    .upd-prompt-badge b { padding: .28em .55em; border-radius: .35em; background: #ff6a3d; color: #160c08; font-weight: 900; }
    .upd-prompt-sub { max-width: 52ch; font-size: clamp(10px, min(2.6cqw, 7.4cqh), 13px); line-height: 1.35; color: #c9d0e0; }
    .upd-prompt-sub:empty { display: none; }
    .upd-prompt-card .upd-notes { box-sizing: border-box; width: min(520px, 100%); max-height: 34cqh; margin: 0; padding: 9px 12px; text-align: left; font-size: 12px; scrollbar-width: thin; }
    .upd-prompt-card .upd-bar-wrap { flex: none; width: min(420px, 100%); margin: 0; }
    .upd-prompt-card .upd-actions { flex-wrap: nowrap; gap: clamp(4px, 1.4cqw, 8px); margin: 0; justify-content: center; }
    .upd-prompt-card .upd-btn { padding: .62em 1.15em; font-size: clamp(10px, min(2.5cqw, 7.6cqh), 13px); white-space: nowrap; }
    @container (max-height: 299px) or (max-width: 419px) { .upd-prompt-card .upd-notes { display: none !important; } }
    @container (max-aspect-ratio: 1.25) and (min-height: 150px) {
      .upd-prompt-title { font-size: clamp(14px, 10.4cqw, 36px); } .upd-prompt-badge { font-size: clamp(11px, 5.6cqw, 17px); }
      .upd-prompt-sub { font-size: clamp(10px, 4.6cqw, 13px); }
      .upd-prompt-card .upd-actions { flex-direction: column; align-items: stretch; width: min(260px, 86%); }
      .upd-prompt-card .upd-btn { font-size: clamp(10px, min(5cqw, 6cqh), 14px); }
    }
    @container (max-height: 92px) {
      .upd-prompt-card { flex-direction: row; justify-content: space-between; gap: 8px; padding: 3px 10px 0; overflow: hidden; }
      .upd-prompt-head { align-items: flex-start; gap: 3px; } .upd-prompt-title { font-size: clamp(11px, min(4.6cqw, 23cqh), 18px); } .upd-prompt-badge { font-size: clamp(9px, min(3.2cqw, 16cqh), 12px); }
      .upd-prompt-sub { display: none; } .upd-prompt-card:not(.is-asking) .upd-prompt-sub { display: block; flex: 1; font-size: 10px; text-align: left; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
      .upd-prompt-card .upd-btn { padding: .5em .8em; font-size: clamp(10px, 3.4cqw, 12px); }
      .upd-prompt-card .upd-bar-wrap { position: absolute; left: 0; right: 0; bottom: 0; width: auto; height: 3px; border-radius: 0; }
    }
    @container ((max-height: 92px) and (max-width: 520px)) or ((max-width: 330px) and (max-height: 210px)) { .upd-prompt-card [data-act='skip'] { display: none !important; } }
    @media (prefers-reduced-motion: reduce) { .upd-prompt-card { animation: none; } }
  `;
  document.head.appendChild(st);
}

// ── Window / OBS + tosu / both, changed while running ───────────────────
function _ensureRunModeStyles() {
  if (document.getElementById("danRunModeStyles")) return;
  const st = document.createElement("style");
  st.id = "danRunModeStyles";
  st.textContent = `
    .run-modes { display: grid; grid-auto-columns: 1fr; grid-auto-flow: column; gap: 8px; }
    .run-mode, .run-panel { box-sizing: border-box; min-height: 38px; padding: 8px 10px; border: 1px solid rgba(255,255,255,0.14); border-radius: 6px; background: none; color: var(--text-soft, #b4bdd2); font: 600 12px/1.25 inherit; font-family: inherit; text-align: center; cursor: pointer; transition: background 140ms ease, border-color 140ms ease, color 140ms ease; }
    .run-mode:hover, .run-panel:hover { background: rgba(255,255,255,0.07); border-color: rgba(255,255,255,0.28); color: var(--text-main, #f6f7fb); }
    .run-mode:focus-visible, .run-panel:focus-visible { outline: 2px solid var(--dan-primary, #ff6a3d); outline-offset: 2px; }
    .run-mode[aria-pressed="true"] { border-color: var(--dan-primary, #ff6a3d); background: rgba(255,255,255,0.08); color: var(--text-main, #f6f7fb); }
    .run-modes[aria-busy="true"] { opacity: .55; pointer-events: none; }
    .run-foot { display: flex; align-items: center; justify-content: space-between; gap: 14px; margin-top: 10px; }
    .run-foot .cfg-section-hint { flex: 1; margin: 0; }
    .run-panel { flex: none; }
  `;
  document.head.appendChild(st);
}

const _RUN_MODES = [["window_only", "The window"], ["background", "OBS / tosu"], ["window", "Both"]];
const _RUN_MODE_HINT = "Changes right away, no restart. Without the window, bring it back from the control panel.";

async function _renderRunModeSection() {
  const get = await _waitForPywebviewMethod("get_run_mode", 1000);
  if (!get) return;
  let state = null;
  try { state = await get(); } catch (_) { }
  if (!state || !state.can_switch) return;            // Linux: there is no window to switch
  const body = document.querySelector("#cfgOverlay .cfg-body");
  if (!body) return;
  let sec = document.getElementById("cfgRunModeSection");
  if (!sec) {
    _ensureRunModeStyles();
    sec = document.createElement("section");
    sec.id = "cfgRunModeSection";
    sec.innerHTML = '<p class="cfg-section-title">Show DanOverlay in</p>' +
      '<div class="run-modes" role="group" aria-label="Show DanOverlay in">' +
        _RUN_MODES.filter(([id]) => !state.modes || state.modes.includes(id))
          .map(([id, label]) => `<button type="button" class="run-mode" data-mode="${id}">${label}</button>`).join("") +
      '</div>' +
      '<div class="run-foot"><p class="cfg-section-hint" aria-live="polite"></p>' +
        '<button type="button" class="run-panel">Open the control panel</button></div>';
    body.insertBefore(sec, body.firstChild);
    sec.querySelectorAll(".run-mode").forEach((b) => b.addEventListener("click", () => _setRunMode(b.dataset.mode)));
    sec.querySelector(".run-panel").addEventListener("click", async () => {
      const open = await _waitForPywebviewMethod("open_control_panel", 1000);
      if (open) _showRunMode(await open().catch(() => null));
    });
  }
  _showRunMode(state);
}

function _showRunMode(state) {
  const sec = document.getElementById("cfgRunModeSection");
  if (!sec || !state) return;
  sec.querySelector(".run-modes").removeAttribute("aria-busy");
  sec.querySelectorAll(".run-mode").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mode === state.mode)));
  sec.querySelector(".cfg-section-hint").textContent = state.status === "error" ? state.message
    : state.window_kind === "browser" ? "Changes right away. On Linux the window is a Chrome / Chromium app window." : _RUN_MODE_HINT;
}

async function _setRunMode(mode) {
  const set = await _waitForPywebviewMethod("set_run_mode", 1000);
  if (!set) return;
  document.querySelector("#cfgRunModeSection .run-modes")?.setAttribute("aria-busy", "true");
  let state = null;
  try { state = await set(mode); } catch (_) { }
  if (state) _showRunMode(state); else void _renderRunModeSection();
}

function _ensureUpdateCfgSection() {
  const overlay = document.getElementById("cfgOverlay");
  if (!overlay || document.getElementById("cfgUpdateSection")) return;
  const body = overlay.querySelector(".cfg-body");
  if (!body) return;
  _ensureUpdaterStyles();

  const sec = document.createElement("section");
  sec.id = "cfgUpdateSection";
  sec.innerHTML =
    '<p class="cfg-section-title">Updates</p>' +
    '<div class="cfg-row">' +
      '<label class="cfg-label">Installed version</label>' +
      '<div style="display:flex;align-items:center;gap:8px">' +
        '<span id="cfgUpdateCurrentVer" style="font-size:12px;font-weight:700;opacity:.88">v4.0</span>' +
        '<button class="cfg-btn cfg-cancel" id="cfgUpdateCheckBtn" type="button">Check for updates</button>' +
      '</div>' +
    '</div>' +
    '<div class="cfg-row">' +
      '<label class="cfg-label" for="cfgUpdateAutoChk">Check on startup</label>' +
      '<label class="cfg-toggle">' +
        '<input type="checkbox" id="cfgUpdateAutoChk" checked>' +
        '<span class="cfg-toggle-track"><span class="cfg-toggle-thumb"></span></span>' +
      '</label>' +
    '</div>' +
    '<div class="cfg-row">' +
      '<label class="cfg-label" for="cfgUpdatePreChk">Include Preview / Beta</label>' +
      '<label class="cfg-toggle">' +
        '<input type="checkbox" id="cfgUpdatePreChk">' +
        '<span class="cfg-toggle-track"><span class="cfg-toggle-thumb"></span></span>' +
      '</label>' +
    '</div>' +
    '<div class="upd-box" id="cfgUpdateBox" style="display:none">' +
      '<div class="upd-status-line">' +
        '<span id="cfgUpdateMsg"></span>' +
        '<span id="cfgUpdateSize" style="font-size:11px;opacity:.75"></span>' +
      '</div>' +
      '<div class="upd-notes" id="cfgUpdateNotes" style="display:none"></div>' +
      '<div class="upd-bar-wrap" id="cfgUpdateBarWrap" style="display:none"><div class="upd-bar-fill" id="cfgUpdateBarFill"></div></div>' +
      '<div class="upd-actions" id="cfgUpdateActions" style="display:none">' +
        '<button class="upd-btn upd-btn-primary" id="cfgUpdateInstallBtn" type="button">Update &amp; Restart</button>' +
        '<button class="upd-btn" id="cfgUpdateCancelBtn" type="button" style="display:none">Cancel</button>' +
        '<button class="upd-btn upd-btn-ghost" id="cfgUpdateOpenBtn" type="button">Release Notes</button>' +
      '</div>' +
    '</div>';

  // Insert right before Help section if present, else append
  const helpBtn = document.getElementById("cfgTutorialBtn");
  const helpSec = helpBtn ? helpBtn.closest("section") : null;
  if (helpSec && helpSec.parentElement === body) {
    body.insertBefore(sec, helpSec);
  } else {
    body.appendChild(sec);
  }

  document.getElementById("cfgUpdateCheckBtn")?.addEventListener("click", async () => {
    const api = await _waitForPywebviewMethod("check_for_updates", 1000);
    if (!api) {
      showToast("Updater unavailable in standalone preview", 2000);
      return;
    }
    const btn = document.getElementById("cfgUpdateCheckBtn");
    if (btn) { btn.disabled = true; btn.textContent = "Checking…"; }
    try {
      const res = await api(true);
      if (res) _onUpdatePayload(res, false);
    } catch (_) {
      showToast("Could not check for updates", 2200);
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = "Check for updates"; }
    }
  });

  document.getElementById("cfgUpdateAutoChk")?.addEventListener("change", async (e) => {
    const api = await _waitForPywebviewMethod("set_update_prefs", 1000);
    if (api) {
      try {
        const res = await api({ auto_check: !!e.target.checked });
        if (res) _onUpdatePayload(res, false);
      } catch (_) { }
    }
  });

  document.getElementById("cfgUpdatePreChk")?.addEventListener("change", async (e) => {
    const api = await _waitForPywebviewMethod("set_update_prefs", 1000);
    if (api) {
      try {
        const res = await api({ include_prereleases: !!e.target.checked });
        if (res) _onUpdatePayload(res, false);
      } catch (_) { }
    }
  });

  document.getElementById("cfgUpdateInstallBtn")?.addEventListener("click", async () => {
    const api = await _waitForPywebviewMethod("start_update_download", 1000);
    if (!api) return;
    try {
      const res = await api();
      if (res) _onUpdatePayload(res, false);
    } catch (_) { }
  });

  document.getElementById("cfgUpdateCancelBtn")?.addEventListener("click", async () => {
    const api = await _waitForPywebviewMethod("cancel_update_download", 1000);
    if (!api) return;
    try {
      const res = await api();
      if (res) _onUpdatePayload(res, false);
    } catch (_) { }
  });

  document.getElementById("cfgUpdateOpenBtn")?.addEventListener("click", async () => {
    const api = await _waitForPywebviewMethod("open_release_page", 1000);
    const url = _updateStateCache?.release_url || "";
    if (api) {
      try { await api(url); return; } catch (_) { }
    }
    if (url) window.open(url, "_blank", "noopener");
  });
}

function _renderUpdateCfgSection(u) {
  if (!u) return;
  _ensureUpdateCfgSection();
  const verEl = document.getElementById("cfgUpdateCurrentVer");
  const autoChk = document.getElementById("cfgUpdateAutoChk");
  const preChk = document.getElementById("cfgUpdatePreChk");
  const checkBtn = document.getElementById("cfgUpdateCheckBtn");
  const box = document.getElementById("cfgUpdateBox");
  const msgEl = document.getElementById("cfgUpdateMsg");
  const sizeEl = document.getElementById("cfgUpdateSize");
  const notesEl = document.getElementById("cfgUpdateNotes");
  const barWrap = document.getElementById("cfgUpdateBarWrap");
  const barFill = document.getElementById("cfgUpdateBarFill");
  const actionsEl = document.getElementById("cfgUpdateActions");
  const installBtn = document.getElementById("cfgUpdateInstallBtn");
  const cancelBtn = document.getElementById("cfgUpdateCancelBtn");
  const openBtn = document.getElementById("cfgUpdateOpenBtn");
  if (!box) return;

  if (verEl) verEl.textContent = "v" + (u.current_version || "4.0");
  if (autoChk) autoChk.checked = u.auto_check !== false;
  if (preChk) preChk.checked = !!u.include_prereleases;

  const st = u.state || "idle";
  const busy = st === "checking" || st === "downloading" || st === "verifying" || st === "installing";
  if (checkBtn) {
    checkBtn.disabled = busy;
    checkBtn.textContent = st === "checking" ? "Checking…" : "Check for updates";
  }

  if (st === "idle" && !u.message && !u.error) {
    box.style.display = "none";
    return;
  }

  box.style.display = "block";
  box.className = "upd-box" +
    (st === "available" || st === "downloading" || st === "verifying" || st === "installing" ? " is-avail" :
      st === "up_to_date" ? " is-ok" :
      st === "error" ? " is-err" : "");

  if (msgEl) {
    if (st === "downloading" && u.total_bytes > 0) {
      msgEl.textContent = `Downloading v${u.latest_version || ""}… ${Math.round(u.progress || 0)}%`;
    } else {
      msgEl.textContent = u.error || u.message || "";
    }
  }
  if (sizeEl) {
    if (st === "downloading" && u.total_bytes > 0) {
      sizeEl.textContent = `${_formatBytes(u.downloaded_bytes)} / ${_formatBytes(u.total_bytes)}`;
    } else if (u.update_available && u.asset_size > 0) {
      sizeEl.textContent = _formatBytes(u.asset_size);
    } else {
      sizeEl.textContent = "";
    }
  }
  if (notesEl) {
    if (u.update_available && u.release_notes && (st === "available" || st === "downloading")) {
      _drawNotes(notesEl, u);
      notesEl.style.display = "block";
    } else {
      notesEl.style.display = "none";
    }
  }
  if (barWrap && barFill) {
    const showBar = st === "downloading" || st === "verifying" || st === "installing";
    barWrap.style.display = showBar ? "block" : "none";
    barFill.style.width = Math.max(0, Math.min(100, Number(u.progress) || 0)) + "%";
  }
  if (actionsEl && installBtn && cancelBtn && openBtn) {
    const showActions = !!u.update_available || st === "error";
    actionsEl.style.display = showActions ? "flex" : "none";
    if (st === "available") {
      installBtn.style.display = u.can_self_update ? "inline-block" : "none";
      installBtn.disabled = false;
      installBtn.textContent = "Update & Restart";
      cancelBtn.style.display = "none";
      openBtn.textContent = u.can_self_update ? "Release Notes" : "Open Download Page";
    } else if (st === "downloading") {
      installBtn.style.display = "none";
      cancelBtn.style.display = "inline-block";
      openBtn.textContent = "Release Notes";
    } else if (st === "verifying" || st === "installing") {
      installBtn.style.display = "none";
      cancelBtn.style.display = "none";
      openBtn.textContent = "Release Notes";
    } else if (st === "error") {
      installBtn.style.display = (u.update_available && u.can_self_update && u.error_code !== "not_writable" && u.error_code !== "dev_mode")
        ? "inline-block" : "none";
      installBtn.textContent = "Retry";
      cancelBtn.style.display = "none";
      openBtn.textContent = "Open Download Page";
    }
  }
}

async function _refreshUpdateState() {
  try {
    const api = await _waitForPywebviewMethod("get_update_state", 800);
    if (!api) return;
    const u = await api();
    if (u) {
      _updateStateCache = u;
      _renderUpdateCfgSection(u);
    }
  } catch (_) { }
}

// The skin's own zoom does not count here.  It changes with the size of the window, also
// while this screen is up: worked out only once, the text could end 1.7 times larger
function _fitUpdatePrompt() {
  const root = document.getElementById("danUpdatePrompt"), zoom = parseFloat(document.documentElement.style.zoom) || 1;
  if (root) root.style.zoom = Math.abs(zoom - 1) > 0.01 ? (1 / zoom).toFixed(4) : "";
}
const _updZoomWatch = new MutationObserver(_fitUpdatePrompt);

function _closeUpdatePrompt() {
  _updZoomWatch.disconnect();
  document.getElementById("danUpdatePrompt")?.remove();
}

function _renderUpdatePrompt(u) {
  const root = document.getElementById("danUpdatePrompt");
  if (!root || !u) return;
  const titleEl = root.querySelector(".upd-prompt-title");
  const badgeEl = root.querySelector(".upd-prompt-badge");
  const subEl = root.querySelector(".upd-prompt-sub");
  const notesEl = root.querySelector(".upd-notes");
  const barWrap = root.querySelector(".upd-bar-wrap");
  const barFill = root.querySelector(".upd-bar-fill");
  const primaryBtn = root.querySelector("[data-act='install']");
  const laterBtn = root.querySelector("[data-act='later']");
  const skipBtn = root.querySelector("[data-act='skip']");
  const cancelBtn = root.querySelector("[data-act='cancel']");
  const openBtn = root.querySelector("[data-act='open']");

  const st = u.state || "available";
  const ver = u.latest_version || "";
  const sizeTxt = u.asset_size ? ` (${_formatBytes(u.asset_size)})` : "";

  root.querySelector(".upd-prompt-card")?.classList.toggle("is-asking", st === "available");
  if (titleEl) titleEl.textContent = "Update available";
  if (badgeEl && badgeEl.dataset.v !== `${u.current_version}|${ver}`) {
    badgeEl.dataset.v = `${u.current_version}|${ver}`;
    const part = (tag, textContent) => Object.assign(document.createElement(tag), { textContent });    // (their gap is the row's)
    badgeEl.replaceChildren(...[["span", u.current_version || ""], ["span", "→"], ["b", ver], ["span", "preview"]].slice(0, u.prerelease ? 4 : 3).map((x) => part(...x)));
  }
  if (subEl) {
    if (st === "downloading" && u.total_bytes > 0) {
      subEl.textContent = `Downloading update… ${Math.round(u.progress || 0)}% (${_formatBytes(u.downloaded_bytes)} / ${_formatBytes(u.total_bytes)})`;
    } else if (st === "verifying") {
      subEl.textContent = "Verifying download integrity…";
    } else if (st === "installing") {
      subEl.textContent = "Installing update and restarting DanOverlay…";
    } else if (st === "error") {
      subEl.textContent = u.error || "Update failed.";
    } else {
      subEl.textContent = u.can_self_update ? "" : `Get it from the download page${sizeTxt}.`;
    }
  }
  if (notesEl) {
    if (u.release_notes && st === "available") {
      _drawNotes(notesEl, u);
      notesEl.style.display = "block";
    } else {
      notesEl.style.display = "none";
    }
  }
  if (barWrap && barFill) {
    const showBar = st === "downloading" || st === "verifying" || st === "installing";
    barWrap.style.display = showBar ? "block" : "none";
    barFill.style.width = Math.max(0, Math.min(100, Number(u.progress) || 0)) + "%";
  }

  const busy = st === "downloading" || st === "verifying" || st === "installing";
  if (primaryBtn) {
    primaryBtn.style.display = (!busy && u.can_self_update && u.error_code !== "not_writable" && u.error_code !== "dev_mode")
      ? "inline-block" : "none";
    primaryBtn.textContent = st === "error" ? "Try again" : "Update";
    primaryBtn.title = `Downloads it${sizeTxt} and opens DanOverlay again, with your settings`;
  }
  if (openBtn) {
    openBtn.style.display = (!u.can_self_update || u.error_code === "not_writable" || u.error_code === "dev_mode")
      ? "inline-block" : "none";
  }
  if (laterBtn) laterBtn.style.display = busy ? "none" : "inline-block";
  if (skipBtn) skipBtn.style.display = busy ? "none" : "inline-block";
  if (cancelBtn) cancelBtn.style.display = st === "downloading" ? "inline-block" : "none";
}

// OBS and tosu: nobody can press a button there, so the same screen in any skin
// says it for 5 s, once each time DanOverlay starts, and goes away by itself.
const _UPD_NOTICE_CSS = `
  .upd-now { position: fixed; inset: 0; z-index: 99999; container-type: size; overflow: hidden; pointer-events: none; border-radius: 14px; background: #060b19; color: #f6f7fb; font-family: Archivo, 'Segoe UI', 'Noto Sans', system-ui, sans-serif; text-shadow: none; box-shadow: inset 0 0 0 2px #ff6a3d; animation: updNowIn .2s ease-out both, updNowOut .5s ease-in 4.5s both; }
  .upd-now::before { content: ""; position: absolute; inset: auto 0 0; height: max(4px, 3cqh); background: linear-gradient(90deg, #19bdf0, #6a4ff0 30%, #ff2468 58%, #ff6a3d 78%, #ffbe78); transform-origin: left; animation: updNowLine 4.5s linear both; }
  .upd-now::after { content: ""; position: absolute; inset: 0; background: #ff6a3d; animation: updNowWipe .7s cubic-bezier(.7,0,.2,1) .15s both; }
  .upd-now-in { box-sizing: border-box; height: 100%; padding: 4px 14px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: clamp(3px, 5.5cqh, 18px); text-align: center; }
  .upd-now-in > * { animation: updNowUp .5s cubic-bezier(.16,1,.3,1) .4s both; }
  .upd-now-t { font-size: clamp(13px, min(9.6cqw, 27cqh), 64px); line-height: 1; font-weight: 900; letter-spacing: -.025em; white-space: nowrap; }
  .upd-now-v { display: flex; align-items: center; gap: .55em; font-size: clamp(9px, min(3.4cqw, 10cqh), 22px); line-height: 1; font-weight: 800; white-space: nowrap; font-variant-numeric: tabular-nums; }
  .upd-now-v b { padding: .32em .6em; border-radius: .35em; background: #ff6a3d; color: #160c08; font-weight: 900; }
  .upd-now-s { font-size: clamp(9px, min(2.8cqw, 8cqh), 18px); line-height: 1.3; color: #c9d0e0; }
  .upd-now-s b { color: #fff; font-weight: 700; }
  @container (max-aspect-ratio: 1.2) { .upd-now-t { font-size: clamp(16px, 16cqw, 72px); white-space: normal; } .upd-now-v { font-size: clamp(11px, 6cqw, 24px); } .upd-now-s { font-size: clamp(10px, 5cqw, 18px); } }
  @container (max-height: 84px) { .upd-now-s { display: none; } }
  @container (max-height: 60px) { .upd-now-in { flex-direction: row; gap: 14px; } .upd-now-t { font-size: clamp(12px, min(5cqw, 52cqh), 26px); } .upd-now-v { font-size: clamp(9px, 30cqh, 14px); } }
  .reduce-motion .upd-now::after { display: none; } .reduce-motion .upd-now-in > * { animation: none; }
  @keyframes updNowIn { from { opacity: 0; } } @keyframes updNowOut { to { opacity: 0; } }
  @keyframes updNowLine { to { transform: scaleX(0); } } @keyframes updNowWipe { to { transform: translateX(101%); } }
  @keyframes updNowUp { from { opacity: 0; transform: translateY(8px); } }
`;

async function _showUpdateNotice(u) {
  if (document.querySelector(".upd-now") || u.state !== "available" || u.latest_version === u.skipped_version) return;
  if (new URLSearchParams(location.search).get("preview") === "1") return;    // the panel says it itself
  const key = `${u.started} ${u.latest_version}`;
  try {
    if (sessionStorage.getItem("danUpdateTold") === key) return;
    sessionStorage.setItem("danUpdateTold", key);
  } catch (_) { }
  if (!document.querySelector('link[href*="family=Archivo"]')) {
    document.head.appendChild(Object.assign(document.createElement("link"), { rel: "stylesheet",
      href: "https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,500..900&display=swap" }));
  }
  document.head.appendChild(Object.assign(document.createElement("style"), { textContent: _UPD_NOTICE_CSS }));
  const el = document.createElement("div");
  el.className = "upd-now";
  el.innerHTML = '<div class="upd-now-in"><div class="upd-now-t">Update available</div>' +
    '<div class="upd-now-v"><span></span><span>&rarr;</span><b></b></div>' +
    '<div class="upd-now-s">Open the <b>DanOverlay panel</b> to download it</div></div>';
  el.querySelector(".upd-now-v span").textContent = u.current_version || "";
  el.querySelector(".upd-now-v b").textContent = u.latest_version;
  document.documentElement.appendChild(el);
  const t0 = performance.now();
  const iv = setInterval(() => {                    // a play that starts meanwhile comes first
    if (performance.now() - t0 > 5050 || _updInPlay()) { clearInterval(iv); el.remove(); }
  }, 100);
}

function _showUpdatePrompt(u) {
  if (!u || !u.update_available) return;
  if (window.pywebview?.__compat) { void _showUpdateNotice(u); return; }
  try {
    if (sessionStorage.getItem("danUpdateDismissed") === String(u.latest_version || "")) return;
  } catch (_) { }
  _ensureUpdaterStyles();
  let root = document.getElementById("danUpdatePrompt");
  if (!root) {
    root = document.createElement("div");
    root.id = "danUpdatePrompt";
    root.className = "upd-prompt-backdrop";
    root.setAttribute("role", "dialog");
    root.setAttribute("aria-modal", "true");
    root.innerHTML =
      '<div class="upd-prompt-card">' +
        '<div class="upd-prompt-head">' +
          '<span class="upd-prompt-title"></span>' +
          '<span class="upd-prompt-badge"></span>' +
        '</div>' +
        '<div class="upd-prompt-sub"></div>' +
        '<div class="upd-notes" style="display:none"></div>' +
        '<div class="upd-bar-wrap" style="display:none"><div class="upd-bar-fill"></div></div>' +
        '<div class="upd-actions">' +
          '<button class="upd-btn upd-btn-primary" type="button" data-act="install">Update</button>' +
          '<button class="upd-btn upd-btn-primary" type="button" data-act="open" style="display:none">Download page</button>' +
          '<button class="upd-btn" type="button" data-act="cancel" style="display:none">Cancel</button>' +
          '<button class="upd-btn" type="button" data-act="later">Not now</button>' +
          '<button class="upd-btn upd-btn-ghost" type="button" data-act="skip">Skip this version</button>' +
        '</div>' +
      '</div>';

    root.querySelector("[data-act='install']")?.addEventListener("click", async () => {
      try {
        const res = await window.pywebview?.api?.start_update_download?.();
        if (res) _onUpdatePayload(res, false);
      } catch (_) { }
    });
    root.querySelector("[data-act='open']")?.addEventListener("click", async () => {
      try { await window.pywebview?.api?.open_release_page?.(_updateStateCache?.release_url || ""); } catch (_) { }
      _closeUpdatePrompt();
    });
    root.querySelector("[data-act='cancel']")?.addEventListener("click", async () => {
      try {
        const res = await window.pywebview?.api?.cancel_update_download?.();
        if (res) _onUpdatePayload(res, false);
      } catch (_) { }
    });
    root.querySelector("[data-act='later']")?.addEventListener("click", () => {
      try { sessionStorage.setItem("danUpdateDismissed", String(_updateStateCache?.latest_version || "")); } catch (_) { }
      _closeUpdatePrompt();
    });
    root.querySelector("[data-act='skip']")?.addEventListener("click", async () => {
      try { await window.pywebview?.api?.skip_update_version?.(_updateStateCache?.latest_version || ""); } catch (_) { }
      _closeUpdatePrompt();
      showToast("Update skipped", 1800);
    });
    document.body.appendChild(root);
    _fitUpdatePrompt();
    _updZoomWatch.observe(document.documentElement, { attributes: true, attributeFilter: ["style"] });
  }
  _renderUpdatePrompt(u);
}

function _onUpdatePayload(u, shouldPrompt) {
  if (!u || typeof u !== "object") return;
  _updateStateCache = u;
  _renderUpdateCfgSection(u);
  if (document.getElementById("danUpdatePrompt")) {
    _renderUpdatePrompt(u);
  } else if (shouldPrompt && u.update_available) {
    if (_updInPlay()) _updWaiting = u;          // never over a play
    else _showUpdatePrompt(u);
  }
}

const _updInPlay = () => prog_wasPlaying || prog_isPaused || (!!window.pywebview?.__compat &&
  (_PLAY_STATES.has(_showState) || document.hidden || document.documentElement.classList.contains("dan-away")));    // nor over its result
setInterval(() => {
  if (!_updWaiting || _updInPlay()) return;
  const u = _updWaiting;
  _updWaiting = null;
  if (u.latest_version === (_updateStateCache?.latest_version || "")) _showUpdatePrompt(u);
}, 2000);

document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  if (!document.getElementById("danUpdatePrompt")) return;
  const st = _updateStateCache?.state || "";
  if (st === "downloading" || st === "verifying" || st === "installing") return;
  try { sessionStorage.setItem("danUpdateDismissed", String(_updateStateCache?.latest_version || "")); } catch (_) { }
  _closeUpdatePrompt();
});

// Stars, never an MSD: an engine without its own star rating leaves the MSD in
// "sr", and then the official osu! rating is the right number.
function _starRating(payload) {
  const own = Number(payload.sunny_sr || payload.sr_official || payload.sr || 0);
  const msd = Number(payload.overall_msd || 0);
  if (own > 0 && !(msd > 0 && Math.abs(own - msd) < 0.02)) return own;
  return Number(payload.osu_sr || 0);
}

function showToast(message, duration = 3000) {
  if (!ui.toast) return;
  ui.toast.textContent = message;
  ui.toast.classList.add("visible");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    ui.toast.classList.remove("visible");
  }, duration);
}

let _modeAnnounceTimer = 0;
function showModeAnnounce(displayName, modeKey) {
  const el = document.getElementById("modeAnnounce");
  if (!el) return;
  const nameEl = document.getElementById("modeAnnounceName");
  if (nameEl) nameEl.textContent = displayName;
  el.dataset.mode = modeKey;
  el.classList.remove("is-visible");
  void el.offsetWidth; // force reflow to restart animation
  el.classList.add("is-visible");
  clearTimeout(_modeAnnounceTimer);
  _modeAnnounceTimer = setTimeout(() => el.classList.remove("is-visible"), 1600);
}

/* ── Chart generation button ────────────────────────────────────── */

let chartGenerating = false;

// G key — generate chart PNG
document.addEventListener("keydown", async (e) => {
  if (_cfgIsOpen()) return;
  if (!isKeybind("generate_chart", e)) return;
  console.log("[CHART] G pressed. _chartReady:", _chartReady, "chartGenerating:", chartGenerating, "introStage:", introStage);
  // Python answers whether this map can be charted yet ("wait" while it is
  // computed): a flag kept here missed results that arrived in another order.
  if (chartGenerating) {
    showToast("Already generating...", 1800);
    return;
  }
  if (!window.pywebview || !window.pywebview.api ||
    typeof window.pywebview.api.on_generate_chart !== "function") {
    console.log("[CHART] Bridge not available");
    showToast("Bridge not available", 2500);
    return;
  }
  setChartGenerating(true);
  showToast("Generating chart...", 2500);
  try {
    // Python computes the data and pushes renderExportChart() via evaluate_js
    // from a background thread. We just need to trigger the process here.
    const result = await window.pywebview.api.on_generate_chart();
    if (!result || result.status !== "ok") {
      showToast(result?.message || "Error generating chart", 3000);
      setChartGenerating(false);
    }
    // If status is "ok", Python will call renderExportChart() via evaluate_js shortly.
    // renderExportChart handles setChartGenerating(false) and save_chart internally.
  } catch (_err) {
    console.error("[CHART] Error:", _err);
    showToast("Error generating chart: " + (_err.message || _err), 3000);
    setChartGenerating(false);
  }
});
/* ── Intro sequence state machine ───────────────────────────────── */

let introStage = "connecting"; // "connecting" | "connected" | "splash" | "whats_new" | "hint" | "hint2" | "hint3" | "hint4" | "hint_settings" | "tutorial_prompt" | "done"
let _wsOpenedEarly = false;    // WS connected while still in splash
let _pythonBridgeReady = false;  // Python bridge sent bridge-init; never reset by WS events

const _SPLASH_EXIT_MS = 3500;  // fade-out starts this many ms after boot
const _SPLASH_FADE_MS = 700;   // duration of the splash fade
const _HINT_FADE_MS = 500;   // duration of hint fade-out
const _HINT_BTN_DELAY = 3500;  // ms after pressing R before the Next button appears
const _HINT2_BTN_DELAY = 1000;  // ms after first Ctrl+# press before Done appears
const _CONNECTED_HOLD = 1400;  // ms to show "Connected" before advancing

const splashEl = document.getElementById("splashScreen");
const whatsNewEl = document.getElementById("whatsNewScreen");
const hintEl = document.getElementById("hintScreen");
const hintEl2 = document.getElementById("hintScreen2");
const hintEl3 = document.getElementById("hintScreen3");
const hintEl4 = document.getElementById("hintScreen4");
const connectEl = document.getElementById("connectScreen");
const connIcon = document.getElementById("connectIcon");
const connLabel = document.getElementById("connectLabel");
const connSub = document.getElementById("connectSub");

function _checkAndAdvanceConnection() {
  if (introStage !== "connecting") return;

  if (_lastAnalysisPayload) {
    if (connectEl) connectEl.classList.add("hidden");
    setIntroStage("done");
    return;
  }

  if (_etternaRunning) {
    setIntroStage("connected");
    if (connSub) {
      connSub.textContent = "Etterna detected. Select a song in Etterna...";
    }
  } else if (_tosuConnected && _osuRunning) {
    setIntroStage("connected");
  } else {
    // Update subtext to indicate what we are waiting for
    if (connSub) {
      if (_tosuConnected && !_osuRunning) {
        connSub.textContent = "Tosu connected. Waiting for osu!...";
      } else if (!_tosuConnected && _osuRunning) {
        connSub.textContent = "osu! found. Waiting for tosu...";
      } else {
        connSub.textContent = "Connect tosu / open osu! or Etterna to start";
      }
    }
  }
}

function _updateOsuStatus() {
  const osuEl = document.getElementById("connectOsu");
  const osuIcon = document.getElementById("connectOsuIcon");
  const osuText = document.getElementById("connectOsuText");
  const dl = document.getElementById("connectDownload");
  if (!osuEl) return;
  osuEl.classList.remove("hidden");
  if (_etternaRunning) {
    osuEl.classList.add("is-running");
    if (osuText) osuText.textContent = "Etterna detected";
    if (dl) dl.classList.add("hidden");
  } else if (_osuRunning) {
    osuEl.classList.add("is-running");
    if (osuText) osuText.textContent = "osu! detected";
  } else {
    osuEl.classList.remove("is-running");
    if (osuText) osuText.textContent = "Game not detected";
  }
}

async function _checkOsuRunning() {
  if (_tosuConnected && introStage === "connected") {
    _stopOsuCheck();
    return;
  }
  try {
    if (window.pywebview && window.pywebview.api && window.pywebview.api.check_osu_running) {
      const res = await window.pywebview.api.check_osu_running();
      if (typeof res === "object" && res !== null) {
        _osuRunning = !!res.osu;
        _etternaRunning = !!res.etterna;
      } else {
        _osuRunning = !!res;
        _etternaRunning = false;
      }
    } else {
      _osuRunning = false;
      _etternaRunning = false;
    }
  } catch (_e) {
    _osuRunning = false;
    _etternaRunning = false;
  }
  _updateOsuStatus();
  _checkAndAdvanceConnection();
}

function _startOsuCheck() {
  if (_osuCheckInterval) return;
  _checkOsuRunning();
  _osuCheckInterval = setInterval(_checkOsuRunning, 3000);
}

function _stopOsuCheck() {
  if (_osuCheckInterval) {
    clearInterval(_osuCheckInterval);
    _osuCheckInterval = null;
  }
}

function _showSearching() {
  if (connIcon) connIcon.innerHTML = '<div class="conn-ring"></div>';
  if (connLabel) connLabel.textContent = "WAITING FOR CONNECTION";
  if (connLabel) connLabel.style.color = "";   // reset any inline color from connected
  if (connectEl) connectEl.classList.remove("is-connected");
  const dl = document.getElementById("connectDownload");
  // Show download hint after 2 s — gives tosu a moment to connect first
  if (dl) dl.classList.add("hidden");
  setTimeout(() => {
    if (introStage !== "connecting") return;   // already advanced, skip
    if (dl) dl.classList.remove("hidden");
  }, 2000);
  _updateOsuStatus();
  _checkAndAdvanceConnection();
}

function _showConnected() {
  if (connIcon) connIcon.innerHTML = '<div class="conn-check"><svg viewBox="0 0 24 24" fill="none" stroke="rgb(55,220,130)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 12 10 16 18 8"/></svg></div>';
  if (connLabel) connLabel.textContent = "CONNECTED";
  if (connLabel) connLabel.style.color = "rgb(55, 220, 130)";
  if (connSub) connSub.textContent = "Tosu found — starting overlay";
  if (connectEl) connectEl.classList.add("is-connected");
  const dl = document.getElementById("connectDownload");
  if (dl) dl.classList.add("hidden");
  // Keep showing osu status even when connected
  _updateOsuStatus();
}

function setIntroStage(stage) {
  // If leaving an intro-only stage forcibly (e.g. WS drops), hide it immediately.
  if (introStage === "tutorial_prompt" && stage !== "tutorial_prompt") {
    const tutEl = document.getElementById("tutorialPromptScreen");
    if (tutEl) { tutEl.classList.add("hidden"); tutEl.classList.remove("fading"); }
  }
  if (introStage === "whats_new" && stage !== "whats_new") {
    if (whatsNewEl) { whatsNewEl.classList.add("hidden"); whatsNewEl.classList.remove("fading"); }
  }
  if (introStage === "hint" && stage !== "hint") {
    if (hintEl) { hintEl.classList.add("hidden"); hintEl.classList.remove("fading"); }
  }
  if (introStage === "hint2" && stage !== "hint2") {
    if (hintEl2) { hintEl2.classList.add("hidden"); hintEl2.classList.remove("fading"); }
  }
  if (introStage === "hint3" && stage !== "hint3") {
    if (hintEl3) { hintEl3.classList.add("hidden"); hintEl3.classList.remove("fading"); }
  }
  if (introStage === "hint4" && stage !== "hint4") {
    if (hintEl4) { hintEl4.classList.add("hidden"); hintEl4.classList.remove("fading"); }
  }
  if (introStage === "hint_settings" && stage !== "hint_settings") {
    const hintSEl = document.getElementById("hintScreenSettings");
    if (hintSEl) { hintSEl.classList.add("hidden"); hintSEl.classList.remove("fading"); }
  }
  introStage = stage;
  document.documentElement.classList.toggle("in-intro", /^(splash|tutorial|whats|hint)/.test(stage));

  switch (stage) {
    case "splash": {
      // Splash screen was removed. Advance to tutorial_prompt immediately.
      setIntroStage("tutorial_prompt");
      break;
    }

    case "tutorial_prompt": {
      const tutPromptEl = document.getElementById("tutorialPromptScreen");
      if (!tutPromptEl) { setIntroStage("whats_new"); break; }

      // Increment how many times this prompt has been shown
      const tutCount = parseInt(localStorage.getItem("danOverlay_tutCount") || "0", 10);
      localStorage.setItem("danOverlay_tutCount", String(tutCount + 1));

      tutPromptEl.classList.remove("hidden", "fading");

      const yesBtn = document.getElementById("tutYesBtn");
      const noBtn = document.getElementById("tutNoBtn");
      const neverBtn = document.getElementById("tutNeverBtn");

      function _hideTutPrompt(nextStage) {
        if (introStage !== "tutorial_prompt") return;
        if (yesBtn) yesBtn.removeEventListener("click", _onYes);
        if (noBtn) noBtn.removeEventListener("click", _onNo);
        if (neverBtn) neverBtn.removeEventListener("click", _onNever);
        tutPromptEl.classList.add("fading");
        setTimeout(() => {
          tutPromptEl.classList.add("hidden");
          setIntroStage(nextStage);
        }, _HINT_FADE_MS);
      }

      function _onYes() { _hideTutPrompt("whats_new"); }
      function _onNo() { _hideTutPrompt("hint_settings"); }
      function _onNever() {
        _settings.neverShowTutorial = true;
        void _saveSettings();
        _hideTutPrompt("done");
      }

      if (yesBtn) yesBtn.addEventListener("click", _onYes);
      if (noBtn) noBtn.addEventListener("click", _onNo);
      if (neverBtn) neverBtn.addEventListener("click", _onNever);
      break;
    }

    case "whats_new": {
      if (!whatsNewEl) { setIntroStage("hint"); break; }
      whatsNewEl.classList.remove("hidden", "fading");
      const wnBtn = document.getElementById("whatsNewBtn");
      // Show button after a short delay — user must click to advance (no auto-advance)
      setTimeout(() => {
        if (introStage !== "whats_new") return;
        if (wnBtn) wnBtn.classList.remove("hidden");
      }, 1000);
      function _advanceFromWhatsNew() {
        if (introStage !== "whats_new") return;
        if (wnBtn) wnBtn.removeEventListener("click", _advanceFromWhatsNew);
        whatsNewEl.classList.add("fading");
        setTimeout(() => {
          whatsNewEl.classList.add("hidden");
          setIntroStage("hint");
        }, _HINT_FADE_MS);
      }
      if (wnBtn) wnBtn.addEventListener("click", _advanceFromWhatsNew);
      break;
    }

    case "hint": {
      if (!hintEl) {
        setIntroStage("hint2");
        break;
      }
      hintEl.classList.remove("hidden", "fading");
      _runHintWalkthrough();
      break;
    }

    case "hint2": {
      if (!hintEl2) {
        setIntroStage("hint3");
        break;
      }
      hintEl2.classList.remove("hidden", "fading");
      _runHintScoringModes();
      break;
    }

    case "hint3": {
      if (!hintEl3) {
        setIntroStage("hint4");
        break;
      }
      hintEl3.classList.remove("hidden", "fading");
      _runHintLayoutModes();
      break;
    }

    case "hint4": {
      if (!hintEl4) {
        setIntroStage("hint_settings");
        break;
      }
      hintEl4.classList.remove("hidden", "fading");
      _runHintReference();
      break;
    }

    case "hint_settings": {
      const hintSEl = document.getElementById("hintScreenSettings");
      if (!hintSEl) {
        setIntroStage("done");
        break;
      }
      hintSEl.classList.remove("hidden", "fading");
      setTimeout(() => {
        if (introStage !== "hint_settings") return;
        hintSEl.classList.add("fading");
        setTimeout(() => {
          hintSEl.classList.add("hidden");
          setIntroStage("done");
        }, _HINT_FADE_MS);
      }, 2000);
      break;
    }

    case "connecting": {
      if (splashEl) splashEl.classList.add("hidden");
      _showSearching();
      if (connectEl) connectEl.classList.remove("hidden", "fading");
      _startOsuCheck();
      break;
    }

    case "connected": {
      if (connectEl) connectEl.classList.remove("hidden", "fading");
      _showConnected();
      setTimeout(() => {
        if (introStage !== "connected") return;
        if (connectEl) connectEl.classList.add("fading");
        setTimeout(() => {
          if (introStage !== "connected") return;
          if (connectEl) connectEl.classList.add("hidden");
          // Show tutorial prompt for first-timers unless they opted out.
          const tutCount = parseInt(localStorage.getItem("danOverlay_tutCount") || "0", 10);
          const showTut = !_settings.neverShowTutorial && tutCount < 2;
          setIntroStage(showTut ? "tutorial_prompt" : "done");
        }, 600);
      }, _CONNECTED_HOLD);
      break;
    }

    case "done": {
      _stopOsuCheck();
      break;
    }
  }
}

/* ── Boot ────────────────────────────────────────────────────────── */

function boot() {
  const isPythonBridge = typeof window.__overlayFromPython === 'function';
  if (!isPythonBridge) {
    window.__overlayFromPython = applyFromPythonBridge;
  }
  bridgeMode = typeof window.__overlayFromPython === 'function';

  setTickerText(ui.mapTicker, "Waiting for beatmap from tosu...");
  setTickerText(ui.statsTicker, "BPM -- · TIME --:-- · NOTES -- · LN -- · OD -- · HP -- · MAPPER --");

  // If we reloaded (e.g. after a skin switch), skip all intro screens.
  const skipIntro = localStorage.getItem("danOverlay_skipIntro") === "1";
  if (skipIntro) {
    localStorage.removeItem("danOverlay_skipIntro");
    if (splashEl) splashEl.classList.add("hidden");
    // Hide connect screen on reload — bridge will already be live.
    if (connectEl) connectEl.classList.add("hidden");
    introStage = "connecting";
    // Clear the cached mapKey so the first map_info after reload triggers
    // a fresh background crossfade. Without this, the _bgGeneration race
    // during boot can silently cancel the crossfade, leaving the skin with
    // a black background until the user switches skins and returns.
    if (ui.bg) ui.bg.dataset.mapKey = "";
  } else {
    // Initialize the connect screen visuals before the bridge-init arrives.
    _showSearching();
    setIntroStage("connecting");
  }

  // Only open the direct tosu WebSocket outside pywebview (browser dev mode).
  // In bridge mode the Python side is the data source; opening it anyway would
  // send an Origin: file:// handshake that recent tosu versions reject,
  // causing "Blocked external WebSocket request" spam. The pywebview bridge
  // can be injected a moment after boot() runs, so wait for the
  // pywebviewready event before deciding; a fallback timer covers plain
  // browsers where that event never fires.
  if (!window.pywebview) {
    const maybeConnect = () => {
      if (!window.pywebview) connect();
    };
    window.addEventListener("pywebviewready", maybeConnect);
    setTimeout(maybeConnect, 3000);
  }

  initVisualizer();
  initMiniViz();
  setChartButtonReady(false);
}

/* ── Resize mode toggle (R key) ─────────────────────────────────── */
let _resizeMode = "free";  // "free" | "locked" — starts as free

function _updateHintLabel() {
  const el = document.getElementById("hintCurrentMode");
  if (el) el.textContent = _resizeMode === "locked" ? "Locked" : "Free";
}

/* Single-step hint: R key toggles Free ↔ Locked, indicator reacts live */
function _runHintWalkthrough() {
  _resizeMode = "free"; // always start in Free

  const btn = document.getElementById("hintBtn");
  const modeFree = document.getElementById("hintModeFree");
  const modeLock = document.getElementById("hintModeLocked");
  const rIndicator = document.getElementById("hintRIndicator");
  const rLabel = document.getElementById("hintRLabel");

  let _everPressed = false;  // first R press starts the Done-button timer
  let _btnTimer = null;

  // Initial UI state — Free mode, key grey + pulsing
  if (rIndicator) { rIndicator.classList.remove("hint-locked", "hint-free-interacted"); }
  if (rLabel) rLabel.textContent = "press to try";
  if (modeFree) modeFree.classList.add("hint-mode-active");
  if (modeLock) modeLock.classList.remove("hint-mode-active");
  if (btn) { btn.textContent = "Done"; btn.classList.add("hidden"); }
  _updateHintLabel();

  function _updateIndicator() {
    if (!rIndicator) return;
    if (_resizeMode === "locked") {
      rIndicator.classList.add("hint-locked");
      rIndicator.classList.remove("hint-free-interacted");
      if (rLabel) rLabel.textContent = "◈ Locked";
    } else {
      rIndicator.classList.remove("hint-locked");
      if (_everPressed) rIndicator.classList.add("hint-free-interacted");
      if (rLabel) rLabel.textContent = "◱ Free";
    }
    // Keep mode rows in sync
    if (modeFree) modeFree.classList.toggle("hint-mode-active", _resizeMode === "free");
    if (modeLock) modeLock.classList.toggle("hint-mode-active", _resizeMode === "locked");
  }

  // Fires AFTER the global keydown handler already toggled _resizeMode
  function _hintKeydown(e) {
    if (e.key !== "r" && e.key !== "R") return;
    if (e.ctrlKey || e.altKey || e.metaKey) return;
    if (introStage !== "hint") return;
    _updateIndicator();
    if (!_everPressed) {
      _everPressed = true;
      _btnTimer = setTimeout(() => {
        if (introStage !== "hint") return;
        if (btn) btn.classList.remove("hidden");
      }, _HINT_BTN_DELAY);
    }
  }
  document.addEventListener("keydown", _hintKeydown);

  function _onBtnClick() {
    if (introStage !== "hint") return;
    document.removeEventListener("keydown", _hintKeydown);
    btn.removeEventListener("click", _onBtnClick);
    if (_btnTimer) clearTimeout(_btnTimer);
    if (hintEl) hintEl.classList.add("fading");
    setTimeout(() => {
      if (hintEl) hintEl.classList.add("hidden");
      setIntroStage("hint2");  // proceed to scoring modes hint
    }, _HINT_FADE_MS);
  }

  if (btn) btn.addEventListener("click", _onBtnClick);
}

function _runHintScoringModes() {
  const btn2 = document.getElementById("hintBtn2");
  const items = [
    { id: "smItem1", key: "1" },
    { id: "smItem2", key: "2" },
    { id: "smItem3", key: "3" },
    { id: "smItem4", key: "4" },
  ];

  // Start all items dimmed — light up on interaction
  items.forEach(({ id }) => {
    const el = document.getElementById(id);
    if (el) el.classList.remove("hint-mode-active");
  });

  let _everPressed = false;
  let _btnTimer = null;

  function _hintKeydown2(e) {
    if (!e.ctrlKey || e.altKey || e.metaKey) return;
    if (introStage !== "hint2") return;
    const idx = ["1", "2", "3", "4"].indexOf(e.key);
    if (idx === -1) return;
    e.preventDefault();

    const el = document.getElementById(items[idx].id);
    if (el) {
      el.classList.add("hint-mode-active", "hint-mode-pressed");
      // Remove press flash class after animation
      setTimeout(() => el.classList.remove("hint-mode-pressed"), 400);
    }

    if (!_everPressed) {
      _everPressed = true;
      _btnTimer = setTimeout(() => {
        if (introStage !== "hint2") return;
        if (btn2) btn2.classList.remove("hidden");
      }, _HINT2_BTN_DELAY);
    }
  }
  document.addEventListener("keydown", _hintKeydown2);

  function _onDone() {
    if (introStage !== "hint2") return;
    clearTimeout(_btnTimer);
    document.removeEventListener("keydown", _hintKeydown2);
    btn2.removeEventListener("click", _onDone);
    if (hintEl2) hintEl2.classList.add("fading");
    setTimeout(() => {
      if (hintEl2) hintEl2.classList.add("hidden");
      setIntroStage("hint3");
    }, _HINT_FADE_MS);
  }
  if (btn2) btn2.addEventListener("click", _onDone);
}

function _runHintLayoutModes() {
  const btn3 = document.getElementById("hintBtn3");
  const items = [
    document.getElementById("lmItem1"),
    document.getElementById("lmItem2"),
    document.getElementById("lmItem3"),
  ];
  const layoutOrder = ["complete", "simplified", "compact"];
  let _presses = 0;

  // Sync to current layout
  function _syncItems() {
    const cur = layoutOrder.indexOf(_layoutMode);
    items.forEach((el, i) => {
      if (!el) return;
      el.classList.toggle("hint-mode-active", i === cur);
    });
  }
  _syncItems();

  // Show button after the first L press
  function _hintKeydownL(e) {
    if (introStage !== "hint3") return;
    if ((e.key !== "l" && e.key !== "L") || e.ctrlKey || e.altKey || e.metaKey) return;
    // The global L handler will update _layoutMode; let it run first.
    requestAnimationFrame(() => {
      _syncItems();
      _presses++;
      if (_presses === 1) {
        setTimeout(() => {
          if (introStage !== "hint3") return;
          if (btn3) btn3.classList.remove("hidden");
        }, 600);
      }
    });
  }
  document.addEventListener("keydown", _hintKeydownL);

  function _onNext3() {
    if (introStage !== "hint3") return;
    document.removeEventListener("keydown", _hintKeydownL);
    btn3.removeEventListener("click", _onNext3);
    if (hintEl3) hintEl3.classList.add("fading");
    setTimeout(() => {
      if (hintEl3) hintEl3.classList.add("hidden");
      setIntroStage("hint4");
    }, _HINT_FADE_MS);
  }
  if (btn3) btn3.addEventListener("click", _onNext3);

  // Also show button after 1.5 s so user doesn't get stuck if L doesn't land
  setTimeout(() => {
    if (introStage !== "hint3") return;
    if (btn3) btn3.classList.remove("hidden");
  }, 1500);
}

function _runHintReference() {
  const btn4 = document.getElementById("hintBtn4");
  // All items are already visible and active — just show the button after a beat.
  setTimeout(() => {
    if (introStage !== "hint4") return;
    if (btn4) btn4.classList.remove("hidden");
  }, 800);

  function _onDone4() {
    if (introStage !== "hint4") return;
    btn4.removeEventListener("click", _onDone4);
    if (hintEl4) hintEl4.classList.add("fading");
    setTimeout(() => {
      if (hintEl4) hintEl4.classList.add("hidden");
      setIntroStage("hint_settings");
    }, _HINT_FADE_MS);
  }
  if (btn4) btn4.addEventListener("click", _onDone4);
}

document.addEventListener("keydown", (e) => {
  if (_cfgIsOpen()) return;
  if (!isKeybind("resize_toggle", e) && !isKeybind("resize_reset", e)) return;

  if (isKeybind("resize_reset", e)) {
    // Ctrl+R (default) — reset window to default 700×320 and clear zoom
    e.preventDefault();
    _resizeMode = "free";
    _freeZoom = 0;
    _resetZoom();
    if (!window.pywebview?.__compat) window.pywebview?.api?.set_resize_mode?.("free", 0);   // the window's border too
    _updateHintLabel();
    const panel = document.getElementById("danPanel") || document.getElementById("overlay");
    const isExpanded = panel && (panel.classList.contains("is-expanded") || panel.classList.contains("expanded"));
    if (_CURRENT_SKIN === "4") {
      const [w4, h4] = _windowSize("4", isExpanded ? "expanded" : "collapsed", 284, isExpanded ? 466 : 335);
      if (window.pywebview?.api?.set_window_size) _sizeWindow(w4, h4);
      document.documentElement.style.zoom = 0.61;
      if (typeof showToast === "function") showToast(`Reset: ${w4}×${h4} ◱`);
    } else if (_CURRENT_SKIN === "5") {
      const [w5, h5] = _windowSize("5", isExpanded ? "expanded" : "collapsed", 589, isExpanded ? 272 : 170);
      if (window.pywebview?.api?.set_window_size) _sizeWindow(w5, h5);
      document.documentElement.style.zoom = 0.75;
      if (typeof window._resetP2ResizeStates === "function") {
        window._resetP2ResizeStates();
      }
      if (typeof showToast === "function") showToast(`Reset: ${w5}×${h5} ◱`);
    } else if (_CURRENT_SKIN === "6") {
      const [w6, h6] = _windowSize("6", isExpanded ? "expanded" : "collapsed", 645, isExpanded ? 297 : 211);
      if (window.pywebview?.api?.set_window_size) _sizeWindow(w6, h6);
      document.documentElement.style.zoom = 0.73;
      if (typeof showToast === "function") showToast(`Reset: ${w6}×${h6} ◱`);
    } else if (_CURRENT_SKIN === "8") {
      const [w8, h8] = _windowSize("8", isExpanded ? "expanded" : "collapsed", 594, isExpanded ? 234 : 138);
      if (window.pywebview?.api?.set_window_size) _sizeWindow(w8, h8);
      document.documentElement.style.zoom = 0.94;
      if (typeof showToast === "function") showToast(`Reset: ${w8}×${h8} ◱`);
    } else if (_CURRENT_SKIN === "9") {
      const [w9, h9] = _windowSize("9", _layoutMode, 540, 185);
      if (window.pywebview?.api?.set_window_size) _sizeWindow(w9, h9);
      document.documentElement.style.zoom = 1;
      const base9 = _dimsFor("9", _layoutMode, "viewport") || [524, 146];
      _lockedBaseWidth = base9[0];
      _lockedBaseHeight = base9[1];
      _lockedBaseZoom = 1;
      if (typeof showToast === "function") showToast(`Reset: ${w9}×${h9} ◱`);
    } else if (_CURRENT_SKIN === "10") {
      const isExp = document.getElementById("hud-10")?.classList.contains("expanded");
      const key = isExp ? "expanded" : "collapsed";
      const [w10, h10] = _windowSize("10", key, 677, isExp ? 291 : 161);
      if (window.pywebview?.api?.set_window_size) _sizeWindow(w10, h10);
      document.documentElement.style.zoom = 1;
      const base10 = _dimsFor("10", key, "viewport") || [661, isExp ? 252 : 122];
      _lockedBaseWidth = base10[0];
      _lockedBaseHeight = base10[1];
      _lockedBaseZoom = 1;
      if (typeof showToast === "function") showToast(`Reset: ${w10}×${h10} ◱`);
    } else if (_CURRENT_SKIN === "11") {
      const isExp = document.getElementById("hud-11")?.classList.contains("expanded");
      const key = isExp ? "expanded" : "collapsed";
      const [w11, h11] = _windowSize("11", key, 800, isExp ? 252 : 236);
      if (window.pywebview?.api?.set_window_size) _sizeWindow(w11, h11);
      document.documentElement.style.zoom = 1;
      const base11 = _dimsFor("11", key, "viewport") || [784, isExp ? 213 : 197];
      _lockedBaseWidth = base11[0];
      _lockedBaseHeight = base11[1];
      _lockedBaseZoom = 1;
      if (typeof showToast === "function") showToast(`Reset: ${w11}×${h11} ◱`);
    } else if (_CURRENT_SKIN === "12") {
      const isExp = document.getElementById("hud-12")?.classList.contains("expanded");
      const key = isExp ? "expanded" : "collapsed";
      const [w12, h12] = _windowSize("12", key, 646, isExp ? 202 : 171);
      if (window.pywebview?.api?.set_window_size) _sizeWindow(w12, h12);
      document.documentElement.style.zoom = 0.77;
      const base12 = _dimsFor("12", key, "viewport") || [630, isExp ? 163 : 132];
      _lockedBaseWidth = base12[0];
      _lockedBaseHeight = base12[1];
      _lockedBaseZoom = 0.77;
      if (typeof showToast === "function") showToast(`Reset: ${w12}×${h12} ◱`);
    } else if (_CURRENT_SKIN === "13") {
      const isExp = document.getElementById("hud-13")?.classList.contains("expanded");
      const key = isExp ? "expanded" : "collapsed";
      const [w13, h13] = _windowSize("13", key, 540, isExp ? 340 : 176);
      if (window.pywebview?.api?.set_window_size) _sizeWindow(w13, h13);
      document.documentElement.style.zoom = 1;
      _lockedBaseWidth = w13;
      _lockedBaseHeight = h13;
      _lockedBaseZoom = 1;
      if (typeof showToast === "function") showToast(`Reset: ${w13}×${h13} ◱`);
    } else if (_CURRENT_SKIN === "14") {
      const key = _courseLayoutKey();
      const [w14, h14] = _windowSize("14", key, 572, key === "expanded" ? 320 : 188);
      if (window.pywebview?.api?.set_window_size) _sizeWindow(w14, h14);
      document.documentElement.style.zoom = 1;
      _lockedBaseWidth = w14;
      _lockedBaseHeight = h14;
      _lockedBaseZoom = 1;
      if (typeof showToast === "function") showToast(`Reset: ${w14}×${h14} ◱`);
    } else if (_CURRENT_SKIN === "15") {
      const [w15, h15] = _windowSize("15", "default", 640, 360);
      if (window.pywebview?.api?.set_window_size) _sizeWindow(w15, h15);
      _lockedBaseWidth = w15;
      _lockedBaseHeight = h15;
      _lockedBaseZoom = 1;
      if (typeof showToast === "function") showToast(`Reset: ${w15}×${h15} ◱`);
    } else {
      const [w0, h0] = _CURRENT_SKIN === "7" ? _windowSize("7", "default", 784, 301) : _windowSize(_CURRENT_SKIN, "complete", 684, 281);
      _layoutMode = "complete";          // before its size is asked for
      if (window.pywebview?.__compat) window.pywebview.api.reset_window_size();
      else _sizeWindow(w0, h0);
      if (typeof showToast === "function") showToast(`Reset: ${w0}×${h0} ◱`);
    }
    // Also reset layout to full (for skins that use classic layout modes).
    // Skins 9-12 keep their active layout — their reset uses the per-layout size.
    if (_CURRENT_SKIN !== "9" && _CURRENT_SKIN !== "10" && _CURRENT_SKIN !== "11" && _CURRENT_SKIN !== "12" && _CURRENT_SKIN !== "13" && _CURRENT_SKIN !== "14" && _CURRENT_SKIN !== "15") {
      _layoutMode = "complete";
      _settings.layout = "complete";
      document.getElementById("danPanel")?.classList.remove("layout-simplified", "layout-compact");
    }
    return;
  }

  // resize_toggle — toggle free ↔ locked
  const nextMode = _resizeMode === "free" ? "locked" : "free";
  let lockRatio = 0.0;
  if (nextMode === "locked") {
    const info = _syncLockedBaseForCurrentSkin(true);
    lockRatio = info.outerRatio;
  }
  _freeZoom = nextMode === "free" ? _currentZoomFactor() : 0;      // it stays as it looks now
  _resizeMode = nextMode;
  _updateHintLabel();
  adaptZoom();

  if (window.pywebview && window.pywebview.api && typeof window.pywebview.api.set_resize_mode === "function") {
    window.pywebview.api.set_resize_mode(_resizeMode, lockRatio);
  }

  const label = _resizeMode === "locked"
    ? "Resize: Locked ◈ (proportional)"
    : "Resize: Free ◱";
  if (typeof showToast === "function") showToast(label);
});

// Ctrl+1 — Reform (default mode)
document.addEventListener("keydown", (e) => {
  if (_cfgIsOpen()) return;
  if (!isKeybind("mode_reform", e)) return;
  e.preventDefault();
  _chooseLadder("reform");
  showModeAnnounce("Reform", "reform");
});

// Ctrl+2 — Celestial
document.addEventListener("keydown", (e) => {
  if (_cfgIsOpen()) return;
  if (!isKeybind("mode_celestial", e)) return;
  e.preventDefault();
  _chooseLadder("celestial");
  showModeAnnounce("Celestial", "celestial");
});

// Ctrl+3 — Signicial
document.addEventListener("keydown", (e) => {
  if (_cfgIsOpen()) return;
  if (!isKeybind("mode_signicial", e)) return;
  e.preventDefault();
  _chooseLadder("signicial");
  showModeAnnounce("Signicial", "signicial");
});

// Ctrl+4 — Shoegazer
document.addEventListener("keydown", (e) => {
  if (_cfgIsOpen()) return;
  if (!isKeybind("mode_shoegazer", e)) return;
  e.preventDefault();
  if (_settings.engine === "isor") {
    showToast("Shoegazer mode is not supported by ISOR (Reform, Celestial & Signicial only)", 2200);
    return;
  }
  _chooseLadder("shoegazer");
  showModeAnnounce("Shoegazer", "shoegazer");
});

// Ctrl+5 — LN Course (manual pin / unpin)
document.addEventListener("keydown", (e) => {
  if (_cfgIsOpen()) return;
  if (!isKeybind("mode_ln_course", e)) return;
  e.preventDefault();
  if (_settings.engine === "isor") {
    showToast("LN Course mode is not supported by ISOR (Reform, Celestial & Signicial only)", 2200);
    return;
  }
  if (_lnModePinned) {
    // Unpin: revert to pipeline control
    _lnModePinned = false;
    _lnOverrideActive = false;
    _updateScoringModeBadge();
    const restoreName = _scoringMode === "celestial" ? "Celestial"
      : _scoringMode === "signicial" ? "Signicial"
        : _scoringMode === "shoegazer" ? "Shoegazer"
          : "Reform";
    showModeAnnounce(restoreName, _scoringMode);
  } else {
    // Pin: force LN Course mode regardless of pipeline
    _lnModePinned = true;
    _lnOverrideActive = true;
    _updateScoringModeBadge();
    showModeAnnounce("LN Course \u25C8", "ln_course");
  }
  if (_lastAnalysisPayload) _renderAnalysisPayload(_lastAnalysisPayload);
});

// Tab — toggle whether the overlay stays pinned above osu
document.addEventListener("keydown", (e) => {
  if (_cfgIsOpen()) return;
  if (!isKeybind("overlay_pin", e)) return;
  e.preventDefault();
  if (window.pywebview?.api?.toggle_overlay_pin) {
    window.pywebview.api.toggle_overlay_pin().then((isPinned) => {
      if (typeof showToast === "function") {
        showToast(isPinned
          ? "Overlay pin ON — stays above osu ◈"
          : "Overlay pin OFF — normal window order ◱"
        );
      }
    });
  }
});

function _getCanonicalSkinInfo() {
  let layoutKey = "collapsed";
  let fallbackW = 684;
  let fallbackH = 281;
  let canonicalZoom = 1;

  if (_CURRENT_SKIN === "10" || _CURRENT_SKIN === "11" || _CURRENT_SKIN === "12" || _CURRENT_SKIN === "13" || _CURRENT_SKIN === "14" || _CURRENT_SKIN === "15") {
    const isExp = document.getElementById("hud-" + _CURRENT_SKIN)?.classList.contains("expanded") ||
                  document.querySelector(".proposal-hud")?.classList.contains("expanded");
    layoutKey = isExp ? "expanded" : "collapsed";
    if (_CURRENT_SKIN === "10") {
      fallbackW = 661;
      fallbackH = isExp ? 252 : 122;
      canonicalZoom = 1;
    } else if (_CURRENT_SKIN === "11") {
      fallbackW = 784;
      fallbackH = isExp ? 213 : 197;
      canonicalZoom = 1;
    } else if (_CURRENT_SKIN === "12") {
      fallbackW = 630;
      fallbackH = isExp ? 163 : 132;
      canonicalZoom = 0.77;
    } else if (_CURRENT_SKIN === "13") {
      fallbackW = 540;
      fallbackH = isExp ? 340 : 176;
      canonicalZoom = 1;
    } else if (_CURRENT_SKIN === "14") {
      layoutKey = _courseLayoutKey();
      fallbackW = 572;
      fallbackH = layoutKey === "expanded" ? 320 : 188;
      canonicalZoom = 1;
    } else if (_CURRENT_SKIN === "15") {
      layoutKey = "default";
      fallbackW = 640;
      fallbackH = 360;
      canonicalZoom = 1;
    }
  } else if (_CURRENT_SKIN === "8") {
    const isExp = document.getElementById("overlay")?.classList.contains("expanded");
    layoutKey = isExp ? "expanded" : "collapsed";
    fallbackW = 578;
    fallbackH = isExp ? 195 : 99;
    canonicalZoom = 0.94;
  } else if (_CURRENT_SKIN === "4" || _CURRENT_SKIN === "5" || _CURRENT_SKIN === "6") {
    const panel = document.getElementById("danPanel") || document.getElementById("overlay");
    const isExp = panel && (panel.classList.contains("is-expanded") || panel.classList.contains("expanded"));
    layoutKey = isExp ? "expanded" : "collapsed";
    if (_CURRENT_SKIN === "4") {
      fallbackW = 268;
      fallbackH = isExp ? 427 : 296;
      canonicalZoom = 0.61;
    } else if (_CURRENT_SKIN === "5") {
      fallbackW = 573;
      fallbackH = isExp ? 233 : 131;
      canonicalZoom = 0.75;
    } else if (_CURRENT_SKIN === "6") {
      fallbackW = 629;
      fallbackH = isExp ? 258 : 172;
      canonicalZoom = 0.73;
    }
  } else if (_CURRENT_SKIN === "9") {
    layoutKey = _layoutMode || "complete";
    canonicalZoom = 1;
    if (layoutKey === "complete") {
      fallbackW = 524; fallbackH = 146;
    } else if (layoutKey === "simplified") {
      fallbackW = 409; fallbackH = 129;
    } else {
      fallbackW = 323; fallbackH = 93;
    }
  } else if (_CURRENT_SKIN === "7") {
    layoutKey = "default";
    fallbackW = 784; fallbackH = 301;
    canonicalZoom = 1;
  } else {
    layoutKey = _layoutMode || "complete";
    canonicalZoom = 1;
    fallbackW = 684;
    fallbackH = layoutKey === "complete" ? 281 : (layoutKey === "simplified" ? 181 : 37);
  }

  const base = _dimsFor(_CURRENT_SKIN, layoutKey, "viewport") || [fallbackW, fallbackH];
  return {
    layoutKey,
    baseW: base[0],
    baseH: base[1],
    canonicalZoom,
    outerW: base[0] + 16,
    outerH: base[1] + 39,
    outerRatio: (base[0] + 16) / (base[1] + 39)
  };
}

function _syncLockedBaseForCurrentSkin(enforceCanonical = false) {
  const info = _getCanonicalSkinInfo();
  _lockedBaseWidth = info.baseW;
  _lockedBaseHeight = info.baseH;
  _lockedBaseZoom = info.canonicalZoom;

  if (enforceCanonical) {
    if (window.pywebview?.api?.set_window_size) {
      _sizeWindow(info.baseW, info.baseH);
    }
    _applyZoom(info.canonicalZoom);
  }
  return info;
}

/* Responsive Zooming and Performance Scaling for High Resolutions */
// Base dimensions the overlay was designed at.
const _BASE_W = 700;
const _BASE_H = 320;
let _lockedBaseWidth = _BASE_W;
let _lockedBaseHeight = _BASE_H;
let _lockedBaseZoom = 1;

_syncLockedBaseForCurrentSkin(false);

function _currentZoomFactor() {
  const raw = parseFloat(document.documentElement.style.zoom || "1");
  return Number.isFinite(raw) && raw > 0 ? raw : 1;
}

function _applyZoom(zoomFactor) {
  if (!Number.isFinite(zoomFactor) || zoomFactor <= 0 || Math.abs(zoomFactor - 1) < 0.001) {
    document.documentElement.style.zoom = "";
    return;
  }

  document.documentElement.style.zoom = zoomFactor.toFixed(4);
}

// Free: the window has any shape, and what did not fit in it was cut.  Under the size
// a skin gets by with (skin_dimensions.json, "fit": the part of its normal one) all of
// it shrinks, and it grows back with the window up to the size it had.
let _freeZoom = 0;                       // that size, kept from Locked; 0: the skin's own
function _fittingZoom() {
  const info = _getCanonicalSkinInfo(), own = _freeZoom || info.canonicalZoom;
  if (_cfgIsOpen()) return own;          // the settings have the window for themselves
  const [partW, partH] = _dimsFor(_CURRENT_SKIN, info.layoutKey, "fit") || [1, 1];
  return Math.min(own, info.canonicalZoom * Math.min(window.innerWidth / (info.baseW * partW), window.innerHeight / (info.baseH * partH)));
}

function adaptZoom() {
  const curZoom = _currentZoomFactor();
  const physicalW = window.innerWidth;
  const physicalH = window.innerHeight;
  const isLarge = physicalW >= 900;

  document.documentElement.style.setProperty(
    "--glass-blur",
    isLarge ? "blur(12px) saturate(140%)" : "blur(24px) saturate(160%)"
  );

  // Skin 15 draws itself at whatever size it is given.
  if (_CURRENT_SKIN !== "15" && _resizeMode === "locked" && _lockedBaseWidth > 0 && _lockedBaseHeight > 0) {
    // Locked mode keeps the current Free-mode visual scale on entry, then
    // scales proportionally from that exact window/zoom state on future resizes.
    const widthRatio = physicalW / _lockedBaseWidth;
    const heightRatio = physicalH / _lockedBaseHeight;
    const zoomFactor = Math.max(_CURRENT_SKIN === "13" || _CURRENT_SKIN === "14" ? 0.3 : 0.4, _lockedBaseZoom * Math.min(widthRatio, heightRatio));
    if (Math.abs(zoomFactor - curZoom) > 0.005) {
      _applyZoom(zoomFactor);
    }
  }
  // OBS and tosu pages have a size of their own, and skin 15 fits in any.
  if (_CURRENT_SKIN !== "15" && _resizeMode === "free" && !window.pywebview?.__compat && physicalW > 0 && physicalH > 0) {
    const zoomFactor = _fittingZoom();
    if (Math.abs(zoomFactor - curZoom) > 0.005) _applyZoom(zoomFactor);
  }

  syncMapTitleMarquee();
  // The dimensions readout is intentionally not refreshed: it was a development
  // aid, not part of the HUD.
  _removeResolutionIndicator();
}

function _removeResolutionIndicator() {
  // Disabled: the dimensions badge was a development aid.  Remove it if a
  // previous build left one in the DOM.
  const existing = document.getElementById("tempResIndicator");
  if (existing && existing.parentNode) {
    existing.parentNode.removeChild(existing);
  }
}

function _updateResolutionIndicator() {
  let badge = document.getElementById("tempResIndicator");
  if (!badge) {
    badge = document.createElement("div");
    badge.id = "tempResIndicator";
    badge.style.position = "fixed";
    badge.style.top = "12px";
    badge.style.right = "12px";
    badge.style.backgroundColor = "rgba(10, 10, 12, 0.9)";
    badge.style.backdropFilter = "blur(12px)";
    badge.style.webkitBackdropFilter = "blur(12px)";
    badge.style.color = "#ffffff";
    badge.style.fontFamily = "monospace";
    badge.style.fontSize = "10px";
    badge.style.lineHeight = "1.4";
    badge.style.padding = "8px 12px";
    badge.style.borderRadius = "12px";
    badge.style.border = "1px solid rgba(255, 255, 255, 0.08)";
    badge.style.zIndex = "99999";
    badge.style.pointerEvents = "auto";
    badge.style.cursor = "pointer";
    badge.style.boxShadow = "0 8px 24px rgba(0, 0, 0, 0.6)";
    badge.style.transition = "border-color 0.3s ease, background-color 0.3s ease";
    badge.title = "Click to copy dimensions to clipboard";

    badge.addEventListener("mouseenter", () => {
      badge.style.borderColor = "var(--dan-primary, #5ddfb0)";
      badge.style.backgroundColor = "rgba(20, 20, 24, 0.95)";
    });
    badge.addEventListener("mouseleave", () => {
      badge.style.borderColor = "rgba(255, 255, 255, 0.08)";
      badge.style.backgroundColor = "rgba(10, 10, 12, 0.9)";
    });

    badge.addEventListener("click", () => {
      const curZoom = _currentZoomFactor();
      const innerW = window.innerWidth;
      const innerH = window.innerHeight;
      const outerW = innerW + 16;
      const outerH = innerH + 39;
      const zoomPct = Math.round(curZoom * 100);
      const panel = document.getElementById("danPanel") || document.getElementById("overlay");
      const isExpanded = panel && (panel.classList.contains("is-expanded") || panel.classList.contains("expanded") || document.querySelector(".proposal-hud")?.classList.contains("expanded"));
      const layout = isExpanded ? "Expanded" : "Collapsed";

      const copyText = `[DanOverlay Dimensions]
Skin: ${_CURRENT_SKIN} (${_CURRENT_SKIN === "15" ? "Josh type shit v2" : _CURRENT_SKIN === "14" ? "Course" : _CURRENT_SKIN === "13" ? "Pulse" : _CURRENT_SKIN === "12" ? "Swiss Brutalist Ticker" : _CURRENT_SKIN === "11" ? "Chrono-Tachometer Blade" : _CURRENT_SKIN === "10" ? "Dynamic Orbital Island" : _CURRENT_SKIN === "9" ? "Josh type shit" : _CURRENT_SKIN === "8" ? "Hero-Dan Lazer" : _CURRENT_SKIN === "7" ? "Sunny Rebirth" : _CURRENT_SKIN === "6" ? "Dark Vignette" : _CURRENT_SKIN === "5" ? "Broadcast Bar" : _CURRENT_SKIN === "4" ? "Vertical Monolith" : _CURRENT_SKIN === "3" ? "Graph" : _CURRENT_SKIN === "2" ? "Classic" : "Modern"})
Inner (Viewport): ${innerW} × ${innerH}
Outer (Window): ${outerW} × ${outerH}
Zoom: ${zoomPct}%
Resize Mode: ${_resizeMode.toUpperCase()}
Layout: ${layout}`;

      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(copyText).then(() => {
          showToast("HUD dimensions copied", 1800);
        }).catch(() => {
          _fallbackCopyText(copyText);
        });
      } else {
        _fallbackCopyText(copyText);
      }
    });

    document.body.appendChild(badge);
  }

  const curZoom = _currentZoomFactor();
  const innerW = window.innerWidth;
  const innerH = window.innerHeight;
  // Outer dimensions = viewport + the frame offsets (16 px width, 39 px height)
  const outerW = innerW + 16;
  const outerH = innerH + 39;
  const zoomPct = Math.round(curZoom * 100);

  badge.innerHTML = `
    <div style="color:var(--dan-primary, #5ddfb0);font-weight:bold;margin-bottom:4px;letter-spacing:1px;font-family:'Inter',sans-serif;font-size:9px;text-transform:uppercase">HUD Medidor (Copiar)</div>
    <div style="display:grid;grid-template-columns:auto auto;gap:4px 12px;opacity:0.9">
      <span>Viewport (Inner):</span><span style="color:#5ddfb0;font-weight:bold">${innerW} × ${innerH}</span>
      <span>Window (Outer):</span><span style="color:#ffb627">${outerW} × ${outerH}</span>
      <span>Zoom Actual:</span><span style="color:#b48cff">${zoomPct}%</span>
      <span>Redimensionar:</span><span style="color:#59f">${_resizeMode.toUpperCase()}</span>
    </div>
  `;
}

function _fallbackCopyText(text) {
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.style.position = "fixed";
  ta.style.left = "-9999px";
  document.body.appendChild(ta);
  ta.focus();
  ta.select();
  try {
    document.execCommand("copy");
    showToast("HUD dimensions copied", 1800);
  } catch (_) {
    showToast("Failed to copy", 1800);
  }
  document.body.removeChild(ta);
}

function _resetZoom() {
  document.documentElement.style.zoom = "";
}
window.addEventListener('resize', adaptZoom);
adaptZoom();

// L key — cycle layout density
document.addEventListener("keydown", (e) => {
  if (_cfgIsOpen()) return;
  if (!isKeybind("layout_cycle", e)) return;
  e.preventDefault();
  _cycleLayout();
});

// C key — interactive calculation animation test for proposals (skins 10, 11, 12)
document.addEventListener("keydown", (e) => {
  if (_cfgIsOpen()) return;
  if (e.key === "c" || e.key === "C") {
    if (!e.ctrlKey && !e.altKey && !e.metaKey && (_CURRENT_SKIN === "10" || _CURRENT_SKIN === "11" || _CURRENT_SKIN === "12" || _CURRENT_SKIN === "13" || _CURRENT_SKIN === "14" || _CURRENT_SKIN === "15")) {
      if (document.activeElement && (document.activeElement.tagName === "INPUT" || document.activeElement.tagName === "SELECT" || document.activeElement.tagName === "TEXTAREA")) return;
      e.preventDefault();
      if (_proposalsIsComputing) {
        _stopProposalsComputingAnimation();
      } else {
        _startProposalsComputingAnimation();
        setTimeout(() => {
          if (_proposalsIsComputing && _lastProposalPayload) {
            _updateProposalsSkin(_lastProposalPayload);
          }
        }, 1650);
      }
    }
  }
});

// Ctrl+, — open settings panel
document.addEventListener("keydown", (e) => {
  if (_cfgIsOpen()) return;
  if (!isKeybind("open_settings", e)) return;
  e.preventDefault();
  _openSettings();
});

/* ── Settings panel ─────────────────────────────────────────────────── */
let _cfgPendingAction = null;
let _cfgCaptureBadge = null;
let _cfgCaptureBtn = null;
let _cfgPrevHeight = null;
let _cfgPrevWidth = null;
let _cfgExpandedForModal = false;
const _CFG_OPEN_HEIGHT = 620;
const _CFG_OPEN_WIDTH = 580;
let _isOpeningSettings = false;

function _formatKeybind(kb) {
  const parts = [];
  if (kb.ctrl) parts.push("Ctrl");
  if (kb.alt) parts.push("Alt");
  const key = kb.key === " " ? "Space"
    : kb.key.length === 1 ? kb.key.toUpperCase()
      : kb.key;
  parts.push(key);
  return parts.join("+");
}

async function _openSettings() {
  if (_isOpeningSettings) return;
  const overlay = document.getElementById("cfgOverlay");
  if (!overlay) return;
  _isOpeningSettings = true;

  // Capture current client dimensions before expanding so we can restore them cleanly
  _cfgPrevWidth = window.innerWidth;
  _cfgPrevHeight = window.innerHeight;

  const targetW = Math.max(window.innerWidth, _CFG_OPEN_WIDTH);
  const targetH = Math.max(window.innerHeight, _CFG_OPEN_HEIGHT);

  if (targetW !== window.innerWidth || targetH !== window.innerHeight) {
    _cfgExpandedForModal = true;
    _sizeWindow(targetW, targetH, true);
  } else {
    _cfgExpandedForModal = false;
  }

  _renderCfgPanel();
  document.documentElement.classList.add("cfg-shown");
  overlay.classList.add("is-open");
  adaptZoom();
  overlay.setAttribute("aria-hidden", "false");
  _isOpeningSettings = false;
}

function _closeSettings() {
  const overlay = document.getElementById("cfgOverlay");
  if (!overlay || !overlay.classList.contains("is-open")) return;
  _cancelKeybindCapture();
  overlay.classList.remove("is-open");
  overlay.setAttribute("aria-hidden", "true");
  document.documentElement.classList.remove("cfg-shown");

  // Restore window to pre-settings dimensions if we expanded them.
  if (_cfgExpandedForModal && _cfgPrevWidth && _cfgPrevHeight) {
    if (window.pywebview?.api?.set_window_size) {
      _sizeWindow(_cfgPrevWidth, _cfgPrevHeight);
    }
  }
  _cfgExpandedForModal = false;
  _cfgPrevHeight = null;
  _cfgPrevWidth = null;
  adaptZoom();
}

// The options of look-options.js that do nothing in this skin leave the panel;
// the ones that need a word about when they show get it under their name.
const _LOOK_ROWS = {
  cfgBlurSlider: "blur", cfgBrightSlider: "brightness", cfgLogoSizeSlider: "logoSize",
  cfgLogoOpacitySlider: "logoOpacity", cfgDanScaleSlider: "danScale",
  cfgReduceMotionChk: "reduceMotion", cfgResultFxChk: "resultFx", cfgResultPerfChk: "resultPerf",
};
function _keepUsefulRows(wrap) {
  if (!window.LookOptions) return;
  const WIDE = "Seen in the wide layout (L)";
  const hintIn = (row, hint) => {
    if (!hint || row.querySelector(".cfg-label-hint")) return;
    const el = document.createElement("span");
    el.className = "cfg-label-hint";
    el.textContent = hint;
    row.querySelector(".cfg-label")?.appendChild(el);
  };
  for (const [id, key] of Object.entries(_LOOK_ROWS)) {
    const row = wrap.querySelector("#" + id)?.closest(".cfg-row");
    if (!row) continue;
    const where = LookOptions.where(key, _CURRENT_SKIN);
    if (!where) { row.remove(); continue; }
    hintIn(row, where === "wide" ? WIDE : (LookOptions.find(key)[7] || {}).hint);
  }
  // Difficulty Metric has a section of its own in every page
  const metric = document.getElementById("cfgMetricSelect"), metricIn = LookOptions.where("displayMetric", _CURRENT_SKIN);
  if (metric && !metricIn) metric.closest("section")?.remove();
  else if (metric && metricIn === "wide") hintIn(metric.closest(".cfg-row"), WIDE);
  if (metric && _CURRENT_SKIN === "15") metric.querySelector('option[value="both"]')?.remove();   // one number on top
  if (_CURRENT_SKIN === "15") _addLookRows(wrap);
  _addLinkRow(wrap);
}

// Sizes that move together: which ones, over the first of them.  Made again each
// time the panel opens: the menus of OBS and tosu change them too
function _addLinkRow(scope) {
  if (!window.LookOptions) return;
  const sizes = LookOptions.sizes(_CURRENT_SKIN);
  if (sizes.length < 2) return;
  const row = document.createElement("div"), label = document.createElement("span");
  scope.querySelector(".cfg-links")?.remove();
  row.className = "cfg-row cfg-links";
  label.className = "cfg-label"; label.textContent = "Move together";
  label.insertAdjacentHTML("beforeend", '<span class="cfg-label-hint">These sizes change at the same time and keep their proportion</span>');
  row.append(label, LookOptions.linker(_CURRENT_SKIN, { box: "cfg-chips", chip: "cfg-chip" },
    (tag, cls, text) => Object.assign(document.createElement(tag), { className: cls, textContent: text || "" }),
    _settings.linkedSizes, (links) => { _settings.linkedSizes = links; void _saveSettings(); }));
  scope.querySelector(`[data-look="${sizes[0][0]}"]`)?.closest(".cfg-row")?.before(row);
}
// A size moves, and the ones linked to it with it.  done: the slider was let go
let _sizesFrom = null;
function _setSize(key, v, done) {
  _sizesFrom = _sizesFrom || Object.fromEntries(LookOptions.sizes(_CURRENT_SKIN).map(([k]) => [k, _settings[k]]));
  Object.assign(_settings, LookOptions.resize(_CURRENT_SKIN, _sizesFrom, _settings.linkedSizes, key, v));
  if (done) _sizesFrom = null;
  _fillLookRows(document);
}

// Skin 15: its rows are made from the list itself.  They apply while they move
// and are saved when let go.
function _addLookRows(wrap) {
  const music = document.createElement("section");
  music.innerHTML = '<p class="cfg-section-title">Music</p>';
  const visual = document.createDocumentFragment();
  LookOptions.rows.forEach((row) => {
    const [key, label, min, max, step, , , more] = row;
    if (LookOptions.where(key, _CURRENT_SKIN) !== "all" || more?.window || key === "reduceMotion" || key === "resultFx") return;     // those two have their row
    const line = document.createElement("div");
    line.className = "cfg-row";
    line.innerHTML = more?.choices
      ? `<label class="cfg-label" for="cfgLook_${key}">${label}<span class="cfg-label-hint">${more.hint || ""}</span></label><select class="cfg-select" id="cfgLook_${key}" data-look="${key}">` +
        more.choices.map(([v, t]) => `<option value="${v}">${t}</option>`).join("") + "</select>"
      : min === null
      ? `<label class="cfg-label" for="cfgLook_${key}">${label}</label><label class="cfg-toggle"><input type="checkbox" id="cfgLook_${key}" data-look="${key}">` +
        '<span class="cfg-toggle-track"><span class="cfg-toggle-thumb"></span></span></label>'
      : `<label class="cfg-label" for="cfgLook_${key}">${label}</label><div class="cfg-slider-group">` +
        `<input type="range" class="cfg-slider" id="cfgLook_${key}" data-look="${key}" min="${min}" max="${max}" step="${step}">` +
        `<input type="number" class="cfg-num" data-look="${key}" min="${min}" max="${max}" step="${step}"></div>`;
    const inputs = [...line.querySelectorAll("[data-look]")];
    const set = (v, save) => {
      if (more?.choices) _settings[key] = String(v);
      else if (min === null) _settings[key] = !!v;
      else {
        const n = Math.max(min, Math.min(max, Number.isFinite(Number(v)) ? Number(v) : _settings[key]));
        if (more?.size) _setSize(key, n, save); else _settings[key] = n;
      }
      _fillLookRows(line);
      _applySettings();
      if (save) void _saveSettings();
    };
    inputs.forEach((el) => {
      if (el.type === "checkbox") el.addEventListener("change", () => set(el.checked, true));
      else {
        if (el.type === "range") el.addEventListener("input", () => set(el.value, false));
        el.addEventListener("change", () => set(el.value, true));
      }
    });
    (more?.music ? music : visual).appendChild(line);
  });
  wrap.prepend(visual);
  document.getElementById("cfgWinWidth")?.closest("section")?.before(music);
  _fillLookRows(document);
}
function _fillLookRows(scope) {
  scope.querySelectorAll("[data-look]").forEach((el) => {
    const v = _settings[el.dataset.look];
    if (el.type === "checkbox") el.checked = v === true; else el.value = v;
  });
}

function _ensureVisualCfgControls() {
  const overlay = document.getElementById("cfgOverlay");
  if (!overlay || overlay.dataset.look) return;                 // already there
  const titles = overlay.querySelectorAll(".cfg-section-title");
  let visualSec = null;
  for (const t of titles) {
    if (t.textContent && t.textContent.trim().toLowerCase() === "visual") {
      visualSec = t.parentElement;
      break;
    }
  }
  if (!visualSec) return;
  overlay.dataset.look = "1";
  const wrap = document.createElement("div");
  wrap.innerHTML =
    '<div class="cfg-row"><label class="cfg-label" for="cfgBlurSlider">Blur Strength</label>' +
      '<div class="cfg-slider-group"><input type="range" class="cfg-slider" id="cfgBlurSlider" min="0" max="100" step="0.5">' +
      '<input type="number" class="cfg-num" id="cfgBlurNum" min="0" max="100" step="0.5"></div></div>' +
    '<div class="cfg-row"><label class="cfg-label" for="cfgBrightSlider">Background Brightness</label>' +
      '<div class="cfg-slider-group"><input type="range" class="cfg-slider" id="cfgBrightSlider" min="0" max="100" step="0.5">' +
      '<input type="number" class="cfg-num" id="cfgBrightNum" min="0" max="100" step="0.5"></div></div>' +
    '<div class="cfg-row"><label class="cfg-label" for="cfgLogoSizeSlider">Logo Size</label>' +
      '<div class="cfg-slider-group"><input type="range" class="cfg-slider" id="cfgLogoSizeSlider" data-look="logoSize" min="0" max="100" step="1">' +
      '<input type="number" class="cfg-num" id="cfgLogoSizeNum" data-look="logoSize" min="0" max="100" step="1"></div></div>' +
    '<div class="cfg-row"><label class="cfg-label" for="cfgLogoOpacitySlider">Logo Opacity</label>' +
      '<div class="cfg-slider-group"><input type="range" class="cfg-slider" id="cfgLogoOpacitySlider" min="0" max="100" step="1">' +
      '<input type="number" class="cfg-num" id="cfgLogoOpacityNum" min="0" max="100" step="1"></div></div>' +
    '<div class="cfg-row"><label class="cfg-label" for="cfgDanScaleSlider">Dan Display Scale</label>' +
      '<div class="cfg-slider-group"><input type="range" class="cfg-slider" id="cfgDanScaleSlider" data-look="danScale" min="0" max="100" step="1">' +
      '<input type="number" class="cfg-num" id="cfgDanScaleNum" data-look="danScale" min="0" max="100" step="1"></div></div>' +
    (_CURRENT_SKIN === "5"
      ? '<div class="cfg-row"><label class="cfg-label" for="cfgBorderBrightSlider">Border Brightness</label>' +
          '<div class="cfg-slider-group"><input type="range" class="cfg-slider" id="cfgBorderBrightSlider" min="0" max="100" step="1">' +
          '<input type="number" class="cfg-num" id="cfgBorderBrightNum" min="0" max="100" step="1"></div></div>' +
        '<div class="cfg-row"><label class="cfg-label" for="cfgBorderThickSlider">Border Thickness (px)</label>' +
          '<div class="cfg-slider-group"><input type="range" class="cfg-slider" id="cfgBorderThickSlider" min="0" max="20" step="1">' +
          '<input type="number" class="cfg-num" id="cfgBorderThickNum" min="0" max="20" step="1"></div></div>'
      : '') +
    (_CURRENT_SKIN === "13"
      ? '<div class="cfg-row"><label class="cfg-label" for="cfgPulseBeatChk">Beat Pulse</label>' +
          '<label class="cfg-toggle"><input type="checkbox" id="cfgPulseBeatChk">' +
          '<span class="cfg-toggle-track"><span class="cfg-toggle-thumb"></span></span></label></div>' +
        '<div class="cfg-row"><label class="cfg-label" for="cfgPulseBarsChk">Audio Visualizer</label>' +
          '<label class="cfg-toggle"><input type="checkbox" id="cfgPulseBarsChk">' +
          '<span class="cfg-toggle-track"><span class="cfg-toggle-thumb"></span></span></label></div>' +
        '<div class="cfg-row"><label class="cfg-label" for="cfgPulseBgChk">Background Pulse</label>' +
          '<label class="cfg-toggle"><input type="checkbox" id="cfgPulseBgChk">' +
          '<span class="cfg-toggle-track"><span class="cfg-toggle-thumb"></span></span></label></div>' +
        '<div class="cfg-row"><label class="cfg-label" for="cfgPulseBgPowerSlider">Background Pulse Intensity</label>' +
          '<div class="cfg-slider-group"><input type="range" class="cfg-slider" id="cfgPulseBgPowerSlider" min="0" max="100" step="5">' +
          '<input type="number" class="cfg-num" id="cfgPulseBgPowerNum" min="0" max="100" step="5"></div></div>' +
        '<div class="cfg-row"><label class="cfg-label" for="cfgDropFxChk">Drop Effect</label>' +
          '<label class="cfg-toggle"><input type="checkbox" id="cfgDropFxChk">' +
          '<span class="cfg-toggle-track"><span class="cfg-toggle-thumb"></span></span></label></div>' +
        '<div class="cfg-row"><label class="cfg-label" for="cfgPulseOffsetSlider">Sync Offset (ms)</label>' +
          '<div class="cfg-slider-group"><input type="range" class="cfg-slider" id="cfgPulseOffsetSlider" min="-250" max="250" step="5">' +
          '<input type="number" class="cfg-num" id="cfgPulseOffsetNum" min="-250" max="250" step="5"></div></div>'
      : '') +
    (_CURRENT_SKIN === "14"
      ? '<div class="cfg-row"><label class="cfg-label" for="cfgGraphChk">Density Graph</label>' +
          '<label class="cfg-toggle"><input type="checkbox" id="cfgGraphChk">' +
          '<span class="cfg-toggle-track"><span class="cfg-toggle-thumb"></span></span></label></div>' +
        `<div class="cfg-row"><label class="cfg-label" for="cfgLivePerfSelect">Live Performance<span class="cfg-label-hint">Your accuracy, added to one of these dans</span></label>` +
          `<select class="cfg-select" id="cfgLivePerfSelect">${window.LookOptions ? LookOptions.find("livePerf")[7].choices.map(([v, t]) => `<option value="${v}">${t}</option>`).join("") : ""}</select></div>` +
        '<div class="cfg-row"><label class="cfg-label" for="cfgPulseBeatChk">Beat Pulse</label>' +
          '<label class="cfg-toggle"><input type="checkbox" id="cfgPulseBeatChk">' +
          '<span class="cfg-toggle-track"><span class="cfg-toggle-thumb"></span></span></label></div>' +
        '<div class="cfg-row"><label class="cfg-label" for="cfgPulseBgChk">Background Pulse</label>' +
          '<label class="cfg-toggle"><input type="checkbox" id="cfgPulseBgChk">' +
          '<span class="cfg-toggle-track"><span class="cfg-toggle-thumb"></span></span></label></div>' +
        '<div class="cfg-row"><label class="cfg-label" for="cfgPulseBgPowerSlider">Background Pulse Intensity</label>' +
          '<div class="cfg-slider-group"><input type="range" class="cfg-slider" id="cfgPulseBgPowerSlider" min="0" max="100" step="5">' +
          '<input type="number" class="cfg-num" id="cfgPulseBgPowerNum" min="0" max="100" step="5"></div></div>' +
        '<div class="cfg-row"><label class="cfg-label" for="cfgDropFxChk">Drop Effect</label>' +
          '<label class="cfg-toggle"><input type="checkbox" id="cfgDropFxChk">' +
          '<span class="cfg-toggle-track"><span class="cfg-toggle-thumb"></span></span></label></div>' +
        '<div class="cfg-row"><label class="cfg-label" for="cfgPulseOffsetSlider">Sync Offset (ms)</label>' +
          '<div class="cfg-slider-group"><input type="range" class="cfg-slider" id="cfgPulseOffsetSlider" min="-250" max="250" step="5">' +
          '<input type="number" class="cfg-num" id="cfgPulseOffsetNum" min="-250" max="250" step="5"></div></div>'
      : '') +
    '<div class="cfg-row"><label class="cfg-label" for="cfgResultFxChk">Results Screen</label>' +
          '<label class="cfg-toggle"><input type="checkbox" id="cfgResultFxChk">' +
          '<span class="cfg-toggle-track"><span class="cfg-toggle-thumb"></span></span></label></div>' +
    '<div class="cfg-row"><label class="cfg-label" for="cfgResultPerfChk">Estimated Performance</label>' +
          '<label class="cfg-toggle"><input type="checkbox" id="cfgResultPerfChk">' +
          '<span class="cfg-toggle-track"><span class="cfg-toggle-thumb"></span></span></label></div>' +
    '<div class="cfg-row"><label class="cfg-label" for="cfgShowWhenSelect">Show the Overlay' +
      '<span class="cfg-label-hint">OBS and tosu have their own, in the setup page</span></label>' +
      '<select class="cfg-select" id="cfgShowWhenSelect">' +
        '<option value="always">Always</option>' +
        '<option value="select">Song select and playing</option>' +
        '<option value="play">Only while playing</option>' +
      '</select></div>' +
    '<div class="cfg-row"><label class="cfg-label" for="cfgReduceMotionChk">Reduce Motion' +
      '<span class="cfg-label-hint">Results and courses appear without animating</span></label>' +
      '<label class="cfg-toggle"><input type="checkbox" id="cfgReduceMotionChk">' +
      '<span class="cfg-toggle-track"><span class="cfg-toggle-thumb"></span></span></label></div>';
  _keepUsefulRows(wrap);
  while (wrap.firstChild) visualSec.appendChild(wrap.firstChild);
  // Skins 13 and 14: their music switches get their own section, right after Visual
  const beatRow = document.getElementById("cfgPulseBeatChk")?.closest(".cfg-row");
  const barsRow = document.getElementById("cfgPulseBarsChk")?.closest(".cfg-row");
  const bgRow = document.getElementById("cfgPulseBgChk")?.closest(".cfg-row");
  const offsetRow = document.getElementById("cfgPulseOffsetSlider")?.closest(".cfg-row");
  if (beatRow) {
    const musicSec = document.createElement("section");
    musicSec.innerHTML = '<p class="cfg-section-title">Music</p>';
    musicSec.appendChild(beatRow);
    if (barsRow) musicSec.appendChild(barsRow);
    if (bgRow) musicSec.appendChild(bgRow);
    const powerRow = document.getElementById("cfgPulseBgPowerSlider")?.closest(".cfg-row");
    if (powerRow) musicSec.appendChild(powerRow);
    const dropRow = document.getElementById("cfgDropFxChk")?.closest(".cfg-row");
    if (dropRow) musicSec.appendChild(dropRow);
    if (offsetRow) musicSec.appendChild(offsetRow);
    visualSec.after(musicSec);
  }
  // Sync Offset: + shows the visualizer later, - earlier (fine tuning for
  // the audio device's own delay); applies and saves at once
  const offSlider = document.getElementById("cfgPulseOffsetSlider");
  const offNum = document.getElementById("cfgPulseOffsetNum");
  if (offSlider && offNum) {
    const setOff = (v) => {
      const n = Math.max(-250, Math.min(250, Math.round(Number(v) || 0)));
      _settings.pulseOffset = n;
      offSlider.value = n;
      offNum.value = n;
      _applySettings();
    };
    setOff(_settings.pulseOffset);
    offSlider.addEventListener("input", () => setOff(offSlider.value));
    offSlider.addEventListener("change", () => { setOff(offSlider.value); void _saveSettings(); });
    offNum.addEventListener("change", () => { setOff(offNum.value); void _saveSettings(); });
  }
  const powSlider = document.getElementById("cfgPulseBgPowerSlider");
  const powNum = document.getElementById("cfgPulseBgPowerNum");
  if (powSlider && powNum) {
    const setPow = (v) => {
      const n = Math.max(0, Math.min(100, Math.round(Number(v) || 0)));
      _settings.pulseBgPower = n;
      powSlider.value = n;
      powNum.value = n;
      _applySettings();
    };
    setPow(_settings.pulseBgPower ?? 50);
    powSlider.addEventListener("input", () => setPow(powSlider.value));
    powSlider.addEventListener("change", () => { setPow(powSlider.value); void _saveSettings(); });
    powNum.addEventListener("change", () => { setPow(powNum.value); void _saveSettings(); });
  }
  const showSel = document.getElementById("cfgShowWhenSelect");
  if (showSel) {
    showSel.value = _settings.showWhen || "always";
    showSel.addEventListener("change", () => {
      _settings.showWhen = showSel.value;
      _applySettings();
      void _saveSettings();
    });
  }
  const liveSel = document.getElementById("cfgLivePerfSelect");
  if (liveSel) liveSel.addEventListener("change", () => {
    _settings.livePerf = liveSel.value;
    _applySettings();
    void _saveSettings();
  });
  const motionChk = document.getElementById("cfgReduceMotionChk");
  if (motionChk) {
    motionChk.checked = _settings.reduceMotion === true;
    motionChk.addEventListener("change", () => {
      _settings.reduceMotion = motionChk.checked;
      _applySettings();
      void _saveSettings();
    });
  }
  // Skin 13 switches apply and save at once
  [["cfgPulseBeatChk", "pulseBeat"], ["cfgPulseBarsChk", "pulseBars"], ["cfgPulseBgChk", "pulseBg"], ["cfgDropFxChk", "dropFx"], ["cfgGraphChk", "showGraph"], ["cfgResultFxChk", "resultFx"], ["cfgResultPerfChk", "resultPerf"]].forEach(([id, key]) => {
    const chk = document.getElementById(id);
    if (!chk) return;
    chk.checked = _settings[key] !== false;
    chk.addEventListener("change", () => {
      _settings[key] = chk.checked;
      _applySettings();
      if (key === "resultFx") _perfNeedsResults();
      void _saveSettings();
    });
  });
}

// "Estimated performance" is a part of the results screen: without it, it waits
function _perfNeedsResults() {
  const chk = document.getElementById("cfgResultPerfChk");
  if (!chk) return;
  chk.checked = _settings.resultPerf !== false;
  chk.disabled = _settings.resultFx === false;
  chk.closest(".cfg-row").style.opacity = chk.disabled ? "0.4" : "";
}

// The dan scale, under the engine that gives it: applies and saves at once
function _ladderRow(engineSel) {
  if (!engineSel || !window.LookOptions) return;
  let sel = document.getElementById("cfgLadderSelect");
  if (!sel) {
    const row = document.createElement("div");
    row.className = "cfg-row";
    row.innerHTML = '<label class="cfg-label" for="cfgLadderSelect">Dan Scale<span class="cfg-label-hint"></span></label>' +
      '<div class="cfg-ladder"><img alt=""><select class="cfg-select" id="cfgLadderSelect"></select></div>';
    engineSel.closest(".cfg-row").after(row);
    sel = row.querySelector("select");
    sel.addEventListener("change", () => { _chooseLadder(sel.value); _ladderRow(engineSel); });
    engineSel.addEventListener("change", () => _ladderRow(engineSel));
  }
  const list = LookOptions.ladders(engineSel.value), row = sel.closest(".cfg-row"), img = row.querySelector("img");
  sel.innerHTML = list.map((l) => `<option value="${l[0]}">${l[1]}</option>`).join("");
  sel.value = list.some((l) => l[0] === _settings.danLadder) ? _settings.danLadder : "reform";
  const now = list.find((l) => l[0] === sel.value);
  row.querySelector(".cfg-label-hint").textContent = now[3];
  img.hidden = !now[2];
  if (now[2]) img.src = (_CURRENT_SKIN === "1" ? "." : "..") + now[2];
}

// How the DP is written, under the dan scale, in the skins that show it
function _dpRow(engineSel) {
  const option = window.LookOptions?.find("dpScale");
  if (!engineSel || !option || !LookOptions.where("dpScale", _CURRENT_SKIN)) return;
  let sel = document.getElementById("cfgDpScaleSelect");
  if (!sel) {
    const row = document.createElement("div");
    row.className = "cfg-row";
    row.innerHTML = `<label class="cfg-label" for="cfgDpScaleSelect">DP Scale<span class="cfg-label-hint">${option[7].hint}</span></label>` +
      '<select class="cfg-select" id="cfgDpScaleSelect">' + option[7].choices.map(([v, t]) => `<option value="${v}">${t}</option>`).join("") + "</select>";
    (document.getElementById("cfgLadderSelect") || engineSel).closest(".cfg-row").after(row);
    sel = row.querySelector("select");
    sel.addEventListener("change", () => {
      _settings.dpScale = sel.value;
      if (_lastAnalysisPayload) _renderAnalysisPayload(_lastAnalysisPayload);
      void _saveSettings();
    });
  }
  sel.value = _settings.dpScale;
}

function _renderCfgPanel() {
  _ensureVisualCfgControls();
  _ensureUpdateCfgSection();
  void _refreshUpdateState();
  void _renderRunModeSection();
  const blurSlider = document.getElementById("cfgBlurSlider");
  const blurNum = document.getElementById("cfgBlurNum");
  const darkSlider = document.getElementById("cfgBrightSlider");
  const darkNum = document.getElementById("cfgBrightNum");
  if (blurSlider) blurSlider.value = _settings.blur;
  if (blurNum) blurNum.value = _settings.blur.toFixed(2);
  if (darkSlider) darkSlider.value = _settings.brightness;
  if (darkNum) darkNum.value = _settings.brightness.toFixed(2);
  const logoSizeSlider = document.getElementById("cfgLogoSizeSlider");
  const logoSizeNum = document.getElementById("cfgLogoSizeNum");
  const logoOpacitySlider = document.getElementById("cfgLogoOpacitySlider");
  const logoOpacityNum = document.getElementById("cfgLogoOpacityNum");
  if (logoSizeSlider) logoSizeSlider.value = _settings.logoSize;
  if (logoSizeNum) logoSizeNum.value = _settings.logoSize;
  if (logoOpacitySlider) logoOpacitySlider.value = _settings.logoOpacity;
  if (logoOpacityNum) logoOpacityNum.value = _settings.logoOpacity;
  const danScaleSlider = document.getElementById("cfgDanScaleSlider");
  const danScaleNum = document.getElementById("cfgDanScaleNum");
  if (danScaleSlider) danScaleSlider.value = _settings.danScale;
  if (danScaleNum) danScaleNum.value = _settings.danScale;

  const bcastBrightSlider = document.getElementById("cfgBorderBrightSlider");
  const bcastBrightNum = document.getElementById("cfgBorderBrightNum");
  if (bcastBrightSlider) bcastBrightSlider.value = _settings.broadcastBorderBright ?? 75;
  if (bcastBrightNum) bcastBrightNum.value = _settings.broadcastBorderBright ?? 75;

  const bcastThickSlider = document.getElementById("cfgBorderThickSlider");
  const bcastThickNum = document.getElementById("cfgBorderThickNum");
  if (bcastThickSlider) bcastThickSlider.value = _settings.broadcastBorderThick ?? 1;
  if (bcastThickNum) bcastThickNum.value = _settings.broadcastBorderThick ?? 1;

  const pulseBeatChk = document.getElementById("cfgPulseBeatChk");
  if (pulseBeatChk) pulseBeatChk.checked = _settings.pulseBeat !== false;
  const pulseBarsChk = document.getElementById("cfgPulseBarsChk");
  if (pulseBarsChk) pulseBarsChk.checked = _settings.pulseBars !== false;
  const pulseBgChk = document.getElementById("cfgPulseBgChk");
  if (pulseBgChk) pulseBgChk.checked = _settings.pulseBg !== false;
  const dropFxChk = document.getElementById("cfgDropFxChk");
  if (dropFxChk) dropFxChk.checked = _settings.dropFx !== false;
  const powSlider = document.getElementById("cfgPulseBgPowerSlider");
  if (powSlider) powSlider.value = _settings.pulseBgPower ?? 50;
  const powNum = document.getElementById("cfgPulseBgPowerNum");
  if (powNum) powNum.value = _settings.pulseBgPower ?? 50;
  const graphChk = document.getElementById("cfgGraphChk");
  if (graphChk) graphChk.checked = _settings.showGraph !== false;
  const resultFxChk = document.getElementById("cfgResultFxChk");
  if (resultFxChk) resultFxChk.checked = _settings.resultFx !== false;
  _perfNeedsResults();
  const livePerfSel = document.getElementById("cfgLivePerfSelect");
  if (livePerfSel) livePerfSel.value = _settings.livePerf;
  _fillLookRows(document);
  _addLinkRow(document);
  const pulseOffSlider = document.getElementById("cfgPulseOffsetSlider");
  if (pulseOffSlider) pulseOffSlider.value = Number(_settings.pulseOffset) || 0;
  const pulseOffNum = document.getElementById("cfgPulseOffsetNum");
  if (pulseOffNum) pulseOffNum.value = Number(_settings.pulseOffset) || 0;
  const engineSel = document.getElementById("cfgEngineSelect");
  if (engineSel) engineSel.value = _settings.engine || "isor";
  _ladderRow(engineSel);
  _dpRow(engineSel);
  const metricSel = document.getElementById("cfgMetricSelect");
  if (metricSel) metricSel.value = _settings.displayMetric || "both";
  if (metricSel && !metricSel.value) metricSel.value = "msd";        // skin 15 has no "both"
  const skinSel = document.getElementById("cfgSkinSelect");
  if (skinSel) {
    const allSkins = [
      { v: "1", t: "Modern" }, { v: "2", t: "Classic" }, { v: "3", t: "Graph" },
      { v: "4", t: "Vertical Monolith" }, { v: "5", t: "Broadcast Bar" },
      { v: "6", t: "Dark Vignette" }, { v: "7", t: "Sunny Rebirth" },
      { v: "8", t: "Hero-Dan Lazer" }, { v: "9", t: "Josh type shit" },
      { v: "10", t: "Dynamic Orbital Island" }, { v: "11", t: "Chrono-Tachometer Blade" },
      { v: "12", t: "Swiss Brutalist Ticker" }, { v: "13", t: "Pulse" }, { v: "14", t: "Course" },
      { v: "15", t: "Josh type shit v2" }
    ];
    allSkins.forEach(s => {
      if (!skinSel.querySelector(`option[value="${s.v}"]`)) {
        const opt = document.createElement("option");
        opt.value = s.v;
        opt.textContent = s.t;
        skinSel.appendChild(opt);
      }
    });
    skinSel.value = _settings.skin;
  }

  const ui6SettingsWrap = document.getElementById("cfgUi6Settings");
  if (ui6SettingsWrap) {
    ui6SettingsWrap.style.display = _settings.skin === "6" ? "block" : "none";
  }
  const ui6NoVignetteChk = document.getElementById("cfgUi6NoVignetteChk");
  if (ui6NoVignetteChk) ui6NoVignetteChk.checked = _settings.ui6_no_vignette;
  const ui6SimpleModeChk = document.getElementById("cfgUi6SimpleModeChk");
  if (ui6SimpleModeChk) ui6SimpleModeChk.checked = _settings.ui6_simple_mode;
  const ui6OutlinesChk = document.getElementById("cfgUi6OutlinesChk");
  if (ui6OutlinesChk) ui6OutlinesChk.checked = _settings.ui6_outlines;

  // Window size inputs — populate with current dimensions from Python
  _populateWindowSizeInputs();
  _renderKeybindRows();
}

async function _populateWindowSizeInputs() {
  const wEl = document.getElementById("cfgWinWidth");
  const hEl = document.getElementById("cfgWinHeight");
  if (!wEl || !hEl) return;
  // The size the window has now (before it grew for this panel).  The saved one was
  // shown first: after dragging the border, Save put the window back to the old size.
  const savedW = _cfgPrevWidth || _settings.windowWidth;
  const savedH = _cfgPrevHeight || _settings.windowHeight;

  if (savedW) {
    wEl.value = savedW;
  } else if (_cfgPrevWidth) {
    wEl.value = _cfgPrevWidth;
  } else {
    if (_CURRENT_SKIN === "4") wEl.value = 284;
    else if (_CURRENT_SKIN === "5") wEl.value = 589;
    else if (_CURRENT_SKIN === "6") wEl.value = 645;
    else if (_CURRENT_SKIN === "9") wEl.value = _layoutMode === "complete" ? 540 : (_layoutMode === "simplified" ? 425 : 339);
    else if (_CURRENT_SKIN === "10") {
      wEl.value = 677;
    }
    else if (_CURRENT_SKIN === "11") wEl.value = 800;
    else if (_CURRENT_SKIN === "12") {
      wEl.value = 646;
    }
    else if (_CURRENT_SKIN === "13") {
      wEl.value = 540;
    }
    else if (_CURRENT_SKIN === "14") {
      wEl.value = 572;
    }
    else if (_CURRENT_SKIN === "15") {
      wEl.value = 640;
    }
    else wEl.value = 700;
  }

  if (savedH) {
    hEl.value = savedH;
  } else if (_cfgPrevHeight) {
    hEl.value = _cfgPrevHeight;
  } else {
    if (_CURRENT_SKIN === "4") {
      const isExp = document.getElementById("danPanel")?.classList.contains("is-expanded");
      hEl.value = isExp ? 466 : 335;
    } else if (_CURRENT_SKIN === "5") {
      const isExp = document.getElementById("danPanel")?.classList.contains("is-expanded");
      hEl.value = isExp ? 272 : 170;
    } else if (_CURRENT_SKIN === "6") {
      const isExp = document.getElementById("danPanel")?.classList.contains("is-expanded");
      hEl.value = isExp ? 297 : 211;
    } else if (_CURRENT_SKIN === "9") {
      hEl.value = _layoutMode === "complete" ? 185 : (_layoutMode === "simplified" ? 168 : 132);
    } else if (_CURRENT_SKIN === "10") {
      const isExp = document.getElementById("hud-10")?.classList.contains("expanded");
      hEl.value = isExp ? 291 : 161;
    } else if (_CURRENT_SKIN === "11") {
      const isExp = document.getElementById("hud-11")?.classList.contains("expanded");
      hEl.value = isExp ? 252 : 236;
    } else if (_CURRENT_SKIN === "12") {
      const isExp = document.getElementById("hud-12")?.classList.contains("expanded");
      hEl.value = isExp ? 202 : 171;
    } else if (_CURRENT_SKIN === "13") {
      const isExp = document.getElementById("hud-13")?.classList.contains("expanded");
      hEl.value = isExp ? 340 : 176;
    } else if (_CURRENT_SKIN === "14") {
      hEl.value = _courseLayoutKey() === "expanded" ? 320 : 188;
    } else if (_CURRENT_SKIN === "15") {
      hEl.value = 360;
    } else {
      hEl.value = 320;
    }
  }
}

function _setKeybindButtonIdle(action, badge, btn) {
  if (!btn) return;
  btn.classList.remove("listening");
  btn.textContent = "Edit";
  btn.onclick = () => _startKeybindCapture(action, badge, btn);
}

function _renderKeybindRows() {
  const container = document.getElementById("cfgKeybinds");
  if (!container) return;
  container.innerHTML = "";
  for (const [action, label] of Object.entries(_KEYBIND_LABELS)) {
    const kb = _settings.keybinds[action];
    const row = document.createElement("div");
    row.className = "cfg-keybind-row";
    row.dataset.action = action;

    const lbl = document.createElement("span");
    lbl.className = "cfg-keybind-label";
    lbl.textContent = label;

    const badge = document.createElement("span");
    badge.className = "cfg-key-badge";
    badge.textContent = _formatKeybind(kb);

    const btn = document.createElement("button");
    btn.className = "cfg-edit-btn";
    btn.type = "button";
    _setKeybindButtonIdle(action, badge, btn);

    row.append(lbl, badge, btn);
    container.appendChild(row);
  }
}

function _startKeybindCapture(action, badge, btn) {
  _cancelKeybindCapture();
  _cfgPendingAction = action;
  _cfgCaptureBadge = badge;
  _cfgCaptureBtn = btn;
  badge.classList.add("listening");
  badge.textContent = "Press...";
  btn.classList.add("listening");
  btn.textContent = "Cancel";
  btn.onclick = () => _cancelKeybindCapture();
}

function _cancelKeybindCapture() {
  if (!_cfgPendingAction) return;
  if (_cfgCaptureBadge) {
    _cfgCaptureBadge.classList.remove("listening");
    _cfgCaptureBadge.textContent = _formatKeybind(_settings.keybinds[_cfgPendingAction]);
  }
  if (_cfgCaptureBtn) {
    _setKeybindButtonIdle(_cfgPendingAction, _cfgCaptureBadge, _cfgCaptureBtn);
  }
  _cfgPendingAction = null;
  _cfgCaptureBadge = null;
  _cfgCaptureBtn = null;
}

// Capture-phase listener: intercepts keypresses while a keybind is being recorded
document.addEventListener("keydown", (e) => {
  if (!_cfgPendingAction) return;
  if (["Control", "Alt", "Shift", "Meta"].includes(e.key)) return;
  if (e.key === "Escape") { _cancelKeybindCapture(); return; }

  e.preventDefault();
  e.stopPropagation();

  // Enforce max 2 keys: Ctrl+Alt+key counts as 3 — reject it
  if (e.ctrlKey && e.altKey) {
    if (_cfgCaptureBadge) {
      _cfgCaptureBadge.textContent = "Max 2 keys";
      _cfgCaptureBadge.style.color = "#ff6060";
      setTimeout(() => {
        if (_cfgCaptureBadge) {
          _cfgCaptureBadge.textContent = "Press...";
          _cfgCaptureBadge.style.color = "";
        }
      }, 900);
    }
    return;
  }

  const newKb = { key: e.key, ctrl: e.ctrlKey, alt: e.altKey };
  _settings.keybinds[_cfgPendingAction] = newKb;

  if (_cfgCaptureBadge) {
    _cfgCaptureBadge.classList.remove("listening");
    _cfgCaptureBadge.textContent = _formatKeybind(newKb);
  }
  if (_cfgCaptureBtn) {
    _setKeybindButtonIdle(_cfgPendingAction, _cfgCaptureBadge, _cfgCaptureBtn);
  }
  _cfgPendingAction = null;
  _cfgCaptureBadge = null;
  _cfgCaptureBtn = null;
}, true); // capture phase so it fires before normal handlers

function _cfgSliderClamp(v) {
  const n = parseFloat(v);
  return Number.isFinite(n) ? Math.min(100, Math.max(0, Math.round(n * 100) / 100)) : 0;
}

function _initCfgListeners() {
  _ensureVisualCfgControls();
  _ensureUpdateCfgSection();
  // Right-click anywhere → open settings
  document.addEventListener("contextmenu", (e) => {
    e.preventDefault();
    _openSettings();
  });

  // Close / Cancel / Save
  document.getElementById("cfgClose")?.addEventListener("click", _closeSettings);
  document.getElementById("cfgCancel")?.addEventListener("click", async () => {
    await _loadSettings();   // revert any unsaved slider changes
    _applySettings();
    _closeSettings();
  });
  document.getElementById("cfgSave")?.addEventListener("click", async () => {
    const skinChanged = _settings.skin !== _CURRENT_SKIN;
    const prevEngine = _settings.engine;
    const engineSel = document.getElementById("cfgEngineSelect");
    if (engineSel) _settings.engine = engineSel.value;
    const engineChanged = _settings.engine !== prevEngine;

    // Read window size directly from DOM (change event may not have fired yet)
    const winW = document.getElementById("cfgWinWidth");
    const winH = document.getElementById("cfgWinHeight");
    const parsedW = winW ? parseInt(winW.value) : null;
    const parsedH = winH ? parseInt(winH.value) : null;

    // Check if user changed the dimension inputs from what was originally open
    const isCustomSize = (parsedW && parsedH && (parsedW !== _cfgPrevWidth || parsedH !== _cfgPrevHeight));
    if (skinChanged) {
      _settings.windowWidth = null;
      _settings.windowHeight = null;
    } else if (isCustomSize || (_settings.windowWidth && parsedW && parsedH)) {     // one was saved: the one it has now
      _settings.windowWidth = parsedW;
      _settings.windowHeight = parsedH;
    }

    await _saveSettings();

    // Close settings dialog
    const overlay = document.getElementById("cfgOverlay");
    if (overlay) {
      overlay.classList.remove("is-open");
      overlay.setAttribute("aria-hidden", "true");
    }
    _cancelKeybindCapture();

    if (!skinChanged && isCustomSize) {
      if (window.pywebview?.api?.set_window_size) {
        _sizeWindow(parsedW, parsedH);
      }
    } else if (!skinChanged && _cfgExpandedForModal && _cfgPrevWidth && _cfgPrevHeight) {
      if (window.pywebview?.api?.set_window_size) {
        _sizeWindow(_cfgPrevWidth, _cfgPrevHeight);
      }
    }

    _cfgExpandedForModal = false;
    _cfgPrevHeight = null;
    _cfgPrevWidth = null;

    if (skinChanged) {
      // Ask Python to navigate the webview to the correct skin HTML and resize window.
      localStorage.setItem("danOverlay_skipIntro", "1");
      showToast("Switching skin\u2026", 1000);
      setTimeout(() => {
        if (window.pywebview?.api?.switch_skin) {
          window.pywebview.api.switch_skin(_settings.skin);
        } else {
          // Fallback for dev mode (no Python)
          const base = window.location.href
            .replace(/\/ui-\d+\/index\.html([?#].*)?$/, '')
            .replace(/\/index\.html([?#].*)?$/, '');
          const newUrl = _settings.skin !== "1"
            ? base + "/ui-" + _settings.skin + "/index.html"
            : base + "/index.html";
          window.location.href = newUrl;
        }
      }, 200);
    } else if (engineChanged) {
      _applyLadder();
      showToast(_settings.engine === "isor" ? "Engine: ISOR" : "Engine: Legacy", 1800);
    } else {
      showToast("Settings saved", 2000);
    }
  });

  // Click on backdrop → close
  document.getElementById("cfgOverlay")?.addEventListener("click", (e) => {
    if (e.target === e.currentTarget) _closeSettings();
  });

  // Escape: cancel capture first, then close panel
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !_cfgIsOpen()) return;
    if (_cfgPendingAction) { _cancelKeybindCapture(); return; }
    _closeSettings();
  });

  // Blur slider ↔ number input (live preview)
  const blurSlider = document.getElementById("cfgBlurSlider");
  const blurNum = document.getElementById("cfgBlurNum");
  if (blurSlider && blurNum) {
    blurSlider.addEventListener("input", () => {
      const v = _cfgSliderClamp(blurSlider.value);
      blurNum.value = v.toFixed(2);
      _settings.blur = v;
      _applySettings();
    });
    blurNum.addEventListener("change", () => {
      const v = _cfgSliderClamp(blurNum.value);
      blurNum.value = v.toFixed(2);
      blurSlider.value = v;
      _settings.blur = v;
      _applySettings();
    });
    blurNum.addEventListener("focus", () => blurNum.select());
  }

  // Brightness slider ↔ number input (live preview)
  const darkSlider = document.getElementById("cfgBrightSlider");
  const darkNum = document.getElementById("cfgBrightNum");
  if (darkSlider && darkNum) {
    darkSlider.addEventListener("input", () => {
      const v = _cfgSliderClamp(darkSlider.value);
      darkNum.value = v.toFixed(2);
      _settings.brightness = v;
      _applySettings();
    });
    darkNum.addEventListener("change", () => {
      const v = _cfgSliderClamp(darkNum.value);
      darkNum.value = v.toFixed(2);
      darkSlider.value = v;
      _settings.brightness = v;
      _applySettings();
    });
    darkNum.addEventListener("focus", () => darkNum.select());
  }

  // Logo Size slider ↔ number input (live preview)
  const logoSizeSlider = document.getElementById("cfgLogoSizeSlider");
  const logoSizeNum = document.getElementById("cfgLogoSizeNum");
  if (logoSizeSlider && logoSizeNum) {
    logoSizeSlider.addEventListener("input", () => {
      const v = Math.max(0, Math.min(100, Math.round(Number(logoSizeSlider.value))));
      _setSize("logoSize", v, false);
      _applySettings();
    });
    logoSizeSlider.addEventListener("change", () => { _sizesFrom = null; });
    logoSizeNum.addEventListener("change", () => {
      const v = Math.max(0, Math.min(100, Math.round(Number(logoSizeNum.value))));
      _setSize("logoSize", v, true);
      _applySettings();
    });
    logoSizeNum.addEventListener("focus", () => logoSizeNum.select());
  }

  // Broadcast Border Brightness slider
  const bcastBrightSlider = document.getElementById("cfgBorderBrightSlider");
  const bcastBrightNum = document.getElementById("cfgBorderBrightNum");
  if (bcastBrightSlider && bcastBrightNum) {
    bcastBrightSlider.addEventListener("input", () => {
      const v = Math.max(0, Math.min(100, Math.round(Number(bcastBrightSlider.value))));
      bcastBrightNum.value = v;
      _settings.broadcastBorderBright = v;
      _applySettings();
    });
    bcastBrightNum.addEventListener("change", () => {
      const v = Math.max(0, Math.min(100, Math.round(Number(bcastBrightNum.value))));
      bcastBrightNum.value = v;
      bcastBrightSlider.value = v;
      _settings.broadcastBorderBright = v;
      _applySettings();
    });
    bcastBrightNum.addEventListener("focus", () => bcastBrightNum.select());
  }

  // Broadcast Border Thickness slider
  const bcastThickSlider = document.getElementById("cfgBorderThickSlider");
  const bcastThickNum = document.getElementById("cfgBorderThickNum");
  if (bcastThickSlider && bcastThickNum) {
    bcastThickSlider.addEventListener("input", () => {
      const v = Math.max(0, Math.min(20, Math.round(Number(bcastThickSlider.value))));
      bcastThickNum.value = v;
      _settings.broadcastBorderThick = v;
      _applySettings();
    });
    bcastThickNum.addEventListener("change", () => {
      const v = Math.max(0, Math.min(20, Math.round(Number(bcastThickNum.value))));
      bcastThickNum.value = v;
      bcastThickSlider.value = v;
      _settings.broadcastBorderThick = v;
      _applySettings();
    });
    bcastThickNum.addEventListener("focus", () => bcastThickNum.select());
  }

  // Logo Opacity slider ↔ number input (live preview)
  const logoOpacitySlider = document.getElementById("cfgLogoOpacitySlider");
  const logoOpacityNum = document.getElementById("cfgLogoOpacityNum");
  if (logoOpacitySlider && logoOpacityNum) {
    logoOpacitySlider.addEventListener("input", () => {
      const v = Math.max(0, Math.min(100, Math.round(Number(logoOpacitySlider.value))));
      logoOpacityNum.value = v;
      _settings.logoOpacity = v;
      _applySettings();
    });
    logoOpacityNum.addEventListener("change", () => {
      const v = Math.max(0, Math.min(100, Math.round(Number(logoOpacityNum.value))));
      logoOpacityNum.value = v;
      logoOpacitySlider.value = v;
      _settings.logoOpacity = v;
      _applySettings();
    });
    logoOpacityNum.addEventListener("focus", () => logoOpacityNum.select());
  }

  // Dan Display Scale slider ↔ number input (live preview)
  const danScaleSlider = document.getElementById("cfgDanScaleSlider");
  const danScaleNum = document.getElementById("cfgDanScaleNum");
  if (danScaleSlider && danScaleNum) {
    danScaleSlider.addEventListener("input", () => {
      const v = Math.max(0, Math.min(100, Math.round(Number(danScaleSlider.value))));
      _setSize("danScale", v, false);
      _applySettings();
    });
    danScaleSlider.addEventListener("change", () => { _sizesFrom = null; });
    danScaleNum.addEventListener("change", () => {
      const v = Math.max(0, Math.min(100, Math.round(Number(danScaleNum.value))));
      _setSize("danScale", v, true);
      _applySettings();
    });
    danScaleNum.addEventListener("focus", () => danScaleNum.select());
  }
  const skinSel = document.getElementById("cfgSkinSelect");
  if (skinSel) {
    skinSel.addEventListener("change", () => {
      _settings.skin = skinSel.value;

      // Automatically update the window size inputs in settings panel to the new skin's defaults
      let defaultW = 700;
      let defaultH = 320;
      if (_settings.skin === "4") {
        const isExp = document.getElementById("danPanel")?.classList.contains("is-expanded");
        defaultW = 284;
        defaultH = isExp ? 466 : 335;
      } else if (_settings.skin === "5") {
        const isExp = document.getElementById("danPanel")?.classList.contains("is-expanded");
        defaultW = 589;
        defaultH = isExp ? 272 : 170;
      } else if (_settings.skin === "6") {
        const isExp = document.getElementById("danPanel")?.classList.contains("is-expanded");
        defaultW = 645;
        defaultH = isExp ? 297 : 211;
      } else if (_settings.skin === "7") {
        defaultW = 800;
        defaultH = 340;
      } else if (_settings.skin === "8") {
        const overlayEl = document.getElementById("overlay");
        const isExp = overlayEl && (overlayEl.classList.contains("expanded") || overlayEl.classList.contains("is-expanded"));
        defaultW = 594;
        defaultH = isExp ? 234 : 138;
      } else if (_settings.skin === "9") {
        defaultW = _layoutMode === "complete" ? 540 : (_layoutMode === "simplified" ? 425 : 339);
        defaultH = _layoutMode === "complete" ? 185 : (_layoutMode === "simplified" ? 168 : 132);
      } else if (_settings.skin === "10") {
        defaultW = 677;
        defaultH = 291;
      } else if (_settings.skin === "11") {
        defaultW = 800;
        defaultH = 252;
      } else if (_settings.skin === "12") {
        defaultW = 646;
        defaultH = 171;
      } else if (_settings.skin === "13") {
        defaultW = 540;
        defaultH = 176;
      } else if (_settings.skin === "14") {
        defaultW = 572;
        defaultH = 188;
      } else if (_settings.skin === "15") {
        defaultW = 640;
        defaultH = 360;
      }

      const winW = document.getElementById("cfgWinWidth");
      const winH = document.getElementById("cfgWinHeight");
      if (winW) winW.value = defaultW;
      if (winH) winH.value = defaultH;

      // Clear custom dimensions so the new skin uses its native defaults/zoom on reload
      _settings.windowWidth = null;
      _settings.windowHeight = null;

      const ui6SettingsWrap = document.getElementById("cfgUi6Settings");
      if (ui6SettingsWrap) {
        ui6SettingsWrap.style.display = _settings.skin === "6" ? "block" : "none";
      }
    });
  }

  // Window size inputs — Save reads them
  const winW = document.getElementById("cfgWinWidth");
  const winH = document.getElementById("cfgWinHeight");
  [winW, winH].forEach((el, i) => el?.addEventListener("change", () => {
    el.value = Math.max(_leastSize()[i], parseInt(el.value) || [_cfgPrevWidth, _cfgPrevHeight][i] || 0);
  }));
  // Reset button — restore default window size
  const resetWinBtn = document.getElementById("cfgResetWinSize");
  if (resetWinBtn) resetWinBtn.addEventListener("click", () => {
    let defaultW = 700;
    let defaultH = 320;
    if (_CURRENT_SKIN === "4") {
      const isExp = document.getElementById("danPanel")?.classList.contains("is-expanded");
      defaultW = 284;
      defaultH = isExp ? 466 : 335;
    } else if (_CURRENT_SKIN === "5") {
      const isExp = document.getElementById("danPanel")?.classList.contains("is-expanded");
      defaultW = 589;
      defaultH = isExp ? 272 : 170;
      if (typeof window._resetP2ResizeStates === "function") {
        window._resetP2ResizeStates();
      }
    } else if (_CURRENT_SKIN === "6") {
      const isExp = document.getElementById("danPanel")?.classList.contains("is-expanded");
      defaultW = 645;
      defaultH = isExp ? 297 : 211;
    } else if (_CURRENT_SKIN === "7") {
      defaultW = 800;
      defaultH = 340;
    } else if (_CURRENT_SKIN === "8") {
      const overlayEl = document.getElementById("overlay");
      const isExp = overlayEl && (overlayEl.classList.contains("expanded") || overlayEl.classList.contains("is-expanded"));
      defaultW = 594;
      defaultH = isExp ? 234 : 138;
      document.documentElement.style.zoom = 0.94;
    } else if (_CURRENT_SKIN === "9") {
      defaultW = _layoutMode === "complete" ? 540 : (_layoutMode === "simplified" ? 425 : 339);
      defaultH = _layoutMode === "complete" ? 185 : (_layoutMode === "simplified" ? 168 : 132);
    } else if (_CURRENT_SKIN === "10") {
      defaultW = 677;
      defaultH = 291;
    } else if (_CURRENT_SKIN === "11") {
      defaultW = 800;
      defaultH = 252;
    } else if (_CURRENT_SKIN === "12") {
      defaultW = 646;
      defaultH = 171;
    } else if (_CURRENT_SKIN === "13") {
      const isExp = document.getElementById("hud-13")?.classList.contains("expanded");
      defaultW = 540;
      defaultH = isExp ? 340 : 176;
    } else if (_CURRENT_SKIN === "14") {
      defaultW = 572;
      defaultH = _courseLayoutKey() === "expanded" ? 320 : 188;
    } else if (_CURRENT_SKIN === "15") {
      defaultW = 640;
      defaultH = 360;
    }
    if (winW) winW.value = defaultW;
    if (winH) winH.value = defaultH;
    _settings.windowWidth = null;
    _settings.windowHeight = null;
    _cfgPrevWidth = defaultW;
    _cfgPrevHeight = defaultH;
    showToast(`Window size reset to default (${defaultW}×${defaultH}). Press Save to apply.`, 2500);
  });

  // Difficulty metric: which number fills the MSD slot.
  const metricSelect = document.getElementById("cfgMetricSelect");
  if (metricSelect) {
    metricSelect.addEventListener("change", () => {
      _settings.displayMetric = metricSelect.value;
      void _saveSettings();
      // Re-render with the payload already on screen instead of waiting for the
      // next analysis, so the choice is visible immediately.
      try {
        if (_lastPayload) _renderAnalysisPayload(_lastPayload);
      } catch (_) { }
    });
  }

  // UI 6 (Dark Vignette) specific toggles
  const ui6NoVignetteChk = document.getElementById("cfgUi6NoVignetteChk");
  if (ui6NoVignetteChk) {
    ui6NoVignetteChk.checked = _settings.ui6_no_vignette;
    ui6NoVignetteChk.addEventListener("change", () => {
      _settings.ui6_no_vignette = ui6NoVignetteChk.checked;
      _applySettings();
      void _saveSettings();
    });
  }
  const ui6SimpleModeChk = document.getElementById("cfgUi6SimpleModeChk");
  if (ui6SimpleModeChk) {
    ui6SimpleModeChk.checked = _settings.ui6_simple_mode;
    ui6SimpleModeChk.addEventListener("change", () => {
      _settings.ui6_simple_mode = ui6SimpleModeChk.checked;
      _applySettings();
      void _saveSettings();
    });
  }
  const ui6OutlinesChk = document.getElementById("cfgUi6OutlinesChk");
  if (ui6OutlinesChk) {
    ui6OutlinesChk.checked = _settings.ui6_outlines;
    ui6OutlinesChk.addEventListener("change", () => {
      _settings.ui6_outlines = ui6OutlinesChk.checked;
      _applySettings();
      void _saveSettings();
    });
  }

  // Help: Start Tutorial button
  document.getElementById("cfgTutorialBtn")?.addEventListener("click", () => {
    _closeSettings();
    setIntroStage("whats_new");
  });
}

/* ── Start ───────────────────────────────────────────────────────── */

// ── Density Graph (ui-3 skin) ──────────────────────────────────────────

let _strainValues = null;
let _strainTimes = null;
let _strainDurationMs = 0;
let _strainLastProgressPx = -1;
let _strainPreRendered = null;

function _storeStrainData(strainGraph, durationS) {
  _strainValues = strainGraph.values || null;
  _strainTimes = strainGraph.times || null;
  _strainDurationMs = Math.max(durationS * 1000, (_strainTimes && _strainTimes.length ? _strainTimes[_strainTimes.length - 1] : 0));
  _strainLastProgressPx = -1;
  _strainPreRendered = null;
  _preRenderDensityGraph();
}

function _preRenderDensityGraph() {
  const canvas = document.getElementById("densityGraph");
  if (!canvas || !_strainValues || !_strainValues.length) return;

  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  const W = Math.round(rect.width * dpr);
  const H = Math.round(rect.height * dpr);
  if (W <= 0 || H <= 0) return;

  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, W, H);

  // Read dan color from CSS variable (set by _applyDanTheme)
  const style = getComputedStyle(document.documentElement);
  const primary = style.getPropertyValue("--dan-primary").trim() || "rgb(100,160,255)";
  // Convert "rgb(r,g,b)" → components for alpha variants
  const rgbMatch = primary.match(/(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/);
  const [r, g, b] = rgbMatch ? [rgbMatch[1], rgbMatch[2], rgbMatch[3]] : ["100", "160", "255"];

  // Background
  ctx.fillStyle = "rgba(0,0,0,0)";
  ctx.fillRect(0, 0, W, H);

  const vals = _strainValues;
  const maxVal = Math.max(...vals, 1);
  const padX = 4;
  const padY = 2;
  const plotW = W - padX * 2;
  const plotH = H - padY * 2;

  // Build polygon points
  const n = vals.length;
  const pts = [];
  for (let i = 0; i < n; i++) {
    const x = padX + (i / (n - 1)) * plotW;
    const y = H - padY - (vals[i] / maxVal) * plotH;
    pts.push([x, y]);
  }

  // Store pre-rendered state (includes color components for progress redraws)
  _strainPreRendered = { W, H, pts, ctx, r, g, b };

  // Draw unplayed version: very subtle fill + dim line using dan color
  ctx.fillStyle = `rgba(${r},${g},${b},0.05)`;
  ctx.strokeStyle = `rgba(${r},${g},${b},0.18)`;
  ctx.lineWidth = 1.5 * dpr;
  ctx.beginPath();
  ctx.moveTo(padX, H - padY);
  for (let i = 0; i < n; i++) {
    ctx.lineTo(pts[i][0], pts[i][1]);
  }
  ctx.lineTo(pts[n - 1][0], H - padY);
  ctx.closePath();
  ctx.fill();
  ctx.beginPath();
  for (let i = 0; i < n; i++) {
    if (i === 0) ctx.moveTo(pts[i][0], pts[i][1]);
    else ctx.lineTo(pts[i][0], pts[i][1]);
  }
  ctx.stroke();

  _strainLastProgressPx = -1;
}

function _updateDensityProgress(currentMs) {
  if (!_strainPreRendered || !_strainValues || !_strainDurationMs) return;

  const canvas = document.getElementById("densityGraph");
  if (!canvas) return;

  const { W, H, pts, ctx, r, g, b } = _strainPreRendered;
  const frac = _strainDurationMs > 0 ? Math.min(1, Math.max(0, currentMs / _strainDurationMs)) : 0;
  const splitX = Math.round(pts[0][0] + frac * (pts[pts.length - 1][0] - pts[0][0]));
  if (splitX === _strainLastProgressPx) return;
  _strainLastProgressPx = splitX;

  // Clear and redraw base (unplayed — subtle)
  ctx.clearRect(0, 0, W, H);

  ctx.fillStyle = `rgba(${r},${g},${b},0.05)`;
  ctx.strokeStyle = `rgba(${r},${g},${b},0.18)`;
  ctx.lineWidth = 1.5 * (window.devicePixelRatio || 1);
  ctx.beginPath();
  ctx.moveTo(pts[0][0], H - 2);
  for (let i = 0; i < pts.length; i++) {
    ctx.lineTo(pts[i][0], pts[i][1]);
  }
  ctx.lineTo(pts[pts.length - 1][0], H - 2);
  ctx.closePath();
  ctx.fill();
  ctx.beginPath();
  for (let i = 0; i < pts.length; i++) {
    if (i === 0) ctx.moveTo(pts[i][0], pts[i][1]);
    else ctx.lineTo(pts[i][0], pts[i][1]);
  }
  ctx.stroke();

  // Played overlay (left of split) — bright dan color with gradient fill
  if (splitX > pts[0][0]) {
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, splitX, H);
    ctx.clip();

    // Vertical gradient fill: bright at top, fades to transparent at bottom
    const grad = ctx.createLinearGradient(0, 0, 0, H);
    grad.addColorStop(0, `rgba(${r},${g},${b},0.55)`);
    grad.addColorStop(1, `rgba(${r},${g},${b},0.04)`);

    ctx.fillStyle = grad;
    ctx.strokeStyle = `rgba(${r},${g},${b},0.8)`;
    ctx.lineWidth = 2 * (window.devicePixelRatio || 1);

    ctx.beginPath();
    ctx.moveTo(pts[0][0], H - 2);
    for (let i = 0; i < pts.length; i++) {
      ctx.lineTo(pts[i][0], pts[i][1]);
    }
    ctx.lineTo(pts[pts.length - 1][0], H - 2);
    ctx.closePath();
    ctx.fill();

    ctx.beginPath();
    for (let i = 0; i < pts.length; i++) {
      if (i === 0) ctx.moveTo(pts[i][0], pts[i][1]);
      else ctx.lineTo(pts[i][0], pts[i][1]);
    }
    ctx.stroke();
    ctx.restore();
  }

  // Progress line — white with a subtle dan-color glow
  if (splitX > pts[0][0]) {
    ctx.save();
    ctx.shadowColor = `rgba(${r},${g},${b},0.8)`;
    ctx.shadowBlur = 6 * (window.devicePixelRatio || 1);
    ctx.strokeStyle = "rgba(255,255,255,0.75)";
    ctx.lineWidth = 1.5 * (window.devicePixelRatio || 1);
    ctx.beginPath();
    ctx.moveTo(splitX, 2);
    ctx.lineTo(splitX, H - 2);
    ctx.stroke();
    ctx.restore();
  }
}


(async () => {
  await _loadSettings();
  await _loadSkinDimensions();
  _layoutMode = _settings.layout || "complete";
  _applySettings();
  let w = _settings.windowWidth;
  let h = _settings.windowHeight;
  const isLegacyDefault = (w === 700 && h === 320) || (w === 860 && h === 320);
  if (isLegacyDefault && (_CURRENT_SKIN === "4" || _CURRENT_SKIN === "5" || _CURRENT_SKIN === "6" || _CURRENT_SKIN === "8" || _CURRENT_SKIN === "9" || _CURRENT_SKIN === "10" || _CURRENT_SKIN === "11" || _CURRENT_SKIN === "12" || _CURRENT_SKIN === "13" || _CURRENT_SKIN === "14" || _CURRENT_SKIN === "15")) {
    w = null;
    h = null;
  }
  if (_CURRENT_SKIN === "4") {
    document.documentElement.style.zoom = 0.61;
  } else if (_CURRENT_SKIN === "5") {
    document.documentElement.style.zoom = 0.75;
  } else if (_CURRENT_SKIN === "6") {
    document.documentElement.style.zoom = 0.73;
  } else if (_CURRENT_SKIN === "8") {
    document.documentElement.style.zoom = 0.94;
  } else if (_CURRENT_SKIN === "12") {
    document.documentElement.style.zoom = 0.77;
  }
  if (w && h && window.pywebview?.api?.set_window_size) {
    _sizeWindow(w, h);
  } else if (!w && !h && window.pywebview?.api?.set_window_size) {
    // Default size per skin, taken from the dimensions table when available.
    const defaults = {
      "4": ["collapsed", 268, 296],
      "5": ["collapsed", 573, 131],
      "6": ["collapsed", 629, 172],
      "8": ["collapsed", 578, 99],
      "9": [_layoutMode, _layoutMode === "complete" ? 524 : (_layoutMode === "simplified" ? 409 : 323), _layoutMode === "complete" ? 146 : (_layoutMode === "simplified" ? 129 : 93)],
      "10": ["collapsed", 661, 122],
      "11": ["collapsed", 784, 197],
      "12": ["collapsed", 630, 132],
      "13": ["collapsed", 540, 176],
      "14": ["collapsed", 572, 188],
      "15": ["default", 640, 360],
    };
    const entry = defaults[_CURRENT_SKIN];
    if (entry) {
      const [dw, dh] = _windowSize(_CURRENT_SKIN, entry[0], entry[1], entry[2]);
      _sizeWindow(dw, dh);
    } else {
      _sizeWindow(684, 281);
    }
  }
  _applyLayoutMode(true);
  _syncLockedBaseForCurrentSkin(false);
  _initCfgListeners();
  boot();
  // If an update was already detected before this page finished loading (e.g. fast check
  // or reload), show the general Yes/No update screen unless skipped/dismissed.
  // An OBS or tosu page may open much later: it tells it then.
  {
    setTimeout(async () => {
      try {
        const api = await _waitForPywebviewMethod("get_update_state", 1500);
        if (!api) return;
        const u = await api();
        if (window.pywebview?.__compat && u?.auto_check === false) return;
        if (u && u.update_available && u.latest_version && u.latest_version !== (u.skipped_version || "")) {
          _onUpdatePayload(u, true);
        }
      } catch (_) { }
    }, 1200);
  }

  // Dynamic resize intelligence for Skin 5 (Broadcast Bar)
  if (_CURRENT_SKIN === "5") {
    document.documentElement.style.setProperty("--p2-left-width", "220px");
    document.documentElement.style.setProperty("--p2-bar-height", "131px");
    document.documentElement.style.setProperty("--p2-drawer-height", "180px");
  }

  let _p2PrevWidth = window.innerWidth;
  let _p2PrevHeight = window.innerHeight;
  let _p2PrevScreenX = window.screenX ?? window.screenLeft ?? 0;
  let _p2PrevScreenY = window.screenY ?? window.screenTop ?? 0;

  let _p2LeftWidth = 220;
  let _p2BarHeight = 131;
  let _p2DrawerHeight = 180;

  window._resetP2ResizeStates = () => {
    _p2LeftWidth = 220;
    _p2BarHeight = 131;
    _p2DrawerHeight = 180;
    document.documentElement.style.setProperty("--p2-left-width", "220px");
    document.documentElement.style.setProperty("--p2-bar-height", "131px");
    document.documentElement.style.setProperty("--p2-drawer-height", "180px");
  };

  window.addEventListener("resize", () => {
    if (_CURRENT_SKIN !== "5") return;

    const curW = window.innerWidth;
    const curH = window.innerHeight;
    const curX = window.screenX ?? window.screenLeft ?? 0;
    const curY = window.screenY ?? window.screenTop ?? 0;

    if (window._ignoreNextP2Resize) {
      window._ignoreNextP2Resize = false;
      _p2PrevWidth = curW;
      _p2PrevHeight = curH;
      _p2PrevScreenX = curX;
      _p2PrevScreenY = curY;
      return;
    }

    // under its normal size the whole bar shrinks (_fittingZoom): its parts stay as they are
    const own = _getCanonicalSkinInfo();
    if (_resizeMode === "free" && _currentZoomFactor() < own.canonicalZoom - 0.005) {
      _p2PrevWidth = Math.max(curW, own.baseW);
      _p2PrevHeight = Math.max(curH, own.baseH);
      _p2PrevScreenX = curX;
      _p2PrevScreenY = curY;
      return;
    }

    const panel = document.getElementById("danPanel");
    const isExpanded = panel && panel.classList.contains("is-expanded");

    const wDiff = curW - _p2PrevWidth;
    const hDiff = curH - _p2PrevHeight;
    const xDiff = curX - _p2PrevScreenX;
    const yDiff = curY - _p2PrevScreenY;

    // 1. Horizontal resize
    if (wDiff !== 0) {
      if (Math.abs(xDiff) > 1) {
        // Dragging left border -> resize left panel only
        _p2LeftWidth = Math.max(120, _p2LeftWidth + wDiff);
        document.documentElement.style.setProperty("--p2-left-width", _p2LeftWidth + "px");
      }
      // Dragging right border -> right panel stretches/shrinks automatically due to flex: 1!
    }

    // 2. Vertical resize
    if (hDiff !== 0) {
      if (isExpanded) {
        if (Math.abs(yDiff) > 1) {
          // Dragging top border -> resize top bar only
          _p2BarHeight = Math.max(80, _p2BarHeight + hDiff);
          document.documentElement.style.setProperty("--p2-bar-height", _p2BarHeight + "px");
        } else {
          // Dragging bottom border -> resize expanded drawer only
          _p2DrawerHeight = Math.max(60, _p2DrawerHeight + hDiff);
          document.documentElement.style.setProperty("--p2-drawer-height", _p2DrawerHeight + "px");
        }
      }
      // Collapsed mode -> standard auto-scaling handles height changes!
    }

    _p2PrevWidth = curW;
    _p2PrevHeight = curH;
    _p2PrevScreenX = curX;
    _p2PrevScreenY = curY;
  });
})();

// ── Gradients that drift: one clock for all, a frame only when it shows ─────
// The dan's name and the sublevel marks carry a gradient that slides for ever.
// The window draws without the GPU, where every frame costs the whole window,
// whatever moved: two small gradients took most of the overlay's CPU.  Most of
// those frames changed no colour at all (a 5th Dan drifts through some 12 levels
// of 255 a second, drawn 60 times).
// So these animations are stepped here, all in the same frame, as often as their
// colours need: more for a sharp gradient, less for a soft one, none while the
// element cannot be seen.  Anything that moves (text, pulses, playhead, entries)
// keeps the screen's own rate.
(() => {
  if (typeof document.getAnimations !== "function" || typeof Element.prototype.getAnimations !== "function") return;
  const TEXT_STEP = 1.5, MARK_STEP = 4;        // colour levels (of 255) one step may change; a mark is tiny
  const MIN_FPS = 6, MAX_FPS = 30, LOOK_MS = 400;
  const list = new Map();                      // Animation -> { t0, fps, seen }
  let timer = 0, lookedAt = 0;

  const pct = (v) => {                         // "220%" -> 2.2; "0px" is 0 % too; other lengths: unknown
    const m = /^(-?[\d.]+)(%|px)?$/.exec(String(v).trim());
    return !m ? null : m[2] === "%" ? Number(m[1]) / 100 : Number(m[1]) === 0 ? 0 : null;
  };
  const MOVES = new Set(["backgroundPosition", "backgroundPositionX", "backgroundPositionY"]);
  const NOT_A_PROPERTY = new Set(["offset", "computedOffset", "easing", "composite"]);

  // a slow, endless slide of a background and nothing else
  function drifts(anim) {
    const fx = anim.effect;
    if (!fx || !fx.target || !anim.animationName) return false;
    const t = fx.getTiming();
    if (t.iterations !== Infinity || !(Number(t.duration) > 1500)) return false;
    return fx.getKeyframes().every((k) => Object.keys(k).every((p) => MOVES.has(p) || NOT_A_PROPERTY.has(p)));
  }

  // the steepest colour change of a gradient, in levels per whole gradient
  function steepest(image) {
    const stops = [];
    for (const m of String(image).matchAll(/(rgba?|color)\(([^)]*)\)\s*(-?[\d.]+%)?/g)) {
      const n = m[2].replace(/^\s*[a-z][\w-]*\s/, "").split(/[\s,/]+/).filter(Boolean).map(Number);
      const c = m[1] === "color" ? n.slice(0, 3).map((v) => v * 255) : n.slice(0, 3);
      stops.push({ c: [...c, (Number.isFinite(n[3]) ? n[3] : 1) * 255], at: m[3] ? pct(m[3]) : null });
    }
    if (stops.length < 2) return 0;
    let most = 0;
    for (let i = 1; i < stops.length; i++) {
      const at = (k) => stops[k].at ?? k / (stops.length - 1);
      const jump = Math.max(...stops[i].c.map((v, c) => Math.abs(v - stops[i - 1].c[c])));
      most = Math.max(most, jump / Math.max(0.02, at(i) - at(i - 1)));
    }
    return most;
  }

  // how often it has to be drawn for no step to be noticed
  function rate(anim) {
    const fx = anim.effect, cs = getComputedStyle(fx.target, fx.pseudoElement || null);
    const size = cs.backgroundSize.split(",")[0].trim().split(/\s+/).map(pct);
    const seconds = Number(fx.getTiming().duration) / 1000, keys = fx.getKeyframes();
    let speed = 0;                             // whole gradients per second
    ["backgroundPositionX", "backgroundPositionY"].forEach((p, axis) => {
      const s = size[axis];
      if (!s || s === 1) return;
      for (let i = 1; i < keys.length; i++) {
        const a = pct(keys[i - 1][p]), b = pct(keys[i][p]), dt = (keys[i].computedOffset - keys[i - 1].computedOffset) * seconds;
        if (a === null || b === null) { speed = Infinity; return; }
        if (dt > 0) speed = Math.max(speed, Math.abs(b - a) * Math.abs(1 - s) / s / dt * (keys[i - 1].easing === "linear" ? 1 : 1.7));
      }
    });
    const r = fx.target.getBoundingClientRect(), tiny = Math.max(r.width, r.height) < 40;
    const fps = steepest(cs.backgroundImage) * speed / (tiny ? MARK_STEP : TEXT_STEP);
    return Math.max(MIN_FPS, Math.min(MAX_FPS, Number.isFinite(fps) ? fps : MAX_FPS));
  }

  function visible(el) {
    if (!el.isConnected) return false;
    return typeof el.checkVisibility !== "function" || el.checkVisibility({
      opacityProperty: true, visibilityProperty: true, checkOpacity: true, checkVisibilityCSS: true });
  }

  function look(now) {
    lookedAt = now;
    for (const [anim, d] of list) {
      if (anim.playState === "idle" || !anim.effect || !anim.effect.target) { list.delete(anim); continue; }
      d.seen = visible(anim.effect.target);
      if (d.seen) d.fps = rate(anim);
    }
  }

  function tick() {
    timer = 0;
    if (!list.size) return;
    const now = performance.now();
    if (now - lookedAt >= LOOK_MS) look(now);
    let fps = 0;
    for (const [anim, d] of list) {
      if (!d.seen) continue;
      // its element changed style: setting the time would bring it back
      if (anim.playState === "idle") { list.delete(anim); continue; }
      anim.currentTime = now - d.t0;
      fps = Math.max(fps, d.fps);
    }
    if (list.size) timer = setTimeout(tick, fps ? 1000 / fps : LOOK_MS);
  }

  function take(anim) {
    if (list.has(anim) || !drifts(anim)) return;
    anim.pause();
    list.set(anim, { t0: performance.now() - (Number(anim.currentTime) || 0), fps: MAX_FPS, seen: true });
    lookedAt = 0;
    if (!timer) timer = setTimeout(tick, 0);
  }

  document.addEventListener("animationstart", (e) => {
    const el = e.target;
    if (!el || !el.getAnimations) return;
    try {
      for (const a of el.getAnimations({ subtree: !!e.pseudoElement })) if (a.animationName === e.animationName) take(a);
    } catch (_) { }
  }, true);
  for (const a of document.getAnimations()) { try { take(a); } catch (_) { } }
  window.__gradientClock = () => [...list].map(([a, d]) => ({
    name: a.animationName, on: a.effect.target.id || a.effect.target.className, fps: Math.round(d.fps * 10) / 10, seen: d.seen, state: a.playState }));
})();

// ── Export Chart Logic ───────────────────────────────────────────────────────

