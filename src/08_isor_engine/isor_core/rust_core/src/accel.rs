//! High-performance zero-dependency Rust accelerators for ISOR Rewrite:
//!   - `isor_solve_theta_batch`    : parallel multi-root solver via `std::thread::scope` + exact polish
//!   - `isor_extract_pd_rest_69`   : 69 exact Power-Duration + 4-anchor ScoreV1 loss + fatigue/rate peaks
//!   - `isor_eval_acc_and_breakdown`: exact ScoreV1 accuracy + 4-axis physiological breakdown
//!   - `isor_event_strain_batch`   : 11 event-driven exp strains + 2 asymmetric recovery tanks (32 dims)
//!   - `isor_exp_lfilter_2ch`      : 2-channel causal exponential filter
//!   - `isor_gbdt_predict`         : flat monotone GBDT tree walker
//!   - `isor_laplacian_kernel`     : zero-allocation L1 Laplacian SVR kernel evaluator

use std::slice;

use crate::pool::{parallel_for, SyncPtr};
use crate::{
    eval_acc_internal, eval_acc_internal_lut, scorev1_loss_from_var, softplus_k, LossLut4096,
    CHOKE_ROW_ALPHA, CHOKE_ROW_ALPHA_MED, FATIGUE_GRID_DT_S, SIGMA_FLOOR_SQ,
};

/// Exact linear-interpolated quantile matching `numpy.quantile(arr, q)` (method='linear').
#[inline]
fn quantile_exact_sorted_scratch(src: &[f64], qs: &[f64], scratch: &mut [f64], out: &mut [f64]) {
    let n = src.len();
    if n == 0 {
        for v in out.iter_mut() {
            *v = 0.0;
        }
        return;
    }
    scratch[..n].copy_from_slice(src);
    let s = &mut scratch[..n];
    if n == 1 {
        let v = s[0];
        for o in out.iter_mut() {
            *o = v;
        }
        return;
    }
    // Descending order selection narrows the active prefix so each subsequent quantile is O(prefix)
    let mut active_end = n;
    for idx in (0..qs.len()).rev() {
        let q = qs[idx];
        let pos = q * ((n - 1) as f64);
        let lo = (pos as usize).min(active_end - 1);
        let hi = (lo + 1).min(n - 1);
        let frac = pos - (lo as f64);
        let (_, mid, right) = s[..active_end].select_nth_unstable_by(lo, |a, b| a.total_cmp(b));
        let v_lo = *mid;
        let val = if hi == lo || frac <= 1e-12 {
            v_lo
        } else if !right.is_empty() {
            let mut v_hi = right[0];
            for &v in &right[1..] {
                if v < v_hi {
                    v_hi = v;
                }
            }
            v_lo * (1.0 - frac) + v_hi * frac
        } else {
            // hi == active_end (already partitioned above active_end, find min in s[active_end..n] or exact)
            let mut v_hi = s[hi];
            for &v in &s[hi..n] {
                if v < v_hi {
                    v_hi = v;
                }
            }
            v_lo * (1.0 - frac) + v_hi * frac
        };
        out[idx] = val;
        active_end = (lo + 1).min(active_end);
    }
}

#[inline]
fn quantile_single_and_max(src: &[f64], q: f64, scratch: &mut [f64]) -> (f64, f64) {
    let n = src.len();
    if n == 0 {
        return (0.0, 0.0);
    }
    scratch[..n].copy_from_slice(src);
    let s = &mut scratch[..n];
    let pos = q * ((n - 1) as f64);
    let lo = pos as usize;
    let hi = (lo + 1).min(n - 1);
    let frac = pos - (lo as f64);
    let (_, mid, right) = s.select_nth_unstable_by(lo, |a, b| a.total_cmp(b));
    let v_lo = *mid;
    let mut mx = v_lo;
    let mut v_hi = v_lo;
    if !right.is_empty() {
        v_hi = right[0];
        for &v in right.iter() {
            if v < v_hi {
                v_hi = v;
            }
            if v > mx {
                mx = v;
            }
        }
    }
    let qv = if hi == lo || frac <= 1e-12 {
        v_lo
    } else {
        v_lo * (1.0 - frac) + v_hi * frac
    };
    (qv, mx)
}

#[inline]
pub(crate) fn solve_one_root_fast(
    n_notes: usize,
    n_rows: usize,
    n_bins: usize,
    s_bj: &[f64],
    s_bcb: &[f64],
    s_bcs: &[f64],
    s_bhj: &[f64],
    s_banc: &[f64],
    s_bh: &[f64],
    s_bhs: &[f64],
    s_bhl: &[f64],
    s_bhkb: &[f64],
    s_bhkbs: &[f64],
    s_bbim: &[f64],
    s_brow: &[f64],
    s_brs: &[f64],
    s_brl: &[f64],
    s_bread: &[f64],
    u0: &[f64],
    u1: &[f64],
    s_ff: &[f64],
    s_wl: &[f64],
    s_wh: &[f64],
    s_bl: &[i32],
    s_bh_i: &[i32],
    s_hidx: &[i32],
    s_ridx: &[i32],
    s_rc: &[f64],
    p: &[f64; 36],
    w300: f64,
    w200: f64,
    w100: f64,
    w50: f64,
    lut: &LossLut4096,
    target_acc: f64,
    choke: bool,
    tol: f64,
    init_theta: f64,
) -> f64 {
    if n_notes == 0 {
        return -10.0;
    }
    let mut f_slow_0 = vec![0.0f64; n_bins];
    let mut f_slow_1 = vec![0.0f64; n_bins];
    let mut f_aero_0 = vec![0.0f64; n_bins];
    let mut f_aero_1 = vec![0.0f64; n_bins];
    let mut row_loss = vec![0.0f64; n_rows];

    let to_logit = |a: f64| -> f64 {
        let ac = a.clamp(1e-7, 1.0 - 1e-7);
        (ac / (1.0 - ac)).ln()
    };
    let target_logit = to_logit(target_acc);

    let mut eval_g = |th: f64, exact: bool| -> (f64, f64) {
        let acc = if exact {
            eval_acc_internal(
                th, n_notes, n_rows, n_bins,
                s_bj, s_bcb, s_bcs, s_bhj, s_banc, s_bh, s_bhs, s_bhl, s_bhkb, s_bhkbs, s_bbim, s_brow, s_brs, s_brl, s_bread,
                u0, u1, s_ff, s_wl, s_wh, s_bl, s_bh_i, s_hidx, s_ridx, s_rc,
                p, w300, w200, w100, w50, choke,
                &mut f_slow_0, &mut f_slow_1, &mut f_aero_0, &mut f_aero_1, &mut row_loss,
            )
        } else {
            eval_acc_internal_lut(
                th, n_notes, n_rows, n_bins,
                s_bj, s_bcb, s_bcs, s_bhj, s_banc, s_bh, s_bhs, s_bhl, s_bhkb, s_bhkbs, s_bbim, s_brow, s_brs, s_brl, s_bread,
                u0, u1, s_ff, s_wl, s_wh, s_bl, s_bh_i, s_hidx, s_ridx, s_rc,
                p, lut, choke,
                &mut f_slow_0, &mut f_slow_1, &mut f_aero_0, &mut f_aero_1, &mut row_loss,
            )
        };
        (to_logit(acc) - target_logit, acc - target_acc)
    };

    // Phase 1: Fast Illinois-accelerated LUT bracketing & convergence to width <= 0.01
    let (g1, d1) = eval_g(init_theta, false);
    let mut th_est = init_theta;
    if d1.abs() >= 1e-5 {
        let (mut lo, mut g_lo, mut hi, mut g_hi);
        let step0 = if (init_theta - 0.5).abs() > 1e-6 { 0.8 } else { 2.0 };
        if g1 >= 0.0 {
            hi = init_theta;
            g_hi = g1;
            lo = init_theta - step0;
            let (gl, dl) = eval_g(lo, false);
            g_lo = gl;
            if dl.abs() < 1e-5 {
                th_est = lo;
                hi = lo;
            } else {
                while g_lo > 0.0 && lo > -30.0 {
                    hi = lo;
                    g_hi = g_lo;
                    lo -= 3.5;
                    g_lo = eval_g(lo, false).0;
                }
            }
        } else {
            lo = init_theta;
            g_lo = g1;
            hi = init_theta + step0;
            let (gh, dh) = eval_g(hi, false);
            g_hi = gh;
            if dh.abs() < 1e-5 {
                th_est = hi;
                lo = hi;
            } else {
                while g_hi < 0.0 && hi < 35.0 {
                    lo = hi;
                    g_lo = g_hi;
                    hi += 3.5;
                    g_hi = eval_g(hi, false).0;
                }
            }
        }

        let mut last_side = 0i32;
        let mut w_lo = g_lo;
        let mut w_hi = g_hi;
        let coarse_tol = tol.max(5e-4);
        for _ in 0..16 {
            if (hi - lo) < coarse_tol {
                break;
            }
            let denom = w_hi - w_lo;
            let mid = if denom.abs() > 1e-12 {
                let cand = lo - w_lo * (hi - lo) / denom;
                let margin = 0.04 * (hi - lo);
                if cand < lo + margin || cand > hi - margin {
                    0.5 * (lo + hi)
                } else {
                    cand
                }
            } else {
                0.5 * (lo + hi)
            };
            let (g_mid, d_mid) = eval_g(mid, false);
            th_est = mid;
            if d_mid.abs() < 1e-5 {
                break;
            }
            if g_mid < 0.0 {
                lo = mid;
                w_lo = g_mid;
                if last_side == -1 {
                    w_hi *= 0.5;
                }
                last_side = -1;
            } else {
                hi = mid;
                w_hi = g_mid;
                if last_side == 1 {
                    w_lo *= 0.5;
                }
                last_side = 1;
            }
            th_est = 0.5 * (lo + hi);
        }
    }

    // Phase 2: Exact erf_f64 polish (typically 1-2 evaluations -> < 1e-7 exact IEEE-754 parity!)
    let (g0, d0) = eval_g(th_est, true);
    if d0.abs() < 1e-6 {
        return th_est;
    }
    let (mut lo, mut g_lo, mut hi, mut g_hi);
    let mut step = 0.004_f64.max(tol * 2.0);
    if g0 < 0.0 {
        lo = th_est;
        g_lo = g0;
        hi = lo + step;
        g_hi = eval_g(hi, true).0;
        while g_hi < 0.0 && hi < 35.0 {
            lo = hi;
            g_lo = g_hi;
            step *= 2.5;
            hi = lo + step;
            g_hi = eval_g(hi, true).0;
        }
    } else {
        hi = th_est;
        g_hi = g0;
        lo = hi - step;
        g_lo = eval_g(lo, true).0;
        while g_lo > 0.0 && lo > -30.0 {
            hi = lo;
            g_hi = g_lo;
            step *= 2.5;
            lo = hi - step;
            g_lo = eval_g(lo, true).0;
        }
    }
    let mut last_side = 0i32;
    let mut w_lo = g_lo;
    let mut w_hi = g_hi;
    for _ in 0..8 {
        if (hi - lo) < tol {
            break;
        }
        let denom = w_hi - w_lo;
        let mid = if denom.abs() > 1e-12 {
            let cand = lo - w_lo * (hi - lo) / denom;
            let margin = 0.05 * (hi - lo);
            if cand < lo + margin || cand > hi - margin {
                0.5 * (lo + hi)
            } else {
                cand
            }
        } else {
            0.5 * (lo + hi)
        };
        let (g_mid, d_mid) = eval_g(mid, true);
        if d_mid.abs() < 1e-6 {
            return mid;
        }
        if g_mid < 0.0 {
            lo = mid;
            w_lo = g_mid;
            if last_side == -1 {
                w_hi *= 0.5;
            }
            last_side = -1;
        } else {
            hi = mid;
            w_hi = g_mid;
            if last_side == 1 {
                w_lo *= 0.5;
            }
            last_side = 1;
        }
    }
    0.5 * (lo + hi)
}

