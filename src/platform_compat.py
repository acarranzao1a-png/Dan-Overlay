"""platform_compat.py — what differs between Windows and Linux, in one place.

The engine and its binaries are not modified.  On Windows this module changes
nothing at all.  On Linux it only tells the existing code where the Linux builds
of the same binaries are, and where the per-user settings live, by pointing the
module-level paths the engine already exposes at them:

  minacalc_bridge._CLI_PATH      msd       (MinaCalc the engine consumes)
  display_scores._MSD527         msd527    (display only)
  display_scores._QSR            qsr       (display only)
  display_scores._settings_path  same settings file as the rest of the app

Search order for a binary: $DANOVERLAY_BIN_DIR, the PyInstaller bundle, then
tools/bin/<platform>/ in a source checkout.  Nothing is tied to one machine.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"
_REPO = Path(__file__).resolve().parent.parent
_applied = False


APP_VERSION = "4.5.1"
# 4.0's main skin: Course.  A new install starts with it; an older one moves
# to it once (platform_compat.first_start_40), and can pick another after.
DEFAULT_SKIN = "14"
GITHUB_REPO = "acarranzao1a-png/Dan-Overlay"


def platform_tag() -> str:
    import platform
    machine = platform.machine().lower()
    arch = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(machine, machine)
    osname = "windows" if IS_WINDOWS else ("macos" if sys.platform == "darwin" else "linux")
    return "%s-%s" % (osname, arch)


def settings_dir() -> Path:
    """Same rule overlay_host and analysis_coordinator already use."""
    if IS_WINDOWS:
        base = Path(os.environ.get("APPDATA") or Path.home())
    else:
        # ~/.config exactly as overlay_host and analysis_coordinator read it,
        # so the window, the engine and the server share one settings file.
        base = Path.home() / ".config"
    return base / "DanOverlay"


def settings_path() -> Path:
    return settings_dir() / "settings.json"


def _bin_dirs() -> list[Path]:
    dirs = []
    env = os.environ.get("DANOVERLAY_BIN_DIR")
    if env:
        dirs.append(Path(env))
    if getattr(sys, "frozen", False):
        dirs.append(Path(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))))
    dirs.append(_REPO / "tools" / "bin" / platform_tag())
    return dirs


def find_binary(*relative_names: str) -> str | None:
    for d in _bin_dirs():
        for rel in relative_names:
            p = d / rel
            if p.is_file():
                if not IS_WINDOWS and not os.access(p, os.X_OK):
                    try:
                        p.chmod(p.stat().st_mode | 0o111)
                    except OSError:
                        continue
                return str(p)
    return None


def apply() -> dict:
    """Point the engine's binary paths at this platform's builds (no-op on Windows).

    Returns what was resolved, for logging.
    """
    global _applied
    report: dict = {"platform": platform_tag(), "patched": False}
    if IS_WINDOWS or _applied:
        return report
    _applied = True

    for p in (_REPO / "src" / "07_model",):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))

    try:
        import minacalc_bridge
        msd = find_binary("msd")
        if msd:
            minacalc_bridge._CLI_PATH = msd
        report["msd"] = minacalc_bridge._CLI_PATH
    except Exception as exc:  # noqa: BLE001
        report["msd_error"] = str(exc)

    try:
        import display_scores
        m527 = find_binary("msd527")
        if m527:
            display_scores._MSD527 = m527
        # Self-contained Linux build if shipped; otherwise the very same
        # portable qsr.dll the Windows build uses, run by an installed .NET 8
        # runtime (display_scores already falls back to `dotnet qsr.dll`).
        qsr = find_binary("qsr/qsr")
        if not qsr:
            import shutil
            dll = os.path.join(display_scores._bin_dir(), "qsr", "qsr.dll")
            if shutil.which("dotnet") and os.path.isfile(dll):
                qsr = dll
        if qsr:
            display_scores._QSR = qsr
        display_scores._settings_path = lambda: str(settings_path())
        report["msd527"] = display_scores._MSD527 if os.path.isfile(display_scores._MSD527) else None
        report["qsr"] = display_scores._QSR if os.path.isfile(display_scores._QSR) else None
    except Exception as exc:  # noqa: BLE001
        report["display_error"] = str(exc)

    report["patched"] = True
    return report


# ── compatibility preferences (kept apart from overlay.js's settings.json,
#    which overlay.js rewrites as a whole and would drop unknown keys) ─────────

_PREF_DEFAULTS = {
    # 4.0: without the window by default (tosu and OBS show it); the window is
    # one choice away in the setup page and in the overlay's own settings
    # (Linux: with it, tosu has no in-game overlay there)
    "start": "background" if IS_WINDOWS else "window",   # "window" | "background" | "window_only"
    "linux_window_40": False,            # Linux: moved once to starting with the window
    "open_panel": True,      # open the setup page when started without a window
    "welcomed": False,       # the setup page was shown once
    "obs": {},               # what the /obs page shows: {skin, layout, background, scale, show}
    "tosu": {},              # the same for /tosu, the page the tosu overlay shows
    "stage_sizes": {},       # per-skin interactive browser/Interact dimensions: {skin: {mode, w, h}}
    "window_sizes": {},      # the size the window was left at in each skin: {skin: [w, h, zoom]}
    "update_auto_check": True,           # check GitHub Releases silently on startup
    "update_include_prereleases": False, # also check GitHub prereleases (Preview / Beta)
    "update_skipped_version": "",        # version tag the user chose to skip
    "engine_reset_40": False,            # settings of 3.x moved to the 4.0 engine once
    "skin_40": False,                    # moved to the Course skin once, on the first 4.0 start
    "window_draw": "cpu",                # how the window is drawn (window_doctor.py)
    "window_draw_for": "",               # and the version it was seen working in
    "welcomed_40": False,                # the setup page showed "New in 4.0"
}


def prefs_path() -> Path:
    return settings_dir() / "compat.json"


def load_prefs() -> dict:
    import json
    prefs = dict(_PREF_DEFAULTS)
    try:
        data = json.loads(prefs_path().read_text(encoding="utf-8"))
        if isinstance(data, dict):
            prefs.update({k: v for k, v in data.items() if k in _PREF_DEFAULTS})
    except (OSError, ValueError):
        pass
    if prefs.get("start") not in ("window", "background", "window_only"):
        prefs["start"] = _PREF_DEFAULTS["start"]
    if not isinstance(prefs.get("stage_sizes"), dict):
        prefs["stage_sizes"] = {}
    if not isinstance(prefs.get("window_sizes"), dict):
        prefs["window_sizes"] = {}
    for profile in MENU_PROFILES:
        if not isinstance(prefs.get(profile), dict):
            prefs[profile] = {}
    return prefs


OBS_CHOICES = {
    "background": ("text", "map"),      # "transparent" of older versions reads as text
    "layout": ("default", "expanded", "simplified", "compact"),
    "scale": ("locked", "fill"),        # Locked / Free; the "free" (exact) of before reads as Locked
    "show": ("always", "select", "play"),   # always / song select and playing / only while playing
}
# Two menus with the same choices: the OBS source (/obs) and the tosu overlay (/tosu)
MENU_PROFILES = ("obs", "tosu")


def obs_options(profile: str = "obs") -> dict:
    """One menu's choices (OBS or tosu), always complete and valid."""
    profile = profile if profile in MENU_PROFILES else "obs"
    saved = load_prefs()[profile]
    skin = str(saved.get("skin") or "app")
    out = {"skin": skin if skin.isdigit() else "app"}
    for key, choices in OBS_CHOICES.items():
        out[key] = saved.get(key) if saved.get(key) in choices else choices[0]
    out["preview"] = saved.get("preview") == "on"
    return out


