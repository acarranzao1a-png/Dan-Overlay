import math
import os
import sys
import threading
from collections import OrderedDict, defaultdict

import numpy as np

# Ensure this package's directory is on sys.path so that the vendored
# osu_file_parser (Daniel's version, different from Sunny's) can be found.
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

import osu_file_parser as osu_parser

_RAW_PARSE_CACHE: OrderedDict = OrderedDict()
_RAW_PARSE_CACHE_MAX = 16
_RAW_PARSE_LOCK = threading.Lock()

# --- Constants ---

BREAK_ZERO_THRESHOLD_MS = 400
GRAPH_RESAMPLE_INTERVAL_MS = 100
SMOOTH_SIGMA_MS = 800


# --- Helper Functions ---

def gaussian_filter1d(data, sigma, mode="constant", cval=0.0):
    kernel_radius = int(4 * sigma + 0.5)
    x = np.arange(-kernel_radius, kernel_radius + 1)
    kernel = np.exp(-0.5 * (x / sigma) ** 2)
    kernel /= kernel.sum()
    if mode == "constant":
        padded = np.pad(data, kernel_radius, mode="constant", constant_values=cval)
    else:
        padded = np.pad(data, kernel_radius, mode=mode)
    return np.convolve(padded, kernel, mode="valid")


def cumulative_sum(x, f):
    """Vectorised exact cumulative integral of piecewise-constant f on sorted x."""
    F = np.zeros(len(x))
    F[1:] = np.cumsum(f[:-1] * np.diff(x))
    return F


def smooth_on_corners(x, f, window, scale=1.0, mode="sum"):
    """Vectorised sliding-window integral of piecewise-constant f."""
    x = np.asarray(x, dtype=float)
    f = np.asarray(f, dtype=float)
    F = cumulative_sum(x, f)

    a = np.clip(x - window, x[0], x[-1])
    b = np.clip(x + window, x[0], x[-1])

    def _query_vec(q_arr):
        idx = np.searchsorted(x, q_arr) - 1
        idx = np.clip(idx, 0, len(x) - 2)
        return F[idx] + f[idx] * (q_arr - x[idx])

    val = _query_vec(b) - _query_vec(a)

    if mode == "avg":
        span = b - a
        return np.where(span > 0, val / span, 0.0)
    return scale * val


def interp_values(new_x, old_x, old_vals):
    return np.interp(new_x, old_x, old_vals)


def step_interp(new_x, old_x, old_vals):
    indices = np.searchsorted(old_x, new_x, side="right") - 1
    indices = np.clip(indices, 0, len(old_vals) - 1)
    return old_vals[indices]


def rescale_high(sr):
    if sr <= 9:
        return sr
    return 9 + (sr - 9) / 1.2


# --- Preprocessing ---

def _get_raw_parsed(file_path):
    try:
        mtime = os.stat(file_path).st_mtime_ns
    except OSError:
        mtime = 0
    key = (os.path.abspath(file_path), mtime)
    with _RAW_PARSE_LOCK:
        hit = _RAW_PARSE_CACHE.get(key)
        if hit is not None:
            _RAW_PARSE_CACHE.move_to_end(key)
            return hit
    p_obj = osu_parser.parser(file_path)
    p_obj.process()
    p = p_obj.get_parsed_data()
    entry = (p[0], tuple(p[1]), tuple(p[2]), p[5])
    with _RAW_PARSE_LOCK:
        _RAW_PARSE_CACHE[key] = entry
        _RAW_PARSE_CACHE.move_to_end(key)
        while len(_RAW_PARSE_CACHE) > _RAW_PARSE_CACHE_MAX:
            _RAW_PARSE_CACHE.popitem(last=False)
    return entry


