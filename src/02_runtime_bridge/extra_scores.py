# extra_scores.py — MSD (MinaCalc v527) and QSR of the selected chart.
#
# Both are only shown next to the dan, and each comes from a program of its own.
# The dan used to wait for them: with the processor busy (a game, few cores) that
# was up to 40 s for a dan that was ready in 0.2 s.  Now
#
#   MSD   starts together with the dan and is nearly always ready before it.  If
#         not, the dan gives it GRACE_S and leaves without it;
#   QSR   starts after the dan (.NET takes a while to start), only for the chart
#         still selected (passing over songs starts nothing) and only if the
#         "Difficulty metric" setting shows it.
#
# What comes after the dan goes out as ANALYSIS_EXTRAS.

import concurrent.futures
import logging
import os
import threading

from events import ANALYSIS_EXTRAS
from map_pace import PACE

logger = logging.getLogger(__name__)

GRACE_S = 0.08

_KEYS = ("display_metric", "display_msd", "display_qsr", "overall_msd", "skillsets", "sr", "display_pending")


def _chart_of(map_info) -> str:
    return getattr(map_info, "chart_id", "") or getattr(map_info, "version", "") or ""


def _collect(map_info, parts) -> dict:
    """What display_scores gives for these parts of the chart, as the pipeline asks for it."""
    import display_scores
    from pipeline import _ensure_osu_path_for_c_engines

    chart = _chart_of(map_info)
    path, is_temp = _ensure_osu_path_for_c_engines(map_info.path, difficulty=chart)
    try:
        return display_scores.collect(path, map_info.mod_speed, cache_path=map_info.path,
                                      difficulty=chart, parts=parts)
    finally:
        if is_temp:
            try:
                os.remove(path)
            except OSError:
                pass


PASSING_WAIT_S = 0.3


class ExtraScores:
    """`wanted(token)` says whether that analysis is still the selected one."""

    def __init__(self, event_bus, wanted):
        self._bus = event_bus
        self._wanted = wanted
        # Two: a chart passed over may still be running when the next one starts
        self._msd_pool = concurrent.futures.ThreadPoolExecutor(2, thread_name_prefix="Extra-MSD")
        self._lock = threading.Lock()
        self._job = None
        self._last = None
        self._event = threading.Event()
        self._thread = None

    # ── with the dan ─────────────────────────────────────────────────

    def begin(self, map_info):
        """Start the MSD.  A simfile is read once for both (pipeline._load_parsed_chart)."""
        return self._msd_pool.submit(_collect, map_info, ("msd",))

    def with_dan(self, raw, begun):
        """The MSD goes with the dan if it is ready now, or in a moment."""
        if raw.get("dp") is None or raw.get("mode") == "7k":
            return
        raw["display_pending"] = True
        if begun is None:
            return
        try:
            self._put(raw, begun.result(timeout=GRACE_S))
        except concurrent.futures.TimeoutError:
            pass
        except Exception:  # noqa: BLE001
            logger.debug("MSD failed", exc_info=True)

    @staticmethod
    def _put(raw, scores):
        """The same places the pipeline fills when it waits for them."""
        from pipeline import msd_fields

        raw["display_metric"] = scores.get("display_metric")
        raw["display_msd"] = scores.get("display_msd")
        if raw.get("engine") == "isor":            # it has no MSD of its own
            raw["overall_msd"], raw["skillsets"] = msd_fields(raw["display_msd"] or {})

    # ── after the dan ────────────────────────────────────────────────

    def rest(self, map_info, token, result, begun=None):
        """What is still missing of a result that was already sent."""
        self._last = (map_info, token, result)
        if not result.display_pending and not self._setting_wants_more(result):
            return
        with self._lock:
            self._job = (map_info, token, result, begun)
            if self._thread is None:
                self._thread = threading.Thread(target=self._loop, daemon=True, name="extra-scores")
                self._thread.start()
        self._event.set()

    @staticmethod
    def _setting_wants_more(result) -> bool:
        """It was made while the setting did not show the QSR, and now it does."""
        from display_scores import display_mode

        return (result.display_metric in ("msd", "off") and result.error is None
                and display_mode() not in ("off", result.display_metric))

    def setting_changed(self):
        if self._last is not None and self._wanted(self._last[1]):
            self.rest(*self._last)

    def _loop(self):
        while True:
            self._event.wait()
            self._event.clear()
            with self._lock:
                job, self._job = self._job, None
            if job is None or not self._wanted(job[1]):
                continue
            try:
                self._finish(*job)
            except Exception:  # noqa: BLE001
                logger.debug("MSD / QSR failed for %s", job[0].path, exc_info=True)

    def _finish(self, map_info, token, result, begun):
        if not result.display_msd:
            scores = begun.result() if begun is not None else _collect(map_info, ("msd",))
            self._fill_msd(result, scores)
            if scores.get("display_msd"):
                self._send(map_info, token, result)
        import display_scores
        from pipeline import forget_simfile

        if not self._wanted(token):
            return                                 # asked again when the chart is selected again
        mode = display_scores.display_mode()
        if mode != "msd":
            # A program of its own to start: not for a map the player only passes over
            if PACE.passing and (self._event.wait(PASSING_WAIT_S) or not self._wanted(token)):
                return
            result.display_qsr = _collect(map_info, ("qsr",)).get("display_qsr")
        result.display_metric = mode
        result.display_pending = False             # and the cached result keeps it all
        forget_simfile()
        self._send(map_info, token, result)

    @staticmethod
    def _fill_msd(result, scores):
        raw = {"engine": result.engine, "overall_msd": result.overall_msd, "skillsets": result.skillsets}
        ExtraScores._put(raw, scores)
        result.display_msd = raw["display_msd"]
        result.overall_msd, result.skillsets = raw["overall_msd"], raw["skillsets"]
        result.sr = result.sr or result.overall_msd        # as AnalysisResult.from_pipeline

    def _send(self, map_info, token, result):
        if self._wanted(token):
            shown = result.to_dict()
            self._bus.emit(ANALYSIS_EXTRAS, {
                "md5": map_info.md5, "mod_speed": map_info.mod_speed,
                "values": {k: shown[k] for k in _KEYS}})
