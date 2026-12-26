"""mock_tosu.py -- a stand-in for tosu, to test DanOverlay without osu! running.

Serves the parts of tosu DanOverlay reads (HTTP /json, WebSocket /ws and
/websocket/v2) and walks through a folder of .osu files, selecting the next one
every few seconds, optionally cycling HT / NM / DT.  Standard library only.

    python tools/compat/mock_tosu.py --songs path/to/folder/with/osu/files
    python tools/compat/mock_tosu.py --songs DIR --interval 6 --mods NM,DT,HT --port 24050

It is a test tool: it never talks to osu! or to the real tosu, and it binds to
127.0.0.1 only.

With --play it also plays each selected map (state 2, then the results screen,
state 7, then the menu again), reporting the song time and judgement counts
drawn for a target accuracy per stage (Dan ~ REFORM ~ marathons: one value per
stage, found as the overlay does: a break followed by a new timing point):

    python tools/compat/mock_tosu.py --songs DIR --play --acc 97.4,97.3,98.6,96.2
    python tools/compat/mock_tosu.py --songs DIR --play --speedup 8 --start-at 110000
    python tools/compat/mock_tosu.py --songs DIR --match EXTRA-ALPHA --play --client lazer

It serves /files/beatmap/file, /files/beatmap/audio and /files/beatmap/background
of the selected map, as tosu does.
"""

from __future__ import annotations

import argparse
import base64
import bisect
import random
import hashlib
import json
import os
import socket
import struct
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
_MOD_BITS = {"NM": 0, "DT": 64, "HT": 256, "NC": 512 | 64, "V2": 1 << 29}


def _osu_meta(path: str) -> dict:
    meta = {"artist": "", "title": "", "version": "", "mapper": "", "bg": "", "cs": 4}
    section = ""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if line.startswith("[") and line.endswith("]"):
                    section = line
                    continue
                if section == "[Metadata]" and ":" in line:
                    k, v = line.split(":", 1)
                    key = {"Artist": "artist", "Title": "title", "Version": "version",
                           "Creator": "mapper"}.get(k.strip())
                    if key:
                        meta[key] = v.strip()
                elif section == "[Difficulty]" and line.startswith("CircleSize:"):
                    try:
                        meta["cs"] = int(float(line.split(":", 1)[1]))
                    except ValueError:
                        pass
                elif section == "[Events]" and line.startswith("0,0,"):
                    parts = line.split(",")
                    if len(parts) >= 3:
                        meta["bg"] = parts[2].strip().strip('"')
                elif section == "[HitObjects]":
                    break
    except OSError:
        pass
    return meta


def _osu_chart(path: str) -> dict:
    """Notes, breaks, uninherited timing points and audio file of a .osu."""
    section, notes, breaks, reds, audio = "", [], [], [], ""
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("//"):
                continue
            if line[0] == "[" and line[-1] == "]":
                section = line
                continue
            if section == "[General]" and line.startswith("AudioFilename:"):
                audio = line.split(":", 1)[1].strip()
            elif section == "[Events]":
                p = line.split(",")
                if p[0] in ("2", "Break") and len(p) >= 3:
                    breaks.append((int(float(p[1])), int(float(p[2]))))
            elif section == "[TimingPoints]":
                p = line.split(",")
                if len(p) >= 2 and (len(p) < 7 or p[6].strip() == "1") and float(p[1]) > 0:
                    reds.append(float(p[0]))
            elif section == "[HitObjects]":
                p = line.split(",")
                if len(p) >= 4:
                    t, kind = int(float(p[2])), int(p[3])
                    end = int(float(p[5].split(":")[0])) if kind & 128 and len(p) > 5 else t
                    notes.append((t, max(t, end)))
    notes.sort()
    # stage starts: a break followed by a new uninherited timing point
    starts = [n[0] for n in notes]
    cuts = []
    for bs, be in breaks:
        nxt = next((t for t in starts if t >= be), None)
        if nxt is not None and any(bs <= r <= nxt + 5 for r in reds):
            cuts.append(bs)
    return {"notes": notes, "cuts": cuts, "audio": audio}


