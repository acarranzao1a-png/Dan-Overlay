"""
motor_physics.py -- Pilar 1: Stochastic Human Motor Control Simulator for 4K VSRG (v4.5).

Original first-principles physics engine (zero MinaCalc, zero Sunny SR, zero legacy Ridge).
Models per-note human timing standard deviation sigma_i(theta) (in ms) from five
established laws of human motor control:
  1. Wing-Kristofferson (1973): fixed physiological baseline jitter (7.5 ms) +
     speed-coupled D4-invariant cognitive reading variance.
  2. True Same-Hand Jack Refractory Ceiling vs Wrist-Rocking Alternating Return (v4.5):
     Separates genuine same-hand jacks (direct chordjacks, minijacks, anchors, and split-jump
     trills [12]<->[34] where partner finger c^1 does NOT intervene) from forearm-rocking
     alternating stream/jumpstream finger returns (where partner finger c^1 actively rocks
     the wrist, permitting higher per-finger Hz without ballistic jackhammer overload).
  3. Finger Enslaving (Zatsiorsky) + HKB Phase Dynamics (Haken-Kelso-Bunz 1985) +
     true D4-invariant periodic roll/trill cycle facilitation (distinguishing repetitive
     4-key rolls from complex broken speedstreams!).
  4. Three-compartment neuromuscular fatigue (Fast Central + Glycolytic W'bal + Marathon
     Aerobic endurance with real break recovery), evaluated via exact 0.25s causal filtering.
  5. Exact osu!mania ScoreV1 OD hit-window projection + multi-scale row-smoothed L_q section
     choke pooling + Bayesian finite-sample sprint buffer.

Mathematical guarantees BY THEOREM:
  - Exact 0.000000 invariance under all 8 symmetries of D4 (L<->R swap & intra-hand flips).
  - Exact 0.000000 invariance to leading/trailing silence.
  - Strict monotonicity in rate r > 0 and skill theta (zero PAVA clamp ever needed).
  - Strict physiological break-removal counterfactual increase on courses/marathons.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from typing import Dict, Optional, Tuple

import numpy as np

from .chart_parser import Chart4K, POP4
from .native_bridge import (
    native_eval_acc_and_breakdown,
    native_exp_lfilter_2ch,
    native_extract_kinematics_arrays,
    native_solve_theta_batch,
    native_solve_theta_star,
)


def _exact_erf_np(x: np.ndarray) -> np.ndarray:
    """Exact IEEE-754 double-precision erf in pure stdlib+NumPy."""
    arr = np.asarray(x, dtype=np.float64)
    if arr.size == 0:
        return np.empty_like(arr)
    return np.fromiter(map(math.erf, arr.ravel().tolist()), dtype=np.float64, count=arr.size).reshape(arr.shape)


def _lfilter_1st_order_1d(b0: float, a1: float, x: np.ndarray) -> np.ndarray:
    """Exact causal 1st-order IIR y[t] = a1 * y[t-1] + b0 * x[t]."""
    n = len(x)
    if n == 0:
        return np.empty(0, dtype=np.float64)
    out = [0.0] * n
    s = 0.0
    xl = x.tolist()
    for i in range(n):
        s = a1 * s + b0 * xl[i]
        out[i] = s
    return np.asarray(out, dtype=np.float64)

_SQRT2 = math.sqrt(2.0)
SIGMA_FLOOR_MS = 7.5
FATIGUE_GRID_DT_S = 0.25
CHOKE_ROW_ALPHA = 0.86      # causal ~7-row (~0.8-1.5s) burst choke smoothing (exact rate-monotonic!)
CHOKE_ROW_ALPHA_MED = 0.965 # causal ~28-row (~3-6s) sustained passage choke smoothing (exact rate-monotonic!)


@dataclass
class MotorPhysicsParams:
    """Physically interpretable motor-control parameters learned via Implicit Differentiation."""
    # Skill scaling exponents (strictly positive -> guaranteed monotonicity in theta)
    beta_jack: float = 0.22
    beta_alt: float = 0.30
    beta_clock: float = 0.22
    beta_cp: float = 0.22
    beta_fat: float = 0.24

    # 1. True Same-Hand Jack & Sustained Chordjack Refractory Ceiling + Ballistic Vibro Saturation
    f_jack_0: float = 6.2
    f_vibro_cap: float = 22.0      # Hz ballistic vibro saturation ceiling (strictly monotonic!)
    w_jack: float = 180.0
    p_jack: float = 5.0
    w_col_burst: float = 220.0
    p_col_burst: float = 5.2
    w_col_sus: float = 140.0
    p_col_sus: float = 5.0
    beta_borrow: float = 0.05
    c_jack_hchord: float = 0.28    # 2-finger hand-chord jack load (e.g. [12]<->[34] split-jump trill!)
    c_jack_csize: float = 0.12
    c_jack_c2c: float = 0.18
    c_jack_split: float = 0.45     # Zatsiorsky chord-split jack enslaving ([12]->[1] / [1]->[12])
    c_jack_multi: float = 0.25     # multi-finger jumpjack / handjack / quadjack scaling
    c_jack_true: float = 0.20      # additive true same-hand jack multiplier (chordjacks / anchors / [12]<->[34])

    # 1B. Additive True Same-Hand Jack Extra Burst + Dedicated Anchor-Jack Wrist Load (v5.0!)
    f_hj_0: float = 6.2
    w_hj: float = 40.0
    p_hj: float = 5.2
    f_anc_0: float = 6.2
    w_anc: float = 45.0
    p_anc: float = 4.6
    c_anc_chord: float = 0.25

    # Wrist / sustained same-hand stroke cadence (instant + 0.60s burst + 2.50s note-weighted flux!)
    f_hand_0: float = 11.5
    w_hand: float = 85.0
    p_hand: float = 2.4
    w_hand_sus: float = 150.0      # 0.60s hand burst
    p_hand_sus: float = 3.6
    w_hand_long: float = 160.0     # 2.50s note-weighted sustained hand motor-unit flux!
    p_hand_long: float = 3.8
    c_hand_chord: float = 0.35

    # 2. Finger Enslaving + HKB anti-phase dynamics + Dedicated Intra-Hand Alternation Burst (v5.0!)
    f_hkb_0: float = 12.6
    w_hkb: float = 135.0
    p_hkb: float = 2.8
    f_hkb_sus_0: float = 12.0
    w_hkb_sus: float = 95.0        # pure 1-hand alternation (index<->middle) speedstream wall!
    p_hkb_sus: float = 4.4
    c_hkb_switch: float = 1.65
    c_hkb_chord: float = 0.15
    c_hkb_csize3: float = 0.35
    c_hand_run: float = 0.30       # sustained one-hand trill / anchor run penalty

    # 3. Bimanual & global stream cadence coordination (instant + 0.60s + 2.50s note-weighted flux!)
    f_bim_0: float = 18.5
    w_bim: float = 85.0
    p_bim: float = 2.6
    f_row_0: float = 23.0
    w_row: float = 65.0
    p_row: float = 2.6
    w_row_sus: float = 115.0       # 0.60s global row cadence
    p_row_sus: float = 3.4
    w_row_long: float = 110.0      # 2.50s note-weighted sustained global NPS motor flux!
    p_row_long: float = 3.8
    c_row_csize: float = 0.35
    c_roll_ease: float = 0.65      # legacy alias -> reading roll ease
    c_roll_read: float = 0.65      # periodic roll cognitive reading facilitation
    c_roll_motor: float = 0.18     # bounded bimanual coordination ease (NEVER cuts finger speed limit!)

    # 4. Wing-Kristofferson entropy-gated central clock & D4-invariant reading load
    w_read: float = 65.0
    f_read_0: float = 13.0
    p_read: float = 2.3
    c_read_base: float = 0.22
    c_ent: float = 1.15
    c_irreg: float = 0.45
    c_asym: float = 0.65

    # 5. Three-compartment neuromuscular fatigue with Asymmetric Skiba Recovery (v5.0!)
    tau_fast_s: float = 2.8
    tau_slow_s: float = 32.0
    tau_aero_s: float = 160.0
    rec_ratio: float = 0.60        # break recovery tau / active load tau (strictly monotone <= 1.0!)
    cp_0: float = 16.0
    cp_aero_frac: float = 0.38
    cp_soft_k: float = 1.8
    eta_jack: float = 0.28
    eta_alt: float = 0.28
    eta_chord: float = 0.20
    eta_anc: float = 0.18
    gamma_fast: float = 0.030
    gamma_slow: float = 0.045
    gamma_aero: float = 0.055
    p_slow_fat: float = 0.72

    # 6. Multi-scale row-smoothed L_q section choke + Bayesian finite-sample sprint buffer
    alpha_choke: float = 0.30
    alpha_choke_med: float = 0.24
    alpha_choke_peak: float = 0.16
    q_choke: float = 2.3
    q_choke_peak: float = 5.8
    n_sprint_ref: float = 210.0

    # 7. Affine bridge between Beta-IRT player skill and Dan skill scale (Gate 1 zero-shot)
    irt_scale: float = 1.45
    irt_shift: float = 0.35

    def to_dict(self) -> Dict[str, float]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, float]) -> "MotorPhysicsParams":
        valid = {k: float(v) for k, v in d.items() if k in cls.__dataclass_fields__}
        # Backward compatibility for v4.5 checkpoints lacking v5.0 fields
        if "w_anc" not in valid:
            valid["w_anc"] = 0.0
        if "w_hkb_sus" not in valid:
            valid["w_hkb_sus"] = 0.0
        if "eta_anc" not in valid:
            valid["eta_anc"] = 0.0
        if "rec_ratio" not in valid:
            valid["rec_ratio"] = 1.0
        if "c_roll_read" not in valid and "c_roll_ease" in valid:
            valid["c_roll_read"] = valid["c_roll_ease"]
        if "c_roll_motor" not in valid and "c_roll_ease" in valid:
            valid["c_roll_motor"] = valid["c_roll_ease"]
        return cls(**valid)


@dataclass
class ChartKinematics:
    """Precomputed parameter-free, strictly D4-symmetric per-note & per-row kinematics (v4.5)."""
    n_notes: int
    n_rows: int
    n_bins: int
    od: float
    rate: float
    duration_s: float

    # Per-note kinematics (float64, shape (N,))
    dt_same_prev: np.ndarray
    gap_borrow_ratio: np.ndarray
    r_col_burst: np.ndarray       # 0.45s all-hits finger Hz (rolls/streams/jacks)
    r_col_sus: np.ndarray         # 1.80s all-hits finger Hz
    is_hand_jack: np.ndarray      # 1.0 iff same-hand previous hit included this column (true jack/anchor/split-jump!)
    dt_hand_jack: np.ndarray      # dt_same_prev when is_hand_jack==1 else BIG_DT
    r_col_jack_burst: np.ndarray  # 0.45s true same-hand jack Hz
    r_col_jack_sus: np.ndarray    # 1.80s true same-hand jack Hz
    r_hand_alt_burst: np.ndarray  # 0.45s pure intra-hand alternation (index<->middle) Hz (v5.0!)
    is_anchor: np.ndarray         # 1.0 iff exact col hit-gap-hit anchor at r-2..r (v5.0!)
    r_col_anchor_sus: np.ndarray  # 1.20s sustained column anchor Hz (v5.0!)
    dt_alt_eff: np.ndarray
    dt_hand_prev: np.ndarray
    r_hand_sus: np.ndarray        # 0.60s sustained hand Hz
    r_hand_long: np.ndarray       # 2.50s sustained hand stream Hz
    dt_opp_prev: np.ndarray
    dt_row_prev: np.ndarray
    r_row_sus: np.ndarray         # 0.60s sustained global row Hz
    r_row_long: np.ndarray        # 2.50s sustained global stream Hz

    hand_idx: np.ndarray
    col_idx: np.ndarray
    row_idx: np.ndarray
    hand_chord_now: np.ndarray
    phase_switch: np.ndarray
    chord_size: np.ndarray
    chord_to_chord: np.ndarray
    split_jack: np.ndarray         # Zatsiorsky chord-split jack indicator (exact D4 & rate invariant)
    row_jack_extra: np.ndarray     # multi-finger jack count (n_row_jacks - 1)/3
    clean_roll_run: np.ndarray     # smoothed bimanual single-note alternation EMA
    periodic_roll_run: np.ndarray  # exact D4-invariant periodic 4-row roll / 2-row trill cycle EMA
    hand_stay_run: np.ndarray      # consecutive rows on same hand / 6.0

    # Per-note cognitive / reading kinematics (strictly D4-invariant!)
    read_entropy: np.ndarray
    rhythm_irreg: np.ndarray
    hand_asym: np.ndarray

    # Per-note triangular-splat indices & weights on FATIGUE_GRID_DT_S
    note_bin_lo: np.ndarray
    note_bin_hi: np.ndarray
    note_bin_w_hi: np.ndarray

    # Per-row timing & counts
    row_times_s: np.ndarray
    row_dt_s: np.ndarray
    row_counts: np.ndarray
    row_notes_L: np.ndarray
    row_notes_R: np.ndarray


def _d4_relational_code(prev_mask: int, curr_mask: int) -> int:
    """Exact D4-invariant relational transition code between two 4-bit row masks."""
    pL = prev_mask & 3
    pR = (prev_mask >> 2) & 3
    cL = curr_mask & 3
    cR = (curr_mask >> 2) & 3

    nL = POP4[cL]
    nR = POP4[cR]
    n_hi = nL if nL >= nR else nR
    n_lo = nR if nL >= nR else nL

    n_jack = POP4[prev_mask & curr_mask]
    p_swap = ((pL & 1) << 1) | ((pL >> 1) & 1) | (((pR & 1) << 3) | ((pR >> 1) << 2))
    n_alt = POP4[p_swap & curr_mask]

    hL_stay = 1 if (pL and cL) else 0
    hR_stay = 1 if (pR and cR) else 0
    n_hstay = hL_stay + hR_stay

    swL = 1 if ((pL == 3) != (cL == 3)) and (pL and cL) else 0
    swR = 1 if ((pR == 3) != (cR == 3)) and (pR and cR) else 0
    n_sw = swL + swR

    return int((((n_hi * 3 + n_lo) * 5 + n_jack) * 5 + n_alt) * 9 + n_hstay * 3 + n_sw)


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


def _exp_jack_rate_hz(times_s: np.ndarray, hj_flags: np.ndarray, tau_s: float) -> np.ndarray:
    """Matches Rust `exp_jack_rate_hz_into` to < 1e-14 (strictly rate-monotonic!)."""
    k = len(times_s)
    out = np.zeros(k, dtype=np.float64)
    if k <= 1:
        return out
    dts = np.maximum(1e-4, np.diff(times_s))
    decs = np.exp(-dts / tau_s).tolist()
    inv_tau = 1.0 / tau_s
    hjs = hj_flags.tolist()
    val = 0.0
    for i in range(1, k):
        val = (val + hjs[i] * inv_tau) * decs[i - 1]
        out[i] = val
    return out


def extract_kinematics(chart: Chart4K) -> ChartKinematics:
    """Extract strictly D4-symmetric, parameter-free kinematics from a Chart4K (v4.5)."""
    row_times_s = chart.row_times * 1e-3
    row_masks = chart.row_masks
    n_rows = int(chart.n_rows)

    if n_rows == 0:
        z = np.zeros(0, dtype=np.float64)
        zi = np.zeros(0, dtype=np.int32)
        return ChartKinematics(
            n_notes=0, n_rows=0, n_bins=1, od=chart.od, rate=chart.rate, duration_s=chart.duration_s,
            dt_same_prev=z, gap_borrow_ratio=z, r_col_burst=z, r_col_sus=z,
            is_hand_jack=z, dt_hand_jack=z, r_col_jack_burst=z, r_col_jack_sus=z,
            r_hand_alt_burst=z, is_anchor=z, r_col_anchor_sus=z,
            dt_alt_eff=z, dt_hand_prev=z, r_hand_sus=z, r_hand_long=z, dt_opp_prev=z, dt_row_prev=z,
            r_row_sus=z, r_row_long=z, hand_idx=zi, col_idx=zi, row_idx=zi, hand_chord_now=z,
            phase_switch=z, chord_size=z, chord_to_chord=z,
            split_jack=z, row_jack_extra=z, clean_roll_run=z, periodic_roll_run=z, hand_stay_run=z,
            read_entropy=z, rhythm_irreg=z, hand_asym=z, note_bin_lo=zi, note_bin_hi=zi,
            note_bin_w_hi=z, row_times_s=z, row_dt_s=z, row_counts=z, row_notes_L=z, row_notes_R=z,
        )

    counts_per_row = POP4[row_masks]
    n_notes = int(counts_per_row.sum())

    # Fast native Rust path (exact < 1e-13 parity with pure Python!)
    native_res = native_extract_kinematics_arrays(row_times_s, row_masks, n_notes)
    if native_res is not None:
        (
            row_dt_s, row_counts_f, row_notes_L, row_notes_R,
            dt_same_prev, gap_borrow_ratio, r_col_burst, r_col_sus,
            is_hand_jack, dt_hand_jack, r_col_jack_burst, r_col_jack_sus,
            r_hand_alt_burst, is_anchor, r_col_anchor_sus,
            dt_alt_eff, dt_hand_prev, r_hand_sus, r_hand_long,
            dt_opp_prev, dt_row_prev, r_row_sus, r_row_long,
            hand_idx, col_idx, row_idx, hand_chord_now, phase_switch,
            chord_size, chord_to_chord, split_jack, row_jack_extra,
            clean_roll_run, periodic_roll_run, hand_stay_run, read_entropy, rhythm_irreg, hand_asym,
        ) = native_res
        note_t = row_times_s[row_idx]
        max_t = float(note_t.max()) if n_notes > 0 else 0.0
        n_bins = int(math.ceil(max_t / FATIGUE_GRID_DT_S)) + 2
        pos = note_t / FATIGUE_GRID_DT_S
        note_bin_lo = np.clip(np.floor(pos).astype(np.int32), 0, n_bins - 2)
        note_bin_w_hi = np.clip(pos - note_bin_lo, 0.0, 1.0).astype(np.float64)
        note_bin_hi = note_bin_lo + 1
        return ChartKinematics(
            n_notes=n_notes, n_rows=n_rows, n_bins=n_bins, od=chart.od, rate=chart.rate, duration_s=chart.duration_s,
            dt_same_prev=dt_same_prev, gap_borrow_ratio=gap_borrow_ratio, r_col_burst=r_col_burst, r_col_sus=r_col_sus,
            is_hand_jack=is_hand_jack, dt_hand_jack=dt_hand_jack, r_col_jack_burst=r_col_jack_burst, r_col_jack_sus=r_col_jack_sus,
            r_hand_alt_burst=r_hand_alt_burst, is_anchor=is_anchor, r_col_anchor_sus=r_col_anchor_sus,
            dt_alt_eff=dt_alt_eff, dt_hand_prev=dt_hand_prev, r_hand_sus=r_hand_sus, r_hand_long=r_hand_long,
            dt_opp_prev=dt_opp_prev, dt_row_prev=dt_row_prev, r_row_sus=r_row_sus, r_row_long=r_row_long,
            hand_idx=hand_idx, col_idx=col_idx, row_idx=row_idx, hand_chord_now=hand_chord_now, phase_switch=phase_switch,
            chord_size=chord_size, chord_to_chord=chord_to_chord, split_jack=split_jack, row_jack_extra=row_jack_extra,
            clean_roll_run=clean_roll_run, periodic_roll_run=periodic_roll_run, hand_stay_run=hand_stay_run,
            read_entropy=read_entropy, rhythm_irreg=rhythm_irreg, hand_asym=hand_asym,
            note_bin_lo=note_bin_lo, note_bin_hi=note_bin_hi, note_bin_w_hi=note_bin_w_hi,
            row_times_s=row_times_s, row_dt_s=row_dt_s, row_counts=row_counts_f, row_notes_L=row_notes_L, row_notes_R=row_notes_R,
        )

    # Pure-Python / NumPy exact fallback
    row_dt_s = np.empty(n_rows, dtype=np.float64)
    row_dt_s[0] = 1.0
    if n_rows > 1:
        row_dt_s[1:] = np.maximum(1e-4, np.diff(row_times_s))

    row_r_sus = _exp_rate_hz(row_times_s, tau_s=0.60)
    row_r_long = _exp_weighted_rate_hz(row_times_s, counts_per_row.astype(np.float64) * 0.65, tau_s=2.50)

    row_irreg = np.zeros(n_rows, dtype=np.float64)
    if n_rows > 2:
        dt_curr = row_dt_s[2:]
        dt_prev = row_dt_s[1:-1]
        row_irreg[2:] = np.minimum(np.abs(np.log((dt_curr + 1e-4) / (dt_prev + 1e-4))), 2.0)

    W = 16
    row_ent = np.zeros(n_rows, dtype=np.float64)
    row_asym = np.zeros(n_rows, dtype=np.float64)
    row_notes_L = np.zeros(n_rows, dtype=np.float64)
    row_notes_R = np.zeros(n_rows, dtype=np.float64)

    code_counts: Dict[int, int] = {}
    ring_codes = [0] * W
    ring_nL = [0] * W
    ring_nR = [0] * W
    sum_nL = 0
    sum_nR = 0
    inv_log_W = 1.0 / math.log(W)
    n_in_win = 0

    prev_m = 0
    for r in range(n_rows):
        m = int(row_masks[r]) & 15
        nL = int(POP4[m & 3])
        nR = int(POP4[(m >> 2) & 3])
        row_notes_L[r] = float(nL)
        row_notes_R[r] = float(nR)

        code = _d4_relational_code(prev_m, m) if r > 0 else -1
        pos = r % W
        if n_in_win == W:
            old_c = ring_codes[pos]
            cnt_old = code_counts[old_c] - 1
            if cnt_old <= 0:
                del code_counts[old_c]
            else:
                code_counts[old_c] = cnt_old
            sum_nL -= ring_nL[pos]
            sum_nR -= ring_nR[pos]
        else:
            n_in_win += 1

        ring_codes[pos] = code
        ring_nL[pos] = nL
        ring_nR[pos] = nR
        code_counts[code] = code_counts.get(code, 0) + 1
        sum_nL += nL
        sum_nR += nR

        if n_in_win >= 4:
            ent = 0.0
            inv_n = 1.0 / n_in_win
            for cnt in code_counts.values():
                p = cnt * inv_n
                ent -= p * math.log(p)
            row_ent[r] = min(1.0, ent * inv_log_W)
            tot_lr = sum_nL + sum_nR
            row_asym[r] = abs(sum_nL - sum_nR) / float(tot_lr) if tot_lr > 0 else 0.0
        prev_m = m

    prev_counts = np.zeros(n_rows, dtype=np.int32)
    prev_masks = np.zeros(n_rows, dtype=np.int32)
    if n_rows > 1:
        prev_counts[1:] = counts_per_row[:-1]
        prev_masks[1:] = row_masks[:-1]
    row_c2c = ((counts_per_row >= 2) & (prev_counts >= 2)).astype(np.float64)

    ov_masks = prev_masks & row_masks
    row_jack_extra_arr = np.maximum(0.0, POP4[ov_masks].astype(np.float64) - 1.0) / 3.0
    is_clean_roll = (
        (ov_masks == 0)
        & (counts_per_row == 1)
        & (prev_counts == 1)
        & (((prev_masks & 3) > 0) != ((row_masks & 3) > 0))
    ).astype(np.float64)
    if n_rows > 0:
        is_clean_roll[0] = 0.0
    row_clean_roll_run = _lfilter_1st_order_1d(0.25, 0.75, is_clean_roll)

    is_periodic = np.zeros(n_rows, dtype=np.float64)
    m_list = (row_masks & 15).tolist()
    c_list = counts_per_row.tolist()
    for r in range(3, n_rows):
        m = m_list[r]
        pm = m_list[r - 1]
        if (m & pm) == 0 and c_list[r] == 1:
            p4 = (
                r >= 5
                and m == m_list[r - 4]
                and pm == m_list[r - 5]
                and (m | pm | m_list[r - 2] | m_list[r - 3]) == 15
            )
            p2 = (m == m_list[r - 2] and pm == m_list[r - 3] and m != pm)
            if p4 or p2:
                is_periodic[r] = 1.0
    row_periodic_roll_run = _lfilter_1st_order_1d(0.20, 0.80, is_periodic)

    col_row_indices: list[list[int]] = [[], [], [], []]
    for r in range(n_rows):
        m = int(row_masks[r])
        if m & 1:
            col_row_indices[0].append(r)
        if m & 2:
            col_row_indices[1].append(r)
        if m & 4:
            col_row_indices[2].append(r)
        if m & 8:
            col_row_indices[3].append(r)

    hand_row_prev_dt = np.full((2, n_rows), 10.0, dtype=np.float64)
    hand_opp_prev_dt = np.full((2, n_rows), 10.0, dtype=np.float64)
    hand_phase_switch = np.zeros((2, n_rows), dtype=np.float64)
    hand_chord_flag = np.zeros((2, n_rows), dtype=np.float64)
    hand_r_sus = np.zeros((2, n_rows), dtype=np.float64)
    hand_r_long = np.zeros((2, n_rows), dtype=np.float64)
    hand_r_alt_burst = np.zeros((2, n_rows), dtype=np.float64)
    hand_stay_run_mat = np.zeros((2, n_rows), dtype=np.float64)
    hand_prev_mask_mat = np.zeros((2, n_rows), dtype=np.int32)

    for h in (0, 1):
        hn_arr = row_notes_L if h == 0 else row_notes_R
        h_active = np.where(hn_arr > 0)[0]
        if len(h_active) > 1:
            t_ha = row_times_s[h_active]
            hand_r_sus[h, h_active] = _exp_rate_hz(t_ha, tau_s=0.60)
            w_ha = np.where(hn_arr[h_active] >= 2.0, 1.75, 1.0)
            hand_r_long[h, h_active] = _exp_weighted_rate_hz(t_ha, w_ha, tau_s=2.50)
            hm_seq = (row_masks[h_active] >> (2 * h)) & 3
            alt_f = np.zeros(len(h_active), dtype=np.float64)
            alt_f[1:] = (((hm_seq[1:] == 1) & (hm_seq[:-1] == 2)) | ((hm_seq[1:] == 2) & (hm_seq[:-1] == 1))).astype(np.float64)
            hand_r_alt_burst[h, h_active] = _exp_jack_rate_hz(t_ha, alt_f, tau_s=0.45)

    last_h_t = [-1e9, -1e9]
    last_h_chord = [-1, -1]
    last_h_mask = [0, 0]
    h_streak = [0, 0]
    for r in range(n_rows):
        t = float(row_times_s[r])
        m = int(row_masks[r])
        h_masks = (m & 3, (m >> 2) & 3)
        for h in (0, 1):
            hm = h_masks[h]
            if hm:
                hand_prev_mask_mat[h, r] = last_h_mask[h]
                h_streak[h] = min(6, h_streak[h] + 1)
                hand_stay_run_mat[h, r] = h_streak[h] / 6.0
                is_ch = 1 if hm == 3 else 0
                hand_chord_flag[h, r] = float(is_ch)
                if last_h_t[h] > -1e8:
                    hand_row_prev_dt[h, r] = max(1e-4, t - last_h_t[h])
                    if last_h_chord[h] != -1 and last_h_chord[h] != is_ch:
                        hand_phase_switch[h, r] = 1.0
                opp = 1 - h
                if last_h_t[opp] > -1e8:
                    hand_opp_prev_dt[h, r] = max(1e-4, t - last_h_t[opp])
            else:
                h_streak[h] = 0
        for h in (0, 1):
            hm = h_masks[h]
            if hm:
                last_h_t[h] = t
                last_h_chord[h] = 1 if hm == 3 else 0
                last_h_mask[h] = hm

    BIG_DT = 10.0
    col_dt_prev: list[np.ndarray] = []
    col_r_burst: list[np.ndarray] = []
    col_r_sus: list[np.ndarray] = []
    col_is_hj: list[np.ndarray] = []
    col_dt_hj: list[np.ndarray] = []
    col_r_jb: list[np.ndarray] = []
    col_r_js: list[np.ndarray] = []
    col_is_anc: list[np.ndarray] = []
    col_r_anc: list[np.ndarray] = []
    col_gap_ratio: list[np.ndarray] = []
    for c in range(4):
        ridx = np.asarray(col_row_indices[c], dtype=np.int32)
        k = len(ridx)
        if k == 0:
            z0 = np.empty(0, dtype=np.float64)
            col_dt_prev.append(z0); col_r_burst.append(z0); col_r_sus.append(z0)
            col_is_hj.append(z0); col_dt_hj.append(z0); col_r_jb.append(z0); col_r_js.append(z0)
            col_is_anc.append(z0); col_r_anc.append(z0)
            col_gap_ratio.append(z0)
            continue
        h = c >> 1
        bit = 1 << c
        hbit = 1 << (c & 1)
        ts = row_times_s[ridx]
        dp = np.full(k, BIG_DT, dtype=np.float64)
        dn = np.full(k, BIG_DT, dtype=np.float64)
        dp2 = np.full(k, BIG_DT, dtype=np.float64)
        hj = np.zeros(k, dtype=np.float64)
        anc = np.zeros(k, dtype=np.float64)
        valid_a = ridx >= 2
        if np.any(valid_a):
            ra = ridx[valid_a]
            anc[valid_a] = (((row_masks[ra - 2] & bit) != 0) & ((row_masks[ra - 1] & bit) == 0)).astype(np.float64)
        if k > 1:
            diffs = np.maximum(1e-4, np.diff(ts))
            dp[1:] = diffs
            dn[:-1] = diffs
            hj[1:] = ((hand_prev_mask_mat[h, ridx[1:]] & hbit) != 0).astype(np.float64)
        if k > 2:
            dp2[2:] = dp[1:-1]
        flank = np.minimum(dp2, dn)
        ratio = np.clip((flank - dp) / (dp + 1e-4), 0.0, 2.5)
        ratio[0] = 0.0
        col_dt_prev.append(dp)
        col_r_burst.append(_exp_rate_hz(ts, tau_s=0.45))
        col_r_sus.append(_exp_rate_hz(ts, tau_s=1.80))
        col_is_hj.append(hj)
        col_dt_hj.append(np.where(hj > 0.5, dp, BIG_DT))
        col_r_jb.append(_exp_jack_rate_hz(ts, hj, tau_s=0.45))
        col_r_js.append(_exp_jack_rate_hz(ts, hj, tau_s=1.80))
        col_is_anc.append(anc)
        col_r_anc.append(_exp_jack_rate_hz(ts, anc, tau_s=1.20))
        col_gap_ratio.append(ratio)

    col_dt_alt_eff: list[np.ndarray] = []
    for c in range(4):
        ridx = np.asarray(col_row_indices[c], dtype=np.int32)
        pidx = np.asarray(col_row_indices[c ^ 1], dtype=np.int32)
        k = len(ridx)
        if k == 0:
            col_dt_alt_eff.append(np.empty(0, dtype=np.float64))
            continue
        if len(pidx) == 0:
            col_dt_alt_eff.append(np.full(k, BIG_DT, dtype=np.float64))
            continue
        ts_c = row_times_s[ridx]
        ts_p = row_times_s[pidx]
        pos_prev = np.searchsorted(ts_p, ts_c - 1e-5, side="left") - 1
        dt_ap = np.full(k, BIG_DT, dtype=np.float64)
        valid_p = pos_prev >= 0
        dt_ap[valid_p] = np.maximum(1e-4, ts_c[valid_p] - ts_p[pos_prev[valid_p]])

        pos_next = np.searchsorted(ts_p, ts_c + 1e-5, side="right")
        dt_an = np.full(k, BIG_DT, dtype=np.float64)
        valid_n = pos_next < len(ts_p)
        dt_an[valid_n] = np.maximum(1e-4, ts_p[pos_next[valid_n]] - ts_c[valid_n])

        flank_alt = np.clip((dt_an - dt_ap) / (dt_ap + 1e-4), 0.0, 2.0)
        col_dt_alt_eff.append(dt_ap * (1.0 + 0.15 * flank_alt))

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

    cursor = 0
    for c in range(4):
        ridx = np.asarray(col_row_indices[c], dtype=np.int32)
        k = len(ridx)
        if k == 0:
            continue
        h = c >> 1
        bit = 1 << c
        sl = slice(cursor, cursor + k)
        dt_same_prev[sl] = col_dt_prev[c]
        gap_borrow_ratio[sl] = col_gap_ratio[c]
        r_col_burst[sl] = col_r_burst[c]
        r_col_sus[sl] = col_r_sus[c]
        is_hand_jack[sl] = col_is_hj[c]
        dt_hand_jack[sl] = col_dt_hj[c]
        r_col_jack_burst[sl] = col_r_jb[c]
        r_col_jack_sus[sl] = col_r_js[c]
        r_hand_alt_burst[sl] = hand_r_alt_burst[h, ridx]
        is_anchor[sl] = col_is_anc[c]
        r_col_anchor_sus[sl] = col_r_anc[c]
        dt_alt_eff[sl] = col_dt_alt_eff[c]
        dt_hand_prev[sl] = hand_row_prev_dt[h, ridx]
        r_hand_sus[sl] = hand_r_sus[h, ridx]
        r_hand_long[sl] = hand_r_long[h, ridx]
        dt_opp_prev[sl] = hand_opp_prev_dt[h, ridx]
        dt_row_prev[sl] = row_dt_s[ridx]
        r_row_sus[sl] = row_r_sus[ridx]
        r_row_long[sl] = row_r_long[ridx]
        hand_idx[sl] = h
        col_idx[sl] = c
        row_idx[sl] = ridx
        hand_chord_now[sl] = hand_chord_flag[h, ridx]
        phase_switch[sl] = hand_phase_switch[h, ridx]
        chord_size[sl] = counts_per_row[ridx].astype(np.float64)
        chord_to_chord[sl] = row_c2c[ridx]
        is_imm_jack = ((prev_masks[ridx] & bit) != 0)
        p_hm = (prev_masks[ridx] >> (2 * h)) & 3
        c_hm = (row_masks[ridx] >> (2 * h)) & 3
        split_jack[sl] = (is_imm_jack & ((p_hm == 3) != (c_hm == 3))).astype(np.float64)
        row_jack_extra[sl] = row_jack_extra_arr[ridx]
        clean_roll_run[sl] = row_clean_roll_run[ridx]
        periodic_roll_run[sl] = row_periodic_roll_run[ridx]
        hand_stay_run[sl] = hand_stay_run_mat[h, ridx]
        read_entropy[sl] = row_ent[ridx]
        rhythm_irreg[sl] = row_irreg[ridx]
        hand_asym[sl] = row_asym[ridx]
        cursor += k

    dt_row_prev[row_idx == 0] = BIG_DT
    row_dt_s[0] = 0.0

    note_t = row_times_s[row_idx]
    max_t = float(note_t.max()) if n_notes > 0 else 0.0
    n_bins = int(math.ceil(max_t / FATIGUE_GRID_DT_S)) + 2
    pos = note_t / FATIGUE_GRID_DT_S
    note_bin_lo = np.clip(np.floor(pos).astype(np.int32), 0, n_bins - 2)
    note_bin_w_hi = np.clip(pos - note_bin_lo, 0.0, 1.0).astype(np.float64)
    note_bin_hi = note_bin_lo + 1

    return ChartKinematics(
        n_notes=n_notes, n_rows=n_rows, n_bins=n_bins, od=chart.od, rate=chart.rate, duration_s=chart.duration_s,
        dt_same_prev=dt_same_prev, gap_borrow_ratio=gap_borrow_ratio, r_col_burst=r_col_burst, r_col_sus=r_col_sus,
        is_hand_jack=is_hand_jack, dt_hand_jack=dt_hand_jack, r_col_jack_burst=r_col_jack_burst, r_col_jack_sus=r_col_jack_sus,
        r_hand_alt_burst=r_hand_alt_burst, is_anchor=is_anchor, r_col_anchor_sus=r_col_anchor_sus,
        dt_alt_eff=dt_alt_eff, dt_hand_prev=dt_hand_prev, r_hand_sus=r_hand_sus, r_hand_long=r_hand_long,
        dt_opp_prev=dt_opp_prev, dt_row_prev=dt_row_prev, r_row_sus=r_row_sus, r_row_long=r_row_long,
        hand_idx=hand_idx, col_idx=col_idx, row_idx=row_idx, hand_chord_now=hand_chord_now, phase_switch=phase_switch,
        chord_size=chord_size, chord_to_chord=chord_to_chord, split_jack=split_jack, row_jack_extra=row_jack_extra,
        clean_roll_run=clean_roll_run, periodic_roll_run=periodic_roll_run, hand_stay_run=hand_stay_run,
        read_entropy=read_entropy, rhythm_irreg=rhythm_irreg, hand_asym=hand_asym,
        note_bin_lo=note_bin_lo, note_bin_hi=note_bin_hi, note_bin_w_hi=note_bin_w_hi,
        row_times_s=row_times_s, row_dt_s=row_dt_s, row_counts=counts_per_row.astype(np.float64),
        row_notes_L=row_notes_L, row_notes_R=row_notes_R,
    )


def osu_mania_v1_windows_ms(od: float) -> Tuple[float, float, float, float]:
    """Exact osu!mania ScoreV1 judgement half-windows (ms): (W_300, W_200, W_100, W_50)."""
    od_c = max(0.0, min(11.0, float(od)))
    w300 = max(16.0, 64.0 - 3.0 * od_c)
    w200 = max(w300 + 1.0, 97.0 - 3.0 * od_c)
    w100 = max(w200 + 1.0, 127.0 - 3.0 * od_c)
    w50 = max(w100 + 1.0, 151.0 - 3.0 * od_c)
    return w300, w200, w100, w50


def _softplus_np(x: np.ndarray, k: float = 2.0) -> np.ndarray:
    kx = k * x
    return np.where(kx > 30.0, x, np.log1p(np.exp(np.clip(kx, -60.0, 30.0))) / k)


def _vibro_sat_np(f: np.ndarray, f_cap: float) -> np.ndarray:
    return f / (1.0 + f / max(2.0, f_cap))


def _exp_lfilter_2ch(u_grid: np.ndarray, tau_s: float, dt_s: float = FATIGUE_GRID_DT_S) -> np.ndarray:
    rs = native_exp_lfilter_2ch(u_grid, tau_s, dt_s)
    if rs is not None:
        return rs
    dec = math.exp(-dt_s / max(0.25, tau_s))
    n_bins = u_grid.shape[1]
    out = np.empty_like(u_grid, dtype=np.float64)
    for h in (0, 1):
        s = 0.0
        ul = u_grid[h].tolist()
        oh = [0.0] * n_bins
        for t in range(n_bins):
            s = dec * s + ul[t]
            oh[t] = s
        out[h] = oh
    return out


def _asym_slow_fatigue_2ch(
    u_grid: np.ndarray,
    cp_dt: float,
    tau_slow_s: float,
    rec_ratio: float,
    cp_soft_k: float,
    dt_s: float = FATIGUE_GRID_DT_S,
) -> np.ndarray:
    """Exact asymmetric Skiba W'bal fatigue matching Rust eval_acc_internal (< 1e-13)."""
    exc = _softplus_np(u_grid - cp_dt, cp_soft_k)
    rr = max(0.15, min(1.0, float(rec_ratio)))
    if abs(1.0 - rr) <= 1e-6:
        return _exp_lfilter_2ch(exc, tau_slow_s, dt_s)
    act = u_grid / (u_grid + cp_dt + 1e-6)
    tau_eff = np.maximum(0.25, tau_slow_s * (rr + (1.0 - rr) * act))
    decs = np.exp(-dt_s / tau_eff)
    n_bins = u_grid.shape[1]
    out = np.empty_like(exc)
    for h in (0, 1):
        s = 0.0
        dl = decs[h].tolist()
        el = exc[h].tolist()
        oh = out[h]
        for t in range(n_bins):
            s = dl[t] * s + el[t]
            oh[t] = s
    return out


