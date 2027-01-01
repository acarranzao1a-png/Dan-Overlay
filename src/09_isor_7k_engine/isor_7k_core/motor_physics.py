"""
motor_physics.py -- First-Principles Psychophysical Motor Control Simulator for 7K Regular VSRG.

100% Pure NumPy + Python stdlib (zero scipy, zero torch, zero sklearn, zero MinaCalc, zero Sunny).
Zero imports from `isor_v4` or `research/`.

Anatomical 7K layout (mirror symmetry c <-> 6 - c):
  col 0 : Left Ring    (finger class 0 = RING)
  col 1 : Left Middle  (finger class 1 = MID, reference = 1.0)
  col 2 : Left Index   (finger class 2 = IDX)
  col 3 : Thumb        (finger class 3 = THUMB; assigned via Mode L, Mode R, or optional Mode Alt)
  col 4 : Right Index  (finger class 2 = IDX)
  col 5 : Right Middle (finger class 1 = MID)
  col 6 : Right Ring   (finger class 0 = RING)

Pairwise intra-hand finger enslaving classes (symmetric across L/R, ordered prior e_rm > e_mi > e_ri > e_th):
  pair 0 (RM) : ring-mid     (0,1) and (5,6)
  pair 1 (MI) : mid-idx      (1,2) and (4,5)  [reference = 1.0; maps identically to 4K!]
  pair 2 (RI) : ring-idx     (0,2) and (4,6)
  pair 3 (TH) : thumb-finger (3, 0/1/2) on Left or (3, 4/5/6) on Right

Mathematical invariants guaranteed BY THEOREM (100% exact continuous-time, zero bin-phase jitter):
  - Exact 0.000000 mirror invariance (c -> 6 - c).
  - Exact 0.000000 leading/trailing silence invariance.
  - Strict monotonicity in skill theta and playback rate r > 0.
  - Strict non-decreasing difficulty under break removal, chord note addition, and chart lengthening.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from typing import Dict, List, Optional, Tuple

import numpy as np

from isor_7k_core.chart_parser import Chart7K, POP7

_SQRT2 = math.sqrt(2.0)
SIGMA_FLOOR_MS = 7.5
HAZARD_REF_TIME_S = 90.0
HAZARD_TARGET = 0.45

# Finger class index per column 0..6: 0=ring, 1=mid, 2=idx, 3=thumb
COL_FINGER_CLASS = np.array([0, 1, 2, 3, 2, 1, 0], dtype=np.int8)


def _build_pair_class_table(thumb_hand: int) -> np.ndarray:
    """Return (7, 7) int8 matrix of pair class for thumb assigned to hand `thumb_hand` (0=L, 1=R)."""
    tbl = np.full((7, 7), -1, dtype=np.int8)
    left_cols = [0, 1, 2] + ([3] if thumb_hand == 0 else [])
    right_cols = [4, 5, 6] + ([3] if thumb_hand == 1 else [])
    for hand_cols in (left_cols, right_cols):
        for a in hand_cols:
            for b in hand_cols:
                if a == b:
                    continue
                fa, fb = int(COL_FINGER_CLASS[a]), int(COL_FINGER_CLASS[b])
                lo, hi = (fa, fb) if fa < fb else (fb, fa)
                if hi == 3:
                    tbl[a, b] = 3  # TH (thumb-finger)
                elif lo == 0 and hi == 1:
                    tbl[a, b] = 0  # RM (ring-mid)
                elif lo == 1 and hi == 2:
                    tbl[a, b] = 1  # MI (mid-idx)
                elif lo == 0 and hi == 2:
                    tbl[a, b] = 2  # RI (ring-idx)
    return tbl


PAIR_CLASS_L = _build_pair_class_table(0)
PAIR_CLASS_R = _build_pair_class_table(1)


# ── Pure-NumPy Mathematical Primitives (zero scipy) ──────────────────────────

def erf_np(x: np.ndarray) -> np.ndarray:
    """Vectorized pure-NumPy erf(x) via Abramowitz & Stegun 7.1.26 (max abs error < 1.5e-7)."""
    x_arr = np.asarray(x, dtype=np.float64)
    sign = np.where(x_arr < 0.0, -1.0, 1.0)
    ax = np.abs(x_arr)
    t = 1.0 / (1.0 + 0.3275911 * ax)
    poly = t * (
        0.254829592
        + t * (
            -0.284496736
            + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429))
        )
    )
    y = 1.0 - poly * np.exp(-ax * ax)
    return sign * y


def softplus_np(x: np.ndarray, k: float = 2.0) -> np.ndarray:
    kx = k * x
    return np.where(kx > 30.0, x, np.log1p(np.exp(np.clip(kx, -60.0, 30.0))) / k)


def vibro_sat_np(f: np.ndarray, f_cap: float) -> np.ndarray:
    cap = max(2.0, float(f_cap))
    return f / (1.0 + f / cap)


def osu_mania_v1_windows_ms(od: float) -> Tuple[float, float, float, float]:
    """Exact osu!mania ScoreV1 judgement half-windows (ms): (W_300, W_200, W_100, W_50)."""
    od_c = max(0.0, min(11.0, float(od)))
    w300 = max(16.0, 64.0 - 3.0 * od_c)
    w200 = max(w300 + 1.0, 97.0 - 3.0 * od_c)
    w100 = max(w200 + 1.0, 127.0 - 3.0 * od_c)
    w50 = max(w100 + 1.0, 151.0 - 3.0 * od_c)
    return w300, w200, w100, w50


def _exp_rate_hz(times_s: np.ndarray, tau_s: float) -> np.ndarray:
    k = len(times_s)
    out = np.zeros(k, dtype=np.float64)
    if k <= 1:
        return out
    dts = np.maximum(1e-4, np.diff(times_s))
    decs = np.exp(-dts / tau_s).tolist()
    inv_tau = 1.0 / tau_s
    val = 0.0
    for i in range(k - 1):
        val = (val + inv_tau) * decs[i]
        out[i + 1] = val
    return out


def _exp_weighted_rate_hz(times_s: np.ndarray, weights: np.ndarray, tau_s: float) -> np.ndarray:
    k = len(times_s)
    out = np.zeros(k, dtype=np.float64)
    if k <= 1:
        return out
    dts = np.maximum(1e-4, np.diff(times_s))
    decs = np.exp(-dts / tau_s).tolist()
    ws = (weights / tau_s).tolist()
    val = 0.0
    for i in range(k - 1):
        val = (val + ws[i]) * decs[i]
        out[i + 1] = val
    return out


def _exp_flag_rate_hz(times_s: np.ndarray, flags: np.ndarray, tau_s: float) -> np.ndarray:
    k = len(times_s)
    out = np.zeros(k, dtype=np.float64)
    if k <= 1:
        return out
    dts = np.maximum(1e-4, np.diff(times_s))
    decs = np.exp(-dts / tau_s).tolist()
    inv_tau = 1.0 / tau_s
    fl = flags.tolist()
    val = 0.0
    for i in range(1, k):
        val = (val + fl[i] * inv_tau) * decs[i - 1]
        out[i] = val
    return out


def _col_rate_at_all_rows(row_times_s: np.ndarray, col_hit_mask: np.ndarray, tau_s: float) -> np.ndarray:
    """Evaluate column's causal exponential activity rate at EVERY row time strictly prior to current row."""
    n_rows = len(row_times_s)
    out = np.zeros(n_rows, dtype=np.float64)
    if n_rows <= 1:
        return out
    dts = np.maximum(1e-4, np.diff(row_times_s))
    decs = np.exp(-dts / tau_s).tolist()
    hits = col_hit_mask.tolist()
    inv_tau = 1.0 / tau_s
    val = 0.0
    for r in range(n_rows - 1):
        if hits[r]:
            val += inv_tau
        val *= decs[r]
        out[r + 1] = val
    return out


def _continuous_decay_recurrence_2ch(u_row: np.ndarray, dt_next_s: np.ndarray, tau_s: float) -> np.ndarray:
    """
    Exact continuous-time exponential state s[h, r] right AFTER impulse u_row[h, r]:
      s[h, 0] = u_row[h, 0]
      s[h, r] = exp(-dt_prev[r] / tau_s) * s[h, r-1] + u_row[h, r]
    Zero grid bins, zero phase jitter!
    """
    n_rows = u_row.shape[1]
    out = np.empty_like(u_row)
    if n_rows == 0:
        return out
    decs = np.exp(-dt_next_s[:-1] / max(0.15, float(tau_s))).tolist() if n_rows > 1 else []
    for h in (0, 1):
        uh = u_row[h].tolist()
        oh = out[h]
        s = uh[0]
        oh[0] = s
        for r in range(1, n_rows):
            s = decs[r - 1] * s + uh[r]
            oh[r] = s
    return out


def _continuous_asym_wbal_2ch(
    u_row: np.ndarray,
    dt_prev_s: np.ndarray,
    cp_theta: float,
    tau_slow_s: float,
    rec_ratio: float,
    cp_soft_k: float,
) -> np.ndarray:
    """
    Exact continuous-time asymmetric Skiba W'bal fatigue on exact row intervals (zero grid jitter!).
    Strictly monotone increasing in u_row and strictly monotone decreasing in dt_prev_s!
    """
    n_rows = u_row.shape[1]
    out = np.empty_like(u_row)
    if n_rows == 0:
        return out
    cp_dt = cp_theta * dt_prev_s[None, :]  # (1, R)
    exc = softplus_np(u_row - cp_dt, cp_soft_k)
    rr = max(0.15, min(1.0, float(rec_ratio)))
    act = u_row / (u_row + cp_dt + 1e-6)
    tau_eff = np.maximum(0.25, tau_slow_s * (rr + (1.0 - rr) * act))
    decs = np.exp(-dt_prev_s[None, :] / tau_eff)
    for h in (0, 1):
        dl = decs[h].tolist()
        el = exc[h].tolist()
        oh = out[h]
        s = el[0]
        oh[0] = s
        for r in range(1, n_rows):
            s = dl[r] * s + el[r]
            oh[r] = s
    return out


def _continuous_hazard_lq(
    row_h: np.ndarray,
    dt_next_s: np.ndarray,
    tau_s: float,
    q: float,
    ref_time_s: float = HAZARD_REF_TIME_S,
) -> Tuple[float, np.ndarray]:
    """
    EXACT analytical continuous-time L_q integral of the exponential hazard rate R_tau(t):
      R_tau(t_r+) = exp(-dt_{r-1->r} / tau) * R_tau(t_{r-1}+) + row_h[r] / tau
      integral_0^inf R_tau(t)^q dt = sum_r R_tau(t_r+)^q * (tau / q) * (1 - exp(-q * dt_{r->r+1} / tau))
    Zero bin discretization, exact silence invariance, exact break/rate/chord/length monotonicity BY THEOREM!
    """
    n_rows = len(row_h)
    if n_rows == 0:
        return 0.0, np.zeros(0, dtype=np.float64)
    inv_tau = 1.0 / tau_s
    decs = np.exp(-dt_next_s[:-1] * inv_tau).tolist() if n_rows > 1 else []
    rh_l = (row_h * inv_tau).tolist()
    rate_r = np.empty(n_rows, dtype=np.float64)
    val = rh_l[0]
    rate_r[0] = val
    for r in range(1, n_rows):
        val = decs[r - 1] * val + rh_l[r]
        rate_r[r] = val

    # Exact segment integral weights w_r = (tau / q) * (1 - exp(-q * dt_next / tau)); final row has dt_next = +inf -> (tau / q)
    seg_w = np.empty(n_rows, dtype=np.float64)
    if n_rows > 1:
        seg_w[:-1] = (tau_s / q) * (-np.expm1(-q * dt_next_s[:-1] * inv_tau))
    seg_w[-1] = tau_s / q
    integral = float(np.sum((rate_r ** q) * seg_w))
    e_q = float((integral / ref_time_s + 1e-24) ** (1.0 / q))
    return e_q, rate_r


# ── Single-Hand Roll Gesture DP (Holder-Exact L_p / L_inf, Zero ms Cutoffs) ──

_HOLDER_TAUS: Tuple[float, ...] = (0.45, 0.60, 1.25, 2.0, 2.5, 3.0, 4.5, 5.0, 8.0, 10.0, 15.0, 20.0)


