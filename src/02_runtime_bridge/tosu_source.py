# tosu_source.py — Connects to tosu via WebSocket (instant) or HTTP (fallback),
# emits MAP_CHANGED and MUSIC_TIME.
#
# WebSocket gives ~0ms latency for map change detection compared to HTTP
# polling (0-500ms).  HTTP polling is kept as an automatic fallback when
# websocket-client is not installed.

import http.client
import json
import logging
import math
import os
import threading
import time
import urllib.request

from events import (
    TOSU_STATUS, MAP_CHANGED, MUSIC_TIME, OVERLAY_STATE,
)
from contracts import MapInfo, STATE_WAITING_TOSU, STATE_IDLE
from osu_clients import FirstOpened
import map_format

logger = logging.getLogger(__name__)

TOSU_WS_URL = "ws://127.0.0.1:24050/ws"
TOSU_JSON_URL = "http://127.0.0.1:24050/json"
_TOSU_PORT = 24050


def _text(msg) -> str:
    """A message as text.  The websocket library checks its UTF-8 in Python, letter
    by letter: with tosu's 45 KB ten times a second that took a quarter of a core.
    So it is told not to (skip_utf8_validation), and gives bytes."""
    return msg if isinstance(msg, str) else bytes(msg).decode("utf-8", "replace")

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

_TIMES_WAIT_S = 1.0              # max seconds a map waits for its times (null in tosu)
_MUSIC_TIME_MIN_INTERVAL = 0.15  # min seconds between MUSIC_TIME emissions (WS)
_v2_lazer_rate = {"speed": None, "label": None}
# The score on the results screen, from the v2 socket: the only place with
# lazer's exact rate.  "wanted" makes the listener read the next message at once.
_v2_result = {"key": None, "speed": 1.0, "label": "", "mods": [], "wanted": False}
_RESULTS_WAIT_S = 2.0   # tosu needs a moment to read a score; then go on without it

try:
    import websocket as _websocket_mod
    _HAS_WEBSOCKET = True
except ImportError:
    _HAS_WEBSOCKET = False


def run(event_bus, stop_event, poll_interval=POLL_INTERVAL, in_game=lambda: False):
    """Main tosu data loop.  Runs in a daemon thread.

    Uses WebSocket when available (instant), falls back to HTTP polling.

    Emits
    -----
    TOSU_STATUS : {"connected": bool}
    MAP_CHANGED : MapInfo  (when md5, mod speed, or mod label changes)
    MUSIC_TIME  : {"ms": int, "wall": float, "playing": bool, "speed": float}
    """
    games = FirstOpened(in_game)        # stable and lazer open at the same time
    if _HAS_WEBSOCKET:
        logger.info("tosu_source: using WebSocket transport")
        threading.Thread(target=_run_v2_ws, args=(stop_event, games), daemon=True).start()
        _run_ws(event_bus, stop_event, games)
    else:
        logger.info("tosu_source: websocket-client not installed, using HTTP polling")
        _run_http(event_bus, stop_event, poll_interval, games)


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


def _acronyms(mods_array) -> list:
    out = []
    for m in mods_array if isinstance(mods_array, list) else []:
        acr = str(m.get("acronym") or "").upper() if isinstance(m, dict) else ""
        if acr and acr not in out:
            out.append(acr)
    return out


def _bitmask_mods(num) -> tuple[float, str, list]:
    """(speed, rate label, acronyms) of the classic mod bits."""
    try:
        num = int(num or 0)
    except (TypeError, ValueError):
        num = 0
    mods = [name for bit, name in ((2, "EZ"), (8, "HD"), (16, "HR")) if num & bit]
    speed, label = 1.0, ""
    if num & 512:
        speed, label = 1.5, "NC"
    elif num & 64:
        speed, label = 1.5, "DT"
    elif num & 256:
        speed, label = 0.75, "HT"
    if label:
        mods.append(label)
    mods += [name for bit, name in ((1024, "FL"), (16777216, "FI"), (268435456, "MR")) if num & bit]
    return speed, label, mods


_SCORE_V2 = 1 << 29        # osu!stable's ScoreV2 mod


