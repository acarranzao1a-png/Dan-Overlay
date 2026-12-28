# audio_service.py — Wraps AudioVisualizer to use the event bus instead of
# direct evaluate_js calls and shared state reads.

import logging
import os
import threading
import time

from events import MAP_CHANGED, MUSIC_TIME, AUDIO_BANDS, AUDIO_ENVELOPE, SPECTRUM_WANTED
from map_pace import PACE

# Spectrum frames (Pulse skin) are computed this far ahead of the music and
# carry the wall-clock time they belong to; the page draws each one at that
# moment, so neither the send interval nor the transport delays them.
SPECTRUM_LEAD_MS = 150
# Two spectra per tick, 1/60 s apart: 60 per second, like a player that
# reads its analyser every screen frame, with the messages still at 30 Hz.
SPECTRUM_PER_TICK = 2
SPECTRUM_STEP_MS = 1000.0 / 60.0
# A page asks for the spectrum every few seconds; with no page asking,
# nothing is computed or sent.
SPECTRUM_TTL_S = 8.0
# Song clock: tosu reports the position a few times a second, up to 150 ms old
# but never early, so of the last reports the one furthest ahead is right (as in
# beat/beat-grid.js).  Big differences (seek, restart) are taken at once.
CLOCK_AHEAD_MS, CLOCK_BEHIND_MS = 160.0, 260.0
CLOCK_WINDOW_S = 8.0
CLOCK_REPEAT_S = 0.19           # tosu says the same time twice now and then: no pause yet
CLOCK_SLEW = 0.5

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
        self._spectrum_until = 0.0
        self._audio_until = 0.0        # a page draws something of the audio
        self._map_md5 = ""             # of the last map announced: the song's time can name the next one before
        self._decode_from = 0.0        # the selected song is not decoded before this (map_pace.py)
        self._envelope_md5 = None      # song whose envelope was already sent
        self._starts: list = []        # song clock: (wall, start) of the last reports

        event_bus.subscribe(MAP_CHANGED, self._on_map_changed)
        event_bus.subscribe(MUSIC_TIME, self._on_music_time)
        event_bus.subscribe(SPECTRUM_WANTED, self._on_spectrum_wanted)

    def _on_spectrum_wanted(self, data=None):
        self._audio_until = time.monotonic() + SPECTRUM_TTL_S
        if (data or {}).get("kind") != "bands":
            self._spectrum_until = self._audio_until

    @staticmethod
    def _song_ms(state: dict, wall: float) -> float:
        """Song position at a wall-clock time, from the smoothed clock."""
        ms = state.get("clk_ms")
        if ms is None:
            return float(state.get("music_time_ms", 0))
        return ms + (wall - state["clk_wall"]) * 1000.0 * state.get("clk_speed", 1.0)

    def _on_map_changed(self, map_info):
        self._decode_from = time.monotonic() + PACE.hold(map_info)
        self._map_md5 = map_info.md5
        with self._lock:
            self._state["game"] = getattr(map_info, "game", "osu")
            self._state["music_md5"] = map_info.md5
            self._state["unsupported"] = bool(getattr(map_info, "unsupported", ""))
            self._state["music_playing"] = map_info.music_playing
            self._state["mod_speed_actual"] = map_info.mod_speed
            self._state["audio_path"] = getattr(map_info, "audio_path", "")
            self._state["last_time_change_mono"] = time.monotonic()

    def _on_music_time(self, data):
        new_ms = data.get("ms", 0)
        wall = data.get("wall", time.time())
        speed = float(data.get("speed", 1.0) or 1.0)
        with self._lock:
            st = self._state
            moved = new_ms != st.get("music_time_ms", 0)
            if moved:
                self._state["last_time_change_mono"] = time.monotonic()
            # Smoothed song clock: one anchor that runs at the song's speed.
            # The reports nudge it; a seek, a restart, a pause or a new speed
            # moves it at once.
            start = new_ms - wall * 1000.0 * speed
            if not moved and time.monotonic() - st.get("last_time_change_mono", 0.0) < CLOCK_REPEAT_S:
                pass
            elif moved and st.get("clk_ms") is not None and st.get("clk_speed") == speed:
                pred = self._song_ms(st, wall)
                err = new_ms - pred
                if -CLOCK_BEHIND_MS < err < CLOCK_AHEAD_MS:
                    self._starts = [s for s in self._starts if 0 <= wall - s[0] < CLOCK_WINDOW_S] + [(wall, start)]
                    best, fresh = max(s[1] for s in self._starts), max(s[1] for s in self._starts[-7:])
                    if len(self._starts) > 7 and best - fresh > 110:      # the game stuttered
                        self._starts, best = self._starts[-7:], fresh
                    best += wall * 1000.0 * speed
                    st["clk_ms"], st["clk_wall"] = pred + (best - pred) * CLOCK_SLEW, wall
                else:
                    self._starts = [(wall, start)]
                    st["clk_ms"], st["clk_wall"] = float(new_ms), wall
            else:
                self._starts = [(wall, start)]
                st["clk_ms"], st["clk_wall"], st["clk_speed"] = float(new_ms), wall, speed
            self._state["music_time_ms"] = new_ms
            self._state["music_time_wall"] = data.get("wall", time.time())
            self._state["music_playing"] = data.get("playing", False) or data.get("preview", False)
            self._state["mod_speed_actual"] = data.get("speed", 1.0)
            if data.get("md5"):
                self._state["music_md5"] = data["md5"]

    def _audio_wanted(self, viz, state: dict) -> bool:
        """Whether the song is to be heard now: only while a page draws the audio.
        The rest of the time there is nothing decoded nor kept, nor sent 30 times a
        second.  An Etterna song, moreover, in a play or once the preview of the
        selected song sounds (going through the song wheel costs nothing)."""
        md5 = state.get("music_md5", "")
        wanted = time.monotonic() < self._audio_until and not state.get("unsupported")
        etterna = state.get("game") == "etterna"
        if not wanted or (etterna and md5 != viz._loaded_md5):
            if viz._samples is not None:
                with viz._lock:
                    viz._samples = None
                    viz._loaded_md5 = None
                self._envelope_md5 = None       # sent again with the next song
        if not etterna:
            return wanted
        return bool(wanted and state.get("music_playing") and md5 and md5 != viz._failed_md5
                    and os.path.isfile(state.get("audio_path") or ""))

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
        forget_at = 0.0
        again_at = 0.0             # a song that could not be read is not tried 30 times a second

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

                if not self._audio_wanted(viz, state_snap):
                    if not sent_idle:
                        bus.emit(AUDIO_BANDS, {"bands": None, "active": False})
                        sent_idle = True
                        sent_silent = True
                    self._stop.wait(0.25)
                    continue

                md5 = state_snap.get("music_md5", "")
                # The song time has to move: a paused play has nothing to hear
                advancing = (time.monotonic() - state_snap.get("last_time_change_mono", 0.0)) < 0.8

                # Going through the song list: the song of the map the player stops at.
                # Until then, neither the last one
                if md5 and md5 != viz._loaded_md5 and (md5 != self._map_md5 or time.monotonic() < self._decode_from):
                    viz.unload()
                # Trigger background audio load on map change
                elif (md5 and md5 != viz._loaded_md5 and md5 != viz._loading_md5
                        and (md5 != viz._failed_md5 or time.monotonic() >= again_at)):
                    again_at = time.monotonic() + 3.0
                    viz._trigger_load(md5, state_snap)

                with viz._lock:
                    has_audio = viz._samples is not None
                    loaded_md5 = viz._loaded_md5

                # The song's whole low-end and energy curves, once per song and only for a
                # page that draws the pulses (Course skin: which parts are calm)
                if (has_audio and loaded_md5 and loaded_md5 != self._envelope_md5
                        and time.monotonic() < self._spectrum_until):
                    self._envelope_md5 = loaded_md5
                    envelope = viz.song_envelope()
                    if envelope:
                        bus.emit(AUDIO_ENVELOPE, {"md5": loaded_md5, "step_ms": 100, **envelope})
                    envelope = None
                    forget_at = 0.0
                if has_audio and time.monotonic() >= forget_at:
                    forget_at = time.monotonic() + 20.0
                    viz.forget_pages()

                if has_audio and advancing:
                    wall = time.time()
                    song_now = self._song_ms(state_snap, wall)
                    current_ms = song_now + LOOKAHEAD_MS
                    bands = viz._compute_bands(current_ms)
                    has_signal = any(b > 0.001 for b in bands)
                    if has_signal:
                        payload = {"bands": bands, "active": True}
                        # 128-band spectrum for the Pulse skin, only while a page
                        # asks for it: the frame for SPECTRUM_LEAD_MS from now,
                        # stamped with the wall-clock time it belongs to
                        if time.monotonic() < self._spectrum_until:
                            speed = state_snap.get("clk_speed", 1.0) or 1.0
                            spectra = []
                            try:
                                for k in range(SPECTRUM_PER_TICK):
                                    s = viz._compute_spectrum(
                                        song_now + (SPECTRUM_LEAD_MS + k * SPECTRUM_STEP_MS) * speed)
                                    if not s:
                                        break
                                    spectra.append(s)
                            except Exception:
                                spectra = []
                            if spectra:
                                payload["spectra"] = spectra
                                payload["at"] = int(wall * 1000) + SPECTRUM_LEAD_MS
                                payload["step"] = round(SPECTRUM_STEP_MS, 3)
                                payload["now"] = int(wall * 1000)
                        bus.emit(AUDIO_BANDS, payload)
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