_WEIGHT = {"geki": 300, "300": 300, "katu": 200, "100": 100, "50": 50, "0": 0}


class Play:
    """One simulated play: judgement times and drawn results, cumulative."""

    def __init__(self, path: str, md5: str, targets: list[float], client: str,
                 start_ms: int | None, speedup: float, hold: float,
                 pauses: list[int] | None = None, pause_len: float = 2.0):
        chart = _osu_chart(path)
        notes, cuts = chart["notes"], chart["cuts"]
        judged = []   # (time, stage)
        for s, e in notes:
            stage = sum(1 for c in cuts if s >= c)
            if client in ("lazer", "v2") and e > s:
                judged.append((s, stage))     # lazer, and ScoreV2, judge a long note's head and tail
            judged.append((e, stage))          # stable judges it once, on release
        judged.sort()
        rnd = random.Random(md5)
        keys = ("geki", "300", "katu", "100", "50", "0")
        cum = {k: [0] for k in keys}
        for _t, stage in judged:
            target = targets[min(stage, len(targets) - 1)] / 100.0
            p_perfect = min(1.0, max(0.0, (target - 0.475) / 0.525))
            r = rnd.random()
            if r < p_perfect:
                hit = "geki" if rnd.random() < 0.7 else "300"
            else:
                r2 = rnd.random()
                hit = "katu" if r2 < 0.55 else "100" if r2 < 0.85 else "50" if r2 < 0.9 else "0"
            for k in keys:
                cum[k].append(cum[k][-1] + (1 if k == hit else 0))
        self.times = [t for t, _s in judged]
        self.cum = cum
        self.end_ms = max(e for _s, e in notes)
        self.start_ms = start_ms if start_ms is not None else notes[0][0] - 2500
        self.t0 = time.time()
        self.speedup = speedup
        self.hold = hold
        self.finished_at = None
        # pauses: the song stops at these song times for pause_len real seconds
        self.pauses = sorted(p for p in (pauses or []) if p > self.start_ms)
        self.pause_len = pause_len
        self.fail_at: int | None = None     # the player fails here (0 HP; the song stops)

    def song_ms(self) -> int:
        left = time.time() - self.t0          # real seconds since the play started
        song = float(self.start_ms)
        for p in self.pauses:
            need = (p - song) / (1000 * self.speedup)
            if left <= need:
                break
            left -= need
            song = p
            if left <= self.pause_len or p == self.fail_at:
                return int(song)              # paused: the song time stands still
            left -= self.pause_len
        return int(song + left * 1000 * self.speedup)

    def failed(self, ms: int) -> bool:
        return self.fail_at is not None and ms >= self.fail_at

    def hits_at(self, ms: int) -> dict:
        n = bisect.bisect_right(self.times, ms)
        return {k: v[n] for k, v in self.cum.items()}

    @staticmethod
    def accuracy(h: dict, v2: bool = False) -> float:
        """v2: osu!lazer, or osu!stable's ScoreV2: a rainbow 300 is worth 305."""
        total, top = sum(h.values()), 305 if v2 else 300
        return 100.0 * sum((top if k == "geki" else _WEIGHT[k]) * v for k, v in h.items()) / (top * total) if total else 100.0

    def phase(self) -> str:
        ms = self.song_ms()
        if ms < self.end_ms + 1500:
            return "play"
        if self.finished_at is None:
            self.finished_at = time.time()
        return "results" if time.time() - self.finished_at < self.hold else "done"


