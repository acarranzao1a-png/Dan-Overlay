# audio_service.py — Wraps AudioVisualizer to use the event bus instead of
# direct evaluate_js calls and shared state reads.

import logging
import threading
import time

from events import MAP_CHANGED, MUSIC_TIME, AUDIO_BANDS

logger = logging.getLogger(__name__)


class AudioService:
    """Bridges the existing AudioVisualizer to the event-driven runtime.

    Subscribes to MAP_CHANGED and MUSIC_TIME events to track the current
    beatmap and playback position.  Emits AUDIO_BANDS events instead of
    calling evaluate_js directly.
    """

    def __init__(self, event_bus, stop_event, has_consumers=None):
        self._bus = event_bus
        self._stop = stop_event
        self._has_consumers = has_consumers

        # Shared state written by event callbacks, read by the viz loop
        self._state = {
            "music_md5": "",
            "music_time_ms": 0,
            "music_time_wall": 0,
            "music_playing": False,
            "mod_speed_actual": 1.0,
            "last_time_change_mono": 0.0,
        }
        self._lock = threading.Lock()

        event_bus.subscribe(MAP_CHANGED, self._on_map_changed)
        event_bus.subscribe(MUSIC_TIME, self._on_music_time)

    def _on_map_changed(self, map_info):
        with self._lock:
            self._state["game"] = getattr(map_info, "game", "osu")
            self._state["music_md5"] = map_info.md5
            self._state["music_playing"] = map_info.music_playing
            self._state["mod_speed_actual"] = map_info.mod_speed
            self._state["audio_path"] = getattr(map_info, "audio_path", "")
            self._state["last_time_change_mono"] = time.monotonic()

    def _on_music_time(self, data):
        new_ms = data.get("ms", 0)
        with self._lock:
            if new_ms != self._state.get("music_time_ms", 0):
                self._state["last_time_change_mono"] = time.monotonic()
            self._state["music_time_ms"] = new_ms
            self._state["music_time_wall"] = data.get("wall", time.time())
            self._state["music_playing"] = data.get("playing", False)
            self._state["mod_speed_actual"] = data.get("speed", 1.0)
            if data.get("md5"):
                self._state["music_md5"] = data["md5"]

    def run(self):
        """Main loop.  Runs in a daemon thread.

        Creates an AudioVisualizer internally and adapts its push method
        to emit events instead of calling window.evaluate_js.
        """
        try:
            from audio_visualizer import AudioVisualizer, LOOKAHEAD_MS
        except ImportError:
            logger.warning("AudioVisualizer not available (missing numpy/ffmpeg?)")
            return

        viz = AudioVisualizer()
        self._viz = viz
        bus = self._bus
        interval = 1.0 / 30  # 30 fps
        sent_idle = False
        sent_silent = False

        while not self._stop.is_set():
            t0 = time.perf_counter()

            try:
                # In headless mode with zero connected overlay clients, stay asleep
                # and drop cached PCM samples so idle RAM/CPU stay near zero.
                if self._has_consumers is not None and not self._has_consumers():
                    if viz._samples is not None:
                        with viz._lock:
                            viz._samples = None
                            viz._loaded_md5 = None
                    sent_idle = True
                    sent_silent = True
                    self._stop.wait(0.5)
                    continue

                with self._lock:
                    state_snap = dict(self._state)

                if state_snap.get("game") == "etterna":
                    # In Etterna mode: disable FFmpeg and audio visualizer completely
                    if viz._samples is not None:
                        with viz._lock:
                            viz._samples = None
                            viz._loaded_md5 = None
                    if not sent_idle:
                        bus.emit(AUDIO_BANDS, {"bands": None, "active": False})
                        sent_idle = True
                        sent_silent = True
                    self._stop.wait(0.25)
                    continue

                md5 = state_snap.get("music_md5", "")
                playing = bool(state_snap.get("music_playing", False))
                advancing = playing or ((time.monotonic() - state_snap.get("last_time_change_mono", 0.0)) < 0.8)

                # Trigger background audio load on map change
                if md5 and md5 != viz._loaded_md5 and md5 != viz._loading_md5:
                    viz._trigger_load(md5, state_snap)

                with viz._lock:
                    has_audio = viz._samples is not None

                if has_audio and advancing:
                    current_ms = viz._interpolate_time(state_snap) + LOOKAHEAD_MS
                    bands = viz._compute_bands(current_ms)
                    has_signal = any(b > 0.001 for b in bands)
                    if has_signal:
                        bus.emit(AUDIO_BANDS, {"bands": bands, "active": True})
                        sent_idle = False
                        sent_silent = False
                    elif not sent_silent:
                        bus.emit(AUDIO_BANDS, {"bands": None, "active": False})
                        sent_silent = True
                        sent_idle = True
                else:
                    if not sent_idle:
                        bus.emit(AUDIO_BANDS, {"bands": None, "active": False})
                        sent_idle = True
                        sent_silent = True
                    self._stop.wait(0.15)
                    continue

            except Exception:
                pass

            elapsed = time.perf_counter() - t0
            sleep_for = interval - elapsed
            if sleep_for > 0:
                time.sleep(sleep_for)

    def start(self):
        """Start the audio service in a daemon thread."""
        threading.Thread(target=self.run, daemon=True, name="audio-service").start()

    def shutdown(self):
        """Signal the audio loop to stop."""
        self._stop.set()
