"""
etterna_source.py — Runtime bridge for Etterna / StepMania 5.x.

Monitors Etterna's state files in the `Save/` folder:
  - DanOverlayBridge.txt (or DanielBridge.txt as fallback): Selected chart, difficulty, rate, MSD.
  - DanOverlayGameplay.txt (or DanielGameplay.txt): Active playback position during play.
  - DanOverlayMenu.txt: Music preview position in song select.
  - DanOverlayHits.txt: Judgements of the play in progress, while a page shows them.

Emits:
  - MAP_CHANGED : MapInfo instance when song, difficulty, or rate changes.
  - MUSIC_TIME  : Live playback / preview position for real-time density graphs.
"""

import json
import logging
import os
import re
import sys
import threading
import time
from pathlib import Path

from events import (
    HITS_WANTED, MAP_CHANGED, MUSIC_TIME, OVERLAY_STATE,
)
from contracts import MapInfo, STATE_IDLE, STATE_ANALYZING, STATE_WAITING_TOSU
import map_format

logger = logging.getLogger(__name__)

POLL_INTERVAL_S = 0.06  # ~16 Hz polling for smooth gameplay tracking

# Known bridge filenames (primary DanOverlay names with legacy fallback)
_BRIDGE_NAMES = ("DanOverlayBridge.txt", "DanielBridge.txt")
_GAMEPLAY_NAMES = ("DanOverlayGameplay.txt", "DanielGameplay.txt")
_EVAL_NAMES = ("DanOverlayEval.txt", "DanielEval.txt")
_MENU_NAME = "DanOverlayMenu.txt"
_HITS_NAME = "DanOverlayHits.txt"
_WANTS_NAME = "DanOverlayWants.txt"
_WANTS_FOR_S = 3 * 3600        # the game stops counting by itself if DanOverlay was killed
_PLAY_EMIT_S = 0.15            # reports of a play: the pages carry the song forward between them

# A play the game never closed (it was killed): loading for longer than this, or
# this far past the last note, is not a play any more
_LOADING_MAX_S = 60.0
_TAIL_MAX_MS = 60_000
_PREVIEW_EMIT_S = 0.15         # the pages carry the song forward between reports

# LRU metadata cache to avoid re-parsing simfiles and re-scanning disk on revisited maps
_etterna_metadata_cache: dict[tuple, tuple] = {}
_METADATA_CACHE_MAX = 150


def find_etterna_root(configured_path: str | None = None) -> Path | None:
    """Finds the Etterna root directory."""
    if configured_path:
        p = Path(configured_path).expanduser().resolve()
        if p.is_dir() and ((p / "Themes").is_dir() or (p / "Save").is_dir()):
            return p

    try:
        try:
            from etterna.etterna_installer import find_running_etterna_root, find_all_etterna_roots
        except ImportError:
            try:
                from etterna_installer import find_running_etterna_root, find_all_etterna_roots
            except ImportError:
                from .etterna_installer import find_running_etterna_root, find_all_etterna_roots

        running = find_running_etterna_root()
        if running:
            return running
    except Exception as exc:
        logger.debug("find_etterna_root error: %s", exc)

    return None


_kv_cache: dict[str, tuple] = {}      # path -> (mtime_ns, size, data)


def _read_kv_file(path: Path) -> dict[str, str] | None:
    """Read key=value state file into a dictionary.

    Polled many times a second, while Etterna writes it once per chart or play:
    it is opened again only when it changed.  A file written within the last
    second is always read, as two writes can carry the same time.
    """
    try:
        st = os.stat(path)
    except OSError:
        _kv_cache.pop(str(path), None)
        return None
    seen = _kv_cache.get(str(path))
    if seen and seen[0] == st.st_mtime_ns and seen[1] == st.st_size:
        return seen[2]
    data = _parse_kv_file(path)
    if data is not None and time.time() - st.st_mtime > 1.0:
        _kv_cache[str(path)] = (st.st_mtime_ns, st.st_size, data)
    else:
        _kv_cache.pop(str(path), None)
    return data


def _written_at(path: Path) -> float:
    """When the game wrote a state file (the same clock as time.time())."""
    try:
        return os.stat(path).st_mtime
    except OSError:
        return 0.0