def set_obs_options(changes: dict, profile: str = "obs") -> dict:
    profile = profile if profile in MENU_PROFILES else "obs"
    merged = {**obs_options(profile), **{k: v for k, v in dict(changes or {}).items()
                                         if k == "skin" or k in OBS_CHOICES}}
    if "preview" in (changes or {}):
        merged["preview"] = bool(changes["preview"])
    merged["preview"] = "on" if merged.get("preview") else "off"
    save_prefs(**{profile: {k: str(v) for k, v in merged.items()}})
    return obs_options(profile)


def save_prefs(**changes) -> dict:
    import json
    prefs = load_prefs()
    prefs.update({k: v for k, v in changes.items() if k in _PREF_DEFAULTS})
    path = prefs_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(prefs, indent=2), encoding="utf-8")
    return prefs


def window_size(skin) -> list:
    """The size the window was left at in a skin, in the page's pixels, and its zoom; [] if none."""
    size = load_prefs()["window_sizes"].get(str(skin))
    try:
        w, h, zoom = (float(v) for v in size)
        return [round(w), round(h), zoom] if 30 <= w <= 20000 and 30 <= h <= 20000 and 0.1 <= zoom <= 20 else []
    except (TypeError, ValueError):
        return []


def keep_window_size(skin, w=0, h=0, zoom=1) -> bool:
    """Remembers it for the next start; without a size, the skin opens at its own again."""
    sizes = dict(load_prefs()["window_sizes"])
    before = dict(sizes)
    if w and h:
        sizes[str(skin)] = [round(float(w)), round(float(h)), round(float(zoom), 4)]
    else:
        sizes.pop(str(skin), None)
    if sizes != before:
        save_prefs(window_sizes=sizes)
    return True


