"""updater.py — GitHub Releases auto-updater for DanOverlay.

Checks ONLY published GitHub Releases that ship a compiled binary for the
current platform (never Git commits, branches, README, LICENSE, or docs).
Downloads assets directly from GitHub's official ``browser_download_url`` so
GitHub's native release ``download_count`` increments identically to manual
downloads.

Zero third-party dependencies (standard library only) so PyInstaller builds
stay lean and portable across Windows and Linux.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import ssl
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

logger = logging.getLogger(__name__)

_SRC = str(Path(__file__).resolve().parent.parent)
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import platform_compat  # noqa: E402

_DEFAULT_API_BASE = "https://api.github.com"
_CHECK_TIMEOUT_S = 6.0
_DOWNLOAD_TIMEOUT_S = 30.0
_CHUNK_BYTES = 64 * 1024
_MAX_PROGRAM_BYTES = 1024 * 1024 * 1024

_TRUSTED_GITHUB_HOSTS = frozenset({
    "github.com",
    "api.github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
    "github-releases.githubusercontent.com",
    "uploads.github.com",
})

_PRERELEASE_STAGE_ORDER = {
    "dev": 0,
    "alpha": 1,
    "a": 1,
    "beta": 2,
    "b": 2,
    "preview": 3,
    "pre": 3,
    "rc": 4,
}


# ── Environment & version helpers ────────────────────────────────────────────


def _override(name: str) -> str:
    """A DANOVERLAY_UPDATE_* variable, for tests.

    The released program obeys them only while the API is a server on this very
    computer, so a stray variable can never point users at another repository."""
    value = (os.environ.get(name) or "").strip()
    if value and getattr(sys, "frozen", False):
        base = (os.environ.get("DANOVERLAY_UPDATE_API_BASE") or "").strip()
        if not _is_localhost_url(base):
            return ""
    return value


def current_version() -> str:
    return _override("DANOVERLAY_UPDATE_CURRENT_VERSION") or str(platform_compat.APP_VERSION)


def github_repo() -> str:
    return _override("DANOVERLAY_UPDATE_REPO") or str(platform_compat.GITHUB_REPO)


def api_base_url() -> str:
    return _override("DANOVERLAY_UPDATE_API_BASE").rstrip("/") or _DEFAULT_API_BASE


def target_executable() -> Path:
    override = _override("DANOVERLAY_UPDATE_TARGET_EXE")
    return Path(override or sys.executable).resolve()


def is_self_update_supported() -> bool:
    if _override("DANOVERLAY_UPDATE_TARGET_EXE"):
        return True
    return bool(getattr(sys, "frozen", False))


def _is_localhost_url(url: str) -> bool:
    try:
        host = (urllib.parse.urlparse(url).hostname or "").lower()
        return host in ("127.0.0.1", "localhost", "::1")
    except ValueError:
        return False


def _ssl_context() -> ssl.SSLContext:
    """Create an HTTPS SSLContext, preferring certifi if bundled (PyInstaller-safe)."""
    try:
        import certifi
        cafile = certifi.where()
        if cafile and os.path.isfile(cafile):
            return ssl.create_default_context(cafile=cafile)
    except Exception:  # noqa: BLE001
        pass
    return ssl.create_default_context()


def _validate_url(url: str, *, allow_api_host: bool = True) -> bool:
    """Allow HTTPS GitHub URLs, or local HTTP only when DANOVERLAY_UPDATE_API_BASE targets localhost."""
    try:
        parsed = urllib.parse.urlparse(url)
    except ValueError:
        return False
    scheme = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").lower()
    if not host:
        return False

    base = api_base_url()
    base_host = (urllib.parse.urlparse(base).hostname or "").lower()
    local_override = base != _DEFAULT_API_BASE and _is_localhost_url(base)

    if local_override and allow_api_host and host == base_host and scheme in ("http", "https"):
        return True

    if scheme != "https":
        return False
    if host in _TRUSTED_GITHUB_HOSTS:
        return True
    return host.endswith(".githubusercontent.com")      # where GitHub serves release files


_VERSION_RE = re.compile(
    r"^[vV]?\s*(\d+(?:\.\d+)*)(?:[-._+]?([A-Za-z]+)[\s._-]*(\d*(?:\.\d+)*))?"
)


def parse_version(raw: str) -> tuple[tuple[int, ...], int, int, tuple[int, ...], str] | None:
    """Parse a release tag or version string into a comparable tuple.

    Ordering guarantees:
      4.0-alpha.1 < 4.0-beta.1 < 4.0-preview.1 < 4.0-preview.2 < 4.0 == v4.0.0 < 4.0.1 < 4.1
    """
    text = (raw or "").strip()
    if not text:
        return None
    m = _VERSION_RE.match(text)
    if not m:
        return None
    core_parts = [int(p) for p in m.group(1).split(".") if p.isdigit()]
    if not core_parts:
        return None
    while len(core_parts) < 3:
        core_parts.append(0)
    core = tuple(core_parts)

    stage_str = (m.group(2) or "").lower()
    stage_nums_raw = m.group(3) or ""
    if not stage_str:
        # Final (non-prerelease) ranks above any prerelease of the same core version.
        return (core, 1, 99, (), "")

    stage_rank = _PRERELEASE_STAGE_ORDER.get(stage_str, 2)
    stage_nums = tuple(int(x) for x in stage_nums_raw.split(".") if x.isdigit()) if stage_nums_raw else (0,)
    return (core, 0, stage_rank, stage_nums, stage_str)


def normalize_version_label(raw: str) -> str:
    text = (raw or "").strip()
    if text[:1] in ("v", "V") and len(text) > 1 and text[1].isdigit():
        return text[1:]
    return text


def is_newer_version(candidate: str, current: str) -> bool:
    p_cand = parse_version(candidate)
    p_curr = parse_version(current)
    if p_cand is None or p_curr is None:
        return False
    # Compare core tuples of equal length
    n = max(len(p_cand[0]), len(p_curr[0]))
    c_core = p_cand[0] + (0,) * (n - len(p_cand[0]))
    u_core = p_curr[0] + (0,) * (n - len(p_curr[0]))
    if c_core != u_core:
        return c_core > u_core
    # Same numeric core: compare finality & prerelease rank
    if p_cand[1] != p_curr[1]:
        return p_cand[1] > p_curr[1]
    if p_cand[2] != p_curr[2]:
        return p_cand[2] > p_curr[2]
    m = max(len(p_cand[3]), len(p_curr[3]))
    c_pre = p_cand[3] + (0,) * (m - len(p_cand[3]))
    u_pre = p_curr[3] + (0,) * (m - len(p_curr[3]))
    if c_pre != u_pre:
        return c_pre > u_pre
    return p_cand[4] > p_curr[4]


# ── Asset & checksum selection ───────────────────────────────────────────────


def select_release_asset(assets: list[dict], plat_tag: str | None = None) -> dict | None:
    """Pick the single downloadable executable asset for this OS/architecture.

    Returns ``None`` if the release does not contain an executable for this
    platform (e.g. a docs-only or tag-only release), preventing false updates.
    """
    if not isinstance(assets, list):
        return None
    plat = (plat_tag or platform_compat.platform_tag()).lower()
    is_win = plat.startswith("windows")
    arch = plat.split("-", 1)[1] if "-" in plat else "x64"

    candidates: list[tuple[int, dict]] = []
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name") or "")
        url = str(asset.get("browser_download_url") or "")
        if not name or not url or not _validate_url(url):
            continue
        low = name.lower()
        # Never treat hash/signature/text/source files as executables.
        if low.endswith((".sha256", ".sha512", ".sig", ".asc", ".txt", ".md", ".json", ".zip")):
            continue

        if is_win:
            if not low.endswith(".exe"):
                continue
            # Reject mismatched architecture if explicitly labeled
            if arch == "x64" and ("arm64" in low or "aarch64" in low):
                continue
            if arch == "arm64" and ("x64" in low or "amd64" in low or "x86_64" in low):
                continue
            score = 10
            if "danoverlay" in low:
                score += 10
            if arch in low:
                score += 3
            candidates.append((score, asset))
        else:
            if low.endswith(".exe") or low.endswith(".msi") or low.endswith(".dmg"):
                continue
            if "windows" in low or "macos" in low or "darwin" in low:
                continue
            if arch == "x64" and ("arm64" in low or "aarch64" in low):
                continue
            if arch == "arm64" and ("x64" in low or "amd64" in low or "x86_64" in low):
                continue
            is_tar = low.endswith(".tar.gz") or low.endswith(".tgz")
            matches_plat = (plat in low) or ("linux" in low and (arch in low or "x86_64" in low))
            if not matches_plat:
                continue
            score = 10
            if "danoverlay" in low:
                score += 10
            if plat in low:
                score += 5
            # Prefer bare ELF binary slightly over .tar.gz, both are fully supported
            if not is_tar:
                score += 2
            candidates.append((score, asset))

    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def select_checksum_asset(assets: list[dict], asset_name: str) -> dict | None:
    """Find an optional SHA-256 checksum asset matching ``asset_name``."""
    if not isinstance(assets, list) or not asset_name:
        return None
    target_low = asset_name.lower()
    exact_names = {
        target_low + ".sha256",
        target_low + ".sha256.txt",
        "checksums.txt",
        "sha256sums.txt",
        "sha256sums",
    }
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name") or "").lower()
        url = str(asset.get("browser_download_url") or "")
        if name in exact_names and _validate_url(url):
            return asset
    return None


def parse_sha256_for_asset(text: str, asset_name: str) -> str | None:
    """Extract a 64-hex SHA-256 digest for ``asset_name`` from a checksum file."""
    target_low = asset_name.lower()
    bare_hashes: list[str] = []
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^([0-9a-fA-F]{64})(?:\s+\*?(.+))?$", line)
        if not m:
            continue
        digest = m.group(1).lower()
        fname = (m.group(2) or "").strip()
        if not fname:
            bare_hashes.append(digest)
            continue
        base = os.path.basename(fname.replace("\\", "/")).lower()
        if base == target_low:
            return digest
    if len(bare_hashes) == 1:
        return bare_hashes[0]
    return None


def note_blocks(body: str, most: int = 60) -> list[list]:
    """The notes of a release (Markdown, and the HTML of its logo) as what the pages draw:
    ["h" | "p" | "li", [[text, bold], ...]].  Without the pictures, the tables and what is
    of no use to who updates from inside: its title and the section with the downloads."""
    text = re.sub(r"<!--.*?-->|<(picture|table|details)\b.*?</\1>", "", (body or "").replace("\r\n", "\n"), flags=re.S | re.I)
    text = re.sub(r"</?[a-zA-Z][^<>]*>", "", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)                      # a link: its words
    out, skip, code = [], False, False
    for raw in text.split("\n"):
        line = raw.strip()
        if line.startswith("```"):
            code = not code
            continue
        if not line:
            if out and out[-1]:
                out.append([])                                           # a paragraph ends here
            continue
        if code or line.startswith("|") or re.fullmatch(r"[-*_=\s]{3,}", line):
            continue
        head = re.match(r"(#{1,6})\s+(.*)", line)
        if head:
            skip = len(head[1]) <= 2 and re.match(r"downloads?\b", head[2], re.I) is not None
            if not skip and len(head[1]) > 1:
                out.append(["h", head[2].strip("# ")])
            continue
        if skip:
            continue
        item = re.match(r"(?:[-*+]|\d+[.)])\s+(.*)", line)
        if item:
            out.append(["li", item[1]])
        elif out and out[-1] and out[-1][0] != "h":
            out[-1][1] += " " + line.lstrip("> ")
        else:
            out.append(["p", line.lstrip("> ")])
    done = []
    for kind, words in [b for b in out if b][:most]:
        words = re.sub(r"`([^`]*)`", r"\1", words)
        runs = [[re.sub(r"(?<![\w*])(?:\*([^*]+)\*|_([^_]+)_)(?![\w*])", lambda m: m[1] or m[2], part), i % 2 == 1]
                for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", words)) if part]
        if runs:
            done.append([kind, runs])
    return done


def _summarize_notes(body: str, max_chars: int = 900) -> str:
    """The same as plain text, for what cannot draw it."""
    text = "\n".join(("• " if kind == "li" else "") + "".join(t for t, _bold in runs) for kind, runs in note_blocks(body))
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars].rsplit("\n", 1)[0].strip()
    return (cut or text[:max_chars]).rstrip() + "\n…"


# ── Filesystem & replacement helpers ─────────────────────────────────────────


def _is_dir_writable(directory: Path) -> bool:
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe = directory / f".danoverlay_write_test_{os.getpid()}.tmp"
        probe.write_bytes(b"ok")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def cleanup_stale_update_files(exe_path: Path | None = None, delay_s: float = 0.0) -> None:
    """Remove what an update leaves: the previous program (``.old``) and a
    download that never finished.

    With ``delay_s`` it runs in the background, once this copy has proved that it
    works: until then the previous program stays next to it, as a way back."""
    if delay_s > 0:
        def _later():
            time.sleep(delay_s)
            cleanup_stale_update_files(exe_path)
        threading.Thread(target=_later, daemon=True, name="update-cleanup").start()
        return
    if exe_path is None and not is_self_update_supported():
        return
    if get_manager().busy():
        return
    exe = exe_path or target_executable()
    for suffix in (".old", ".update.tmp", ".extract.tmp"):
        leftover = Path(str(exe) + suffix)
        for _attempt in range(20):
            try:
                leftover.unlink(missing_ok=True)
                break
            except OSError:             # still held by the closing copy or an antivirus
                time.sleep(0.5)


def wait_for_previous_copy() -> bool:
    """Started by an update: let the copy that launched us finish closing.

    It still owns the port, the instance lock and the WebView2 profile.
    Returns True when this start comes from an update."""
    if os.environ.pop("DANOVERLAY_UPDATE_WAIT", "").strip() != "1":
        return False
    try:
        pid = int(os.environ.pop("DANOVERLAY_UPDATE_WAIT_PID", "0"))
    except ValueError:
        pid = 0
    if pid <= 0:
        return True
    if platform_compat.IS_WINDOWS:
        try:
            import ctypes
            from ctypes import wintypes
            k32 = ctypes.WinDLL("kernel32")
            k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            k32.OpenProcess.restype = wintypes.HANDLE
            k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            k32.CloseHandle.argtypes = [wintypes.HANDLE]
            handle = k32.OpenProcess(0x00100000, False, pid)      # SYNCHRONIZE
            if handle:
                k32.WaitForSingleObject(handle, 20000)
                k32.CloseHandle(handle)
        except Exception:  # noqa: BLE001
            time.sleep(3.0)
    else:
        deadline = time.monotonic() + 20.0
        while time.monotonic() < deadline:
            try:
                os.kill(pid, 0)
            except OSError:
                break
            time.sleep(0.1)
    time.sleep(0.4)
    return True


_MODE_FLAGS = ("--no-window", "--headless", "--window", "--window-only", "--no-server")
_mode_flags_outdated = False


def forget_mode_flags() -> None:
    """The mode was changed while running: the saved choice rules from now on."""
    global _mode_flags_outdated
    _mode_flags_outdated = True


def _preserved_relaunch_args(argv: list[str] | None = None) -> list[str]:
    """Preserve explicit CLI mode flags on relaunch while dropping --autostart."""
    raw = list(sys.argv[1:] if argv is None else argv)
    out: list[str] = []
    skip_next = False
    for tok in raw:
        if skip_next:
            out.append(tok)
            skip_next = False
            continue
        if tok == "--autostart" or (_mode_flags_outdated and tok in _MODE_FLAGS):
            continue
        if tok in ("--host", "--port"):
            out.append(tok)
            skip_next = True
            continue
        if tok.startswith(("--host=", "--port=")) or tok in _MODE_FLAGS + ("--open", "--no-open"):
            out.append(tok)
    return out


def _relaunch_env() -> dict:
    """The environment for the new program, without the traces of this one.

    A PyInstaller one-file program unpacks itself to a temporary folder and
    leaves its path in the environment.  The new program is the same file name
    started by us, so it would believe it is our helper, look for its files in
    our folder, and die when that folder is deleted."""
    env = dict(os.environ)
    for key in list(env):
        if key.startswith("_PYI_") or key in ("_MEIPASS2", "PYTHONNET_PYDLL"):
            env.pop(key)
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    unpacked = getattr(sys, "_MEIPASS", None)
    if unpacked:
        inside = os.path.normcase(os.path.abspath(unpacked))
        env["PATH"] = os.pathsep.join(
            p for p in env.get("PATH", "").split(os.pathsep)
            if p and not os.path.normcase(os.path.abspath(p)).startswith(inside))
    if not platform_compat.IS_WINDOWS:
        original = env.pop("LD_LIBRARY_PATH_ORIG", None)
        if original:
            env["LD_LIBRARY_PATH"] = original
        elif unpacked:
            env.pop("LD_LIBRARY_PATH", None)
    env["DANOVERLAY_UPDATE_WAIT"] = "1"
    env["DANOVERLAY_UPDATE_WAIT_PID"] = str(os.getpid())
    return env


def _rename(src: Path, dst: Path, seconds: float = 10.0) -> None:
    """Rename, insisting for a while: an antivirus may be reading the new file."""
    deadline = time.monotonic() + seconds
    while True:
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.25)


def _launch(target_path: Path, args: list[str]) -> None:
    kwargs: dict = {}
    if platform_compat.IS_WINDOWS:
        import ctypes
        ctypes.windll.kernel32.SetDllDirectoryW(None)   # PyInstaller's, inherited otherwise
        kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    child = subprocess.Popen([str(target_path), *args], cwd=str(target_path.parent), env=_relaunch_env(),
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             close_fds=True, **kwargs)
    # a program that cannot even start ends at once, with an error
    try:
        code = child.wait(timeout=1.5)
    except subprocess.TimeoutExpired:
        return
    raise OSError("the new version closed right after starting (code %s)" % code)


# "DanOverlay 4.0.1.exe", "DanOverlay.4.0.1.exe" (from GitHub), "DanOverlay-4.0.1-linux-x64"
_VERSION_IN_NAME = re.compile(
    r"^(?P<name>DanOverlay[ ._-]v?)(?P<version>\d+(?:\.\d+)+(?:[ ._-]?(?:alpha|beta|preview|pre|rc|dev)[ ._-]?\d*)?)"
    r"(?P<system>[ ._-](?:linux|windows)[ ._-]x64)?(?: ?\(\d+\))?(?P<exe>\.exe)?$", re.IGNORECASE)


def _same_version(a: str, b: str) -> bool:
    return a == b or (parse_version(a) is not None and parse_version(b) is not None
                      and not is_newer_version(a, b) and not is_newer_version(b, a))


def path_of_version(path: Path, version: str) -> Path:
    """The program's file with this version in its name, where it says another one:
    "DanOverlay 4.0.1.exe" -> "DanOverlay 4.0.4.exe".  A name without a version, or that
    somebody chose, stays as it is; another copy that is already there is not touched."""
    m = _VERSION_IN_NAME.match(path.name)
    version = normalize_version_label(version)
    if not m or not parse_version(version) or _same_version(m["version"], version):
        return path
    base, exe = m["name"] + version + (m["system"] or ""), m["exe"] or ""
    for copy in ("", *(" (%d)" % i for i in range(1, 10))):
        new = path.with_name(base + copy + exe)
        if not new.exists():
            return new
    return path


def settle_name() -> bool:
    """Updated by 4.0.3 or older, which left the version of the first download in the
    name: takes its own and starts again.  True: this copy has to end."""
    if not is_self_update_supported():
        return False
    exe = target_executable()
    named = path_of_version(exe, platform_compat.APP_VERSION)
    if named == exe:
        return False
    import shortcuts                      # before the file moves: its code is in there
    try:
        _rename(exe, named, 5.0)
    except OSError as exc:
        logger.warning("update: the file keeps its name: %s", exc)
        return False
    try:
        old = Path(str(exe) + ".old")
        if old.exists():                  # so the new copy finds it, and cleans it up
            _rename(old, Path(str(named) + ".old"), 3.0)
    except OSError:
        pass
    try:
        _launch(named, _preserved_relaunch_args())
    except Exception as exc:  # noqa: BLE001
        logger.warning("update: not started with its new name: %s", exc)
        try:
            _rename(named, exe)
        except OSError:
            pass
        return False
    shortcuts.follow(exe, named)
    return True


def install_and_relaunch(staged_path: Path, target_path: Path, relaunch_args: list[str],
                         *, version: str = "", relaunch: bool = True) -> None:
    """Put the new program in the place of this one and start it.

    A running program can be renamed, on Windows and on Linux, so no helper
    script is needed: this copy steps aside as ``.old``, the new one takes its
    name (with its own version, if the name says one).  If anything fails, everything
    goes back to how it was and this copy keeps running."""
    import shortcuts
    final_path = path_of_version(target_path, version)
    backup = Path(str(final_path) + ".old")
    try:
        backup.unlink(missing_ok=True)
    except OSError:
        pass
    _rename(target_path, backup)
    try:
        _rename(staged_path, final_path)
        if relaunch:
            _launch(final_path, relaunch_args)
    except Exception:
        try:
            if final_path.exists():
                _rename(final_path, staged_path, 5.0)
        except OSError:
            pass
        _rename(backup, target_path)
        raise
    if final_path != target_path:
        shortcuts.follow(target_path, final_path)


def _extract_linux_binary_from_tarball(tar_path: Path, out_path: Path) -> None:
    """Safely extract the DanOverlay ELF binary from a release .tar.gz archive."""
    with tarfile.open(tar_path, "r:gz") as tf:
        chosen = None
        for member in tf.getmembers():
            if not member.isfile():
                continue
            parts = Path(member.name).parts
            if any(p in ("..", "") for p in parts):
                continue
            base = os.path.basename(member.name).lower()
            if base == "danoverlay" or base.startswith("danoverlay-"):
                chosen = member
                break
        if chosen is None:
            raise ValueError("Archive does not contain a DanOverlay executable.")
        src = tf.extractfile(chosen)
        if src is None:
            raise ValueError("Could not read executable from archive.")
        if chosen.size > _MAX_PROGRAM_BYTES:
            raise ValueError("The executable in the archive is too large.")
        with src, open(out_path, "wb") as dst:
            shutil.copyfileobj(src, dst, length=_CHUNK_BYTES)


def _unpack_linux_program(staged_path: Path, target_path: Path, is_tarball: bool) -> Path:
    """The downloaded Linux program, out of its archive and ready to run."""
    ready = staged_path
    if is_tarball:
        ready = Path(str(target_path) + ".extract.tmp")
        try:
            _extract_linux_binary_from_tarball(staged_path, ready)
        except Exception:
            ready.unlink(missing_ok=True)
            raise
        finally:
            staged_path.unlink(missing_ok=True)
    with open(ready, "rb") as fh:
        magic = fh.read(4)
    if magic != b"\x7fELF":
        ready.unlink(missing_ok=True)
        raise ValueError("Downloaded Linux file is not a valid ELF executable.")
    os.chmod(ready, 0o755)
    return ready


# ── UpdateManager singleton ──────────────────────────────────────────────────


class UpdateManager:
    """Thread-safe controller for checking, downloading, and installing updates."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cancel_event = threading.Event()
        self._download_thread: threading.Thread | None = None
        self._startup_started = False
        self._listeners: list[Callable[[str, dict], None]] = []
        self._request_stop: Callable[[], None] | None = None
        self._latest_release_meta: dict | None = None
        self._state: dict = self._initial_state()

    def _initial_state(self) -> dict:
        prefs = platform_compat.load_prefs()
        return {
            "current_version": current_version(),
            "repo": github_repo(),
            "platform": platform_compat.platform_tag(),
            "can_self_update": is_self_update_supported(),
            "auto_check": bool(prefs.get("update_auto_check", True)),
            "include_prereleases": bool(prefs.get("update_include_prereleases", False)),
            "skipped_version": str(prefs.get("update_skipped_version") or ""),
            "state": "idle",
            "update_available": False,
            "latest_version": None,
            "release_name": "",
            "release_notes": "",
            "release_blocks": [],
            "release_url": f"https://github.com/{github_repo()}/releases",
            "published_at": "",
            "prerelease": False,
            "asset_name": "",
            "asset_size": 0,
            "downloaded_bytes": 0,
            "total_bytes": 0,
            "progress": 0.0,
            "message": "",
            "error": "",
            "error_code": "",
            "last_checked": 0.0,
            "started": time.time(),          # the OBS / tosu pages tell it once per start
        }

    def busy(self) -> bool:
        with self._lock:
            return self._state["state"] in ("downloading", "verifying", "installing")

    def register_listener(self, callback: Callable[[str, dict], None]) -> None:
        with self._lock:
            if callback not in self._listeners:
                self._listeners.append(callback)

    def set_stop_handler(self, request_stop: Callable[[], None] | None) -> None:
        with self._lock:
            if request_stop is not None:
                self._request_stop = request_stop

    def _emit(self, event_type: str, snapshot: dict) -> None:
        with self._lock:
            listeners = list(self._listeners)
        for cb in listeners:
            try:
                cb(event_type, snapshot)
            except Exception:  # noqa: BLE001
                logger.debug("updater listener error", exc_info=True)

    def get_state(self) -> dict:
        prefs = platform_compat.load_prefs()
        with self._lock:
            self._state["current_version"] = current_version()
            self._state["repo"] = github_repo()
            self._state["can_self_update"] = is_self_update_supported()
            self._state["auto_check"] = bool(prefs.get("update_auto_check", True))
            self._state["include_prereleases"] = bool(prefs.get("update_include_prereleases", False))
            self._state["skipped_version"] = str(prefs.get("update_skipped_version") or "")
            return dict(self._state)

    def set_prefs(self, changes: dict) -> dict:
        updates: dict = {}
        channel_changed = False
        if isinstance(changes, dict):
            if "auto_check" in changes:
                updates["update_auto_check"] = bool(changes["auto_check"])
            if "include_prereleases" in changes:
                prev = bool(platform_compat.load_prefs().get("update_include_prereleases", False))
                nxt = bool(changes["include_prereleases"])
                updates["update_include_prereleases"] = nxt
                if nxt != prev:
                    channel_changed = True
                    updates["update_skipped_version"] = ""
        if updates:
            platform_compat.save_prefs(**updates)
        snap = self.get_state()
        if channel_changed:
            with self._lock:
                self._latest_release_meta = None
                if self._state["state"] in ("up_to_date", "available", "error"):
                    self._state["state"] = "idle"
                    self._state["update_available"] = False
                    self._state["message"] = ""
                    self._state["error"] = ""
                    self._state["error_code"] = ""
                snap = dict(self._state)
        self._emit("update_status", snap)
        return snap

    def skip_version(self, version: str = "") -> dict:
        ver = normalize_version_label(version) or str(self.get_state().get("latest_version") or "")
        platform_compat.save_prefs(update_skipped_version=ver)
        snap = self.get_state()
        self._emit("update_status", snap)
        return snap

    def open_release_page(self, url: str = "") -> dict:
        target = (url or "").strip() or str(self.get_state().get("release_url") or "")
        if not target or not _validate_url(target):
            target = f"https://github.com/{github_repo()}/releases"
        try:
            platform_compat.open_url(target)
            return {"status": "ok", "url": target}
        except Exception as exc:  # noqa: BLE001
            return {"status": "error", "message": str(exc)}

    def _http_get_json(self, url: str, timeout: float = _CHECK_TIMEOUT_S):
        if not _validate_url(url):
            raise ValueError(f"Refused untrusted update URL: {url}")
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": f"DanOverlay-Updater/{current_version()}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw)

    def _http_get_text(self, url: str, timeout: float = _CHECK_TIMEOUT_S) -> str:
        if not _validate_url(url):
            raise ValueError(f"Refused untrusted checksum URL: {url}")
        req = urllib.request.Request(
            url,
            headers={"User-Agent": f"DanOverlay-Updater/{current_version()}"},
        )
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
            return resp.read(256 * 1024).decode("utf-8", errors="replace")

    def _fetch_best_release(self, include_prereleases: bool) -> tuple[dict | None, dict | None]:
        """Query GitHub Releases API and return ``(release_dict, matched_asset)``.

        Releases without a matching compiled binary for this platform are ignored.
        """
        base = api_base_url()
        repo = github_repo()
        plat = platform_compat.platform_tag()

        if not include_prereleases:
            url = f"{base}/repos/{repo}/releases/latest"
            try:
                rel = self._http_get_json(url)
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    return None, None
                raise
            if not isinstance(rel, dict) or rel.get("draft") or rel.get("prerelease"):
                return None, None
            asset = select_release_asset(rel.get("assets") or [], plat)
            if asset is None:
                return None, None
            return rel, asset

        # Preview/Beta channel: scan recent non-draft releases and pick highest valid version with binary.
        url = f"{base}/repos/{repo}/releases?per_page=15"
        releases = self._http_get_json(url)
        if not isinstance(releases, list):
            return None, None

        best_rel = None
        best_asset = None
        best_ver_str = ""
        for rel in releases:
            if not isinstance(rel, dict) or rel.get("draft"):
                continue
            tag = str(rel.get("tag_name") or "").strip()
            if parse_version(tag) is None:
                continue
            asset = select_release_asset(rel.get("assets") or [], plat)
            if asset is None:
                continue
            if best_rel is None or is_newer_version(tag, best_ver_str):
                best_rel = rel
                best_asset = asset
                best_ver_str = tag
        return best_rel, best_asset

    def check_for_updates(self, manual: bool = False) -> dict:
        """Check GitHub Releases for a newer binary release."""
        with self._lock:
            if self._state["state"] in ("downloading", "verifying", "installing"):
                return dict(self._state)
            self._state["state"] = "checking"
            self._state["error"] = ""
            self._state["error_code"] = ""
            self._state["message"] = "Checking GitHub Releases…"
            checking_snap = dict(self._state)
        self._emit("update_status", checking_snap)

        prefs = platform_compat.load_prefs()
        include_pre = bool(prefs.get("update_include_prereleases", False))
        skipped = normalize_version_label(str(prefs.get("update_skipped_version") or ""))
        curr = current_version()

        try:
            rel, asset = self._fetch_best_release(include_pre)
        except urllib.error.HTTPError as exc:
            if exc.code == 403:
                msg = "GitHub rate limit reached. Try again in a few minutes."
                code = "rate_limit"
            else:
                msg = f"GitHub returned HTTP {exc.code}."
                code = "http_error"
            return self._finish_check_error(msg, code, manual=manual)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return self._finish_check_error(
                f"Could not reach GitHub Releases ({exc}).", "network", manual=manual
            )
        except Exception as exc:  # noqa: BLE001
            return self._finish_check_error(f"Update check failed: {exc}", "error", manual=manual)

        now = time.time()
        if rel is None or asset is None:
            with self._lock:
                self._latest_release_meta = None
                self._state.update({
                    "state": "up_to_date",
                    "update_available": False,
                    "latest_version": curr,
                    "asset_name": "",
                    "asset_size": 0,
                    "message": f"You are up to date (v{curr}).",
                    "error": "",
                    "error_code": "",
                    "last_checked": now,
                })
                snap = dict(self._state)
            self._emit("update_status", snap)
            return snap

        tag = str(rel.get("tag_name") or "").strip()
        latest_ver = normalize_version_label(tag)
        newer = is_newer_version(tag, curr)
        checksum_asset = select_checksum_asset(rel.get("assets") or [], str(asset.get("name") or ""))

        with self._lock:
            self._state.update({
                "current_version": curr,
                "latest_version": latest_ver,
                "release_name": str(rel.get("name") or f"DanOverlay {latest_ver}"),
                "release_notes": _summarize_notes(str(rel.get("body") or "")),
                "release_blocks": note_blocks(str(rel.get("body") or "")),
                "release_url": str(rel.get("html_url") or f"https://github.com/{github_repo()}/releases"),
                "published_at": str(rel.get("published_at") or ""),
                "prerelease": bool(rel.get("prerelease", False)),
                "asset_name": str(asset.get("name") or ""),
                "asset_size": int(asset.get("size") or 0),
                "downloaded_bytes": 0,
                "total_bytes": int(asset.get("size") or 0),
                "progress": 0.0,
                "error": "",
                "error_code": "",
                "last_checked": now,
            })
            if newer:
                self._latest_release_meta = {
                    "version": latest_ver,
                    "asset": dict(asset),
                    "checksum_asset": dict(checksum_asset) if checksum_asset else None,
                }
                self._state["state"] = "available"
                self._state["update_available"] = True
                self._state["message"] = f"DanOverlay v{latest_ver} is available."
            else:
                self._latest_release_meta = None
                self._state["state"] = "up_to_date"
                self._state["update_available"] = False
                self._state["message"] = f"You are up to date (v{curr})."
            snap = dict(self._state)

        self._emit("update_status", snap)
        if newer and not manual and latest_ver != skipped:
            self._emit("update_available", snap)
        return snap

    def _finish_check_error(self, message: str, code: str, *, manual: bool) -> dict:
        with self._lock:
            self._state.update({
                "state": "error" if manual else "idle",
                "error": message if manual else "",
                "error_code": code if manual else "",
                "message": message if manual else "",
                "last_checked": time.time(),
            })
            snap = dict(self._state)
        if manual:
            self._emit("update_status", snap)
        else:
            logger.debug("Silent startup update check skipped (%s): %s", code, message)
        return snap

    def start_background_check(self, delay_s: float = 3.5) -> None:
        """Schedule one non-blocking startup check without slowing down app boot."""
        with self._lock:
            if self._startup_started:
                return
            self._startup_started = True
        prefs = platform_compat.load_prefs()
        if not prefs.get("update_auto_check", True):
            return

        def _worker():
            time.sleep(max(0.0, float(delay_s)))
            with self._lock:
                already = self._state["last_checked"] > 0 or self._state["state"] != "idle"
            if not already:                 # the user was faster: keep what they see
                self.check_for_updates(manual=False)

        threading.Thread(target=_worker, daemon=True, name="update-check").start()

    def start_download_and_install(self) -> dict:
        """Download, verify, and atomically install the currently detected update."""
        with self._lock:
            if self._state["state"] in ("downloading", "verifying", "installing"):
                return dict(self._state)
            meta = self._latest_release_meta
            if not meta or not self._state.get("update_available"):
                self._state["error"] = "No update is currently queued. Check for updates first."
                self._state["error_code"] = "no_update"
                return dict(self._state)

            if not is_self_update_supported():
                self._state.update({
                    "state": "error",
                    "error": "Auto-replace is disabled in source/dev mode. Open the release page to download manually.",
                    "error_code": "dev_mode",
                    "message": "Running from source — download from GitHub Releases.",
                })
                snap = dict(self._state)
                self._emit("update_status", snap)
                return snap

            exe_path = target_executable()
            if not _is_dir_writable(exe_path.parent):
                self._state.update({
                    "state": "error",
                    "error": (
                        f"Cannot write to {exe_path.parent}. Move DanOverlay to a writable folder "
                        "or download the new version manually."
                    ),
                    "error_code": "not_writable",
                    "message": "Install folder is read-only.",
                })
                snap = dict(self._state)
                self._emit("update_status", snap)
                return snap

            cancel = self._cancel_event = threading.Event()      # one per download
            asset = meta["asset"]
            total = int(asset.get("size") or 0)
            self._state.update({
                "state": "downloading",
                "downloaded_bytes": 0,
                "total_bytes": total,
                "progress": 0.0,
                "error": "",
                "error_code": "",
                "message": f"Downloading {asset.get('name', 'update')}…",
            })
            snap = dict(self._state)

        self._emit("update_status", snap)
        t = threading.Thread(
            target=self._download_worker,
            args=(meta, exe_path, cancel),
            daemon=True,
            name="update-download",
        )
        with self._lock:
            self._download_thread = t
        t.start()
        return snap

    def cancel_download(self) -> dict:
        with self._lock:
            if self._state["state"] in ("downloading", "verifying"):
                self._cancel_event.set()
                self._state.update({
                    "state": "available" if self._latest_release_meta else "idle",
                    "downloaded_bytes": 0,
                    "progress": 0.0,
                    "message": "Download cancelled.",
                    "error": "",
                    "error_code": "",
                })
            snap = dict(self._state)
        self._emit("update_status", snap)
        return snap

    def _fail_download(self, message: str, code: str, staged_path: Path | None = None) -> None:
        if staged_path is not None:
            try:
                staged_path.unlink(missing_ok=True)
            except OSError:
                pass
        with self._lock:
            self._state.update({
                "state": "error",
                "error": message,
                "error_code": code,
                "message": message,
            })
            snap = dict(self._state)
        self._emit("update_status", snap)

    def _download_worker(self, meta: dict, exe_path: Path, cancel: threading.Event) -> None:
        asset = meta["asset"]
        asset_name = str(asset.get("name") or "DanOverlay.update")
        download_url = str(asset.get("browser_download_url") or "")
        expected_size = int(asset.get("size") or 0)
        checksum_asset = meta.get("checksum_asset")
        staged_path = Path(str(exe_path) + ".update.tmp")

        if not _validate_url(download_url):
            self._fail_download("Refused untrusted download URL.", "untrusted_url")
            return

        # 1. Stream download directly from browser_download_url (increments GitHub download_count).
        sha = hashlib.sha256()
        downloaded = 0
        last_emit = 0.0
        try:
            req = urllib.request.Request(
                download_url,
                headers={"User-Agent": f"DanOverlay-Updater/{current_version()}"},
            )
            with urllib.request.urlopen(req, timeout=_DOWNLOAD_TIMEOUT_S, context=_ssl_context()) as resp:
                # Verify final redirected URL is also trusted HTTPS (or local test server)
                final_url = resp.geturl() or download_url
                if not _validate_url(final_url):
                    raise ValueError(f"Untrusted redirect target: {final_url}")

                header_len = resp.headers.get("Content-Length")
                total_bytes = expected_size or (int(header_len) if header_len and header_len.isdigit() else 0)
                with open(staged_path, "wb") as out_fh:
                    while True:
                        if cancel.is_set():
                            out_fh.close()
                            staged_path.unlink(missing_ok=True)
                            return
                        chunk = resp.read(_CHUNK_BYTES)
                        if not chunk:
                            break
                        out_fh.write(chunk)
                        sha.update(chunk)
                        downloaded += len(chunk)
                        if downloaded > (expected_size or _MAX_PROGRAM_BYTES):
                            raise ValueError("the file is larger than GitHub says")
                        now = time.monotonic()
                        if now - last_emit >= 0.15:
                            last_emit = now
                            pct = (100.0 * downloaded / total_bytes) if total_bytes > 0 else 0.0
                            with self._lock:
                                self._state.update({
                                    "downloaded_bytes": downloaded,
                                    "total_bytes": total_bytes,
                                    "progress": round(min(99.5, pct), 1),
                                    "message": f"Downloading… {pct:.0f}%",
                                })
                                snap = dict(self._state)
                            self._emit("update_status", snap)
        except Exception as exc:  # noqa: BLE001
            if cancel.is_set():
                staged_path.unlink(missing_ok=True)
                return
            self._fail_download(f"Download failed: {exc}", "download_failed", staged_path)
            return

        # 2. Verify size, binary magic header, and optional SHA-256 checksum.
        with self._lock:
            self._state.update({
                "state": "verifying",
                "downloaded_bytes": downloaded,
                "total_bytes": expected_size or downloaded,
                "progress": 100.0,
                "message": "Verifying download integrity…",
            })
            snap = dict(self._state)
        self._emit("update_status", snap)

        try:
            actual_size = staged_path.stat().st_size
            if expected_size > 0 and actual_size != expected_size:
                raise ValueError(f"File size mismatch ({actual_size} != {expected_size} bytes).")
            if actual_size < 64:
                raise ValueError("Downloaded file is unexpectedly small.")

            is_tarball = asset_name.lower().endswith((".tar.gz", ".tgz"))
            with open(staged_path, "rb") as fh:
                magic = fh.read(4)

            if platform_compat.IS_WINDOWS:
                if not magic.startswith(b"MZ"):
                    raise ValueError("Downloaded file is not a valid Windows executable (missing MZ header).")
            else:
                if is_tarball:
                    if not magic.startswith(b"\x1f\x8b"):
                        raise ValueError("Downloaded archive is not a valid gzip tarball.")
                elif magic != b"\x7fELF":
                    raise ValueError("Downloaded file is not a valid Linux ELF binary.")

            # GitHub publishes the SHA-256 of every release file ("digest"); a
            # checksums.txt in the release works too.  Without one, no install.
            digest = str(asset.get("digest") or "").lower()
            expected_hash = digest[7:] if re.fullmatch(r"sha256:[0-9a-f]{64}", digest) else None
            if expected_hash is None and checksum_asset:
                expected_hash = parse_sha256_for_asset(
                    self._http_get_text(str(checksum_asset.get("browser_download_url") or "")), asset_name)
            if expected_hash is None:
                raise ValueError("GitHub did not publish the SHA-256 of this file.")
            if sha.hexdigest().lower() != expected_hash:
                raise ValueError("SHA-256 does not match: the download is damaged.")
        except Exception as exc:  # noqa: BLE001
            self._fail_download(f"Verification failed: {exc}", "verify_failed", staged_path)
            return

        # 3. Install & relaunch.  From here on it cannot be cancelled.
        with self._lock:
            if cancel.is_set():
                staged_path.unlink(missing_ok=True)
                return
            self._state.update({
                "state": "installing",
                "message": "Installing update and restarting…",
            })
            snap = dict(self._state)
            stop_cb = self._request_stop
        self._emit("update_status", snap)

        relaunch = _override("DANOVERLAY_UPDATE_NO_RELAUNCH") != "1"
        ready = staged_path
        try:
            if not platform_compat.IS_WINDOWS:
                ready = _unpack_linux_program(staged_path, exe_path, asset_name.lower().endswith((".tar.gz", ".tgz")))
            install_and_relaunch(ready, exe_path, _preserved_relaunch_args(),
                                 version=str(meta.get("version") or ""), relaunch=relaunch)
        except Exception as exc:  # noqa: BLE001
            logger.warning("update: could not install: %s", exc)
            self._fail_download(f"Could not install the update, so nothing was changed ({exc}).", "install_failed", ready)
            return

        # Give the UI a brief moment to render "Restarting…", then exit cleanly so the swap completes.
        time.sleep(0.35)
        if stop_cb is not None:
            try:
                stop_cb()
                return
            except Exception:  # noqa: BLE001
                pass
        os._exit(0)


_MANAGER = UpdateManager()


def get_manager() -> UpdateManager:
    return _MANAGER