def _preview_now(save_dir: Path, song_dir: str, audio_path: str, now: float) -> dict | None:
    """Where the menu's preview of the selected song is, or None if it is silent.

    The game says so when it starts, loops, is moved or is paused; from there it
    is the time since the file was written.  A song with a preview file of its own
    sounds something else than the chart: that one is not followed."""
    data = _read_kv_file(save_dir / _MENU_NAME)
    if not data or data.get("sounding") != "1" or data.get("song_dir") != song_dir:
        return None
    name = re.split(r"[\\/]", data.get("file", ""))[-1].lower()
    if name and audio_path and name != os.path.basename(audio_path).lower():
        return None
    try:
        start, rate = float(data["music_seconds"]), float(data.get("rate") or 1.0)
    except (KeyError, ValueError):
        return None
    at, paused = _written_at(save_dir / _MENU_NAME), data.get("paused") == "1"
    return {"ms": int((start + (0.0 if paused else max(0.0, now - at) * rate)) * 1000),
            "paused": paused, "speed": rate, "said": at}


def _parse_kv_file(path: Path) -> dict[str, str] | None:
    try:
        data = {}
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                data[k.strip()] = v.strip()
        return data
    except Exception:
        return None


_KEYS_OF = {"dance-solo": 6, "kb7-single": 7, "dance-double": 8}

# Etterna's grades.  The game says which one a score has; the cut-offs (its own,
# Grade.cpp: the same for every judge) are for a theme with an older bridge.
_GRADES = {"Grade_Tier%02d" % (i + 1): g for i, g in enumerate(
    ("AAAAA", "AAAA:", "AAAA.", "AAAA", "AAA:", "AAA.", "AAA", "AA:", "AA.", "AA", "A:", "A.", "A", "B", "C", "D"))}
_CUTS = ((99.9935, "AAAAA"), (99.955, "AAAA"), (99.7, "AAA"), (93.0, "AA"), (80.0, "A"), (70.0, "B"), (60.0, "C"))


def _grade_of(percent: float) -> str:
    return next((g for at, g in _CUTS if percent >= at), "D") if percent > 0 else ""


_HIT_KEYS = ("geki", "300", "katu", "100", "50", "0")


def _hits_of(numbers) -> dict | None:
    """Six counts as tosu gives them.  They are the hits of Etterna judged as osu!mania
    does at OD 8 (dan_overlay_gameplay.lua), so the same play is worth the same dan."""
    try:
        counts = [int(n) for n in numbers]
    except ValueError:
        return None
    return dict(zip(_HIT_KEYS, counts)) if len(counts) == 6 and sum(counts) > 0 and min(counts) >= 0 else None


def _osu_accuracy(hits: dict | None) -> float | None:
    if not hits:
        return None
    worth = 300 * (hits["geki"] + hits["300"]) + 200 * hits["katu"] + 100 * hits["100"] + 50 * hits["50"]
    return worth / (3 * sum(hits.values()))


class _HitsTail:
    """The judgements of the play in progress: the last line of a file that the game keeps
    open and adds to.  Only what is new is read, and only the last line is kept."""

    def __init__(self):
        self._file = None
        self._rest = b""
        self._head = {}
        self._now = None          # (hits, wife percentage)

    def close(self) -> None:
        if self._file is not None:
            self._file.close()
        self._file, self._rest, self._head, self._now = None, b"", {}, None

    def read(self, path: Path, play: str):
        """(hits, Etterna's percentage, judge) of that play, or None."""
        try:
            if self._file is None:
                self._file = open(path, "rb", buffering=0)
            while True:
                new = self._file.read(16384)
                if not new:
                    break
                *lines, self._rest = (self._rest + new).split(b"\n")
                if not self._head and lines:
                    head, lines = lines[0].decode("ascii", "replace").split(), lines[1:]
                    self._head = dict(p.split("=", 1) for p in head if "=" in p) or {"play": "?"}
                if lines:
                    self._line(lines[-1])
        except OSError:
            self.close()
            return None
        if self._head and self._head.get("play") != play:
            self.close()                         # still the one of the last play
            return None
        return (*self._now, int(self._head.get("judge") or 0)) if self._now else None

    def _line(self, line: bytes) -> None:
        part = line.split()
        hits = _hits_of(part[:6])
        try:
            self._now = (hits, float(part[6])) if hits else self._now
        except (IndexError, ValueError):
            pass