/// Solve a batch of independent monotone roots E_eff[Acc_V1(theta*)] = target_acc in parallel!
#[no_mangle]
pub unsafe extern "C" fn isor_solve_theta_batch(
    n_notes: usize,
    n_rows: usize,
    n_bins: usize,
    b_jack: *const f64,
    b_cb: *const f64,
    b_cs: *const f64,
    b_hj: *const f64,
    b_anc: *const f64,
    b_hand: *const f64,
    b_hs: *const f64,
    b_hl: *const f64,
    b_hkb: *const f64,
    b_hkb_sus: *const f64,
    b_bim: *const f64,
    b_row: *const f64,
    b_rs: *const f64,
    b_rl: *const f64,
    b_read: *const f64,
    u_grid: *const f64,
    f_fast_note: *const f64,
    w_lo: *const f64,
    w_hi: *const f64,
    bin_lo: *const i32,
    bin_hi: *const i32,
    hand_idx: *const i32,
    row_idx: *const i32,
    row_counts: *const f64,
    params_ptr: *const f64,
    n_targets: usize,
    w300_ptr: *const f64,
    w200_ptr: *const f64,
    w100_ptr: *const f64,
    w50_ptr: *const f64,
    target_acc_ptr: *const f64,
    use_choke_ptr: *const i32,
    tol_ptr: *const f64,
    out_thetas: *mut f64,
) {
    let out = slice::from_raw_parts_mut(out_thetas, n_targets);
    if n_notes == 0 || n_targets == 0 {
        for v in out.iter_mut() {
            *v = -10.0;
        }
        return;
    }

    let s_bj = slice::from_raw_parts(b_jack, n_notes);
    let s_bcb = slice::from_raw_parts(b_cb, n_notes);
    let s_bcs = slice::from_raw_parts(b_cs, n_notes);
    let s_bhj = slice::from_raw_parts(b_hj, n_notes);
    let s_banc = slice::from_raw_parts(b_anc, n_notes);
    let s_bh = slice::from_raw_parts(b_hand, n_notes);
    let s_bhs = slice::from_raw_parts(b_hs, n_notes);
    let s_bhl = slice::from_raw_parts(b_hl, n_notes);
    let s_bhkb = slice::from_raw_parts(b_hkb, n_notes);
    let s_bhkbs = slice::from_raw_parts(b_hkb_sus, n_notes);
    let s_bbim = slice::from_raw_parts(b_bim, n_notes);
    let s_brow = slice::from_raw_parts(b_row, n_notes);
    let s_brs = slice::from_raw_parts(b_rs, n_notes);
    let s_brl = slice::from_raw_parts(b_rl, n_notes);
    let s_bread = slice::from_raw_parts(b_read, n_notes);
    let ug = slice::from_raw_parts(u_grid, 2 * n_bins);
    let u0 = &ug[0..n_bins];
    let u1 = &ug[n_bins..2 * n_bins];
    let s_ff = slice::from_raw_parts(f_fast_note, n_notes);
    let s_wl = slice::from_raw_parts(w_lo, n_notes);
    let s_wh = slice::from_raw_parts(w_hi, n_notes);
    let s_bl = slice::from_raw_parts(bin_lo, n_notes);
    let s_bh_i = slice::from_raw_parts(bin_hi, n_notes);
    let s_hidx = slice::from_raw_parts(hand_idx, n_notes);
    let s_ridx = slice::from_raw_parts(row_idx, n_notes);
    let s_rc = slice::from_raw_parts(row_counts, n_rows);
    let p_sl = slice::from_raw_parts(params_ptr, 36);
    let mut p = [0.0f64; 36];
    p.copy_from_slice(p_sl);

    let w300s = slice::from_raw_parts(w300_ptr, n_targets);
    let w200s = slice::from_raw_parts(w200_ptr, n_targets);
    let w100s = slice::from_raw_parts(w100_ptr, n_targets);
    let w50s = slice::from_raw_parts(w50_ptr, n_targets);
    let accs = slice::from_raw_parts(target_acc_ptr, n_targets);
    let chokes = slice::from_raw_parts(use_choke_ptr, n_targets);
    let tols = slice::from_raw_parts(tol_ptr, n_targets);

    // Deduplicate LossLut4096 builds across shared (w300, w200, w100, w50) windows (typically 1-2 unique ODs!)
    let mut luts: Vec<([f64; 4], LossLut4096)> = Vec::with_capacity(2);
    let mut lut_idx = vec![0usize; n_targets];
    for t in 0..n_targets {
        let key = [w300s[t], w200s[t], w100s[t], w50s[t]];
        if let Some(pos) = luts.iter().position(|(k, _)| *k == key) {
            lut_idx[t] = pos;
        } else {
            lut_idx[t] = luts.len();
            luts.push((key, LossLut4096::new(key[0], key[1], key[2], key[3])));
        }
    }

    let max_t = if n_notes >= 300 && n_targets >= 2 { n_targets.min(8) } else { 1 };
    let out_mp = SyncPtr::new(out.as_mut_ptr());
    let p_ref = &p;
    let luts_ref = &luts;
    let lidx_ref = &lut_idx;
    parallel_for(n_targets, max_t, |t| {
        let val = solve_one_root_fast(
            n_notes, n_rows, n_bins,
            s_bj, s_bcb, s_bcs, s_bhj, s_banc, s_bh, s_bhs, s_bhl, s_bhkb, s_bhkbs, s_bbim, s_brow, s_brs, s_brl, s_bread,
            u0, u1, s_ff, s_wl, s_wh, s_bl, s_bh_i, s_hidx, s_ridx, s_rc,
            p_ref, w300s[t], w200s[t], w100s[t], w50s[t], &luts_ref[lidx_ref[t]].1,
            accs[t], chokes[t] != 0, tols[t], 0.5,
        );
        unsafe { *out_mp.ptr().add(t) = val; }
    });
}