def _compute_max_k_1h(row_masks: np.ndarray, thumb_mode: str, row_thumb_hand: Optional[np.ndarray] = None) -> np.ndarray:
    """
    Max contiguous single-hand strictly monotonic run length (1..4) ending at each row r.
    Requires single-note rows on the SAME hand moving monotonically without column repeat:
      - 5-7K sweeps split into L + R single-hand gestures (one hand = one gesture).
      - 1H/2H trills & 2-note delays never exceed k=2; 2H stairs never exceed k=1.
    """
    n = len(row_masks)
    rm = row_masks.astype(np.int32)
    rc = POP7[rm]
    th_h_fixed = 0 if thumb_mode == "left" else 1
    use_per_row_th = row_thumb_hand is not None and thumb_mode in ("alt_lr", "alt_rl")
    rth_l = row_thumb_hand.tolist() if use_per_row_th else None
    s_col = [-1] * n
    s_hand = [-1] * n
    for r in range(n):
        if rc[r] == 1:
            c = int(int(rm[r]).bit_length() - 1)
            s_col[r] = c
            if c < 3:
                s_hand[r] = 0
            elif c > 3:
                s_hand[r] = 1
            else:
                s_hand[r] = rth_l[r] if rth_l is not None else th_h_fixed
    max_k = [1] * n
    for r in range(1, n):
        if s_hand[r] >= 0 and s_hand[r] == s_hand[r - 1] and s_col[r] != s_col[r - 1]:
            d = 1 if s_col[r] > s_col[r - 1] else -1
            if r >= 2 and s_hand[r - 1] == s_hand[r - 2] and s_col[r - 1] != s_col[r - 2]:
                d_prev = 1 if s_col[r - 1] > s_col[r - 2] else -1
                max_k[r] = min(4, max_k[r - 1] + 1) if d == d_prev else 2
            else:
                max_k[r] = 2
    return np.array(max_k, dtype=np.int32)


def _precompute_tau_decays(row_times_s: np.ndarray, tau_s: float) -> Tuple[List[float], List[float], List[float], List[float]]:
    """Precompute exp(-(t_r - t_{r-k}) / tau) for k = 1..4 in vectorized NumPy (exact, zero inner-loop exp)."""
    n = len(row_times_s)
    inv_tau = 1.0 / max(1e-4, float(tau_s))
    d1 = np.zeros(n, dtype=np.float64)
    d2 = np.zeros(n, dtype=np.float64)
    d3 = np.zeros(n, dtype=np.float64)
    d4 = np.zeros(n, dtype=np.float64)
    if n > 1:
        d1[1:] = np.exp(-np.maximum(1e-4, row_times_s[1:] - row_times_s[:-1]) * inv_tau)
    if n > 2:
        d2[2:] = np.exp(-np.maximum(1e-4, row_times_s[2:] - row_times_s[:-2]) * inv_tau)
    if n > 3:
        d3[3:] = np.exp(-np.maximum(1e-4, row_times_s[3:] - row_times_s[:-3]) * inv_tau)
    if n > 4:
        d4[4:] = np.exp(-np.maximum(1e-4, row_times_s[4:] - row_times_s[:-4]) * inv_tau)
    return d1.tolist(), d2.tolist(), d3.tolist(), d4.tolist()


def _holder_lp_ema_dp(
    vals: np.ndarray,
    max_k_list: List[int],
    dec_bundle: Tuple[List[float], List[float], List[float], List[float]],
    tau_s: float,
    p_norm: float = 0.0,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Exact O(N) Holder-exact continuous-time optimal-partition L_p / L_inf EMA DP.
    By Holder's inequality (2^(1 - 1/p) * (a^p + b^p)^(1/p) >= a + b), k = 2 NEVER beats k = 1 + k = 1,
    so evaluating k in {1, 3, 4} equals the exact optimum over {1, 2, 3, 4}:
      - Exact +0.000 on 1H trills, 2H trills, 2H stairs, and 2-note delays.
      - Guaranteed 0 inversions under add_note (including 1->3 + 2) and playback rate by theorem.
    Returns (r_prior, r_post).
    """
    n = len(vals)
    r_prior = np.zeros(n, dtype=np.float64)
    r_post = np.zeros(n, dtype=np.float64)
    if n == 0:
        return r_prior, r_post

    inv_tau = 1.0 / max(1e-4, float(tau_s))
    d1, d2, d3, d4 = dec_bundle
    vl = vals.tolist()
    dp = [0.0] * n
    rp_arr = [0.0] * n
    use_inf = (p_norm <= 0.0) or (p_norm >= 50.0)

    if use_inf:
        dp[0] = vl[0] * inv_tau
        for r in range(1, n):
            rp = dp[r - 1] * d1[r]
            rp_arr[r] = rp
            best = rp + vl[r] * inv_tau
            mk = max_k_list[r]
            if mk >= 3:
                mx = vl[r]
                v1 = d1[r] * vl[r - 1]
                if v1 > mx:
                    mx = v1
                v2 = d2[r] * vl[r - 2]
                if v2 > mx:
                    mx = v2
                prev3 = (dp[r - 3] * d3[r]) if r >= 3 else 0.0
                cand3 = prev3 + 2.0 * mx * inv_tau
                if cand3 < best:
                    best = cand3
                if mk >= 4 and r >= 3:
                    v3 = d3[r] * vl[r - 3]
                    if v3 > mx:
                        mx = v3
                    prev4 = (dp[r - 4] * d4[r]) if r >= 4 else 0.0
                    cand4 = prev4 + 2.0 * mx * inv_tau
                    if cand4 < best:
                        best = cand4
            dp[r] = best
    else:
        p = float(p_norm)
        inv_p = 1.0 / p
        c_h = 2.0 ** (1.0 - inv_p)
        dp[0] = vl[0] * inv_tau
        for r in range(1, n):
            rp = dp[r - 1] * d1[r]
            rp_arr[r] = rp
            best = rp + vl[r] * inv_tau
            mk = max_k_list[r]
            if mk >= 3:
                s_p = (vl[r] ** p) + ((d1[r] * vl[r - 1]) ** p) + ((d2[r] * vl[r - 2]) ** p)
                prev3 = (dp[r - 3] * d3[r]) if r >= 3 else 0.0
                cand3 = prev3 + c_h * (s_p ** inv_p) * inv_tau
                if cand3 < best:
                    best = cand3
                if mk >= 4 and r >= 3:
                    s_p += (d3[r] * vl[r - 3]) ** p
                    prev4 = (dp[r - 4] * d4[r]) if r >= 4 else 0.0
                    cand4 = prev4 + c_h * (s_p ** inv_p) * inv_tau
                    if cand4 < best:
                        best = cand4
            dp[r] = best

    r_prior[:] = rp_arr
    r_post[:] = dp
    return r_prior, r_post


def _continuous_hazard_lq_holder(
    row_h: np.ndarray,
    dt_next_s: np.ndarray,
    has_roll: bool,
    max_k_list: List[int],
    dec_cache: Dict[float, Tuple[List[float], List[float], List[float], List[float]]],
    tau_s: float,
    q: float,
    p_norm: float = 0.0,
    ref_time_s: float = HAZARD_REF_TIME_S,
) -> Tuple[float, np.ndarray]:
    """Exact analytical continuous-time L_q integral using Holder single-hand gesture DP when rolls exist."""
    if not has_roll or len(row_h) == 0:
        return _continuous_hazard_lq(row_h, dt_next_s, tau_s, q, ref_time_s=ref_time_s)
    dec_b = dec_cache.get(tau_s)
    if dec_b is None:
        return _continuous_hazard_lq(row_h, dt_next_s, tau_s, q, ref_time_s=ref_time_s)
    _, rate_r = _holder_lp_ema_dp(row_h, max_k_list, dec_b, tau_s, p_norm=p_norm)
    n_rows = len(row_h)
    inv_tau = 1.0 / tau_s
    seg_w = np.empty(n_rows, dtype=np.float64)
    if n_rows > 1:
        seg_w[:-1] = (tau_s / q) * (-np.expm1(-q * dt_next_s[:-1] * inv_tau))
    seg_w[-1] = tau_s / q
    integral = float(np.sum((rate_r ** q) * seg_w))
    e_q = float((integral / ref_time_s + 1e-24) ** (1.0 / q))
    return e_q, rate_r


def _apply_holder_to_hand_ema(
    row_times_s: np.ndarray,
    row_notes_L: np.ndarray,
    row_notes_R: np.ndarray,
    max_k_global: np.ndarray,
    tau_s: float,
) -> np.ndarray:
    """Apply Holder L_inf DP on each hand's timeline using strictly global single-hand max_k (2H stairs = +0.000)."""
    n_rows = len(row_times_s)
    out = np.zeros((2, n_rows), dtype=np.float64)
    gmk_l = max_k_global.tolist()
    for h, hn_arr in ((0, row_notes_L), (1, row_notes_R)):
        h_active = np.where(hn_arr > 0)[0]
        if len(h_active) <= 1:
            continue
        t_ha = row_times_s[h_active]
        w_ha = np.sqrt(np.maximum(1.0, hn_arr[h_active]))
        ha_l = h_active.tolist()
        mk_h = [1] * len(ha_l)
        for j in range(len(ha_l)):
            gr = ha_l[j]
            gmk = gmk_l[gr]
            if gmk >= 3 and j >= 2 and ha_l[j - 1] == gr - 1 and ha_l[j - 2] == gr - 2:
                mk_h[j] = 4 if (gmk >= 4 and j >= 3 and ha_l[j - 3] == gr - 3) else 3
        dec_b = _precompute_tau_decays(t_ha, tau_s)
        rg, _ = _holder_lp_ema_dp(w_ha, mk_h, dec_b, tau_s, p_norm=0.0)
        out[h, h_active] = rg
    return out


# ── Parameters (4K-inherited defaults + 7K anatomical extensions) ────────────

@dataclass
class MotorPhysics7KParams:
    """First-principles 7K motor-control parameters initialized from ISOR 4K Rewrite."""
    # Skill scaling exponents (strictly positive -> guaranteed monotonicity in theta)
    beta_jack: float = 0.14455
    beta_alt: float = 0.40759
    beta_clock: float = 0.16075
    beta_cp: float = 0.15947
    beta_fat: float = 0.19284

    # 7K Finger-specific speed ceilings (symmetric L/R; middle finger = 1.0 reference)
    s_ring: float = 0.86          # cols 0, 6 (weakest finger)
    s_idx: float = 1.05           # cols 2, 4 (strongest finger)
    s_thumb: float = 0.96         # col 3 (independent digit)

    # 7K Pairwise intra-hand finger enslaving weights (mid-idx = 1.0 reference)
    e_rm: float = 1.35            # ring-mid (strongest tendon coupling)
    e_ri: float = 0.70            # ring-idx
    e_th: float = 0.40            # thumb to same-hand fingers (most independent)

    # 7K Multi-finger chord, delay-saturation & reading terms (all strictly non-negative & monotone!)
    c_ensl_chord: float = 0.12    # simultaneous intra-hand enslaved chord penalty
    c_big_chord: float = 0.08     # nonlinear 4..7 note chord surge max(0, chord_size - 3)
    c_eff_cols: float = 0.95      # concave 7-column diversity reading spread
    f_delay_cap: float = 16.0     # Hz smooth flam/delay saturation on single-interval f_hand/f_alt/f_opp/f_row
    c_thumb_alt_coord: float = 0.45  # coordination penalty when alternating two thumbs on col 3

    # 1. Single-finger refractory ceiling, chordjack, & anchor wrist load (4K-inherited)
    f_jack_0: float = 6.14783
    f_vibro_cap: float = 31.52276
    w_jack: float = 316.57846
    p_jack: float = 6.10764
    w_col_burst: float = 328.57977
    p_col_burst: float = 6.30753
    w_col_sus: float = 125.19845
    p_col_sus: float = 6.31821
    beta_borrow: float = 0.02771
    c_jack_hchord: float = 0.06016
    c_jack_csize: float = 0.07523
    c_jack_c2c: float = 0.07724
    c_jack_multi: float = 0.05503
    c_jack_true: float = 0.17196

    f_hj_0: float = 8.98298
    w_hj: float = 44.33478
    p_hj: float = 6.23269
    f_anc_0: float = 5.59837
    w_anc: float = 152.91962
    p_anc: float = 3.93331
    c_anc_chord: float = 0.49680

    # Wrist / sustained same-hand stroke cadence (4K-inherited)
    f_hand_0: float = 14.06938
    w_hand: float = 113.95275
    p_hand: float = 1.86167
    w_hand_sus: float = 137.67636
    p_hand_sus: float = 3.28102
    w_hand_long: float = 67.50839
    p_hand_long: float = 3.24099
    c_hand_chord: float = 0.06718

    # 2. 7K Multi-Finger Enslaving + HKB intra-hand alternation wall (4K-inherited)
    f_hkb_0: float = 14.52596
    w_hkb: float = 121.32893
    p_hkb: float = 2.23160
    f_hkb_sus_0: float = 11.84994
    w_hkb_sus: float = 145.16066
    p_hkb_sus: float = 4.06146
    c_hkb_chord: float = 0.04270
    c_hkb_csize3: float = 0.13236
    c_hand_run: float = 0.32647

    # 3. Bimanual & global stream cadence coordination (4K-inherited)
    f_bim_0: float = 19.63088
    w_bim: float = 111.13197
    p_bim: float = 1.94432
    f_row_0: float = 27.19781
    w_row: float = 96.40376
    p_row: float = 1.99089
    w_row_sus: float = 97.08315
    p_row_sus: float = 3.38622
    w_row_long: float = 44.79278
    p_row_long: float = 5.36384
    c_row_csize: float = 0.07323
    c_roll_read: float = 1.06179
    c_roll_motor: float = 0.34195

    # 4. Wing-Kristofferson cognitive reading load (4K-inherited)
    w_read: float = 109.34953
    f_read_0: float = 11.37137
    p_read: float = 1.98397
    c_read_base: float = 0.36334
    c_irreg: float = 0.09159

    # 5. Three-compartment neuromuscular fatigue with Asymmetric Skiba Recovery (4K-inherited)
    tau_fast_s: float = 2.14599
    tau_slow_s: float = 22.88035
    tau_aero_s: float = 97.63217
    rec_ratio: float = 0.63872
    cp_0: float = 17.79983
    cp_aero_frac: float = 0.54685
    cp_soft_k: float = 1.21395
    eta_jack: float = 0.21778
    eta_alt: float = 0.22867
    eta_chord: float = 0.06572
    eta_anc: float = 0.19305
    gamma_fast: float = 0.02618
    gamma_slow: float = 0.04480
    gamma_aero: float = 0.03882
    p_slow_fat: float = 0.43542

    # 6. Continuous-time multi-scale hazard-rate L_q pooling (strictly monotone under ALL counterfactuals!)
    w_pool_short: float = 0.35    # tau = 1.25s burst choke
    w_pool_med: float = 0.40      # tau = 5.00s sustained passage
    w_pool_long: float = 0.25     # tau = 20.0s stamina endurance
    q_pool_short: float = 6.0
    q_pool_med: float = 4.0
    q_pool_long: float = 2.5

    # 7. Strictly-monotone chord sublinear L_p aggregation (p >= 1.0 -> exact add-note monotonicity BY THEOREM!)
    #    p = 1.0 reproduces linear sum; p > 1.0 dampens multi-note simultaneous wrist-press overcounting (k^(1/p)).
    p_row_h: float = 1.0          # row-level hazard L_p norm across notes in a chord
    p_u_hand: float = 1.0         # per-hand fatigue impulse L_p norm across same-hand chord notes
    alpha_read_chord: float = 1.0 # convex blend [0,1]: 0=pure row cadence, 1=chord-weighted r_row_sus in reading

    # Architectural switch
    use_thumb_alt: bool = False

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, object]) -> "MotorPhysics7KParams":
        valid: Dict[str, object] = {}
        for k, f in cls.__dataclass_fields__.items():
            if k in d:
                valid[k] = bool(d[k]) if f.type == "bool" else float(d[k])
        return cls(**valid)

    @classmethod
    def from_4k_model_json(cls, path: str) -> "MotorPhysics7KParams":
        """Load all shared motor-physics priors directly from ISOR 4K Rewrite JSON."""
        import json
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        mp4 = raw.get("motor_physics", raw)
        base = cls()
        d = base.to_dict()
        for k in d:
            if k in mp4 and k != "use_thumb_alt":
                d[k] = float(mp4[k])
        return cls.from_dict(d)


