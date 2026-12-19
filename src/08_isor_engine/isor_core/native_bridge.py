"""
native_bridge.py -- Optional zero-dependency Rust cdylib bridge for ISOR Rewrite.

Transparently accelerates:
  - `extract_kinematics`            (~50x faster than Python loops)
  - `solve_theta_star`              (~35x faster than pure Python)
  - `extract_psychophysical_curve`  (35 continuous-time Critical-Skill roots in ~1.8 ms)
  - `col_streaks` / `row_streaks`   (~40x faster for Graph-TCN sequence features)

Resolves the native library seamlessly across dev checkouts, PyInstaller frozen
bundles (`sys._MEIPASS`), and platform binary directories (`tools/bin/<platform>`).
Falls back cleanly to pure NumPy if `isor_v4_core.{dll,so,dylib}` is not present.
"""
from __future__ import annotations

import ctypes
import os
import platform
import sys
from typing import List, Optional, Tuple

import numpy as np

_c_double_p = ctypes.POINTER(ctypes.c_double)
_c_float_p = ctypes.POINTER(ctypes.c_float)
_c_int32_p = ctypes.POINTER(ctypes.c_int32)
_c_int8_p = ctypes.POINTER(ctypes.c_int8)
_c_uint8_p = ctypes.POINTER(ctypes.c_uint8)
_c_size_p = ctypes.POINTER(ctypes.c_size_t)
_c_size = ctypes.c_size_t
_c_double = ctypes.c_double
_c_float = ctypes.c_float
_c_int32 = ctypes.c_int32


def _platform_tag() -> str:
    machine = platform.machine().lower()
    arch = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(machine, machine)
    osname = "windows" if sys.platform == "win32" else ("macos" if sys.platform == "darwin" else "linux")
    return f"{osname}-{arch}"


def _candidate_search_dirs() -> List[str]:
    dirs: List[str] = []
    base_dir = os.path.dirname(os.path.abspath(__file__))
    dirs.append(base_dir)
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        dirs.append(os.path.join(meipass, "isor_core"))
        dirs.append(meipass)
        dirs.append(os.path.dirname(sys.executable))
    env_bin = os.environ.get("DANOVERLAY_BIN_DIR")
    if env_bin:
        dirs.append(env_bin)
    # Dev checkout: <repo>/tools/bin/<platform_tag> and <repo>/tools/bin
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(base_dir)))
    dirs.append(os.path.join(repo_root, "tools", "bin", _platform_tag()))
    dirs.append(os.path.join(repo_root, "tools", "bin"))
    return dirs


def _load_native_lib() -> Optional[ctypes.CDLL]:
    if os.environ.get("ISOR_DISABLE_RUST", "").strip().lower() in ("1", "true", "yes"):
        return None
    if os.environ.get("ISOR_V4_DISABLE_RUST", "").strip().lower() in ("1", "true", "yes"):
        return None

    env_path = os.environ.get("ISOR_NATIVE_LIB_PATH", "").strip()
    if env_path and os.path.isfile(env_path):
        try:
            lib = ctypes.CDLL(env_path)
            _configure_signatures(lib)
            return lib
        except OSError:
            return None

    if sys.platform == "win32":
        candidates = ("isor_v4_core.dll",)
    elif sys.platform == "darwin":
        candidates = ("libisor_v4_core.dylib", "isor_v4_core.dylib")
    else:
        candidates = ("libisor_v4_core.so", "isor_v4_core.so")

    seen = set()
    for d in _candidate_search_dirs():
        if not d or d in seen or not os.path.isdir(d):
            continue
        seen.add(d)
        for name in candidates:
            path = os.path.join(d, name)
            if os.path.isfile(path):
                try:
                    lib = ctypes.CDLL(path)
                    _configure_signatures(lib)
                    return lib
                except OSError:
                    continue
    return None


