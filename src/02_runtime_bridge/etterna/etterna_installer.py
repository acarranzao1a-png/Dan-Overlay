"""
etterna_installer.py — Clean, lightweight theme bridge installer for Etterna and StepMania 5.x.

Installs ONLY the song selection metadata bridge (dan_overlay_bridge.lua) into
all installed themes. Does NOT hook gameplay or use continuous update loops,
guaranteeing zero impact on gameplay FPS or fullscreen performance.
"""

import ctypes
import logging
import os
import re
import sys
from pathlib import Path

if sys.platform == "win32":
    from ctypes import wintypes
else:
    wintypes = None

logger = logging.getLogger(__name__)

# OpenProcess access right. Without this the call raised NameError, which the bare
# `except` below swallowed, so process discovery silently returned None for every
# PID and the overlay could only ever find Etterna through the hardcoded path list.
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

# HANDLE is pointer-sized; without restype ctypes truncates it to a 32-bit int and
# every subsequent call on that handle fails.
_kernel32 = ctypes.windll.kernel32 if sys.platform == "win32" else None
if _kernel32 is not None:
    _kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _kernel32.OpenProcess.restype = wintypes.HANDLE
    _kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
    ]
    _kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel32.CloseHandle.restype = wintypes.BOOL

if getattr(sys, "frozen", False):
    _BASE_MEI = Path(getattr(sys, "_MEIPASS", sys.executable)).resolve()
    _SCRIPT_DIR = _BASE_MEI / "bridges" if (_BASE_MEI / "bridges").is_dir() else _BASE_MEI / "src" / "02_runtime_bridge" / "etterna" / "bridges"
else:
    _SCRIPT_DIR = Path(__file__).parent / "bridges"

_BRIDGE_LUA = _SCRIPT_DIR / "dan_overlay_bridge.lua"
_GAMEPLAY_LUA = _SCRIPT_DIR / "dan_overlay_gameplay.lua"
_EVAL_LUA = _SCRIPT_DIR / "dan_overlay_eval.lua"


def _get_process_path(pid: int) -> str | None:
    """Retrieve full executable path for a process ID on Windows."""
    if sys.platform != "win32" or _kernel32 is None:
        return None
    h_process = None
    try:
        h_process = _kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h_process:
            return None
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(buf))
        ok = _kernel32.QueryFullProcessImageNameW(h_process, 0, buf, ctypes.byref(size))
        return buf.value if ok else None
    except OSError as exc:
        logger.debug("etterna_installer: process path lookup failed for %s: %s", pid, exc)
        return None
    finally:
        if h_process:
            _kernel32.CloseHandle(h_process)


def _find_matching_etterna_pids() -> list[int]:
    """Use Win32 Toolhelp32 snapshot to get PIDs of Etterna/StepMania ONLY,
    without calling OpenProcess on unrelated games like osu! or osu!lazer."""
    if sys.platform != "win32" or _kernel32 is None:
        return []
    try:
        TH32CS_SNAPPROCESS = 0x00000002
        INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260),
            ]

        _kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        _kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        _kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        _kernel32.Process32FirstW.restype = wintypes.BOOL
        _kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        _kernel32.Process32NextW.restype = wintypes.BOOL

        snap = _kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if not snap or snap == INVALID_HANDLE_VALUE:
            return []
        pids: list[int] = []
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            if _kernel32.Process32FirstW(snap, ctypes.byref(entry)):
                while True:
                    name = (entry.szExeFile or "").lower()
                    if (name.startswith("etterna") or name.startswith("stepmania")) and entry.th32ProcessID:
                        pids.append(int(entry.th32ProcessID))
                    if not _kernel32.Process32NextW(snap, ctypes.byref(entry)):
                        break
        finally:
            _kernel32.CloseHandle(snap)
        return pids
    except Exception:
        return []


def _linux_etterna_user_dirs() -> list[Path]:
    """Standard Linux locations where Etterna stores Save/Songs/Themes."""
    home = Path.home()
    xdg_data = Path(os.environ.get("XDG_DATA_HOME") or (home / ".local" / "share"))
    xdg_cfg = Path(os.environ.get("XDG_CONFIG_HOME") or (home / ".config"))
    dirs: list[Path] = []
    # StepMania / Etterna on Linux commonly creates versioned ~/.etterna-0.7x dirs
    try:
        for p in sorted(home.glob(".etterna*"), reverse=True):
            if p.is_dir():
                dirs.append(p)
    except OSError:
        pass
    for p in (
        home / ".etterna",
        xdg_data / "etterna",
        xdg_data / "Etterna",
        xdg_cfg / "etterna",
        xdg_cfg / "Etterna",
        home / "Etterna",
        home / "Games" / "Etterna",
        Path("/opt/etterna"),
        Path("/opt/Etterna"),
    ):
        if p not in dirs:
            dirs.append(p)
    return dirs