class State:
    def __init__(self, songs: str, files: list[str], mods: list[str], interval: float):
        self.songs = songs
        self.files = files
        self.mods = mods
        self.interval = interval
        self.index = 0
        self.mod_index = 0
        self.started = time.time()
        self.selected_at = time.time()
        self.lock = threading.Lock()
        self.setting_overrides: dict = {}
        self.command_clients: list = []   # open settings sockets (for relaying)
        # Songs folder reported to clients; set to an unreadable path to test
        # the fallback that fetches the .osu from /files/beatmap/file.
        self.reported_songs: str = ""
        self.client = "stable"
        self.poll = 0.1          # tosu's POLL_RATE (its default is 150 ms, the least 100)
        self.play: Play | None = None
        # Results screen, as tosu does it: for the first moment the score is
        # empty and has no mods.  score: one opened from song select, (mod, rate, acc)
        self.results_delay = 0.6
        self.results_at: float | None = None
        self.score: tuple | None = None

    def start_play(self, targets: list[float], start_ms: int | None, speedup: float, hold: float,
                   pauses: list[int] | None = None, pause_len: float = 2.0):
        with self.lock:
            path = self.files[self.index]
        with open(path, "rb") as fh:
            md5 = hashlib.md5(fh.read()).hexdigest()
        play = Play(path, md5, targets, "v2" if self.mods[self.mod_index] == "V2" else self.client, start_ms, speedup, hold, pauses, pause_len)
        with self.lock:
            self.play = play

    def current_file(self) -> str:
        with self.lock:
            return self.files[self.index]

    def advance(self):
        with self.lock:
            self.mod_index += 1
            if self.mod_index >= len(self.mods):
                self.mod_index = 0
                self.index = (self.index + 1) % len(self.files)
            self.selected_at = time.time()

    def _read_score(self, results: dict, mod: str) -> tuple[int, dict]:
        """(menu mods number, resultsScreen): tosu repeats the score's mods in
        the menu, and both are empty until it has read the score."""
        if self.results_at is None:
            self.results_at = time.time()
        if time.time() - self.results_at < self.results_delay:
            return 0, {"name": "", "score": 0, "accuracy": 0, "mods": {"num": 0, "str": ""}}
        num = _MOD_BITS.get(mod, 0)
        return num, {**results, "name": "Player", "mods": {"num": num, "str": mod}}

    def payload_v2(self) -> dict:
        """The part of tosu's v2 message DanOverlay reads: lazer's exact mods."""
        p = self.payload()
        res, mod, rate = p["resultsScreen"], self.mods[self.mod_index], None
        if self.score is not None:
            mod, rate, _ = self.score
        arr = _lazer_array(mod, rate) if p["menu"]["mods"]["num"] or p["menu"]["state"] != 7 else []
        return {"state": {"number": p["menu"]["state"]}, "play": {"mods": {"array": arr}},
                "resultsScreen": {"playerName": res.get("name", ""), "score": res.get("score", 0),
                                  "accuracy": res.get("accuracy", 0), "mods": {"array": arr}}}

    def payload(self) -> dict:
        with self.lock:
            path = self.files[self.index]
            mod = self.mods[self.mod_index]
            selected_at = self.selected_at
        rel = os.path.relpath(path, self.songs)
        folder, fname = os.path.split(rel)
        meta = _osu_meta(path)
        with open(path, "rb") as fh:
            md5 = hashlib.md5(fh.read()).hexdigest()
        elapsed = int((time.time() - selected_at) * 1000)
        game_state, current, mp3 = 5, elapsed, 180000
        gameplay, results = {}, {}
        play, score = self.play, self.score
        num, rate = _MOD_BITS.get(mod, 0), None
        if score is not None:
            game_state, (smod, rate, acc) = 7, score
            num, results = self._read_score({"score": int(acc * 10000), "accuracy": acc}, smod)
        elif play is not None:
            phase = play.phase()
            ms = min(play.song_ms(), play.end_ms + 1500)
            hits = play.hits_at(ms)
            v2 = self.client == "lazer" or mod == "V2"
            mp3 = play.end_ms + 3000
            if phase == "play":
                game_state, current = 2, ms
                gameplay = {"accuracy": round(Play.accuracy(hits, v2), 2), "hits": dict(hits),
                            "hp": {"normal": 0 if play.failed(ms) else 180, "smooth": 180}}
            elif phase == "results":
                game_state, current = 7, play.end_ms + 1500
                results = dict(hits)
                results["accuracy"] = round(Play.accuracy(hits, v2), 2)
                results["score"] = 900000
                num, results = self._read_score(results, mod)
            else:
                with self.lock:
                    if self.play is play:
                        self.play = None
        return {
            "client": self.client,
            "settings": {"folders": {"songs": self.reported_songs or self.songs}},
            "menu": {
                "state": game_state,
                "mods": {"num": num, "str": mod},
                "bm": {
                    "md5": md5,
                    "path": {"folder": folder, "file": fname, "bg": meta["bg"]},
                    "metadata": {"artist": meta["artist"], "title": meta["title"],
                                 "version": meta["version"], "difficulty": meta["version"],
                                 "mapper": meta["mapper"]},
                    "stats": {"fullSR": 0.0, "CS": meta["cs"]},
                    "time": {"current": current, "full": play.end_ms if play is not None else 0, "mp3": mp3},
                },
            },
            "gameplay": gameplay,
            "resultsScreen": results,
        }