def preprocess_file(file_path, mod, rate=None):
    K, cols, starts, od = _get_raw_parsed(file_path)

    if rate is not None:
        r = float(rate)
        note_seq = [(k, int(round(h / r))) for k, h in zip(cols, starts)]
    elif mod == "DT":
        _floor = math.floor
        note_seq = [(k, int(_floor(h * 2 / 3))) for k, h in zip(cols, starts)]
    elif mod == "HT":
        _floor = math.floor
        note_seq = [(k, int(_floor(h * 4 / 3))) for k, h in zip(cols, starts)]
    else:
        note_seq = list(zip(cols, starts))

    x = 0.3 * ((64.5 - math.ceil(od * 3)) / 500) ** 0.5
    x = min(x, 0.6 * (x - 0.09) + 0.09)
    note_seq.sort(key=lambda tup: (tup[1], tup[0]))

    note_seq_by_column = [[] for _ in range(K)]
    for tup in note_seq:
        k = tup[0]
        if 0 <= k < K:
            note_seq_by_column[k].append(tup)

    T = note_seq[-1][1] + 1

    return x, K, T, note_seq, note_seq_by_column


# --- Corner Computation ---

def get_corners(T, note_seq):
    h = np.fromiter((n[1] for n in note_seq), dtype=np.int64, count=len(note_seq))
    hu = np.unique(h)

    raw_base = np.concatenate((hu, hu + 1, hu - 499, hu + 501, np.array([0, T], dtype=np.int64)))
    raw_base = raw_base[(raw_base >= 0) & (raw_base <= T)]
    corners_base = np.unique(raw_base).astype(float)

    raw_A = np.concatenate((hu, hu - 1000, hu + 1000, np.array([0, T], dtype=np.int64)))
    raw_A = raw_A[(raw_A >= 0) & (raw_A <= T)]
    corners_A = np.unique(raw_A).astype(float)

    all_corners = np.union1d(corners_base, corners_A)
    return all_corners, corners_base, corners_A


# --- Key Usage ---

def get_key_usage(K, T, note_seq, base_corners, note_seq_by_column=None):
    bc = np.asarray(base_corners, dtype=float)
    n_bc = len(bc)
    key_usage = {}
    for k in range(K):
        if note_seq_by_column is not None:
            col_list = note_seq_by_column[k]
            if not col_list:
                key_usage[k] = np.zeros(n_bc, dtype=bool)
                continue
            h_arr = np.fromiter((n[1] for n in col_list), dtype=float, count=len(col_list))
        else:
            col_notes = [h for col, h in note_seq if col == k]
            if not col_notes:
                key_usage[k] = np.zeros(n_bc, dtype=bool)
                continue
            h_arr = np.asarray(col_notes, dtype=float)
        starts = np.maximum(h_arr - 150.0, 0.0)
        ends = np.minimum(h_arr + 150.0, T - 1.0)
        lis = np.searchsorted(bc, starts, side="left")
        ris = np.searchsorted(bc, ends, side="left")
        valid = ris > lis
        if not np.any(valid):
            key_usage[k] = np.zeros(n_bc, dtype=bool)
            continue
        diff = np.zeros(n_bc + 1, dtype=np.int32)
        np.add.at(diff, lis[valid], 1)
        np.add.at(diff, ris[valid], -1)
        key_usage[k] = np.cumsum(diff[:-1]) > 0
    return key_usage