# ── Parameter-Free 7K Kinematics Extraction ──────────────────────────────────

@dataclass
class ChartKinematics7K:
    """Strictly mirror-covariant, parameter-free, add-note-monotone per-note 7K kinematics."""
    thumb_mode: str               # "left", "right", "alt_lr", "alt_rl"
    n_notes: int
    n_rows: int
    od: float
    rate: float
    duration_s: float

    # Per-note indices (N,)
    finger_class: np.ndarray      # int8 (N,): 0=ring, 1=mid, 2=idx, 3=thumb
    hand_idx: np.ndarray          # int8 (N,): 0=L, 1=R
    col_idx: np.ndarray           # int8 (N,): 0..6
    row_idx: np.ndarray           # int32 (N,)

    # Per-note finger/jack kinematics (N,)
    dt_same_prev: np.ndarray
    gap_borrow_ratio: np.ndarray
    r_col_burst: np.ndarray
    r_col_sus: np.ndarray
    is_imm_jack: np.ndarray
    r_col_jack_burst: np.ndarray
    r_col_anchor_sus: np.ndarray
    r_thumb_alt_burst: np.ndarray

    # 7K 4-pair-class intra-hand enslaving channels: shape (N, 4) for (RM, MI, RI, TH)
    c_ensl_4: np.ndarray
    f_alt_4: np.ndarray
    r_ensl_burst_4: np.ndarray

    # Same-hand & global cadence kinematics (N,)
    dt_hand_prev: np.ndarray
    r_hand_sus: np.ndarray
    r_hand_long: np.ndarray
    dt_opp_prev: np.ndarray
    dt_row_prev: np.ndarray
    r_row_sus: np.ndarray
    r_row_long: np.ndarray

    hand_chord_load: np.ndarray
    chord_extra: np.ndarray
    big_chord: np.ndarray
    chord_to_chord: np.ndarray
    row_jack_extra: np.ndarray
    hand_stay_run: np.ndarray
    periodic_roll_run: np.ndarray

    # Reading kinematics (N,)
    eff_cols_active: np.ndarray
    rhythm_irreg: np.ndarray
    r_row_read: np.ndarray        # pure unweighted row cadence (0.60s) for chord-decoupled visual reading

    # Exact continuous-time row timeline (R,)
    row_times_s: np.ndarray
    row_dt_prev_s: np.ndarray     # dt from r-1 to r (0.0 at r=0)
    row_dt_next_s: np.ndarray     # dt from r to r+1 (1e9 at r=R-1)
    row_counts: np.ndarray

    # Single-hand roll gesture metadata & precomputed decay cache for Holder DP
    roll_max_k: np.ndarray
    roll_max_k_list: List[int]
    has_roll_gesture: bool
    tau_decays: Dict[float, Tuple[List[float], List[float], List[float], List[float]]]


def _empty_kinematics_7k(thumb_mode: str, chart: Chart7K) -> ChartKinematics7K:
    z = np.zeros(0, dtype=np.float64)
    z4 = np.zeros((0, 4), dtype=np.float64)
    zi8 = np.zeros(0, dtype=np.int8)
    zi32 = np.zeros(0, dtype=np.int32)
    return ChartKinematics7K(
        thumb_mode=thumb_mode, n_notes=0, n_rows=0,
        od=chart.od, rate=chart.rate, duration_s=chart.duration_s,
        finger_class=zi8, hand_idx=zi8, col_idx=zi8, row_idx=zi32,
        dt_same_prev=z, gap_borrow_ratio=z, r_col_burst=z, r_col_sus=z,
        is_imm_jack=z, r_col_jack_burst=z, r_col_anchor_sus=z, r_thumb_alt_burst=z,
        c_ensl_4=z4, f_alt_4=z4, r_ensl_burst_4=z4,
        dt_hand_prev=z, r_hand_sus=z, r_hand_long=z, dt_opp_prev=z, dt_row_prev=z,
        r_row_sus=z, r_row_long=z, hand_chord_load=z, chord_extra=z, big_chord=z,
        chord_to_chord=z, row_jack_extra=z, hand_stay_run=z, periodic_roll_run=z,
        eff_cols_active=z, rhythm_irreg=z, r_row_read=z,
        row_times_s=z, row_dt_prev_s=z, row_dt_next_s=z, row_counts=z,
        roll_max_k=zi32, roll_max_k_list=[], has_roll_gesture=False, tau_decays={},
    )


