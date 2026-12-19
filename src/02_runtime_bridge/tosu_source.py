# tosu_source.py — Connects to tosu via WebSocket (instant) or HTTP (fallback),
# emits MAP_CHANGED and MUSIC_TIME.
#
# WebSocket gives ~0ms latency for map change detection compared to HTTP
# polling (0-500ms).  HTTP polling is kept as an automatic fallback when
# websocket-client is not installed.

import json
import logging
import os
import threading
import time

from events import (
    TOSU_STATUS, MAP_CHANGED, MUSIC_TIME, OVERLAY_STATE,
)
from contracts import MapInfo, STATE_WAITING_TOSU, STATE_IDLE

logger = logging.getLogger(__name__)

TOSU_WS_URL = "ws://127.0.0.1:24050/ws"
TOSU_JSON_URL = "http://127.0.0.1:24050/json"
TOSU_FILE_URL = "http://127.0.0.1:24050/files/beatmap/file"
POLL_INTERVAL = 0.5   # seconds — only used for HTTP fallback
_FETCHED_KEEP = 200   # .osu files kept in the download cache


def _native_path(path: str) -> str:
    """A Windows-style path reported to a Linux process: try it with '/'."""
    if path and os.sep == "/" and "\\" in path:
        alt = path.replace("\\", "/")
        if os.path.exists(alt):
            return alt
    return path


def _local_osu_path(full_path: str, md5: str) -> str:
    """Path of the selected .osu that this process can actually open.

    Normally tosu's path is readable and is returned untouched.  When it is not
    (a Wine path that does not map, a sandboxed game folder), the same file is
    fetched from tosu's /files/beatmap/file and kept under the system temp
    folder, named by its md5.  The bytes are checked against the md5 tosu
    reported, so the engine analyses exactly the selected chart or nothing.
    """
    if full_path and os.path.isfile(full_path):
        return full_path
    alt = _native_path(full_path)
    if alt != full_path and os.path.isfile(alt):
        return alt
    if not md5:
        return full_path
    import hashlib
    import tempfile
    import urllib.request
    cache = os.path.join(tempfile.gettempdir(), "DanOverlay", "beatmaps")
    target = os.path.join(cache, "%s.osu" % md5)
    if os.path.isfile(target):
        return target
    try:
        # Loopback only: ignore any HTTP(S)_PROXY / Windows VPN proxy settings.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(TOSU_FILE_URL, timeout=3) as resp:
            data = resp.read()
    except Exception as exc:  # noqa: BLE001
        logger.debug("tosu_source: could not fetch .osu from tosu: %s", exc)
        return full_path
    if hashlib.md5(data).hexdigest() != md5:
        logger.debug("tosu_source: fetched .osu does not match md5 %s", md5)
        return full_path
    try:
        os.makedirs(cache, exist_ok=True)
        tmp = target + ".part"
        with open(tmp, "wb") as fh:
            fh.write(data)
        os.replace(tmp, target)
        files = sorted((os.path.join(cache, f) for f in os.listdir(cache) if f.endswith(".osu")),
                       key=os.path.getmtime)
        for old in files[:-_FETCHED_KEEP]:
            try:
                os.remove(old)
            except OSError:
                pass
    except OSError as exc:
        logger.debug("tosu_source: could not cache fetched .osu: %s", exc)
        return full_path
    logger.info("tosu_source: %s not readable here, using tosu's copy", full_path)
    return target

_MUSIC_TIME_MIN_INTERVAL = 0.15  # min seconds between MUSIC_TIME emissions (WS)
_v2_lazer_rate = {"speed": None, "label": None}

try:
    import websocket as _websocket_mod
    _HAS_WEBSOCKET = True
except ImportError:
    _HAS_WEBSOCKET = False


