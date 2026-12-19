"""
engine.py -- ISOR Rewrite Unified Psychophysical-Generative Inference Engine (DanOverlay 4.0).

Clean, self-contained production runtime:
  - Zero MinaCalc (msd.exe), zero Sunny SR, zero legacy Ridge, zero SciPy/PyTorch/sklearn.
  - Pure NumPy with optional zero-dependency compiled Rust native core.
  - Exact 0.000000 D4 8-symmetry invariance and exact rate monotonicity by construction.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import math
import os
import time
from typing import Dict, List, Optional, Tuple, Union

import numpy as np

from .chart_parser import Chart4K, canonicalize_chart_d4, parse_osu_file, parse_osu_text
from .motor_physics import (
    ChartKinematics,
    FATIGUE_GRID_DT_S,
    MotorPhysicsParams,
    MotorPrecomputed,
    _lfilter_1st_order_1d,
    extract_kinematics,
    solve_theta_star,
    solve_theta_star_batch,
)
from .residual_encoder import D4ColumnTCNEnsembleNumPy, D4ColumnTCNNumPy
from .power_duration import (
    MonotonePowerDurationCalibratorNumPy,
    MonotoneResidualGBDTNumPy,
    N_MONO_V5_FEATURES,
    N_V51_FEATURES,
    SmoothKernelCalibratorNumPy,
    build_kern230_vector,
    build_mono321_vector,
    build_v51_vector,
    extract_biomech_spectrum_v5,
    extract_power_duration_profile,
    extract_rate_elasticity,
    extract_structural_context,
    extract_v51_event_kinematics,
)


def build_strain_graph(
    chart: Chart4K,
    pre: MotorPrecomputed,
    max_points: int = 300,
) -> Optional[Dict[str, List[float]]]:
    """Build a lightweight time-series motor-strain curve (<=300 pts) directly from MotorPrecomputed."""
    if chart.n_notes < 2 or pre.u_grid.shape[1] < 2:
        return None
    u_tot = pre.u_grid[0] + pre.u_grid[1]
    n_bins = len(u_tot)
    # Trim trailing zero-pad bin beyond chart duration
    max_bin = min(n_bins, max(2, int(math.ceil(chart.duration_s / FATIGUE_GRID_DT_S)) + 1))
    u_slice = u_tot[:max_bin]
    dec = math.exp(-FATIGUE_GRID_DT_S / 1.5)
    smoothed = _lfilter_1st_order_1d(1.0 - dec, dec, u_slice)
    vals = np.sqrt(np.maximum(0.0, smoothed))
    times_ms = np.arange(max_bin, dtype=np.float64) * (FATIGUE_GRID_DT_S * 1000.0)
    if max_bin > max_points:
        idx = np.round(np.linspace(0, max_bin - 1, max_points)).astype(int)
        vals = vals[idx]
        times_ms = times_ms[idx]
    return {
        "values": [round(float(v), 4) for v in vals],
        "times": [round(float(t), 2) for t in times_ms],
    }


class MonotoneDanSpline:
    """
    Low-DOF strictly increasing piecewise-linear 1D monotone calibration mapping
    latent skill theta* -> Reform Dan numeric scale (1st Dan .. Kappa+).
    """

    def __init__(self, knots_x: List[float], knots_y: List[float]):
        kx = np.asarray(knots_x, dtype=np.float64)
        ky = np.asarray(knots_y, dtype=np.float64)
        if len(kx) < 2 or len(kx) != len(ky):
            raise ValueError("MonotoneDanSpline requires >= 2 matching knots.")
        if np.any(np.diff(kx) <= 0):
            raise ValueError("knots_x must be strictly increasing.")
        if np.any(np.diff(ky) <= 0):
            raise ValueError("knots_y must be strictly increasing.")
        self.kx = kx
        self.ky = ky
        self.slope_lo = float((ky[1] - ky[0]) / (kx[1] - kx[0]))
        self.slope_hi = float((ky[-1] - ky[-2]) / (kx[-1] - kx[-2]))

    def __call__(self, theta: float) -> float:
        x = float(theta)
        if x <= self.kx[0]:
            return float(self.ky[0] + self.slope_lo * (x - self.kx[0]))
        if x >= self.kx[-1]:
            return float(self.ky[-1] + self.slope_hi * (x - self.kx[-1]))
        return float(np.interp(x, self.kx, self.ky))

    def to_dict(self) -> Dict[str, List[float]]:
        return {"knots_x": self.kx.tolist(), "knots_y": self.ky.tolist()}

    @classmethod
    def from_dict(cls, d: Dict[str, List[float]]) -> "MonotoneDanSpline":
        return cls(d["knots_x"], d["knots_y"])


@dataclass
class ISORv4Result:
    dan: float
    dan_98: float
    theta_96: float
    theta_98: float
    discrimination: float
    chart_class: str
    is_supported: bool
    n_notes: int
    duration_s: float
    rate: float
    od_eval: float
    breakdown: Dict[str, float]
    latency_ms: float
    strain_graph: Optional[Dict[str, List[float]]] = field(default=None)

    def to_dict(self) -> Dict:
        return asdict(self)


class ISORv4Engine:
    """Self-contained ISOR Rewrite Psychophysical-Generative estimation engine."""

    def __init__(
        self,
        physics_params: MotorPhysicsParams,
        dan_spline: MonotoneDanSpline,
        residual_encoder: Optional[Union[D4ColumnTCNNumPy, D4ColumnTCNEnsembleNumPy]] = None,
        power_duration_heads: Optional[List[MonotonePowerDurationCalibratorNumPy]] = None,
        monotone_gbdt: Optional[MonotoneResidualGBDTNumPy] = None,
        monotone_gbdt_tail: Optional[MonotoneResidualGBDTNumPy] = None,
        smooth_kernel: Optional[SmoothKernelCalibratorNumPy] = None,
        smooth_kernel_tail: Optional[SmoothKernelCalibratorNumPy] = None,
        blend_weights: Optional[Dict[str, float]] = None,
        tcn_physics_params: Optional[MotorPhysicsParams] = None,
        tcn_dan_spline: Optional[MonotoneDanSpline] = None,
        version: str = "isor-rewrite-4.0",
    ):
        self.physics_params = physics_params
        self.dan_spline = dan_spline
        self.residual_encoder = residual_encoder
        self.power_duration_heads = power_duration_heads or []
        self.monotone_gbdt = monotone_gbdt
        self.monotone_gbdt_tail = monotone_gbdt_tail
        self.smooth_kernel = smooth_kernel
        self.smooth_kernel_tail = smooth_kernel_tail
        self.blend_weights = dict(blend_weights) if blend_weights is not None else None
        self.tcn_physics_params = tcn_physics_params
        self.tcn_dan_spline = tcn_dan_spline
        self.version = version

    @classmethod
    def load(cls, params_path: Optional[str] = None) -> "ISORv4Engine":
        if params_path is None:
            params_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "model_params.json")
        with open(params_path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        phys = MotorPhysicsParams.from_dict(payload["motor_physics"])
        spline = MonotoneDanSpline.from_dict(payload["dan_spline"])
        res_list = payload.get("residual_encoders")
        res_dict = payload.get("residual_encoder")
        if res_list:
            res_enc = D4ColumnTCNEnsembleNumPy(res_list)
        elif res_dict:
            res_enc = D4ColumnTCNNumPy(res_dict)
        else:
            res_enc = None
        pd_list = payload.get("power_duration_heads") or []
        pd_heads = [MonotonePowerDurationCalibratorNumPy(d) for d in pd_list]
        gbdt_dict = payload.get("monotone_gbdt")
        mono_gbdt = MonotoneResidualGBDTNumPy(gbdt_dict) if gbdt_dict else None
        gbdt_tail_dict = payload.get("monotone_gbdt_tail")
        mono_gbdt_tail = MonotoneResidualGBDTNumPy(gbdt_tail_dict) if gbdt_tail_dict else None
        kern_dict = payload.get("smooth_kernel")
        smooth_kern = SmoothKernelCalibratorNumPy(kern_dict) if kern_dict else None
        kern_tail_dict = payload.get("smooth_kernel_tail")
        smooth_kern_tail = SmoothKernelCalibratorNumPy(kern_tail_dict) if kern_tail_dict else None
        blend_w = payload.get("blend_weights")
        tcn_phys = MotorPhysicsParams.from_dict(payload["tcn_motor_physics"]) if payload.get("tcn_motor_physics") else None
        tcn_sp = MonotoneDanSpline.from_dict(payload["tcn_dan_spline"]) if payload.get("tcn_dan_spline") else None
        return cls(
            physics_params=phys,
            dan_spline=spline,
            residual_encoder=res_enc,
            power_duration_heads=pd_heads,
            monotone_gbdt=mono_gbdt,
            monotone_gbdt_tail=mono_gbdt_tail,
            smooth_kernel=smooth_kern,
            smooth_kernel_tail=smooth_kern_tail,
            blend_weights=blend_w,
            tcn_physics_params=tcn_phys,
            tcn_dan_spline=tcn_sp,
            version=str(payload.get("version", "isor-rewrite-4.0")),
        )

    def save(
        self,
        params_path: str,
        residual_weights_dict: Optional[Dict] = None,
        residual_weights_list: Optional[List[Dict]] = None,
        power_duration_dicts: Optional[List[Dict]] = None,
        monotone_gbdt_dict: Optional[Dict] = None,
        monotone_gbdt_tail_dict: Optional[Dict] = None,
        smooth_kernel_dict: Optional[Dict] = None,
        smooth_kernel_tail_dict: Optional[Dict] = None,
        blend_weights: Optional[Dict[str, float]] = None,
        metadata: Optional[Dict] = None,
    ) -> None:
        payload = {
            "version": self.version,
            "motor_physics": self.physics_params.to_dict(),
            "dan_spline": self.dan_spline.to_dict(),
            "tcn_motor_physics": self.tcn_physics_params.to_dict() if self.tcn_physics_params is not None else None,
            "tcn_dan_spline": self.tcn_dan_spline.to_dict() if self.tcn_dan_spline is not None else None,
            "residual_encoder": residual_weights_dict,
            "residual_encoders": residual_weights_list,
            "power_duration_heads": power_duration_dicts,
            "monotone_gbdt": monotone_gbdt_dict,
            "monotone_gbdt_tail": monotone_gbdt_tail_dict,
            "smooth_kernel": smooth_kernel_dict,
            "smooth_kernel_tail": smooth_kernel_tail_dict,
            "blend_weights": blend_weights if blend_weights is not None else self.blend_weights,
            "metadata": metadata or {},
        }
        with open(params_path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, separators=(",", ":"))

    def _is_v51_mode(self) -> bool:
        return (
            self.monotone_gbdt is not None
            and self.monotone_gbdt.n_features == N_V51_FEATURES
        )

    def _is_v5_dual_mode(self) -> bool:
        return (
            self.monotone_gbdt is not None
            and self.monotone_gbdt.n_features == N_MONO_V5_FEATURES
        )

    def _eval_v51(
        self,
        chart: Chart4K,
        kin: ChartKinematics,
        od: float,
        compute_98: bool = False,
    ) -> Tuple[float, float, MotorPrecomputed, Optional[float]]:
        """Full ISOR Rewrite Event-Driven Phase-Invariant Multi-Specialist path."""
        pre50 = MotorPrecomputed(kin, self.physics_params, deltas=None)
        root_specs = [
            (0.96, od, True, 1e-4),   # 0: th50
            (0.90, od, True, 5e-4),   # 1: th90 (spec)
            (0.93, od, True, 5e-4),   # 2: th93 (spec)
            (0.98, od, True, 5e-4),   # 3: th98 (spec)
            (0.99, od, True, 5e-4),   # 4: th99 (spec)
            (0.96, od, False, 5e-4),  # 5: th96_m (event)
            (0.96, 9.0, False, 5e-4), # 6: th96_od9 (event)
        ]
        if compute_98:
            root_specs.append((0.98, od, True, 1e-4))  # 7: th98 (exact for dan_98)
        roots = solve_theta_star_batch(pre50, root_specs)
        th50, th90, th93, th98_sp, th99, th96_m, th96_od9 = roots[:7]
        th98_est = roots[7] if compute_98 else None

        z50, _ = extract_power_duration_profile(pre50, d_macro=0.0, od=od, th_96_precomputed=th50)
        z_st = extract_structural_context(chart, pre50)
        z_sp = extract_biomech_spectrum_v5(
            chart, pre50, od=od, th_96_precomputed=th50,
            precomputed_roots=(th90, th93, th50, th98_sp, th99),
        )
        ev = extract_v51_event_kinematics(
            chart, pre50, self.dan_spline, od=od,
            precomputed_nc_roots=(th96_m, th96_od9),
        )
        b50 = self.dan_spline(th50)

        if self.residual_encoder is not None:
            t_phys = self.tcn_physics_params if self.tcn_physics_params is not None else self.physics_params
            t_sp = self.tcn_dan_spline if self.tcn_dan_spline is not None else self.dan_spline
            deltas, dm = self.residual_encoder.predict_note_deltas_and_macro(chart, kin)
            pre_t = MotorPrecomputed(kin, t_phys, deltas=deltas)
            zt, th_t = extract_power_duration_profile(pre_t, d_macro=dm, od=od)
            btcn = t_sp(th_t + dm)
        else:
            zt, btcn = z50, b50

        bw = self.blend_weights or {"w_b50": 0.45, "w_btcn": 0.55, "w_gc": 1.0, "w_gt": 0.0, "w_kc": 0.0, "w_kt": 0.0}
        b_hyb = float(bw.get("w_b50", 0.45) * b50 + bw.get("w_btcn", 0.55) * btcn)
        x405 = build_v51_vector(b_hyb, b50, btcn, z50, zt, z_st, z_sp, ev)

        p_gc = self.monotone_gbdt.predict_from_vec(b_hyb, x405)
        p_gt = self.monotone_gbdt_tail.predict_from_vec(b_hyb, x405) if self.monotone_gbdt_tail is not None else p_gc
        p_kc = self.smooth_kernel.predict_from_vec(b_hyb, x405) if self.smooth_kernel is not None else p_gc
        p_kt = self.smooth_kernel_tail.predict_from_vec(b_hyb, x405) if self.smooth_kernel_tail is not None else p_gt

        if bw.get("mode") == "smooth_core_tail":
            c_g = float(bw.get("core_gbdt", 0.72))
            t_g = float(bw.get("tail_gbdt", 0.55))
            p_core = c_g * p_gc + (1.0 - c_g) * p_kc
            p_tail = t_g * p_gt + (1.0 - t_g) * p_kt
            center = float(bw.get("gate_center", 14.15))
            width = float(bw.get("gate_width", 1.25))
            w_min = float(bw.get("gate_w_min", 0.0))
            w_max = float(bw.get("gate_w_max", 0.65))
            z_g = ((b_hyb - center) / width) ** 4
            g_tail = 1.0 - math.exp(-min(60.0, z_g))
            wt = w_min + (w_max - w_min) * g_tail
            dan = float((1.0 - wt) * p_core + wt * p_tail)
        else:
            dan = float(
                bw.get("w_gc", 1.0) * p_gc
                + bw.get("w_gt", 0.0) * p_gt
                + bw.get("w_kc", 0.0) * p_kc
                + bw.get("w_kt", 0.0) * p_kt
            )
        low_w = float(bw.get("low_gate_w", 0.0))
        if low_w > 1e-6:
            lc = float(bw.get("low_gate_center", 10.0))
            lw = float(bw.get("low_gate_width", 0.85))
            lkc = float(bw.get("low_kc_share", 0.30))
            p_low = lkc * p_kc + (1.0 - lkc) * p_kt
            arg = max(-30.0, min(30.0, (b_hyb - lc) / lw))
            gl = low_w / (1.0 + math.exp(arg))
            dan = float((1.0 - gl) * dan + gl * p_low)
        return dan, th50, pre50, th98_est

    def _eval_v5_dual(self, chart: Chart4K, kin: ChartKinematics, od: float) -> Tuple[float, float, MotorPrecomputed]:
        """Dual-Backbone (Motor Physics + D4-TCN) + Tri-Paradigm pure-NumPy path."""
        pre50 = MotorPrecomputed(kin, self.physics_params, deltas=None)
        z50, th50 = extract_power_duration_profile(pre50, d_macro=0.0, od=od)
        z_st = extract_structural_context(chart, pre50)
        z_sp = extract_biomech_spectrum_v5(chart, pre50, od=od, th_96_precomputed=th50)
        b50 = self.dan_spline(th50)

        if self.residual_encoder is not None:
            t_phys = self.tcn_physics_params if self.tcn_physics_params is not None else self.physics_params
            t_sp = self.tcn_dan_spline if self.tcn_dan_spline is not None else self.dan_spline
            deltas, dm = self.residual_encoder.predict_note_deltas_and_macro(chart, kin)
            pre_t = MotorPrecomputed(kin, t_phys, deltas=deltas)
            zt, th_t = extract_power_duration_profile(pre_t, d_macro=dm, od=od)
            btcn = t_sp(th_t + dm)
        else:
            zt, btcn = z50, b50

        bw = self.blend_weights or {"w_b50": 0.45, "w_btcn": 0.55, "base": 0.0, "kernel": 0.45, "gbdt": 0.55}
        b_hyb = float(bw.get("w_b50", 0.45) * b50 + bw.get("w_btcn", 0.55) * btcn)

        x_mono = build_mono321_vector(b_hyb, b50, btcn, z50, zt, z_st, z_sp)
        p_gbdt = self.monotone_gbdt.predict_from_vec(b_hyb, x_mono)

        if self.smooth_kernel is not None and bw.get("kernel", 0.0) > 1e-6:
            z_el = extract_rate_elasticity(chart, self.physics_params, kin_1x=kin, od=od)
            x_kern = build_kern230_vector(b_hyb, b50, btcn, z50, zt, z_st, z_el, z_sp)
            p_kern = self.smooth_kernel.predict_from_vec(b_hyb, x_kern)
        else:
            p_kern = p_gbdt

        dan = float(bw.get("base", 0.0) * b_hyb + bw.get("kernel", 0.0) * p_kern + bw.get("gbdt", 1.0) * p_gbdt)
        return dan, th50, pre50

    def _eval_calibrator(
        self,
        chart: Chart4K,
        kin: ChartKinematics,
        pre: MotorPrecomputed,
        base_dan: float,
        d_macro: float,
        th_raw: float,
        od: float,
    ) -> float:
        if self.smooth_kernel is None and self.monotone_gbdt is None and not self.power_duration_heads:
            return base_dan
        z_pd, _ = extract_power_duration_profile(pre, d_macro=d_macro, od=od, th_96_precomputed=th_raw)
        z_st = extract_structural_context(chart, pre)
        if self.smooth_kernel is not None and self.monotone_gbdt is not None:
            z_el = extract_rate_elasticity(chart, self.physics_params, kin_1x=kin, od=od)
            p_kern = self.smooth_kernel.predict(base_dan, z_pd, z_st, z_el)
            p_gbdt = self.monotone_gbdt.predict(base_dan, z_pd, z_st)
            bw = self.blend_weights or {"base": 0.0, "kernel": 0.55, "gbdt": 0.45}
            return float(bw.get("base", 0.0) * base_dan + bw.get("kernel", 0.55) * p_kern + bw.get("gbdt", 0.45) * p_gbdt)
        if self.smooth_kernel is not None:
            z_el = extract_rate_elasticity(chart, self.physics_params, kin_1x=kin, od=od)
            return self.smooth_kernel.predict(base_dan, z_pd, z_st, z_el)
        if self.monotone_gbdt is not None:
            return self.monotone_gbdt.predict(base_dan, z_pd, z_st)
        return float(np.mean([h.predict(base_dan, z_pd, z_st) for h in self.power_duration_heads]))

    def predict_dan_fast(self, chart: Chart4K, target_acc: float = 0.96, od: float = 8.0) -> float:
        chart = canonicalize_chart_d4(chart)
        kin = extract_kinematics(chart)
        if self._is_v51_mode() and abs(target_acc - 0.96) < 1e-6:
            dan, _, _, _ = self._eval_v51(chart, kin, od, compute_98=False)
            return dan
        if self._is_v5_dual_mode() and abs(target_acc - 0.96) < 1e-6:
            dan, _, _ = self._eval_v5_dual(chart, kin, od)
            return dan
        if self.residual_encoder is not None and self.tcn_physics_params is None:
            deltas, d_macro = self.residual_encoder.predict_note_deltas_and_macro(chart, kin)
        else:
            deltas, d_macro = None, 0.0
        pre = MotorPrecomputed(kin, self.physics_params, deltas=deltas)
        th_raw = solve_theta_star(pre, target_acc=target_acc, od=od)
        base_dan = self.dan_spline(th_raw + d_macro)
        if abs(target_acc - 0.96) < 1e-6:
            return self._eval_calibrator(chart, kin, pre, base_dan, d_macro, th_raw, od)
        return base_dan

    def predict_expected_acc(self, chart: Chart4K, theta_player: float, od: Optional[float] = None) -> float:
        chart = canonicalize_chart_d4(chart)
        kin = extract_kinematics(chart)
        if self.residual_encoder is not None and self.tcn_physics_params is None:
            deltas, d_macro = self.residual_encoder.predict_note_deltas_and_macro(chart, kin)
        else:
            deltas, d_macro = None, 0.0
        pre = MotorPrecomputed(kin, self.physics_params, deltas=deltas)
        th_mapped = self.physics_params.irt_scale * float(theta_player) + self.physics_params.irt_shift - d_macro
        acc, _ = pre.eval_accuracy_and_breakdown(th_mapped, od=chart.od if od is None else od, use_choke_agg=False)
        return acc

    def estimate(
        self,
        chart_or_path: Union[Chart4K, str],
        rate: float = 1.0,
        target_acc: float = 0.96,
        od: float = 8.0,
        compute_98: bool = True,
        include_strain_graph: bool = True,
    ) -> ISORv4Result:
        t0 = time.perf_counter()
        if isinstance(chart_or_path, str):
            if os.path.isfile(chart_or_path):
                chart = parse_osu_file(chart_or_path, rate=rate)
            else:
                chart = parse_osu_text(chart_or_path, rate=rate)
            if chart is None:
                raise ValueError("Input is not a valid 4K osu!mania chart.")
        else:
            chart = chart_or_path

        chart = canonicalize_chart_d4(chart)
        kin = extract_kinematics(chart)
        if (self._is_v51_mode() or self._is_v5_dual_mode()) and abs(target_acc - 0.96) < 1e-6:
            if self._is_v51_mode():
                dan, theta_96, pre, th98_pre = self._eval_v51(chart, kin, od, compute_98=compute_98)
            else:
                dan, theta_96, pre = self._eval_v5_dual(chart, kin, od)
                th98_pre = None
            theta_98 = (
                th98_pre if th98_pre is not None else solve_theta_star(pre, target_acc=0.98, od=od)
            ) if compute_98 else theta_96
            _, breakdown = pre.eval_accuracy_and_breakdown(theta_96, od=od, return_breakdown=True)
            acc_hi, _ = pre.eval_accuracy_and_breakdown(theta_96 + 0.15, od=od)
            acc_lo, _ = pre.eval_accuracy_and_breakdown(theta_96 - 0.15, od=od)
            disc = float((acc_hi - acc_lo) / 0.30)
            dan_98 = dan + (self.dan_spline(theta_98) - self.dan_spline(theta_96)) if compute_98 else dan
            s_graph = build_strain_graph(chart, pre) if include_strain_graph else None
            elapsed_ms = 1000.0 * (time.perf_counter() - t0)
            return ISORv4Result(
                dan=dan, dan_98=dan_98, theta_96=theta_96, theta_98=theta_98, discrimination=disc,
                chart_class=chart.chart_class, is_supported=chart.is_supported_rice_hybrid,
                n_notes=chart.n_notes, duration_s=chart.duration_s, rate=chart.rate, od_eval=od,
                breakdown=breakdown or {}, latency_ms=elapsed_ms, strain_graph=s_graph,
            )

        if self.residual_encoder is not None and self.tcn_physics_params is None:
            deltas, d_macro = self.residual_encoder.predict_note_deltas_and_macro(chart, kin)
        else:
            deltas, d_macro = None, 0.0
        pre = MotorPrecomputed(kin, self.physics_params, deltas=deltas)

        theta_96_raw = solve_theta_star(pre, target_acc=target_acc, od=od)
        theta_98_raw = solve_theta_star(pre, target_acc=0.98, od=od) if compute_98 else theta_96_raw

        _, breakdown = pre.eval_accuracy_and_breakdown(theta_96_raw, od=od, return_breakdown=True)
        theta_96 = theta_96_raw + d_macro
        theta_98 = theta_98_raw + d_macro

        acc_hi, _ = pre.eval_accuracy_and_breakdown(theta_96_raw + 0.15, od=od)
        acc_lo, _ = pre.eval_accuracy_and_breakdown(theta_96_raw - 0.15, od=od)
        disc = float((acc_hi - acc_lo) / 0.30)

        base_dan = self.dan_spline(theta_96)
        if abs(target_acc - 0.96) < 1e-6 and (self.smooth_kernel is not None or self.monotone_gbdt is not None or self.power_duration_heads):
            dan = self._eval_calibrator(chart, kin, pre, base_dan, d_macro, theta_96_raw, od)
            dan_98 = dan + (self.dan_spline(theta_98) - base_dan) if compute_98 else dan
        else:
            dan = base_dan
            dan_98 = self.dan_spline(theta_98) if compute_98 else dan
        s_graph = build_strain_graph(chart, pre) if include_strain_graph else None
        elapsed_ms = 1000.0 * (time.perf_counter() - t0)

        return ISORv4Result(
            dan=dan,
            dan_98=dan_98,
            theta_96=theta_96,
            theta_98=theta_98,
            discrimination=disc,
            chart_class=chart.chart_class,
            is_supported=chart.is_supported_rice_hybrid,
            n_notes=chart.n_notes,
            duration_s=chart.duration_s,
            rate=chart.rate,
            od_eval=od,
            breakdown=breakdown or {},
            latency_ms=elapsed_ms,
            strain_graph=s_graph,
        )