class _Wants:
    """Tells the game whether anybody looks at the live performance: a small file that its
    bridge reads when a song starts.  Without it the game counts nothing."""

    def __init__(self, event_bus):
        self.on = False
        self._told = (None, 0.0)          # (folder, until)
        event_bus.subscribe(HITS_WANTED, lambda data: setattr(self, "on", bool((data or {}).get("on", True))))

    def tell(self, save_dir: Path | None) -> None:
        folder, until = self._told
        now = time.time()
        if save_dir is None or (folder == save_dir and (until - now > _WANTS_FOR_S / 3 if self.on else not until)):
            return
        try:
            if self.on:
                until = now + _WANTS_FOR_S
                (save_dir / _WANTS_NAME).write_text("until=%d\n" % until, encoding="ascii")
            else:
                until = 0.0
                (save_dir / _WANTS_NAME).unlink(missing_ok=True)
        except OSError as exc:
            logger.debug("etterna_source: %s: %s", _WANTS_NAME, exc)
        self._told = (save_dir, until)


def _eval_id(data: dict) -> str:
    """Which result it is.  It is written again when the judge is changed on the screen."""
    at = data.get("timestamp", "")
    return at and "%s %s" % (at, data.get("writes", ""))


def _chart_type(stepstype: str) -> str:
    """'StepsType_Dance_Single', as the game's Lua names it -> 'dance-single'."""
    return stepstype.strip().lower().replace("stepstype_", "").replace("_", "-")


def _find_save_dir(etterna_root: Path) -> Path | None:
    """Locate Etterna's Save/ folder across Windows (portable / UAC APPDATA) and Linux (portable / XDG)."""
    candidates: list[Path] = [etterna_root / "Save"]
    if sys.platform == "win32":
        for env_key in ("APPDATA", "LOCALAPPDATA"):
            base = os.environ.get(env_key, "")
            if base:
                candidates.append(Path(base) / "Etterna" / "Save")
    else:
        home = Path.home()
        xdg_data = Path(os.environ.get("XDG_DATA_HOME") or (home / ".local" / "share"))
        xdg_cfg = Path(os.environ.get("XDG_CONFIG_HOME") or (home / ".config"))
        try:
            for p in sorted(home.glob(".etterna*"), reverse=True):
                if p.is_dir():
                    candidates.append(p / "Save")
        except OSError:
            pass
        candidates.extend([
            home / ".etterna" / "Save",
            xdg_data / "etterna" / "Save",
            xdg_data / "Etterna" / "Save",
            xdg_cfg / "etterna" / "Save",
            xdg_cfg / "Etterna" / "Save",
        ])

    existing = [d for d in candidates if d.is_dir()]
    if not existing:
        return None
    # Prefer the Save directory that actually holds an active bridge file
    for d in existing:
        for bname in _BRIDGE_NAMES:
            if (d / bname).is_file():
                return d
    return existing[0]