def run(event_bus, stop_event, poll_interval=POLL_INTERVAL):
    """Main tosu data loop.  Runs in a daemon thread.

    Uses WebSocket when available (instant), falls back to HTTP polling.

    Emits
    -----
    TOSU_STATUS : {"connected": bool}
    MAP_CHANGED : MapInfo  (when md5, mod speed, or mod label changes)
    MUSIC_TIME  : {"ms": int, "wall": float, "playing": bool, "speed": float}
    """
    if _HAS_WEBSOCKET:
        logger.info("tosu_source: using WebSocket transport")
        threading.Thread(target=_run_v2_ws, args=(stop_event,), daemon=True).start()
        _run_ws(event_bus, stop_event)
    else:
        logger.info("tosu_source: websocket-client not installed, using HTTP polling")
        _run_http(event_bus, stop_event, poll_interval)


def _parse_lazer_mods(mods_array: list) -> tuple[float, str]:
    """Extracts (mod_speed, mod_label) from the lazer mods array.

    Searches for NC, DT, HT, or DC in the array and reads speed_change settings.
    Returns (1.0, "") if no rate mods are found.

    Clamps:
      DT/NC: speed clamped to [1.01, 2.0]
      HT/DC: speed clamped to [0.5, 0.99]
    """
    if not isinstance(mods_array, list):
        return 1.0, ""
    _RATE_MODS = {"NC", "DT", "HT", "DC"}
    for mod_obj in mods_array:
        if not isinstance(mod_obj, dict):
            continue
        acronym = str(mod_obj.get("acronym", "")).upper()
        if acronym not in _RATE_MODS:
            continue
        label = "HT" if acronym == "DC" else acronym
        settings = mod_obj.get("settings") or {}
        raw_speed = settings.get("speed_change")
        if raw_speed is not None:
            try:
                speed = round(float(raw_speed), 4)
            except (TypeError, ValueError):
                speed = 1.5 if label != "HT" else 0.75
            # Clamp to maintain monotonic progression
            if label == "HT":
                speed = max(0.5, min(0.99, speed))
            else:
                speed = max(1.01, min(2.0, speed))
            return speed, label
        else:
            # Rate mod is active but missing speed_change; use standard defaults
            if label == "NC":
                return 1.5, "NC"
            elif label == "DT":
                return 1.5, "DT"
            else:
                return 0.75, "HT"
    return 1.0, ""


def _lazer_mods_array(data):
    """The current lazer mods array of a tosu payload, or None if it has none.

    The first section that has the array wins even when it is empty: an empty
    list means "no mods now", and falling through to resultsScreen would bring
    back the mods of the last play after the player removed them.
    """
    for section in ("menu", "play", "resultsScreen"):
        arr = ((data.get(section) or {}).get("mods") or {}).get("array")
        if isinstance(arr, list):
            return arr
    return None


# ── Shared data extraction ─────────────────────────────────────────────────────

_HIT_KEYS = ("geki", "300", "katu", "100", "50", "0")


def _hit_counts(src) -> dict | None:
    """tosu's judgement counts ({"geki","300","katu","100","50","0"}) or None."""
    if not isinstance(src, dict) or not any(k in src for k in _HIT_KEYS):
        return None
    out = {}
    for k in _HIT_KEYS:
        try:
            out[k] = int(src.get(k, 0) or 0)
        except (TypeError, ValueError):
            out[k] = 0
    return out