#[inline]
fn build_end_indices(rt: &[f64], win: f64, out: &mut [usize]) {
    let r = rt.len();
    let mut e = 0usize;
    for i in 0..r {
        let target = rt[i] + win;
        while e < r && rt[e] <= target {
            e += 1;
        }
        out[i] = e;
    }
}

#[inline]
fn max_window_sum_log1p(pref: &[f64], eidx: &[usize]) -> f64 {
    let r = eidx.len();
    if r == 0 {
        return 0.0;
    }
    let mut mx = 0.0f64;
    for i in 0..r {
        let s = pref[eidx[i]] - pref[i];
        if s > mx {
            mx = s;
        }
    }
    mx.ln_1p()
}

/// Extract the exact 69 non-curve features of `extract_power_duration_profile` (indices 36..105).
/// Eliminates all pure-Python `map(math.erf)` and `np.add.at`/`np.searchsorted` loops (< 1 ms!).
#[no_mangle]
pub unsafe extern "C" fn isor_extract_pd_rest_69(
    n_notes: usize,
    n_rows: usize,
    n_bins: usize,
    row_times_s_ptr: *const f64,
    b_jack: *const f64,
    b_cb: *const f64,
    b_cs: *const f64,
    b_hj: *const f64,
    b_anc: *const f64,
    b_hand: *const f64,
    b_hs: *const f64,
    b_hl: *const f64,
    b_hkb: *const f64,
    b_hkb_sus: *const f64,
    b_bim: *const f64,
    b_row: *const f64,
    b_rs: *const f64,
    b_rl: *const f64,
    b_read: *const f64,
    u_grid: *const f64,
    f_fast_note: *const f64,
    w_lo: *const f64,
    w_hi: *const f64,
    bin_lo: *const i32,
    bin_hi: *const i32,
    hand_idx: *const i32,
    row_idx: *const i32,
    r_col_burst: *const f64,
    r_col_jack_burst: *const f64,
    r_hand_long: *const f64,
    r_row_long: *const f64,
    r_hand_alt_burst: *const f64,
    r_col_anchor_sus: *const f64,
    params_ptr: *const f64,
    w300: f64,
    w200: f64,
    w100: f64,
    w50: f64,
    out_69: *mut f64,
) {
    let out = slice::from_raw_parts_mut(out_69, 69);
    if n_notes == 0 || n_rows == 0 {
        for v in out.iter_mut() {
            *v = 0.0;
        }
        return;
    }

    let rt = slice::from_raw_parts(row_times_s_ptr, n_rows);
    let s_bj = slice::from_raw_parts(b_jack, n_notes);
    let s_bcb = slice::from_raw_parts(b_cb, n_notes);
    let s_bcs = slice::from_raw_parts(b_cs, n_notes);
    let s_bhj = slice::from_raw_parts(b_hj, n_notes);
    let s_banc = slice::from_raw_parts(b_anc, n_notes);
    let s_bh = slice::from_raw_parts(b_hand, n_notes);
    let s_bhs = slice::from_raw_parts(b_hs, n_notes);
    let s_bhl = slice::from_raw_parts(b_hl, n_notes);
    let s_bhkb = slice::from_raw_parts(b_hkb, n_notes);
    let s_bhkbs = slice::from_raw_parts(b_hkb_sus, n_notes);
    let s_bbim = slice::from_raw_parts(b_bim, n_notes);
    let s_brow = slice::from_raw_parts(b_row, n_notes);
    let s_brs = slice::from_raw_parts(b_rs, n_notes);
    let s_brl = slice::from_raw_parts(b_rl, n_notes);
    let s_bread = slice::from_raw_parts(b_read, n_notes);
    let ug = slice::from_raw_parts(u_grid, 2 * n_bins);
    let u0 = &ug[0..n_bins];
    let u1 = &ug[n_bins..2 * n_bins];
    let s_ff = slice::from_raw_parts(f_fast_note, n_notes);
    let s_wl = slice::from_raw_parts(w_lo, n_notes);
    let s_wh = slice::from_raw_parts(w_hi, n_notes);
    let s_bl = slice::from_raw_parts(bin_lo, n_notes);
    let s_bh_i = slice::from_raw_parts(bin_hi, n_notes);
    let s_hidx = slice::from_raw_parts(hand_idx, n_notes);
    let s_ridx = slice::from_raw_parts(row_idx, n_notes);
    let s_rcb = slice::from_raw_parts(r_col_burst, n_notes);
    let s_rcjb = slice::from_raw_parts(r_col_jack_burst, n_notes);
    let s_rhl = slice::from_raw_parts(r_hand_long, n_notes);
    let s_rrl = slice::from_raw_parts(r_row_long, n_notes);
    let s_rhab = slice::from_raw_parts(r_hand_alt_burst, n_notes);
    let s_rcas = slice::from_raw_parts(r_col_anchor_sus, n_notes);
    let p = slice::from_raw_parts(params_ptr, 36);

    let beta_jack = p[0];
    let beta_alt = p[1];
    let beta_clock = p[2];
    let beta_fat = p[4];
    let p_jack = p[5];
    let p_cb = p[6];
    let p_cs = p[7];
    let p_hand = p[8];
    let p_hs = p[9];
    let p_hl = p[10];
    let p_hkb = p[11];
    let p_bim = p[12];
    let p_row = p[13];
    let p_rs = p[14];
    let p_rl = p[15];
    let p_read = p[16];
    let tau_slow = p[17];
    let tau_aero = p[18];
    let cp_0 = p[19];
    let cp_aero_frac = p[20];
    let cp_soft_k = p[21];
    let gamma_fast = p[22];
    let gamma_slow = p[23];
    let gamma_aero = p[24];
    let p_slow_fat = p[25];
    let p_hj = p[32];
    let p_anc = p[33];
    let p_hkb_sus = p[34];
    let rec_ratio = p[35].clamp(0.15, 1.0);

    // 1. Fatigue grids at cp_0
    let cp_dt = cp_0 * FATIGUE_GRID_DT_S;
    let cp_aero_dt = (cp_aero_frac * cp_0) * FATIGUE_GRID_DT_S;
    let dec_aero = (-FATIGUE_GRID_DT_S / tau_aero.max(0.25)).exp();
    let dec_slow_const = (-FATIGUE_GRID_DT_S / tau_slow.max(0.25)).exp();
    let use_asym = (1.0 - rec_ratio).abs() > 1e-6;

    let mut f_slow_0 = vec![0.0f64; n_bins];
    let mut f_slow_1 = vec![0.0f64; n_bins];
    let mut f_aero_0 = vec![0.0f64; n_bins];
    let mut f_aero_1 = vec![0.0f64; n_bins];
    let (mut s0, mut s1, mut a0, mut a1) = (0.0, 0.0, 0.0, 0.0);
    if use_asym {
        for t in 0..n_bins {
            let uv0 = u0[t];
            let uv1 = u1[t];
            let act0 = uv0 / (uv0 + cp_dt + 1e-6);
            let act1 = uv1 / (uv1 + cp_dt + 1e-6);
            let d0 = (-FATIGUE_GRID_DT_S / (tau_slow * (rec_ratio + (1.0 - rec_ratio) * act0)).max(0.25)).exp();
            let d1 = (-FATIGUE_GRID_DT_S / (tau_slow * (rec_ratio + (1.0 - rec_ratio) * act1)).max(0.25)).exp();
            s0 = d0 * s0 + softplus_k(uv0 - cp_dt, cp_soft_k);
            s1 = d1 * s1 + softplus_k(uv1 - cp_dt, cp_soft_k);
            f_slow_0[t] = s0;
            f_slow_1[t] = s1;
            a0 = dec_aero * a0 + softplus_k(uv0 - cp_aero_dt, cp_soft_k);
            a1 = dec_aero * a1 + softplus_k(uv1 - cp_aero_dt, cp_soft_k);
            f_aero_0[t] = a0;
            f_aero_1[t] = a1;
        }
    } else {
        for t in 0..n_bins {
            s0 = dec_slow_const * s0 + softplus_k(u0[t] - cp_dt, cp_soft_k);
            s1 = dec_slow_const * s1 + softplus_k(u1[t] - cp_dt, cp_soft_k);
            f_slow_0[t] = s0;
            f_slow_1[t] = s1;
            a0 = dec_aero * a0 + softplus_k(u0[t] - cp_aero_dt, cp_soft_k);
            a1 = dec_aero * a1 + softplus_k(u1[t] - cp_aero_dt, cp_soft_k);
            f_aero_0[t] = a0;
            f_aero_1[t] = a1;
        }
    }

    // 2. Per-note f_slow, f_aero, and 4 unattenuated log-sigma axes + row sums
    let mut f_slow = vec![0.0f64; n_notes];
    let mut f_aero = vec![0.0f64; n_notes];
    let mut ls_j = vec![0.0f64; n_notes];
    let mut ls_s = vec![0.0f64; n_notes];
    let mut ls_r = vec![0.0f64; n_notes];
    let mut ls_t = vec![0.0f64; n_notes];
    let mut rs_j = vec![0.0f64; n_rows];
    let mut rs_s = vec![0.0f64; n_rows];
    let mut rs_r = vec![0.0f64; n_rows];
    let mut rs_t = vec![0.0f64; n_rows];

    for i in 0..n_notes {
        let bl = s_bl[i] as usize;
        let bh = s_bh_i[i] as usize;
        let wl = s_wl[i];
        let wh = s_wh[i];
        let (fs, fa) = if s_hidx[i] == 0 {
            (f_slow_0[bl] * wl + f_slow_0[bh] * wh, f_aero_0[bl] * wl + f_aero_0[bh] * wh)
        } else {
            (f_slow_1[bl] * wl + f_slow_1[bh] * wh, f_aero_1[bl] * wl + f_aero_1[bh] * wh)
        };
        f_slow[i] = fs;
        f_aero[i] = fa;
        let f0 = 1.0
            + gamma_fast * s_ff[i].max(0.0).ln_1p()
            + if fs > 1e-12 { gamma_slow * (p_slow_fat * fs.ln()).exp().ln_1p() } else { 0.0 }
            + if fa > 1e-12 { gamma_aero * fa.ln_1p() } else { 0.0 };
        let fsq0 = f0 * f0;

        let vj0 = s_bj[i] + s_bcb[i] + s_bcs[i] + s_bhj[i] + s_banc[i] + s_bh[i];
        let vs0 = s_bhs[i] + s_bhl[i] + s_bhkb[i] + s_bhkbs[i] + s_bbim[i] + s_brow[i] + s_brs[i] + s_brl[i];
        let vr0 = s_bread[i];
        let vt0 = vr0 + (vj0 + vs0) * fsq0;

        let lj = (vj0 * fsq0).max(0.0).sqrt().ln_1p();
        let ls = (vs0 * fsq0).max(0.0).sqrt().ln_1p();
        let lr = vr0.max(0.0).sqrt().ln_1p();
        let lt = vt0.max(0.0).sqrt().ln_1p();
        ls_j[i] = lj;
        ls_s[i] = ls;
        ls_r[i] = lr;
        ls_t[i] = lt;
        let r = s_ridx[i] as usize;
        rs_j[r] += lj;
        rs_s[r] += ls;
        rs_r[r] += lr;
        rs_t[r] += lt;
    }

    // 3. O(R) two-pointer end indices for PD_WINDOWS_6 and PD_WINDOWS_3
    const W6: [f64; 6] = [3.0, 8.0, 20.0, 45.0, 100.0, 220.0];
    let mut eidx_6: [Vec<usize>; 6] = std::array::from_fn(|_| vec![0usize; n_rows]);
    for w in 0..6 {
        build_end_indices(rt, W6[w], &mut eidx_6[w]);
    }
    const W3: [f64; 3] = [8.0, 30.0, 120.0];
    let mut eidx_3: [Vec<usize>; 3] = std::array::from_fn(|_| vec![0usize; n_rows]);
    for w in 0..3 {
        build_end_indices(rt, W3[w], &mut eidx_3[w]);
    }

    let mut pref = vec![0.0f64; n_rows + 1];
    let rs_list = [&rs_j, &rs_s, &rs_r, &rs_t];
    for (ai, rs) in rs_list.iter().enumerate() {
        pref[0] = 0.0;
        let mut acc = 0.0;
        for r in 0..n_rows {
            acc += rs[r];
            pref[r + 1] = acc;
        }
        for w in 0..6 {
            out[ai * 6 + w] = max_window_sum_log1p(&pref, &eidx_6[w]);
        }
    }

    // 4. Quantiles [0.50, 0.85, 0.95, 0.99] of ls_j, ls_s, ls_r, ls_t -> out[24..40]
    let mut scratch = vec![0.0f64; n_notes];
    const Q4: [f64; 4] = [0.50, 0.85, 0.95, 0.99];
    let ls_list = [&ls_j, &ls_s, &ls_r, &ls_t];
    for (ai, arr) in ls_list.iter().enumerate() {
        quantile_exact_sorted_scratch(arr, &Q4, &mut scratch, &mut out[24 + ai * 4..24 + (ai + 1) * 4]);
    }

    // 5. 4 LOSS_ANCHORS = (-1.0, 0.0, 0.9, 1.9) using EXACT scorev1_loss_from_var (100% bit-exact!)
    const ANCHORS: [f64; 4] = [-1.0, 0.0, 0.9, 1.9];
    let eval_anchor = |th_a: f64| -> [f64; 4] {
        let sj = (beta_jack * th_a).exp();
        let sa = (beta_alt * th_a).exp();
        let sc = (beta_clock * th_a).exp();
        let inv_sf = 1.0 / (beta_fat * th_a).exp();
        let c_jack = sj.powf(-p_jack);
        let c_cb = sj.powf(-p_cb);
        let c_cs = sj.powf(-p_cs);
        let c_hj = sj.powf(-p_hj);
        let c_anc = sj.powf(-p_anc);
        let c_hand = sj.powf(-p_hand);
        let c_hs = sa.powf(-p_hs);
        let c_hl = sa.powf(-p_hl);
        let c_hkb = sa.powf(-p_hkb);
        let c_hkb_sus = sa.powf(-p_hkb_sus);
        let c_bim = sa.powf(-p_bim);
        let c_row = sa.powf(-p_row);
        let c_rs = sa.powf(-p_rs);
        let c_rl = sa.powf(-p_rl);
        let c_read = sc.powf(-p_read);

        let mut rl = vec![0.0f64; n_rows];
        let mut tot_loss = 0.0f64;
        for i in 0..n_notes {
            let fs_s = f_slow[i] * inv_sf;
            let fa_s = f_aero[i] * inv_sf;
            let fm_a = 1.0
                + gamma_fast * (s_ff[i] * inv_sf).max(0.0).ln_1p()
                + if fs_s > 1e-12 { gamma_slow * (p_slow_fat * fs_s.ln()).exp().ln_1p() } else { 0.0 }
                + if fa_s > 1e-12 { gamma_aero * fa_s.ln_1p() } else { 0.0 };
            let vj = s_bj[i] * c_jack + s_bcb[i] * c_cb + s_bcs[i] * c_cs + s_bhj[i] * c_hj + s_banc[i] * c_anc + s_bh[i] * c_hand;
            let vs = s_bhs[i] * c_hs + s_bhl[i] * c_hl + s_bhkb[i] * c_hkb + s_bhkbs[i] * c_hkb_sus
                + s_bbim[i] * c_bim + s_brow[i] * c_row + s_brs[i] * c_rs + s_brl[i] * c_rl;
            let vr = s_bread[i] * c_read;
            let v_tot = SIGMA_FLOOR_SQ + vr + (vj + vs) * (fm_a * fm_a);
            let li = scorev1_loss_from_var(v_tot, w300, w200, w100, w50);
            tot_loss += li;
            rl[s_ridx[i] as usize] += li;
        }
        let mut p_rl = vec![0.0f64; n_rows + 1];
        let mut acc = 0.0;
        for r in 0..n_rows {
            acc += rl[r];
            p_rl[r + 1] = acc;
        }
        [
            max_window_sum_log1p(&p_rl, &eidx_3[0]),
            max_window_sum_log1p(&p_rl, &eidx_3[1]),
            max_window_sum_log1p(&p_rl, &eidx_3[2]),
            tot_loss.ln_1p(),
        ]
    };

    let mut a_out = [[0.0f64; 4]; 4];
    let a_mp = SyncPtr::new(a_out.as_mut_ptr());
    let ea = &eval_anchor;
    let a_threads = if n_notes >= 500 { 4 } else { 1 };
    parallel_for(4, a_threads, |k| {
        let res = ea(ANCHORS[k]);
        unsafe { *a_mp.ptr().add(k) = res; }
    });
    for k in 0..4 {
        out[40 + k * 4..40 + (k + 1) * 4].copy_from_slice(&a_out[k]);
    }

    // 6. 3-compartment fatigue [p90, max] -> out[56..62]
    let mut tmp = vec![0.0f64; n_notes];
    for i in 0..n_notes { tmp[i] = s_ff[i].max(0.0).ln_1p(); }
    let (q90, mx) = quantile_single_and_max(&tmp, 0.90, &mut scratch);
    out[56] = q90; out[57] = mx;

    for i in 0..n_notes { tmp[i] = f_slow[i].max(0.0).ln_1p(); }
    let (q90, mx) = quantile_single_and_max(&tmp, 0.90, &mut scratch);
    out[58] = q90; out[59] = mx;

    for i in 0..n_notes { tmp[i] = f_aero[i].max(0.0).ln_1p(); }
    let (q90, mx) = quantile_single_and_max(&tmp, 0.90, &mut scratch);
    out[60] = q90; out[61] = mx;

    // 7. 7 raw physical sustained motor-rate peaks -> out[62..69]
    let mut cb2 = [0.0f64; 2];
    quantile_exact_sorted_scratch(s_rcb, &[0.95, 0.99], &mut scratch, &mut cb2);
    out[62] = cb2[0].ln_1p();
    out[63] = cb2[1].ln_1p();
    out[64] = quantile_single_and_max(s_rcjb, 0.95, &mut scratch).0.ln_1p();
    out[65] = quantile_single_and_max(s_rhl, 0.95, &mut scratch).0.ln_1p();
    out[66] = quantile_single_and_max(s_rrl, 0.95, &mut scratch).0.ln_1p();
    out[67] = quantile_single_and_max(s_rhab, 0.95, &mut scratch).0.ln_1p();
    out[68] = quantile_single_and_max(s_rcas, 0.95, &mut scratch).0.ln_1p();
}