def _resolve_step_file(raw_path: str, song_dir: str, etterna_root: Path,
                       save_dir: Path | None = None) -> Path | None:
    """Resolves step_file path whether absolute, relative to song_dir, or relative to Etterna."""
    if not raw_path:
        return None

    # Normalize backslashes so Wine/StepMania relative paths work on Linux too
    norm_raw = raw_path.replace("\\", "/") if sys.platform != "win32" else raw_path
    norm_song_dir = song_dir.replace("\\", "/") if (song_dir and sys.platform != "win32") else (song_dir or "")
    clean_raw = norm_raw.lstrip("/\\")
    clean_song_dir = norm_song_dir.lstrip("/\\") if norm_song_dir else ""

    p = Path(norm_raw)
    if p.is_file():
        return p.resolve()

    roots = [etterna_root]
    if save_dir is not None and save_dir.parent not in roots:
        roots.append(save_dir.parent)
    if sys.platform != "win32":
        home = Path.home()
        xdg_data = Path(os.environ.get("XDG_DATA_HOME") or (home / ".local" / "share"))
        extras = [home / ".etterna", xdg_data / "etterna", xdg_data / "Etterna"]
        try:
            extras = [p for p in sorted(home.glob(".etterna*"), reverse=True) if p.is_dir()] + extras
        except OSError:
            pass
        for extra in extras:
            if extra.is_dir() and extra not in roots:
                roots.append(extra)

    raw_name = Path(clean_raw).name
    candidates: list[Path] = []
    for root in roots:
        candidates.extend([
            root / clean_raw,
            root / "Songs" / clean_raw,
        ])
        if clean_song_dir:
            candidates.extend([
                root / clean_song_dir / raw_name,
                root / "Songs" / clean_song_dir / raw_name,
            ])

    if norm_song_dir:
        sd = Path(norm_song_dir)
        candidates.extend([
            sd / raw_name,
            sd / clean_raw,
        ])
        for root in roots:
            candidates.extend([
                root / sd / raw_name,
                root / "Songs" / sd / raw_name,
            ])

    for c in candidates:
        try:
            if c.is_file():
                return c.resolve()
        except Exception:
            continue

    return None


def _find_bg_file(song_dir_path: Path | None, step_file_path: Path | None = None) -> str:
    """Find background art image in the song directory."""
    if not song_dir_path or not song_dir_path.is_dir():
        return ""

    # 1. Check #BACKGROUND: in .sm / .ssc simfile header
    if step_file_path and step_file_path.is_file():
        try:
            with open(step_file_path, "r", encoding="utf-8-sig", errors="ignore") as f:
                content = f.read(8192)
            match = re.search(r"#BACKGROUND\s*:\s*(.*?);", content, re.IGNORECASE)
            if match and match.group(1).strip():
                bg_name = match.group(1).strip()
                cand = song_dir_path / bg_name
                if cand.is_file():
                    return str(cand.resolve())
        except Exception:
            pass

    # 2. Check standard filenames
    for name in ("bg.jpg", "bg.png", "bg.jpeg", "background.jpg", "background.png", "background.jpeg"):
        candidate = song_dir_path / name
        if candidate.is_file():
            return str(candidate.resolve())

    # 3. Check any image file with 'bg' in the stem name
    for f in song_dir_path.iterdir():
        if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp") and "bg" in f.stem.lower():
            return str(f.resolve())

    # 4. Find the largest image in the song directory (ignoring banner / cdtitle / icons)
    candidates = []
    for f in song_dir_path.iterdir():
        if f.is_file() and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
            stem_lower = f.stem.lower()
            if stem_lower in ("bn", "banner", "cdtitle", "disc", "jacket") or "banner" in stem_lower or "cdtitle" in stem_lower:
                continue
            try:
                candidates.append((f.stat().st_size, f))
            except OSError:
                pass

    if candidates:
        candidates.sort(key=lambda x: x[0], reverse=True)
        return str(candidates[0][1].resolve())

    return ""


def _find_banner_file(song_dir_path: Path | None, step_file_path: Path | None = None) -> str:
    """Find banner art image in the song directory."""
    if not song_dir_path or not song_dir_path.is_dir():
        return ""

    # 1. Check #BANNER: in .sm / .ssc simfile header
    if step_file_path and step_file_path.is_file():
        try:
            with open(step_file_path, "r", encoding="utf-8-sig", errors="ignore") as f:
                content = f.read(8192)
            match = re.search(r"#BANNER\s*:\s*(.*?);", content, re.IGNORECASE)
            if match and match.group(1).strip():
                bn_name = match.group(1).strip()
                cand = song_dir_path / bn_name
                if cand.is_file():
                    return str(cand.resolve())
        except Exception:
            pass

    # 2. Check standard banner filenames
    for name in ("bn.png", "bn.jpg", "bn.jpeg", "banner.png", "banner.jpg", "banner.jpeg", "bn.webp", "banner.webp"):
        cand = song_dir_path / name
        if cand.is_file():
            return str(cand.resolve())

    # 3. Check any image file with 'bn' or 'banner' in the stem name
    for f in song_dir_path.iterdir():
        if f.is_file() and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
            stem_lower = f.stem.lower()
            if "banner" in stem_lower or "bn" in stem_lower:
                return str(f.resolve())

    return ""