def first_start_40() -> bool:
    """Once, on the first start of 4.0: the overlay starts with Course, the
    new main skin, also for someone who used another one before."""
    import json
    if load_prefs().get("skin_40"):
        return False
    changed = False
    path = settings_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
        if isinstance(data, dict) and str(data.get("skin", DEFAULT_SKIN)) != DEFAULT_SKIN:
            data["skin"] = DEFAULT_SKIN
            path.write_text(json.dumps(data), encoding="utf-8")
            changed = True
    except (OSError, ValueError):
        pass
    try:
        save_prefs(skin_40=True)
    except OSError:
        pass
    return changed


def first_linux_window() -> bool:
    """Once, on Linux: copies that started without a window, the only choice
    there was, start with it now that the program has one of its own."""
    if IS_WINDOWS:
        return False
    prefs = load_prefs()
    if prefs.get("linux_window_40"):
        return False
    moved = prefs.get("start") == "background"
    try:
        save_prefs(linux_window_40=True, **({"start": "window"} if moved else {}))
    except OSError:
        pass
    return moved


# ── the engine that runs, on this computer ───────────────────────────────────

def move_to_current_engine() -> bool:
    """Once, on the first start of 4.0: settings written by 3.x that chose the
    old "legacy" engine move to ISOR Rewrite, the engine 4.0 is made for.
    Choosing Legacy again afterwards is respected."""
    import json
    if load_prefs().get("engine_reset_40"):
        return False
    changed = False
    path = settings_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
        if isinstance(data, dict) and str(data.get("engine", "isor")).lower() != "isor":
            data["engine"] = "isor"
            path.write_text(json.dumps(data), encoding="utf-8")
            changed = True
    except (OSError, ValueError):
        pass
    try:
        save_prefs(engine_reset_40=True)
    except OSError:
        pass
    return changed


_ENGINE_CHECK: dict | None = None


