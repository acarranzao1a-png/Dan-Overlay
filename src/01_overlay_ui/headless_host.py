# headless_host.py — DanOverlay without a window (OBS, tosu, any browser).
#
# Same pipeline as the window: tosu_source / etterna_source -> event bus ->
# AnalysisCoordinator -> OverlayBridge.  The bridge has no window here; it
# hands every payload to the local web server, which serves the same skins.
# pywebview is never imported, so this runs on any OS with Python + numpy.

from __future__ import annotations

import json
import logging
import os
import sys
import threading
import time
from pathlib import Path

logger = logging.getLogger(__name__)

_HERE = Path(__file__).resolve().parent
_SRC = _HERE.parent
for _sub in ("", "02_runtime_bridge", "07_model", "01_overlay_ui",
             os.path.join("03_engine_reference", "sr_core")):
    _p = str(_SRC / _sub) if _sub else str(_SRC)
    if _p not in sys.path:
        sys.path.insert(0, _p)

import platform_compat  # noqa: E402


def _resolve(rel: str) -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))) / rel
    return _SRC.parent / rel


def _read_settings() -> dict:
    try:
        path = platform_compat.settings_path()
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        pass
    return {}


def current_skin() -> str:
    return str(_read_settings().get("skin") or platform_compat.DEFAULT_SKIN)


