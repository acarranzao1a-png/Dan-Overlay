# live_session.py — One running DanOverlay.
#
# The engine, the game readers (osu! / Etterna) and the audio start once and
# stay.  The window and the OBS / tosu server are two outputs of the same data
# that can be switched on and off while it runs:
#
#   "window"       the window and the server
#   "background"   only the server (no WebView2 process at all)
#   "window_only"  only the window (the port is closed)
#
# Pages of OBS / tosu reconnect by themselves when the server comes back, and a
# window opened later gets the map and the result that are on at that moment.

from __future__ import annotations

import logging
import sys
import threading
import time

import headless_host                       # also prepares sys.path
import platform_compat

logger = logging.getLogger(__name__)

MODES = ("window", "background", "window_only")
# The answer to the click that asked for the change has to arrive first.
_SETTLE_DELAY_S = 0.35


class LiveSession:

    def __init__(self, host: str = "127.0.0.1", port: int = 24051):
        logger.info("platform: %s", platform_compat.apply())
        try:
            if platform_compat.first_start_40():
                logger.info("first start of 4.0: the Course skin is the main one now")
        except Exception:  # noqa: BLE001
            logger.warning("first start of 4.0 failed", exc_info=True)
        from events import EventBus, ANALYSIS_COMPLETE, MAP_CHANGED, MUSIC_TIME
        from bridge import OverlayBridge

        self.host = host or "127.0.0.1"
        self.port = port
        self.event_bus = EventBus()
        self.stop_event = threading.Event()
        self.state_lock = threading.Lock()
        self.chart_state = {"map_info": None, "analysis_result": None}
        self.runtime: dict = {"current_skin": headless_host.current_skin()}
        self._played_at = None          # the last moment of a play that was seen

        self._want_window = False
        self._want_server = False
        self._server = None
        self._window = None
        self._hiding = False            # the window is closing because the mode changed
        self._saver = None              # memory_saver, once the services run
        self._services_started = False
        self._mode_lock = threading.RLock()
        self._wake = threading.Event()
        self._stopping = threading.Event()
        self._done = threading.Event()

        self.event_bus.subscribe(MAP_CHANGED, self._remember_map)
        self.event_bus.subscribe(ANALYSIS_COMPLETE, self._remember_analysis)
        self.event_bus.subscribe(MUSIC_TIME, self._remember_play)
        self.bridge = OverlayBridge(None, self.event_bus)
        self.bridge.mark_ready()
        self.api = headless_host.build_api(
            self.bridge, self.event_bus, self.chart_state, self.state_lock,
            lambda: self.runtime.get("coordinator"), request_stop=self.request_stop,
            on_skin_change=self._skin_chosen_on_a_page, session=self)

    def _remember_map(self, map_info):
        with self.state_lock:
            self.chart_state["map_info"] = map_info
            self.chart_state["analysis_result"] = None

    def _remember_analysis(self, result):
        with self.state_lock:
            self.chart_state["analysis_result"] = result

    def _remember_play(self, data):
        if data.get("playing"):
            self._played_at = time.monotonic()

    @property
    def in_a_play(self) -> bool:
        return self._played_at is not None and time.monotonic() - self._played_at < 3.0

    def _skin_chosen_on_a_page(self, skin_id: str):
        switch = self.runtime.get("switch_skin")      # there only while a window is open
        if switch is not None and str(skin_id) != str(self.runtime.get("current_skin", "1")):
            switch(str(skin_id))

    # ── what is on ───────────────────────────────────────────────────────────

    @property
    def mode(self) -> str:
        if self._want_window:
            return "window" if self._want_server else "window_only"
        return "background"

    @property
    def can_switch(self) -> bool:
        """The window can come and go while running."""
        return True

    @property
    def modes(self) -> tuple:
        # Linux: the window is a browser app window, fed by the server
        return MODES if platform_compat.IS_WINDOWS else ("background", "window")

    @property
    def hiding_window(self) -> bool:
        return self._hiding

    def state(self) -> dict:
        return {"mode": self.mode, "can_switch": self.can_switch, "modes": list(self.modes),
                "window_kind": self._window_kind(),
                "server": self._server is not None and self._server.pages_on, "port": self.port}

    @staticmethod
    def _window_kind() -> str:
        if platform_compat.IS_WINDOWS:
            return "desktop"
        import app_window
        return "own" if app_window.has_own_window() else "browser"

    def show_window(self) -> dict:
        """Opened a second time: the window comes forward, or comes back."""
        window = self._window
        if window is not None:
            bring = getattr(window, "bring", None)
            if bring is not None:
                bring()
            return dict(self.state(), status="ok")
        return self.set_mode("window")

    def set_mode(self, mode: str) -> dict:
        """Change what is on, now, and remember it for the next start."""
        if mode not in MODES:
            raise ValueError("unknown mode %r" % mode)
        if mode not in self.modes:
            return dict(self.state(), status="error",
                        message="On Linux the window needs OBS / tosu on: pick Both.")
        with self._mode_lock:
            if self._stopping.is_set():
                return dict(self.state(), status="error", message="DanOverlay is closing.")
            want_window, want_server = mode != "background", mode != "window_only"
            if want_window and not self._want_window:
                problem = self._window_problem()
                if problem:
                    return dict(self.state(), status="error", message=problem)
            if want_server and not self._open_server():
                return dict(self.state(), status="error", message=self._port_message())
            self._want_window, self._want_server = want_window, want_server
            self._remember(mode)
        self._settle_soon()
        return dict(self.state(), status="ok")

    def open_panel(self) -> dict:
        """The setup page in the browser; turns the server on when it is off."""
        with self._mode_lock:
            if not self._open_server(pages=self._want_server):
                return dict(self.state(), status="error", message=self._port_message())
            url = self._server.url + "__compat/panel.html"
        try:
            platform_compat.open_url(url)
        except Exception:  # noqa: BLE001
            return dict(self.state(), status="error", message="Open %s in your browser." % url)
        return dict(self.state(), status="ok", url=url)

    def _remember(self, mode: str) -> None:
        try:
            platform_compat.save_prefs(start=mode)
        except OSError as exc:
            logger.warning("the start mode could not be saved: %s", exc)
        try:
            import updater                # flags like --window no longer describe it
            updater.forget_mode_flags()
        except Exception:  # noqa: BLE001
            logger.debug("updater unavailable", exc_info=True)

    def _port_message(self) -> str:
        return "Port %s is used by another program, so OBS / tosu cannot be turned on." % self.port

    @staticmethod
    def _window_problem() -> str:
        if not platform_compat.IS_WINDOWS:
            import app_window
            return app_window.window_problem()
        try:
            import overlay_host
            return overlay_host.window_problem()
        except ImportError:
            return "This copy was made without the window."

    def reopen_window(self) -> bool:
        """The same window, made again (window_doctor.py: it stayed black)."""
        with self._mode_lock:
            window = self._window
            if window is None or self._hiding or self._stopping.is_set() or not self._want_window:
                return False
            self._hiding = True
        self.bridge.detach_window(window)
        try:
            if window.x is not None:
                self.runtime["window_at"] = (window.x, window.y)
            window.destroy()
        except Exception:  # noqa: BLE001
            logger.exception("the window could not be opened again")
            self._hiding = False
            return False
        return True

    def redraw_window(self) -> dict:
        """By hand, from the setup page: drawn in the next way, and remembered."""
        if not platform_compat.IS_WINDOWS or self._window is None:
            return dict(self.state(), status="error", message="The window is not open.")
        import window_doctor
        way = window_doctor.next_way(self.runtime.get("window_way_now") or window_doctor.current_way())
        self.runtime["window_way"] = way
        self.runtime.pop("window_ways", None)
        platform_compat.save_prefs(window_draw=way, window_draw_for="")      # not seen working yet
        threading.Timer(_SETTLE_DELAY_S, self.reopen_window).start()
        return dict(self.state(), status="ok", way=way)

    # ── switching ────────────────────────────────────────────────────────────

    def _settle_soon(self):
        t = threading.Timer(_SETTLE_DELAY_S, self._settle)
        t.daemon = True
        t.start()

    def _settle(self):
        """Make what is open match what was asked for last."""
        with self._mode_lock:
            if self._stopping.is_set():
                return
            if not self._want_server:
                self._set_pages(False)
            window = None
            if not self._want_window and self._window is not None and not self._hiding:
                self._hiding = True
                window = self._window
        self._wake.set()                  # the main thread opens the window if it is wanted
        if window is not None:
            self.bridge.detach_window(window)
            try:
                self.runtime["window_at"] = (window.x, window.y)     # it comes back there
                window.destroy()
            except Exception:  # noqa: BLE001
                logger.exception("the window could not be closed")
                self._hiding = False

    def _open_server(self, open_panel: bool = False, pages: bool = True) -> bool:
        """The local server, with the OBS / tosu pages on or blank.  It stays up
        in "The window" too: the setup page lives on it, and switching off its
        own server used to leave that page with nothing to talk to."""
        if self._server is None:
            self._server = headless_host.start_web_server(
                self.bridge, self.api, self.host, self.port, open_panel=open_panel)
            if self._server is None:
                return False
        self._set_pages(pages)
        return True

    def _set_pages(self, on: bool):
        """OBS / tosu pages fed (on) or blank (off); the setup page works either way."""
        server = self._server
        if server is None or server.pages_on == on:
            return
        server.pages_on = on
        if on:
            self.bridge.add_sink(server.hub.broadcast)
            # shown again, then what is on now
            server.hub.resync_all(lead={"type": "bridge-init", "build": server.build})
        else:
            self.bridge.remove_sink(server.hub.broadcast)
            server.hub.broadcast({"type": "server_off"})   # the pages go blank, not stale

    def _close_server(self, announce: bool = False):
        server, self._server = self._server, None
        if server is None:
            return
        self.bridge.remove_sink(server.hub.broadcast)
        if announce and server.hub.count():
            server.hub.broadcast({"type": "server_off"})   # the pages go blank, not stale
            time.sleep(0.25)
        server.stop()

    # ── the window (always on the main thread) ───────────────────────────────

    @property
    def is_late_window(self) -> bool:
        return self._services_started

    def window_opened(self, window, external: bool = False):
        """Called by overlay_host (or app_window) once the window exists.
        An external window (Linux) reads the server like OBS does."""
        self._window = window
        if not external:
            self.bridge.attach_window(window)
        if not self._want_window:         # unwanted again while it was opening
            self._settle_soon()

    def window_closing(self):
        """The window is going away; by its own X it takes the program with it."""
        if not self._hiding:
            self.bridge.detach_window(self._window)
            self._window = None           # it closes by itself: nothing to destroy
            self.request_stop()

    def _without_webview(self) -> bool:
        """Windows, where its WebView2 does not work: a browser's window."""
        if not platform_compat.IS_WINDOWS:
            return False
        import window_doctor
        return (self.runtime.get("window_way") or window_doctor.current_way()) == window_doctor.BROWSER

    def _run_window(self):
        if not platform_compat.IS_WINDOWS:
            return self._run_browser_window()
        if self._without_webview():
            return self._run_browser_window_windows()
        from overlay_host import open_window
        late = self._services_started
        try:
            open_window(self)             # returns when the window is gone
        except Exception:
            if not late:
                raise
            logger.exception("the window could not be opened")
            with self._mode_lock:
                self._want_window, self._want_server = False, True
                self._open_server()
                self._remember("background")
            return
        finally:
            self.bridge.detach_window(self._window)
            self.runtime.pop("switch_skin", None)
            self._window = None
        if self._saver is not None:
            self._saver.again()               # what opening and closing it took
        with self._mode_lock:
            hidden, self._hiding = self._hiding, False
        if not hidden:
            self.request_stop()

    def _run_browser_window_windows(self):
        """Fed by the server, like OBS: its pages have to be on.  Closing it closes the
        program, as with the window it stands for."""
        import app_window
        import window_doctor
        way = self.runtime.pop("window_way", None)
        self.runtime["window_way_now"] = window_doctor.BROWSER
        with self._mode_lock:
            self._want_server = True
            self._open_server()
        end = "failed"
        try:
            end = app_window.open_window(self)
        finally:
            self._window = None
        with self._mode_lock:
            self._hiding = False
        if end == "browser":
            self.request_stop()
        elif end == "failed" and not self._stopping.is_set():
            window_doctor.browser_ends(self, False)
            with self._mode_lock:
                self._want_window = False
            logger.info("no window could be opened (%s): the overlay opens as a page", way)
            try:
                platform_compat.open_url(self._server.url)
            except Exception:  # noqa: BLE001
                self.open_panel()

    def _run_browser_window(self):
        """Linux (app_window.py).  Closing its own window closes the program,
        like on Windows; closing a browser's window leaves OBS / tosu on."""
        import app_window
        end = "failed"
        try:
            end = app_window.open_window(self)
        finally:
            self._window = None
        with self._mode_lock:
            self._hiding = False
            if end != "hidden":
                self._want_window = False
        if self._saver is not None:
            self._saver.again()
        if end == "closed":
            self.request_stop()
        elif end == "failed" and not self._stopping.is_set():
            # never without a sign of life: the setup page says what is on
            logger.warning("no window could be opened: %s", app_window.window_problem() or "see window.log")
            self.open_panel()

    # ── services ─────────────────────────────────────────────────────────────

    def start_services(self):
        """Audio, engine and game readers: once per run, whatever is shown."""
        if self._services_started:
            return
        self._services_started = True
        bus, stop = self.event_bus, self.stop_event
        headless_host.start_error_reports(
            "window" if self._want_window else "no window", self.chart_state, self.state_lock,
            self.bridge._send_window)
        try:
            from audio_service import AudioService
            audio = AudioService(bus, stop, has_consumers=self._someone_watches)
            audio.start()
            self.runtime["audio"] = audio
        except Exception as exc:  # noqa: BLE001
            logger.warning("AudioService unavailable: %s", exc)
            self.bridge._send_window({"type": "notification",
                                      "message": "Audio visualizer not available in this version"})
        try:
            from course_data import CourseData       # chart timeline for the Course skin
            self.runtime["course_data"] = CourseData(bus)
        except Exception as exc:  # noqa: BLE001
            logger.warning("CourseData unavailable: %s", exc)
        try:
            from live_levels import LiveLevels       # the dan of what has been played (Course skin)
            self.runtime["live_levels"] = LiveLevels(
                bus, engine=lambda: getattr(self.runtime.get("coordinator"), "_active_engine", "isor"))
        except Exception as exc:  # noqa: BLE001
            logger.warning("LiveLevels unavailable: %s", exc)

        from analysis_coordinator import AnalysisCoordinator
        from tosu_source import run as tosu_run
        self.runtime["coordinator"] = AnalysisCoordinator(bus)
        threading.Thread(target=tosu_run, args=(bus, stop), kwargs={"in_game": self._inside_the_game},
                         daemon=True, name="tosu-source").start()
        try:
            try:
                from etterna import run as etterna_run
            except ImportError:
                from etterna.etterna_source import run as etterna_run
            threading.Thread(target=etterna_run, args=(bus, stop), daemon=True,
                             name="etterna-source").start()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Etterna source unavailable: %s", exc)
        try:
            import updater
            updater.get_manager().start_background_check(delay_s=3.5)
        except Exception as exc:  # noqa: BLE001
            logger.debug("background update check unavailable: %s", exc)
        threading.Thread(target=self._keep_tosu_overlay_current, daemon=True,
                         name="tosu-overlay").start()
        threading.Thread(target=self._check_engine, daemon=True, name="engine-check").start()
        try:
            from memory_saver import MemorySaver
            self._saver = MemorySaver(bus, stop, window=lambda: self._window)
            self._saver.start()
        except Exception as exc:  # noqa: BLE001
            logger.debug("memory saver unavailable: %s", exc)
        try:
            from cover_watch import CoverWatch
            CoverWatch(stop, window=lambda: self._window).start()
        except Exception as exc:  # noqa: BLE001
            logger.debug("cover watch unavailable: %s", exc)

    def _check_engine(self):
        """Log what runs here once, for the reports and the setup page."""
        try:
            if platform_compat.move_to_current_engine():
                logger.warning("settings of an older version used the Legacy engine: now ISOR Rewrite")
                coordinator = self.runtime.get("coordinator")
                if coordinator is not None:
                    coordinator.set_engine("isor")
            logger.info("engine check: %s", platform_compat.engine_check())
        except Exception:  # noqa: BLE001
            logger.warning("engine check failed", exc_info=True)

    def _inside_the_game(self) -> bool:
        """tosu's own overlay shows DanOverlay now (osu_clients.py)."""
        server = self._server
        return bool(server is not None and server.pages_on and server.hub.places()["tosu"])

    def _someone_watches(self) -> bool:
        server = self._server
        return self._window is not None or (server is not None and server.pages_on and server.hub.count() > 0)

    def _keep_tosu_overlay_current(self):
        """After an update of this program, the small page it once put in tosu's
        folder is replaced by the new one.  Only where the person installed it,
        and never by a run from source or a second copy on another port."""
        if not getattr(sys, "frozen", False) or self.port != 24051:
            return
        wait_s = 6.0
        while not self.stop_event.wait(wait_s):
            wait_s = 60.0
            try:
                if platform_compat.refresh_tosu_overlay() != "no tosu":
                    return
            except Exception:  # noqa: BLE001
                logger.warning("the tosu overlay could not be updated", exc_info=True)
                return

    # ── run / stop ───────────────────────────────────────────────────────────

    def request_stop(self):
        if self._stopping.is_set():
            return
        self._stopping.set()
        threading.Thread(target=self._shutdown, daemon=True, name="overlay-stop").start()

    def _shutdown(self):
        self._stopping.set()
        import error_report
        error_report.closing()
        platform_compat.force_exit_after(2.0, 0)
        window = self._window

        def coordinator():
            if self.runtime.get("coordinator"):
                self.runtime["coordinator"].shutdown()

        def audio():
            if self.runtime.get("audio"):
                self.runtime["audio"].shutdown()

        def destroy():
            if window is not None:
                window.destroy()
        for step in (self.bridge.shutdown, coordinator, self._close_server, audio,
                     self.stop_event.set, self.event_bus.shutdown, destroy):
            try:
                step()
            except Exception:  # noqa: BLE001
                pass
        self._done.set()
        self._wake.set()

    def run(self, window: bool, server: bool = True, open_panel: bool = False,
            control: bool = True) -> int:
        """Until the window's X, Ctrl+C or the panel's Stop button.  Main thread.

        control: keep the local server up for the setup page even when OBS /
        tosu are off ("The window"); False only for --no-server."""
        self._control = control
        self._want_window, self._want_server = bool(window), bool(server) or not window
        self._open_panel_at_start = open_panel
        if not window or not platform_compat.IS_WINDOWS or self._without_webview():
            if not self._open_server(open_panel):
                print("DanOverlay: port %s is already in use. Is DanOverlay already running?\n"
                      "Use --port to pick another one." % self.port, file=sys.stderr)
                return 2
            self.start_services()
            print("\n  DanOverlay is running%s" % ("" if window else " (no window)"))
            print("  Overlay (OBS browser source / browser): %s" % self._server.url)
            print("  Setup (OBS links, install in tosu):     %s__compat/panel.html" % self._server.url)
            print("  Press Ctrl+C to stop.\n", flush=True)
        platform_compat.install_stop_handlers(self.request_stop)
        try:
            while not self._stopping.is_set():
                if self._want_window:
                    self._run_window()
                else:
                    self._wake.wait(0.5)  # short: Ctrl+C only arrives between waits
                    self._wake.clear()
        except KeyboardInterrupt:
            self.request_stop()
        except Exception:
            self.request_stop()
            raise
        self._done.wait(timeout=1.5)
        return 0

    def first_window_ready(self):
        """The first window exists: start the rest behind it."""
        self.start_services()
        # Failure (port taken) never affects the window.
        if self._want_server:
            with self._mode_lock:
                if self._open_server(self._open_panel_at_start):
                    print("  Control panel: %s__compat/panel.html" % self._server.url, flush=True)
                else:
                    self._want_server = False
        elif self._control:
            with self._mode_lock:
                self._open_server(pages=False)          # "The window": the setup page still answers
