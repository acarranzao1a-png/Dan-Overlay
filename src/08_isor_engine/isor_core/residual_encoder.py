"""
residual_encoder.py -- D4-Equivariant Per-Column Anatomical Graph-TCN (ISOR Rewrite).

Operates directly on the full 4-column sequence tensor X in R^(4 x 24 x R) (all 4 fingers x
24 strictly dimensionless/rate-invariant channels x R rows) using exact D4-equivariant
anatomical message passing at every dilated temporal layer (dilations 1, 2, 4, 8, 16):

    For each finger c in {0, 1, 2, 3}:
      - self    = H[c]
      - partner = H[c ^ 1]               (enslaved partner finger on the SAME hand)
      - opp_sum = H[opp_0] + H[opp_1]    (opposite-hand total activation)
      - opp_abs = |H[opp_0] - H[opp_1]|  (opposite-hand single-vs-chord asymmetry)

Outputs:
  1. Per-column x per-row Monotonic Speed-Gated modulations:
       delta_k(c, r) = a_k(c, r) + b_k+(c, r) * s_k(c, r)
     where a_k is rate-invariant, b_k+ >= 0 is rate-invariant, and s_k is strictly
     increasing in rate r & break-removal -> zero rate inversions by theorem.
  2. Exact D4-invariant chart-level macro residual:
       delta_macro = a_macro + b_macro+ * s_chart

Supports single model or multi-seed ensemble (`D4ColumnTCNEnsembleNumPy`) in pure NumPy.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np

from .chart_parser import Chart4K, POP4
from .motor_physics import ChartKinematics
from .native_bridge import native_col_streaks, native_tcn_forward

N_COL_CHANNELS = 24
N_RESIDUAL_HEADS = 3  # per-column x per-row: (delta_jack, delta_stream, delta_read)

_PARTNER_IDX = np.array([1, 0, 3, 2], dtype=np.int64)
_OPP0_IDX = np.array([2, 2, 0, 0], dtype=np.int64)
_OPP1_IDX = np.array([3, 3, 1, 1], dtype=np.int64)


def extract_column_sequence_features(chart: Chart4K, kin: ChartKinematics) -> np.ndarray:
    """
    Extract (4, 24, R) float32 tensor of strictly D4-equivariant AND strictly rate-invariant
    (dimensionless) per-column & per-row kinematic sequence features.
    """
    R = chart.n_rows
    if R == 0:
        return np.zeros((4, N_COL_CHANNELS, 0), dtype=np.float32)

    masks = chart.row_masks
    row_dt = kin.row_dt_s.copy()
    if R > 1:
        row_dt[0] = row_dt[1]
        med_dt = float(np.median(row_dt[1:]))
    else:
        row_dt[0] = 0.1
        med_dt = 0.1
    med_dt = max(med_dt, 1e-4)

    next_dt = np.empty(R, dtype=np.float64)
    if R > 1:
        next_dt[:-1] = row_dt[1:]
        next_dt[-1] = row_dt[-1]
    else:
        next_dt[0] = row_dt[0]

    rel_row_prev = np.clip(np.log((med_dt + 1e-5) / (row_dt + 1e-5)), -3.0, 3.0) / 3.0
    rel_row_next = np.clip(np.log((med_dt + 1e-5) / (next_dt + 1e-5)), -3.0, 3.0) / 3.0

    rhythm_irreg = np.zeros(R, dtype=np.float64)
    if R > 2:
        rhythm_irreg[2:] = np.minimum(
            np.abs(np.log((row_dt[2:] + 1e-5) / (row_dt[1:-1] + 1e-5))),
            2.0,
        ) / 2.0

    prev_m = np.zeros(R, dtype=np.int32)
    prev2_m = np.zeros(R, dtype=np.int32)
    if R > 1:
        prev_m[1:] = masks[:-1]
    if R > 2:
        prev2_m[2:] = masks[:-2]

    bits = np.array([1, 2, 4, 8], dtype=np.int32)[:, None]  # (4, 1)
    is_hit = ((masks[None, :] & bits) != 0).astype(np.float32)
    is_hit_prev = ((prev_m[None, :] & bits) != 0).astype(np.float32)
    is_hit_prev2 = ((prev2_m[None, :] & bits) != 0).astype(np.float32)

    hm_L = masks & 3
    hm_R = (masks >> 2) & 3
    ch_L = (hm_L == 3).astype(np.float32)
    ch_R = (hm_R == 3).astype(np.float32)
    hand_chord = np.stack([ch_L, ch_L, ch_R, ch_R], axis=0)

    nst = native_col_streaks(masks)
    if nst is not None:
        col_jack_streak, col_trill_streak = nst
    else:
        col_jack_streak = np.zeros((4, R), dtype=np.float32)
        hand_trill = np.zeros((2, R), dtype=np.float32)
        cs = [0, 0, 0, 0]
        ht = [0, 0]
        m_list = masks.tolist()
        pm_list = prev_m.tolist()
        for r in range(R):
            m = m_list[r]
            pm = pm_list[r]
            for c in range(4):
                b = 1 << c
                if (m & b) and (pm & b):
                    v = min(6, cs[c] + 1)
                    cs[c] = v
                    col_jack_streak[c, r] = v * (1.0 / 6.0)
                else:
                    cs[c] = 0
            for h in (0, 1):
                hm = (m >> (2 * h)) & 3
                phm = (pm >> (2 * h)) & 3
                if (hm == 1 and phm == 2) or (hm == 2 and phm == 1):
                    v = min(6, ht[h] + 1)
                    ht[h] = v
                    hand_trill[h, r] = v * (1.0 / 6.0)
                else:
                    ht[h] = 0
        col_trill_streak = np.stack([hand_trill[0], hand_trill[0], hand_trill[1], hand_trill[1]], axis=0)

    col_split_jack = np.zeros((4, R), dtype=np.float32)
    col_hand_stay = np.zeros((4, R), dtype=np.float32)
    col_rel_prev = np.zeros((4, R), dtype=np.float32)
    col_rel_alt = np.zeros((4, R), dtype=np.float32)
    col_borrow = np.zeros((4, R), dtype=np.float32)
    col_is_hj = np.zeros((4, R), dtype=np.float32)
    col_is_partner_ret = np.zeros((4, R), dtype=np.float32)
    col_rel_hj = np.zeros((4, R), dtype=np.float32)
    col_is_anchor = np.zeros((4, R), dtype=np.float32)
    col_sus4_ratio = np.zeros((4, R), dtype=np.float32)
    row_clean_roll = np.zeros(R, dtype=np.float32)
    row_periodic_roll = np.zeros(R, dtype=np.float32)

    if kin.n_notes > 0:
        ci = kin.col_idx
        ri = kin.row_idx
        j_rat = np.where(kin.dt_same_prev >= 9.5, 0.0, np.clip(med_dt / (kin.dt_same_prev + 1e-4), 0.0, 4.0) / 4.0)
        hj_rat = np.where(kin.dt_hand_jack >= 9.5, 0.0, np.clip(med_dt / (kin.dt_hand_jack + 1e-4), 0.0, 4.0) / 4.0)
        a_rat = np.where(kin.dt_alt_eff >= 9.5, 0.0, np.clip(med_dt / (kin.dt_alt_eff + 1e-4), 0.0, 4.0) / 4.0)
        col_split_jack[ci, ri] = kin.split_jack.astype(np.float32)
        col_hand_stay[ci, ri] = kin.hand_stay_run.astype(np.float32)
        col_rel_prev[ci, ri] = j_rat.astype(np.float32)
        col_rel_alt[ci, ri] = a_rat.astype(np.float32)
        col_borrow[ci, ri] = (np.clip(kin.gap_borrow_ratio, 0.0, 2.5) / 2.5).astype(np.float32)
        col_is_hj[ci, ri] = kin.is_hand_jack.astype(np.float32)
        col_is_partner_ret[ci, ri] = (1.0 - kin.is_hand_jack).astype(np.float32)
        col_rel_hj[ci, ri] = hj_rat.astype(np.float32)
        col_is_anchor[ci, ri] = kin.is_anchor.astype(np.float32)
        row_clean_roll[ri] = kin.clean_roll_run.astype(np.float32)
        row_periodic_roll[ri] = kin.periodic_roll_run.astype(np.float32)

    # Strictly rate-invariant multi-scale continuous-time speed ratios (exact 1/r cancellation)
    rt_s = kin.row_times_s
    dt_floor = 1e-4 * med_dt
    for c_i in range(4):
        c_rows = np.where((masks & (1 << c_i)) != 0)[0]
        if len(c_rows) > 3:
            sp3 = np.maximum(rt_s[c_rows[3:]] - rt_s[c_rows[:-3]], dt_floor)
            col_sus4_ratio[c_i, c_rows[3:]] = (np.clip(np.log((3.0 * med_dt) / sp3), -3.0, 3.0) / 3.0).astype(np.float32)
    row_span8 = np.zeros(R, dtype=np.float32)
    if R > 8:
        sp8 = np.maximum(rt_s[8:] - rt_s[:-8], dt_floor)
        row_span8[8:] = (np.clip(np.log((8.0 * med_dt) / sp8), -3.0, 3.0) / 3.0).astype(np.float32)
    row_span32 = np.zeros(R, dtype=np.float32)
    if R > 32:
        sp32 = np.maximum(rt_s[32:] - rt_s[:-32], dt_floor)
        row_span32[32:] = (np.clip(np.log((32.0 * med_dt) / sp32), -3.0, 3.0) / 3.0).astype(np.float32)

    chord_size_norm = ((POP4[masks].astype(np.float32) - 1.0) / 3.0)

    feats = np.empty((4, N_COL_CHANNELS, R), dtype=np.float32)
    feats[:, 0, :] = is_hit
    feats[:, 1, :] = is_hit_prev
    feats[:, 2, :] = is_hit_prev2
    feats[:, 3, :] = col_jack_streak
    feats[:, 4, :] = col_split_jack
    feats[:, 5, :] = col_trill_streak
    feats[:, 6, :] = col_hand_stay
    feats[:, 7, :] = hand_chord
    feats[:, 8, :] = col_rel_prev
    feats[:, 9, :] = col_rel_alt
    feats[:, 10, :] = col_borrow
    feats[:, 11, :] = rel_row_prev.astype(np.float32)[None, :]
    feats[:, 12, :] = rel_row_next.astype(np.float32)[None, :]
    feats[:, 13, :] = rhythm_irreg.astype(np.float32)[None, :]
    feats[:, 14, :] = chord_size_norm[None, :]
    feats[:, 15, :] = row_clean_roll[None, :]
    feats[:, 16, :] = col_is_hj
    feats[:, 17, :] = col_is_partner_ret
    feats[:, 18, :] = row_periodic_roll[None, :]
    feats[:, 19, :] = col_rel_hj
    feats[:, 20, :] = col_is_anchor
    feats[:, 21, :] = col_sus4_ratio
    feats[:, 22, :] = row_span8[None, :]
    feats[:, 23, :] = row_span32[None, :]
    return feats


def extract_speed_gates(chart: Chart4K, kin: ChartKinematics, v5_gates: bool = True) -> Tuple[np.ndarray, float, float]:
    """
    Extract strictly rate-increasing, strictly D4-equivariant physical speed gates:
      - col_speed_gates: (4, 3, R) float32 in [0, 1), strictly increasing in rate r & break-removal
      - s_chart_global : float in [0, 1), strictly increasing in rate r & break-removal
      - log_n_norm     : float tanh(log(max(n_notes, 10) / 2500.0)), constant in rate & D4-invariant
    """
    R = chart.n_rows
    gates = np.zeros((4, N_RESIDUAL_HEADS, R), dtype=np.float32)
    if R == 0 or kin.n_notes == 0:
        return gates, 0.0, 0.0
    ci = kin.col_idx
    ri = kin.row_idx
    if v5_gates:
        gates[ci, 0, ri] = np.tanh(np.log1p(np.maximum(kin.r_col_jack_burst, kin.r_col_anchor_sus) / 5.0)).astype(np.float32)
        gates[ci, 1, ri] = np.tanh(np.log1p(np.maximum(kin.r_hand_long, kin.r_hand_alt_burst) / 8.0)).astype(np.float32)
    else:
        gates[ci, 0, ri] = np.tanh(np.log1p(kin.r_col_jack_burst / 5.0)).astype(np.float32)
        gates[ci, 1, ri] = np.tanh(np.log1p(kin.r_hand_long / 8.0)).astype(np.float32)
    gates[ci, 2, ri] = np.tanh(np.log1p(kin.r_row_sus / 10.0)).astype(np.float32)
    s_chart = float(np.tanh(np.mean(np.log1p(kin.r_row_long / 10.0))))
    log_n = float(math.tanh(math.log(max(10.0, float(kin.n_notes)) / 2500.0)))
    return gates, s_chart, log_n


def _d4_anatomical_mix_c4r(h: np.ndarray) -> np.ndarray:
    """Zero-transpose D4-equivariant anatomical mixing in contiguous (C, 4, R) layout."""
    C, _, R = h.shape
    mix = np.empty((4 * C, 4, R), dtype=np.float32)
    mix[0:C] = h
    mix[C : 2 * C] = h[:, _PARTNER_IDX, :]
    ho0 = h[:, _OPP0_IDX, :]
    ho1 = h[:, _OPP1_IDX, :]
    np.add(ho0, ho1, out=mix[2 * C : 3 * C])
    np.subtract(ho0, ho1, out=mix[3 * C : 4 * C])
    np.abs(mix[3 * C : 4 * C], out=mix[3 * C : 4 * C])
    return mix


def _conv1d_d4_c4r(
    mix: np.ndarray,
    w_stack: np.ndarray,
    bias: np.ndarray,
    dilation: int,
) -> np.ndarray:
    """Zero-copy single fused OpenBLAS SGEMM in contiguous (C, 4, R) layout."""
    c_out = len(bias)
    m_in, _, R = mix.shape
    if R == 0:
        return np.zeros((c_out, 4, 0), dtype=np.float32)
    y = (w_stack @ mix.reshape(m_in, 4 * R)).reshape(3, c_out, 4, R)
    out = y[1] + bias[:, None, None]
    if R > dilation:
        out[:, :, dilation:] += y[0, :, :, : R - dilation]
        out[:, :, : R - dilation] += y[2, :, :, dilation:]
    return out


class D4ColumnTCNNumPy:
    """Pure-NumPy runtime for ISOR Rewrite's D4-Equivariant Per-Column Anatomical Graph-TCN."""

    def __init__(self, weights_dict: Dict):
        self.arch = str(weights_dict.get("arch", "d4_col_tcn_monospeed"))
        self.eps_max = float(weights_dict.get("eps_max", 0.70))
        self.eps_speed = float(weights_dict.get("eps_speed", 0.55))
        self.eps_macro = float(weights_dict.get("eps_macro", 0.45))
        self.layers: List[Dict] = []
        rs_w_parts: List[np.ndarray] = []
        rs_b_parts: List[np.ndarray] = []
        rs_c_in: List[int] = []
        rs_c_out: List[int] = []
        rs_dil: List[int] = []
        rs_res: List[int] = []
        rs_w_off: List[int] = []
        rs_b_off: List[int] = []
        w_cursor = 0
        b_cursor = 0
        for ld in weights_dict["layers"]:
            w = np.asarray(ld["w"], dtype=np.float32)  # (c_out, m_in, 3)
            b = np.ascontiguousarray(np.asarray(ld["b"], dtype=np.float32))
            w_stack = np.ascontiguousarray(np.concatenate([w[:, :, 0], w[:, :, 1], w[:, :, 2]], axis=0))
            self.layers.append({
                "w_stack": w_stack,
                "b": b,
                "dilation": int(ld["dilation"]),
                "residual": bool(ld.get("residual", False)),
            })
            # Pre-transpose (c_out, m_in, 3) -> (3, m_in, c_out) for native Rust AVX2+FMA kernel
            w_kmc = np.ascontiguousarray(w.transpose(2, 1, 0), dtype=np.float32).ravel()
            rs_w_off.append(w_cursor)
            rs_b_off.append(b_cursor)
            rs_w_parts.append(w_kmc)
            rs_b_parts.append(b)
            rs_c_in.append(int(w.shape[1] // 4))
            rs_c_out.append(int(w.shape[0]))
            rs_dil.append(int(ld["dilation"]))
            rs_res.append(1 if ld.get("residual", False) else 0)
            w_cursor += len(w_kmc)
            b_cursor += len(b)
        self.c_in = self.layers[0]["w_stack"].shape[1] // 4
        self.ctx_w = np.ascontiguousarray(np.asarray(weights_dict["ctx_w"], dtype=np.float32))
        self.ctx_b = np.ascontiguousarray(np.asarray(weights_dict["ctx_b"], dtype=np.float32))
        hw = np.asarray(weights_dict["head_w"], dtype=np.float32)
        self.head_w = np.ascontiguousarray(hw[:, :, 0] if hw.ndim == 3 else hw)
        self.head_b = np.ascontiguousarray(np.asarray(weights_dict["head_b"], dtype=np.float32))
        hsw = weights_dict.get("head_speed_w")
        self.head_speed_w = np.ascontiguousarray(np.asarray(hsw, dtype=np.float32)[:, :, 0]) if hsw is not None else None
        self.head_speed_b = (
            np.ascontiguousarray(np.asarray(weights_dict["head_speed_b"], dtype=np.float32))
            if "head_speed_b" in weights_dict
            else None
        )
        self.macro_w1 = np.ascontiguousarray(np.asarray(weights_dict["macro_w1"], dtype=np.float32))
        self.macro_b1 = np.ascontiguousarray(np.asarray(weights_dict["macro_b1"], dtype=np.float32))
        self.macro_w2 = np.ascontiguousarray(np.asarray(weights_dict["macro_w2"], dtype=np.float32))
        self.macro_b2 = np.ascontiguousarray(np.asarray(weights_dict["macro_b2"], dtype=np.float32))

        # Native Rust flat buffers (contiguous float32/int32)
        self._rs_w_flat = np.ascontiguousarray(np.concatenate(rs_w_parts), dtype=np.float32) if rs_w_parts else None
        self._rs_b_flat = np.ascontiguousarray(np.concatenate(rs_b_parts), dtype=np.float32) if rs_b_parts else None
        self._rs_c_in = np.asarray(rs_c_in, dtype=np.int32)
        self._rs_c_out = np.asarray(rs_c_out, dtype=np.int32)
        self._rs_dil = np.asarray(rs_dil, dtype=np.int32)
        self._rs_res = np.asarray(rs_res, dtype=np.int32)
        self._rs_w_off = np.asarray(rs_w_off, dtype=np.int32)
        self._rs_b_off = np.asarray(rs_b_off, dtype=np.int32)
        self._rs_ctx_w = self.ctx_w
        self._rs_ctx_b = self.ctx_b
        self._rs_hw = self.head_w
        self._rs_hb = self.head_b
        self._rs_hsw = self.head_speed_w
        self._rs_hsb = self.head_speed_b
        self._rs_mw1 = self.macro_w1
        self._rs_mb1 = self.macro_b1
        self._rs_mw2 = self.macro_w2
        self._rs_mb2 = self.macro_b2
        self._rs_macro_hid = int(self.macro_w1.shape[0])
        self._rs_macro_out = int(self.macro_w2.shape[0])

    @staticmethod
    def _silu(z: np.ndarray) -> np.ndarray:
        return z / (1.0 + np.exp(-np.clip(z, -20.0, 20.0)))

    @staticmethod
    def _sigmoid(z: np.ndarray) -> np.ndarray:
        return 1.0 / (1.0 + np.exp(-np.clip(z, -20.0, 20.0)))

    def predict_col_deltas_and_macro(
        self,
        col_feats: np.ndarray,
        speed_gates: Optional[np.ndarray] = None,
        s_chart: float = 0.0,
        log_n_norm: float = 0.0,
    ) -> Tuple[np.ndarray, float]:
        R = col_feats.shape[2]
        if R == 0:
            return np.zeros((4, N_RESIDUAL_HEADS, 0), dtype=np.float64), 0.0

        cf = col_feats[:, : self.c_in, :] if col_feats.shape[1] != self.c_in else col_feats
        rs_res = native_tcn_forward(self, cf, speed_gates, s_chart, log_n_norm)
        if rs_res is not None:
            return rs_res
        h = np.ascontiguousarray(cf.transpose(1, 0, 2), dtype=np.float32)
        n_layers = len(self.layers)
        for idx, layer in enumerate(self.layers):
            h_mix = _d4_anatomical_mix_c4r(h)
            y = _conv1d_d4_c4r(h_mix, layer["w_stack"], layer["b"], layer["dilation"])
            y = self._silu(y)
            h = (h + y) if layer["residual"] else y
            if idx == n_layers - 2:
                mc = h.mean(axis=2).T
                sc = np.sqrt(np.maximum(1e-6, ((h - mc.T[:, :, None]) ** 2).mean(axis=2))).T
                mc_part = mc[_PARTNER_IDX]
                mc_o0, mc_o1 = mc[_OPP0_IDX], mc[_OPP1_IDX]
                sc_part = sc[_PARTNER_IDX]
                sc_o0, sc_o1 = sc[_OPP0_IDX], sc[_OPP1_IDX]
                g_in = np.concatenate(
                    [mc, mc_part, mc_o0 + mc_o1, np.abs(mc_o0 - mc_o1), sc, sc_part, sc_o0 + sc_o1],
                    axis=1,
                )
                ctx_bias = self._silu(g_in @ self.ctx_w.T + self.ctx_b[None, :])
                h = h + ctx_bias.T[:, :, None]

        H_dim = h.shape[0]
        h_flat = h.reshape(H_dim, 4 * R)
        out_a = (self.head_w @ h_flat + self.head_b[:, None]).reshape(N_RESIDUAL_HEADS, 4, R).transpose(1, 0, 2)
        col_deltas = self.eps_max * np.tanh(out_a)
        if self.head_speed_w is not None and speed_gates is not None:
            out_b = (self.head_speed_w @ h_flat + self.head_speed_b[:, None]).reshape(N_RESIDUAL_HEADS, 4, R).transpose(1, 0, 2)
            b_pos = self.eps_speed * self._sigmoid(out_b)
            col_deltas = col_deltas + b_pos * speed_gates
        col_deltas = col_deltas.astype(np.float64)

        hc_mean = h.mean(axis=1)
        hc_max = h.max(axis=1)
        hc_std = np.sqrt(np.maximum(1e-6, ((h - hc_mean[:, None, :]) ** 2).mean(axis=1)))
        h_inv = np.concatenate([hc_mean, hc_max, hc_std], axis=0)

        g_mean = h_inv.mean(axis=1)
        g_std = np.sqrt(np.maximum(1e-6, ((h_inv - g_mean[:, None]) ** 2).mean(axis=1)))
        if R > 1:
            pos = 0.90 * (R - 1)
            lo_i = int(pos)
            hi_i = min(R - 1, lo_i + 1)
            frac = np.float32(pos - lo_i)
            part = np.partition(h_inv, (lo_i, hi_i), axis=1)
            g_p90 = (part[:, lo_i] * (np.float32(1.0) - frac) + part[:, hi_i] * frac).astype(np.float32)
        else:
            g_p90 = h_inv[:, 0].astype(np.float32)

        g_pool = np.concatenate([g_mean, g_p90, g_std, np.array([log_n_norm], dtype=np.float32)], axis=0)
        m_hid = self._silu(self.macro_w1 @ g_pool + self.macro_b1)
        m_out = self.macro_w2 @ m_hid + self.macro_b2
        a_macro = float(self.eps_macro * math.tanh(float(m_out[0])))
        if len(m_out) >= 2:
            b_macro = float(self.eps_macro * (1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, float(m_out[1])))))))
            delta_macro = a_macro + b_macro * float(s_chart)
        else:
            delta_macro = a_macro
        return col_deltas, delta_macro

    def predict_note_deltas_and_macro(
        self,
        chart: Chart4K,
        kin: ChartKinematics,
    ) -> Tuple[Tuple[np.ndarray, np.ndarray, np.ndarray], float]:
        if kin.n_notes == 0:
            z = np.zeros(0, dtype=np.float64)
            return (z, z, z), 0.0
        feats = extract_column_sequence_features(chart, kin)
        sg, s_chart, log_n = extract_speed_gates(chart, kin, v5_gates=("v5" in self.arch))
        cd, dm = self.predict_col_deltas_and_macro(feats, speed_gates=sg, s_chart=s_chart, log_n_norm=log_n)
        ci = kin.col_idx
        ri = kin.row_idx
        return (cd[ci, 0, ri], cd[ci, 1, ri], cd[ci, 2, ri]), dm