class MotorPrecomputed:
    """
    Theta-independent precomputed kinematics-to-variance base arrays for a chart (v5.0).
    """
    __slots__ = (
        "kin", "params",
        "base_jack_var", "base_col_burst_var", "base_col_sus_var", "base_col_hj_var", "base_col_anc_var",
        "base_hand_var", "base_hand_sus_var", "base_hand_long_var",
        "base_hkb_var", "base_hkb_sus_var", "base_bim_var", "base_row_var", "base_row_sus_var", "base_row_long_var",
        "base_read_var",
        "u_grid", "f_fast_note", "w_lo", "w_hi", "bin_lo", "bin_hi", "hand_idx",
    )

    def __init__(
        self,
        kin: ChartKinematics,
        params: MotorPhysicsParams,
        deltas: Optional[Tuple[np.ndarray, np.ndarray, np.ndarray]] = None,
    ):
        self.kin = kin
        self.params = params
        self.hand_idx = kin.hand_idx
        self.bin_lo = kin.note_bin_lo
        self.bin_hi = kin.note_bin_hi
        self.w_hi = kin.note_bin_w_hi
        self.w_lo = 1.0 - kin.note_bin_w_hi

        if kin.n_notes == 0:
            z = np.zeros(0, dtype=np.float64)
            for s in (
                "base_jack_var", "base_col_burst_var", "base_col_sus_var", "base_col_hj_var", "base_col_anc_var",
                "base_hand_var", "base_hand_sus_var", "base_hand_long_var",
                "base_hkb_var", "base_hkb_sus_var", "base_bim_var", "base_row_var", "base_row_sus_var",
                "base_row_long_var", "base_read_var", "f_fast_note",
            ):
                setattr(self, s, z)
            self.u_grid = np.zeros((2, 1), dtype=np.float64)
            return

        if deltas is not None:
            d_jack_mult = np.exp(2.0 * deltas[0])
            d_stream_mult = np.exp(2.0 * deltas[1])
            d_read_mult = np.exp(2.0 * deltas[2])
        else:
            d_jack_mult = 1.0
            d_stream_mult = 1.0
            d_read_mult = 1.0

        # Decoupled periodic roll facilitation (v5.0): strong cognitive ease, bounded coordination ease ONLY!
        # NEVER cuts raw physical finger/hand/stream speed ceilings at high BPM!
        roll_read_fac = 1.0 / (1.0 + params.c_roll_read * kin.periodic_roll_run)
        roll_mot_fac = 1.0 / (1.0 + params.c_roll_motor * kin.periodic_roll_run)

        # 1. Single-Finger Refractory Ceiling + True Same-Hand Jack + Dedicated Anchor-Jack Wrist Load
        dt_j_eff = kin.dt_same_prev * (1.0 + params.beta_borrow * kin.gap_borrow_ratio)
        f_jack_raw = np.where(kin.dt_same_prev >= 9.5, 0.0, 1.0 / (dt_j_eff + 0.012))
        f_jack = _vibro_sat_np(f_jack_raw, params.f_vibro_cap)
        r_cb = _vibro_sat_np(kin.r_col_burst, params.f_vibro_cap)
        r_cs = _vibro_sat_np(kin.r_col_sus, params.f_vibro_cap)
        r_cjb = _vibro_sat_np(kin.r_col_jack_burst, params.f_vibro_cap)
        r_anc = _vibro_sat_np(kin.r_col_anchor_sus, params.f_vibro_cap)

        m_cj = (
            1.0
            + params.c_jack_hchord * kin.hand_chord_now
            + params.c_jack_csize * (kin.chord_size - 1.0)
            + params.c_jack_c2c * kin.chord_to_chord
            + params.c_jack_split * kin.split_jack
            + params.c_jack_multi * kin.row_jack_extra
            + params.c_jack_true * kin.is_hand_jack
        )
        self.base_jack_var = params.w_jack * m_cj * ((f_jack / params.f_jack_0) ** params.p_jack) * d_jack_mult
        self.base_col_burst_var = params.w_col_burst * m_cj * ((r_cb / params.f_jack_0) ** params.p_col_burst) * d_jack_mult
        self.base_col_sus_var = params.w_col_sus * m_cj * ((r_cs / params.f_jack_0) ** params.p_col_sus) * d_jack_mult
        self.base_col_hj_var = params.w_hj * m_cj * ((r_cjb / params.f_hj_0) ** params.p_hj) * d_jack_mult
        m_anc = 1.0 + params.c_anc_chord * (kin.chord_size - 1.0) + params.c_jack_hchord * kin.hand_chord_now
        self.base_col_anc_var = params.w_anc * m_anc * ((r_anc / params.f_anc_0) ** params.p_anc) * d_jack_mult

        # Wrist / sustained same-hand cadence (NO roll discount on physical finger speed ceilings!)
        f_hand = np.where(kin.dt_hand_prev >= 9.5, 0.0, 1.0 / (kin.dt_hand_prev + 0.010))
        m_hd = (
            1.0
            + params.c_hand_chord * kin.hand_chord_now
            + 0.5 * params.c_jack_c2c * kin.chord_to_chord
            + 0.5 * params.c_jack_split * kin.split_jack
        )
        self.base_hand_var = params.w_hand * m_hd * ((f_hand / params.f_hand_0) ** params.p_hand) * d_jack_mult
        self.base_hand_sus_var = params.w_hand_sus * m_hd * ((kin.r_hand_sus / params.f_hand_0) ** params.p_hand_sus) * d_stream_mult
        self.base_hand_long_var = params.w_hand_long * m_hd * ((kin.r_hand_long / params.f_hand_0) ** params.p_hand_long) * d_stream_mult

        # 2. Finger Enslaving + HKB anti-phase dynamics + Dedicated Intra-Hand Alternation Speed Wall (v5.0!)
        f_alt = np.where(kin.dt_alt_eff >= 9.5, 0.0, 1.0 / (kin.dt_alt_eff + 0.010))
        m_hkb = (
            1.0
            + params.c_hkb_switch * kin.phase_switch
            + params.c_hkb_chord * kin.hand_chord_now
            + params.c_hkb_csize3 * np.maximum(0.0, kin.chord_size - 2.0)
            + params.c_hand_run * kin.hand_stay_run
        )
        self.base_hkb_var = params.w_hkb * m_hkb * ((f_alt / params.f_hkb_0) ** params.p_hkb) * d_stream_mult
        m_hkb_s = 1.0 + 0.5 * params.c_hkb_switch * kin.phase_switch + params.c_hand_run * kin.hand_stay_run
        self.base_hkb_sus_var = params.w_hkb_sus * m_hkb_s * ((kin.r_hand_alt_burst / params.f_hkb_sus_0) ** params.p_hkb_sus) * d_stream_mult

        # 3. Bimanual & global stream cadence (bounded coordination ease on instant bim/row; NO discount on sustained flux!)
        f_opp = np.where(kin.dt_opp_prev >= 9.5, 0.0, 1.0 / (kin.dt_opp_prev + 0.008))
        f_row = np.where(kin.dt_row_prev >= 9.5, 0.0, 1.0 / (kin.dt_row_prev + 0.008))
        self.base_bim_var = params.w_bim * roll_mot_fac * ((f_opp / params.f_bim_0) ** params.p_bim) * d_stream_mult
        m_row_inst = (1.0 + params.c_row_csize * (kin.chord_size - 1.0)) * roll_mot_fac
        m_row_sus = 1.0 + params.c_row_csize * (kin.chord_size - 1.0)
        self.base_row_var = params.w_row * m_row_inst * ((f_row / params.f_row_0) ** params.p_row) * d_stream_mult
        self.base_row_sus_var = params.w_row_sus * m_row_sus * ((kin.r_row_sus / params.f_row_0) ** params.p_row_sus) * d_stream_mult
        self.base_row_long_var = params.w_row_long * m_row_sus * ((kin.r_row_long / params.f_row_0) ** params.p_row_long) * d_stream_mult

        # 4. Entropy-gated Wing-Kristofferson cognitive reading load (strong periodic roll ease!)
        read_coeff = (
            params.c_read_base
            + params.c_ent * kin.read_entropy
            + params.c_irreg * kin.rhythm_irreg
            + params.c_asym * kin.hand_asym
        ) * roll_read_fac * d_read_mult
        self.base_read_var = params.w_read * read_coeff * ((kin.r_row_sus / params.f_read_0) ** params.p_read)

        # 5. Per-hand motor-unit impulse splatted cleanly onto 0.25s continuous-time grid
        note_imp = (
            1.0
            + params.eta_jack * (np.maximum(f_jack, r_cb) / params.f_jack_0)
            + params.eta_alt * (np.maximum(f_alt, np.maximum(kin.r_hand_long, kin.r_hand_alt_burst)) / params.f_hkb_0)
            + params.eta_chord * (kin.hand_chord_now + 0.5 * (kin.chord_size - 1.0))
            + params.eta_anc * (r_anc / params.f_anc_0)
        )
        u_grid = np.zeros((2, kin.n_bins), dtype=np.float64)
        mask_L = kin.hand_idx == 0
        mask_R = ~mask_L
        if np.any(mask_L):
            imp_L = note_imp[mask_L]
            u_grid[0] = (
                np.bincount(self.bin_lo[mask_L], weights=imp_L * self.w_lo[mask_L], minlength=kin.n_bins)
                + np.bincount(self.bin_hi[mask_L], weights=imp_L * self.w_hi[mask_L], minlength=kin.n_bins)
            )
        if np.any(mask_R):
            imp_R = note_imp[mask_R]
            u_grid[1] = (
                np.bincount(self.bin_lo[mask_R], weights=imp_R * self.w_lo[mask_R], minlength=kin.n_bins)
                + np.bincount(self.bin_hi[mask_R], weights=imp_R * self.w_hi[mask_R], minlength=kin.n_bins)
            )
        self.u_grid = u_grid

        f_fast_grid = _exp_lfilter_2ch(u_grid, params.tau_fast_s, FATIGUE_GRID_DT_S)
        self.f_fast_note = (
            f_fast_grid[kin.hand_idx, self.bin_lo] * self.w_lo
            + f_fast_grid[kin.hand_idx, self.bin_hi] * self.w_hi
        )

    def eval_accuracy_and_breakdown(
        self,
        theta: float,
        od: Optional[float] = None,
        use_choke_agg: bool = True,
        return_breakdown: bool = False,
    ) -> Tuple[float, Optional[Dict[str, float]]]:
        """Compute E[Acc_V1(M | theta, od)] and optional 4-axis physiological breakdown."""
        if self.kin.n_notes == 0:
            return 1.0, ({} if return_breakdown else None)

        od_use = self.kin.od if od is None else float(od)
        w300, w200, w100, w50 = osu_mania_v1_windows_ms(od_use)
        rs_eval = native_eval_acc_and_breakdown(
            self, float(theta), w300, w200, w100, w50, bool(use_choke_agg), bool(return_breakdown)
        )
        if rs_eval is not None:
            eff_acc, brk_arr = rs_eval
            if not return_breakdown:
                return eff_acc, None
            return eff_acc, {
                "reading_clock_pct": float(brk_arr[0]),
                "jack_wrist_pct": float(brk_arr[1]),
                "hkb_stream_pct": float(brk_arr[2]),
                "stamina_wbal_pct": float(brk_arr[3]),
                "peak_fast_fatigue": float(brk_arr[4]),
                "peak_slow_wbal_debt": float(brk_arr[5]),
                "mean_sigma_ms": float(brk_arr[6]),
                "p95_sigma_ms": float(brk_arr[7]),
            }

        p = self.params
        s_jack = math.exp(p.beta_jack * theta)
        s_alt = math.exp(p.beta_alt * theta)
        s_clock = math.exp(p.beta_clock * theta)
        s_fat = math.exp(p.beta_fat * theta)
        cp_theta = p.cp_0 * math.exp(p.beta_cp * theta)

        f_slow_grid = _asym_slow_fatigue_2ch(
            self.u_grid, cp_theta * FATIGUE_GRID_DT_S, p.tau_slow_s, p.rec_ratio, p.cp_soft_k, FATIGUE_GRID_DT_S
        )
        f_slow_note = (
            f_slow_grid[self.hand_idx, self.bin_lo] * self.w_lo
            + f_slow_grid[self.hand_idx, self.bin_hi] * self.w_hi
        )

        exc_aero = _softplus_np(self.u_grid - (p.cp_aero_frac * cp_theta) * FATIGUE_GRID_DT_S, p.cp_soft_k)
        f_aero_grid = _exp_lfilter_2ch(exc_aero, p.tau_aero_s, FATIGUE_GRID_DT_S)
        f_aero_note = (
            f_aero_grid[self.hand_idx, self.bin_lo] * self.w_lo
            + f_aero_grid[self.hand_idx, self.bin_hi] * self.w_hi
        )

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
            self.base_hkb_var * (s_alt ** (-p.p_hkb))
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

        od_use = self.kin.od if od is None else float(od)
        w300, w200, w100, w50 = osu_mania_v1_windows_ms(od_use)
        inv_s = 1.0 / (_SQRT2 * sigma)
        acc_i = (
            2.0 * _exact_erf_np(w300 * inv_s)
            + 2.0 * _exact_erf_np(w200 * inv_s)
            + _exact_erf_np(w100 * inv_s)
            + _exact_erf_np(w50 * inv_s)
        ) / 6.0

        loss_i = np.maximum(0.0, 1.0 - acc_i)
        mean_loss = float(loss_i.mean())
        if use_choke_agg and (p.alpha_choke > 1e-6 or p.alpha_choke_med > 1e-6 or p.alpha_choke_peak > 1e-6):
            row_loss = np.zeros(self.kin.n_rows, dtype=np.float64)
            np.add.at(row_loss, self.kin.row_idx, loss_i)
            row_loss /= np.maximum(1.0, self.kin.row_counts)
            w = self.kin.row_counts
            w_sum = float(np.sum(w))
            sm_s = _lfilter_1st_order_1d(1.0 - CHOKE_ROW_ALPHA, CHOKE_ROW_ALPHA, row_loss)
            sm_m = _lfilter_1st_order_1d(1.0 - CHOKE_ROW_ALPHA_MED, CHOKE_ROW_ALPHA_MED, row_loss)
            lq_short = float((np.sum(w * ((sm_s + 1e-12) ** p.q_choke)) / w_sum) ** (1.0 / p.q_choke))
            lq_med = float((np.sum(w * ((sm_m + 1e-12) ** p.q_choke)) / w_sum) ** (1.0 / p.q_choke))
            lq_peak = float((np.sum(w * ((sm_m + 1e-12) ** p.q_choke_peak)) / w_sum) ** (1.0 / p.q_choke_peak))
            a_tot = p.alpha_choke + p.alpha_choke_med + p.alpha_choke_peak
            if a_tot > 0.92:
                sc = 0.92 / a_tot
                a_s, a_m, a_p = p.alpha_choke * sc, p.alpha_choke_med * sc, p.alpha_choke_peak * sc
            else:
                a_s, a_m, a_p = p.alpha_choke, p.alpha_choke_med, p.alpha_choke_peak
            w_m = 1.0 - a_s - a_m - a_p
            raw_eff_loss = w_m * mean_loss + a_s * lq_short + a_m * lq_med + a_p * lq_peak
            sprint_scale = float(self.kin.n_notes) / float(self.kin.n_notes + max(0.0, p.n_sprint_ref))
            eff_acc = 1.0 - sprint_scale * raw_eff_loss
        else:
            eff_acc = 1.0 - mean_loss

        if not return_breakdown:
            return eff_acc, None

        loss_w = np.maximum(1e-6, loss_i)
        v_fat_extra = v_motor_raw * (fat_sq - 1.0)
        tot_v = np.maximum(v_total - v_floor, 1e-6)
        share_clock = float(np.sum(loss_w * (v_read / tot_v)) / np.sum(loss_w))
        share_jack = float(np.sum(loss_w * ((v_jack + v_hand_j) / tot_v)) / np.sum(loss_w))
        share_hkb = float(np.sum(loss_w * ((v_hkb + v_bim + v_hand_s) / tot_v)) / np.sum(loss_w))
        share_fat = float(np.sum(loss_w * (v_fat_extra / tot_v)) / np.sum(loss_w))
        breakdown = {
            "reading_clock_pct": round(100.0 * share_clock, 1),
            "jack_wrist_pct": round(100.0 * share_jack, 1),
            "hkb_stream_pct": round(100.0 * share_hkb, 1),
            "stamina_wbal_pct": round(100.0 * share_fat, 1),
            "peak_fast_fatigue": float(self.f_fast_note.max()),
            "peak_slow_wbal_debt": float(f_slow_note.max()),
            "mean_sigma_ms": float(sigma.mean()),
            "p95_sigma_ms": float(np.quantile(sigma, 0.95)),
        }
        return eff_acc, breakdown


