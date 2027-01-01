# analysis_coordinator.py — Listens for MAP_CHANGED, runs the pipeline, and emits
# ANALYSIS_COMPLETE or ANALYSIS_ERROR.
#
# Resolves two main issues:
# 1) Avoids recalculating when revisiting a previously cached map.
# 2) Prevents race conditions where a slow/stale analysis overwrites a newer one.
#
# Optimisation (2026-06):
#   - Debounce 200ms: when the user scrolls rapidly through maps only the last one
#     is analysed.
#   - Single worker: one analysis thread at a time — no CPU contention with the UI.

import logging
import os
import sys
import threading
import time

_SRC_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _SRC_ROOT not in sys.path:
    sys.path.insert(0, _SRC_ROOT)
for _sub in ("02_runtime_bridge", "07_model", "08_isor_engine", "09_isor_7k_engine", "10_chart_type", os.path.join("03_engine_reference", "sr_core")):
    _p = os.path.join(_SRC_ROOT, _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

from events import (
    MAP_CHANGED, ANALYSIS_STARTED, ANALYSIS_COMPLETE,
    ANALYSIS_ERROR, OVERLAY_STATE, STAR_RATING,
)
from contracts import AnalysisResult, STATE_ANALYZING, STATE_ERROR
from extra_scores import ExtraScores
from map_pace import PACE
from tosu_source import stars_as_osu

logger = logging.getLogger(__name__)


class AnalysisCoordinator:
    """Listens for map changes and runs the analysis pipeline.

    * One analysis at a time; rapid map switches invalidate old results.
    * Results are cached by (path, mod_label, mod_speed, engine) so revisiting a map is instant.
    * Supports runtime engine switching between ISOR and Legacy.
    """

    _DEBOUNCE_S = 0.04
    _STARS_DELAY_S = 0.3
    _PASSING_MAX_S = 0.55       # the dan waits less than the rest (map_pace.py)

    def __init__(self, event_bus, cache_size=64):
        self._bus = event_bus
        self._cache = {}
        self._cache_order = []
        self._cache_limit = cache_size
        self._seq = 0
        self._current_token = None
        self._current_map = None          # the one on screen, worked out now or served from the cache
        self._lock = threading.Lock()
        self._active_engine = self._read_engine_from_settings()
        # Star rating of an Etterna chart: the latest one asked for
        self._stars_job = None
        self._stars_event = threading.Event()
        self._stars_thread = None
        # MSD and QSR: shown next to the dan, which does not wait for them
        self._extras = ExtraScores(event_bus, lambda token: token == self._current_token)

        event_bus.subscribe(MAP_CHANGED, self._on_map_changed)

        # Pre-import heavy modules (numpy, sr_core) in a background thread
        # so the first analysis doesn't pay the cold-start import cost.
        self._warmup_done = threading.Event()
        threading.Thread(target=self._warmup, daemon=True).start()

        # Debounce timer + latest pending request (must be set before worker starts)
        self._debounce_timer: threading.Timer | None = None
        self._pending_map = None
        self._pending_token = ""
        self._pending_key = None
        self._pending_event = threading.Event()
        # cache_key currently being computed, so duplicate notifications for the
        # same map do not start a second pipeline run.
        self._inflight_key = None

        # Single worker — no thread explosion on rapid map switches.
        self._worker = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker.start()

    def _read_engine_from_settings(self) -> str:
        try:
            import json
            from pathlib import Path
            if sys.platform.startswith("win"):
                base = Path(os.environ.get("APPDATA") or Path.home())
            else:
                base = Path.home() / ".config"
            settings_file = base / "DanOverlay" / "settings.json"
            if settings_file.is_file():
                data = json.loads(settings_file.read_text(encoding="utf-8"))
                return str(data.get("engine", "isor") or "isor").lower().strip()
        except Exception:
            pass
        return "isor"

    def set_engine(self, engine: str):
        """Switch calculation engine dynamically and re-analyze active map."""
        engine = str(engine or "isor").lower().strip()
        with self._lock:
            changed = (engine != self._active_engine)
            self._active_engine = engine
            current = self._current_map
        if changed and current is not None:
            # Force a fresh analysis.  A cached entry for this (map, engine) can
            # belong to a different chart when the key components collide, and
            # serving it shows another map's numbers until the map itself changes.
            logger.info(
                "engine switch -> %s; re-analysing %s",
                engine,
                os.path.basename(getattr(current, "path", "") or ""),
            )
            self._on_map_changed(current, force=True)

    # ── warmup (cold-start elimination) ────────────────────────────

    def _warmup(self):
        """Pre-import heavy modules so the first analysis avoids cold-start cost."""
        try:
            import numpy           # ~100ms
            # pandas used to be imported here.  Nothing in the app ever used it,
            # and it cost ~40-80 MB of resident memory (plus its tzdata payload in
            # the frozen build) just for the warmup.  Removed.
            from primary_sr_bridge import _import_sr_core
            _import_sr_core()      # pulls in algorithm + osu_file_parser
            # Lighter modules.  Still worth pre-loading so first
            # MAP_CHANGED doesn't pay parser/feature/classifier/rank import cost.
            import parser
            import feature_extractor
            import classifier
            import rank_engine
            import isor_engine
            isor_engine.warmup()
        except Exception:
            pass
        try:
            import isor_7k_engine
            isor_7k_engine.warmup()
        except Exception:
            pass
        try:
            import chart_type
            chart_type.warmup()
        except Exception:
            pass
        finally:
            self._warmup_done.set()

    # ── event handler ───────────────────────────────────────────────

    def _on_map_changed(self, map_info, force=False):
        engine = self._active_engine
        diff_ver = getattr(map_info, "chart_id", "") or getattr(map_info, "version", "") or ""
        cache_key = (
            getattr(map_info, "md5", "") or "",
            map_info.path,
            diff_ver,
            map_info.mod_label,
            round(map_info.mod_speed, 4),
            engine,
        )

        # The token identifies the request by what it actually depends on, not by
        # arrival order.  It used to carry a monotonically increasing sequence
        # number, so a second MAP_CHANGED for the same map — which lazer emits
        # whenever its mod array changes shape — invalidated the analysis already
        # in flight.  The result was discarded silently and the overlay kept
        # showing the previous map's numbers under the new map's title.
        token = (
            getattr(map_info, "md5", "") or "",
            map_info.path,
            diff_ver,
            map_info.mod_label,
            round(map_info.mod_speed, 4),
            engine,
        )

        with self._lock:
            self._seq += 1
            self._current_token = token
            self._current_map = None if getattr(map_info, "unsupported", "") else map_info
            if force:                     # the worker leaves alone what it finds in the cache
                self._cache.pop(cache_key, None)

        # Not 4K nor 7K: there is no dan to compute, and the pages say so by themselves
        if getattr(map_info, "unsupported", ""):
            if self._debounce_timer is not None:
                self._debounce_timer.cancel()
            self._pending_map = self._pending_token = self._pending_key = None
            return

        # Passing over maps in the song list: only the one the player stops at
        hold = 0.0 if force else min(self._PASSING_MAX_S, PACE.hold(map_info))

        # Cache hit — return instantly without debounce.
        if not force and hold <= 0 and cache_key in self._cache:
            self._deliver_cached(map_info, token, cache_key)
            return

        # Already being computed.  A duplicate MAP_CHANGED for the same map and
        # mods is not a reason to run the pipeline twice: the in-flight analysis
        # will deliver exactly this result.  Without this guard lazer's unstable
        # mod array turned every poll into another full analysis.
        if not force and cache_key == self._inflight_key:
            return

        # Validate path exists
        if not map_info.path or not os.path.isfile(map_info.path):
            self._bus.emit(ANALYSIS_ERROR, {
                "md5": map_info.md5,
                "error": f"File not found: {map_info.path}",
            })
            self._bus.emit(OVERLAY_STATE, {
                "state": STATE_ERROR,
                "message": "Map file not found",
            })
            return

        # Debounce: store the latest map and schedule processing.
        self._pending_map = map_info
        self._pending_token = token
        self._pending_key = None if force else cache_key

        if self._debounce_timer is not None:
            self._debounce_timer.cancel()
        self._debounce_timer = threading.Timer(
            max(self._DEBOUNCE_S, hold), self._dispatch_to_worker
        )
        self._debounce_timer.daemon = True
        self._debounce_timer.start()

    def _deliver_cached(self, map_info, token, cache_key):
        result = self._cache.get(cache_key)
        if result is None:
            return
        self._bus.emit(ANALYSIS_COMPLETE, result)
        self._extras.rest(map_info, token, result)
        self._want_stars(map_info, token, result)

    def _dispatch_to_worker(self):
        """Called by the debounce timer — fires the start events and wakes
        the worker thread so it picks up the latest pending map."""
        if self._pending_map is None:
            return
        # Left before its turn came, for a map whose result was ready (a score
        # opened and closed, say): nothing to compute, nor to say.
        if self._pending_token != self._current_token:
            return
        if self._pending_key is not None and self._pending_key in self._cache:
            self._deliver_cached(self._pending_map, self._pending_token, self._pending_key)
            return
        self._bus.emit(ANALYSIS_STARTED, {"md5": getattr(self._pending_map, "md5", "")})
        self._bus.emit(OVERLAY_STATE, {
            "state": STATE_ANALYZING,
            "message": "Computing...",
        })
        self._pending_event.set()

    # ── worker loop ──────────────────────────────────────────────────

    def _worker_loop(self):
        """Single-thread analysis loop — never more than one analysis at a time."""
        while True:
            self._pending_event.wait()
            self._pending_event.clear()

            map_info = self._pending_map
            token = self._pending_token
            if map_info is None:
                continue

            engine = self._active_engine
            diff_ver = getattr(map_info, "chart_id", "") or getattr(map_info, "version", "") or ""
            cache_key = (
                getattr(map_info, "md5", "") or "",
                map_info.path,
                diff_ver,
                map_info.mod_label,
                round(map_info.mod_speed, 4),
                engine,
            )

            # Wait for warmup so the first analysis is fast.
            # This blocks, but warmup is a background thread — it finishes
            # long before the first real MAP_CHANGED reaches us.
            self._warmup_done.wait(timeout=5)

            # A duplicate notification may have queued another dispatch before the
            # first run finished.  Once the result is cached there is nothing left
            # to compute, so serve it instead of running the pipeline again.
            with self._lock:
                if cache_key in self._cache:
                    self._pending_event.clear()
                    continue

            with self._lock:
                self._inflight_key = cache_key
            try:
                # Deferred import reduces startup overhead.
                from pipeline import analyze_map

                mod = map_info.mod_label or "NM"
                msd = self._extras.begin(map_info)
                raw = analyze_map(
                    map_info.path,
                    mod=mod,
                    rate=map_info.mod_speed,
                    engine=engine,
                    difficulty=diff_ver,
                    display=False,
                )
                raw["osu_sr"] = stars_as_osu(map_info.sr_official)

                # Stale-result check — discard if active map changed
                # while we were computing.
                with self._lock:
                    if self._current_token != token:
                        continue

                self._extras.with_dan(raw, msd)
                result = AnalysisResult.from_pipeline(
                    raw, mod_label=map_info.mod_label
                )
                result.md5 = getattr(map_info, "md5", "") or ""
                result.mod, result.mod_speed = map_info.mod_label, map_info.mod_speed

                # Store in cache (LRU eviction)
                with self._lock:
                    if self._current_token != token:
                        continue
                    self._cache[cache_key] = result
                    if cache_key in self._cache_order:
                        self._cache_order.remove(cache_key)
                    self._cache_order.append(cache_key)
                    while len(self._cache_order) > self._cache_limit:
                        old = self._cache_order.pop(0)
                        self._cache.pop(old, None)

                self._bus.emit(ANALYSIS_COMPLETE, result)
                self._extras.rest(map_info, token, result, msd)
                self._want_stars(map_info, token, result)

            except Exception as exc:
                with self._lock:
                    if self._current_token != token:
                        continue

                logger.exception(
                    "Analysis failed for %s", getattr(map_info, "path", "?")
                )
                self._bus.emit(ANALYSIS_ERROR, {
                    "md5": getattr(map_info, "md5", ""),
                    "error": str(exc),
                })
                self._bus.emit(OVERLAY_STATE, {
                    "state": STATE_ERROR,
                    "message": f"Analysis error: {exc}",
                })

            finally:
                # Always release the in-flight slot, including when the result was
                # dropped as stale, or the next notification for this map would be
                # ignored forever.
                with self._lock:
                    if self._inflight_key == cache_key:
                        self._inflight_key = None

    def display_setting_changed(self):
        """The settings were saved: the QSR may be shown now (extra_scores.py)."""
        self._extras.setting_changed()

    # ── star rating of Etterna charts ────────────────────────────────

    def _want_stars(self, map_info, token, result):
        """osu! gives its own star rating; an Etterna chart gets Sunny's.  It is
        worked out after the dan, so it never delays it."""
        if getattr(map_info, "game", "osu") != "etterna" or result.sunny_sr > 0 or result.error:
            return
        with self._lock:
            self._stars_job = (map_info, token, result)
            if self._stars_thread is None:
                self._stars_thread = threading.Thread(
                    target=self._stars_loop, daemon=True, name="etterna-stars")
                self._stars_thread.start()
        self._stars_event.set()

    def _stars_loop(self):
        while True:
            self._stars_event.wait()
            self._stars_event.clear()
            # Passing over charts in the song wheel: only the one it stops at
            if self._stars_event.wait(self._STARS_DELAY_S):
                continue
            with self._lock:
                job, self._stars_job = self._stars_job, None
                if job is None or job[1] != self._current_token:
                    continue
            map_info, token, result = job
            try:
                sr = self._sunny_stars(map_info)
            except Exception:  # noqa: BLE001
                logger.debug("star rating failed for %s", map_info.path, exc_info=True)
                continue
            if sr <= 0:
                continue
            result.sunny_sr = sr            # the cached result keeps it
            with self._lock:
                if token != self._current_token:
                    continue
            self._bus.emit(STAR_RATING, {
                "md5": map_info.md5, "mod_speed": map_info.mod_speed, "sr": round(sr, 2)})

    @staticmethod
    def _sunny_stars(map_info) -> float:
        from pipeline import _ensure_osu_path_for_c_engines
        from primary_sr_bridge import analyze_primary_sr

        chart = getattr(map_info, "chart_id", "") or map_info.version or ""
        path, is_temp = _ensure_osu_path_for_c_engines(map_info.path, difficulty=chart)
        try:
            res = analyze_primary_sr(path, mod="NM", rate=map_info.mod_speed)
            return float(res.get("sr", 0.0) or 0.0) if res.get("success") else 0.0
        finally:
            if is_temp:
                try:
                    os.remove(path)
                except OSError:
                    pass

    def shutdown(self):
        """Cancel pending timers cleanly so exit does not block."""
        timer = self._debounce_timer
        self._debounce_timer = None
        if timer is not None:
            try:
                timer.cancel()
            except Exception:
                pass
        self._pending_map = None
        self._pending_event.set()