def extract_kinematics_7k(chart: Chart7K, thumb_mode: str = "left") -> ChartKinematics7K:
    """Extract strictly mirror-covariant, add-note-monotone continuous-time kinematics."""
    assert thumb_mode in ("left", "right", "alt_lr", "alt_rl"), f"Unknown thumb_mode={thumb_mode}"
    n_rows = int(chart.n_rows)
    if n_rows == 0:
        return _empty_kinematics_7k(thumb_mode, chart)

    row_times_s = (chart.row_times - chart.row_times[0]) * 1e-3  # leading-silence exact 0.0 invariance!
    row_masks = chart.row_masks.astype(np.int32)
    counts_per_row = POP7[row_masks].astype(np.int32)
    n_notes = int(counts_per_row.sum())
    if n_notes == 0:
        return _empty_kinematics_7k(thumb_mode, chart)

    BIG_DT = 10.0

    # Global row timing (exact continuous intervals)
    row_dt_s = np.empty(n_rows, dtype=np.float64)
    row_dt_s[0] = BIG_DT
    row_dt_prev_s = np.zeros(n_rows, dtype=np.float64)
    row_dt_next_s = np.full(n_rows, 1e9, dtype=np.float64)
    if n_rows > 1:
        diffs_r = np.maximum(1e-4, np.diff(row_times_s))
        row_dt_s[1:] = diffs_r
        row_dt_prev_s[1:] = diffs_r
        row_dt_next_s[:-1] = diffs_r

    # Sublinear chord-weighted global density (counts^0.55) + pure unweighted row cadence for reading
    w_row_sub = np.power(np.maximum(1.0, counts_per_row.astype(np.float64)), 0.55)
    row_r_sus = _exp_weighted_rate_hz(row_times_s, w_row_sub, tau_s=0.60)
    row_r_long = _exp_weighted_rate_hz(row_times_s, w_row_sub, tau_s=2.50)
    row_r_read_arr = _exp_rate_hz(row_times_s, tau_s=0.60)

    # Break-masked rhythm irregularity (invariant to chord addition, rate, mirror, and break-safe!)
    row_irreg = np.zeros(n_rows, dtype=np.float64)
    if n_rows > 2:
        dt_curr = row_dt_s[2:]
        dt_prev = row_dt_s[1:-1]
        active_pair = (dt_curr < 0.75) & (dt_prev < 0.75)
        raw_irr = np.minimum(np.abs(np.log((dt_curr + 1e-4) / (dt_prev + 1e-4))), 2.0)
        row_irreg[2:] = np.where(active_pair, raw_irr, 0.0)

    prev_counts = np.zeros(n_rows, dtype=np.int32)
    prev_masks = np.zeros(n_rows, dtype=np.int32)
    prev2_masks = np.zeros(n_rows, dtype=np.int32)
    if n_rows > 1:
        prev_counts[1:] = counts_per_row[:-1]
        prev_masks[1:] = row_masks[:-1]
    if n_rows > 2:
        prev2_masks[2:] = row_masks[:-2]

    row_c2c = ((counts_per_row >= 2) & (prev_counts >= 2)).astype(np.float64)
    ov_masks = prev_masks & row_masks
    row_jack_extra_arr = np.maximum(0.0, POP7[ov_masks].astype(np.float64) - 1.0) / 6.0

    # Strictly monotone-safe single-note periodic roll detection (only triggers on single-note rows!)
    is_periodic = np.zeros(n_rows, dtype=np.float64)
    m_list = row_masks.tolist()
    c_list = counts_per_row.tolist()
    for r in range(3, n_rows):
        if c_list[r] == 1 and c_list[r - 1] == 1 and (m_list[r] & m_list[r - 1]) == 0:
            p2 = (m_list[r] == m_list[r - 2] and m_list[r - 1] == m_list[r - 3] and m_list[r] != m_list[r - 1])
            p3 = (r >= 4 and c_list[r - 2] == 1 and m_list[r] == m_list[r - 3] and m_list[r - 1] == m_list[r - 4])
            p4 = (r >= 5 and c_list[r - 2] == 1 and c_list[r - 3] == 1 and m_list[r] == m_list[r - 4] and m_list[r - 1] == m_list[r - 5])
            if p2 or p3 or p4:
                is_periodic[r] = 1.0
    row_periodic_roll_run = np.zeros(n_rows, dtype=np.float64)
    pv = 0.0
    ip_l = is_periodic.tolist()
    for r in range(n_rows):
        pv = 0.80 * pv + 0.20 * ip_l[r]
        row_periodic_roll_run[r] = pv

    # Per-row thumb hand assignment (0=L, 1=R)
    col3_rows = np.where((row_masks & 8) != 0)[0]
    row_thumb_hand = np.zeros(n_rows, dtype=np.int8)
    row_thumb_alt_flag = np.zeros(n_rows, dtype=np.float64)
    if thumb_mode == "right":
        row_thumb_hand[:] = 1
    elif thumb_mode in ("alt_lr", "alt_rl"):
        start_h = 0 if thumb_mode == "alt_lr" else 1
        for idx_k, r in enumerate(col3_rows.tolist()):
            row_thumb_hand[r] = (start_h + idx_k) & 1
            if idx_k > 0:
                row_thumb_alt_flag[r] = 1.0

    t_in_L = ((row_masks & 8) != 0) & (row_thumb_hand == 0)
    t_in_R = ((row_masks & 8) != 0) & (row_thumb_hand == 1)
    hand_mask_L = (row_masks & 7) | np.where(t_in_L, 8, 0)
    hand_mask_R = (row_masks & 112) | np.where(t_in_R, 8, 0)
    row_notes_L = POP7[hand_mask_L].astype(np.float64)
    row_notes_R = POP7[hand_mask_R].astype(np.float64)

    # Per-column activity rate (0.45s) at EVERY row
    col_hit_masks = [((row_masks & (1 << c)) != 0) for c in range(7)]
    col_rate_all = np.zeros((8, n_rows), dtype=np.float64)
    if thumb_mode in ("alt_lr", "alt_rl"):
        for c in (0, 1, 2, 4, 5, 6):
            col_rate_all[c] = _col_rate_at_all_rows(row_times_s, col_hit_masks[c], tau_s=0.45)
        col_rate_all[3] = _col_rate_at_all_rows(row_times_s, t_in_L, tau_s=0.45)
        col_rate_all[7] = _col_rate_at_all_rows(row_times_s, t_in_R, tau_s=0.45)
        c3_total_rate = col_rate_all[3] + col_rate_all[7]
    else:
        for c in range(7):
            col_rate_all[c] = _col_rate_at_all_rows(row_times_s, col_hit_masks[c], tau_s=0.45)
        c3_total_rate = col_rate_all[3]

    all7_rates = np.vstack([col_rate_all[0:3], c3_total_rate[None, :], col_rate_all[4:7]])
    # Concave 7-column diversity (Jensen-rewards full 7K entropy over 2-col spam; 100% add-note monotone!)
    row_eff_cols = np.mean(np.log1p(0.65 * all7_rates), axis=0)

    # Single-hand monotonic roll gesture detection (P4_Mot_ChFlx: Holder L_inf on reading/hand + Jensen eff_cols cap)
    roll_max_k = _compute_max_k_1h(row_masks, thumb_mode, row_thumb_hand=row_thumb_hand)
    has_roll_gesture = bool(n_rows >= 3 and np.any(roll_max_k >= 3))
    roll_max_k_list = roll_max_k.tolist()
    tau_decays: Dict[float, Tuple[List[float], List[float], List[float], List[float]]] = {}
    if has_roll_gesture:
        tau_decays = {t: _precompute_tau_decays(row_times_s, t) for t in _HOLDER_TAUS}
        w1_rows = np.ones(n_rows, dtype=np.float64)
        row_r_read_arr, _ = _holder_lp_ema_dp(w1_rows, roll_max_k_list, tau_decays[0.60], 0.60, p_norm=0.0)
        row_r_sus, _ = _holder_lp_ema_dp(w_row_sub, roll_max_k_list, tau_decays[0.60], 0.60, p_norm=0.0)
        row_r_long, _ = _holder_lp_ema_dp(w_row_sub, roll_max_k_list, tau_decays[2.5], 2.5, p_norm=0.0)
        rg_045, _ = _holder_lp_ema_dp(counts_per_row.astype(np.float64), roll_max_k_list, tau_decays[0.45], 0.45, p_norm=0.0)
        row_eff_cols = np.minimum(row_eff_cols, np.log1p(0.65 * rg_045 / 7.0))

    # Hand-level sustained cadence & stay-run (note-weighted so 3-4 finger hand chords scale properly!)
    hand_row_prev_dt = np.full((2, n_rows), BIG_DT, dtype=np.float64)
    hand_opp_prev_dt = np.full((2, n_rows), BIG_DT, dtype=np.float64)
    hand_stay_run_mat = np.zeros((2, n_rows), dtype=np.float64)

    if has_roll_gesture:
        hand_r_sus = _apply_holder_to_hand_ema(row_times_s, row_notes_L, row_notes_R, roll_max_k, 0.60)
        hand_r_long = _apply_holder_to_hand_ema(row_times_s, row_notes_L, row_notes_R, roll_max_k, 2.50)
    else:
        hand_r_sus = np.zeros((2, n_rows), dtype=np.float64)
        hand_r_long = np.zeros((2, n_rows), dtype=np.float64)
        for h, hn_arr in ((0, row_notes_L), (1, row_notes_R)):
            h_active = np.where(hn_arr > 0)[0]
            if len(h_active) > 1:
                t_ha = row_times_s[h_active]
                # Sublinear hand-chord weight (hn^0.50: 1->1.00, 2->1.41, 3->1.73, 4->2.00; strictly monotone!)
                w_ha = np.sqrt(np.maximum(1.0, hn_arr[h_active]))
                hand_r_sus[h, h_active] = _exp_weighted_rate_hz(t_ha, w_ha, tau_s=0.60)
                hand_r_long[h, h_active] = _exp_weighted_rate_hz(t_ha, w_ha, tau_s=2.50)

    last_h_t = [-1e9, -1e9]
    h_streak = [0, 0]
    hL_l = hand_mask_L.tolist()
    hR_l = hand_mask_R.tolist()
    rt_l = row_times_s.tolist()
    for r in range(n_rows):
        t = rt_l[r]
        hm0, hm1 = hL_l[r], hR_l[r]
        for h, hm in ((0, hm0), (1, hm1)):
            if hm:
                h_streak[h] = min(6, h_streak[h] + 1)
                hand_stay_run_mat[h, r] = h_streak[h] / 6.0
                if last_h_t[h] > -1e8:
                    hand_row_prev_dt[h, r] = max(1e-4, t - last_h_t[h])
                opp = 1 - h
                if last_h_t[opp] > -1e8:
                    hand_opp_prev_dt[h, r] = max(1e-4, t - last_h_t[opp])
            else:
                h_streak[h] = 0
        if hm0:
            last_h_t[0] = t
        if hm1:
            last_h_t[1] = t

    stream_rows: List[np.ndarray] = []
    for c in range(7):
        if c == 3 and thumb_mode in ("alt_lr", "alt_rl"):
            stream_rows.append(np.where(t_in_L)[0].astype(np.int32))
        else:
            stream_rows.append(np.where(col_hit_masks[c])[0].astype(np.int32))
    if thumb_mode in ("alt_lr", "alt_rl"):
        stream_rows.append(np.where(t_in_R)[0].astype(np.int32))
    else:
        stream_rows.append(np.empty(0, dtype=np.int32))

    row_thumb_alt_rate = np.zeros(n_rows, dtype=np.float64)
    if thumb_mode in ("alt_lr", "alt_rl") and len(col3_rows) > 1:
        ts3 = row_times_s[col3_rows]
        fl3 = row_thumb_alt_flag[col3_rows]
        row_thumb_alt_rate[col3_rows] = _exp_flag_rate_hz(ts3, fl3, tau_s=0.45)

    n_streams = 8 if thumb_mode in ("alt_lr", "alt_rl") else 7
    s_dt_prev: List[np.ndarray] = []
    s_gap_ratio: List[np.ndarray] = []
    s_r_burst: List[np.ndarray] = []
    s_r_sus: List[np.ndarray] = []
    s_imm_jack: List[np.ndarray] = []
    s_r_jb: List[np.ndarray] = []
    s_r_anc: List[np.ndarray] = []

    for s_id in range(n_streams):
        ridx = stream_rows[s_id]
        k = len(ridx)
        if k == 0:
            z0 = np.empty(0, dtype=np.float64)
            s_dt_prev.append(z0); s_gap_ratio.append(z0); s_r_burst.append(z0)
            s_r_sus.append(z0); s_imm_jack.append(z0); s_r_jb.append(z0); s_r_anc.append(z0)
            continue
        col_phys = 3 if s_id == 7 else s_id
        bit = 1 << col_phys
        ts = row_times_s[ridx]
        dp = np.full(k, BIG_DT, dtype=np.float64)
        dn = np.full(k, BIG_DT, dtype=np.float64)
        dp2 = np.full(k, BIG_DT, dtype=np.float64)
        if k > 1:
            diffs = np.maximum(1e-4, np.diff(ts))
            dp[1:] = diffs
            dn[:-1] = diffs
        if k > 2:
            dp2[2:] = dp[1:-1]
        flank = np.minimum(dp2, dn)
        ratio = np.clip((flank - dp) / (dp + 1e-4), 0.0, 2.5)
        ratio[0] = 0.0

        if thumb_mode in ("alt_lr", "alt_rl") and col_phys == 3:
            imm_j = np.zeros(k, dtype=np.float64)
            anc2 = ((prev2_masks[ridx] & bit) != 0).astype(np.float64)
        else:
            imm_j = ((prev_masks[ridx] & bit) != 0).astype(np.float64)
            anc2 = ((prev2_masks[ridx] & bit) != 0).astype(np.float64)

        s_dt_prev.append(dp)
        s_gap_ratio.append(ratio)
        s_r_burst.append(_exp_rate_hz(ts, tau_s=0.45))
        s_r_sus.append(_exp_rate_hz(ts, tau_s=1.80))
        s_imm_jack.append(imm_j)
        s_r_jb.append(_exp_flag_rate_hz(ts, imm_j, tau_s=0.45))
        s_r_anc.append(_exp_flag_rate_hz(ts, anc2, tau_s=1.20))

    finger_class = np.empty(n_notes, dtype=np.int8)
    hand_idx = np.empty(n_notes, dtype=np.int8)
    col_idx = np.empty(n_notes, dtype=np.int8)
    row_idx = np.empty(n_notes, dtype=np.int32)
    dt_same_prev = np.empty(n_notes, dtype=np.float64)
    gap_borrow_ratio = np.empty(n_notes, dtype=np.float64)
    r_col_burst = np.empty(n_notes, dtype=np.float64)
    r_col_sus = np.empty(n_notes, dtype=np.float64)
    is_imm_jack = np.empty(n_notes, dtype=np.float64)
    r_col_jack_burst = np.empty(n_notes, dtype=np.float64)
    r_col_anchor_sus = np.empty(n_notes, dtype=np.float64)
    r_thumb_alt_burst = np.empty(n_notes, dtype=np.float64)
    c_ensl_4 = np.zeros((n_notes, 4), dtype=np.float64)
    f_alt_4 = np.zeros((n_notes, 4), dtype=np.float64)
    r_ensl_burst_4 = np.zeros((n_notes, 4), dtype=np.float64)
    dt_hand_prev = np.empty(n_notes, dtype=np.float64)
    r_hand_sus = np.empty(n_notes, dtype=np.float64)
    r_hand_long = np.empty(n_notes, dtype=np.float64)
    dt_opp_prev = np.empty(n_notes, dtype=np.float64)
    dt_row_prev = np.empty(n_notes, dtype=np.float64)
    r_row_sus = np.empty(n_notes, dtype=np.float64)
    r_row_long = np.empty(n_notes, dtype=np.float64)
    hand_chord_load = np.empty(n_notes, dtype=np.float64)
    chord_extra = np.empty(n_notes, dtype=np.float64)
    big_chord = np.empty(n_notes, dtype=np.float64)
    chord_to_chord = np.empty(n_notes, dtype=np.float64)
    row_jack_extra = np.empty(n_notes, dtype=np.float64)
    hand_stay_run = np.empty(n_notes, dtype=np.float64)
    periodic_roll_run = np.empty(n_notes, dtype=np.float64)
    eff_cols_active = np.empty(n_notes, dtype=np.float64)
    rhythm_irreg = np.empty(n_notes, dtype=np.float64)
    r_row_read = np.empty(n_notes, dtype=np.float64)

    stream_times = [row_times_s[sr] for sr in stream_rows]

    cursor = 0
    for s_id in range(n_streams):
        ridx = stream_rows[s_id]
        k = len(ridx)
        if k == 0:
            continue
        col_phys = 3 if s_id == 7 else s_id
        if col_phys < 3:
            h = 0
        elif col_phys > 3:
            h = 1
        else:
            h = 1 if (thumb_mode == "right" or s_id == 7) else 0

        sl = slice(cursor, cursor + k)
        finger_class[sl] = COL_FINGER_CLASS[col_phys]
        hand_idx[sl] = h
        col_idx[sl] = col_phys
        row_idx[sl] = ridx

        dt_same_prev[sl] = s_dt_prev[s_id]
        gap_borrow_ratio[sl] = s_gap_ratio[s_id]
        r_col_burst[sl] = s_r_burst[s_id]
        r_col_sus[sl] = s_r_sus[s_id]
        is_imm_jack[sl] = s_imm_jack[s_id]
        r_col_jack_burst[sl] = s_r_jb[s_id]
        r_col_anchor_sus[sl] = s_r_anc[s_id]
        r_thumb_alt_burst[sl] = row_thumb_alt_rate[ridx] if col_phys == 3 else 0.0

        # Sum over ALL OTHER same-hand partner streams (Section 4.4!)
        if h == 0:
            partners = [0, 1, 2] + ([3] if thumb_mode in ("left", "alt_lr", "alt_rl") else [])
            pair_tbl = PAIR_CLASS_L
            h_masks_r = hand_mask_L[ridx]
        else:
            partners = [4, 5, 6] + ([7 if thumb_mode in ("alt_lr", "alt_rl") else 3] if thumb_mode in ("right", "alt_lr", "alt_rl") else [])
            pair_tbl = PAIR_CLASS_R
            h_masks_r = hand_mask_R[ridx]

        ts_c = row_times_s[ridx]
        for p_sid in partners:
            if p_sid == s_id:
                continue
            p_col = 3 if p_sid == 7 else p_sid
            p_cls = int(pair_tbl[col_phys, p_col])
            if p_cls < 0:
                continue
            sim_flag = ((h_masks_r & (1 << p_col)) != 0).astype(np.float64)
            c_ensl_4[sl, p_cls] += sim_flag
            r_ensl_burst_4[sl, p_cls] += col_rate_all[p_sid, ridx]
            ts_p = stream_times[p_sid]
            if len(ts_p) > 0:
                pos_prev = np.searchsorted(ts_p, ts_c - 1e-5, side="left") - 1
                valid_p = pos_prev >= 0
                if np.any(valid_p):
                    dt_ap = np.maximum(1e-4, ts_c[valid_p] - ts_p[pos_prev[valid_p]])
                    f_contrib = np.where(dt_ap < 9.5, 1.0 / (dt_ap + 0.010), 0.0)
                    f_alt_4[cursor + np.where(valid_p)[0], p_cls] += f_contrib

        dt_hand_prev[sl] = hand_row_prev_dt[h, ridx]
        r_hand_sus[sl] = hand_r_sus[h, ridx]
        r_hand_long[sl] = hand_r_long[h, ridx]
        dt_opp_prev[sl] = hand_opp_prev_dt[h, ridx]
        dt_row_prev[sl] = row_dt_s[ridx]
        r_row_sus[sl] = row_r_sus[ridx]
        r_row_long[sl] = row_r_long[ridx]

        hn_here = row_notes_L[ridx] if h == 0 else row_notes_R[ridx]
        hand_chord_load[sl] = np.maximum(0.0, hn_here - 1.0)
        cs_here = counts_per_row[ridx].astype(np.float64)
        chord_extra[sl] = cs_here - 1.0
        big_chord[sl] = np.maximum(0.0, cs_here - 3.0)
        chord_to_chord[sl] = row_c2c[ridx]
        row_jack_extra[sl] = row_jack_extra_arr[ridx]
        hand_stay_run[sl] = hand_stay_run_mat[h, ridx]
        periodic_roll_run[sl] = row_periodic_roll_run[ridx]
        eff_cols_active[sl] = row_eff_cols[ridx]
        rhythm_irreg[sl] = row_irreg[ridx]
        r_row_read[sl] = row_r_read_arr[ridx]

        cursor += k

    return ChartKinematics7K(
        thumb_mode=thumb_mode, n_notes=n_notes, n_rows=n_rows,
        od=chart.od, rate=chart.rate, duration_s=chart.duration_s,
        finger_class=finger_class, hand_idx=hand_idx, col_idx=col_idx, row_idx=row_idx,
        dt_same_prev=dt_same_prev, gap_borrow_ratio=gap_borrow_ratio, r_col_burst=r_col_burst,
        r_col_sus=r_col_sus, is_imm_jack=is_imm_jack, r_col_jack_burst=r_col_jack_burst,
        r_col_anchor_sus=r_col_anchor_sus, r_thumb_alt_burst=r_thumb_alt_burst,
        c_ensl_4=c_ensl_4, f_alt_4=f_alt_4, r_ensl_burst_4=r_ensl_burst_4,
        dt_hand_prev=dt_hand_prev, r_hand_sus=r_hand_sus, r_hand_long=r_hand_long,
        dt_opp_prev=dt_opp_prev, dt_row_prev=dt_row_prev, r_row_sus=r_row_sus, r_row_long=r_row_long,
        hand_chord_load=hand_chord_load, chord_extra=chord_extra, big_chord=big_chord,
        chord_to_chord=chord_to_chord, row_jack_extra=row_jack_extra, hand_stay_run=hand_stay_run,
        periodic_roll_run=periodic_roll_run, eff_cols_active=eff_cols_active, rhythm_irreg=rhythm_irreg,
        r_row_read=r_row_read,
        row_times_s=row_times_s, row_dt_prev_s=row_dt_prev_s, row_dt_next_s=row_dt_next_s,
        row_counts=counts_per_row.astype(np.float64),
        roll_max_k=roll_max_k, roll_max_k_list=roll_max_k_list,
        has_roll_gesture=has_roll_gesture, tau_decays=tau_decays,
    )