def solve_theta_star(
    pre: MotorPrecomputed,
    target_acc: float = 0.96,
    od: float = 8.0,
    use_choke_agg: bool = True,
    tol: float = 1e-4,
) -> float:
    """Solve the unique monotone root E_eff[Acc_V1(M | theta*, od)] = target_acc."""
    if pre.kin.n_notes == 0:
        return -10.0

    w300, w200, w100, w50 = osu_mania_v1_windows_ms(pre.kin.od if od is None else float(od))
    rs_root = native_solve_theta_star(pre, w300, w200, w100, w50, target_acc, use_choke_agg, tol)
    if rs_root is not None:
        return rs_root

    probes = (-2.0, 0.5, 3.0)
    vals = [pre.eval_accuracy_and_breakdown(x, od=od, use_choke_agg=use_choke_agg)[0] - target_acc for x in probes]
    if vals[0] >= 0.0:
        hi, f_hi = probes[0], vals[0]
        lo = hi - 3.0
        f_lo = pre.eval_accuracy_and_breakdown(lo, od=od, use_choke_agg=use_choke_agg)[0] - target_acc
        while f_lo > 0.0 and lo > -30.0:
            hi, f_hi = lo, f_lo
            lo -= 4.0
            f_lo = pre.eval_accuracy_and_breakdown(lo, od=od, use_choke_agg=use_choke_agg)[0] - target_acc
    elif vals[1] >= 0.0:
        lo, f_lo = probes[0], vals[0]
        hi, f_hi = probes[1], vals[1]
    elif vals[2] >= 0.0:
        lo, f_lo = probes[1], vals[1]
        hi, f_hi = probes[2], vals[2]
    else:
        lo, f_lo = probes[2], vals[2]
        hi = lo + 3.0
        f_hi = pre.eval_accuracy_and_breakdown(hi, od=od, use_choke_agg=use_choke_agg)[0] - target_acc
        while f_hi < 0.0 and hi < 35.0:
            lo, f_lo = hi, f_hi
            hi += 4.0
            f_hi = pre.eval_accuracy_and_breakdown(hi, od=od, use_choke_agg=use_choke_agg)[0] - target_acc

    for it in range(18):
        if (hi - lo) < tol:
            break
        if abs(f_hi - f_lo) > 1e-12 and it % 3 != 2:
            mid = lo - f_lo * (hi - lo) / (f_hi - f_lo)
            margin = 0.12 * (hi - lo)
            if mid < lo + margin or mid > hi - margin:
                mid = 0.5 * (lo + hi)
        else:
            mid = 0.5 * (lo + hi)
        f_mid = pre.eval_accuracy_and_breakdown(mid, od=od, use_choke_agg=use_choke_agg)[0] - target_acc
        if abs(f_mid) < 1e-5:
            return float(mid)
        if f_mid < 0.0:
            lo, f_lo = mid, f_mid
        else:
            hi, f_hi = mid, f_mid
    return float(0.5 * (lo + hi))


def solve_theta_star_batch(
    pre: MotorPrecomputed,
    specs: list[Tuple[float, float, bool, float]],
) -> list[float]:
    """
    Solve multiple independent roots (target_acc, od, use_choke_agg, tol) on the same
    MotorPrecomputed in parallel via native Rust (falls back cleanly to solve_theta_star).
    """
    if pre.kin.n_notes == 0:
        return [-10.0] * len(specs)
    native_specs = []
    for target_acc, od, use_choke, tol in specs:
        w300, w200, w100, w50 = osu_mania_v1_windows_ms(pre.kin.od if od is None else float(od))
        native_specs.append((w300, w200, w100, w50, float(target_acc), bool(use_choke), float(tol)))
    rs = native_solve_theta_batch(pre, native_specs)
    if rs is not None:
        return [float(v) for v in rs]
    return [
        solve_theta_star(pre, target_acc=t, od=o, use_choke_agg=uc, tol=tl)
        for (t, o, uc, tl) in specs
    ]