def _lazer_array(mod: str, rate) -> list:
    if mod not in ("HT", "DT", "NC"):
        return []
    return [{"acronym": mod, **({"settings": {"speed_change": rate}} if rate else {})}]


def _ws_frame(text: str) -> bytes:
    data = text.encode("utf-8")
    head = bytearray([0x81])
    n = len(data)
    if n < 126:
        head.append(n)
    elif n < 65536:
        head.append(126)
        head += struct.pack(">H", n)
    else:
        head.append(127)
        head += struct.pack(">Q", n)
    return bytes(head) + data


def _overlay_settings(static_dir: str, folder: str) -> dict:
    """Values tosu would hand an overlay: the defaults in its settings.json."""
    try:
        with open(os.path.join(static_dir, folder, "settings.json"), encoding="utf-8") as fh:
            return {s["uniqueID"]: s.get("value") for s in json.load(fh) if "uniqueID" in s}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _make_handler(state: State, static_dir: str | None = None):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_a):
            pass

        def _static(self, path: str) -> bool:
            if not static_dir:
                return False
            from urllib.parse import unquote
            rel = unquote(path).lstrip("/")
            full = os.path.realpath(os.path.join(static_dir, rel))
            if not full.startswith(os.path.realpath(static_dir)):
                return False
            if os.path.isdir(full):
                full = os.path.join(full, "index.html")
            if not os.path.isfile(full):
                return False
            ctype = {".html": "text/html", ".js": "application/javascript", ".css": "text/css",
                     ".json": "application/json"}.get(os.path.splitext(full)[1], "application/octet-stream")
            with open(full, "rb") as fh:
                body = fh.read()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return True

        def do_GET(self):
            path = urlparse(self.path).path
            if self.headers.get("Upgrade", "").lower() == "websocket":
                return self._websocket(path)
            if path not in ("/json", "/json/v2") and self._static(path):
                return
            if path in ("/files/beatmap/file", "/files/beatmap/audio", "/files/beatmap/background"):
                current = state.current_file()
                target, ctype = current, "text/plain; charset=utf-8"
                if path != "/files/beatmap/file":
                    name = _osu_chart(current)["audio"] if path.endswith("audio") else _osu_meta(current)["bg"]
                    target = os.path.join(os.path.dirname(current), name) if name else ""
                    ext = os.path.splitext(target)[1].lower()
                    ctype = {".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".wav": "audio/wav", ".jpg": "image/jpeg",
                             ".jpeg": "image/jpeg", ".png": "image/png"}.get(ext, "application/octet-stream")
                if not target or not os.path.isfile(target):
                    self.send_response(404)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                with open(target, "rb") as fh:
                    body = fh.read()
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path in ("/json", "/json/v2"):
                body = json.dumps(state.payload()).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _websocket(self, path):
            key = self.headers.get("Sec-WebSocket-Key", "")
            accept = base64.b64encode(hashlib.sha1((key + _GUID).encode()).digest()).decode()
            self.send_response(101)
            self.send_header("Upgrade", "websocket")
            self.send_header("Connection", "Upgrade")
            self.send_header("Sec-WebSocket-Accept", accept)
            self.end_headers()
            sock: socket.socket = self.connection
            alive = threading.Event()
            alive.set()
            lock = threading.Lock()

            def reader():
                # Answer pings, notice closes; payloads from the client are ignored.
                try:
                    while alive.is_set():
                        hdr = self.rfile.read(2)
                        if len(hdr) < 2:
                            break
                        opcode, ln = hdr[0] & 0x0F, hdr[1] & 0x7F
                        if ln == 126:
                            ln = struct.unpack(">H", self.rfile.read(2))[0]
                        elif ln == 127:
                            ln = struct.unpack(">Q", self.rfile.read(8))[0]
                        mask = self.rfile.read(4) if hdr[1] & 0x80 else b"\0\0\0\0"
                        raw = self.rfile.read(ln)
                        data = bytes(b ^ mask[i % 4] for i, b in enumerate(raw))
                        if opcode == 0x8:
                            break
                        if opcode == 0x9:
                            with lock:
                                sock.sendall(bytes([0x8A, len(data)]) + data)
                except OSError:
                    pass
                alive.clear()

            if path == "/websocket/commands":
                return self._commands(sock, alive, lock)
            threading.Thread(target=reader, daemon=True).start()
            try:
                while alive.is_set():
                    if path == "/websocket/v2":
                        msg = json.dumps(state.payload_v2())
                    else:
                        msg = json.dumps(state.payload())
                    with lock:
                        sock.sendall(_ws_frame(msg))
                    time.sleep(state.poll if state.play is not None else 0.25)
            except OSError:
                pass
            alive.clear()
            self.close_connection = True

        def _commands(self, sock, alive, lock):
            """tosu's settings socket.

            getSettings:<folder>           -> {"command": "getSettings", "message": {id: value}}
            saveSettings:<folder>:<json>   -> stored, and relayed to every *other*
                                              copy as {"command": "updateSettings",
                                              "message": [{uniqueID, value}]}, like tosu
            """
            me = (sock, lock)
            with state.lock:
                state.command_clients.append(me)
            try:
                while True:
                    hdr = self.rfile.read(2)
                    if len(hdr) < 2:
                        break
                    opcode, ln = hdr[0] & 0x0F, hdr[1] & 0x7F
                    if ln == 126:
                        ln = struct.unpack(">H", self.rfile.read(2))[0]
                    elif ln == 127:
                        ln = struct.unpack(">Q", self.rfile.read(8))[0]
                    mask = self.rfile.read(4) if hdr[1] & 0x80 else b"\0\0\0\0"
                    raw = self.rfile.read(ln)
                    text = bytes(b ^ mask[i % 4] for i, b in enumerate(raw)).decode("utf-8", "replace")
                    if opcode == 0x8:
                        break
                    if opcode == 0x1 and text.startswith("getSettings:"):
                        from urllib.parse import unquote
                        folder = unquote(text.split(":", 1)[1])
                        values = _overlay_settings(static_dir or "", folder)
                        values.update(state.setting_overrides)
                        with lock:
                            sock.sendall(_ws_frame(json.dumps({"command": "getSettings",
                                                               "message": values})))
                    elif opcode == 0x1 and text.startswith("saveSettings:"):
                        _cmd, _folder, payload = text.split(":", 2)
                        try:
                            items = json.loads(payload)
                        except ValueError:
                            continue
                        for item in items if isinstance(items, list) else []:
                            if isinstance(item, dict) and "uniqueID" in item:
                                state.setting_overrides[item["uniqueID"]] = item.get("value")
                        frame = _ws_frame(json.dumps({"command": "updateSettings", "message": items}))
                        with state.lock:
                            others = [c for c in state.command_clients if c is not me]
                        for other_sock, other_lock in others:
                            try:
                                with other_lock:
                                    other_sock.sendall(frame)
                            except OSError:
                                pass
            except OSError:
                pass
            with state.lock:
                if me in state.command_clients:
                    state.command_clients.remove(me)
            self.close_connection = True

    return Handler


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--songs", required=True, help="folder searched recursively for .osu files")
    ap.add_argument("--interval", type=float, default=8.0, help="seconds per selection")
    ap.add_argument("--mods", default="NM", help="comma list cycled per map: NM,DT,HT,NC")
    ap.add_argument("--limit", type=int, default=0, help="only the first N maps")
    ap.add_argument("--port", type=int, default=24050)
    ap.add_argument("--static", help="folder of overlays served like tosu's static/ folder")
    ap.add_argument("--report-songs", default="",
                    help="songs folder to report instead of the real one (e.g. an unreadable "
                         "Wine path), to test the /files/beatmap/file fallback")
    ap.add_argument("--setting", action="append", default=[],
                    help="override an overlay setting: key=value (repeatable)")
    ap.add_argument("--match", default="", help="only .osu files whose name contains this text")
    ap.add_argument("--play", action="store_true",
                    help="play every selected map: state 2 with time and judgement counts, then results")
    ap.add_argument("--play-delay", type=float, default=4.0, help="seconds in the menu before a play starts")
    ap.add_argument("--acc", default="97.4,97.3,98.6,96.2",
                    help="target accuracy per stage (the last one repeats)")
    ap.add_argument("--speedup", type=float, default=1.0, help="song time runs this many times faster")
    ap.add_argument("--start-at", type=int, default=None, help="song ms the play starts at (default: 2.5 s before the first note)")
    ap.add_argument("--results-hold", type=float, default=10.0, help="seconds on the results screen")
    ap.add_argument("--client", choices=("stable", "lazer"), default="stable",
                    help="lazer judges a long note's head and tail")
    ap.add_argument("--pause-at", default="", help="song ms where the player pauses (comma list)")
    ap.add_argument("--pause-len", type=float, default=2.0, help="real seconds each pause lasts")
    args = ap.parse_args()

    songs = os.path.abspath(args.songs)
    files = sorted(os.path.join(r, f) for r, _d, fs in os.walk(songs)
                   for f in fs if f.lower().endswith(".osu"))
    if args.match:
        files = [f for f in files if args.match.lower() in os.path.basename(f).lower()]
    if args.limit:
        files = files[: args.limit]
    if not files:
        print("no .osu files under", songs)
        return 1
    mods = [m.strip().upper() for m in args.mods.split(",") if m.strip()] or ["NM"]
    state = State(songs, files, mods, args.interval)
    state.reported_songs = args.report_songs
    state.client = args.client
    targets = [float(x) for x in args.acc.split(",") if x.strip()] or [97.0]
    for item in args.setting:
        k, _, v = item.partition("=")
        state.setting_overrides[k.strip()] = (v.lower() == "true") if v.lower() in ("true", "false") else v

    static_dir = os.path.abspath(args.static) if args.static else None
    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), _make_handler(state, static_dir))
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    print("mock tosu on http://127.0.0.1:%d  (%d maps, mods %s, %.0fs each)"
          % (args.port, len(files), "/".join(mods), args.interval), flush=True)
    try:
        while True:
            p = state.payload()["menu"]
            print("  selected: %s  [%s]" % (p["bm"]["path"]["file"], p["mods"]["str"]), flush=True)
            if args.play:
                time.sleep(args.play_delay)
                pauses = [int(x) for x in args.pause_at.split(",") if x.strip()]
                state.start_play(targets, args.start_at, args.speedup, args.results_hold, pauses, args.pause_len)
                print("  playing (accuracy per stage %s, x%g)" % (",".join(map(str, targets)), args.speedup), flush=True)
                while state.play is not None:
                    state.payload()          # advances play -> results -> menu
                    time.sleep(0.2)
                print("  back in the menu", flush=True)
            time.sleep(args.interval)
            state.advance()
    except KeyboardInterrupt:
        pass
    httpd.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