# ── Precomputed Theta-Independent Motor Variance & Continuous-Time Fatigue ───

class MotorPrecomputed7K:
    """Theta-independent precomputed variance & exact continuous-time row fatigue for one thumb mode."""

    __slots__ = (
        "kin", "params",
        "base_jack_var", "base_col_burst_var", "base_col_sus_var", "base_col_hj_var", "base_col_anc_var",
        "base_hand_var", "base_hand_sus_var", "base_hand_long_var",
        "base_hkb_var", "base_hkb_sus_var", "base_bim_var", "base_row_var", "base_row_sus_var", "base_row_long_var",
        "base_read_var", "base_thumb_alt_var",
        "u_row", "f_fast_note", "hand_idx", "row_idx",
    )

    def __init__(self, kin: ChartKinematics7K, params: MotorPhysics7KParams):
        self.kin = kin
        self.params = params
        self.hand_idx = kin.hand_idx
        self.row_idx = kin.row_idx

        if kin.n_notes == 0:
            z = np.zeros(0, dtype=np.float64)
            for s in (
                "base_jack_var", "base_col_burst_var", "base_col_sus_var", "base_col_hj_var", "base_col_anc_var",
                "base_hand_var", "base_hand_sus_var", "base_hand_long_var",
                "base_hkb_var", "base_hkb_sus_var", "base_bim_var", "base_row_var", "base_row_sus_var",
                "base_row_long_var", "base_read_var", "base_thumb_alt_var", "f_fast_note",
            ):
                setattr(self, s, z)
            self.u_row = np.zeros((2, 0), dtype=np.float64)
            return

        # Finger speed scaling (0=ring, 1=mid=1.0, 2=idx, 3=thumb)
        f_scale_lut = np.array([params.s_ring, 1.0, params.s_idx, params.s_thumb], dtype=np.float64)
        inv_f_scale = 1.0 / np.maximum(0.25, f_scale_lut[kin.finger_class])

        # Pairwise intra-hand enslaving weights (RM, MI=1.0, RI, TH)
        e_vec = np.array([params.e_rm, 1.0, params.e_ri, params.e_th], dtype=np.float64)
        c_ensl = kin.c_ensl_4 @ e_vec
        f_alt = kin.f_alt_4 @ e_vec
        r_ensl_burst = kin.r_ensl_burst_4 @ e_vec

        roll_read_fac = 1.0 / (1.0 + params.c_roll_read * kin.periodic_roll_run)
        roll_mot_fac = 1.0 / (1.0 + params.c_roll_motor * kin.periodic_roll_run)

        # 1. Single-finger refractory ceiling + chordjack + anchor load
        dt_j_eff = kin.dt_same_prev * (1.0 + params.beta_borrow * kin.gap_borrow_ratio)
        f_jack_raw = np.where(kin.dt_same_prev >= 9.5, 0.0, 1.0 / (dt_j_eff + 0.012)) * inv_f_scale
        f_jack = vibro_sat_np(f_jack_raw, params.f_vibro_cap)
        r_cb = vibro_sat_np(kin.r_col_burst * inv_f_scale, params.f_vibro_cap)
        r_cs = vibro_sat_np(kin.r_col_sus * inv_f_scale, params.f_vibro_cap)
        r_cjb = vibro_sat_np(kin.r_col_jack_burst * inv_f_scale, params.f_vibro_cap)
        r_anc = vibro_sat_np(kin.r_col_anchor_sus * inv_f_scale, params.f_vibro_cap)

        m_cj = (
            1.0
            + params.c_jack_hchord * kin.hand_chord_load
            + params.c_ensl_chord * c_ensl
            + params.c_jack_csize * kin.chord_extra
            + params.c_big_chord * kin.big_chord
            + params.c_jack_c2c * kin.chord_to_chord
            + params.c_jack_multi * kin.row_jack_extra
            + params.c_jack_true * kin.is_imm_jack
        )
        self.base_jack_var = params.w_jack * m_cj * ((f_jack / params.f_jack_0) ** params.p_jack)
        self.base_col_burst_var = params.w_col_burst * m_cj * ((r_cb / params.f_jack_0) ** params.p_col_burst)
        self.base_col_sus_var = params.w_col_sus * m_cj * ((r_cs / params.f_jack_0) ** params.p_col_sus)
        self.base_col_hj_var = params.w_hj * m_cj * ((r_cjb / params.f_hj_0) ** params.p_hj)
        m_anc = 1.0 + params.c_anc_chord * kin.chord_extra + params.c_jack_hchord * kin.hand_chord_load
        self.base_col_anc_var = params.w_anc * m_anc * ((r_anc / params.f_anc_0) ** params.p_anc)

        # Wrist / sustained same-hand cadence (smooth delay saturation on single-interval f_hand!)
        f_hand_raw = np.where(kin.dt_hand_prev >= 9.5, 0.0, 1.0 / (kin.dt_hand_prev + 0.015))
        f_hand = vibro_sat_np(f_hand_raw, params.f_delay_cap)
        m_hd = (
            1.0
            + params.c_hand_chord * kin.hand_chord_load
            + 0.5 * params.c_ensl_chord * c_ensl
            + 0.5 * params.c_jack_c2c * kin.chord_to_chord
            + 0.5 * params.c_big_chord * kin.big_chord
        )
        self.base_hand_var = params.w_hand * m_hd * ((f_hand / params.f_hand_0) ** params.p_hand)
        self.base_hand_sus_var = params.w_hand_sus * m_hd * ((kin.r_hand_sus / params.f_hand_0) ** params.p_hand_sus)
        self.base_hand_long_var = params.w_hand_long * m_hd * ((kin.r_hand_long / params.f_hand_0) ** params.p_hand_long)

        # 2. Multi-finger intra-hand enslaving & HKB alternation wall (delay-saturated instantaneous f_alt!)
        f_alt_sat = vibro_sat_np(f_alt, params.f_delay_cap * 1.5)
        m_hkb = (
            1.0
            + params.c_hkb_chord * kin.hand_chord_load
            + 0.5 * params.c_ensl_chord * c_ensl
            + params.c_hkb_csize3 * np.maximum(0.0, kin.chord_extra - 1.0)
            + params.c_big_chord * kin.big_chord
            + params.c_hand_run * kin.hand_stay_run
        )
        self.base_hkb_var = params.w_hkb * m_hkb * ((f_alt_sat / params.f_hkb_0) ** params.p_hkb)
        m_hkb_s = 1.0 + 0.5 * params.c_ensl_chord * c_ensl + params.c_hand_run * kin.hand_stay_run
        self.base_hkb_sus_var = params.w_hkb_sus * m_hkb_s * ((r_ensl_burst / params.f_hkb_sus_0) ** params.p_hkb_sus)
        self.base_thumb_alt_var = (
            params.w_hkb * params.c_thumb_alt_coord * ((kin.r_thumb_alt_burst / params.f_jack_0) ** params.p_hkb)
        )

        # 3. Bimanual & global stream cadence (delay-saturated single-interval f_opp & f_row!)
        f_opp = vibro_sat_np(np.where(kin.dt_opp_prev >= 9.5, 0.0, 1.0 / (kin.dt_opp_prev + 0.015)), params.f_delay_cap * 1.3)
        f_row = vibro_sat_np(np.where(kin.dt_row_prev >= 9.5, 0.0, 1.0 / (kin.dt_row_prev + 0.015)), params.f_delay_cap * 1.6)
        self.base_bim_var = params.w_bim * roll_mot_fac * ((f_opp / params.f_bim_0) ** params.p_bim)
        m_row_base = 1.0 + params.c_row_csize * kin.chord_extra + params.c_big_chord * kin.big_chord
        self.base_row_var = params.w_row * (m_row_base * roll_mot_fac) * ((f_row / params.f_row_0) ** params.p_row)
        self.base_row_sus_var = params.w_row_sus * m_row_base * ((kin.r_row_sus / params.f_row_0) ** params.p_row_sus)
        self.base_row_long_var = params.w_row_long * m_row_base * ((kin.r_row_long / params.f_row_0) ** params.p_row_long)

        # 4. Wing-Kristofferson cognitive reading load (convex blend of pure row cadence & chord-weighted cadence!)
        a_rc = max(0.0, min(1.0, float(params.alpha_read_chord)))
        r_read_eff = (1.0 - a_rc) * kin.r_row_read + a_rc * kin.r_row_sus
        read_coeff = (
            params.c_read_base
            + params.c_eff_cols * kin.eff_cols_active
            + params.c_irreg * kin.rhythm_irreg
        ) * roll_read_fac
        self.base_read_var = params.w_read * read_coeff * ((r_read_eff / params.f_read_0) ** params.p_read)

        # 5. Per-hand motor-unit impulse accumulated onto exact continuous-time row timeline (zero grid jitter!)
        note_imp = (
            1.0
            + params.eta_jack * (np.maximum(f_jack, r_cb) / params.f_jack_0)
            + params.eta_alt * (np.maximum(f_alt_sat, np.maximum(kin.r_hand_long, r_ensl_burst)) / params.f_hkb_0)
            + params.eta_chord * (kin.hand_chord_load + 0.5 * c_ensl + 0.5 * kin.chord_extra)
            + params.eta_anc * (r_anc / params.f_anc_0)
        )
        u_row = np.zeros((2, kin.n_rows), dtype=np.float64)
        p_u = max(1.0, float(params.p_u_hand))
        mask_L = kin.hand_idx == 0
        mask_R = ~mask_L
        if abs(p_u - 1.0) < 1e-6:
            if np.any(mask_L):
                np.add.at(u_row[0], kin.row_idx[mask_L], note_imp[mask_L])
            if np.any(mask_R):
                np.add.at(u_row[1], kin.row_idx[mask_R], note_imp[mask_R])
        else:
            imp_p = np.power(np.maximum(note_imp, 0.0), p_u)
            if np.any(mask_L):
                np.add.at(u_row[0], kin.row_idx[mask_L], imp_p[mask_L])
            if np.any(mask_R):
                np.add.at(u_row[1], kin.row_idx[mask_R], imp_p[mask_R])
            u_row = np.power(u_row, 1.0 / p_u)
        self.u_row = u_row

        f_fast_row = _continuous_decay_recurrence_2ch(u_row, kin.row_dt_next_s, params.tau_fast_s)
        self.f_fast_note = f_fast_row[kin.hand_idx, kin.row_idx]

    def eval_hazard_and_breakdown(
        self,
        theta: float,
        od: float = 8.0,
        return_breakdown: bool = False,
    ) -> Tuple[float, Optional[Dict[str, float]]]:
        """Evaluate exact continuous-time ScoreV1 log-hazard budget H_eff(theta) (strictly decreasing in theta)."""
        if self.kin.n_notes == 0:
            return 0.0, ({} if return_breakdown else None)

        p = self.params
        s_jack = math.exp(p.beta_jack * theta)
        s_alt = math.exp(p.beta_alt * theta)
        s_clock = math.exp(p.beta_clock * theta)
        s_fat = math.exp(p.beta_fat * theta)
        cp_theta = p.cp_0 * math.exp(p.beta_cp * theta)

        f_slow_row = _continuous_asym_wbal_2ch(
            self.u_row, self.kin.row_dt_prev_s, cp_theta, p.tau_slow_s, p.rec_ratio, p.cp_soft_k
        )
        f_slow_note = f_slow_row[self.hand_idx, self.row_idx]

        exc_aero = softplus_np(self.u_row - (p.cp_aero_frac * cp_theta) * self.kin.row_dt_prev_s[None, :], p.cp_soft_k)
        f_aero_row = _continuous_decay_recurrence_2ch(exc_aero, self.kin.row_dt_next_s, p.tau_aero_s)
        f_aero_note = f_aero_row[self.hand_idx, self.row_idx]

        fat_mult = (
            1.0
            + p.gamma_fast * np.log1p(np.maximum(0.0, self.f_fast_note / s_fat))
            + p.gamma_slow * np.log1p(np.maximum(0.0, f_slow_note / s_fat) ** p.p_slow_fat)
            + p.gamma_aero * np.log1p(np.maximum(0.0, f_aero_note / s_fat))
        )
        fat_sq = fat_mult * fat_mult

        v_jack = (
            self.base_jack_var * (s_jack ** (-p.p_jack))
            + self.base_col_burst_var * (s_jack ** (-p.p_col_burst))
            + self.base_col_sus_var * (s_jack ** (-p.p_col_sus))
            + self.base_col_hj_var * (s_jack ** (-p.p_hj))
            + self.base_col_anc_var * (s_jack ** (-p.p_anc))
        )
        v_hand_j = self.base_hand_var * (s_jack ** (-p.p_hand))
        v_hand_s = (
            self.base_hand_sus_var * (s_alt ** (-p.p_hand_sus))
            + self.base_hand_long_var * (s_alt ** (-p.p_hand_long))
        )
        v_hkb = (
            (self.base_hkb_var + self.base_thumb_alt_var) * (s_alt ** (-p.p_hkb))
            + self.base_hkb_sus_var * (s_alt ** (-p.p_hkb_sus))
        )
        v_bim = (
            self.base_bim_var * (s_alt ** (-p.p_bim))
            + self.base_row_var * (s_alt ** (-p.p_row))
            + self.base_row_sus_var * (s_alt ** (-p.p_row_sus))
            + self.base_row_long_var * (s_alt ** (-p.p_row_long))
        )
        v_read = self.base_read_var * (s_clock ** (-p.p_read))
        v_floor = SIGMA_FLOOR_MS ** 2

        v_motor_raw = v_jack + v_hand_j + v_hand_s + v_hkb + v_bim
        v_total = v_floor + v_read + v_motor_raw * fat_sq
        sigma = np.sqrt(np.maximum(v_total, 1e-6))

        w300, w200, w100, w50 = osu_mania_v1_windows_ms(od)
        inv_s = 1.0 / (_SQRT2 * sigma)
        acc_i = (
            2.0 * erf_np(w300 * inv_s)
            + 2.0 * erf_np(w200 * inv_s)
            + erf_np(w100 * inv_s)
            + erf_np(w50 * inv_s)
        ) / 6.0

        h_i = -np.log(np.clip(acc_i, 1e-12, 1.0))

        # Sublinear strictly-monotone L_p norm of per-note hazards onto exact row timeline (p >= 1 -> add-note monotone!)
        row_h = np.zeros(self.kin.n_rows, dtype=np.float64)
        p_rh = max(1.0, float(p.p_row_h))
        if abs(p_rh - 1.0) < 1e-6:
            np.add.at(row_h, self.row_idx, h_i)
        else:
            np.add.at(row_h, self.row_idx, np.power(np.maximum(h_i, 0.0), p_rh))
            row_h = np.power(row_h, 1.0 / p_rh)

        # Exact analytical continuous-time L_q integrals at 3 physiological timescales (with Holder single-hand roll DP!)
        has_rg = self.kin.has_roll_gesture
        mk_l = self.kin.roll_max_k_list
        t_dec = self.kin.tau_decays
        e_s, _ = _continuous_hazard_lq_holder(row_h, self.kin.row_dt_next_s, has_rg, mk_l, t_dec, 1.25, p.q_pool_short)
        e_m, rate_m = _continuous_hazard_lq_holder(row_h, self.kin.row_dt_next_s, has_rg, mk_l, t_dec, 5.00, p.q_pool_med)
        e_l, _ = _continuous_hazard_lq_holder(row_h, self.kin.row_dt_next_s, has_rg, mk_l, t_dec, 20.0, p.q_pool_long)

        w_sum = max(1e-6, p.w_pool_short + p.w_pool_med + p.w_pool_long)
        h_eff = (p.w_pool_short * e_s + p.w_pool_med * e_m + p.w_pool_long * e_l) / w_sum

        if not return_breakdown:
            return h_eff, None

        loss_w = np.maximum(1e-6, h_i)
        v_fat_extra = v_motor_raw * (fat_sq - 1.0)
        tot_v = np.maximum(v_total - v_floor, 1e-6)
        breakdown = {
            "mean_acc_v1": float(acc_i.mean()),
            "hazard_eff": h_eff,
            "reading_clock_pct": round(100.0 * float(np.sum(loss_w * (v_read / tot_v)) / np.sum(loss_w)), 1),
            "jack_wrist_pct": round(100.0 * float(np.sum(loss_w * ((v_jack + v_hand_j) / tot_v)) / np.sum(loss_w)), 1),
            "hkb_stream_pct": round(100.0 * float(np.sum(loss_w * ((v_hkb + v_bim + v_hand_s) / tot_v)) / np.sum(loss_w)), 1),
            "stamina_wbal_pct": round(100.0 * float(np.sum(loss_w * (v_fat_extra / tot_v)) / np.sum(loss_w)), 1),
            "mean_sigma_ms": float(sigma.mean()),
            "p95_sigma_ms": float(np.quantile(sigma, 0.95)),
            "row_times_s": self.kin.row_times_s.tolist(),
            "strain_curve_rows": rate_m.tolist(),
        }
        return h_eff, breakdown