def _counts_as_v2(is_lazer: bool, mods_num) -> bool:
    """Whether the end of a hold note is judged too, as ScoreV2 does: osu!stable with
    that mod, and osu!lazer always (ManiaScoreProcessor).

    It is about how many judgements a play has, and what to believe of its accuracy
    while the game's own does not tell which formula it uses (_max_weight)."""
    try:
        return bool(is_lazer or int(mods_num or 0) & _SCORE_V2)
    except (TypeError, ValueError):
        return bool(is_lazer)


def _result_key(results) -> tuple | None:
    """Which score the results screen shows, or None while tosu has not read it
    (it answers with an empty score, and no mods, for a moment)."""
    if not isinstance(results, dict):
        return None
    name = str(results.get("playerName") or results.get("name") or "")
    try:
        score = int(results.get("score") or 0)
        accuracy = float(results.get("accuracy") or 0)
    except (TypeError, ValueError):
        return None
    if not (score > 0 or accuracy > 0):
        return None
    return (name, score, round(accuracy, 2))


def _score_mods(results, key, is_lazer, state) -> tuple[float, str, list] | None:
    """The mods the score on the results screen was played with.

    The menu's say nothing about it: a score opened from song select has its
    own, and after a play the menu's can be others.  None: not known yet."""
    mods = results.get("mods")
    if not isinstance(mods, dict):
        return ()                       # an older tosu: it has no such thing
    if isinstance(mods.get("array"), list):
        speed, label = _parse_lazer_mods(mods["array"])
        return speed, label, _acronyms(mods["array"])
    if is_lazer and _HAS_WEBSOCKET:
        if _v2_result["key"] == key:
            _v2_result["wanted"] = False
            return _v2_result["speed"], _v2_result["label"], list(_v2_result["mods"])
        if time.monotonic() - state["results_since"] < _RESULTS_WAIT_S:
            _v2_result["wanted"] = True
            return None                 # the exact rate is on its way
        _v2_result["wanted"] = False
    return _bitmask_mods(mods.get("num"))


def _ended_play(state, is_lazer, game_state, md5) -> dict | None:
    """The play that has just ended, while its results are on screen and tosu does
    not know it: osu!lazer's "Use new results screen" (since 2026.1223) is the main
    menu for tosu up to 4.27.0.  A play left halfway goes to song select instead.

    None: there is no such thing, or tosu says it itself."""
    play = state.get("last_play")
    if is_lazer and game_state == 0 and play and play["ended"] and play["md5"] == md5:
        return play
    if game_state != 2:
        state["last_play"] = None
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


_WEIGHTS = {"300": 300, "katu": 200, "100": 100, "50": 50, "0": 0}


def _accuracy_of(hits: dict | None, best: int = 300) -> float | None:
    """The accuracy of a play from its judgements.

    best is what a rainbow 300 is worth: 300 in ScoreV1, and 305 in ScoreV2 and
    osu!lazer, where a play with the same judgements reads some tenths lower."""
    total = sum((hits or {}).values())
    if total <= 0:
        return None
    return 100.0 * (best * hits["geki"] + sum(w * hits[k] for k, w in _WEIGHTS.items())) / (best * total)


def _max_weight(hits: dict | None, game_acc, by_rules: bool, state: dict) -> int:
    """What a rainbow 300 is worth in the play on screen: 300 or 305.

    The game's own percentage says it: only one of the two formulas gives it.  It
    needs no list of clients and mods, which has its gaps (tosu takes a stable play
    that is being watched for a ScoreV2 one).  While both would read the same, or the
    percentage is of another moment than the counts, it is what this play already
    was, and at first what the client and its mod say (by_rules).  One coincidence is
    not enough to change it: the two out of step can agree once by chance."""
    try:
        told = float(game_acc or 0)
    except (TypeError, ValueError):
        told = 0.0
    told = told * 100 if 0 < told <= 1 else told
    rules = 305 if by_rules else 300
    if state.get("rules") != rules:
        state.update(rules=rules, best=rules, others=0)
    if told > 0 and hits and any(hits.values()):       # (before the first note the game says 100 %, of nothing)
        off = {best: abs(_accuracy_of(hits, best) - told) for best in (300, 305)}
        near, far = sorted(off, key=off.get)
        if off[near] <= 0.015 and off[far] > 0.04:
            state["others"] = state["others"] + 1 if near != state["best"] else 0
            if state["others"] >= 4:
                state.update(best=near, others=0)
    return state["best"]