class D4ColumnTCNEnsembleNumPy:
    """Multi-seed ensemble averaging per-column deltas & delta_macro (exact D4 & rate monotonic)."""

    def __init__(self, weights_list: List[Dict]):
        self.members = [D4ColumnTCNNumPy(d) for d in weights_list]

    def predict_col_deltas_and_macro(
        self,
        col_feats: np.ndarray,
        speed_gates: Optional[np.ndarray] = None,
        s_chart: float = 0.0,
        log_n_norm: float = 0.0,
    ) -> Tuple[np.ndarray, float]:
        if not self.members:
            return np.zeros((4, N_RESIDUAL_HEADS, col_feats.shape[2]), dtype=np.float64), 0.0
        cds = []
        dms = []
        for m in self.members:
            cd, dm = m.predict_col_deltas_and_macro(col_feats, speed_gates=speed_gates, s_chart=s_chart, log_n_norm=log_n_norm)
            cds.append(cd)
            dms.append(dm)
        return np.mean(cds, axis=0), float(np.mean(dms))

    def predict_note_deltas_and_macro(
        self,
        chart: Chart4K,
        kin: ChartKinematics,
    ) -> Tuple[Tuple[np.ndarray, np.ndarray, np.ndarray], float]:
        if kin.n_notes == 0 or not self.members:
            z = np.zeros(0, dtype=np.float64)
            return (z, z, z), 0.0
        feats = extract_column_sequence_features(chart, kin)
        v5_g = "v5" in self.members[0].arch
        sg, s_chart, log_n = extract_speed_gates(chart, kin, v5_gates=v5_g)
        cd, dm = self.predict_col_deltas_and_macro(feats, speed_gates=sg, s_chart=s_chart, log_n_norm=log_n)
        ci = kin.col_idx
        ri = kin.row_idx
        return (cd[ci, 0, ri], cd[ci, 1, ri], cd[ci, 2, ri]), dm


BoundedReadingTCNNumPy = D4ColumnTCNNumPy
