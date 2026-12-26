"""
Audio visualizer service.

Downloads the current beatmap's audio file from tosu, decodes it to raw
samples, and computes FFT bands at the live playback position.  Pushes
band data directly to the overlay JS via pywebview ``evaluate_js``.

Design notes:
- Loading is done in a background thread so the render loop never blocks.
- Old samples are cleared IMMEDIATELY when the map changes so stale data
  is never shown during the download.
- A RMS-based silence gate rejects genuinely silent chunks before FFT,
  preventing noise from being amplified to 1.0 by the normalizer.
- Bars scale with actual amplitude relative to the song's loudness, so
  quiet passages draw smaller bars (not full-height noise).
"""

import io
import json
import mmap
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

import numpy as np

# ── Locate ffmpeg.exe ────────────────────────────────────────────────────
# PyInstaller --onefile extracts bundled files to sys._MEIPASS at startup.
# In development, fall back to PATH.
def _find_ffmpeg() -> str | None:
    bin_name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    if getattr(sys, "frozen", False):
        mei = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        p = os.path.join(mei, bin_name)
        if os.path.isfile(p):
            if sys.platform != "win32" and not os.access(p, os.X_OK):
                try:
                    os.chmod(p, os.stat(p).st_mode | 0o111)
                except OSError:
                    pass
            return p
    else:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ffmpeg", bin_name)
        if os.path.isfile(p):
            return p
    return shutil.which("ffmpeg")

_FFMPEG_PATH = _find_ffmpeg()

# tosu is on this machine: a system proxy has nothing to do with it
_LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))

# ── constants ────────────────────────────────────────────────────────────
TOSU_AUDIO_URL = "http://127.0.0.1:24050/files/beatmap/audio"
SAMPLE_RATE    = 22050 # 22.05 kHz mono int16 = 4x less RAM than 44.1 kHz float32
NUM_BANDS      = 32
CHUNK_MS       = 16    # ~352 samples at 22050 Hz; zero-padded to FFT_N
FFT_N          = 2048  # 10.77 Hz/bin; 4x faster FFT than 8192 with full log coverage
FFT_FPS        = 30    # 30fps push keeps IPC overhead low; JS rAF lerp interpolates smoothly
LOOKAHEAD_MS   = 33    # match 30fps cadence (~33ms/frame)
_INV_I16       = np.float32(1.0 / 32768.0)

# ── Spectrum, as the website's player draws it (try-vis.js) ─────────────
# 128 bands spaced like hearing from 30 Hz up; the low ones (below 400 Hz)
# from a long window, which tells low notes apart, the rest from a short one.
# The site reads two Web Audio analysers (fftSize 4096 and 2048 at 48 kHz,
# Blackman window, no smoothing); the same windows in time at 22.05 kHz are
# 2048 and 1024 samples.  Values are dB, like getFloatFrequencyData().
SPEC_N         = 128
SPEC_F0        = 30.0
SPEC_F1        = min(16000.0, SAMPLE_RATE / 2 * 0.98)
SPEC_SPLIT     = 400.0
SPEC_LONG      = 2048
SPEC_SHORT     = 1024
SPEC_FLOOR_DB  = -160.0
HITS_MS        = 20    # spacing of the hits of a song (_song_hits)

# RMS silence gate: chunks below this level are treated as silence.
# Calibrated for 16-bit audio normalised to [-1, 1].  Music is typically
# 0.05–0.5 RMS; digital silence is < 0.0005.
SILENCE_RMS  = 0.003
# Minimum reference level used for normalization.  Keeps noise from being
# amplified when the whole track is very quiet.
MIN_REF_RMS  = 0.005