def _as_shown(accuracy: float, is_lazer: bool) -> float:
    """osu!lazer cuts the decimals it does not show; osu!stable rounds them."""
    return math.floor(accuracy * 100 + 1e-6) / 100 if is_lazer else accuracy


class _PauseWatch:
    """The pauses of the play in progress, for every skin, the window and OBS.

    tosu has no "paused" of its own (its flag compares the song time of two
    reads): a pause is a play whose song time stands still.  It does so for
    other reasons too, which are not pauses: the map loading, a failed play, the
    end of the song, and a stutter of the game (too short to be counted).
    """

    STILL_S = 0.09      # shorter is a slow frame of the game
    LOADING_S = 0.7     # before the first judgement the song also waits for the map
    REAL_S = 0.5        # shorter than this it was a stutter: it is taken back

    def __init__(self):
        self.ms = None              # song time of the last report
        self.since = 0.0            # when it last moved
        self.paused = False
        self.pauses: list | None = None   # song times; None: no play to speak of
        self._state = 0
        self._left = 0.0
        self._score = None
        self._new_play(0, 0.0)
        self.pauses = None

    def _new_play(self, hits, now):
        self.pauses, self.paused, self.since = [], False, now
        self._hits, self._judged, self._ran, self._hp = hits, False, 0, False
        self._open = False          # the last pause is still going on
        self._over = False

    def feed(self, now, game_state, ms, hits=0, hp=None, no_fail=False, end_ms=0, score=None,
             speed=1.0) -> bool:
        """One report.  True: something changed that the page must know at once."""
        before = (self.paused, None if self.pauses is None else len(self.pauses))
        was, self._state = self._state, game_state
        if game_state == 2:
            if was != 2 or ms < self.ms - 1000 or hits < self._hits:
                self._new_play(hits, now)              # started, or a retry
                self.ms = ms
            moved = ms != self.ms
            if moved:
                self._ran += max(0, ms - self.ms)
                # how long it really stood still: the time that went by minus
                # what the song played of it
                stood = now - self.since - (ms - self.ms) / 1000 / (speed or 1)
                if self._open and stood < self.REAL_S and self.pauses:
                    self.pauses.pop()                  # a stutter after all
                self._open = self.paused = False
                self.ms, self.since = ms, now
            if hits != self._hits:
                self._hits, self._judged = hits, hits > 0
            self._hp = self._hp or bool(hp)
            failed = self._hp and hp is not None and hp <= 0 and not no_fail
            self._over = failed or ms <= 0 or (end_ms > 0 and ms >= end_ms)
            if self._over:
                self.paused = False
            elif not moved:
                self.stands_still(now)
        else:
            if was == 2:
                self._left, self._score = now, None
            self.paused = self._open = False
            self.ms = ms
            # the results are this play's if they follow it, and until another
            # score is opened over them
            if game_state == 7 and self.pauses is not None:
                self._score = self._score or score
                if (was != 2 and was != 7 and now - self._left > 5) or (score and score != self._score):
                    self.pauses = None
            elif game_state != 7 and now - self._left > 5:
                self.pauses = None
        return before != (self.paused, None if self.pauses is None else len(self.pauses))

    def stands_still(self, now) -> bool:
        """The song was read again and has not moved.  True: it is a pause."""
        if self._state != 2 or self.paused or self._over:
            return self.paused
        still = now - self.since
        if self._judged:
            if still >= self.STILL_S:
                self.paused = self._open = True
                self.pauses.append(self.ms)
        elif self._ran > 500 and still >= self.LOADING_S:
            self.paused = True                         # shown, not counted
        return self.paused