def get_key_usage_400(K, T, note_seq, base_corners, note_seq_by_column=None):
    bc = np.asarray(base_corners, dtype=float)
    n_bc = len(bc)
    key_usage_400 = {}
    # Chunk-shifted quadratic difference array: exact 3.75 * (1 - ((bc - s)/400)^2)
    # on (s - 400, s + 400) in O(N + M) time.  `side="right"` excludes bc == s - 400
    # (whose exact contribution is 0.0), and `active > 0` guarantees exact zeros so
    # `compute_anchor`'s `counts > 0` predicate matches bit-for-bit.
    CHUNK = 512
    inv_400 = 1.0 / 400.0
    for k in range(K):
        if note_seq_by_column is not None:
            col_list = note_seq_by_column[k]
            if not col_list:
                key_usage_400[k] = np.zeros(n_bc, dtype=float)
                continue
            col_notes = np.maximum(np.fromiter((n[1] for n in col_list), dtype=float, count=len(col_list)), 0.0)
        else:
            col_notes = np.array([max(h, 0.0) for col, h in note_seq if col == k], dtype=float)
            if len(col_notes) == 0:
                key_usage_400[k] = np.zeros(n_bc, dtype=float)
                continue

        arr_k = np.zeros(n_bc, dtype=float)
        lis = np.searchsorted(bc, col_notes - 400.0, side="right")
        ris = np.searchsorted(bc, col_notes + 400.0, side="left")
        valid = ris > lis
        if not np.any(valid):
            key_usage_400[k] = arr_k
            continue
        lis_v = lis[valid]
        ris_v = ris[valid]
        s_v = col_notes[valid]

        # Process in small bc-index blocks so shifted coordinates stay small (no float64 cancellation)
        for c0 in range(0, n_bc, CHUNK):
            c1 = min(n_bc, c0 + CHUNK)
            lo_n = int(np.searchsorted(ris_v, c0 + 1, side="left"))
            hi_n = int(np.searchsorted(lis_v, c1, side="left"))
            if hi_n <= lo_n:
                continue
            li_b = np.maximum(lis_v[lo_n:hi_n], c0) - c0
            ri_b = np.minimum(ris_v[lo_n:hi_n], c1) - c0
            m_b = ri_b > li_b
            if not np.any(m_b):
                continue
            li_b = li_b[m_b]
            ri_b = ri_b[m_b]
            t_ref = 0.5 * (bc[c0] + bc[c1 - 1])
            s_u = (s_v[lo_n:hi_n][m_b] - t_ref) * inv_400
            u_bc = (bc[c0:c1] - t_ref) * inv_400

            blen = c1 - c0
            d0 = np.zeros(blen + 1, dtype=float)
            d1 = np.zeros(blen + 1, dtype=float)
            cnt = np.zeros(blen + 1, dtype=np.int32)
            c_const = 3.75 * (1.0 - s_u * s_u)
            c_lin = 7.5 * s_u
            np.add.at(d0, li_b, c_const)
            np.add.at(d0, ri_b, -c_const)
            np.add.at(d1, li_b, c_lin)
            np.add.at(d1, ri_b, -c_lin)
            np.add.at(cnt, li_b, 1)
            np.add.at(cnt, ri_b, -1)
            active = np.cumsum(cnt[:-1])
            a0 = np.cumsum(d0[:-1])
            a1 = np.cumsum(d1[:-1])
            val = a0 + u_bc * (a1 - 3.75 * active * u_bc)
            arr_k[c0:c1] = np.where(active > 0, val, 0.0)
        key_usage_400[k] = arr_k
    return key_usage_400


# --- Difficulty Components ---

def compute_anchor(K, key_usage_400, base_corners):
    counts = np.stack([key_usage_400[k] for k in range(K)], axis=1)
    counts = np.sort(counts, axis=1)[:, ::-1]

    nonzero_mask = counts > 0
    n_nz = nonzero_mask.sum(axis=1)

    c0 = counts[:, :-1]
    c1 = counts[:, 1:]
    safe_c0 = np.where(c0 > 0, c0, 1.0)
    ratio = np.where(c0 > 0, c1 / safe_c0, 0.0)
    weight = 1 - 4 * (0.5 - ratio) ** 2

    pair_valid = nonzero_mask[:, :-1] & nonzero_mask[:, 1:]
    walk = np.sum(np.where(pair_valid, c0 * weight, 0.0), axis=1)
    max_walk = np.sum(np.where(pair_valid, c0, 0.0), axis=1)

    raw_anchor = np.where(n_nz > 1, walk / np.maximum(max_walk, 1e-9), 0.0)
    return 1 + np.minimum(raw_anchor - 0.18, 5 * (raw_anchor - 0.22) ** 3)


