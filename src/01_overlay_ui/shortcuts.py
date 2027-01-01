# shortcuts.py -- the program's file got another name: what pointed at the old one follows it.
#
# Until 4.0.3 an update kept the name of the first version ("DanOverlay 4.0.1.exe" with
# 4.0.3 inside).  From 4.0.4 on the name says the version that is inside, and then the
# start with Windows, the shortcuts (desktop, Start menu, taskbar) and the Linux menu entry
# have to be told.  Only what points exactly at the old file is touched.

from __future__ import annotations

import logging
import os
import re
import sys
from pathlib import Path

import platform_compat

logger = logging.getLogger(__name__)


def follow(old: Path, new: Path) -> int:
    """How many things were pointed at the new name.  Never raises."""
    done = 0
    for step in ((_autostart, _windows_links) if sys.platform == "win32" else (_desktop_files,)):
        try:
            done += step(str(old), str(new))
        except Exception:  # noqa: BLE001 - the program works without it
            logger.warning("shortcuts: %s", step.__name__, exc_info=True)
    return done


def start_the_newest() -> bool:
    """The start with the system still opens an older version (its file stayed after the
    new one was downloaded by hand): from now on it opens this one.  Never raises."""
    try:
        import updater
        if not getattr(sys, "frozen", False):
            return False
        file = platform_compat.autostart_file()
        says = updater._VERSION_IN_NAME.match(file.name) if file else None
        if not says or not updater.is_newer_version(platform_compat.APP_VERSION, says["version"]):
            return False
        return platform_compat.set_autostart(True)
    except Exception:  # noqa: BLE001 - the program works without it
        logger.warning("shortcuts: start_the_newest", exc_info=True)
        return False


def _swap(text: str, old: str, new: str) -> str:
    return re.sub(re.escape(old), lambda _m: new, text, flags=re.IGNORECASE if sys.platform == "win32" else 0)


def _autostart(old: str, new: str) -> int:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, platform_compat._RUN_KEY, 0,
                            winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
            value, kind = winreg.QueryValueEx(key, platform_compat._APP_ID)
            text = _swap(str(value), old, new)
            if text == value:
                return 0
            winreg.SetValueEx(key, platform_compat._APP_ID, 0, kind, text)
            return 1
    except FileNotFoundError:
        return 0


def _desktop_files(old: str, new: str) -> int:
    done = 0
    for path in (platform_compat._autostart_desktop(), platform_compat.menu_entry_path()):
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            if _swap(text, old, new) != text:
                path.write_text(_swap(text, old, new), encoding="utf-8")
                done += 1
    return done


def _link_folders() -> list[Path]:
    import winreg
    found = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            for name in ("Desktop", "Programs"):
                found.append(Path(os.path.expandvars(winreg.QueryValueEx(key, name)[0])))
    except OSError:
        pass
    pinned = Path(os.environ.get("APPDATA") or Path.home()) / r"Microsoft\Internet Explorer\Quick Launch"
    return [*found, pinned]


def _windows_links(old: str, new: str) -> int:
    name = os.path.basename(old)
    marks = (name.lower().encode("utf-16-le"), name.lower().encode("ascii", "ignore"))
    done = 0
    *folders, pinned = _link_folders()
    for folder in (*folders, pinned):
        desktop = folder == folders[0] if folders else False
        for path in list(folder.glob("*.lnk") if desktop else folder.rglob("*.lnk")):
            try:
                data = path.read_bytes().lower()
                if any(m in data for m in marks) and _retarget(path, old, new):
                    done += 1
                    # it may say the version too; not a pinned one: the taskbar knows it by its name
                    named = path.with_name(_swap(path.name, Path(old).stem, Path(new).stem))
                    if folder != pinned and named != path and not named.exists():
                        path.rename(named)
            except OSError as exc:
                logger.debug("shortcuts: %s: %s", path.name, exc)
    return done


def _retarget(link: Path, old: str, new: str) -> bool:
    """One .lnk, through Windows' own IShellLink: arguments, keys and the rest stay."""
    import ctypes
    from ctypes import wintypes as w

    class GUID(ctypes.Structure):
        _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]

    def guid(a):
        return GUID(a, 0, 0, (ctypes.c_ubyte * 8)(0xC0, 0, 0, 0, 0, 0, 0, 0x46))

    ole = ctypes.WinDLL("ole32")
    ole.CoCreateInstance.argtypes = [ctypes.POINTER(GUID), ctypes.c_void_p, w.DWORD, ctypes.POINTER(GUID),
                                     ctypes.POINTER(ctypes.c_void_p)]
    ole.CoCreateInstance.restype = ctypes.c_long

    def call(obj, index, *types):
        table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(table[index])
        return lambda *args: fn(obj, *args)

    started = ole.CoInitializeEx(None, 2) in (0, 1)
    shell, file = ctypes.c_void_p(), ctypes.c_void_p()
    try:
        if ole.CoCreateInstance(guid(0x00021401), None, 1, guid(0x000214F9), ctypes.byref(shell)) < 0:
            return False
        if call(shell, 0, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(guid(0x0000010B), ctypes.byref(file)) < 0:
            return False
        if call(file, 5, w.LPCWSTR, w.DWORD)(str(link), 2) < 0:                       # Load, to read and write
            return False
        buf, at = ctypes.create_unicode_buffer(1024), ctypes.c_int()
        call(shell, 3, w.LPWSTR, ctypes.c_int, ctypes.c_void_p, w.DWORD)(buf, 1024, None, 0)      # GetPath
        if os.path.normcase(buf.value) != os.path.normcase(old):
            return False
        icon = ctypes.create_unicode_buffer(1024)
        call(shell, 16, w.LPWSTR, ctypes.c_int, ctypes.POINTER(ctypes.c_int))(icon, 1024, ctypes.byref(at))
        if call(shell, 20, w.LPCWSTR)(new) < 0:                                        # SetPath
            return False
        if os.path.normcase(icon.value) == os.path.normcase(old):
            call(shell, 17, w.LPCWSTR, ctypes.c_int)(new, at.value)
        return call(file, 6, w.LPCWSTR, w.BOOL)(None, True) >= 0                      # Save
    finally:
        for obj in (file, shell):
            if obj:
                call(obj, 2)()
        if started:
            ole.CoUninitialize()