class AudioVisualizer:
    """Analyse beatmap audio and push FFT bands to the overlay."""

    def __init__(self):
        self._samples: np.ndarray | None = None
        self._duration_ms: float = 0.0
        self._ref_rms: float = MIN_REF_RMS   # song-level reference set at load time
        self._loaded_md5: str | None = None
        self._loading_md5: str | None = None  # md5 currently being fetched
        self._failed_md5: str | None = None   # last md5 without audio
        self._decoder = None                  # the ffmpeg at work

        self._lock = threading.Lock()

        # Precompute FFT bin slices once (avoids 32 full-array boolean masks every 33ms)
        self._band_edges = np.logspace(
            np.log10(20 - 0.5),
            np.log10(min(11000, SAMPLE_RATE // 2)),
            NUM_BANDS + 1,
        )
        freqs = np.fft.rfftfreq(FFT_N, 1.0 / SAMPLE_RATE)
        self._band_slices: list[tuple[int, int]] = []
        for i in range(NUM_BANDS):
            lo = int(np.searchsorted(freqs, self._band_edges[i], side="left"))
            hi = int(np.searchsorted(freqs, self._band_edges[i + 1], side="left"))
            self._band_slices.append((lo, hi))
        self._hanning_cache: dict[int, np.ndarray] = {}
        self._padded = np.zeros(FFT_N, dtype=np.float32)

        # Spectrum tables (website bands) and Blackman windows, built once
        self._spec_win: dict[int, np.ndarray] = {}
        for n in (SPEC_LONG, SPEC_SHORT):
            i = np.arange(n, dtype=np.float64)
            # Web Audio's Blackman window (alpha 0.16, period N)
            self._spec_win[n] = (0.42 - 0.5 * np.cos(2 * np.pi * i / n)
                                 + 0.08 * np.cos(4 * np.pi * i / n)).astype(np.float32)
        self._spec_bands: list[tuple] = []
        ratio = SPEC_F1 / SPEC_F0
        for i in range(SPEC_N):
            lo = SPEC_F0 * ratio ** (i / SPEC_N)
            hi = SPEC_F0 * ratio ** ((i + 1) / SPEC_N)
            mid = (lo * hi) ** 0.5
            n = SPEC_LONG if hi < SPEC_SPLIT else SPEC_SHORT
            bins = n // 2
            bw = SAMPLE_RATE / n
            a, z = lo / bw, hi / bw
            if z - a < 1.2:
                # narrower than a bin: read between the two nearest bins
                p = min(bins - 2, mid / bw)
                k = int(p)
                self._spec_bands.append((n, 0, k, p - k))
            else:
                # wider: its loudest bin
                k0 = int(np.ceil(a))
                k1 = min(int(np.floor(z)), bins - 1)
                self._spec_bands.append((n, 1, k0, max(k0, k1)))

        # Set to False on first failed evaluate_js (window closed/disposed)
        # so we stop pushing immediately and suppress further pywebview errors.
        self._window_alive = True

    # ── main loop (runs in its own daemon thread) ─────────────────────
    def run(self, window, estado_global: dict, stop_event: threading.Event):
        interval = 1.0 / FFT_FPS

        while not stop_event.is_set() and self._window_alive:
            t0 = time.perf_counter()
            try:
                md5     = estado_global.get("music_md5", "")
                playing = estado_global.get("music_playing", False)

                # Trigger background load when the map changes.
                # Guard: don't start a second load for the same md5.
                if md5 and md5 != self._loaded_md5 and md5 != self._loading_md5:
                    self._trigger_load(md5, estado_global)

                with self._lock:
                    has_audio = self._samples is not None

                if playing and has_audio:
                    # Lookahead: analyze the audio that will be playing LOOKAHEAD_MS
                    # from now. Since the full audio is pre-loaded, this perfectly
                    # pre-compensates for the push interval + JS lerp delay so bars
                    # respond right as the transient hits the speakers.
                    current_ms = self._interpolate_time(estado_global) + LOOKAHEAD_MS
                    bands = self._compute_bands(current_ms)
                    self._push(window, bands, True, stop_event)
                else:
                    self._push(window, None, False, stop_event)

            except Exception:
                pass

            elapsed   = time.perf_counter() - t0
            sleep_for = interval - elapsed
            if sleep_for > 0:
                time.sleep(sleep_for)

    # ── map change: clear immediately, load in background ────────────
    def _trigger_load(self, md5: str, estado_global: dict):
        self._loading_md5 = md5
        self._stop_decoding()        # the song of a map that was left

        # Wipe old samples right now so the render loop shows silence
        # instead of wrong audio while the new file is downloading.
        with self._lock:
            self._samples    = None
            self._loaded_md5 = None

        t = threading.Thread(
            target=self._load_audio, args=(md5, estado_global), daemon=True
        )
        t.start()

    def unload(self):
        """Another map is selected: nothing of the last one is heard, nor decoded."""
        self._loading_md5 = None
        self._stop_decoding()
        if self._samples is not None:
            with self._lock:
                self._samples = None
                self._loaded_md5 = None

    def _stop_decoding(self):
        proc, self._decoder = self._decoder, None
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass

    def _ffmpeg(self, cmd, out, md5, input=None, timeout=30, creationflags=0):
        """-> (its code, its output if it is a pipe).  It ends early when the map is left."""
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE if input is not None else subprocess.DEVNULL,
                                stdout=out, stderr=subprocess.DEVNULL, creationflags=creationflags)
        if self._loading_md5 == md5:
            self._decoder = proc
        else:
            proc.kill()
        try:
            data, _ = proc.communicate(input, timeout=timeout)
        except BaseException:
            proc.kill()
            proc.wait()
            raise
        finally:
            if self._decoder is proc:
                self._decoder = None
        return proc.returncode, data

    def _load_audio(self, md5: str, estado_global: dict):
        try:
            if _FFMPEG_PATH is None:
                return   # ffmpeg not available

            audio_path = estado_global.get("audio_path", "")
            use_file = bool(audio_path and os.path.isfile(audio_path))
            audio_content = None
            if not use_file:
                if estado_global.get("game") == "etterna":
                    return   # tosu only knows osu!'s song
                try:
                    with _LOCAL.open(TOSU_AUDIO_URL, timeout=10) as resp:
                        audio_content = resp.read()
                except Exception:
                    return
                if not audio_content:
                    return

            # Map changed while we were downloading → discard this result.
            if estado_global.get("music_md5", "") != md5:
                return

            # Decode audio directly to compact mono 22050 Hz 16-bit PCM.
            # Pass audio_path straight to ffmpeg when available (zero full-file RAM copy).
            cmd = [
                _FFMPEG_PATH,
                "-v", "error",
                "-i", audio_path if use_file else "pipe:0",
                "-vn",
                "-f", "s16le",
                "-acodec", "pcm_s16le",
                "-ar", str(SAMPLE_RATE),
                "-ac", "1",
                "pipe:1",
            ]
            flags = dict(
                input=None if use_file else audio_content,
                timeout=30,
                creationflags=(
                    (subprocess.CREATE_NO_WINDOW | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0x00004000))
                    if sys.platform == "win32" else 0
                ),
            )
            # int16 directly (2 bytes/sample instead of float32 4 bytes/sample)
            raw_i16 = self._decode_to_file(cmd, md5, flags)
            if self._loading_md5 != md5:
                return   # another map was selected meanwhile
            if raw_i16 is None:                 # no room or no right to write: in memory
                code, data = self._ffmpeg(cmd, subprocess.PIPE, md5, **flags)
                if code != 0 or not data:
                    return
                raw_i16 = np.frombuffer(data, dtype=np.int16)
                data = None
            audio_content = None
            if len(raw_i16) < SAMPLE_RATE:
                return   # too short to be useful

            duration_ms = (len(raw_i16) / SAMPLE_RATE) * 1000.0

            # ── Reference RMS (computed in small int16 slices: ~0 extra peak RAM) ──
            win_size = SAMPLE_RATE
            rms_vals = []
            inv_scale = 1.0 / 32768.0
            for i in range(0, len(raw_i16) - win_size, win_size):
                seg = raw_i16[i : i + win_size].astype(np.float32)
                rms_vals.append(float(np.sqrt(np.mean(seg * seg))) * inv_scale)
            ref = float(np.percentile(rms_vals, 90)) if rms_vals else MIN_REF_RMS

            if self._loading_md5 != md5:
                return
            with self._lock:
                self._samples      = raw_i16
                self._duration_ms  = duration_ms
                self._ref_rms      = max(ref, MIN_REF_RMS)
                self._loaded_md5   = md5

        except Exception:
            pass
        finally:
            if self._loaded_md5 != md5 and self._loading_md5 == md5:
                self._failed_md5 = md5
            if self._loading_md5 == md5:
                self._loading_md5 = None

    def _decode_to_file(self, cmd, md5, flags):
        """The song in a temporary file without a name, seen as an array.

        A song is 5 MB for every 2 minutes.  Kept in memory it stays next to the
        game for as long as it plays, and twice that while ffmpeg hands it over.
        Here ffmpeg writes it, and only the fraction of a second that is drawn is in
        memory: the rest are pages of a file, which the system takes back whenever it
        wants.  The file goes with the array, also if the program is killed.
        None: it could not be written."""
        # Linux: /tmp is memory in most distributions
        folder = None
        if sys.platform != "win32":
            folder = os.path.join(os.path.expanduser("~"), ".config", "DanOverlay")
            if not os.path.isdir(folder):
                folder = None
        try:
            with tempfile.TemporaryFile(dir=folder) as out:
                code, _ = self._ffmpeg(cmd, out, md5, **flags)
                if code != 0 or os.fstat(out.fileno()).st_size < 2:
                    return None
                return np.frombuffer(mmap.mmap(out.fileno(), 0, access=mmap.ACCESS_READ), dtype=np.int16)
        except (OSError, ValueError):
            return None

    def forget_pages(self):
        """Linux counts the parts of the song already read as the program's until
        the system needs them: it is told that they can go."""
        with self._lock:
            pages = getattr(self._samples, "base", None)
        pages = getattr(pages, "obj", pages)            # numpy keeps it inside a memoryview
        if isinstance(pages, mmap.mmap) and hasattr(pages, "madvise"):
            try:
                pages.madvise(mmap.MADV_DONTNEED)
            except (OSError, ValueError):
                pass

    # ── time interpolation ───────────────────────────────────────────
    @staticmethod
    def _interpolate_time(estado_global: dict) -> float:
        """Advance past the last tosu poll using wall-clock elapsed time."""
        base_ms = estado_global.get("music_time_ms", 0)
        wall    = estado_global.get("music_time_wall", 0)
        speed   = estado_global.get("mod_speed_actual", 1.0)
        if wall:
            elapsed_wall_ms = (time.time() - wall) * 1000
            return base_ms + elapsed_wall_ms * speed
        return base_ms

    # ── FFT computation ──────────────────────────────────────────────
    def _compute_bands(self, time_ms: float) -> list[float]:
        with self._lock:
            if self._samples is None:
                return [0.0] * NUM_BANDS

            # Use a causal window: the chunk ends exactly at time_ms so the
            # FFT always represents audio up to the current moment.  This is
            # tighter for sync than a centered window (no future-audio leakage).
            N      = int((CHUNK_MS / 1000.0) * SAMPLE_RATE)
            end    = min(len(self._samples), int((time_ms / 1000.0) * SAMPLE_RATE))
            start  = max(0, end - N)

            if end - start < 64:
                return [0.0] * NUM_BANDS

            chunk   = self._samples[start:end].astype(np.float32) * _INV_I16
            ref_rms = self._ref_rms

        # ── Silence gate ────────────────────────────────────────────
        rms = float(np.sqrt(np.mean(chunk * chunk)))
        if rms < SILENCE_RMS:
            return [0.0] * NUM_BANDS

        amp_scale = min(1.0, rms / ref_rms)

        # ── FFT (reusable zero-padded buffer + precomputed window & slices) ──
        n_c = len(chunk)
        win = self._hanning_cache.get(n_c)
        if win is None:
            win = np.hanning(n_c).astype(np.float32)
            if len(self._hanning_cache) > 8:
                self._hanning_cache.clear()
            self._hanning_cache[n_c] = win
        padded = self._padded
        padded[:n_c] = chunk * win
        if n_c < FFT_N:
            padded[n_c:] = 0.0
        fft_mag = np.abs(np.fft.rfft(padded))

        bands: list[float] = []
        for lo, hi in self._band_slices:
            bands.append(float(fft_mag[lo:hi].mean()) if hi > lo else -1.0)

        # Fill any bands that had no FFT bins (logarithmic gaps at low freq)
        for i in range(NUM_BANDS):
            if bands[i] >= 0:
                continue
            lo_v = next((bands[j] for j in range(i - 1, -1, -1) if bands[j] >= 0), 0.0)
            hi_v = next((bands[j] for j in range(i + 1, NUM_BANDS) if bands[j] >= 0), 0.0)
            bands[i] = (lo_v + hi_v) * 0.5

        mx = max(bands)
        if mx == 0:
            return [0.0] * NUM_BANDS
        inv_mx = amp_scale / mx
        return [round(min(1.0, b * inv_mx), 3) for b in bands]

    def _compute_spectrum(self, time_ms: float) -> list[int] | None:
        """128 dB values (whole dB) of the audio around time_ms.

        The windows are centred on time_ms: the whole song is in memory, so
        the spectrum can describe the instant itself instead of the last
        93 ms before it (a causal window shows the bass ~46 ms late).
        """
        with self._lock:
            samples = self._samples
        if samples is None:
            return None
        centre = int((time_ms / 1000.0) * SAMPLE_RATE)
        total = len(samples)
        if centre <= 0 or centre >= total:
            return None
        db = {}
        for n in (SPEC_LONG, SPEC_SHORT):
            a = centre - n // 2
            seg = samples[max(0, a):min(total, a + n)]
            buf = np.zeros(n, dtype=np.float32)
            off = max(0, -a)
            buf[off:off + len(seg)] = seg * _INV_I16
            mag = np.abs(np.fft.rfft(buf * self._spec_win[n]))[: n // 2] * (1.0 / n)
            np.maximum(mag, 1e-12, out=mag)
            # Python lists: 128 small reads are far cheaper than numpy slices
            db[n] = np.maximum(20.0 * np.log10(mag), SPEC_FLOOR_DB).tolist()
        out = []
        for n, kind, k, v in self._spec_bands:
            x = db[n]
            if kind == 0:
                val = x[k] * (1.0 - v) + x[k + 1] * v
            else:
                val = max(x[k:v + 1])
            out.append(int(round(val)))
        return out

    def song_envelope(self, step_ms: int = 100) -> dict | None:
        """The whole loaded song, one value per step_ms:
          low     its low end (30-160 Hz), 0-1000 next to its loudest: which
                  parts are calm (the pulses of the skins)
          energy  low end + everything + highs, each against the song's own
                  average, x100: where it jumps, the song drops (beat/drops.js)
          hits    how hard the drums hit, every hits_ms (_song_hits)
        In small blocks: under a second and 2 MB of work for a 7 minute song, once."""
        with self._lock:
            samples = self._samples
        if samples is None or len(samples) < SPEC_LONG:
            return None
        n, hop = SPEC_LONG, int(SAMPLE_RATE * step_ms / 1000)
        bw = SAMPLE_RATE / n
        a, z = int(np.ceil(30 / bw)), int(160 / bw) + 1
        h0, h1 = int(2500 / bw), int(5500 / bw)
        win = (self._spec_win[n] * _INV_I16).astype(np.float32)
        starts = np.arange(0, len(samples) - n + 1, hop)
        cols = np.empty((3, len(starts)), dtype=np.float32)
        for i in range(0, len(starts), 64):
            idx = starts[i:i + 64, None] + np.arange(n)[None, :]
            mag = np.abs(np.fft.rfft(samples[idx] * win, axis=1))[:, :h1]
            cols[0, i:i + 64] = mag[:, a:z].sum(axis=1)
            cols[1, i:i + 64] = np.sqrt((mag * mag).sum(axis=1))
            cols[2, i:i + 64] = mag[:, h0:].sum(axis=1)
        # centred windows: value k describes k * step_ms
        pad = int(round(n / 2 / hop))
        cols = np.concatenate([np.repeat(cols[:, :1], pad, axis=1), cols], axis=1)
        top = float(cols[0].max())
        low = [0] * cols.shape[1] if top <= 0 else np.rint(cols[0] / top * 1000).astype(int).tolist()
        energy = np.zeros(cols.shape[1], dtype=np.float32)
        for row, weight in zip(cols, (0.4, 0.4, 0.2)):
            v = np.log1p(row / (float(np.percentile(row, 95)) + 1e-9) * 20)
            energy += weight * (v - v.mean()) / (v.std() + 1e-6)
        return {"low": low, "energy": np.rint(energy * 100).astype(int).tolist(),
                "hits": self._song_hits(samples), "hits_ms": HITS_MS}

    @staticmethod
    def _song_hits(samples) -> str:
        """How suddenly the kick (40-130 Hz) and the snare (1.5-7 kHz) get louder,
        next to the hardest hits within a few seconds: one character per HITS_MS,
        0 to z.  The pulses use it to know which beats the song really plays
        (beat/pulse-plan.js)."""
        n, half = 512, HITS_MS / 2                         # looked at twice per step
        bw = SAMPLE_RATE / n
        count = int((len(samples) - n) / SAMPLE_RATE * 1000 / half)
        if count < 200:
            return ""
        starts = (np.arange(count) * half * SAMPLE_RATE / 1000).astype(np.int64)
        win = (np.hanning(n) * _INV_I16).astype(np.float32)
        s0, s1 = int(1500 / bw), int(7000 / bw)
        loud = np.empty((2, count), dtype=np.float32)
        for i in range(0, count, 256):
            mag = np.abs(np.fft.rfft(samples[starts[i:i + 256, None] + np.arange(n)[None, :]] * win, axis=1))
            loud[0, i:i + 256] = np.sqrt((mag[:, 1:4] ** 2).sum(axis=1))
            loud[1, i:i + 256] = np.sqrt((mag[:, s0:s1] ** 2).sum(axis=1))
        rise = np.zeros_like(loud)
        rise[:, 2:-2] = np.maximum(0, loud[:, 4:] - loud[:, :-4])          # over 40 ms
        block = int(1000 / half)                           # the hardest hit of each second, and of the 3 around it
        total = np.zeros(count, dtype=np.float32)
        for row, weight in zip(rise, (1.0, 0.6)):
            top = np.array([row[i:i + block].max() for i in range(0, count, block)])
            near = np.array([top[max(0, i - 3):i + 4].max() for i in range(len(top))])
            total += weight * row / np.maximum(np.repeat(near, block)[:count], top.max() * 0.12 + 1e-9)
        lead = int(round(n / 2 / SAMPLE_RATE * 1000 / half))               # centred windows
        total = np.concatenate([np.zeros(lead, dtype=np.float32), total])
        total = total[:len(total) // 2 * 2].reshape(-1, 2).max(axis=1)
        return "".join("0123456789abcdefghijklmnopqrstuvwxyz"[v] for v in np.minimum(35, total * 35).astype(int).tolist())

    # ── push to JS ───────────────────────────────────────────────────
    def _push(self, window, bands: list[float] | None, active: bool,
              stop_event: threading.Event | None = None):
        # Stop early if the window is already known-dead or shutting down.
        if not self._window_alive:
            return
        if stop_event is not None and stop_event.is_set():
            return
        try:
            payload = {"type": "visualizer", "active": active}
            if bands is not None:
                payload["bands"] = bands
            js = "window.__overlayFromPython(" + json.dumps(payload) + ");"
            window.evaluate_js(js)
        except Exception:
            # WebView2 raises ObjectDisposedException when the window has
            # been closed.  Mark the window as dead so we stop calling
            # evaluate_js (and stop pywebview from printing more tracebacks).
            self._window_alive = False