def compute_Jbar(K, T, x, note_seq_by_column, base_corners):
    def jack_nerfer(delta):
        return 1 - 7e-5 * (0.15 + np.abs(delta - 0.08)) ** (-4)

    J_ks = {k: np.zeros(len(base_corners)) for k in range(K)}
    delta_ks = {k: np.full(len(base_corners), 1e9) for k in range(K)}
    bc = np.asarray(base_corners, dtype=float)

    for k in range(K):
        notes = note_seq_by_column[k]
        if len(notes) < 2:
            continue
        h_arr = np.fromiter((n[1] for n in notes), dtype=float, count=len(notes))
        starts = h_arr[:-1]
        ends = h_arr[1:]
        deltas = 0.001 * (ends - starts)
        # Guard division by zero when two identical-timestamp notes share a column (skipped via ri == li)
        safe_d = np.where(deltas > 0.0, deltas, 1.0)
        vals = safe_d ** -1 * (safe_d + 0.11 * x ** 0.25) ** -1 * jack_nerfer(safe_d)
        lis = np.searchsorted(bc, starts, side="left")
        ris = np.searchsorted(bc, ends, side="left")
        lengths = np.maximum(ris - lis, 0)
        tot = int(lengths.sum())
        if tot > 0:
            i0 = int(lis[0])
            i1 = int(ris[-1])
            if i1 - i0 == tot:
                J_ks[k][i0:i1] = np.repeat(vals, lengths)
                delta_ks[k][i0:i1] = np.repeat(deltas, lengths)
            else:
                for li, ri, delta, val in zip(lis, ris, deltas, vals):
                    if ri > li:
                        J_ks[k][li:ri] = val
                        delta_ks[k][li:ri] = delta

    Jbar_ks = {
        k: smooth_on_corners(base_corners, J_ks[k], window=500, scale=0.001, mode="sum")
        for k in range(K)
    }

    Jbar_stack = np.stack([Jbar_ks[k] for k in range(K)], axis=0)
    delta_stack = np.stack([delta_ks[k] for k in range(K)], axis=0)
    weights = 1.0 / delta_stack
    num = np.sum(np.maximum(Jbar_stack, 0) ** 5 * weights, axis=0)
    den = np.sum(weights, axis=0)
    Jbar = (num / np.maximum(den, 1e-9)) ** 0.2

    return delta_ks, Jbar