def _configure_signatures(lib: ctypes.CDLL) -> None:
    lib.isor_extract_kinematics.argtypes = [
        _c_size, _c_size, _c_double_p, _c_int32_p,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        _c_double_p, _c_double_p, _c_double_p,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        _c_int32_p, _c_int32_p, _c_int32_p,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p,
    ]
    lib.isor_extract_kinematics.restype = None

    lib.isor_row_streaks.argtypes = [_c_size, _c_int32_p, _c_double_p, _c_double_p]
    lib.isor_row_streaks.restype = None

    lib.isor_col_streaks.argtypes = [_c_size, _c_int32_p, _c_float_p, _c_float_p]
    lib.isor_col_streaks.restype = None

    lib.isor_solve_theta_star.argtypes = [
        _c_size, _c_size, _c_size,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        _c_double_p,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        _c_int32_p, _c_int32_p, _c_int32_p, _c_int32_p,
        _c_double_p, _c_double_p,
        _c_double, _c_double, _c_double, _c_double,
        _c_double, _c_int32, _c_double,
    ]
    lib.isor_solve_theta_star.restype = _c_double

    lib.isor_extract_psychophysical_curve.argtypes = [
        _c_size, _c_size, _c_size, _c_double_p,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        _c_double_p,
        _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        _c_int32_p, _c_int32_p, _c_int32_p, _c_int32_p,
        _c_double_p,
        _c_double, _c_double, _c_double, _c_double,
        _c_double_p,
    ]
    lib.isor_extract_psychophysical_curve.restype = None

    # Optional v4.5+ / Rewrite acceleration exports (gracefully degraded if absent in older binaries)
    fn = getattr(lib, "isor_solve_theta_batch", None)
    if fn is not None:
        fn.argtypes = [
            _c_size, _c_size, _c_size,
            _c_double_p, _c_double_p, _c_double_p, _c_double_p, _c_double_p,
            _c_double_p, _c_double_p, _c_double_p, _c_double_p, _c_double_p,
            _c_double_p, _c_double_p, _c_double_p, _c_double_p,
            _c_double_p,
            _c_double_p, _c_double_p, _c_double_p, _c_double_p,
            _c_int32_p, _c_int32_p, _c_int32_p, _c_int32_p,
            _c_double_p, _c_double_p,
            _c_size,
            _c_double_p, _c_double_p, _c_double_p, _c_double_p,
            _c_double_p, _c_int32_p, _c_double_p,
            _c_double_p,
        ]
        fn.restype = None

    fn = getattr(lib, "isor_extract_pd_rest_69", None)
    if fn is not None:
        fn.argtypes = [
            _c_size, _c_size, _c_size, _c_double_p,
            _c_double_p, _c_double_p, _c_double_p, _c_double_p, _c_double_p,
            _c_double_p, _c_double_p, _c_double_p, _c_double_p, _c_double_p,
            _c_double_p, _c_double_p, _c_double_p, _c_double_p,
            _c_double_p,
            _c_double_p, _c_double_p, _c_double_p, _c_double_p,
            _c_int32_p, _c_int32_p, _c_int32_p, _c_int32_p,
            _c_double_p, _c_double_p, _c_double_p, _c_double_p, _c_double_p, _c_double_p,
            _c_double_p,
            _c_double, _c_double, _c_double, _c_double,
            _c_double_p,
        ]
        fn.restype = None

    fn = getattr(lib, "isor_eval_acc_and_breakdown", None)
    if fn is not None:
        fn.argtypes = [
            _c_double, _c_size, _c_size, _c_size,
            _c_double_p, _c_double_p, _c_double_p, _c_double_p, _c_double_p,
            _c_double_p, _c_double_p, _c_double_p, _c_double_p, _c_double_p,
            _c_double_p, _c_double_p, _c_double_p, _c_double_p,
            _c_double_p,
            _c_double_p, _c_double_p, _c_double_p, _c_double_p,
            _c_int32_p, _c_int32_p, _c_int32_p, _c_int32_p,
            _c_double_p, _c_double_p,
            _c_double, _c_double, _c_double, _c_double,
            _c_int32, _c_int32, _c_double_p,
        ]
        fn.restype = _c_double

    fn = getattr(lib, "isor_event_strain_batch", None)
    if fn is not None:
        fn.argtypes = [
            _c_size, _c_double_p, _c_double_p, _c_double_p, _c_double_p, _c_double_p, _c_double_p,
        ]
        fn.restype = None

    fn = getattr(lib, "isor_exp_lfilter_2ch", None)
    if fn is not None:
        fn.argtypes = [_c_size, _c_double_p, _c_double, _c_double, _c_double_p]
        fn.restype = None

    fn = getattr(lib, "isor_gbdt_predict", None)
    if fn is not None:
        fn.argtypes = [
            _c_size, _c_size, _c_size,
            _c_int32_p, _c_int8_p, _c_int32_p, _c_double_p,
            _c_int32_p, _c_int32_p, _c_double_p, _c_double_p,
        ]
        fn.restype = _c_double

    fn = getattr(lib, "isor_laplacian_kernel", None)
    if fn is not None:
        fn.argtypes = [_c_size, _c_size, _c_float_p, _c_float_p, _c_float_p, _c_float]
        fn.restype = _c_double

    fn = getattr(lib, "isor_tcn_forward", None)
    if fn is not None:
        fn.argtypes = [
            _c_size, _c_size,
            _c_int32_p, _c_int32_p, _c_int32_p, _c_int32_p,
            _c_int32_p, _c_int32_p,
            _c_float_p, _c_size, _c_float_p, _c_size,
            _c_float_p, _c_float_p,
            _c_float_p, _c_float_p,
            _c_int32, _c_float_p, _c_float_p,
            _c_size, _c_size,
            _c_float_p, _c_float_p, _c_float_p, _c_float_p,
            _c_float, _c_float, _c_float,
            _c_float_p, _c_float_p,
            _c_double, _c_double,
            _c_double_p,
        ]
        fn.restype = _c_double

    fn = getattr(lib, "isor_parse_hitobjects", None)
    if fn is not None:
        fn.argtypes = [
            ctypes.c_char_p, _c_size,
            _c_double, _c_double, _c_double, _c_size,
            _c_double_p, _c_int32_p, _c_uint8_p, _c_double_p,
            _c_double_p, _c_int32_p, _c_size_p, _c_size_p,
        ]
        fn.restype = None