def engine_check(refresh: bool = False) -> dict:
    """What actually runs here: the same exe can show other numbers on another
    computer only if one of these differs.  Cheap (well under a second)."""
    global _ENGINE_CHECK
    if _ENGINE_CHECK is not None and not refresh:
        return _ENGINE_CHECK
    import json
    import subprocess
    out: dict = {"version": APP_VERSION, "engine": "isor"}
    try:
        data = json.loads(settings_path().read_text(encoding="utf-8"))
        out["engine"] = str(data.get("engine", "isor") or "isor").lower()
    except (OSError, ValueError, AttributeError):
        pass
    no_window = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if IS_WINDOWS else {}
    try:
        import isor_engine
        model = isor_engine._resolve_model_path()
        out["model"] = os.path.isfile(model)
        from isor_core.native_bridge import has_native_core
        out["native"] = bool(has_native_core())
    except Exception as exc:  # noqa: BLE001
        out["model"] = False
        out["native"] = False
        out["isor_error"] = str(exc)[:200]
    # ISOR has a model of its own for 7K; without it those maps go to Legacy
    try:
        import isor_7k_engine
        out["model_7k"] = isor_7k_engine.warmup()
    except Exception:  # noqa: BLE001
        out["model_7k"] = False
    try:
        import minacalc_bridge
        msd = minacalc_bridge._CLI_PATH
        out["msd"] = False
        if msd:
            sample = b'[{"notes":1,"time":0.0},{"notes":2,"time":0.1},{"notes":4,"time":0.2},{"notes":8,"time":0.3}]'
            res = subprocess.run([msd], input=sample, capture_output=True, timeout=15, **no_window)
            out["msd"] = res.returncode == 0 and b"overall" in res.stdout
    except Exception as exc:  # noqa: BLE001
        out["msd"] = False
        out["msd_error"] = str(exc)[:200]
    try:
        import display_scores
        out["msd527"] = os.path.isfile(display_scores._MSD527)
        qsr = display_scores._QSR
        out["qsr"] = os.path.isfile(qsr) and (not IS_WINDOWS or _dotnet8_installed() or _self_contained(qsr))
    except Exception:  # noqa: BLE001
        out["msd527"] = out["qsr"] = False
    out["ok"] = bool(out["engine"] == "isor" and out.get("model") and out.get("msd"))
    _ENGINE_CHECK = out
    return out


def _self_contained(qsr_path: str) -> bool:
    return os.path.isfile(os.path.join(os.path.dirname(qsr_path), "coreclr.dll"))


def _dotnet8_installed() -> bool:
    roots = [os.environ.get("DOTNET_ROOT", ""),
             os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "dotnet"),
             os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "dotnet")]
    for root in roots:
        folder = os.path.join(root, "shared", "Microsoft.NETCore.App") if root else ""
        try:
            if folder and any(name.split(".")[0] in ("8", "9", "10") for name in os.listdir(folder)):
                return True
        except OSError:
            continue
    return False


# ── programs of the system, started from this one ───────────────────────────

def system_env() -> dict:
    """The environment for a program that is not ours (a browser, xdg-open).
    The one-file Linux build runs with its own libraries first in line; a
    browser that inherits that loads the wrong ones and may not open at all."""
    env = os.environ.copy()
    if IS_WINDOWS or not getattr(sys, "frozen", False):
        return env
    original = env.pop("LD_LIBRARY_PATH_ORIG", None)
    if original:
        env["LD_LIBRARY_PATH"] = original
    else:
        env.pop("LD_LIBRARY_PATH", None)
    for key in [k for k in env if k.startswith("_PYI_") or k == "_MEIPASS2"]:
        env.pop(key)
    return env


def open_url(target: str) -> None:
    """Open an address (or a folder) with the program the person uses for it."""
    import webbrowser
    if IS_WINDOWS or not getattr(sys, "frozen", False):
        webbrowser.open(target)
        return

    def go():
        import shutil
        import subprocess
        chosen = [c for c in os.environ.get("BROWSER", "").split(os.pathsep)[:1] if c]
        for cmd in chosen + ["xdg-open", "gio open", "x-www-browser", "firefox", "google-chrome",
                             "chromium", "brave-browser", "microsoft-edge"]:
            parts = cmd.split()
            if not shutil.which(parts[0]):
                continue
            try:
                proc = subprocess.Popen(parts + [target], env=system_env(), stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        start_new_session=True)
                if proc.wait(timeout=6) == 0:
                    return
            except subprocess.TimeoutExpired:
                return                    # still running: it is the browser itself
            except OSError:
                continue
        logging.getLogger(__name__).warning("no browser could be opened for %s", target)
    import logging
    import threading
    threading.Thread(target=go, daemon=True, name="open-url").start()


# ── how to launch this very program again (autostart, menu entry) ────────────

def launch_command() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable]
    main = Path(__file__).resolve().parent / "01_overlay_ui" / "main.py"
    exe = sys.executable
    if IS_WINDOWS:
        # pythonw.exe: no console window at login
        alt = Path(exe).with_name("pythonw.exe")
        if alt.is_file():
            exe = str(alt)
    return [exe, str(main)]