def compute_Xbar(K, T, x, note_seq_by_column, active_columns, base_corners, key_usage=None):
    cross_matrix = [
        [-1],
        [0.075, 0.075],
        [0.125, 0.05, 0.125],
        [0.125, 0.125, 0.125, 0.125],
        [0.175, 0.25, 0.05, 0.25, 0.175],
        [0.175, 0.25, 0.175, 0.175, 0.25, 0.175],
        [0.225, 0.35, 0.25, 0.05, 0.25, 0.35, 0.225],
        [0.225, 0.35, 0.25, 0.225, 0.225, 0.25, 0.35, 0.225],
        [0.275, 0.45, 0.35, 0.25, 0.05, 0.25, 0.35, 0.45, 0.275],
        [0.275, 0.45, 0.35, 0.25, 0.275, 0.275, 0.25, 0.35, 0.45, 0.275],
        [0.325, 0.55, 0.45, 0.35, 0.25, 0.05, 0.25, 0.35, 0.45, 0.55, 0.325],
    ]
    cross_coeff = cross_matrix[K]
    X_ks = {k: np.zeros(len(base_corners)) for k in range(K + 1)}
    fast_cross = {k: np.zeros(len(base_corners)) for k in range(K + 1)}
    bc = np.asarray(base_corners, dtype=float)

    for k in range(K + 1):
        if k == 0:
            notes_in_pair = note_seq_by_column[0]
        elif k == K:
            notes_in_pair = note_seq_by_column[K - 1]
        else:
            notes_in_pair = sorted(
                note_seq_by_column[k - 1] + note_seq_by_column[k], key=lambda t: t[1]
            )

        if len(notes_in_pair) < 2:
            continue

        h_arr = np.fromiter((n[1] for n in notes_in_pair), dtype=float, count=len(notes_in_pair))
        starts = h_arr[:-1]
        ends = h_arr[1:]
        deltas = 0.001 * (ends - starts)
        vals = 0.16 * np.maximum(x, deltas) ** -2
        fc_vals = np.maximum(0.0, 0.4 * np.maximum(deltas, max(0.06, 0.75 * x)) ** -2 - 80.0)
        lis = np.searchsorted(bc, starts, side="left")
        ris = np.searchsorted(bc, ends, side="left")

        if key_usage is not None:
            if k == 0 or k == K:
                vals = vals * (1.0 - cross_coeff[k])
            else:
                ku_l = key_usage[k - 1]
                ku_r = key_usage[k]
                inact = ((~ku_l[lis]) & (~ku_l[ris])) | ((~ku_r[lis]) & (~ku_r[ris]))
                vals = np.where(inact, vals * (1.0 - cross_coeff[k]), vals)
            lengths = np.maximum(ris - lis, 0)
            tot = int(lengths.sum())
            if tot > 0:
                i0 = int(lis[0])
                i1 = int(ris[-1])
                if i1 - i0 == tot:
                    X_ks[k][i0:i1] = np.repeat(vals, lengths)
                    fast_cross[k][i0:i1] = np.repeat(fc_vals, lengths)
                else:
                    for i in range(len(starts)):
                        li = lis[i]
                        ri = ris[i]
                        if ri > li:
                            X_ks[k][li:ri] = vals[i]
                            fast_cross[k][li:ri] = fc_vals[i]
        else:
            for i in range(len(starts)):
                li = lis[i]
                ri = ris[i]
                if ri <= li:
                    continue
                val = vals[i]
                left_inactive = (k - 1) not in active_columns[li] and (k - 1) not in active_columns[ri]
                right_inactive = k not in active_columns[li] and k not in active_columns[ri]
                if left_inactive or right_inactive:
                    val *= 1 - cross_coeff[k]
                X_ks[k][li:ri] = val
                fast_cross[k][li:ri] = fc_vals[i]

    # Vectorised X_base: replaces O(corners * K) Python loop with numpy ops
    X_ks_arr = np.stack([X_ks[k] for k in range(K + 1)], axis=0)   # (K+1, corners)
    coeff_arr = np.array(cross_coeff)[:, np.newaxis]                 # (K+1, 1)
    X_base = np.sum(X_ks_arr * coeff_arr, axis=0)                   # (corners,)

    fc_arr = np.stack([fast_cross[k] for k in range(K + 1)], axis=0)
    for k in range(K):
        X_base += np.sqrt(fc_arr[k] * cross_coeff[k] * fc_arr[k + 1] * cross_coeff[k + 1])

    return smooth_on_corners(base_corners, X_base, window=500, scale=0.001, mode="sum")