NATIVE_LIB: Optional[ctypes.CDLL] = _load_native_lib()


def has_native_core() -> bool:
    return NATIVE_LIB is not None


def _f64_ptr(a: np.ndarray):
    return a.ctypes.data_as(_c_double_p)


def _f32_ptr(a: np.ndarray):
    return a.ctypes.data_as(_c_float_p)


def _i32_ptr(a: np.ndarray):
    return a.ctypes.data_as(_c_int32_p)


def _i8_ptr(a: np.ndarray):
    return a.ctypes.data_as(_c_int8_p)


def _pack_params_36(p) -> np.ndarray:
    return np.array(
        [
            p.beta_jack, p.beta_alt, p.beta_clock, p.beta_cp, p.beta_fat,
            p.p_jack, p.p_col_burst, p.p_col_sus, p.p_hand, p.p_hand_sus,
            p.p_hand_long, p.p_hkb, p.p_bim, p.p_row, p.p_row_sus,
            p.p_row_long, p.p_read, p.tau_slow_s, p.tau_aero_s, p.cp_0,
            p.cp_aero_frac, p.cp_soft_k, p.gamma_fast, p.gamma_slow, p.gamma_aero,
            p.p_slow_fat, p.alpha_choke, p.alpha_choke_med, p.q_choke,
            p.alpha_choke_peak, p.q_choke_peak, p.n_sprint_ref, p.p_hj,
            p.p_anc, p.p_hkb_sus, p.rec_ratio,
        ],
        dtype=np.float64,
    )


def native_col_streaks(row_masks: np.ndarray) -> Optional[Tuple[np.ndarray, np.ndarray]]:
    if NATIVE_LIB is None:
        return None
    m = np.ascontiguousarray(row_masks, dtype=np.int32)
    n_rows = len(m)
    cj = np.empty((4, n_rows), dtype=np.float32)
    ct = np.empty((4, n_rows), dtype=np.float32)
    NATIVE_LIB.isor_col_streaks(n_rows, _i32_ptr(m), _f32_ptr(cj), _f32_ptr(ct))
    return cj, ct


def native_row_streaks(row_masks: np.ndarray) -> Optional[Tuple[np.ndarray, np.ndarray]]:
    if NATIVE_LIB is None:
        return None
    m = np.ascontiguousarray(row_masks, dtype=np.int32)
    n_rows = len(m)
    js = np.empty(n_rows, dtype=np.float64)
    ts = np.empty(n_rows, dtype=np.float64)
    NATIVE_LIB.isor_row_streaks(n_rows, _i32_ptr(m), _f64_ptr(js), _f64_ptr(ts))
    return js, ts