def _quote_cmd(parts: list[str]) -> str:
    return " ".join('"%s"' % p if (" " in p or not p) else p for p in parts)


_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_APP_ID = "DanOverlay"


def _autostart_desktop() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    return base / "autostart" / "danoverlay.desktop"


def autostart_enabled() -> bool:
    if IS_WINDOWS:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
                winreg.QueryValueEx(key, _APP_ID)
            return True
        except OSError:
            return False
    return _autostart_desktop().is_file()


def autostart_file() -> Path | None:
    """The program that starts when the user logs in, if that is on."""
    if IS_WINDOWS:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
                command = str(winreg.QueryValueEx(key, _APP_ID)[0])
        except OSError:
            return None
    else:
        path = _autostart_desktop()
        lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
        command = next((line[5:] for line in lines if line.startswith("Exec=")), "")
    command = command.strip()
    if command.startswith('"'):
        command = command[1:].split('"', 1)[0]
    else:
        command = command.split(" --", 1)[0]
    return Path(command) if command else None


def set_autostart(enabled: bool) -> bool:
    """Start (or stop starting) DanOverlay when the user logs in."""
    cmd = launch_command() + ["--autostart"]
    if IS_WINDOWS:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            if enabled:
                winreg.SetValueEx(key, _APP_ID, 0, winreg.REG_SZ, _quote_cmd(cmd))
            else:
                try:
                    winreg.DeleteValue(key, _APP_ID)
                except OSError:
                    pass
        return autostart_enabled()
    path = _autostart_desktop()
    if enabled:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_desktop_entry(cmd), encoding="utf-8")
    elif path.is_file():
        path.unlink()
    return autostart_enabled()


def _icon_png() -> str:
    """A PNG of the app icon in the user's icon folder (Linux menus need one)."""
    dest = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")) \
        / "icons" / "hicolor" / "256x256" / "apps" / "danoverlay.png"
    if dest.is_file():
        return str(dest)
    try:
        from PIL import Image
        base = Path(getattr(sys, "_MEIPASS", "")) if getattr(sys, "frozen", False) \
            else Path(__file__).resolve().parent / "01_overlay_ui"
        ico = base / "web" / "logo.ico"
        dest.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(ico) as im:
            im.save(dest, format="PNG")
        return str(dest)
    except Exception:  # noqa: BLE001
        return "applications-games"


def _desktop_entry(cmd: list[str]) -> str:
    exec_line = " ".join('"%s"' % p.replace('"', '\\"') for p in cmd)
    return ("[Desktop Entry]\nType=Application\nName=DanOverlay\n"
            "Comment=Dan estimation overlay for osu!mania and Etterna (OBS, tosu, browser)\n"
            "Exec=%s\nIcon=%s\nTerminal=false\nCategories=Game;\nStartupWMClass=DanOverlay\n"
            % (exec_line, _icon_png()))


def menu_entry_path() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
    return base / "applications" / "danoverlay.desktop"


def add_menu_entry() -> str:
    """Linux: list DanOverlay in the applications menu (pointing at this file)."""
    path = menu_entry_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_desktop_entry(launch_command()), encoding="utf-8")
    return str(path)


# ── tosu: where its overlays live ────────────────────────────────────────────

def _read_env_value(env_file: Path, key: str) -> str | None:
    try:
        for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if line.startswith(key + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass
    return None


def _tosu_exe_windows() -> str | None:
    """Full path of a running tosu.exe, through the Win32 API (no console)."""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]

    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.OpenProcess.restype = wintypes.HANDLE
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)
    if not snap or snap == wintypes.HANDLE(-1).value:
        return None
    pid = None
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        ok = k32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            if entry.szExeFile.lower().startswith("tosu") and entry.szExeFile.lower().endswith(".exe"):
                pid = entry.th32ProcessID
                break
            ok = k32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        k32.CloseHandle(snap)
    if pid is None:
        return None
    handle = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        buf = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(buf))
        if k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return buf.value
    finally:
        k32.CloseHandle(handle)
    return None