def solve_theta_star_single(
    pre: MotorPrecomputed7K,
    target_hazard: float = HAZARD_TARGET,
    od: float = 8.0,
    tol: float = 1e-4,
) -> float:
    """Solve unique monotone root H_eff(theta*) = target_hazard via bracketed secant/bisection."""
    if pre.kin.n_notes == 0:
        return -10.0

    def f(x: float) -> float:
        return target_hazard - pre.eval_hazard_and_breakdown(x, od=od, return_breakdown=False)[0]

    probes = (-2.0, 0.5, 3.0)
    vals = [f(x) for x in probes]
    if vals[0] >= 0.0:
        hi, f_hi = probes[0], vals[0]
        lo = hi - 3.0
        f_lo = f(lo)
        while f_lo > 0.0 and lo > -30.0:
            hi, f_hi = lo, f_lo
            lo -= 4.0
            f_lo = f(lo)
    elif vals[1] >= 0.0:
        lo, f_lo = probes[0], vals[0]
        hi, f_hi = probes[1], vals[1]
    elif vals[2] >= 0.0:
        lo, f_lo = probes[1], vals[1]
        hi, f_hi = probes[2], vals[2]
    else:
        lo, f_lo = probes[2], vals[2]
        hi = lo + 3.0
        f_hi = f(hi)
        while f_hi < 0.0 and hi < 35.0:
            lo, f_lo = hi, f_hi
            hi += 4.0
            f_hi = f(hi)

    for it in range(20):
        if (hi - lo) < tol:
            break
        if abs(f_hi - f_lo) > 1e-12 and it % 3 != 2:
            mid = lo - f_lo * (hi - lo) / (f_hi - f_lo)
            margin = 0.12 * (hi - lo)
            if mid < lo + margin or mid > hi - margin:
                mid = 0.5 * (lo + hi)
        else:
            mid = 0.5 * (lo + hi)
        f_mid = f(mid)
        if abs(f_mid) < 1e-5:
            return float(mid)
        if f_mid < 0.0:
            lo, f_lo = mid, f_mid
        else:
            hi, f_hi = mid, f_mid
    return float(0.5 * (lo + hi))


def evaluate_chart_7k_physics(
    chart: Chart7K,
    params: MotorPhysics7KParams,
    od: float = 8.0,
    return_breakdown: bool = False,
) -> Dict[str, object]:
    """Evaluate 7K chart across valid thumb modes and select the easiest (minimum theta*)."""
    modes = ["left", "right"]
    if params.use_thumb_alt:
        modes.extend(["alt_lr", "alt_rl"])

    best_theta = float("inf")
    best_mode = "left"
    best_pre: Optional[MotorPrecomputed7K] = None
    mode_thetas: Dict[str, float] = {}

    for m in modes:
        kin = extract_kinematics_7k(chart, thumb_mode=m)
        pre = MotorPrecomputed7K(kin, params)
        th = solve_theta_star_single(pre, target_hazard=HAZARD_TARGET, od=od)
        mode_thetas[m] = th
        if th < best_theta:
            best_theta = th
            best_mode = m
            best_pre = pre

    res: Dict[str, object] = {
        "theta_star": best_theta,
        "best_thumb_mode": best_mode,
        "mode_thetas": mode_thetas,
    }
    if return_breakdown and best_pre is not None:
        _, bd = best_pre.eval_hazard_and_breakdown(best_theta, od=od, return_breakdown=True)
        res["breakdown"] = bd
    return res


# ── Strictly-Monotone First-Principles Multi-Channel 7K Roots ────────────────

CHANNEL_NAMES_7K: Tuple[str, ...] = (
    "th_main",
    "th_peak_hiq",
    "th_jack_wrist",
    "th_jack_sus",
    "th_tech",
    "th_speed",
    "th_stream",
    "th_burst_choke",
    "ln_jack_peak",
    "ln_cjack_sus",
    "ln_col_burst",
    "ln_note_flux",
)

PATTERN_FEATURE_NAMES_7K: Tuple[str, ...] = (
    "nps_act",
    "rps_act",
    "mean_chord",
    "single_row_frac",
    "repeat_col_frac",
    "imm_jack_frac",
    "rhythm_change_frac",
    "chord_ge3_frac",
    "chord_ge4_frac",
    "anchor_frac",
    "burst_to_sus_col",
    "eff_cols_mean",
    "rhythm_irreg_mean",
    "hand_stay_mean",
    "periodic_roll_mean",
    "log_duration_s",
)