def native_extract_kinematics_arrays(
    row_times_s: np.ndarray,
    row_masks: np.ndarray,
    n_notes: int,
):
    if NATIVE_LIB is None:
        return None
    rt = np.ascontiguousarray(row_times_s, dtype=np.float64)
    rm = np.ascontiguousarray(row_masks, dtype=np.int32)
    n_rows = len(rt)

    row_dt_s = np.empty(n_rows, dtype=np.float64)
    row_counts = np.empty(n_rows, dtype=np.float64)
    row_notes_L = np.empty(n_rows, dtype=np.float64)
    row_notes_R = np.empty(n_rows, dtype=np.float64)

    dt_same_prev = np.empty(n_notes, dtype=np.float64)
    gap_borrow_ratio = np.empty(n_notes, dtype=np.float64)
    r_col_burst = np.empty(n_notes, dtype=np.float64)
    r_col_sus = np.empty(n_notes, dtype=np.float64)
    is_hand_jack = np.empty(n_notes, dtype=np.float64)
    dt_hand_jack = np.empty(n_notes, dtype=np.float64)
    r_col_jack_burst = np.empty(n_notes, dtype=np.float64)
    r_col_jack_sus = np.empty(n_notes, dtype=np.float64)
    r_hand_alt_burst = np.empty(n_notes, dtype=np.float64)
    is_anchor = np.empty(n_notes, dtype=np.float64)
    r_col_anchor_sus = np.empty(n_notes, dtype=np.float64)
    dt_alt_eff = np.empty(n_notes, dtype=np.float64)
    dt_hand_prev = np.empty(n_notes, dtype=np.float64)
    r_hand_sus = np.empty(n_notes, dtype=np.float64)
    r_hand_long = np.empty(n_notes, dtype=np.float64)
    dt_opp_prev = np.empty(n_notes, dtype=np.float64)
    dt_row_prev = np.empty(n_notes, dtype=np.float64)
    r_row_sus = np.empty(n_notes, dtype=np.float64)
    r_row_long = np.empty(n_notes, dtype=np.float64)
    hand_idx = np.empty(n_notes, dtype=np.int32)
    col_idx = np.empty(n_notes, dtype=np.int32)
    row_idx = np.empty(n_notes, dtype=np.int32)
    hand_chord_now = np.empty(n_notes, dtype=np.float64)
    phase_switch = np.empty(n_notes, dtype=np.float64)
    chord_size = np.empty(n_notes, dtype=np.float64)
    chord_to_chord = np.empty(n_notes, dtype=np.float64)
    split_jack = np.empty(n_notes, dtype=np.float64)
    row_jack_extra = np.empty(n_notes, dtype=np.float64)
    clean_roll_run = np.empty(n_notes, dtype=np.float64)
    periodic_roll_run = np.empty(n_notes, dtype=np.float64)
    hand_stay_run = np.empty(n_notes, dtype=np.float64)
    read_entropy = np.empty(n_notes, dtype=np.float64)
    rhythm_irreg = np.empty(n_notes, dtype=np.float64)
    hand_asym = np.empty(n_notes, dtype=np.float64)

    NATIVE_LIB.isor_extract_kinematics(
        n_rows, n_notes, _f64_ptr(rt), _i32_ptr(rm),
        _f64_ptr(row_dt_s), _f64_ptr(row_counts), _f64_ptr(row_notes_L), _f64_ptr(row_notes_R),
        _f64_ptr(dt_same_prev), _f64_ptr(gap_borrow_ratio), _f64_ptr(r_col_burst), _f64_ptr(r_col_sus),
        _f64_ptr(is_hand_jack), _f64_ptr(dt_hand_jack), _f64_ptr(r_col_jack_burst), _f64_ptr(r_col_jack_sus),
        _f64_ptr(r_hand_alt_burst), _f64_ptr(is_anchor), _f64_ptr(r_col_anchor_sus),
        _f64_ptr(dt_alt_eff), _f64_ptr(dt_hand_prev), _f64_ptr(r_hand_sus), _f64_ptr(r_hand_long),
        _f64_ptr(dt_opp_prev), _f64_ptr(dt_row_prev), _f64_ptr(r_row_sus), _f64_ptr(r_row_long),
        _i32_ptr(hand_idx), _i32_ptr(col_idx), _i32_ptr(row_idx),
        _f64_ptr(hand_chord_now), _f64_ptr(phase_switch), _f64_ptr(chord_size), _f64_ptr(chord_to_chord),
        _f64_ptr(split_jack), _f64_ptr(row_jack_extra), _f64_ptr(clean_roll_run), _f64_ptr(periodic_roll_run),
        _f64_ptr(hand_stay_run), _f64_ptr(read_entropy), _f64_ptr(rhythm_irreg), _f64_ptr(hand_asym),
    )
    return (
        row_dt_s, row_counts, row_notes_L, row_notes_R,
        dt_same_prev, gap_borrow_ratio, r_col_burst, r_col_sus,
        is_hand_jack, dt_hand_jack, r_col_jack_burst, r_col_jack_sus,
        r_hand_alt_burst, is_anchor, r_col_anchor_sus,
        dt_alt_eff, dt_hand_prev, r_hand_sus, r_hand_long,
        dt_opp_prev, dt_row_prev, r_row_sus, r_row_long,
        hand_idx, col_idx, row_idx, hand_chord_now, phase_switch,
        chord_size, chord_to_chord, split_jack, row_jack_extra,
        clean_roll_run, periodic_roll_run, hand_stay_run, read_entropy, rhythm_irreg, hand_asym,
    )