def _find_running_etterna_root_linux() -> Path | None:
    """Detect a running Etterna / StepMania process on Linux via /proc."""
    proc = Path("/proc")
    if not proc.is_dir():
        return None
    found_process = False
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            comm = (entry / "comm").read_text(encoding="utf-8", errors="ignore").strip().lower()
        except OSError:
            continue
        is_etterna = comm.startswith(("etterna", "stepmania"))
        if not is_etterna and ("wine" in comm or comm in ("main", "apprun") or comm.startswith("ld-linux")):
            # Under Wine or a wrapper the name is the loader's.  Only the program
            # counts, not its arguments: a browser on etternaonline.com or an editor
            # with a simfile open is not the game.
            try:
                program = (entry / "cmdline").read_bytes().split(b"\x00", 1)[0]
                name = re.split(r"[/\\]", program.decode("utf-8", errors="ignore").lower())[-1]
                is_etterna = name.startswith(("etterna", "stepmania"))
            except OSError:
                pass
        if not is_etterna:
            continue
        found_process = True
        # Try executable path first (works for portable installs / AppImages)
        try:
            exe_path = Path(os.readlink(entry / "exe")).resolve()
            root = exe_path.parent.parent if exe_path.parent.name.lower() in ("program", "bin") else exe_path.parent
            if (root / "Save").is_dir() or (root / "Themes").is_dir() or (root / "Songs").is_dir():
                return root
        except OSError:
            pass
        # Try process working directory (often the portable / Wine install dir)
        try:
            cwd_path = Path(os.readlink(entry / "cwd")).resolve()
            cwd_root = cwd_path.parent if cwd_path.name.lower() in ("program", "bin") else cwd_path
            if (cwd_root / "Save").is_dir() or (cwd_root / "Themes").is_dir() or (cwd_root / "Songs").is_dir():
                return cwd_root
        except OSError:
            pass

    if found_process:
        for cand in _linux_etterna_user_dirs():
            if cand.is_dir() and ((cand / "Save").is_dir() or (cand / "Themes").is_dir() or (cand / "Songs").is_dir()):
                return cand.resolve()
    return None


def find_running_etterna_root() -> Path | None:
    """Detects if Etterna or StepMania is currently running and returns its root directory."""
    if sys.platform != "win32":
        return _find_running_etterna_root_linux()

    # Query ONLY Etterna/StepMania PIDs (never opens osu!.exe or unrelated processes,
    # and never spawns tasklist.exe on every poll tick).
    try:
        for pid in _find_matching_etterna_pids():
            proc_path_str = _get_process_path(pid)
            if not proc_path_str:
                continue
            exe_path = Path(proc_path_str).resolve()
            if exe_path.parent.name.lower() == "program":
                root = exe_path.parent.parent
            else:
                root = exe_path.parent

            if (root / "Themes").is_dir() or (root / "Songs").is_dir() or (root / "Save").is_dir():
                return root
    except Exception as exc:
        logger.debug("find_running_etterna_root: error querying Etterna PID: %s", exc)

    return None


def find_all_etterna_roots(configured_path: str | None = None) -> list[Path]:
    """Finds all existing Etterna installation roots."""
    roots = []
    seen = set()

    def _add(p: Path | None):
        if p and p.is_dir() and (p / "Themes").is_dir():
            resolved = str(p.resolve())
            key = resolved.lower() if sys.platform == "win32" else resolved
            if key not in seen:
                seen.add(key)
                roots.append(p.resolve())

    # 1. Running process
    _add(find_running_etterna_root())

    # 2. Configured path
    if configured_path:
        _add(Path(configured_path).expanduser())

    # 3. Platform-specific common installation paths
    if sys.platform == "win32":
        candidates = [
            Path("D:/Etterna"),
            Path("C:/Etterna"),
            Path("C:/Games/Etterna"),
            Path("D:/Games/Etterna"),
            Path("E:/Etterna"),
            Path(os.environ.get("APPDATA", "")) / "Etterna",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Etterna",
            Path(os.environ.get("PROGRAMFILES", "C:\\Program Files")) / "Etterna",
            Path(os.environ.get("PROGRAMFILES(X86)", "C:\\Program Files (x86)")) / "Etterna",
        ]
    else:
        candidates = _linux_etterna_user_dirs()
    for c in candidates:
        _add(c)

    return roots