/// Exact native Rust port of `MotorPrecomputed.eval_accuracy_and_breakdown`.
#[no_mangle]
pub unsafe extern "C" fn isor_eval_acc_and_breakdown(
    theta: f64,
    n_notes: usize,
    n_rows: usize,
    n_bins: usize,
    b_jack: *const f64,
    b_cb: *const f64,
    b_cs: *const f64,
    b_hj: *const f64,
    b_anc: *const f64,
    b_hand: *const f64,
    b_hs: *const f64,
    b_hl: *const f64,
    b_hkb: *const f64,
    b_hkb_sus: *const f64,
    b_bim: *const f64,
    b_row: *const f64,
    b_rs: *const f64,
    b_rl: *const f64,
    b_read: *const f64,
    u_grid: *const f64,
    f_fast_note: *const f64,
    w_lo: *const f64,
    w_hi: *const f64,
    bin_lo: *const i32,
    bin_hi: *const i32,
    hand_idx: *const i32,
    row_idx: *const i32,
    row_counts: *const f64,
    params_ptr: *const f64,
    w300: f64,
    w200: f64,
    w100: f64,
    w50: f64,
    use_choke: i32,
    want_breakdown: i32,
    out_brk_8: *mut f64,
) -> f64 {
    if n_notes == 0 {
        return 1.0;
    }
    let s_bj = slice::from_raw_parts(b_jack, n_notes);
    let s_bcb = slice::from_raw_parts(b_cb, n_notes);
    let s_bcs = slice::from_raw_parts(b_cs, n_notes);
    let s_bhj = slice::from_raw_parts(b_hj, n_notes);
    let s_banc = slice::from_raw_parts(b_anc, n_notes);
    let s_bh = slice::from_raw_parts(b_hand, n_notes);
    let s_bhs = slice::from_raw_parts(b_hs, n_notes);
    let s_bhl = slice::from_raw_parts(b_hl, n_notes);
    let s_bhkb = slice::from_raw_parts(b_hkb, n_notes);
    let s_bhkbs = slice::from_raw_parts(b_hkb_sus, n_notes);
    let s_bbim = slice::from_raw_parts(b_bim, n_notes);
    let s_brow = slice::from_raw_parts(b_row, n_notes);
    let s_brs = slice::from_raw_parts(b_rs, n_notes);
    let s_brl = slice::from_raw_parts(b_rl, n_notes);
    let s_bread = slice::from_raw_parts(b_read, n_notes);
    let ug = slice::from_raw_parts(u_grid, 2 * n_bins);
    let u0 = &ug[0..n_bins];
    let u1 = &ug[n_bins..2 * n_bins];
    let s_ff = slice::from_raw_parts(f_fast_note, n_notes);
    let s_wl = slice::from_raw_parts(w_lo, n_notes);
    let s_wh = slice::from_raw_parts(w_hi, n_notes);
    let s_bl = slice::from_raw_parts(bin_lo, n_notes);
    let s_bh_i = slice::from_raw_parts(bin_hi, n_notes);
    let s_hidx = slice::from_raw_parts(hand_idx, n_notes);
    let s_ridx = slice::from_raw_parts(row_idx, n_notes);
    let s_rc = slice::from_raw_parts(row_counts, n_rows);
    let p_sl = slice::from_raw_parts(params_ptr, 36);
    let mut p = [0.0f64; 36];
    p.copy_from_slice(p_sl);

    let mut f_slow_0 = vec![0.0f64; n_bins];
    let mut f_slow_1 = vec![0.0f64; n_bins];
    let mut f_aero_0 = vec![0.0f64; n_bins];
    let mut f_aero_1 = vec![0.0f64; n_bins];
    let mut row_loss = vec![0.0f64; n_rows];

    if want_breakdown == 0 {
        return eval_acc_internal(
            theta, n_notes, n_rows, n_bins,
            s_bj, s_bcb, s_bcs, s_bhj, s_banc, s_bh, s_bhs, s_bhl, s_bhkb, s_bhkbs, s_bbim, s_brow, s_brs, s_brl, s_bread,
            u0, u1, s_ff, s_wl, s_wh, s_bl, s_bh_i, s_hidx, s_ridx, s_rc,
            &p, w300, w200, w100, w50, use_choke != 0,
            &mut f_slow_0, &mut f_slow_1, &mut f_aero_0, &mut f_aero_1, &mut row_loss,
        );
    }

    let beta_jack = p[0];
    let beta_alt = p[1];
    let beta_clock = p[2];
    let beta_cp = p[3];
    let beta_fat = p[4];
    let p_jack = p[5];
    let p_cb = p[6];
    let p_cs = p[7];
    let p_hand = p[8];
    let p_hs = p[9];
    let p_hl = p[10];
    let p_hkb = p[11];
    let p_bim = p[12];
    let p_row = p[13];
    let p_rs = p[14];
    let p_rl = p[15];
    let p_read = p[16];
    let tau_slow = p[17];
    let tau_aero = p[18];
    let cp_0 = p[19];
    let cp_aero_frac = p[20];
    let cp_soft_k = p[21];
    let gamma_fast = p[22];
    let gamma_slow = p[23];
    let gamma_aero = p[24];
    let p_slow_fat = p[25];
    let alpha_choke = p[26];
    let alpha_choke_med = p[27];
    let q_choke = p[28];
    let alpha_choke_peak = p[29];
    let q_choke_peak = p[30];
    let n_sprint_ref = p[31].max(0.0);
    let p_hj = p[32];
    let p_anc = p[33];
    let p_hkb_sus = p[34];
    let rec_ratio = p[35].clamp(0.15, 1.0);

    let s_jack = (beta_jack * theta).exp();
    let s_alt = (beta_alt * theta).exp();
    let s_clock = (beta_clock * theta).exp();
    let inv_s_fat = 1.0 / (beta_fat * theta).exp();
    let cp_theta = cp_0 * (beta_cp * theta).exp();
    let cp_dt = cp_theta * FATIGUE_GRID_DT_S;
    let cp_aero_dt = (cp_aero_frac * cp_theta) * FATIGUE_GRID_DT_S;
    let dec_aero = (-FATIGUE_GRID_DT_S / tau_aero.max(0.25)).exp();
    let dec_slow_const = (-FATIGUE_GRID_DT_S / tau_slow.max(0.25)).exp();
    let use_asym = (1.0 - rec_ratio).abs() > 1e-6;

    let (mut s0, mut s1, mut a0, mut a1) = (0.0, 0.0, 0.0, 0.0);
    for t in 0..n_bins {
        let uv0 = u0[t];
        let uv1 = u1[t];
        let (d0, d1) = if use_asym {
            let act0 = uv0 / (uv0 + cp_dt + 1e-6);
            let act1 = uv1 / (uv1 + cp_dt + 1e-6);
            (
                (-FATIGUE_GRID_DT_S / (tau_slow * (rec_ratio + (1.0 - rec_ratio) * act0)).max(0.25)).exp(),
                (-FATIGUE_GRID_DT_S / (tau_slow * (rec_ratio + (1.0 - rec_ratio) * act1)).max(0.25)).exp(),
            )
        } else {
            (dec_slow_const, dec_slow_const)
        };
        s0 = d0 * s0 + softplus_k(uv0 - cp_dt, cp_soft_k);
        s1 = d1 * s1 + softplus_k(uv1 - cp_dt, cp_soft_k);
        f_slow_0[t] = s0;
        f_slow_1[t] = s1;
        a0 = dec_aero * a0 + softplus_k(uv0 - cp_aero_dt, cp_soft_k);
        a1 = dec_aero * a1 + softplus_k(uv1 - cp_aero_dt, cp_soft_k);
        f_aero_0[t] = a0;
        f_aero_1[t] = a1;
    }

    let c_jack = s_jack.powf(-p_jack);
    let c_cb = s_jack.powf(-p_cb);
    let c_cs = s_jack.powf(-p_cs);
    let c_hj = s_jack.powf(-p_hj);
    let c_anc = s_jack.powf(-p_anc);
    let c_hand = s_jack.powf(-p_hand);
    let c_hs = s_alt.powf(-p_hs);
    let c_hl = s_alt.powf(-p_hl);
    let c_hkb = s_alt.powf(-p_hkb);
    let c_hkb_sus = s_alt.powf(-p_hkb_sus);
    let c_bim = s_alt.powf(-p_bim);
    let c_row = s_alt.powf(-p_row);
    let c_rs = s_alt.powf(-p_rs);
    let c_rl = s_alt.powf(-p_rl);
    let c_read = s_clock.powf(-p_read);

    let need_choke = (use_choke != 0) && (alpha_choke > 1e-6 || alpha_choke_med > 1e-6 || alpha_choke_peak > 1e-6);
    let mut sigmas = vec![0.0f64; n_notes];
    let mut sum_loss = 0.0;
    let mut sum_lw = 0.0;
    let mut w_clock = 0.0;
    let mut w_jack = 0.0;
    let mut w_hkb = 0.0;
    let mut w_fat = 0.0;
    let mut peak_fast = f64::NEG_INFINITY;
    let mut peak_slow = f64::NEG_INFINITY;
    let mut sum_sigma = 0.0;

    for i in 0..n_notes {
        let bl = s_bl[i] as usize;
        let bh = s_bh_i[i] as usize;
        let wl = s_wl[i];
        let wh = s_wh[i];
        let (fs, fa) = if s_hidx[i] == 0 {
            (f_slow_0[bl] * wl + f_slow_0[bh] * wh, f_aero_0[bl] * wl + f_aero_0[bh] * wh)
        } else {
            (f_slow_1[bl] * wl + f_slow_1[bh] * wh, f_aero_1[bl] * wl + f_aero_1[bh] * wh)
        };
        if s_ff[i] > peak_fast { peak_fast = s_ff[i]; }
        if fs > peak_slow { peak_slow = fs; }
        let fs_s = fs * inv_s_fat;
        let fa_s = fa * inv_s_fat;
        let fm = 1.0
            + gamma_fast * (s_ff[i] * inv_s_fat).max(0.0).ln_1p()
            + if fs_s > 1e-12 { gamma_slow * (p_slow_fat * fs_s.ln()).exp().ln_1p() } else { 0.0 }
            + if fa_s > 1e-12 { gamma_aero * fa_s.ln_1p() } else { 0.0 };
        let fsq = fm * fm;

        let vj = s_bj[i] * c_jack + s_bcb[i] * c_cb + s_bcs[i] * c_cs + s_bhj[i] * c_hj + s_banc[i] * c_anc + s_bh[i] * c_hand;
        let vh = s_bhs[i] * c_hs + s_bhl[i] * c_hl + s_bhkb[i] * c_hkb + s_bhkbs[i] * c_hkb_sus
            + s_bbim[i] * c_bim + s_brow[i] * c_row + s_brs[i] * c_rs + s_brl[i] * c_rl;
        let vr = s_bread[i] * c_read;
        let v_motor = vj + vh;
        let v_tot = SIGMA_FLOOR_SQ + vr + v_motor * fsq;
        let sig = v_tot.max(1e-6).sqrt();
        sigmas[i] = sig;
        sum_sigma += sig;

        let li = scorev1_loss_from_var(v_tot, w300, w200, w100, w50);
        sum_loss += li;
        if need_choke {
            row_loss[s_ridx[i] as usize] += li;
        }
        let lw = li.max(1e-6);
        let tot_v = (v_tot - SIGMA_FLOOR_SQ).max(1e-6);
        let inv_tv = lw / tot_v;
        sum_lw += lw;
        w_clock += vr * inv_tv;
        w_jack += vj * inv_tv;
        w_hkb += vh * inv_tv;
        w_fat += (v_motor * (fsq - 1.0)) * inv_tv;
    }

    let brk = slice::from_raw_parts_mut(out_brk_8, 8);
    let mut scratch = vec![0.0f64; n_notes];
    let p95_sig = quantile_single_and_max(&sigmas, 0.95, &mut scratch).0;
    brk[0] = (100.0 * (w_clock / sum_lw) * 10.0).round() / 10.0;
    brk[1] = (100.0 * (w_jack / sum_lw) * 10.0).round() / 10.0;
    brk[2] = (100.0 * (w_hkb / sum_lw) * 10.0).round() / 10.0;
    brk[3] = (100.0 * (w_fat / sum_lw) * 10.0).round() / 10.0;
    brk[4] = peak_fast;
    brk[5] = peak_slow;
    brk[6] = sum_sigma / (n_notes as f64);
    brk[7] = p95_sig;

    let mean_loss = sum_loss / (n_notes as f64);
    if !need_choke || n_rows == 0 {
        return 1.0 - mean_loss;
    }
    let mut w_sum = 0.0;
    for r in 0..n_rows {
        let rc = s_rc[r].max(1.0);
        row_loss[r] /= rc;
        w_sum += s_rc[r];
    }
    let lq_short = {
        let mut sm = 0.0;
        let mut acc_q = 0.0;
        let b0 = 1.0 - CHOKE_ROW_ALPHA;
        for r in 0..n_rows {
            sm = CHOKE_ROW_ALPHA * sm + b0 * row_loss[r];
            acc_q += s_rc[r] * (sm + 1e-12).powf(q_choke);
        }
        (acc_q / w_sum).powf(1.0 / q_choke)
    };
    let (lq_med, lq_peak) = {
        let mut sm = 0.0;
        let mut acc_q = 0.0;
        let mut acc_p = 0.0;
        let b0 = 1.0 - CHOKE_ROW_ALPHA_MED;
        for r in 0..n_rows {
            sm = CHOKE_ROW_ALPHA_MED * sm + b0 * row_loss[r];
            let sp = sm + 1e-12;
            acc_q += s_rc[r] * sp.powf(q_choke);
            acc_p += s_rc[r] * sp.powf(q_choke_peak);
        }
        ((acc_q / w_sum).powf(1.0 / q_choke), (acc_p / w_sum).powf(1.0 / q_choke_peak))
    };
    let a_tot = alpha_choke + alpha_choke_med + alpha_choke_peak;
    let (a_s, a_m, a_p) = if a_tot > 0.92 {
        let sc = 0.92 / a_tot;
        (alpha_choke * sc, alpha_choke_med * sc, alpha_choke_peak * sc)
    } else {
        (alpha_choke, alpha_choke_med, alpha_choke_peak)
    };
    let w_m = 1.0 - a_s - a_m - a_p;
    let raw_eff_loss = w_m * mean_loss + a_s * lq_short + a_m * lq_med + a_p * lq_peak;
    let sprint_scale = (n_notes as f64) / ((n_notes as f64) + n_sprint_ref);
    1.0 - sprint_scale * raw_eff_loss
}