def native_solve_theta_star(
    pre,
    w300: float,
    w200: float,
    w100: float,
    w50: float,
    target_acc: float,
    use_choke: bool,
    tol: float,
) -> Optional[float]:
    if NATIVE_LIB is None:
        return None
    p_arr = _pack_params_36(pre.params)
    u_c = np.ascontiguousarray(pre.u_grid, dtype=np.float64)
    return float(
        NATIVE_LIB.isor_solve_theta_star(
            pre.kin.n_notes, pre.kin.n_rows, pre.kin.n_bins,
            _f64_ptr(pre.base_jack_var), _f64_ptr(pre.base_col_burst_var), _f64_ptr(pre.base_col_sus_var),
            _f64_ptr(pre.base_col_hj_var), _f64_ptr(pre.base_col_anc_var),
            _f64_ptr(pre.base_hand_var), _f64_ptr(pre.base_hand_sus_var), _f64_ptr(pre.base_hand_long_var),
            _f64_ptr(pre.base_hkb_var), _f64_ptr(pre.base_hkb_sus_var), _f64_ptr(pre.base_bim_var), _f64_ptr(pre.base_row_var),
            _f64_ptr(pre.base_row_sus_var), _f64_ptr(pre.base_row_long_var), _f64_ptr(pre.base_read_var),
            _f64_ptr(u_c), _f64_ptr(pre.f_fast_note), _f64_ptr(pre.w_lo), _f64_ptr(pre.w_hi),
            _i32_ptr(pre.bin_lo), _i32_ptr(pre.bin_hi), _i32_ptr(pre.hand_idx), _i32_ptr(pre.kin.row_idx),
            _f64_ptr(pre.kin.row_counts), _f64_ptr(p_arr),
            float(w300), float(w200), float(w100), float(w50),
            float(target_acc), 1 if use_choke else 0, float(tol),
        )
    )


def native_extract_psychophysical_curve(
    pre,
    w300: float,
    w200: float,
    w100: float,
    w50: float,
) -> Optional[np.ndarray]:
    if NATIVE_LIB is None:
        return None
    p_arr = _pack_params_36(pre.params)
    u_c = np.ascontiguousarray(pre.u_grid, dtype=np.float64)
    rt = np.ascontiguousarray(pre.kin.row_times_s, dtype=np.float64)
    out = np.empty(35, dtype=np.float64)
    NATIVE_LIB.isor_extract_psychophysical_curve(
        pre.kin.n_notes, pre.kin.n_rows, pre.kin.n_bins, _f64_ptr(rt),
        _f64_ptr(pre.base_jack_var), _f64_ptr(pre.base_col_burst_var), _f64_ptr(pre.base_col_sus_var),
        _f64_ptr(pre.base_col_hj_var), _f64_ptr(pre.base_col_anc_var),
        _f64_ptr(pre.base_hand_var), _f64_ptr(pre.base_hand_sus_var), _f64_ptr(pre.base_hand_long_var),
        _f64_ptr(pre.base_hkb_var), _f64_ptr(pre.base_hkb_sus_var), _f64_ptr(pre.base_bim_var), _f64_ptr(pre.base_row_var),
        _f64_ptr(pre.base_row_sus_var), _f64_ptr(pre.base_row_long_var), _f64_ptr(pre.base_read_var),
        _f64_ptr(u_c), _f64_ptr(pre.f_fast_note), _f64_ptr(pre.w_lo), _f64_ptr(pre.w_hi),
        _i32_ptr(pre.bin_lo), _i32_ptr(pre.bin_hi), _i32_ptr(pre.hand_idx), _i32_ptr(pre.kin.row_idx),
        _f64_ptr(p_arr),
        float(w300), float(w200), float(w100), float(w50),
        _f64_ptr(out),
    )
    return out