def _tosu_dir_linux() -> Path | None:
    """Find a running tosu binary's folder via /proc (for portable installs)."""
    proc = Path("/proc")
    if not proc.is_dir():
        return None
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            comm = (entry / "comm").read_text(errors="ignore").strip().lower()
            if comm == "tosu" or comm.startswith("tosu-"):
                return (entry / "exe").resolve().parent
        except OSError:
            continue
    return None


def tosu_static_dir() -> tuple[Path | None, str]:
    """tosu's overlay folder, using tosu's own rules.  (path, how it was found).

    Windows: next to the running tosu.exe (tosu.env STATIC_FOLDER_PATH, else
    ./static).  Linux: ~/.config/tosu/tosu.env, else ~/.local/share/tosu/static,
    or the folder of a running tosu process.
    """
    if IS_WINDOWS:
        exe = _tosu_exe_windows()
        if not exe:
            return None, "tosu is not running: open tosu and try again"
        program = Path(exe).parent
        config_dir, data_dir = program, program
    else:
        config_dir = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")) / "tosu"
        data_dir = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")) / "tosu"
        if not config_dir.is_dir() and not data_dir.is_dir():
            running_dir = _tosu_dir_linux()
            if running_dir:
                config_dir, data_dir = running_dir, running_dir
            else:
                return None, "tosu was not found (run tosu once first)"
    value = _read_env_value(config_dir / "tosu.env", "STATIC_FOLDER_PATH")
    if not value or value.lower() in ("./static", ".\\static"):
        return data_dir / "static", "default"
    p = Path(value)
    return (p if p.is_absolute() else (data_dir / p)).resolve(), "tosu.env"


def _overlay_version(folder: Path, key: str = "version") -> str | None:
    """Version: the program's, as tosu's list shows it.  Page: which page it is,
    one more each time the page itself changes (tosu does not show it)."""
    meta = folder / "metadata.txt"
    for line in (meta.read_text(encoding="utf-8", errors="ignore").splitlines()
                 if meta.is_file() else []):
        if line.lower().startswith(key + ":"):
            return line.split(":", 1)[1].strip()
    return None


def bundled_tosu_overlay() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))) / "tosu_overlay" / "DanOverlay"
    return _REPO / "tosu_overlay" / "DanOverlay"


def tosu_overlay_status() -> dict:
    static, how = tosu_static_dir()
    bundled = bundled_tosu_overlay()
    out = {"found": static is not None, "detail": how,
           "static": str(static) if static else None,
           "bundled_version": _overlay_version(bundled), "installed_version": None}
    if static is not None:
        out["installed_version"] = _overlay_version(static / "DanOverlay")
    exe = _tosu_exe_windows() if IS_WINDOWS and static is not None else None
    if exe:             # its in-game overlay on or off; None when tosu.env does not say
        value = _read_env_value(Path(exe).parent / "tosu.env", "ENABLE_INGAME_OVERLAY")
        out["ingame"] = None if value is None else value.lower() == "true"
    return out


def install_tosu_overlay() -> dict:
    """Copy the loader overlay into tosu's static folder (overwriting its files)."""
    import shutil
    static, how = tosu_static_dir()
    if static is None:
        return {"status": "error", "message": how}
    src = bundled_tosu_overlay()
    if not (src / "index.html").is_file():
        return {"status": "error", "message": "the tosu overlay is missing from this build"}
    dest = static / "DanOverlay"
    dest.mkdir(parents=True, exist_ok=True)
    for f in src.iterdir():
        if f.is_file():
            shutil.copy2(f, dest / f.name)
    return {"status": "ok", "path": str(dest), "version": _overlay_version(dest)}


def refresh_tosu_overlay() -> str:
    """Bring the page inside tosu's folder up to date, if it was installed there.

    tosu keeps the person's choices for it in its own `settings` folder, so
    nothing they set is lost.  A newer page than ours is left alone."""
    static, _how = tosu_static_dir()
    if static is None:
        return "no tosu"
    src, dest = bundled_tosu_overlay(), static / "DanOverlay"
    if not (src / "index.html").is_file() or not (dest / "index.html").is_file():
        return "not installed"

    def number(folder: Path) -> int:            # the betas had none: they were up to "Version: 4.0.7"
        found = re.search(r"\d+", _overlay_version(folder, "page") or "0")
        return int(found.group()) if found else 0
    if number(dest) > number(src):
        return "newer"
    if all((dest / f.name).is_file() and (dest / f.name).read_bytes() == f.read_bytes()
           for f in src.iterdir() if f.is_file()):
        return "current"
    return "updated" if install_tosu_overlay()["status"] == "ok" else "failed"


