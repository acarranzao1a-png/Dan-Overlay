# bridge.py — Sole JS caller.  Subscribes to events, serialises payloads,
# and forwards them to overlay.js via window.evaluate_js().
# NO other module should call evaluate_js.

import json
import logging
import base64
import os
import threading

from events import (
    TOSU_STATUS, MAP_CHANGED, MUSIC_TIME,
    ANALYSIS_STARTED, ANALYSIS_COMPLETE, ANALYSIS_ERROR,
    AUDIO_BANDS, NOTIFICATION, OVERLAY_STATE, COURSE_DATA, AUDIO_ENVELOPE, LIVE_LEVELS,
    STAR_RATING, ANALYSIS_EXTRAS,
)
from contracts import STATE_WAITING_TOSU, STATE_IDLE, STATE_ANALYZING, STATE_ERROR
from map_pace import PACE
from stage_marks import StageMarks

logger = logging.getLogger(__name__)


class OverlayBridge:
    """Single point of Python → JS communication.

    Receives events from the bus and translates them into typed JSON
    payloads for ``window.__overlayFromPython()``.
    """

    def __init__(self, window, event_bus):
        # `window` is the pywebview window, or None when running without one
        # (browser/OBS/tosu mode).  Extra sinks receive the same payload dicts.
        self._window = window
        self._bus = event_bus
        self._alive = True
        self._lock = threading.Lock()
        self._flushing = threading.Lock()   # one thread empties the queue at a time
        self._sinks: list = []
        self._quiet_from = None       # pywebview's log level while no window is open
        # Guards the last-known-state fields below as one unit, so a page that
        # connects mid-change never gets map B with map A's analysis.
        self._state_lock = threading.Lock()
        self._last_status_payload: dict | None = None   # analyzing / error

        # Last-known state for page reloads (skin switch resync)
        self._last_tosu_connected = None      # bool | None
        self._last_map_payload: dict | None = None
        self._last_analysis_payload: dict | None = None
        self._last_course_payload: dict | None = None    # chart timeline (Course skin)
        self._marks = StageMarks()             # a marathon's counts at the end of each stage
        self._last_envelope_payload: dict | None = None  # the song's low end (Course skin)
        self._bg_path = ""                     # the selected map's picture, for map_picture()
        self._picture = (None, "")
        self._picture_lock = threading.Lock()

        # Queue: buffer events until the page confirms it's ready.
        self._ready = False
        self._queue: list[dict] = []

        # Subscribe to all events this bridge cares about
        event_bus.subscribe(TOSU_STATUS, self._on_tosu_status)
        event_bus.subscribe(MAP_CHANGED, self._on_map_changed)
        event_bus.subscribe(MUSIC_TIME, self._on_music_time)
        event_bus.subscribe(ANALYSIS_STARTED, self._on_analysis_started)
        event_bus.subscribe(ANALYSIS_COMPLETE, self._on_analysis_complete)
        event_bus.subscribe(STAR_RATING, self._on_star_rating)
        event_bus.subscribe(ANALYSIS_EXTRAS, self._on_analysis_extras)
        event_bus.subscribe(ANALYSIS_ERROR, self._on_analysis_error)
        event_bus.subscribe(AUDIO_BANDS, self._on_audio_bands)
        event_bus.subscribe(COURSE_DATA, self._on_course_data)
        event_bus.subscribe(AUDIO_ENVELOPE, self._on_audio_envelope)
        event_bus.subscribe(LIVE_LEVELS, self._on_live_levels)
        event_bus.subscribe(NOTIFICATION, self._on_notification)
        event_bus.subscribe(OVERLAY_STATE, self._on_overlay_state)

    # ── JS transport ────────────────────────────────────────────────

    def add_sink(self, sink):
        """Register a callable(payload_dict) that gets every payload too.

        Used by the local web server so browser sources (OBS, tosu, a normal
        browser tab) receive exactly what the window receives.
        """
        if sink not in self._sinks:
            self._sinks.append(sink)

    def remove_sink(self, sink):
        if sink in self._sinks:
            self._sinks.remove(sink)

    # ── the window may come and go while running (live_session.py) ────────

    def attach_window(self, window):
        """A window opened.  What happens until its page is ready waits for it."""
        with self._lock:
            self._ready = False
            self._queue.clear()
            self._window = window
        if self._quiet_from is not None:
            logging.getLogger("pywebview").setLevel(self._quiet_from)
            self._quiet_from = None

    def detach_window(self, window):
        """The window is closing: nothing more is sent to it."""
        with self._lock:
            if window is None or self._window is not window:
                return
            self._window = None
            self._ready = False
            self._queue.clear()
        # what was on its way to the page fails now, and that is expected
        if self._quiet_from is None:
            self._quiet_from = logging.getLogger("pywebview").level
        logging.getLogger("pywebview").setLevel(logging.CRITICAL)

    def window_ready(self, window, late: bool = False) -> bool:
        """The page of `window` can receive.  A window opened while running
        (late) gets what is on now instead of what it missed, in order."""
        with self._lock:
            if self._window is not window:
                return False              # closed in the meantime
            if late:
                self._queue = [p for p in self._queue
                               if str(p.get("type")) in ("notification", "update_available", "update_status")]
        self.mark_ready()
        self._send({"type": "bridge-init"})
        if late:
            import time
            time.sleep(0.08)
            self.resync()
        return True

    def _send_to_sinks(self, payload):
        for sink in list(self._sinks):
            try:
                sink(payload)
            except Exception:
                logger.debug("bridge sink failed", exc_info=True)

    def _send(self, payload, *, _retry=False, window_only=False):
        if not self._alive:
            return
        # Browser sinks do not depend on the window's readiness.  Window
        # housekeeping (bridge-init, the resync after a skin switch) stays
        # with the window: each browser client gets its own on connect.
        if (self._sinks and not window_only
                and not (isinstance(payload, dict) and payload.get("type") == "bridge-init")):
            self._send_to_sinks(payload)
        window = self._window
        if window is None:
            return
        # If the JS side isn't ready yet, buffer and return.
        if not self._ready:
            with self._lock:
                if not self._ready:
                    if self._window is window:
                        self._queue.append(dict(payload))
                    return
        self._run(window, payload)

    def _run(self, window, payload):
        # evaluate_js runs OUTSIDE the lock so that shutdown() — which acquires
        # the same lock — can never deadlock while a background thread is blocked
        # inside a WebView2 JS dispatch call.
        try:
            js = "window.__overlayFromPython(" + json.dumps(payload, ensure_ascii=False) + ");"
            # run_js hands the script over as it is.  evaluate_js escapes it into
            # an eval("...") and sends a result back: for 30 messages a second
            # (and the map's picture) that is all extra work on both sides.
            run = getattr(window, "run_js", None) or window.evaluate_js
            run(js)
        except Exception:
            if self._window is not window:
                return                    # closed while this was on its way
            payload_type = payload.get("type", "unknown") if isinstance(payload, dict) else type(payload).__name__
            logger.exception("bridge _send failed for payload type %s", payload_type)

    def _send_window(self, payload):
        self._send(payload, window_only=True)

    def _flush_queue(self):
        """Hand over what waited for the page, oldest first, and only then let
        new messages go straight to it.  An analysis that overtook its map left
        the page "analyzing" until another map was selected."""
        import time
        window = self._window
        while True:
            with self._lock:
                if self._window is not window:
                    return                # closed, or another one opened
                q, self._queue = self._queue, []
                if not q:
                    self._ready = True
                    return
            for p in q:
                if window is not None:
                    self._run(window, p)
                time.sleep(0.005)  # small gap between batched sends

    def mark_ready(self):
        """Call from overlay_host once the page DOM has finished loading."""
        if self._ready or not self._flushing.acquire(blocking=False):
            return
        try:
            self._flush_queue()
        finally:
            self._flushing.release()

    # ── Event handlers ──────────────────────────────────────────────

    def _on_tosu_status(self, data):
        with self._state_lock:
            was = self._last_tosu_connected
            self._last_tosu_connected = data["connected"]
        if data["connected"]:
            self._send({"type": "state", "state": STATE_IDLE, "message": "Connected to tosu"})
            if was is False:
                # tosu came back (restarted, or the connection dropped): it does not
                # send the selected map again when it did not change, and the pages
                # would stay "analysing" until the next map.  They get it from here.
                for payload in self.snapshot()[1:]:
                    self._send(payload)
        else:
            self._send({"type": "state", "state": STATE_WAITING_TOSU, "message": "Waiting for tosu..."})

    def snapshot(self) -> list:
        """Last known state as a list of payloads, oldest first.

        A browser client that connects late gets these, and only these, so the
        other clients are not made to replay their transitions.
        """
        with self._state_lock:
            connected = self._last_tosu_connected
            map_payload = self._last_map_payload
            analysis = self._last_analysis_payload
            status = self._last_status_payload
            course = self._last_course_payload
            envelope = self._last_envelope_payload
        out = []
        if connected is True:
            out.append({"type": "state", "state": STATE_IDLE, "message": "Connected to tosu"})
        elif connected is False:
            out.append({"type": "state", "state": STATE_WAITING_TOSU, "message": "Waiting for tosu..."})
        if map_payload:
            out.append(map_payload)
            # The analysis shown is always the current map's, or its state.
            if analysis is not None:
                out.append(analysis)
            elif status is not None:
                out.append(status)
            if course is not None:
                out.append(course)
            if envelope is not None:
                out.append(envelope)
        return out

    def resync(self):
        """Re-send last known tosu + map + analysis state to a freshly-loaded page."""
        if self._last_tosu_connected is True:
            self._send_window({"type": "state", "state": STATE_IDLE, "message": "Connected to tosu"})
        elif self._last_tosu_connected is False:
            self._send_window({"type": "state", "state": STATE_WAITING_TOSU, "message": "Waiting for tosu..."})

        if self._last_map_payload:
            self._send_window(self._last_map_payload)

        if self._last_analysis_payload is not None:
            # Small delay so the map transition animation that map_info triggers
            # has time to start before the analysis result arrives and fills it in.
            import time
            time.sleep(0.15)
            self._send_window(self._last_analysis_payload)

        if self._last_course_payload is not None:
            self._send_window(self._last_course_payload)
        if self._last_envelope_payload is not None:
            self._send_window(self._last_envelope_payload)

    def save_chart(self, base64_image: str, map_name: str) -> dict:
        """Called by JS to save the generated HTML chart to the Desktop."""
        try:
            import datetime
            import base64
            from chart_export import _get_output_dir, _sanitize_filename, _open_file

            # Remove data URI header if present
            if "," in base64_image:
                base64_image = base64_image.split(",", 1)[1]

            img_data = base64.b64decode(base64_image)
            base_name = _sanitize_filename(map_name or "DanOverlay_Export")
            stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            output_dir = _get_output_dir()
            path = output_dir / f"{base_name}_{stamp}.png"

            with open(path, "wb") as f:
                f.write(img_data)

            opened = _open_file(str(path))
            msg = "Chart saved and opened" if opened else f"Saved to:\\n{path}"
            return {"status": "ok", "message": msg}
        except Exception as e:
            logger.error(f"Error saving chart from JS: {e}", exc_info=True)
            return {"status": "error", "message": str(e)}

    @staticmethod
    def _encode_bg_data(bg_path: str) -> str:
        """Read and downscale beatmap background to max 960x540 JPEG (~35 KB) so
        Python, WebView2, and tosu-ingame-overlay don't decode 4K bitmaps (33+ MB)."""
        try:
            file_size = os.path.getsize(bg_path)
            if file_size > 15_000_000:
                return ""
            # Downscale via Pillow (already bundled in build.bat) whenever > 80 KB
            if file_size > 80_000:
                try:
                    import io
                    from PIL import Image
                    with Image.open(bg_path) as im:
                        if im.width > 960 or im.height > 540 or file_size > 180_000:
                            im.draft("RGB", (960, 540))   # a 4K JPEG is read already reduced: 25 MB less for a moment
                            im = im.convert("RGB")
                            im.thumbnail((960, 540), Image.Resampling.BILINEAR)
                            buf = io.BytesIO()
                            im.save(buf, format="JPEG", quality=82, optimize=False)
                            return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
                except Exception:
                    pass
            if file_size <= 5_000_000:
                with open(bg_path, "rb") as f:
                    raw = f.read()
                ext = os.path.splitext(bg_path)[1].lower().lstrip(".")
                mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
                        "gif": "image/gif", "webp": "image/webp"}.get(ext, "image/jpeg")
                return f"data:{mime};base64," + base64.b64encode(raw).decode()
        except Exception:
            logger.debug("bridge: could not read bg file %s", bg_path)
        return ""

    def map_picture(self, width=1920, height=1080) -> str:
        """The selected map's background for a page that fills a stream (skin 15):
        as large as that page, never over 1920x1080, as a data URL.  "" without one."""
        path = self._bg_path
        if not path:
            return ""
        w, h = max(320, min(1920, int(width))), max(180, min(1080, int(height)))
        with self._picture_lock:               # several pages ask for the same one
            if self._picture[0] != (path, w, h):
                self._picture = ((path, w, h), self._encode_picture(path, w, h))
            return self._picture[1]

    @staticmethod
    def _encode_picture(path: str, w: int, h: int) -> str:
        try:
            import io
            from PIL import Image
            size = os.path.getsize(path)
            with Image.open(path) as im:
                scale = max(w / im.width, h / im.height)
                kind = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}.get(im.format)
                if scale > 0.9 and size < 2_500_000 and kind:      # it already has that size
                    with open(path, "rb") as f:
                        return f"data:{kind};base64," + base64.b64encode(f.read()).decode()
                if size > 40_000_000 or im.width * im.height > 60_000_000:
                    return ""
                want = (round(im.width * min(1, scale)), round(im.height * min(1, scale)))
                im.draft("RGB", want)                              # a large JPEG is read already reduced
                im = im.convert("RGB")
                if im.size != want:
                    im = im.resize(want, Image.Resampling.BILINEAR, reducing_gap=2.0)
                out = io.BytesIO()
                im.save(out, format="JPEG", quality=88)
                return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
        except Exception:
            logger.debug("bridge: no large picture of %s", path)
            return ""

    def _on_map_changed(self, map_info):
        self._bg_path = map_info.bg_path or ""
        # Going through the song list, the name goes now and the picture when the
        # player stops: the page keeps the last one until then
        hold = PACE.hold(map_info) if map_info.bg_path else 0.0
        bg_data = self._encode_bg_data(map_info.bg_path) if map_info.bg_path and hold <= 0 else ""

        payload = {
            "type": "map_info",
            "artist": map_info.artist,
            "title": map_info.title,
            "version": map_info.version,
            "mapper": map_info.mapper,
            "sr_official": map_info.sr_official,
            "current_ms": map_info.music_time_ms,
            "total_ms": map_info.total_time_ms,
            "game_state": map_info.game_state,
            "md5": map_info.md5,
            "mod_label": map_info.mod_label,
            "mod_speed": map_info.mod_speed,
            "bg_data": bg_data,
            # True when a bg file exists even if it was too large to inline.
            # JS uses this to decide whether to fall back to the tosu endpoint.
            "has_bg": bool(map_info.bg_path),
            "picture_due": hold > 0,        # it comes on its own (map_picture)
            "game": getattr(map_info, "game", "osu"),
            "unsupported": getattr(map_info, "unsupported", ""),      # "6K": there is no dan
        }
        with self._state_lock:
            self._last_map_payload = payload
            # The previous map's result no longer describes what is selected.
            self._last_analysis_payload = None
            self._last_status_payload = None
            self._last_course_payload = None
            # sent once per song: a mod change re-sends the map, not the song
            if (self._last_envelope_payload or {}).get("md5") != map_info.md5:
                self._last_envelope_payload = None
        self._send(payload)
        if hold > 0:
            late = threading.Timer(hold, self._send_picture, args=(payload, map_info.bg_path))
            late.daemon = True
            late.start()

    def _send_picture(self, payload, path):
        if payload is not self._last_map_payload:
            return                              # another map is selected now
        bg_data = self._encode_bg_data(path)
        with self._state_lock:
            if payload is not self._last_map_payload:
                return
            # for late pages too
            self._last_map_payload = payload = {**payload, "bg_data": bg_data, "picture_due": False}
        self._send({k: payload[k] for k in ("md5", "artist", "title", "version", "bg_data", "has_bg")}
                   | {"type": "map_picture"})

    def _on_music_time(self, data):
        self._send({
            "type": "music_time",
            "ms": data["ms"],
            "total_ms": data.get("total_ms", 0),
            "playing": data["playing"],
            "game_state": data.get("game_state", 0),
            "gameplay_accuracy": data.get("gameplay_accuracy"),
            "results_accuracy":  data.get("results_accuracy"),
            "speed": data.get("speed", 1.0),
            # when tosu's report was read: the page discounts the trip (Course skin)
            "wall": data.get("wall"),
            # Etterna's menu: the song's preview is here now
            "preview": bool(data.get("preview", False)),
            "hits": data.get("hits"),
            "marks": self._marks.feed(data),
            "lazer": bool(data.get("lazer", False)),
            "score_v2": bool(data.get("score_v2", data.get("lazer", False))),
            # what a rainbow 300 is worth in the game's own percentage: 300, or 305 (ScoreV2, lazer)
            "max_weight": data.get("max_weight", 300),
            "results_ready": data.get("results_ready", True),
            "result_id": data.get("result_id", ""),
            # osu!: the play is paused now, and the song times it was paused at
            # (None: no play).  Etterna has no pauses
            "paused": bool(data.get("paused", False)),
            "pauses": data.get("pauses"),
            # Etterna: first and last note in the song (osu! has them in "course")
            "first_ms": data.get("first_ms", 0),
            "end_ms": data.get("end_ms", 0),
            # ... and on its results, the grade the game gives and the judge it was counted with
            "grade": data.get("grade", ""),
            "judge": data.get("judge", 0),
            # Etterna's percentage of the play in progress.  And the play as ScoreV1 reads it,
            # in any game: the dan it was played at goes by it
            "wife": data.get("wife"),
            "osu_accuracy": data.get("osu_accuracy"),
            "v2_accuracy": data.get("v2_accuracy"),
        })

    def _on_course_data(self, data):
        # Chart timeline for the Course skin; kept for late pages like the map
        payload = dict(data)
        payload["type"] = "course"
        with self._state_lock:
            current = (self._last_map_payload or {}).get("md5")
            if current and data.get("md5") and data.get("md5") != current:
                return          # stale: another map is selected now
            self._last_course_payload = payload
        self._marks.course(data)
        self._send(payload)

    def _on_live_levels(self, data):
        # not kept for late pages: each one asks when it needs them (want_levels)
        if data.get("md5") == (self._last_map_payload or {}).get("md5"):
            self._send({**data, "type": "live_levels"})

    def _on_audio_envelope(self, data):
        payload = dict(data)
        payload["type"] = "envelope"
        with self._state_lock:
            current = (self._last_map_payload or {}).get("md5")
            if current and data.get("md5") != current:
                return          # stale: another map is selected now
            self._last_envelope_payload = payload
        self._send(payload)

    def _on_analysis_started(self, data):
        payload = {"type": "state", "state": STATE_ANALYZING, "message": "Computing..."}
        with self._state_lock:
            self._last_status_payload = payload
        self._send(payload)

    def _on_analysis_complete(self, result):
        # result is an AnalysisResult dataclass — use its to_dict()
        payload = result.to_dict()
        with self._state_lock:
            # finished just as another map, or the same one at another rate, was
            # selected: its own result follows, and this one is not that map's
            now = self._last_map_payload
            if now and payload.get("md5") and (
                    now.get("md5") != payload["md5"] or now.get("mod_label") != payload.get("mod")
                    or abs(float(now.get("mod_speed") or 1) - float(payload.get("mod_speed") or 1)) > 1e-4):
                return
            self._last_analysis_payload = payload
            self._last_status_payload = None
        self._send(payload)

    def _on_star_rating(self, data):
        with self._state_lock:
            current = self._last_map_payload or {}
            if current.get("md5") != data["md5"] or current.get("mod_speed") != data["mod_speed"]:
                return          # stale: another map or rate is selected now
            if self._last_analysis_payload:
                self._last_analysis_payload["sunny_sr"] = data["sr"]      # for late pages
        self._send({"type": "star_rating", **data})

    def _on_analysis_extras(self, data):
        with self._state_lock:
            current = self._last_map_payload or {}
            if current.get("md5") != data["md5"] or current.get("mod_speed") != data["mod_speed"]:
                return          # stale: another map or rate is selected now
            if self._last_analysis_payload:
                self._last_analysis_payload.update(data["values"])       # for late pages
        self._send({"type": "analysis_extras", **data})

    def _on_analysis_error(self, data):
        payload = {
            "type": "state",
            "state": STATE_ERROR,
            "message": data.get("error", "Unknown error"),
        }
        with self._state_lock:
            self._last_analysis_payload = None
            self._last_status_payload = payload
        self._send({
            "type": "state",
            "state": STATE_ERROR,
            "message": data.get("error", "Unknown error"),
        })

    def _on_audio_bands(self, data):
        payload = {
            "type": "visualizer",
            "bands": data.get("bands"),
            "active": data.get("active", False),
        }
        if data.get("spectra"):
            # Pulse skin: spectra stamped with the wall-clock time they play
            payload["spectra"] = data["spectra"]
            payload["at"] = data.get("at")
            payload["step"] = data.get("step")
            payload["now"] = data.get("now")
        self._send(payload)

    def _on_notification(self, data):
        self._send({"type": "notification", "message": data.get("message", "")})

    def _on_overlay_state(self, data):
        self._send({
            "type": "state",
            "state": data["state"],
            "message": data.get("message", ""),
            "game": data.get("game", ""),
        })

    # ── Lifecycle ───────────────────────────────────────────────────

    def shutdown(self):
        """Stop sending to JS (call before window disposal)."""
        with self._lock:
            self._alive = False
        # Silence the pywebview logger so that any in-flight evaluate_js()
        # calls that hit a disposed WebView2 do not spam stderr.
        # The logger name is 'pywebview' (not the module path).
        import logging as _logging
        _logging.getLogger("pywebview").setLevel(_logging.CRITICAL)