def native_solve_theta_batch(
    pre,
    specs: List[Tuple[float, float, float, float, float, bool, float]],
) -> Optional[np.ndarray]:
    """Parallel batch solve of multiple monotone theta* roots in native Rust."""
    fn = getattr(NATIVE_LIB, "isor_solve_theta_batch", None) if NATIVE_LIB is not None else None
    if fn is None:
        return None
    n_t = len(specs)
    if n_t == 0:
        return np.empty(0, dtype=np.float64)
    p_arr = _pack_params_36(pre.params)
    u_c = np.ascontiguousarray(pre.u_grid, dtype=np.float64)
    w300_a = np.array([s[0] for s in specs], dtype=np.float64)
    w200_a = np.array([s[1] for s in specs], dtype=np.float64)
    w100_a = np.array([s[2] for s in specs], dtype=np.float64)
    w50_a = np.array([s[3] for s in specs], dtype=np.float64)
    acc_a = np.array([s[4] for s in specs], dtype=np.float64)
    choke_a = np.array([1 if s[5] else 0 for s in specs], dtype=np.int32)
    tol_a = np.array([s[6] for s in specs], dtype=np.float64)
    out = np.empty(n_t, dtype=np.float64)
    fn(
        pre.kin.n_notes, pre.kin.n_rows, pre.kin.n_bins,
        _f64_ptr(pre.base_jack_var), _f64_ptr(pre.base_col_burst_var), _f64_ptr(pre.base_col_sus_var),
        _f64_ptr(pre.base_col_hj_var), _f64_ptr(pre.base_col_anc_var),
        _f64_ptr(pre.base_hand_var), _f64_ptr(pre.base_hand_sus_var), _f64_ptr(pre.base_hand_long_var),
        _f64_ptr(pre.base_hkb_var), _f64_ptr(pre.base_hkb_sus_var), _f64_ptr(pre.base_bim_var), _f64_ptr(pre.base_row_var),
        _f64_ptr(pre.base_row_sus_var), _f64_ptr(pre.base_row_long_var), _f64_ptr(pre.base_read_var),
        _f64_ptr(u_c), _f64_ptr(pre.f_fast_note), _f64_ptr(pre.w_lo), _f64_ptr(pre.w_hi),
        _i32_ptr(pre.bin_lo), _i32_ptr(pre.bin_hi), _i32_ptr(pre.hand_idx), _i32_ptr(pre.kin.row_idx),
        _f64_ptr(pre.kin.row_counts), _f64_ptr(p_arr),
        n_t,
        _f64_ptr(w300_a), _f64_ptr(w200_a), _f64_ptr(w100_a), _f64_ptr(w50_a),
        _f64_ptr(acc_a), _i32_ptr(choke_a), _f64_ptr(tol_a),
        _f64_ptr(out),
    )
    return out


def native_extract_pd_rest_69(
    pre,
    w300: float,
    w200: float,
    w100: float,
    w50: float,
) -> Optional[np.ndarray]:
    """Extract the 69 non-curve Power-Duration + 4-anchor ScoreV1 features in native Rust."""
    fn = getattr(NATIVE_LIB, "isor_extract_pd_rest_69", None) if NATIVE_LIB is not None else None
    if fn is None:
        return None
    kin = pre.kin
    p_arr = _pack_params_36(pre.params)
    u_c = np.ascontiguousarray(pre.u_grid, dtype=np.float64)
    rt = np.ascontiguousarray(kin.row_times_s, dtype=np.float64)
    out = np.empty(69, dtype=np.float64)
    fn(
        kin.n_notes, kin.n_rows, kin.n_bins, _f64_ptr(rt),
        _f64_ptr(pre.base_jack_var), _f64_ptr(pre.base_col_burst_var), _f64_ptr(pre.base_col_sus_var),
        _f64_ptr(pre.base_col_hj_var), _f64_ptr(pre.base_col_anc_var),
        _f64_ptr(pre.base_hand_var), _f64_ptr(pre.base_hand_sus_var), _f64_ptr(pre.base_hand_long_var),
        _f64_ptr(pre.base_hkb_var), _f64_ptr(pre.base_hkb_sus_var), _f64_ptr(pre.base_bim_var), _f64_ptr(pre.base_row_var),
        _f64_ptr(pre.base_row_sus_var), _f64_ptr(pre.base_row_long_var), _f64_ptr(pre.base_read_var),
        _f64_ptr(u_c), _f64_ptr(pre.f_fast_note), _f64_ptr(pre.w_lo), _f64_ptr(pre.w_hi),
        _i32_ptr(pre.bin_lo), _i32_ptr(pre.bin_hi), _i32_ptr(pre.hand_idx), _i32_ptr(kin.row_idx),
        _f64_ptr(kin.r_col_burst), _f64_ptr(kin.r_col_jack_burst), _f64_ptr(kin.r_hand_long),
        _f64_ptr(kin.r_row_long), _f64_ptr(kin.r_hand_alt_burst), _f64_ptr(kin.r_col_anchor_sus),
        _f64_ptr(p_arr),
        float(w300), float(w200), float(w100), float(w50),
        _f64_ptr(out),
    )
    return out