def _extract_and_emit(data, event_bus, state):
    """Process a tosu JSON payload and emit events.

    *state* is a mutable dict that tracks last_md5, last_mod_speed, etc.
    """
    menu = data.get("menu", {})
    bm = menu.get("bm", {})
    settings = data.get("settings", {})

    md5 = bm.get("md5", "")
    songs_dir = settings.get("folders", {}).get("songs", "")
    folder = bm.get("path", {}).get("folder", "")
    osu_file = bm.get("path", {}).get("file", "")
    bg_file = bm.get("path", {}).get("bg", "")
    full_path = os.path.join(songs_dir, folder, osu_file) if songs_dir else ""
    bg_path = os.path.join(songs_dir, folder, bg_file) if (songs_dir and folder and bg_file) else ""

    # Metadata
    meta = bm.get("metadata", {})
    artist = meta.get("artist", "")
    title = meta.get("title", "")
    # 'version' is the diff name in osu! file format; tosu may expose it as
    # 'version' or 'difficulty' depending on the endpoint / WS vs HTTP.
    version = meta.get("version", "") or meta.get("difficulty", "")
    mapper = meta.get("mapper", "")
    sr_official = bm.get("stats", {}).get("fullSR", 0.0)

    # Mods: check lazer mods array across menu, play, and resultsScreen
    mods_num = menu.get("mods", {}).get("num", 0)
    is_lazer = str(data.get("client", "")).lower() == "lazer"

    active_mods = []
    lazer_mods_array = _lazer_mods_array(data)
    if isinstance(lazer_mods_array, list):
        for m in lazer_mods_array:
            if isinstance(m, dict) and m.get("acronym"):
                acr = str(m.get("acronym")).upper()
                if acr not in active_mods:
                    active_mods.append(acr)
        lazer_speed, lazer_label = _parse_lazer_mods(lazer_mods_array)
        _v2_lazer_rate["speed"] = lazer_speed
        _v2_lazer_rate["label"] = lazer_label
        mod_speed = lazer_speed
        mod_label = lazer_label
    elif is_lazer and _v2_lazer_rate["speed"] is not None:
        # Use rate captured by lazer WS listener
        mod_speed = _v2_lazer_rate["speed"]
        mod_label = _v2_lazer_rate["label"]
        if mod_label:
            active_mods.append(mod_label)
    else:
        # Fallback a tosu v1 (gosumemory bitmask)
        if mods_num & 2: active_mods.append("EZ")
        if mods_num & 8: active_mods.append("HD")
        if mods_num & 16: active_mods.append("HR")
        if mods_num & 512:
            mod_speed, mod_label = 1.5, "NC"
            active_mods.append("NC")
        elif mods_num & 64:
            mod_speed, mod_label = 1.5, "DT"
            active_mods.append("DT")
        elif mods_num & 256:
            mod_speed, mod_label = 0.75, "HT"
            active_mods.append("HT")
        else:
            mod_speed, mod_label = 1.0, ""
        if mods_num & 1024: active_mods.append("FL")
        if mods_num & 16777216: active_mods.append("FI")
        if mods_num & 268435456: active_mods.append("MR")

    # Keycount
    kc = bm.get("stats", {}).get("CS", 4)

    # Game state + time
    game_state = menu.get("state", 0)
    time_info = bm.get("time", {})
    current_ms = time_info.get("current", 0)
    raw_total_ms = time_info.get("mp3", 0)
    # Adjust total time for speed mods: DT (1.5x) makes the effective
    # duration shorter, HT (0.75x) makes it longer.  Tosu reports the
    # raw mp3 length regardless of mod, so the timer display needs this
    # adjustment to show correct remaining time.
    total_ms = int(raw_total_ms / mod_speed) if mod_speed > 0 else raw_total_ms
    playing = game_state == 2

    # ── Detect map/mod change ───────────────────────────────────
    # Only a real identity change forces a re-analysis.  `active_mods` used to be
    # part of this test, but in lazer the array is read from three different
    # contexts (menu / play / resultsScreen) and its order is not stable, so the
    # tuple comparison fired a MAP_CHANGED on almost every poll.  Each one
    # restarted the debounce timer and discarded the analysis already running,
    # which left the overlay showing the previous map's numbers.
    if md5 and (
        md5 != state["last_md5"]
        or mod_speed != state["last_mod_speed"]
        or mod_label != state.get("last_mod_label", "")
        or full_path != state.get("last_path", "")
    ):
        map_info = MapInfo(
            md5=md5,
            path=_local_osu_path(full_path, md5),
            artist=artist,
            title=title,
            version=version,
            mapper=mapper,
            sr_official=float(sr_official),
            keycount=int(kc),
            mod_speed=mod_speed,
            mod_label=mod_label,
            mods=active_mods,
            bg_path=_native_path(bg_path),
            music_time_ms=current_ms,
            music_playing=playing,
            total_time_ms=total_ms,
            game_state=game_state,
        )
        event_bus.emit(MAP_CHANGED, map_info)
        state["last_md5"] = md5
        state["last_mod_speed"] = mod_speed
        state["last_mod_label"] = mod_label
        state["last_mods"] = list(active_mods)
        state["last_path"] = full_path

    # ── Music time (throttled in WS mode) ───────────────────────
    # Accuracy: read from gameplay during play and from resultsScreen on state 7
    gameplay_acc = None
    results_acc  = None
    gameplay = data.get("gameplay", {})
    results  = data.get("resultsScreen", {})
    hits = None
    if game_state == 2:
        raw_acc = gameplay.get("accuracy", None)
        if raw_acc is not None:
            gameplay_acc = float(raw_acc)
        hits = _hit_counts(gameplay.get("hits"))
    elif game_state == 7:
        raw_acc = results.get("accuracy", None)
        if raw_acc is not None:
            results_acc = float(raw_acc)
        hits = _hit_counts(results.get("hits") if isinstance(results.get("hits"), dict) else results)

    state["last_music"] = {
        "ms": current_ms,
        "wall": time.time(),
        "playing": playing,
        "speed": mod_speed,
        "mod_label": mod_label,
        "md5": md5,
        "total_ms": total_ms,
        "game_state": game_state,
        "gameplay_accuracy": gameplay_acc,
        "results_accuracy":  results_acc,
        # Judgement counts (Course skin: accuracy per stage of a marathon)
        "hits": hits,
        "lazer": is_lazer,
    }
    state["music_pending"] = True
    _emit_music_time(event_bus, state)