def _find_audio_file(song_dir_path: Path | None, step_file_path: Path | None = None) -> str:
    """Find the song's audio track (.mp3 / .ogg / .wav / .flac)."""
    if not song_dir_path or not song_dir_path.is_dir():
        return ""

    if step_file_path and step_file_path.is_file():
        try:
            with open(step_file_path, "r", encoding="utf-8-sig", errors="ignore") as f:
                content = f.read(8192)
            match = re.search(r"#MUSIC\s*:\s*(.*?);", content, re.IGNORECASE)
            if match and match.group(1).strip():
                music_name = match.group(1).strip()
                cand = song_dir_path / music_name
                if cand.is_file():
                    return str(cand.resolve())
        except Exception:
            pass

    for f in song_dir_path.iterdir():
        if f.is_file() and f.suffix.lower() in (".mp3", ".ogg", ".wav", ".flac"):
            return str(f.resolve())
    return ""


def _extract_charter(step_file_path: Path | None, fallback_desc: str = "") -> str:
    """Extract charter name from #CREDIT tag in simfile, falling back to description."""
    if step_file_path and step_file_path.is_file():
        try:
            with open(step_file_path, "r", encoding="utf-8-sig", errors="ignore") as f:
                content = f.read(8192)
            match = re.search(r"#CREDIT\s*:\s*(.*?);", content, re.IGNORECASE)
            if match and match.group(1).strip():
                return match.group(1).strip()
        except Exception:
            pass

    if fallback_desc:
        clean = fallback_desc.strip()
        if not clean.lower().startswith("difficulty_") and clean.lower() not in ("challenge", "hard", "medium", "easy", "beginner", "edit"):
            return clean
    return ""