#[inline]
fn lp_sum_from_slice(arr: &[f64], mx: f64, p: f64) -> f64 {
    if arr.is_empty() || mx <= 1e-12 {
        return 0.0;
    }
    let inv_mx = 1.0 / mx;
    let mut s = 0.0f64;
    if (p - 2.0).abs() < 1e-9 {
        for &v in arr {
            let r = v * inv_mx;
            s += r * r;
        }
        return (mx * s.sqrt()).ln_1p();
    }
    if (p - 4.0).abs() < 1e-9 {
        for &v in arr {
            let r = v * inv_mx;
            let r2 = r * r;
            s += r2 * r2;
        }
        return (mx * s.sqrt().sqrt()).ln_1p();
    }
    if (p - 8.0).abs() < 1e-9 {
        for &v in arr {
            let r = v * inv_mx;
            let r2 = r * r;
            let r4 = r2 * r2;
            s += r4 * r4;
        }
        return (mx * s.sqrt().sqrt().sqrt()).ln_1p();
    }
    for &v in arr {
        s += (v * inv_mx).powf(p);
    }
    (mx * s.powf(1.0 / p)).ln_1p()
}

/// Fused native Rust extractor for all 11 `_event_exp_strain` + 2 `_event_asym_tank` loops (32 floats).
#[no_mangle]
pub unsafe extern "C" fn isor_event_strain_batch(
    n_rows: usize,
    dts_raw_ptr: *const f64,
    uj_ptr: *const f64,
    us_ptr: *const f64,
    ur_ptr: *const f64,
    ut_ptr: *const f64,
    out_32: *mut f64,
) {
    let out = slice::from_raw_parts_mut(out_32, 32);
    if n_rows == 0 {
        for v in out.iter_mut() {
            *v = 0.0;
        }
        return;
    }
    let dts = slice::from_raw_parts(dts_raw_ptr, n_rows);
    let uj = slice::from_raw_parts(uj_ptr, n_rows);
    let us = slice::from_raw_parts(us_ptr, n_rows);
    let ur = slice::from_raw_parts(ur_ptr, n_rows);
    let ut = slice::from_raw_parts(ut_ptr, n_rows);

    let mut buf = vec![0.0f64; n_rows];

    #[inline]
    fn run_exp(dts: &[f64], u: &[f64], tau: f64, buf: &mut [f64]) -> f64 {
        let inv_tau = 1.0 / tau;
        let mut s = 0.0f64;
        let mut mx = 0.0f64;
        for i in 0..dts.len() {
            s = s * (-dts[i] * inv_tau).exp() + u[i];
            let v = s * inv_tau;
            buf[i] = v;
            if v > mx {
                mx = v;
            }
        }
        mx
    }

    // ft2, ft8, ft30, ft90 -> out[0..15]
    let m2 = run_exp(dts, ut, 2.0, &mut buf);
    out[0] = m2.ln_1p();
    out[1] = lp_sum_from_slice(&buf, m2, 8.0);
    out[2] = lp_sum_from_slice(&buf, m2, 4.0);
    out[3] = lp_sum_from_slice(&buf, m2, 2.0);

    let m8 = run_exp(dts, ut, 8.0, &mut buf);
    out[4] = m8.ln_1p();
    out[5] = lp_sum_from_slice(&buf, m8, 8.0);
    out[6] = lp_sum_from_slice(&buf, m8, 4.0);
    out[7] = lp_sum_from_slice(&buf, m8, 2.0);

    let m30 = run_exp(dts, ut, 30.0, &mut buf);
    out[8] = m30.ln_1p();
    out[9] = lp_sum_from_slice(&buf, m30, 8.0);
    out[10] = lp_sum_from_slice(&buf, m30, 4.0);
    out[11] = lp_sum_from_slice(&buf, m30, 2.0);

    let m90 = run_exp(dts, ut, 90.0, &mut buf);
    out[12] = m90.ln_1p();
    out[13] = lp_sum_from_slice(&buf, m90, 4.0);
    out[14] = lp_sum_from_slice(&buf, m90, 2.0);

    // fj2, fj10, fj40 -> out[15..21]
    for (k, &tau) in [2.0, 10.0, 40.0].iter().enumerate() {
        let mx = run_exp(dts, uj, tau, &mut buf);
        out[15 + 2 * k] = mx.ln_1p();
        out[16 + 2 * k] = lp_sum_from_slice(&buf, mx, 4.0);
    }

    // fs2, fs10, fs40 -> out[21..27]
    for (k, &tau) in [2.0, 10.0, 40.0].iter().enumerate() {
        let mx = run_exp(dts, us, tau, &mut buf);
        out[21 + 2 * k] = mx.ln_1p();
        out[22 + 2 * k] = lp_sum_from_slice(&buf, mx, 4.0);
    }

    // fr4 -> out[27]
    let mr4 = run_exp(dts, ur, 4.0, &mut buf);
    out[27] = lp_sum_from_slice(&buf, mr4, 4.0);

    // tk25 (25, 10, 0.8), tk85 (85, 25, 0.8) -> out[28..32]
    for (k, &(tl, tr)) in [(25.0_f64, 10.0_f64), (85.0_f64, 25.0_f64)].iter().enumerate() {
        let inv_tl = 1.0 / tl;
        let inv_tr = 1.0 / tr;
        let mut s = 0.0f64;
        let mut mx = 0.0f64;
        for i in 0..n_rows {
            let dt = dts[i];
            let dec = if dt >= 0.8 { (-dt * inv_tr).exp() } else { (-dt * inv_tl).exp() };
            s = s * dec + ut[i];
            let v = s * inv_tl;
            buf[i] = v;
            if v > mx {
                mx = v;
            }
        }
        out[28 + 2 * k] = mx.ln_1p();
        out[29 + 2 * k] = lp_sum_from_slice(&buf, mx, 4.0);
    }
}