# ── processes ────────────────────────────────────────────────────────────────

_PROC_CACHE_TTL = 2.5
_proc_cache_lock = None
_proc_cache_at = 0.0
_proc_cache_names: set[str] = set()


def win32_processes() -> list[tuple[str, int, int]] | None:
    """(name, pid, parent) of what is running, in-process via Win32 Toolhelp32 (~0.3 ms, zero subprocess)."""
    try:
        import ctypes
        import ctypes.wintypes as wt

        TH32CS_SNAPPROCESS = 0x00000002
        INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wt.DWORD),
                ("cntUsage", wt.DWORD),
                ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wt.DWORD),
                ("cntThreads", wt.DWORD),
                ("th32ParentProcessID", wt.DWORD),
                ("pcPriClassBase", wt.LONG),
                ("dwFlags", wt.DWORD),
                ("szExeFile", wt.WCHAR * 260),
            ]

        k32 = ctypes.windll.kernel32
        k32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
        k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
        k32.Process32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        k32.Process32FirstW.restype = wt.BOOL
        k32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        k32.Process32NextW.restype = wt.BOOL
        k32.CloseHandle.argtypes = [wt.HANDLE]
        k32.CloseHandle.restype = wt.BOOL

        snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if not snap or snap == INVALID_HANDLE_VALUE:
            return None
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            found = []
            if k32.Process32FirstW(snap, ctypes.byref(entry)):
                while True:
                    if entry.szExeFile:
                        found.append((entry.szExeFile.lower(), entry.th32ProcessID, entry.th32ParentProcessID))
                    if not k32.Process32NextW(snap, ctypes.byref(entry)):
                        break
            return found
        finally:
            k32.CloseHandle(snap)
    except Exception:  # noqa: BLE001
        return None