def run(event_bus, stop_event, configured_root: str | None = None, poll_interval: float = POLL_INTERVAL_S):
    """Main Etterna bridge polling loop. Runs in a background daemon thread."""
    logger.info("etterna_source: starting monitoring thread")

    try:
        try:
            from etterna.etterna_installer import auto_install_all
        except ImportError:
            try:
                from etterna_installer import auto_install_all
            except ImportError:
                from .etterna_installer import auto_install_all
        auto_install_all(configured_root)
    except Exception as exc:
        logger.warning("etterna_source: auto-installer error: %s", exc)

    was_etterna_running = False
    last_bridge_key = None
    last_music_emit_time = 0.0
    last_total_time_ms = 0
    last_first_note_audio_ms = 0.0
    last_first_ms = last_end_ms = 0
    last_eval_ts = None
    last_playing_state = False
    rate = 1.0
    last_preview = None
    last_audio_path = ""
    cached_root = None
    last_root_check = 0.0
    save_dir = None
    resolved_key, resolved_step = None, None
    wants, tail = _Wants(event_bus), _HitsTail()

    while not stop_event.is_set():
        try:
            now_check = time.perf_counter()
            check_interval = 1.5 if cached_root is not None else 3.0
            if now_check - last_root_check >= check_interval:
                cached_root = find_etterna_root(configured_root)
                # looked up with the root, not 16 times a second
                save_dir = _find_save_dir(cached_root) if cached_root else None
                last_root_check = now_check
            etterna_root = cached_root

            if not etterna_root:
                if was_etterna_running:
                    was_etterna_running = False
                    logger.info("etterna_source: Etterna process exited")
                    last_bridge_key = None
                    last_eval_ts = None
                    last_playing_state = False
                    event_bus.emit(OVERLAY_STATE, {
                        "state": STATE_WAITING_TOSU,
                        "message": "Waiting for game...",
                        "game": "idle",
                    })
                time.sleep(1.0)
                continue

            if not was_etterna_running:
                was_etterna_running = True
                logger.info("etterna_source: Etterna process detected at %s", etterna_root)
                # The bridge install also runs once when the thread starts, but a
                # player who opens the overlay first and Etterna afterwards would
                # never get it otherwise.
                try:
                    installed = auto_install_all(str(etterna_root))
                    if installed:
                        logger.info("etterna_source: bridge installed into %s theme(s)", len(installed))
                except Exception as exc:
                    logger.warning("etterna_source: reactive install failed: %s", exc)
                if save_dir is not None:
                    for name in _EVAL_NAMES:
                        ev = _read_kv_file(save_dir / name)
                        if ev and ev.get("timestamp"):
                            last_eval_ts = _eval_id(ev)
                            break

            if save_dir is None:
                time.sleep(0.5)
                continue

            wants.tell(save_dir)

            # 1. Check Bridge state file
            bridge_data = None
            for name in _BRIDGE_NAMES:
                bridge_data = _read_kv_file(save_dir / name)
                if bridge_data:
                    break

            if bridge_data:
                title = bridge_data.get("title", "")
                artist = bridge_data.get("artist", "")
                song_dir = bridge_data.get("song_dir", "")
                step_file_raw = bridge_data.get("step_file", "")
                difficulty = bridge_data.get("difficulty", "")
                meter = bridge_data.get("meter", "")
                stepstype = bridge_data.get("stepstype", "")
                description = bridge_data.get("description", "")
                rate_str = bridge_data.get("rate", "1.0")

                try:
                    rate = round(float(rate_str), 4)
                except ValueError:
                    rate = 1.0

                raw_key = (step_file_raw, song_dir, etterna_root, save_dir)
                if raw_key != resolved_key or resolved_step is None:
                    resolved_step = _resolve_step_file(step_file_raw, song_dir, etterna_root, save_dir=save_dir)
                    resolved_key = raw_key
                step_path_str = str(resolved_step) if resolved_step else step_file_raw

                current_key = (step_path_str, difficulty, meter, description, stepstype, rate)

                if current_key != last_bridge_key and resolved_step and resolved_step.is_file():
                    last_bridge_key = current_key
                    mod_label = f"{rate:.2f}x" if abs(rate - 1.0) > 1e-4 else "NM"

                    meta_key = (step_path_str, difficulty, meter, description, stepstype)
                    cached_meta = _etterna_metadata_cache.get(meta_key)
                    if cached_meta is not None:
                        bg_path, banner_path, audio_path, charter, pack, drain_s, offset_ms, first_note_beat = cached_meta
                    else:
                        bg_path = _find_bg_file(resolved_step.parent, resolved_step)
                        banner_path = _find_banner_file(resolved_step.parent, resolved_step)
                        audio_path = _find_audio_file(resolved_step.parent, resolved_step)
                        charter = _extract_charter(resolved_step, description)

                        pack = ""
                        if len(resolved_step.parents) >= 2:
                            cand_pack = resolved_step.parents[1].name
                            if cand_pack.lower() not in ("songs", "songs_current", "tests", "etterna maps", "test", "d:", "c:", ""):
                                pack = cand_pack
                        elif song_dir:
                            parts = Path(song_dir).parts
                            if len(parts) >= 2 and parts[0].lower() in ("songs", "songs_current"):
                                pack = parts[1]

                        # Quick drain duration from simfile
                        drain_s = 0.0
                        offset_ms = 0.0
                        first_note_beat = 0.0
                        try:
                            try:
                                from etterna.sm_parser import parse_simfile
                            except ImportError:
                                try:
                                    from sm_parser import parse_simfile
                                except ImportError:
                                    from .sm_parser import parse_simfile
                            parsed_sm = parse_simfile(
                                str(resolved_step),
                                difficulty=difficulty,
                                meter=meter,
                                description=description,
                                stepstype=stepstype,
                            )
                            drain_s = float(parsed_sm.get("drain_time_s", 0.0) or 0.0)
                            notes = parsed_sm.get("notes") or []
                            offset_ms = float(parsed_sm.get("offset", 0.0) or 0.0) * 1000.0
                            first_note_beat = float(notes[0][0]) if notes else 0.0
                        except Exception:
                            pass

                        _etterna_metadata_cache[meta_key] = (
                            bg_path, banner_path, audio_path, charter, pack, drain_s, offset_ms, first_note_beat
                        )
                        if len(_etterna_metadata_cache) > _METADATA_CACHE_MAX:
                            _etterna_metadata_cache.pop(next(iter(_etterna_metadata_cache)))

                    total_time_ms = int(round(drain_s * 1000.0 / rate)) if drain_s > 0 else 0
                    first_note_audio_ms = offset_ms + first_note_beat

                    last_audio_path = audio_path
                    last_total_time_ms = total_time_ms
                    last_first_note_audio_ms = first_note_audio_ms
                    # note times already are song times (sm_parser applies the offset)
                    last_first_ms = int(first_note_beat)
                    last_end_ms = int(first_note_beat + drain_s * 1000.0) if drain_s > 0 else 0

                    # the game's Lua says "Difficulty_Challenge"
                    diff_name = re.sub(r"^difficulty_", "", difficulty, flags=re.IGNORECASE)
                    version_str = f"[{f'{diff_name} {meter}'.strip()}]" if (diff_name or meter) else description
                    if "edit" in difficulty.lower() and description and description.lower() not in version_str.lower():
                        version_str = f"{version_str} {description}".strip()
                    chart_type = _chart_type(stepstype)

                    map_info = MapInfo(
                        md5=f"etterna_{resolved_step.stem}_{difficulty}_{meter}_{description}_{chart_type}",
                        path=str(resolved_step),
                        artist=artist,
                        title=title,
                        version=version_str,
                        mapper=charter,
                        sr_official=0.0,
                        keycount=_KEYS_OF.get(chart_type, 4),
                        # a simfile can hold a 4K and a 6K chart of the same level
                        chart_id=f"{version_str}@{chart_type}" if chart_type else "",
                        mod_speed=rate,
                        mod_label=mod_label,
                        bg_path=bg_path,
                        banner_path=banner_path,
                        audio_path=audio_path,
                        total_time_ms=total_time_ms,
                        pack=pack,
                        game="etterna",
                        unsupported=map_format.of_steps(chart_type),
                    )
                    logger.info("etterna_source: selected chart -> %s - %s [%s] (charter: %s)", artist, title, map_info.version, charter)
                    event_bus.emit(MAP_CHANGED, map_info)
                    event_bus.emit(OVERLAY_STATE, {
                        "state": "ready",
                        "message": f"Etterna: {title}",
                        "game": "etterna",
                    })

            # 2. Check Evaluation state file (ScreenEvaluation results screen)
            eval_data = None
            for name in _EVAL_NAMES:
                eval_data = _read_kv_file(save_dir / name)
                if eval_data:
                    break

            if eval_data and eval_data.get("state") == "7":
                eval_ts = _eval_id(eval_data)
                if eval_ts and eval_ts != last_eval_ts:
                    last_eval_ts = eval_ts
                    last_playing_state = False
                    try:
                        eval_acc = float(eval_data.get("accuracy", 0.0) or 0.0)
                    except ValueError:
                        eval_acc = 0.0
                    eval_failed = (eval_data.get("failed") == "1")
                    eval_grade = _GRADES.get(eval_data.get("wife_grade", "")) or _grade_of(eval_acc)
                    try:
                        eval_judge = int(eval_data.get("judge") or 0)
                    except ValueError:
                        eval_judge = 0

                    eval_hits = _hits_of(eval_data.get("osu", "").split())

                    logger.info("etterna_source: Evaluation results detected -> acc=%.2f%% failed=%s grade=%s judge=%s", eval_acc, eval_failed, eval_grade, eval_judge)
                    event_bus.emit(MUSIC_TIME, {
                        "ms": last_total_time_ms,
                        "total_ms": last_total_time_ms,
                        "playing": False,
                        "wall": time.time(),
                        "speed": rate,
                        "game_state": 3 if eval_failed else 7,
                        "gameplay_accuracy": eval_acc,
                        "results_accuracy": eval_acc,
                        "grade": eval_grade,
                        "judge": eval_judge,
                        # the same hits as osu! counts them, for the dan they are worth
                        "hits": eval_hits,
                        "osu_accuracy": _osu_accuracy(eval_hits),
                        "game": "etterna",
                    })

            # A play is over once the game shows the menu or the results, even if it
            # never said so (leaving with Esc, in themes with an older bridge)
            over_at = _written_at(save_dir / _MENU_NAME)
            if eval_data and eval_data.get("state") == "7":
                over_at = max(over_at, _written_at(save_dir / name))

            # 3. Check Gameplay state file (ScreenGameplay playing / position)
            is_playing = False
            gameplay_data = None
            for name in _GAMEPLAY_NAMES:
                gameplay_data = _read_kv_file(save_dir / name)
                if gameplay_data:
                    gameplay_file = save_dir / name
                    break

            if gameplay_data:
                is_playing = (gameplay_data.get("playing") == "1") and _written_at(gameplay_file) > over_at
                try:
                    music_s = float(gameplay_data.get("music_seconds", 0.0) or 0.0)
                except ValueError:
                    music_s = 0.0

                if not bridge_data:
                    # a play whose chart is not known yet: only it knows its rate
                    try:
                        rate = float(gameplay_data.get("rate") or 1.0)
                    except ValueError:
                        rate = 1.0

                now_wall = time.time()
                cur_music_ms = 0
                loading = gameplay_data.get("started") == "0"
                if is_playing:
                    # The song is where the game said when it wrote the file, plus
                    # the time since: right after a restart, and also when
                    # DanOverlay starts in the middle of a play
                    age = max(0.0, now_wall - _written_at(gameplay_file))
                    if loading:
                        is_playing = age < _LOADING_MAX_S
                    else:
                        cur_music_ms = int((music_s + age * rate) * 1000)
                        # the game was closed in the middle of a play: it never said so
                        is_playing = not last_end_ms or cur_music_ms < last_end_ms + _TAIL_MAX_MS

                if is_playing:
                    last_playing_state = True
                    # the pages carry the song forward between reports
                    if abs(now_wall - last_music_emit_time) >= _PLAY_EMIT_S:
                        last_music_emit_time = now_wall
                        said = tail.read(save_dir / _HITS_NAME, gameplay_data.get("play", "")) if wants.on else None
                        hits, wife, judge = said or (None, None, 0)
                        event_bus.emit(MUSIC_TIME, {
                            "ms": cur_music_ms,
                            "total_ms": last_end_ms or last_total_time_ms,
                            "first_ms": last_first_ms,
                            "end_ms": last_end_ms,
                            "playing": True,
                            "paused": loading,       # nothing sounds yet
                            "wall": now_wall,
                            "speed": rate,
                            "game_state": 2,
                            "game": "etterna",
                            "hits": hits,
                            "wife": wife,
                            "judge": judge,
                            "grade": _grade_of(wife) if hits else "",
                        })
                elif last_playing_state:
                    last_playing_state = False
                    tail.close()
                    event_bus.emit(MUSIC_TIME, {
                        "ms": int(music_s * 1000),
                        "total_ms": last_total_time_ms,
                        "playing": False,
                        "wall": now_wall,
                        "speed": rate,
                        "game_state": 0,
                        "game": "etterna",
                    })

            # 4. The menu: the preview of the selected song
            now_wall = time.time()
            preview = None
            if bridge_data and not is_playing and last_bridge_key == current_key:
                preview = _preview_now(save_dir, song_dir, last_audio_path, now_wall)
            changed = (preview and (preview["said"], preview["paused"])) != (last_preview and (last_preview["said"], last_preview["paused"]))
            if changed or (preview and now_wall - last_music_emit_time >= _PREVIEW_EMIT_S):
                last_music_emit_time = now_wall
                if preview or not is_playing:
                    at = preview or last_preview
                    event_bus.emit(MUSIC_TIME, {
                        "ms": at["ms"],
                        "total_ms": last_end_ms or last_total_time_ms,
                        "playing": False,
                        "preview": preview is not None,
                        "paused": preview is None or preview["paused"],
                        "wall": now_wall,
                        "speed": at["speed"],
                        "game_state": 5,
                        "game": "etterna",
                    })
                last_preview = preview

            time.sleep(poll_interval)

        except Exception:
            logger.exception("etterna_source: unexpected error in poll loop")
            time.sleep(1.0)

    tail.close()
    wants.on = False
    wants.tell(save_dir)