class _TosuAsk:
    """Asks tosu for the song time right now, between two of its messages."""

    EVERY_S = 0.3

    def __init__(self):
        self._conn = None
        self._last = 0.0

    def song(self) -> tuple[int, int] | None:
        """(game state, song time), or None.  About 1 ms."""
        try:
            if self._conn is None:
                self._conn = http.client.HTTPConnection("127.0.0.1", _TOSU_PORT, timeout=0.15)
            self._conn.request("GET", "/json")
            menu = json.loads(self._conn.getresponse().read())["menu"]
            return menu["state"], menu["bm"]["time"]["current"]
        except Exception:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None
            return None

    def stopped(self, watch, gone_ms) -> bool:
        """The song moved, but less than the time that went by: did it stop
        `gone_ms` ago?  Waits until that is long enough to be a pause."""
        now = time.monotonic()
        if now - self._last < self.EVERY_S:
            return False
        self._last = now
        time.sleep(max(0.025, watch.STILL_S + 0.01 - gone_ms / 1000))
        if self.song() != (2, watch.ms):
            return False
        watch.since = min(watch.since, now - gone_ms / 1000)
        return watch.stands_still(time.monotonic())


def stars_as_osu(rounded) -> float:
    """The stars of the map that is open, written as osu! does: it cuts the
    decimals (9.2656 is 9.26), and tosu rounds them (9.27).  tosu gives the whole
    number when it is asked to calculate.  Without it, or if the answer is of
    another map or other mods, they stay as they came."""
    rounded = float(rounded or 0)
    if rounded <= 0:
        return rounded
    conn = http.client.HTTPConnection("127.0.0.1", _TOSU_PORT, timeout=0.6)
    try:
        conn.request("GET", "/api/calculate/pp")
        whole = float(json.loads(conn.getresponse().read())["difficulty"]["stars"])
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
        return rounded
    finally:
        conn.close()
    if abs(whole - rounded) > 0.0051:
        return rounded
    return math.floor(whole * 100 + 1e-6) / 100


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
        active_mods = _acronyms(lazer_mods_array)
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
        mod_speed, mod_label, active_mods = _bitmask_mods(mods_num)

    # Keycount
    kc = bm.get("stats", {}).get("CS", 4)

    # Game state + time
    game_state = menu.get("state", 0)
    ended = _ended_play(state, is_lazer, game_state, md5)
    if ended:
        game_state = 7

    # Results screen: the dan is the one of the score, with the mods it was
    # played with (HT, DT, a lazer rate), whatever the menu says now.
    results_ready, result_key = True, None
    if ended:
        mod_speed, mod_label, active_mods = ended["mods"]
        result_key = ("play", ended["id"])
    elif game_state == 7:
        now = time.monotonic()
        results = data.get("resultsScreen") or {}
        result_key = _result_key(results)
        if state.get("results_since") is None or result_key != state.get("result_key"):
            if state.get("results_since") is None or result_key is not None:
                state["results_since"] = now
            state["result_key"] = result_key
        waited = now - state["results_since"] >= _RESULTS_WAIT_S
        played = _score_mods(results, result_key, is_lazer, state) if result_key else None
        if played:
            mod_speed, mod_label, active_mods = played
        elif played is None:
            # not read yet: keep what is shown (after a play, the play's own mods)
            results_ready = waited
            if md5 == state["last_md5"]:
                mod_speed = state["last_mod_speed"]
                mod_label = state.get("last_mod_label", "")
                active_mods = list(state.get("last_mods") or [])
    else:
        state["results_since"] = state["result_key"] = None
        _v2_result["wanted"] = False
    # asked again even if tosu's next message is the same one
    state["mods_pending"] = not results_ready

    # tosu can name a new map before it has read its times (they come as null):
    # they are waited for a moment, and then the map is shown without them
    time_info = bm.get("time") or {}
    if None in (time_info.get("current", 0), time_info.get("mp3", 0)):
        since = state.get("times_since") or time.monotonic()
        state["times_since"] = since
        if time.monotonic() - since < _TIMES_WAIT_S:
            state["mods_pending"] = True
            return
    else:
        state["times_since"] = None
    current_ms = time_info.get("current") or 0
    raw_total_ms = time_info.get("mp3") or 0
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
        map_info.unsupported = map_format.of_osu(map_info.path)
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
        if is_lazer:
            last = state.get("last_play")
            judged = sum((hits or {}).values())
            if not last or last["md5"] != md5 or current_ms < last["ms"] - 1000:        # started, or a retry
                last = state["last_play"] = {"md5": md5, "id": time.time_ns(), "hits": None}
            if judged:                  # (an empty score on the way out of the play is not its last one)
                last.update(hits=hits, mods=(mod_speed, mod_label, list(active_mods)))
            end = time_info.get("full") or raw_total_ms
            last.update(ms=current_ms, ended=bool(last["hits"]) and end > 0 and current_ms >= end - 200)
    elif ended:
        hits = ended["hits"]
    elif game_state == 7:
        raw_acc = results.get("accuracy", None)
        if raw_acc is not None:
            results_acc = float(raw_acc)
        hits = _hit_counts(results.get("hits") if isinstance(results.get("hits"), dict) else results)
        if hits and not any(hits.values()):
            hits = None                 # not read yet: a play with no judgements would look like a new one

    # (on the results screen, the mods are the score's own)
    # What is shown is the game's own percentage, from its judgements: tosu's comes with
    # two decimals, and has none for a play it does not know (ended)
    score_v2 = _counts_as_v2(is_lazer, ((results.get("mods") or {}).get("num")
                                        if game_state == 7 and isinstance(results.get("mods"), dict) else mods_num))
    best = _max_weight(hits, results_acc if game_state == 7 else gameplay_acc, score_v2, state.setdefault("weight", {}))
    if not is_lazer:
        score_v2 = best == 305
    own_acc = _accuracy_of(hits, best)
    if own_acc is not None:
        if game_state == 7:
            results_acc = _as_shown(own_acc, is_lazer)
        else:
            gameplay_acc = _as_shown(own_acc, is_lazer)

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
        # The same play as ScoreV1 reads it, for the dan it was played at: that scale
        # was made with it, and a play has to be worth the same in both games
        "osu_accuracy": _accuracy_of(hits),
        # ... and as ScoreV2 does: the LN dan courses are passed with it
        "v2_accuracy": _accuracy_of(hits, 305),
        "max_weight": best,
        # Judgement counts (Course skin: accuracy per stage of a marathon)
        "hits": hits,
        "lazer": is_lazer,
        "score_v2": score_v2,
        # results screen: False until the score and its mods are known, and
        # which score it is (another one can be opened without leaving it)
        "results_ready": results_ready,
        "result_id": "|".join(map(str, result_key)) if result_key else "",
    }
    state["music_pending"] = True

    # ── Pauses ──────────────────────────────────────────────────
    now = time.monotonic()
    watch = state.setdefault("pause_watch", _PauseWatch())
    seen_ms, seen_at = watch.ms, state.get("seen_at", now)
    state["seen_at"] = now
    end_ms = time_info.get("full", 0) or raw_total_ms - 1500      # last note, else the song
    state["pause_args"] = dict(
        ms=current_ms, hits=sum((hits or {}).values()),
        hp=(gameplay.get("hp") or {}).get("normal"),
        no_fail=bool(int(mods_num or 0) & 1) or "NF" in active_mods, end_ms=end_ms,
        score=state["last_music"]["result_id"] or None, speed=mod_speed)
    changed = watch.feed(now, game_state, **state["pause_args"])
    _emit_music_time(event_bus, state, at_once=changed)

    # The song stopped somewhere since the last message: the next one would say
    # so in 100-150 ms, asking says it now.
    ask = state.get("ask")
    if ask and game_state == 2 and not changed and not watch.paused and seen_ms is not None:
        gone_ms = (now - seen_at) * 1000 - (current_ms - seen_ms) / (mod_speed or 1)
        if current_ms > seen_ms and 25 < gone_ms < 1000 and ask.stopped(watch, gone_ms):
            state["last_music"] = dict(state["last_music"], wall=time.time())
            _emit_music_time(event_bus, state, at_once=True)