def _emit_music_time(event_bus, state):
    """Send the latest MUSIC_TIME, at most once per throttle interval."""
    now = time.monotonic()
    if now - state.get("last_music_emit", 0) < state.get("music_throttle", 0):
        return
    event_bus.emit(MUSIC_TIME, state["last_music"])
    state["music_pending"] = False
    state["last_music_emit"] = now


def _repeat_music_time(event_bus, state):
    """tosu sent the very same message again.

    Either the throttle held back the last report (the step to the results
    screen, say) and it is still owed; or a play stands still, which is a
    pause: say so, at the usual pace, instead of saying nothing."""
    last = state.get("last_music")
    if not last:
        return
    if not state.get("music_pending"):
        if last["game_state"] != 2:
            return
        state["last_music"] = dict(last, wall=time.time())
    _emit_music_time(event_bus, state)


# ── WebSocket transport ────────────────────────────────────────────────────────


def _run_v2_ws(stop_event):
    _last_v2 = [None, 0.0]

    def on_message(ws, msg):
        try:
            # Avoid 15-25 full JSON parses/sec when nothing changed or no lazer
            # speed-change mods are present.
            if msg == _last_v2[0]:
                return
            now = time.monotonic()
            has_speed = '"speed_change"' in msg
            if not has_speed and _v2_lazer_rate["speed"] is None and (now - _last_v2[1]) < 0.5:
                return
            if not has_speed and (now - _last_v2[1]) < 0.25:
                return
            _last_v2[0] = msg
            _last_v2[1] = now
            data = json.loads(msg)
            mods_array = _lazer_mods_array(data)
            if isinstance(mods_array, list):
                speed, label = _parse_lazer_mods(mods_array)
                _v2_lazer_rate["speed"] = speed
                _v2_lazer_rate["label"] = label
        except Exception:
            pass

    _ws_ref = [None]
    def _shutdown_watch():
        stop_event.wait()
        ws = _ws_ref[0]
        if ws:
            try: ws.close()
            except Exception: pass

    threading.Thread(target=_shutdown_watch, daemon=True).start()

    while not stop_event.is_set():
        try:
            ws = _websocket_mod.WebSocketApp(
                "ws://127.0.0.1:24050/websocket/v2",
                on_message=on_message,
            )
            _ws_ref[0] = ws
            ws.run_forever(ping_interval=30, ping_timeout=10)
        except Exception:
            pass
        if not stop_event.is_set():
            stop_event.wait(2)