def native_eval_acc_and_breakdown(
    pre,
    theta: float,
    w300: float,
    w200: float,
    w100: float,
    w50: float,
    use_choke: bool,
    want_breakdown: bool,
) -> Optional[Tuple[float, Optional[np.ndarray]]]:
    """Exact native Rust evaluation of E_eff[Acc_V1(theta)] and optional 8-value breakdown."""
    fn = getattr(NATIVE_LIB, "isor_eval_acc_and_breakdown", None) if NATIVE_LIB is not None else None
    if fn is None:
        return None
    p_arr = _pack_params_36(pre.params)
    u_c = np.ascontiguousarray(pre.u_grid, dtype=np.float64)
    brk = np.empty(8, dtype=np.float64)
    acc = float(
        fn(
            float(theta), pre.kin.n_notes, pre.kin.n_rows, pre.kin.n_bins,
            _f64_ptr(pre.base_jack_var), _f64_ptr(pre.base_col_burst_var), _f64_ptr(pre.base_col_sus_var),
            _f64_ptr(pre.base_col_hj_var), _f64_ptr(pre.base_col_anc_var),
            _f64_ptr(pre.base_hand_var), _f64_ptr(pre.base_hand_sus_var), _f64_ptr(pre.base_hand_long_var),
            _f64_ptr(pre.base_hkb_var), _f64_ptr(pre.base_hkb_sus_var), _f64_ptr(pre.base_bim_var), _f64_ptr(pre.base_row_var),
            _f64_ptr(pre.base_row_sus_var), _f64_ptr(pre.base_row_long_var), _f64_ptr(pre.base_read_var),
            _f64_ptr(u_c), _f64_ptr(pre.f_fast_note), _f64_ptr(pre.w_lo), _f64_ptr(pre.w_hi),
            _i32_ptr(pre.bin_lo), _i32_ptr(pre.bin_hi), _i32_ptr(pre.hand_idx), _i32_ptr(pre.kin.row_idx),
            _f64_ptr(pre.kin.row_counts), _f64_ptr(p_arr),
            float(w300), float(w200), float(w100), float(w50),
            1 if use_choke else 0, 1 if want_breakdown else 0,
            _f64_ptr(brk),
        )
    )
    return acc, (brk if want_breakdown else None)


def native_event_strain_batch(
    dts_raw: np.ndarray,
    uj_r: np.ndarray,
    us_r: np.ndarray,
    ur_r: np.ndarray,
    ut_r: np.ndarray,
) -> Optional[np.ndarray]:
    """Fused native Rust event-driven strain + asymmetric tank extractor (32 floats)."""
    fn = getattr(NATIVE_LIB, "isor_event_strain_batch", None) if NATIVE_LIB is not None else None
    if fn is None:
        return None
    d = np.ascontiguousarray(dts_raw, dtype=np.float64)
    uj = np.ascontiguousarray(uj_r, dtype=np.float64)
    us = np.ascontiguousarray(us_r, dtype=np.float64)
    ur = np.ascontiguousarray(ur_r, dtype=np.float64)
    ut = np.ascontiguousarray(ut_r, dtype=np.float64)
    out = np.empty(32, dtype=np.float64)
    fn(len(d), _f64_ptr(d), _f64_ptr(uj), _f64_ptr(us), _f64_ptr(ur), _f64_ptr(ut), _f64_ptr(out))
    return out


def native_exp_lfilter_2ch(u_grid: np.ndarray, tau_s: float, dt_s: float) -> Optional[np.ndarray]:
    fn = getattr(NATIVE_LIB, "isor_exp_lfilter_2ch", None) if NATIVE_LIB is not None else None
    if fn is None:
        return None
    u_c = np.ascontiguousarray(u_grid, dtype=np.float64)
    out = np.empty_like(u_c)
    fn(u_c.shape[1], _f64_ptr(u_c), float(tau_s), float(dt_s), _f64_ptr(out))
    return out


def native_gbdt_predict(gbdt, x_arr: np.ndarray) -> Optional[float]:
    fn = getattr(NATIVE_LIB, "isor_gbdt_predict", None) if NATIVE_LIB is not None else None
    if fn is None:
        return None
    xc = np.ascontiguousarray(x_arr, dtype=np.float64)
    return float(
        fn(
            len(gbdt.tree_offsets), len(gbdt.is_leaf), len(xc),
            _i32_ptr(gbdt.tree_offsets), _i8_ptr(gbdt.is_leaf), _i32_ptr(gbdt.fidx),
            _f64_ptr(gbdt.thr), _i32_ptr(gbdt.left), _i32_ptr(gbdt.right),
            _f64_ptr(gbdt.val), _f64_ptr(xc),
        )
    )


def native_laplacian_kernel(sv: np.ndarray, dual: np.ndarray, x: np.ndarray, gamma: float) -> Optional[float]:
    fn = getattr(NATIVE_LIB, "isor_laplacian_kernel", None) if NATIVE_LIB is not None else None
    if fn is None:
        return None
    xc = np.ascontiguousarray(x, dtype=np.float32)
    return float(fn(sv.shape[0], sv.shape[1], _f32_ptr(sv), _f32_ptr(dual), _f32_ptr(xc), float(gamma)))