def compute_Pbar(K, T, x, note_seq, anchor, base_corners):
    def stream_booster(delta):
        bpm = np.clip(7.5 / delta, 0, 420)
        primary = 0.10 / (1 + np.exp(-0.06 * (bpm - 175)))
        secondary = np.where(
            (bpm >= 200) & (bpm <= 350),
            0.30 * (1 - np.exp(-0.02 * (bpm - 200))),
            0.0,
        )
        return 1 + primary + secondary

    P_step = np.zeros(len(base_corners))
    bc = np.asarray(base_corners, dtype=float)
    if len(note_seq) > 1:
        h_all = np.fromiter((n[1] for n in note_seq), dtype=float, count=len(note_seq))
        h_ls = h_all[:-1]
        h_rs = h_all[1:]
        delta_times = h_rs - h_ls
        lis = np.searchsorted(bc, h_ls, side="left")
        ris = np.searchsorted(bc, h_rs, side="left")
        base_inc = (0.08 * x ** -1 * (1 - 24 * x ** -1 * (x / 6) ** 2)) ** 0.25
        spike_val = 1000 * (0.02 * (4 / x - 24)) ** 0.25

        zero_mask = delta_times < 1e-9
        if np.any(zero_mask):
            z_lis = lis[zero_mask]
            z_ris = np.searchsorted(bc, h_ls[zero_mask], side="right")
            one_step = (z_ris - z_lis) == 1
            if np.all(one_step):
                np.add.at(P_step, z_lis, spike_val)
            else:
                for li, ri_sp in zip(z_lis, z_ris):
                    if ri_sp > li:
                        P_step[li:ri_sp] += spike_val

        pos_mask = (~zero_mask) & (ris > lis)
        if np.any(pos_mask):
            p_lis = lis[pos_mask]
            p_ris = ris[pos_mask]
            deltas = 0.001 * delta_times[pos_mask]
            b_vals = np.maximum(stream_booster(deltas), 1.0)
            short_mask = deltas < (2 * x / 3)
            inc = np.empty_like(deltas)
            if np.any(short_mask):
                ds = deltas[short_mask]
                inc[short_mask] = (ds ** -1) * ((0.08 * x ** -1 * (1 - 24 * x ** -1 * (ds - x / 2) ** 2)) ** 0.25) * b_vals[short_mask]
            long_mask = ~short_mask
            if np.any(long_mask):
                inc[long_mask] = (deltas[long_mask] ** -1) * base_inc * b_vals[long_mask]

            lengths = p_ris - p_lis
            tot = int(lengths.sum())
            i0 = int(p_lis[0])
            i1 = int(p_ris[-1])
            if i1 - i0 == tot:
                inc_exp = np.repeat(inc, lengths)
                seg_anchor = anchor[i0:i1]
                P_step[i0:i1] += np.minimum(inc_exp * seg_anchor, np.maximum(inc_exp, inc_exp * 2 - 10))
            else:
                for li, ri, iv in zip(p_lis, p_ris, inc):
                    seg_anchor = anchor[li:ri]
                    P_step[li:ri] += np.minimum(iv * seg_anchor, max(iv, iv * 2 - 10))

    return smooth_on_corners(base_corners, P_step, window=500, scale=0.001, mode="sum")


def compute_Abar(K, T, x, note_seq_by_column, active_columns, delta_ks, A_corners, base_corners, key_usage=None):
    A_step = np.ones(len(A_corners))
    bc_idx = np.clip(np.searchsorted(base_corners, A_corners), 0, len(base_corners) - 1)

    if key_usage is not None:
        ku_A = [key_usage[k][bc_idx] for k in range(K)]
        dk_A = [delta_ks[k][bc_idx] for k in range(K)]
        for k0 in range(K - 1):
            active_k0 = ku_A[k0]
            if not np.any(active_k0):
                continue
            between_clear = np.ones(len(A_corners), dtype=bool)
            for k1 in range(k0 + 1, K):
                pair_mask = active_k0 & ku_A[k1] & between_clear
                if np.any(pair_mask):
                    dk0 = dk_A[k0][pair_mask]
                    dk1 = dk_A[k1][pair_mask]
                    mx = np.maximum(dk0, dk1)
                    d_val = np.abs(dk0 - dk1) + 0.4 * np.maximum(0.0, mx - 0.11)
                    m1 = d_val < 0.02
                    m2 = (~m1) & (d_val < 0.07)
                    if np.any(m1) or np.any(m2):
                        fac = np.ones_like(d_val)
                        if np.any(m1):
                            fac[m1] = np.minimum(0.75 + 0.5 * mx[m1], 1.0)
                        if np.any(m2):
                            fac[m2] = np.minimum(0.65 + 5.0 * d_val[m2] + 0.5 * mx[m2], 1.0)
                        A_step[pair_mask] *= fac
                between_clear = between_clear & (~ku_A[k1])
        return smooth_on_corners(A_corners, A_step, window=250, mode="avg")

    dks = {k: np.zeros(len(base_corners)) for k in range(K - 1)}
    for i in range(len(base_corners)):
        cols = active_columns[i]
        for j in range(len(cols) - 1):
            k0, k1 = cols[j], cols[j + 1]
            dks[k0][i] = abs(delta_ks[k0][i] - delta_ks[k1][i]) + 0.4 * max(
                0, max(delta_ks[k0][i], delta_ks[k1][i]) - 0.11
            )

    for i in range(len(A_corners)):
        idx = bc_idx[i]
        cols = active_columns[idx]
        for j in range(len(cols) - 1):
            k0, k1 = cols[j], cols[j + 1]
            d_val = dks[k0][idx]
            dk0, dk1 = delta_ks[k0][idx], delta_ks[k1][idx]
            if d_val < 0.02:
                A_step[i] *= min(0.75 + 0.5 * max(dk0, dk1), 1)
            elif d_val < 0.07:
                A_step[i] *= min(0.65 + 5 * d_val + 0.5 * max(dk0, dk1), 1)

    return smooth_on_corners(A_corners, A_step, window=250, mode="avg")