def running_process_names() -> set[str]:
    """Lower-case executable names of running processes, on any OS (cached 2.5s)."""
    global _proc_cache_lock, _proc_cache_at, _proc_cache_names
    import threading
    import time

    if _proc_cache_lock is None:
        _proc_cache_lock = threading.Lock()
    now = time.monotonic()
    with _proc_cache_lock:
        if _proc_cache_names and (now - _proc_cache_at) < _PROC_CACHE_TTL:
            return set(_proc_cache_names)

    names: set[str] = set()
    if IS_WINDOWS:
        found = win32_processes()
        if found is not None:
            names = {name for name, _pid, _parent in found}
        else:
            try:
                out = subprocess.run(["tasklist", "/NH", "/FO", "CSV"], capture_output=True,
                                     text=True, timeout=3,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
                for line in out.splitlines():
                    if line.startswith('"'):
                        names.add(line.split('","', 1)[0].strip('"').lower())
            except Exception:  # noqa: BLE001
                pass
    else:
        proc = Path("/proc")
        if proc.is_dir():
            for entry in proc.iterdir():
                if not entry.name.isdigit():
                    continue
                try:
                    comm = (entry / "comm").read_text(errors="ignore").strip().lower()
                    if comm:
                        names.add(comm)
                    # Wine/Proton games show up as e.g. "osu!.exe" in cmdline only.
                    cmd = (entry / "cmdline").read_bytes().split(b"\0")[0]
                    if cmd:
                        names.add(os.path.basename(cmd.decode(errors="ignore").replace("\\", "/")).lower())
                except OSError:
                    continue
        else:
            try:  # macOS / BSD
                out = subprocess.run(["ps", "-A", "-o", "comm="], capture_output=True, text=True, timeout=3).stdout
                names = {os.path.basename(x.strip()).lower() for x in out.splitlines() if x.strip()}
            except Exception:  # noqa: BLE001
                pass

    with _proc_cache_lock:
        _proc_cache_names = set(names)
        _proc_cache_at = time.monotonic()
    return names


def game_running() -> dict:
    # Test aid for tools/compat/mock_tosu.py: pretend the game is open.
    fake = os.environ.get("DANOVERLAY_FAKE_GAME", "").lower()
    if fake in ("osu", "etterna"):
        return {"osu": fake == "osu", "etterna": fake == "etterna", "running": True}
    names = running_process_names()
    osu = any(n in names for n in ("osu!.exe", "osu.exe", "osu!", "osu!.app", "osu"))
    etterna = any(n.startswith(("etterna", "stepmania")) for n in names)
    return {"osu": osu, "etterna": etterna, "running": osu or etterna}


# ── clean console / signal shutdown ──────────────────────────────────────────

_CTRL_HANDLER_REFS: list = []
_CTRL_DISPATCH_FIRED = None
_EXIT_WATCHDOG_STARTED = False


def force_exit_after(delay_s: float = 2.0, code: int = 0) -> None:
    """Exit the process via os._exit if normal teardown wedges (e.g. CLR/pools)."""
    global _EXIT_WATCHDOG_STARTED
    import threading
    if _EXIT_WATCHDOG_STARTED:
        return
    _EXIT_WATCHDOG_STARTED = True

    def _watchdog():
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass
        os._exit(code)

    t = threading.Timer(max(0.1, float(delay_s)), _watchdog)
    t.daemon = True
    t.start()


def install_stop_handlers(on_stop) -> None:
    """Register signal and Win32 console-ctrl handlers that trigger *on_stop*.

    Safe to call multiple times and from any thread: later calls refresh the
    Win32 SetConsoleCtrlHandler registration above any handler added by .NET
    or EdgeWebView2 during startup, and re-enable CTRL_C_EVENT if WebView2
    masked it with SetConsoleCtrlHandler(NULL, TRUE).
    """
    global _CTRL_DISPATCH_FIRED
    import signal
    import threading

    if _CTRL_DISPATCH_FIRED is None:
        _CTRL_DISPATCH_FIRED = threading.Event()
    fired = _CTRL_DISPATCH_FIRED

    def _dispatch():
        if fired.is_set():
            return
        fired.set()
        try:
            on_stop()
        except Exception:  # noqa: BLE001
            pass

    if threading.current_thread() is threading.main_thread():
        def _sig_handler(_signum, _frame):
            threading.Thread(target=_dispatch, daemon=True, name="sig-stop").start()

        for sig_name in ("SIGINT", "SIGTERM", "SIGBREAK"):
            sig = getattr(signal, sig_name, None)
            if sig is not None:
                try:
                    signal.signal(sig, _sig_handler)
                except (OSError, ValueError):
                    pass

    if IS_WINDOWS:
        try:
            import ctypes
            import ctypes.wintypes as wt

            HandlerRoutine = ctypes.WINFUNCTYPE(wt.BOOL, wt.DWORD)
            k32 = ctypes.windll.kernel32
            k32.SetConsoleCtrlHandler.argtypes = [ctypes.c_void_p, wt.BOOL]
            k32.SetConsoleCtrlHandler.restype = wt.BOOL

            # Unmask CTRL_C_EVENT in case WinForms/WebView2 called SetConsoleCtrlHandler(NULL, TRUE)
            k32.SetConsoleCtrlHandler(None, False)

            for prev in _CTRL_HANDLER_REFS:
                try:
                    k32.SetConsoleCtrlHandler(ctypes.cast(prev, ctypes.c_void_p), False)
                except Exception:
                    pass
            _CTRL_HANDLER_REFS.clear()

            @HandlerRoutine
            def _win_ctrl_handler(ctrl_type):
                # CTRL_C_EVENT (0), CTRL_BREAK_EVENT (1), CTRL_CLOSE_EVENT (2)
                if ctrl_type in (0, 1, 2):
                    threading.Thread(target=_dispatch, daemon=True, name="ctrl-stop").start()
                    return True
                return False

            if k32.SetConsoleCtrlHandler(ctypes.cast(_win_ctrl_handler, ctypes.c_void_p), True):
                _CTRL_HANDLER_REFS.append(_win_ctrl_handler)
        except Exception:  # noqa: BLE001
            pass