def native_tcn_forward(
    tcn,
    col_feats: np.ndarray,
    speed_gates: Optional[np.ndarray],
    s_chart: float,
    log_n_norm: float,
) -> Optional[Tuple[np.ndarray, float]]:
    """Run one `D4ColumnTCNNumPy` member in parallel AVX2+FMA native Rust."""
    fn = getattr(NATIVE_LIB, "isor_tcn_forward", None) if NATIVE_LIB is not None else None
    if fn is None or getattr(tcn, "_rs_w_flat", None) is None:
        return None
    cf = np.ascontiguousarray(col_feats, dtype=np.float32)
    n_rows = cf.shape[2]
    out_cd = np.empty((4, 3, n_rows), dtype=np.float64)
    has_sp = 1 if (tcn.head_speed_w is not None and speed_gates is not None) else 0
    if has_sp:
        sg_c = np.ascontiguousarray(speed_gates, dtype=np.float32)
        sg_ptr = _f32_ptr(sg_c)
        hsw_ptr = _f32_ptr(tcn._rs_hsw)
        hsb_ptr = _f32_ptr(tcn._rs_hsb)
    else:
        sg_c = None
        sg_ptr = ctypes.cast(0, _c_float_p)
        hsw_ptr = ctypes.cast(0, _c_float_p)
        hsb_ptr = ctypes.cast(0, _c_float_p)

    dm = float(
        fn(
            n_rows, len(tcn.layers),
            _i32_ptr(tcn._rs_c_in), _i32_ptr(tcn._rs_c_out),
            _i32_ptr(tcn._rs_dil), _i32_ptr(tcn._rs_res),
            _i32_ptr(tcn._rs_w_off), _i32_ptr(tcn._rs_b_off),
            _f32_ptr(tcn._rs_w_flat), len(tcn._rs_w_flat),
            _f32_ptr(tcn._rs_b_flat), len(tcn._rs_b_flat),
            _f32_ptr(tcn._rs_ctx_w), _f32_ptr(tcn._rs_ctx_b),
            _f32_ptr(tcn._rs_hw), _f32_ptr(tcn._rs_hb),
            has_sp, hsw_ptr, hsb_ptr,
            tcn._rs_macro_hid, tcn._rs_macro_out,
            _f32_ptr(tcn._rs_mw1), _f32_ptr(tcn._rs_mb1),
            _f32_ptr(tcn._rs_mw2), _f32_ptr(tcn._rs_mb2),
            float(tcn.eps_max), float(tcn.eps_speed), float(tcn.eps_macro),
            _f32_ptr(cf), sg_ptr,
            float(s_chart), float(log_n_norm),
            _f64_ptr(out_cd),
        )
    )
    return out_cd, dm


def native_parse_hitobjects(
    ho_text: str,
    rate: float,
    row_tol_ms: float = 2.0,
    dedup_ms: float = 2.0,
) -> Optional[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
    """Fast native Rust [HitObjects] parser + sort + dedup + row grouper."""
    fn = getattr(NATIVE_LIB, "isor_parse_hitobjects", None) if NATIVE_LIB is not None else None
    if fn is None:
        return None
    ho_bytes = ho_text.encode("utf-8", errors="ignore")
    if not ho_bytes:
        return None
    max_n = ho_bytes.count(b"\n") + 2
    nt = np.empty(max_n, dtype=np.float64)
    nc = np.empty(max_n, dtype=np.int32)
    nl = np.empty(max_n, dtype=np.uint8)
    ne = np.empty(max_n, dtype=np.float64)
    rt = np.empty(max_n, dtype=np.float64)
    rm = np.empty(max_n, dtype=np.int32)
    n_notes = ctypes.c_size_t(0)
    n_rows = ctypes.c_size_t(0)
    fn(
        ho_bytes, len(ho_bytes),
        float(rate), float(row_tol_ms), float(dedup_ms), max_n,
        _f64_ptr(nt), _i32_ptr(nc), nl.ctypes.data_as(_c_uint8_p), _f64_ptr(ne),
        _f64_ptr(rt), _i32_ptr(rm), ctypes.byref(n_notes), ctypes.byref(n_rows),
    )
    nn = int(n_notes.value)
    nr = int(n_rows.value)
    if nn == 0:
        return (
            np.empty(0, dtype=np.float64), np.empty(0, dtype=np.int32),
            np.empty(0, dtype=bool), np.empty(0, dtype=np.float64),
            np.empty(0, dtype=np.float64), np.empty(0, dtype=np.int32),
        )
    return (
        np.ascontiguousarray(nt[:nn]),
        np.ascontiguousarray(nc[:nn]),
        nl[:nn].astype(bool),
        np.ascontiguousarray(ne[:nn]),
        np.ascontiguousarray(rt[:nr]),
        np.ascontiguousarray(rm[:nr]),
    )