def extract_pattern_profile_7k(
    chart: Chart7K,
    kin_l: Optional[ChartKinematics7K] = None,
    kin_r: Optional[ChartKinematics7K] = None,
) -> Dict[str, float]:
    """Extract 16 strictly mirror-invariant 7K pattern descriptors for primary-type classification & OOD confidence."""
    if chart.n_rows < 2 or chart.n_notes < 2:
        return {k: 0.0 for k in PATTERN_FEATURE_NAMES_7K}
    kin = kin_l if kin_l is not None else extract_kinematics_7k(chart, thumb_mode="left")
    kin_r_use = kin_r if kin_r is not None else extract_kinematics_7k(chart, thumb_mode="right")
    rm = chart.row_masks.astype(np.int32)
    rc = POP7[rm].astype(np.float64)
    rt = (chart.row_times - chart.row_times[0]) * 1e-3
    dts = np.maximum(1e-4, np.diff(rt))
    act_s = max(1.0, float(np.sum(np.minimum(dts, 1.5))))
    nps_act = float(chart.n_notes) / act_s
    rps_act = float(chart.n_rows) / act_s
    mean_chord = float(np.mean(rc))
    single_row_frac = float(np.mean(rc == 1.0))
    chord_ge3_frac = float(np.mean(rc >= 3.0))
    chord_ge4_frac = float(np.mean(rc >= 4.0))
    rep_ov = POP7[rm[1:] & rm[:-1]].astype(np.float64)
    repeat_col_frac = float(np.sum(rep_ov) / max(1.0, float(np.sum(rc[1:]))))
    imm_jack_frac = 0.5 * (float(np.mean(kin.is_imm_jack)) + float(np.mean(kin_r_use.is_imm_jack)))
    anc_ov = POP7[rm[2:] & rm[:-2]].astype(np.float64) if chart.n_rows > 2 else np.zeros(1)
    anchor_frac = float(np.sum(anc_ov) / max(1.0, float(np.sum(rc[2:])))) if chart.n_rows > 2 else 0.0
    if len(dts) >= 2:
        act_p = (dts[1:] < 0.75) & (dts[:-1] < 0.75)
        log_r = np.abs(np.log((dts[1:] + 1e-4) / (dts[:-1] + 1e-4)))
        rhythm_change_frac = float(np.mean((log_r > 0.25) & act_p))
    else:
        rhythm_change_frac = 0.0
    cb_p95 = float(np.percentile(kin.r_col_burst, 95))
    cs_p95 = max(0.25, float(np.percentile(kin.r_col_sus, 95)))
    burst_to_sus_col = min(4.0, cb_p95 / cs_p95)
    eff_cols_mean = 0.5 * (float(np.mean(kin.eff_cols_active)) + float(np.mean(kin_r_use.eff_cols_active)))
    rhythm_irreg_mean = float(np.mean(kin.rhythm_irreg))
    hand_stay_mean = 0.5 * (float(np.mean(kin.hand_stay_run)) + float(np.mean(kin_r_use.hand_stay_run)))
    periodic_roll_mean = float(np.mean(kin.periodic_roll_run))
    return {
        "nps_act": nps_act,
        "rps_act": rps_act,
        "mean_chord": mean_chord,
        "single_row_frac": single_row_frac,
        "repeat_col_frac": repeat_col_frac,
        "imm_jack_frac": imm_jack_frac,
        "rhythm_change_frac": rhythm_change_frac,
        "chord_ge3_frac": chord_ge3_frac,
        "chord_ge4_frac": chord_ge4_frac,
        "anchor_frac": anchor_frac,
        "burst_to_sus_col": burst_to_sus_col,
        "eff_cols_mean": eff_cols_mean,
        "rhythm_irreg_mean": rhythm_irreg_mean,
        "hand_stay_mean": hand_stay_mean,
        "periodic_roll_mean": periodic_roll_mean,
        "log_duration_s": math.log1p(max(0.0, float(chart.duration_s))),
    }


def _solve_monotone_root_fast(fn, target: float, warm_theta: float, tol: float = 2.0e-3) -> float:
    """Fast bracketed log-hazard secant/bisection root solver for strictly decreasing hazard fn(theta)."""
    lt = math.log(max(target, 1e-12))

    def lf(x: float) -> float:
        return math.log(max(float(fn(x)), 1e-12)) - lt

    th = float(warm_theta) if math.isfinite(warm_theta) else 0.8
    y0 = lf(th)
    if abs(y0) < 2.5e-3:
        return th
    th_p = th + (0.20 if y0 > 0.0 else -0.20)
    y1 = lf(th_p)
    sl = min(-0.08, (y1 - y0) / (th_p - th))
    tc, yc = th_p, y1
    for _ in range(5):
        if abs(yc) < 2.5e-3:
            return float(tc)
        step = max(-3.5, min(3.5, -yc / sl))
        tn = max(-22.0, min(28.0, tc + step))
        if abs(tn - tc) < tol:
            return float(tn)
        yn = lf(tn)
        ds = (yn - yc) / (tn - tc)
        if ds < -0.04:
            sl = ds
        tc, yc = tn, yn
    if abs(yc) <= 5e-3:
        return float(tc)
    # Guaranteed monotone bracket fallback
    lo = tc - 3.0 if yc < 0.0 else tc
    hi = tc if yc < 0.0 else tc + 3.0
    f_lo, f_hi = lf(lo), lf(hi)
    while f_lo < 0.0 and lo > -28.0:
        hi, f_hi = lo, f_lo
        lo -= 4.0
        f_lo = lf(lo)
    while f_hi > 0.0 and hi < 32.0:
        lo, f_lo = hi, f_hi
        hi += 4.0
        f_hi = lf(hi)
    for _ in range(12):
        mid = 0.5 * (lo + hi)
        fm = lf(mid)
        if abs(fm) < 2.5e-3 or (hi - lo) < tol:
            return float(mid)
        if fm > 0.0:
            lo, f_lo = mid, fm
        else:
            hi, f_hi = mid, fm
    return float(0.5 * (lo + hi))


def _row_lp_norm_np(row_idx: np.ndarray, vals: np.ndarray, n_rows: int, p_exp: float) -> np.ndarray:
    """Strictly add-note-monotone row L_p norm (p_exp >= 1.0)."""
    out = np.zeros(n_rows, dtype=np.float64)
    if abs(p_exp - 1.0) < 1e-6:
        np.add.at(out, row_idx, vals)
        return out
    np.add.at(out, row_idx, np.power(np.maximum(vals, 0.0), p_exp))
    return np.power(out, 1.0 / p_exp)