def compute_C_and_Ks(K, T, note_seq, key_usage, base_corners):
    note_hit_times = np.array(sorted(n[1] for n in note_seq), dtype=float)

    lo = np.searchsorted(note_hit_times, base_corners - 500, side="left")
    hi = np.searchsorted(note_hit_times, base_corners + 500, side="left")
    C_step = (hi - lo).astype(float)

    Ks_step = np.maximum(
        np.stack([key_usage[k] for k in range(K)], axis=0).sum(axis=0), 1
    ).astype(float)

    return C_step, Ks_step


# --- Graph Post-Processing ---

def _apply_proximity_envelope(all_corners, D_all, note_seq):
    if not note_seq:
        return D_all.copy()

    note_times = np.sort(np.array([float(h) for _, h in note_seq]))
    PROXIMITY_FADE_MS = 500.0

    idx = np.searchsorted(note_times, all_corners)
    d_after = np.abs(note_times[np.clip(idx, 0, len(note_times) - 1)] - all_corners)
    d_before = np.abs(note_times[np.clip(idx - 1, 0, len(note_times) - 1)] - all_corners)
    d = np.minimum(d_after, d_before)

    envelope = 0.5 * (1.0 + np.cos(np.pi * np.clip(d / PROXIMITY_FADE_MS, 0.0, 1.0)))
    return D_all * envelope


def smooth_D_for_graph(all_corners, D_all, note_seq):
    note_times = np.array(sorted(float(h) for _, h in note_seq), dtype=float)

    t_start = float(all_corners[0])
    t_end = float(all_corners[-1])
    uniform_t = np.arange(t_start, t_end + GRAPH_RESAMPLE_INTERVAL_MS, GRAPH_RESAMPLE_INTERVAL_MS, dtype=float)

    if len(note_times) > 0:
        idx = np.searchsorted(note_times, uniform_t)
        idx_after = np.clip(idx, 0, len(note_times) - 1)
        idx_before = np.clip(idx - 1, 0, len(note_times) - 1)
        dist = np.minimum(np.abs(uniform_t - note_times[idx_before]), np.abs(uniform_t - note_times[idx_after]))
        break_mask = dist > BREAK_ZERO_THRESHOLD_MS
    else:
        break_mask = np.zeros(len(uniform_t), dtype=bool)

    uniform_D = np.interp(uniform_t, all_corners, D_all)
    uniform_D[break_mask] = 0.0

    sigma_samples = SMOOTH_SIGMA_MS / GRAPH_RESAMPLE_INTERVAL_MS
    uniform_result = gaussian_filter1d(uniform_D, sigma=sigma_samples, mode="constant", cval=0.0)
    uniform_result[break_mask] = 0.0

    return np.interp(all_corners, uniform_t, uniform_result)


# --- Main Entry Points ---