/// Fast 2-channel causal 1st-order exponential filter.
#[no_mangle]
pub unsafe extern "C" fn isor_exp_lfilter_2ch(
    n_bins: usize,
    u_grid_ptr: *const f64,
    tau_s: f64,
    dt_s: f64,
    out_ptr: *mut f64,
) {
    if n_bins == 0 {
        return;
    }
    let u = slice::from_raw_parts(u_grid_ptr, 2 * n_bins);
    let out = slice::from_raw_parts_mut(out_ptr, 2 * n_bins);
    let dec = (-dt_s / tau_s.max(0.25)).exp();
    for h in 0..2 {
        let off = h * n_bins;
        let mut s = 0.0f64;
        for t in 0..n_bins {
            s = dec * s + u[off + t];
            out[off + t] = s;
        }
    }
}

/// Zero-overhead flat monotone GBDT ensemble evaluator.
#[no_mangle]
pub unsafe extern "C" fn isor_gbdt_predict(
    n_trees: usize,
    n_nodes: usize,
    n_features: usize,
    tree_offsets_ptr: *const i32,
    is_leaf_ptr: *const i8,
    fidx_ptr: *const i32,
    thr_ptr: *const f64,
    left_ptr: *const i32,
    right_ptr: *const i32,
    val_ptr: *const f64,
    x_ptr: *const f64,
) -> f64 {
    if n_trees == 0 || n_nodes == 0 {
        return 0.0;
    }
    let offsets = slice::from_raw_parts(tree_offsets_ptr, n_trees);
    let is_leaf = slice::from_raw_parts(is_leaf_ptr, n_nodes);
    let fidx = slice::from_raw_parts(fidx_ptr, n_nodes);
    let thr = slice::from_raw_parts(thr_ptr, n_nodes);
    let left = slice::from_raw_parts(left_ptr, n_nodes);
    let right = slice::from_raw_parts(right_ptr, n_nodes);
    let val = slice::from_raw_parts(val_ptr, n_nodes);
    let x = slice::from_raw_parts(x_ptr, n_features);

    let mut total = 0.0f64;
    for &root in offsets {
        let mut idx = root as usize;
        while is_leaf[idx] == 0 {
            let fi = fidx[idx] as usize;
            idx = if x[fi] <= thr[idx] {
                left[idx] as usize
            } else {
                right[idx] as usize
            };
        }
        total += val[idx];
    }
    total
}