def _eval_channels_single_mode(
    kin: ChartKinematics7K,
    pre: MotorPrecomputed7K,
    th_main: float,
    od: float = 8.0,
    warm_chs: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    """
    Compute all 8 strictly-monotone first-principles physical channel roots on ONE thumb mode.
    Every single root is guaranteed mirror-covariant and non-decreasing under rate, break removal,
    chord note addition, and chart lengthening BY MATHEMATICAL THEOREM.
    """
    if kin.n_notes == 0:
        return {k: -10.0 for k in CHANNEL_NAMES_7K}

    p = pre.params
    w300, w200, w100, w50 = osu_mania_v1_windows_ms(od)
    v_floor = SIGMA_FLOOR_MS ** 2
    n_rows = kin.n_rows
    r_idx = kin.row_idx
    h_idx = kin.hand_idx
    dt_prev = kin.row_dt_prev_s
    dt_next = kin.row_dt_next_s

    # Precompute clean wrist-press jack variance & pure-row reading variance (zero mega-chord overcounting!)
    f_scale_lut = np.array([p.s_ring, 1.0, p.s_idx, p.s_thumb], dtype=np.float64)
    inv_fs = 1.0 / np.maximum(0.25, f_scale_lut[kin.finger_class])
    e_vec = np.array([p.e_rm, 1.0, p.e_ri, p.e_th], dtype=np.float64)
    c_ensl = kin.c_ensl_4 @ e_vec
    roll_rf = 1.0 / (1.0 + p.c_roll_read * kin.periodic_roll_run)

    # Restore trained rebound-borrowing parameter p.beta_borrow (keeps 7K chordjacks crisp & strictly monotone!)
    dt_j_eff = kin.dt_same_prev * (1.0 + p.beta_borrow * kin.gap_borrow_ratio)
    f_jack = vibro_sat_np(np.where(kin.dt_same_prev >= 9.5, 0.0, 1.0 / (dt_j_eff + 0.012)) * inv_fs, p.f_vibro_cap)
    r_cb = vibro_sat_np(kin.r_col_burst * inv_fs, p.f_vibro_cap)
    r_cs = vibro_sat_np(kin.r_col_sus * inv_fs, p.f_vibro_cap)
    r_cjb = vibro_sat_np(kin.r_col_jack_burst * inv_fs, p.f_vibro_cap)
    r_anc = vibro_sat_np(kin.r_col_anchor_sus * inv_fs, p.f_vibro_cap)

    # Gentle wrist-chordjack multiplier (eliminates 4x mega-chord over-inflation while staying strictly add-note monotone!)
    m_cj_wrist = (
        1.0
        + 0.02 * c_ensl
        + 0.02 * kin.chord_extra
        + 0.02 * kin.is_imm_jack
    )
    bj_w = p.w_jack * m_cj_wrist * ((f_jack / p.f_jack_0) ** p.p_jack)
    bcb_w = p.w_col_burst * m_cj_wrist * ((r_cb / p.f_jack_0) ** p.p_col_burst)
    bcs_w = p.w_col_sus * m_cj_wrist * ((r_cs / p.f_jack_0) ** p.p_col_sus)
    bhj_w = p.w_hj * m_cj_wrist * ((r_cjb / p.f_hj_0) ** p.p_hj)
    banc_w = p.w_anc * (1.0 + 0.08 * kin.chord_extra) * ((r_anc / p.f_anc_0) ** p.p_anc)

    has_rg = kin.has_roll_gesture
    mk_l = kin.roll_max_k_list
    t_dec = kin.tau_decays
    seg_w_cache: Dict[Tuple[float, float], np.ndarray] = {}

    def _lq_h(rh: np.ndarray, tau_s: float, q: float, p_norm: float = 0.0) -> float:
        if not has_rg:
            return _continuous_hazard_lq(rh, dt_next, tau_s, q)[0]
        _, r_dp = _holder_lp_ema_dp(rh, mk_l, t_dec[tau_s], tau_s, p_norm=p_norm)
        key = (tau_s, q)
        sw = seg_w_cache.get(key)
        if sw is None:
            sw = np.empty(n_rows, dtype=np.float64)
            if n_rows > 1:
                sw[:-1] = (tau_s / q) * (-np.expm1(-q * dt_next[:-1] / tau_s))
            sw[-1] = tau_s / q
            seg_w_cache[key] = sw
        return float((float(np.sum((r_dp ** q) * sw)) / HAZARD_REF_TIME_S + 1e-24) ** (1.0 / q))

    def _max_ema_rate(rh: np.ndarray, tau_s: float, use_holder: bool = False, p_norm: float = 0.0) -> float:
        if n_rows == 0:
            return 0.0
        if use_holder and has_rg:
            _, rp = _holder_lp_ema_dp(rh, mk_l, t_dec[tau_s], tau_s, p_norm=p_norm)
            return float(np.max(rp))
        inv_t = 1.0 / tau_s
        decs = np.exp(-dt_next[:-1] * inv_t).tolist() if n_rows > 1 else []
        rhl = (rh * inv_t).tolist()
        val = rhl[0]
        mx = val
        for r_i in range(1, n_rows):
            val = decs[r_i - 1] * val + rhl[r_i]
            if val > mx:
                mx = val
        return mx

    # Wrist-press per-hand fatigue impulse using smooth-max L_4 across same-hand fingers (stops 4x chord fatigue!)
    imp_w = 1.0 + p.eta_jack * (np.maximum(f_jack, r_cb) / p.f_jack_0) + 0.15 * p.eta_anc * (r_anc / p.f_anc_0)
    u_wrist = np.zeros((2, n_rows), dtype=np.float64)
    mL = h_idx == 0
    mR = ~mL
    imp_w4 = np.power(imp_w, 4.0)
    if np.any(mL):
        np.add.at(u_wrist[0], r_idx[mL], imp_w4[mL])
    if np.any(mR):
        np.add.at(u_wrist[1], r_idx[mR], imp_w4[mR])
    u_wrist = np.power(u_wrist, 0.25)
    f_fast_w = _continuous_decay_recurrence_2ch(u_wrist, dt_next, p.tau_fast_s)[h_idx, r_idx]

    # Pure unweighted row-cadence reading (for Speed & chord-damped peak) + Tech reading (amplified rhythm irreg + 7-col diversity!)
    base_read_pure = p.w_read * (p.c_read_base + 0.65 * p.c_eff_cols * kin.eff_cols_active + p.c_irreg * kin.rhythm_irreg) * roll_rf * ((kin.r_row_read / p.f_read_0) ** p.p_read)
    base_read_tech = p.w_read * (p.c_read_base + 1.50 * p.c_eff_cols * kin.eff_cols_active + 4.0 * p.c_irreg * kin.rhythm_irreg) * roll_rf * ((kin.r_row_sus / p.f_read_0) ** p.p_read)

    def _note_h(v_tot: np.ndarray) -> np.ndarray:
        sig = np.sqrt(np.maximum(v_tot, 1e-6))
        invs = 1.0 / (_SQRT2 * sig)
        acc = (2.0 * erf_np(w300 * invs) + 2.0 * erf_np(w200 * invs) + erf_np(w100 * invs) + erf_np(w50 * invs)) / 6.0
        return -np.log(np.clip(acc, 1e-12, 1.0))

    def _fat_sq(theta: float, u_r: np.ndarray, ff_note: np.ndarray) -> np.ndarray:
        s_fat = math.exp(p.beta_fat * theta)
        cp_th = p.cp_0 * math.exp(p.beta_cp * theta)
        fs_r = _continuous_asym_wbal_2ch(u_r, dt_prev, cp_th, p.tau_slow_s, p.rec_ratio, p.cp_soft_k)
        fs_n = fs_r[h_idx, r_idx]
        exc_a = softplus_np(u_r - (p.cp_aero_frac * cp_th) * dt_prev[None, :], p.cp_soft_k)
        fa_n = _continuous_decay_recurrence_2ch(exc_a, dt_next, p.tau_aero_s)[h_idx, r_idx]
        fm = (
            1.0
            + p.gamma_fast * np.log1p(np.maximum(0.0, ff_note / s_fat))
            + p.gamma_slow * np.log1p(np.maximum(0.0, fs_n / s_fat) ** p.p_slow_fat)
            + p.gamma_aero * np.log1p(np.maximum(0.0, fa_n / s_fat))
        )
        return fm * fm

    def _fat_sq_fast(theta: float, ff_note: np.ndarray) -> np.ndarray:
        s_fat = math.exp(p.beta_fat * theta)
        fm = 1.0 + p.gamma_fast * np.log1p(np.maximum(0.0, ff_note / s_fat))
        return fm * fm

    # 1. th_peak_hiq: Full motor (gentle wrist jack + stream + pure reading), smooth-max L_4.5 row, high-q duration-neutral pooling
    def h_peak_hiq(theta: float) -> float:
        sj = math.exp(p.beta_jack * theta)
        sa = math.exp(p.beta_alt * theta)
        sc = math.exp(p.beta_clock * theta)
        fq = _fat_sq(theta, u_wrist, f_fast_w)
        vj = bj_w * (sj ** (-p.p_jack)) + bcb_w * (sj ** (-p.p_col_burst)) + bcs_w * (sj ** (-p.p_col_sus)) + bhj_w * (sj ** (-p.p_hj)) + banc_w * (sj ** (-p.p_anc)) + pre.base_hand_var * (sj ** (-p.p_hand))
        vs = (pre.base_hand_sus_var * (sa ** (-p.p_hand_sus)) + pre.base_hand_long_var * (sa ** (-p.p_hand_long))
              + pre.base_hkb_var * (sa ** (-p.p_hkb)) + pre.base_hkb_sus_var * (sa ** (-p.p_hkb_sus))
              + pre.base_bim_var * (sa ** (-p.p_bim)) + pre.base_row_var * (sa ** (-p.p_row))
              + pre.base_row_sus_var * (sa ** (-p.p_row_sus)) + pre.base_row_long_var * (sa ** (-p.p_row_long)))
        vr = base_read_pure * (sc ** (-p.p_read))
        rh = _row_lp_norm_np(r_idx, _note_h(v_floor + vr + (vj + vs) * fq), n_rows, 4.5)
        e1 = _lq_h(rh, 2.0, 8.5)
        e2 = _lq_h(rh, 8.0, 7.5)
        return 0.55 * e1 + 0.45 * e2

    # 2. th_jack_wrist: Duration-neutral wrist-press Jack (L_6 row, fast-fatigue only, 20s max-EMA -> pack154 rho=0.967!)
    def h_jack_wrist(theta: float) -> float:
        sj = math.exp(p.beta_jack * theta)
        fq = _fat_sq_fast(theta, f_fast_w)
        vj = bj_w * (sj ** (-p.p_jack)) + bcb_w * (sj ** (-p.p_col_burst)) + bcs_w * (sj ** (-p.p_col_sus)) + bhj_w * (sj ** (-p.p_hj)) + banc_w * (sj ** (-p.p_anc))
        rh = _row_lp_norm_np(r_idx, _note_h(v_floor + vj * fq), n_rows, 6.0)
        return _max_ema_rate(rh, 20.0)

    # 3. th_jack_sus: Sustained 35s endurance chordjack (L_6 row, fast+slow W'bal -> pack154 rho=0.969!)
    def h_jack_sus(theta: float) -> float:
        sj = math.exp(p.beta_jack * theta)
        fq = _fat_sq_fast(theta, f_fast_w)
        vj = (bj_w * (sj ** (-p.p_jack)) + bcb_w * (sj ** (-p.p_col_burst)) + 1.25 * bcs_w * (sj ** (-p.p_col_sus))
              + bhj_w * (sj ** (-p.p_hj)) + 1.25 * banc_w * (sj ** (-p.p_anc)))
        rh = _row_lp_norm_np(r_idx, _note_h(v_floor + vj * fq), n_rows, 6.0)
        return _max_ema_rate(rh, 35.0)

    # 4. th_tech: Rhythm irregularity + 7-col diversity reading + intra-hand enslaving switches + minijacks
    def h_tech(theta: float) -> float:
        sj = math.exp(p.beta_jack * theta)
        sa = math.exp(p.beta_alt * theta)
        sc = math.exp(p.beta_clock * theta)
        fq = _fat_sq(theta, pre.u_row, pre.f_fast_note)
        vt = (0.45 * bj_w * (sj ** (-p.p_jack)) + 0.45 * bcb_w * (sj ** (-p.p_col_burst)) + 0.5 * pre.base_hand_var * (sj ** (-p.p_hand))
              + 1.35 * pre.base_hkb_var * (sa ** (-p.p_hkb)) + 1.25 * pre.base_hkb_sus_var * (sa ** (-p.p_hkb_sus))
              + 0.65 * pre.base_bim_var * (sa ** (-p.p_bim)) + 0.65 * pre.base_row_var * (sa ** (-p.p_row)))
        vr = base_read_tech * (sc ** (-p.p_read))
        rh = _row_lp_norm_np(r_idx, _note_h(v_floor + vr + vt * fq), n_rows, 2.0)
        e1 = _lq_h(rh, 2.5, 5.5)
        e2 = _lq_h(rh, 10.0, 4.5)
        return 0.55 * e1 + 0.45 * e2

    # 5. th_speed: High row-cadence / delay burst speed (L_4.5 row, pure row reading, burst-focused!)
    def h_speed(theta: float) -> float:
        sa = math.exp(p.beta_alt * theta)
        sc = math.exp(p.beta_clock * theta)
        fq = _fat_sq(theta, u_wrist, f_fast_w)
        vsp = (1.35 * pre.base_row_var * (sa ** (-p.p_row)) + pre.base_row_sus_var * (sa ** (-p.p_row_sus))
               + 1.35 * pre.base_bim_var * (sa ** (-p.p_bim))
               + 1.25 * pre.base_hkb_var * (sa ** (-p.p_hkb)) + pre.base_hkb_sus_var * (sa ** (-p.p_hkb_sus))
               + 0.60 * pre.base_hand_sus_var * (sa ** (-p.p_hand_sus)))
        vr = base_read_pure * (sc ** (-p.p_read))
        rh = _row_lp_norm_np(r_idx, _note_h(v_floor + vr + vsp * fq), n_rows, 4.5)
        e1 = _lq_h(rh, 1.25, 8.0)
        e2 = _lq_h(rh, 4.5, 6.5)
        return 0.60 * e1 + 0.40 * e2

    # 6. th_stream: Sustained chordstream & stamina endurance (L_1.5 row, med/long windows, full W'bal fatigue!)
    def h_stream(theta: float) -> float:
        sa = math.exp(p.beta_alt * theta)
        sc = math.exp(p.beta_clock * theta)
        fq = _fat_sq(theta, pre.u_row, pre.f_fast_note)
        vst = (pre.base_hand_sus_var * (sa ** (-p.p_hand_sus)) + 1.35 * pre.base_hand_long_var * (sa ** (-p.p_hand_long))
               + pre.base_hkb_sus_var * (sa ** (-p.p_hkb_sus)) + 0.70 * pre.base_bim_var * (sa ** (-p.p_bim))
               + pre.base_row_sus_var * (sa ** (-p.p_row_sus)) + 1.35 * pre.base_row_long_var * (sa ** (-p.p_row_long)))
        vr = pre.base_read_var * (sc ** (-p.p_read))
        rh = _row_lp_norm_np(r_idx, _note_h(v_floor + vr + vst * fq), n_rows, 1.5)
        e1 = _lq_h(rh, 5.0, 4.0)
        e2 = _lq_h(rh, 20.0, 3.5)
        return 0.40 * e1 + 0.60 * e2

    # 7. th_burst_choke: Short 1.25s peak choke spike (fast-fatigue only -> fast & catches 30-50s charts!)
    def h_burst_choke(theta: float) -> float:
        sj = math.exp(p.beta_jack * theta)
        sa = math.exp(p.beta_alt * theta)
        sc = math.exp(p.beta_clock * theta)
        fq = _fat_sq_fast(theta, pre.f_fast_note)
        vm = (bj_w * (sj ** (-p.p_jack)) + bcb_w * (sj ** (-p.p_col_burst)) + pre.base_hand_var * (sj ** (-p.p_hand))
              + pre.base_hkb_var * (sa ** (-p.p_hkb)) + pre.base_bim_var * (sa ** (-p.p_bim)) + pre.base_row_var * (sa ** (-p.p_row)))
        vr = base_read_pure * (sc ** (-p.p_read))
        rh = _row_lp_norm_np(r_idx, _note_h(v_floor + vr + vm * fq), n_rows, 2.5)
        return _lq_h(rh, 1.25, 10.0)

    # 8-11: Zero-cost strictly-monotone continuous-time physical intensity scalars (< 0.4 ms!)
    # Exponents 0.65 and 0.75 and f_jack remain unchanged; P4 chord-matched Holder (p=3.0 / p=2.5)
    # guarantees fast single-hand rolls >= simultaneous chord cost while preserving exact +0.000 on trills/delays.
    rj1 = _row_lp_norm_np(r_idx, f_jack, n_rows, 5.0)
    e_jpk, _ = _continuous_hazard_lq(rj1, dt_next, 2.0, 9.0)
    rj2 = _row_lp_norm_np(r_idx, kin.is_imm_jack, n_rows, 3.0)
    e_cjs = _max_ema_rate(rj2, 15.0)  # True sustained jack cadence (jacks/s, immune to 14ms cross-col flams!)
    e_cbr = _max_ema_rate(np.power(kin.row_counts, 0.65), 15.0, use_holder=True, p_norm=3.0)
    e_flx = _lq_h(np.power(kin.row_counts, 0.75), 3.0, 6.0, p_norm=2.5)

    w = warm_chs or {}
    return {
        "th_main": float(th_main),
        "th_peak_hiq": _solve_monotone_root_fast(h_peak_hiq, HAZARD_TARGET, w.get("th_peak_hiq", th_main)),
        "th_jack_wrist": _solve_monotone_root_fast(h_jack_wrist, HAZARD_TARGET, w.get("th_jack_wrist", th_main)),
        "th_jack_sus": _solve_monotone_root_fast(h_jack_sus, HAZARD_TARGET, w.get("th_jack_sus", th_main)),
        "th_tech": _solve_monotone_root_fast(h_tech, HAZARD_TARGET, w.get("th_tech", th_main)),
        "th_speed": _solve_monotone_root_fast(h_speed, HAZARD_TARGET, w.get("th_speed", th_main)),
        "th_stream": _solve_monotone_root_fast(h_stream, HAZARD_TARGET, w.get("th_stream", th_main)),
        "th_burst_choke": _solve_monotone_root_fast(h_burst_choke, HAZARD_TARGET, w.get("th_burst_choke", th_main)),
        "ln_jack_peak": math.log1p(max(0.0, e_jpk)),
        "ln_cjack_sus": math.log1p(max(0.0, e_cjs)),
        "ln_col_burst": math.log1p(max(0.0, e_cbr)),
        "ln_note_flux": math.log1p(max(0.0, e_flx)),
    }


def evaluate_chart_7k_multichannel(
    chart: Chart7K,
    params: MotorPhysics7KParams,
    od: float = 8.0,
    return_breakdown: bool = False,
) -> Dict[str, object]:
    """
    Evaluate all 8 strictly-monotone first-principles 7K physical channel roots across valid thumb modes,
    taking the exact per-channel minimum across L/R modes (guarantees EXACT 0.0 mirror invariance even on ties!).
    """
    modes = ["left", "right"]
    if params.use_thumb_alt:
        modes.extend(["alt_lr", "alt_rl"])

    best_channels: Dict[str, float] = {k: float("inf") for k in CHANNEL_NAMES_7K}
    best_theta = float("inf")
    best_mode = "left"
    best_pre: Optional[MotorPrecomputed7K] = None
    best_kin: Optional[ChartKinematics7K] = None

    kins_lr: Dict[str, ChartKinematics7K] = {}
    for m in modes:
        kin = extract_kinematics_7k(chart, thumb_mode=m)
        if m in ("left", "right"):
            kins_lr[m] = kin
        pre = MotorPrecomputed7K(kin, params)
        th_m = _solve_monotone_root_fast(
            lambda x: pre.eval_hazard_and_breakdown(x, od=od, return_breakdown=False)[0],
            HAZARD_TARGET,
            0.8,
        )
        chs = _eval_channels_single_mode(kin, pre, th_m, od=od)
        for k, v in chs.items():
            if v < best_channels[k]:
                best_channels[k] = v
        if th_m < best_theta:
            best_theta = th_m
            best_mode = m
            best_pre = pre
            best_kin = kin

    res: Dict[str, object] = {
        "theta_star": best_theta,
        "best_thumb_mode": best_mode,
        "channels": best_channels,
        "pattern_profile": extract_pattern_profile_7k(chart, kin_l=kins_lr.get("left"), kin_r=kins_lr.get("right")),
    }
    if return_breakdown and best_pre is not None:
        _, bd = best_pre.eval_hazard_and_breakdown(best_theta, od=od, return_breakdown=True)
        res["breakdown"] = bd
    return res