def _run_ws(event_bus, stop_event):
    state = {
        "last_md5": "",
        "last_mod_speed": 1.0,
        "last_mod_label": "",
        "connected": False,
        "last_music_emit": 0,
        "music_throttle": _MUSIC_TIME_MIN_INTERVAL,
    }

    event_bus.emit(OVERLAY_STATE, {"state": STATE_WAITING_TOSU, "message": "Waiting for tosu..."})

    def on_open(ws):
        if not state["connected"]:
            state["connected"] = True
            event_bus.emit(TOSU_STATUS, {"connected": True})
            event_bus.emit(OVERLAY_STATE, {"state": STATE_IDLE, "message": "Connected to tosu"})
            logger.info("tosu connected (WebSocket)")

    _last_v1 = [None]
    _last_rate = [None]

    def on_message(ws, msg):
        try:
            # lazer's rate arrives on the v2 socket: a new one must be applied
            # even if this message did not change (song stopped in song select)
            rate = (_v2_lazer_rate["speed"], _v2_lazer_rate["label"])
            if msg == _last_v1[0] and rate == _last_rate[0]:
                _repeat_music_time(event_bus, state)   # a frozen song (pause) keeps reporting
                return
            _last_v1[0] = msg
            _last_rate[0] = rate
            data = json.loads(msg)
            if not data.get("menu", {}).get("bm"):
                return
            _extract_and_emit(data, event_bus, state)
        except Exception:
            logger.exception("tosu_source WS message error")

    def on_close(ws, code, msg):
        if state["connected"]:
            state["connected"] = False
            event_bus.emit(TOSU_STATUS, {"connected": False})
            event_bus.emit(OVERLAY_STATE, {
                "state": STATE_WAITING_TOSU,
                "message": "Waiting for tosu...",
            })
            logger.info("tosu disconnected (WebSocket)")

    def on_error(ws, error):
        logger.debug("tosu WS error: %s", error)

    _ws_ref = [None]
    def _shutdown_watch():
        stop_event.wait()
        ws = _ws_ref[0]
        if ws:
            try: ws.close()
            except Exception: pass

    threading.Thread(target=_shutdown_watch, daemon=True).start()

    while not stop_event.is_set():
        try:
            ws = _websocket_mod.WebSocketApp(
                TOSU_WS_URL,
                on_open=on_open,
                on_message=on_message,
                on_close=on_close,
                on_error=on_error,
            )
            _ws_ref[0] = ws
            ws.run_forever(ping_interval=30, ping_timeout=10)
        except Exception:
            logger.debug("tosu WS connection attempt failed")
        if not stop_event.is_set():
            state["connected"] = False
            stop_event.wait(2)


# ── HTTP polling fallback ──────────────────────────────────────────────────────

def _run_http(event_bus, stop_event, poll_interval):
    import requests

    state = {
        "last_md5": "",
        "last_mod_speed": 1.0,
        "last_mod_label": "",
        "connected": False,
        "last_music_emit": 0,
        "music_throttle": 0,  # no throttle needed — already limited by poll rate
    }

    event_bus.emit(OVERLAY_STATE, {"state": STATE_WAITING_TOSU, "message": "Waiting for tosu..."})

    while not stop_event.is_set():
        try:
            resp = requests.get(TOSU_JSON_URL, timeout=1.5, proxies={"http": None, "https": None})
            data = resp.json()

            if not state["connected"]:
                state["connected"] = True
                event_bus.emit(TOSU_STATUS, {"connected": True})
                event_bus.emit(OVERLAY_STATE, {"state": STATE_IDLE, "message": "Connected to tosu"})
                logger.info("tosu connected (HTTP)")

            _extract_and_emit(data, event_bus, state)

        except requests.RequestException:
            if state["connected"]:
                state["connected"] = False
                event_bus.emit(TOSU_STATUS, {"connected": False})
                event_bus.emit(OVERLAY_STATE, {
                    "state": STATE_WAITING_TOSU,
                    "message": "Waiting for tosu...",
                })
                logger.info("tosu disconnected (HTTP)")
        except Exception:
            logger.exception("tosu_source HTTP unexpected error")

        stop_event.wait(poll_interval)