def _emit_music_time(event_bus, state, at_once=False):
    """Send the latest MUSIC_TIME, at most once per throttle interval
    (a pause and its end do not wait for it)."""
    now = time.monotonic()
    watch = state.get("pause_watch")
    if watch:
        pauses = watch.pauses
        state["last_music"].update(paused=watch.paused, pauses=None if pauses is None else list(pauses))
    if not at_once and now - state.get("last_music_emit", 0) < state.get("music_throttle", 0):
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
    changed = False
    if state.get("pause_watch"):
        state["seen_at"] = time.monotonic()
        changed = state["pause_watch"].feed(state["seen_at"], last["game_state"], **state["pause_args"])
    if not state.get("music_pending"):
        if last["game_state"] != 2:
            return
        state["last_music"] = dict(last, wall=time.time())
    _emit_music_time(event_bus, state, at_once=changed)


# ── WebSocket transport ────────────────────────────────────────────────────────


def _run_v2_ws(stop_event, games):
    _last_v2 = [None, 0.0]

    def on_message(ws, msg):
        try:
            msg = _text(msg)
            # Avoid 15-25 full JSON parses/sec when nothing changed or no lazer
            # speed-change mods are present.
            if msg == _last_v2[0]:
                return
            now = time.monotonic()
            has_speed = '"speed_change"' in msg or _v2_result["wanted"]
            if not has_speed and _v2_lazer_rate["speed"] is None and (now - _last_v2[1]) < 0.5:
                return
            if not has_speed and (now - _last_v2[1]) < 0.25:
                return
            _last_v2[0] = msg
            _last_v2[1] = now
            data = json.loads(msg)
            if games.shown and str(data.get("client") or games.shown).lower() != games.shown:
                return                      # the other osu!, and it is not the one shown
            if (data.get("state") or {}).get("number") == 7:
                # the score's mods; the menu's stay as they were
                results = data.get("resultsScreen") or {}
                arr = (results.get("mods") or {}).get("array")
                key = _result_key(results)
                if key and isinstance(arr, list):
                    speed, label = _parse_lazer_mods(arr)
                    _v2_result.update(speed=speed, label=label, mods=_acronyms(arr))
                    _v2_result["key"] = key          # last: the reader looks at it first
                return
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
            ws.run_forever(ping_interval=30, ping_timeout=10, skip_utf8_validation=True)
        except Exception:
            pass
        if not stop_event.is_set():
            stop_event.wait(2)

