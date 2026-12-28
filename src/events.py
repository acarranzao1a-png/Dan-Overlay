# events.py — Minimal thread-safe event bus.
# All overlay runtime communication goes through string-typed events.
# No module needs to import another module just to emit or subscribe.

import logging
import threading
from collections import defaultdict

logger = logging.getLogger(__name__)

# ── Event names (string constants to avoid typos) ───────────────────────

TOSU_STATUS = "tosu_status"              # {"connected": bool}
MAP_CHANGED = "map_changed"              # MapInfo
MUSIC_TIME = "music_time"                # {"ms": int, "wall": float, "playing": bool, "speed": float}
ANALYSIS_STARTED = "analysis_started"    # {"md5": str}
ANALYSIS_COMPLETE = "analysis_complete"  # AnalysisResult
ANALYSIS_ERROR = "analysis_error"        # {"md5": str, "error": str}
AUDIO_BANDS = "audio_bands"              # {"bands": list[float], "active": bool}
SPECTRUM_WANTED = "spectrum_wanted"      # {"kind": "spectrum" | "bands"}  a page draws the audio (heartbeat)
ANALYSIS_EXTRAS = "analysis_extras"      # {"md5", "mod_speed", "values"}  MSD and QSR that came after the dan
STAR_RATING = "star_rating"              # {"md5", "mod_speed", "sr"}  Etterna has no stars of its own: Sunny's
AUDIO_ENVELOPE = "audio_envelope"        # {"md5", "step_ms", "low": list[int]}  loudness of the low end, whole song
COURSE_DATA = "course_data"              # {"md5": str, "available": bool, ...}  chart timeline (Course skin)
HITS_WANTED = "hits_wanted"              # {"on": bool}  a page shows the live performance of Etterna (etterna_source.py)
LEVELS_WANTED = "levels_wanted"          # {"part": with the level of the part played}  a play started (live_levels.py)
LIVE_LEVELS = "live_levels"              # {"md5", "mod_speed", "stages": [[[ms, dan], ...], ...], "own": [dan, ...] of each song of a marathon, "done"}
NOTIFICATION = "notification"            # {"message": str}
OVERLAY_STATE = "overlay_state"          # {"state": str, "message": str}


class EventBus:
    """Thread-safe publish/subscribe bus for overlay runtime events."""

    def __init__(self):
        self._subs = defaultdict(list)
        self._lock = threading.Lock()

    def subscribe(self, event_type, callback):
        """Register *callback* to be called when *event_type* is emitted."""
        with self._lock:
            self._subs[event_type].append(callback)

    def emit(self, event_type, data=None):
        """Emit an event.  Callbacks run in the emitter's thread."""
        with self._lock:
            callbacks = list(self._subs.get(event_type, []))
        for cb in callbacks:
            try:
                cb(data)
            except Exception:
                logger.exception("EventBus callback error on %s", event_type)

    def shutdown(self):
        """Clear all subscriptions."""
        with self._lock:
            self._subs.clear()