def build_api(bridge, event_bus, chart_state, state_lock, get_coordinator,
              request_stop=None, on_skin_change=None, session=None) -> dict:
    """The calls a page may make, as plain functions (shared by window + server)."""
    from events import NOTIFICATION

    def load_settings() -> str:
        try:
            path = platform_compat.settings_path()
            if path.is_file():
                return path.read_text(encoding="utf-8")
        except Exception as exc:  # noqa: BLE001
            logger.warning("load_settings failed: %s", exc)
        return ""

    def save_settings(data: str) -> None:
        parsed = json.loads(data)  # validate before writing
        path = platform_compat.settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data, encoding="utf-8")
        # The MSD / QSR display preference is re-read at most every 5 s;
        # make the next analysis see the new choice right away.
        try:
            import display_scores
            display_scores._settings_cache["at"] = 0.0
        except Exception:  # noqa: BLE001
            pass
        coordinator = get_coordinator()
        if coordinator is not None:
            if "engine" in parsed:
                coordinator.set_engine(parsed["engine"])
            coordinator.display_setting_changed()
        # Push live visual/skin changes to every open browser/OBS/tosu overlay
        # and to the desktop window if open.
        try:
            bridge._send({"type": "settings_updated", "settings": parsed})
        except Exception:  # noqa: BLE001
            pass
        if on_skin_change is not None and "skin" in parsed:
            try:
                on_skin_change(str(parsed["skin"]))
            except Exception:  # noqa: BLE001
                logger.debug("on_skin_change failed", exc_info=True)

    def want_spectrum(kind="spectrum"):
        # Heartbeat of a page that draws the 128-band spectrum (Pulse skin), or
        # only the bars ("bands")
        from events import SPECTRUM_WANTED
        event_bus.emit(SPECTRUM_WANTED, {"kind": str(kind)})
        return True

    def want_levels(part=True):
        # A play started: the dan of each song of a marathon and, for a page that
        # shows it, the level of the part played
        from events import LEVELS_WANTED
        event_bus.emit(LEVELS_WANTED, {"part": bool(part)})
        return True

    def want_hits(on=True):
        # The live performance is shown (or no longer): Etterna counts the judgements for it
        from events import HITS_WANTED
        event_bus.emit(HITS_WANTED, {"on": bool(on)})
        return True

    def get_skin_dimensions():
        try:
            return json.loads(_resolve("config/skin_dimensions.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return {"skins": {}}

    def check_osu_running():
        return platform_compat.game_running()

    _last_save = [0.0]

    def save_chart(base64_image: str, map_name: str) -> dict:
        now = time.time()
        if now - _last_save[0] < 1.0:
            return {"status": "ok", "message": "Ignored duplicate"}
        _last_save[0] = now
        return bridge.save_chart(base64_image, map_name)

    def on_generate_chart():
        from chart_export import generate_chart_from_state
        result = generate_chart_from_state(chart_state, state_lock=state_lock)
        status = result.get("status")
        message = result.get("message", "")
        payload = result.get("payload")
        if status != "ok" or payload is None:
            if status == "busy":
                event_bus.emit(NOTIFICATION, {"message": message or "Already generating"})
            elif status == "error":
                event_bus.emit(NOTIFICATION, {"message": ("Error: " + message) if message
                                              else "Could not generate image"})
            return {"status": status, "message": message}
        # Over HTTP the payload size is not a problem, so it goes back with
        # the answer to the page that asked (and only to that page).
        return {"status": "ok", "message": "Generando...", "payload": payload}

    def log_js_error(msg: str):
        import error_report
        logger.warning("JS error: %s", msg)
        error_report.record_js(msg)

    def last_report():
        import error_report
        return error_report.last_report()

    def report_action(name: str):
        import error_report
        return error_report.action(str(name))

    def quit_app():
        if request_stop is not None:
            t = threading.Timer(0.3, request_stop)
            t.daemon = True
            t.start()
            return {"status": "stopping"}
        return {"status": "unsupported"}

    def _now():
        """The selected map and its dan, for the control panel."""
        with state_lock:
            info, result = chart_state.get("map_info"), chart_state.get("analysis_result")
        if info is None:
            return None
        out = {"title": info.title, "artist": info.artist, "version": info.version, "mod": info.mod_label or ""}
        if result is not None:
            out["dan"] = " ".join(str(x) for x in (getattr(result, "dan_label", ""), getattr(result, "sublevel", "")) if x)
        return out

    def status():
        return {"platform": platform_compat.platform_tag(),
                "now": _now(),
                "mode": session.mode if session is not None else None,
                "engine": platform_compat._ENGINE_CHECK,
                "game": platform_compat.game_running()}

    # Window / OBS + tosu / both, while running (live_session.py)
    def get_run_mode():
        return session.state() if session is not None else {"can_switch": False}

    def show_window():
        """DanOverlay was opened again while it runs (Linux, main.py)."""
        return session.show_window() if session is not None else {"status": "error"}

    def set_run_mode(mode: str):
        if session is None:
            return {"status": "error", "message": "Not available here."}
        return session.set_mode(str(mode))

    def redraw_window():
        return session.redraw_window() if session is not None else {"status": "error", "message": "Not available here."}

    def open_control_panel():
        if session is None:
            return {"status": "error", "message": "Not available here."}
        return session.open_panel()

    # ── setup page (one-click setup for OBS / tosu / startup) ──────────────
    def get_setup():
        prefs = platform_compat.load_prefs()
        return {
            "platform": platform_compat.platform_tag(),
            "windows": platform_compat.IS_WINDOWS,
            "frozen": bool(getattr(sys, "frozen", False)),
            "start": session.mode if session is not None else prefs["start"],
            "modes": list(session.modes) if session is not None else ["window", "background", "window_only"],
            "open_panel": bool(prefs["open_panel"]),
            "autostart": platform_compat.autostart_enabled(),
            "menu_entry": (not platform_compat.IS_WINDOWS
                           and platform_compat.menu_entry_path().is_file()),
            "tosu": platform_compat.tosu_overlay_status(),
            "welcome": not prefs.get("welcomed_40"),   # "New in 4.0", once
        }

    def welcome_seen():
        platform_compat.save_prefs(welcomed_40=True)
        return True

    def set_pref(key: str, value):
        if key == "start" and value in ("window", "background", "window_only"):
            if session is None:
                platform_compat.save_prefs(start=value)
            else:
                done = session.set_mode(value)        # at once, and for the next start
                if done["status"] != "ok":
                    raise ValueError(done["message"])
        elif key == "open_panel":
            platform_compat.save_prefs(open_panel=bool(value))
        else:
            raise ValueError("unknown preference %r" % key)
        return get_setup()

    def set_autostart(enabled):
        platform_compat.set_autostart(bool(enabled))
        return get_setup()

    def install_tosu():
        result = platform_compat.install_tosu_overlay()
        result["setup"] = get_setup()
        return result

    def add_menu_entry():
        if platform_compat.IS_WINDOWS:
            return {"status": "unsupported"}
        return {"status": "ok", "path": platform_compat.add_menu_entry()}

    # ── the OBS menu (setup page and OBS dock): changes the /obs page live ──
    def get_obs(profile: str = "obs"):
        from web_server import SKIN_PAGES
        dims = get_skin_dimensions().get("skins") or {}
        names = {k: v.get("name", "") for k, v in dims.items()}
        # each format's size, for "set the OBS source to W x H"
        sizes = {k: {name: [lay["viewport"]["w"], lay["viewport"]["h"]]
                     for name, lay in (v.get("layouts") or {}).items() if lay.get("viewport")}
                 for k, v in dims.items()}
        return {"options": platform_compat.obs_options(profile), "choices": platform_compat.OBS_CHOICES,
                "skins": [[k, names.get(k, "")] for k in SKIN_PAGES], "sizes": sizes}

    def set_obs(changes: dict, profile: str = "obs"):
        before = platform_compat.obs_options(profile)
        options = platform_compat.set_obs_options(changes, profile)
        if {k: v for k, v in before.items() if k != "preview"} == \
                {k: v for k, v in options.items() if k != "preview"}:
            return options            # only the setup page's preview switch: OBS stays as it is
        try:
            # the pages of that menu (OBS or tosu) open their address again
            bridge._send({"type": "obs_updated", "obs": options, "profile": profile})
        except Exception:  # noqa: BLE001
            pass
        return options

    def get_stage_size(skin_id: str = ""):
        sizes = platform_compat.load_prefs().get("stage_sizes") or {}
        if not skin_id:
            return sizes
        return sizes.get(str(skin_id))

    def set_stage_size(skin_id: str, spec=None):
        prefs = platform_compat.load_prefs()
        sizes = dict(prefs.get("stage_sizes") or {})
        key = str(skin_id or "")
        if not key:
            # Clear all custom sizes
            sizes = {}
            platform_compat.save_prefs(stage_sizes=sizes)
            try:
                bridge._send({"type": "stage_updated", "skin": "*", "spec": None})
            except Exception:  # noqa: BLE001
                pass
            return sizes
        if spec is None:
            sizes.pop(key, None)
            clean = None
        else:
            mode = str(spec.get("mode", "free")).lower()
            if mode not in ("free", "locked", "fill"):
                mode = "free"
            clean = {"mode": mode}
            raw_w = spec.get("w")
            raw_h = spec.get("h")
            try:
                fw = int(round(float(raw_w))) if raw_w else 0
                fh = int(round(float(raw_h))) if raw_h else 0
            except (TypeError, ValueError):
                fw, fh = 0, 0
            if fw > 0 and fh > 0:
                clean["w"] = max(160, min(7680, fw))
                clean["h"] = max(40, min(4320, fh))
            raw_ls = spec.get("lock_scale")
            if raw_ls is not None:
                try:
                    clean["lock_scale"] = round(max(0.15, min(1.0, float(raw_ls))), 4)
                except (TypeError, ValueError):
                    pass
            raw_tm = spec.get("tosu_mode")
            if isinstance(raw_tm, str) and raw_tm.lower() in ("free", "locked", "fill"):
                clean["tosu_mode"] = raw_tm.lower()
            sizes[key] = clean
        platform_compat.save_prefs(stage_sizes=sizes)
        try:
            bridge._send({"type": "stage_updated", "skin": key, "spec": clean})
        except Exception:  # noqa: BLE001
            pass
        return clean

    # ── auto-updater (GitHub Releases only) ────────────────────────────────
    import updater as _updater
    _upd = _updater.get_manager()
    _upd.set_stop_handler(request_stop)

    def _on_update_event(event_type: str, snap: dict) -> None:
        try:
            if event_type == "update_status":
                bridge._send({"type": "update_status", "update": snap})
            elif event_type == "update_available":
                # The window asks; the pages of OBS and tosu only tell it, for 5 s.
                bridge._send({"type": "update_available", "update": snap})
        except Exception:  # noqa: BLE001
            pass

    _upd.register_listener(_on_update_event)

    def get_update_state():
        return _upd.get_state()

    def check_for_updates(manual: bool = True):
        return _upd.check_for_updates(manual=bool(manual))

    def start_update_download():
        return _upd.start_download_and_install()

    def cancel_update_download():
        return _upd.cancel_download()

    def skip_update_version(version: str = ""):
        return _upd.skip_version(str(version or ""))

    def set_update_prefs(changes: dict):
        return _upd.set_prefs(changes or {})

    def open_release_page(url: str = ""):
        return _upd.open_release_page(str(url or ""))

    return {
        "get_setup": get_setup,
        "set_pref": set_pref,
        "set_autostart": set_autostart,
        "install_tosu": install_tosu,
        "add_menu_entry": add_menu_entry,
        "get_obs": get_obs,
        "set_obs": set_obs,
        "get_stage_size": get_stage_size,
        "set_stage_size": set_stage_size,
        "load_settings": load_settings,
        "save_settings": save_settings,
        "get_skin_dimensions": get_skin_dimensions,
        "want_spectrum": want_spectrum,
        "want_levels": want_levels,
        "want_hits": want_hits,
        "window_size_of": platform_compat.window_size,
        "keep_window_size": platform_compat.keep_window_size,
        "get_map_picture": lambda width=1920, height=1080: bridge.map_picture(width, height),
        "check_osu_running": check_osu_running,
        "save_chart": save_chart,
        "on_generate_chart": on_generate_chart,
        "log_js_error": log_js_error,
        "last_report": last_report,
        "open_error_logs": lambda: __import__("error_report").open_folder(),
        "report_action": report_action,
        "get_update_state": get_update_state,
        "check_for_updates": check_for_updates,
        "start_update_download": start_update_download,
        "cancel_update_download": cancel_update_download,
        "skip_update_version": skip_update_version,
        "set_update_prefs": set_update_prefs,
        "open_release_page": open_release_page,
        "welcome_seen": welcome_seen,
        "get_run_mode": get_run_mode,
        "redraw_window": redraw_window,
        "set_run_mode": set_run_mode, "show_window": show_window,
        "open_control_panel": open_control_panel,
        "quit": quit_app,
        "status": status,
    }


def start_error_reports(mode: str, chart_state: dict, state_lock, notify):
    """Errors of this session go to a file next to the settings (error_report.py)."""
    import error_report

    def context():
        with state_lock:
            info = chart_state.get("map_info")
        out = {"Skin": current_skin()}
        check = platform_compat._ENGINE_CHECK
        if check:
            out["Engine"] = ", ".join("%s=%s" % (k, v) for k, v in check.items())
        if info is not None:
            out["Map"] = "%s - %s [%s] %s x%s" % (info.artist, info.title, info.version,
                                                 info.mod_label or "NM", info.mod_speed)
        return out
    error_report.install(version=platform_compat.APP_VERSION, mode=mode, notify=notify, context=context)


def build_id() -> str:
    """Changes with every version installed, so open pages know to reload."""
    out = platform_compat.APP_VERSION
    if getattr(sys, "frozen", False):
        try:
            out += "-%d" % os.path.getmtime(sys.executable)
        except OSError:
            pass
    return out


def start_web_server(bridge, api: dict, host: str, port: int, open_panel: bool = False):
    """Attach a web server to an existing bridge.  Returns the server or None.

    open_panel: show the setup page in the default browser once it is up.
    """
    from web_server import ClientHub, OverlayWebServer
    hub = ClientHub()
    server = OverlayWebServer(hub, api, bridge.snapshot, host=host, port=port,
                              current_skin=current_skin, obs_options=platform_compat.obs_options,
                              build=build_id())
    if not server.start():
        return None
    bridge.add_sink(hub.broadcast)
    if open_panel:
        try:
            platform_compat.open_url(server.url + "__compat/panel.html")
        except Exception:  # noqa: BLE001
            pass
    try:
        if not platform_compat.load_prefs().get("welcomed"):
            platform_compat.save_prefs(welcomed=True)
    except OSError:
        pass
    return server


def run(host: str = "127.0.0.1", port: int = 24051, open_browser: bool = False) -> int:
    """Run DanOverlay with no window until Ctrl+C or the panel's Stop button."""
    from live_session import LiveSession
    return LiveSession(host, port).run(window=False, open_panel=open_browser)