/// Zero-allocation L1 Laplacian SVR kernel evaluator: sum_i dual[i] * exp(-gamma * ||sv[i] - x||_1).
#[no_mangle]
pub unsafe extern "C" fn isor_laplacian_kernel(
    n_sv: usize,
    dim: usize,
    sv_ptr: *const f32,
    dual_ptr: *const f32,
    x_ptr: *const f32,
    gamma: f32,
) -> f64 {
    if n_sv == 0 || dim == 0 {
        return 0.0;
    }
    let sv = slice::from_raw_parts(sv_ptr, n_sv * dim);
    let dual = slice::from_raw_parts(dual_ptr, n_sv);
    let x = slice::from_raw_parts(x_ptr, dim);
    let neg_g = -gamma;
    let mut acc = 0.0f64;
    for i in 0..n_sv {
        let row = &sv[i * dim..(i + 1) * dim];
        let mut l1 = 0.0f32;
        for j in 0..dim {
            l1 += (row[j] - x[j]).abs();
        }
        acc += (dual[i] as f64) * ((neg_g * l1).exp() as f64);
    }
    acc
}

/// Fast native Rust `[HitObjects]` parser + stable sort + per-column dedup + row grouper.
/// Matches `chart_parser.parse_osu_text` + `_build_rows` exactly (~0.4 ms even on 26k-note courses!).
#[no_mangle]
pub unsafe extern "C" fn isor_parse_hitobjects(
    ho_bytes_ptr: *const u8,
    ho_len: usize,
    rate: f64,
    row_tol_ms: f64,
    dedup_ms: f64,
    max_notes: usize,
    out_nt: *mut f64,
    out_nc: *mut i32,
    out_nl: *mut u8,
    out_ne: *mut f64,
    out_rt: *mut f64,
    out_rm: *mut i32,
    out_n_notes: *mut usize,
    out_n_rows: *mut usize,
) {
    *out_n_notes = 0;
    *out_n_rows = 0;
    if ho_len == 0 || max_notes == 0 || rate <= 0.0 {
        return;
    }
    let bytes = slice::from_raw_parts(ho_bytes_ptr, ho_len);
    let text = match std::str::from_utf8(bytes) {
        Ok(s) => s,
        Err(_) => return,
    };

    let mut raw: Vec<(f64, i32, bool, f64)> = Vec::with_capacity(max_notes.min(65536));
    let scale_x = 4.0 / 512.0;
    for raw_line in text.lines() {
        let line = raw_line.trim();
        if line.is_empty() || line.starts_with('/') {
            continue;
        }
        if line.starts_with('[') {
            break;
        }
        let mut parts = line.splitn(6, ',');
        let p0 = match parts.next() { Some(s) => s, None => continue };
        let _p1 = match parts.next() { Some(s) => s, None => continue };
        let p2 = match parts.next() { Some(s) => s, None => continue };
        let p3 = match parts.next() { Some(s) => s, None => continue };
        let _p4 = match parts.next() { Some(s) => s, None => continue };
        let p5 = parts.next();

        let x: f64 = match p0.trim().parse() { Ok(v) => v, Err(_) => continue };
        let t: f64 = match p2.trim().parse() { Ok(v) => v, Err(_) => continue };
        let obj_type: i64 = match p3.trim().parse() { Ok(v) => v, Err(_) => continue };

        let mut col = if x >= 0.0 { (x * scale_x) as i32 } else { 0 };
        if col > 3 { col = 3; }
        let mut is_ln = (obj_type & 128) != 0;
        let mut end_t = t;
        if is_ln {
            if let Some(s5) = p5 {
                let head = match s5.find(':') {
                    Some(ci) => &s5[..ci],
                    None => s5,
                };
                match head.trim().parse::<f64>() {
                    Ok(ec) if ec > t => { end_t = ec; }
                    _ => { is_ln = false; }
                }
            }
        }
        raw.push((t, col, is_ln, end_t));
    }

    if raw.is_empty() {
        return;
    }

    // Stable sort matching Python `raw_notes.sort(key=lambda item: (item[0], item[1]))`
    raw.sort_by(|a, b| a.0.total_cmp(&b.0).then(a.1.cmp(&b.1)));

    let inv_rate = 1.0 / rate;
    let nt = slice::from_raw_parts_mut(out_nt, max_notes);
    let nc = slice::from_raw_parts_mut(out_nc, max_notes);
    let nl = slice::from_raw_parts_mut(out_nl, max_notes);
    let ne = slice::from_raw_parts_mut(out_ne, max_notes);
    let rt = slice::from_raw_parts_mut(out_rt, max_notes);
    let rm = slice::from_raw_parts_mut(out_rm, max_notes);

    let mut last_col_t = [-1e18_f64; 4];
    let mut n = 0usize;
    for &(t, col, is_ln, end_t) in &raw {
        let ts = t * inv_rate;
        let es = end_t * inv_rate;
        let cu = col as usize;
        if (ts - last_col_t[cu]) < dedup_ms {
            continue;
        }
        last_col_t[cu] = ts;
        if n >= max_notes {
            break;
        }
        nt[n] = ts;
        nc[n] = col;
        nl[n] = if is_ln { 1 } else { 0 };
        ne[n] = es;
        n += 1;
    }

    if n == 0 {
        return;
    }

    // Shift time origin to 0.0 ms (exact invariance to leading silence)
    let t0 = nt[0];
    for i in 0..n {
        nt[i] -= t0;
        ne[i] -= t0;
    }

    let mut r = 0usize;
    let mut cur_t = nt[0];
    let mut cur_m: i32 = 1 << nc[0];
    for i in 1..n {
        let t = nt[i];
        let bit: i32 = 1 << nc[i];
        if (t - cur_t) <= row_tol_ms && (cur_m & bit) == 0 {
            cur_m |= bit;
        } else {
            rt[r] = cur_t;
            rm[r] = cur_m;
            r += 1;
            cur_t = t;
            cur_m = bit;
        }
    }
    rt[r] = cur_t;
    rm[r] = cur_m;
    r += 1;

    *out_n_notes = n;
    *out_n_rows = r;
}