def calculate(file_path, mod, rate=None):
    x, K, T, note_seq, note_seq_by_column = preprocess_file(file_path, mod, rate=rate)
    all_corners, base_corners, A_corners = get_corners(T, note_seq)

    key_usage = get_key_usage(K, T, note_seq, base_corners, note_seq_by_column=note_seq_by_column)
    key_usage_400 = get_key_usage_400(K, T, note_seq, base_corners, note_seq_by_column=note_seq_by_column)
    anchor = compute_anchor(K, key_usage_400, base_corners)

    delta_ks, Jbar = compute_Jbar(K, T, x, note_seq_by_column, base_corners)
    Jbar = interp_values(all_corners, base_corners, Jbar)

    Xbar = compute_Xbar(K, T, x, note_seq_by_column, None, base_corners, key_usage=key_usage)
    Xbar = interp_values(all_corners, base_corners, Xbar)

    Pbar = compute_Pbar(K, T, x, note_seq, anchor, base_corners)
    Pbar = interp_values(all_corners, base_corners, Pbar)

    Abar = compute_Abar(K, T, x, note_seq_by_column, None, delta_ks, A_corners, base_corners, key_usage=key_usage)
    Abar = interp_values(all_corners, A_corners, Abar)

    C_step, Ks_step = compute_C_and_Ks(K, T, note_seq, key_usage, base_corners)
    C_arr = step_interp(all_corners, base_corners, C_step)
    Ks_arr = step_interp(all_corners, base_corners, Ks_step)

    S_all = (
        (0.4 * (Abar ** (3 / Ks_arr) * np.minimum(Jbar, 8 + 0.85 * Jbar)) ** 1.5) +
        (0.6 * (Abar ** (2 / 3) * (0.8 * Pbar)) ** 1.5)
    ) ** (2 / 3)
    T_all = (Abar ** (3 / Ks_arr) * Xbar) / (Xbar + S_all + 1)
    D_all = 2.7 * (S_all ** 0.5) * (T_all ** 1.5) + S_all * 0.27

    gaps = np.empty_like(all_corners, dtype=float)
    gaps[0] = (all_corners[1] - all_corners[0]) / 2.0
    gaps[-1] = (all_corners[-1] - all_corners[-2]) / 2.0
    gaps[1:-1] = (all_corners[2:] - all_corners[:-2]) / 2.0

    effective_weights = C_arr * gaps
    sorted_indices = np.argsort(D_all)
    D_sorted = D_all[sorted_indices]
    w_sorted = effective_weights[sorted_indices]

    cum_weights = np.cumsum(w_sorted)
    norm_cum_weights = cum_weights / cum_weights[-1]

    target_percentiles = np.array([0.945, 0.935, 0.925, 0.915, 0.845, 0.835, 0.825, 0.815])
    indices = np.searchsorted(norm_cum_weights, target_percentiles, side="left")

    percentile_93 = np.mean(D_sorted[indices[:4]])
    percentile_83 = np.mean(D_sorted[indices[4:8]])
    weighted_mean = (np.sum(D_sorted ** 5 * w_sorted) / np.sum(w_sorted)) ** 0.2

    SR = 0.88 * percentile_93 * 0.25 + 0.94 * percentile_83 * 0.2 + weighted_mean * 0.55
    total_notes = len(note_seq)
    SR *= total_notes / (total_notes + 60)
    SR = rescale_high(SR) * 0.975

    D_pre = _apply_proximity_envelope(all_corners, D_all, note_seq)
    D_graph = smooth_D_for_graph(all_corners, D_pre, note_seq)

    return (
        SR,
        all_corners,
        D_graph,
        {
            "Pressing Intensity": Pbar,
            "Unevenness": Abar,
            "Same-Column Pressure": Jbar,
            "Cross-Column Pressure": Xbar,
        },
    )


def factor_averages(times, factors):
    times = np.asarray(times, dtype=float)
    names = list(factors.keys())
    matrix = np.stack([factors[n] for n in names], axis=0)
    integrals = np.trapezoid(matrix, times, axis=1)
    duration = times[-1] - times[0]
    return {n: float(integrals[i] / duration) for i, n in enumerate(names)}


def parse_hitobjects(file_path, mod="NM"):
    p_obj = osu_parser.parser(file_path)
    p_obj.process()
    p = p_obj.get_parsed_data()

    hitobjects = []
    for i in range(len(p[1])):
        x = p[1][i]
        time = p[2][i]
        if mod == "DT":
            time *= 2 / 3
        elif mod == "HT":
            time *= 4 / 3
        hitobjects.append({"x": x, "time": time})

    return hitobjects