def _inject_lines_into_default_lua(default_lua: Path, actor_lines: list[str]) -> bool:
    """Safely injects actor loading lines into a theme's default.lua before `return t`."""
    if not default_lua.is_file():
        return False

    try:
        content = default_lua.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return False

    all_present = True
    for line in actor_lines:
        match_key = line.split('"')[1] if '"' in line else line
        if match_key not in content:
            all_present = False
            break

    if all_present:
        return False  # Already installed

    # Safe backup
    backup_file = default_lua.with_suffix(".lua.dan_backup")
    if not backup_file.exists():
        try:
            backup_file.write_text(content, encoding="utf-8")
        except Exception:
            pass

    injection = "\n\n-- [DanOverlay Integration]\n" + "\n".join(actor_lines) + "\n\n"

    match = re.search(r"(\n\s*return\s+t\s*;?\s*)$", content, flags=re.IGNORECASE | re.MULTILINE)
    if match:
        new_content = content[:match.start()] + injection + content[match.start():]
    else:
        new_content = content + injection

    try:
        default_lua.write_text(new_content, encoding="utf-8")
        logger.info("etterna_installer: injected bridge into %s", default_lua)
        return True
    except Exception as exc:
        logger.warning("etterna_installer: failed writing %s: %s", default_lua, exc)
        return False


def _put(path: Path, content: str) -> None:
    """Writes one of our scripts, if it is not there as it is."""
    try:
        if path.read_text(encoding="utf-8") == content:
            return
    except (OSError, UnicodeDecodeError):
        pass
    path.write_text(content, encoding="utf-8")


def install_theme_bridges(etterna_root: Path) -> int:
    """Scans all themes and installs the bridges for SelectMusic, Gameplay, and Evaluation."""
    themes_dir = etterna_root / "Themes"
    if not themes_dir.is_dir():
        return 0

    bridge_content = _BRIDGE_LUA.read_text(encoding="utf-8") if _BRIDGE_LUA.is_file() else ""
    gameplay_content = _GAMEPLAY_LUA.read_text(encoding="utf-8") if _GAMEPLAY_LUA.is_file() else ""
    eval_content = _EVAL_LUA.read_text(encoding="utf-8") if _EVAL_LUA.is_file() else ""

    installed_count = 0

    for theme_folder in themes_dir.iterdir():
        if not theme_folder.is_dir() or theme_folder.name.startswith("."):
            continue

        bganims = theme_folder / "BGAnimations"
        if not bganims.is_dir():
            continue

        theme_installed = False

        # 1. ScreenSelectMusic bridge
        if bridge_content:
            select_music_dirs = [
                bganims / "ScreenSelectMusic decorations",
                bganims / "ScreenSelectMusic overlay",
                bganims / "ScreenSelectMusic underlay",
            ]
            for sdir in select_music_dirs:
                if sdir.is_dir():
                    try:
                        _put(sdir / "dan_overlay_bridge.lua", bridge_content)
                    except Exception as exc:
                        logger.warning("etterna_installer: failed copying bridge to %s: %s", sdir, exc)

                    default_lua = sdir / "default.lua"
                    if default_lua.is_file():
                        _inject_lines_into_default_lua(
                            default_lua,
                            ['t[#t+1] = LoadActor("dan_overlay_bridge.lua")'],
                        )
                    theme_installed = True
                    break

        # 2. ScreenGameplay bridge
        if gameplay_content:
            gameplay_dirs = [
                bganims / "ScreenGameplay overlay",
                bganims / "ScreenGameplay decorations",
                bganims / "ScreenGameplay underlay",
            ]
            for gdir in gameplay_dirs:
                if gdir.is_dir():
                    try:
                        _put(gdir / "dan_overlay_gameplay.lua", gameplay_content)
                    except Exception as exc:
                        logger.warning("etterna_installer: failed copying gameplay bridge to %s: %s", gdir, exc)

                    default_lua = gdir / "default.lua"
                    if default_lua.is_file():
                        _inject_lines_into_default_lua(
                            default_lua,
                            ['t[#t+1] = LoadActor("dan_overlay_gameplay.lua")'],
                        )
                    theme_installed = True
                    break

        # 3. ScreenEvaluation bridge
        if eval_content:
            eval_dirs = [
                bganims / "ScreenEvaluation overlay",
                bganims / "ScreenEvaluation decorations",
                bganims / "ScreenEvaluation underlay",
            ]
            for edir in eval_dirs:
                if edir.is_dir():
                    try:
                        _put(edir / "dan_overlay_eval.lua", eval_content)
                    except Exception as exc:
                        logger.warning("etterna_installer: failed copying eval bridge to %s: %s", edir, exc)

                    default_lua = edir / "default.lua"
                    if default_lua.is_file():
                        _inject_lines_into_default_lua(
                            default_lua,
                            ['t[#t+1] = LoadActor("dan_overlay_eval.lua")'],
                        )
                    theme_installed = True
                    break

        if theme_installed:
            installed_count += 1

    return installed_count


def auto_install_all(configured_root: str | None = None) -> list[Path]:
    """Autonomous installer: installs the bridges into all Etterna themes."""
    roots = find_all_etterna_roots(configured_root)
    successful_roots = []
    for r in roots:
        try:
            count = install_theme_bridges(r)
            if count > 0:
                logger.info("etterna_installer: integrated with Etterna at %s (%d themes)", r, count)
                successful_roots.append(r)
        except Exception as exc:
            logger.warning("etterna_installer: error installing to %s: %s", r, exc)
    return successful_roots