def _run_ws(event_bus, stop_event, games):
    state = {
        "last_md5": "",
        "last_mod_speed": 1.0,
        "last_mod_label": "",
        "connected": False,
        "last_music_emit": 0,
        "music_throttle": _MUSIC_TIME_MIN_INTERVAL,
        "ask": _TosuAsk(),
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
            msg = _text(msg)
            # lazer's rate arrives on the v2 socket: a new one must be applied
            # even if this message did not change (song stopped in song select)
            rate = (_v2_lazer_rate["speed"], _v2_lazer_rate["label"], _v2_result["key"])
            if msg == _last_v1[0] and rate == _last_rate[0] and not state.get("mods_pending"):
                _repeat_music_time(event_bus, state)   # a frozen song (pause) keeps reporting
                return
            data = json.loads(msg)
            if data.get("menu", {}).get("bm") and not games.takes(data.get("client")):
                return
            _last_v1[0] = msg
            _last_rate[0] = rate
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
            ws.run_forever(ping_interval=30, ping_timeout=10, skip_utf8_validation=True)
        except Exception:
            logger.debug("tosu WS connection attempt failed")
        if not stop_event.is_set():
            state["connected"] = False
            stop_event.wait(2)


# ── HTTP polling fallback ──────────────────────────────────────────────────────

def _run_http(event_bus, stop_event, poll_interval, games):
    local = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # this machine: no proxy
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
            with local.open(TOSU_JSON_URL, timeout=1.5) as resp:
                answer = resp.read()
            try:
                data = json.loads(answer)
            except ValueError as exc:                     # something else answers there
                raise ConnectionError("not tosu") from exc

            if not state["connected"]:
                state["connected"] = True
                event_bus.emit(TOSU_STATUS, {"connected": True})
                event_bus.emit(OVERLAY_STATE, {"state": STATE_IDLE, "message": "Connected to tosu"})
                logger.info("tosu connected (HTTP)")

            if games.takes(data.get("client")):
                _extract_and_emit(data, event_bus, state)

        except (OSError, http.client.HTTPException):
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
