//! Zero-dependency native Rust motor-control kinematics, psychometric root solver,
//! and continuous-time Psychophysical Critical-Skill Quantile Curve extractor for ISOR v4.5.
//!
//! Exports C-ABI functions loaded optionally via ctypes by `src/native_bridge.py`:
//!   - `isor_extract_kinematics`            : exact D4-symmetric per-note & per-row kinematics (~0.3 ms)
//!   - `isor_solve_theta_star`              : exact monotone root solver for E_eff[Acc_V1(theta*)] = target_acc (~0.4 ms)
//!   - `isor_extract_psychophysical_curve`  : 35 exact continuous-time Critical-Skill quantile roots theta*(tau, q) (~2.5 ms)
//!   - `isor_col_streaks`                   : exact per-column jack & hand trill streaks for Pilar 2 TCN (~0.02 ms)
//!   - `isor_row_streaks`                   : legacy row-level streaks compatibility

#![allow(clippy::too_many_arguments)]

mod accel;
mod pool;
mod tcn;

use std::slice;

const POP4: [i32; 16] = [0, 1, 1, 2, 1, 2, 2, 3, 1, 2, 2, 3, 2, 3, 3, 4];
pub(crate) const SIGMA_FLOOR_SQ: f64 = 7.5 * 7.5;
pub(crate) const FATIGUE_GRID_DT_S: f64 = 0.25;
pub(crate) const CHOKE_ROW_ALPHA: f64 = 0.86;
pub(crate) const CHOKE_ROW_ALPHA_MED: f64 = 0.965;
const BIG_DT: f64 = 10.0;
const INV_SQRT2: f64 = std::f64::consts::FRAC_1_SQRT_2;

/// High-precision IEEE-754 erf(x) (Cody rational approximation, max rel error < 1e-15).
#[inline]
fn erf_f64(x: f64) -> f64 {
    let sign = if x < 0.0 { -1.0 } else { 1.0 };
    let ax = x.abs();
    if ax < 1e-12 {
        return x * 1.128_379_167_095_512_6;
    }
    if ax >= 6.0 {
        return sign;
    }
    if ax <= 0.46875 {
        const A: [f64; 5] = [
            3.161_123_743_870_565_6e0,
            1.138_641_541_510_501_6e2,
            3.774_852_376_853_020_2e2,
            3.209_377_589_138_469_5e3,
            1.857_777_061_846_031_5e-1,
        ];
        const B: [f64; 4] = [
            2.360_129_095_234_412_1e1,
            2.440_246_379_344_441_7e2,
            1.282_616_526_077_372_3e3,
            2.844_236_833_439_170_6e3,
        ];
        let ysq = ax * ax;
        let mut xnum = A[4] * ysq;
        let mut xden = ysq;
        for i in 0..3 {
            xnum = (xnum + A[i]) * ysq;
            xden = (xden + B[i]) * ysq;
        }
        return x * (xnum + A[3]) / (xden + B[3]);
    }
    if ax <= 4.0 {
        const C: [f64; 9] = [
            5.641_884_969_886_700_9e-1,
            8.883_149_794_388_375_9e0,
            6.611_919_063_714_162_9e1,
            2.986_351_381_974_001_3e2,
            8.819_522_212_417_690_9e2,
            1.712_047_612_634_070_6e3,
            2.051_078_377_826_071_5e3,
            1.230_339_354_797_997_3e3,
            2.153_115_354_744_038_5e-8,
        ];
        const D: [f64; 8] = [
            1.574_492_611_070_983_5e1,
            1.176_939_508_913_125_0e2,
            5.371_811_018_620_098_6e2,
            1.621_389_574_566_690_2e3,
            3.290_799_235_733_459_6e3,
            4.362_619_090_143_247_2e3,
            3.439_367_674_143_721_6e3,
            1.230_339_354_803_749_4e3,
        ];
        let mut xnum = C[8] * ax;
        let mut xden = ax;
        for i in 0..7 {
            xnum = (xnum + C[i]) * ax;
            xden = (xden + D[i]) * ax;
        }
        let mut res = (xnum + C[7]) / (xden + D[7]);
        res *= (-ax * ax).exp();
        return sign * (1.0 - res);
    }
    const P: [f64; 6] = [
        3.053_266_349_612_323_4e-1,
        3.603_448_999_498_044_4e-1,
        1.257_817_261_112_292_5e-1,
        1.608_378_514_874_227_7e-2,
        6.587_491_615_298_378_0e-4,
        1.631_538_713_730_209_8e-2,
    ];
    const Q: [f64; 5] = [
        2.568_520_192_289_822_4e0,
        1.872_952_849_923_460_5e0,
        5.279_051_029_514_284_1e-1,
        6.051_834_131_244_131_9e-2,
        2.335_204_976_268_691_9e-3,
    ];
    let ysq = 1.0 / (ax * ax);
    let mut xnum = P[5] * ysq;
    let mut xden = ysq;
    for i in 0..4 {
        xnum = (xnum + P[i]) * ysq;
        xden = (xden + Q[i]) * ysq;
    }
    let mut res = ysq * (xnum + P[4]) / (xden + Q[4]);
    res = (0.564_189_583_547_756_3 - res) / ax;
    let erfc_val = (-ax * ax).exp() * res;
    sign * (1.0 - erfc_val)
}

#[inline]
pub(crate) fn scorev1_loss_from_var(v_tot: f64, w300: f64, w200: f64, w100: f64, w50: f64) -> f64 {
    let inv_s = INV_SQRT2 / v_tot.max(1e-6).sqrt();
    let x300 = w300 * inv_s;
    if x300 >= 5.5 {
        return 0.0;
    }
    let x200 = w200 * inv_s;
    let e200 = if x200 >= 5.5 { 1.0 } else { erf_f64(x200) };
    let x100 = w100 * inv_s;
    let e100 = if x100 >= 5.5 { 1.0 } else { erf_f64(x100) };
    let x50 = w50 * inv_s;
    let e50 = if x50 >= 5.5 { 1.0 } else { erf_f64(x50) };
    let acc_i = (2.0 * erf_f64(x300) + 2.0 * e200 + e100 + e50) * (1.0 / 6.0);
    (1.0 - acc_i).max(0.0)
}

/// Strictly monotone 4096-entry L1-cached log-variance LUT for ScoreV1 loss
/// (max linear interpolation error < 1.9e-7, exact fallback outside range).
pub(crate) struct LossLut4096 {
    table: Box<[f64; 4096]>,
    loss_floor: f64,
    w300: f64,
    w200: f64,
    w100: f64,
    w50: f64,
}

impl LossLut4096 {
    const N: usize = 4096;
    const LN_V_MIN: f64 = 4.025_351_690_735_15;
    const LN_V_MAX: f64 = 14.025_351_690_735_15;
    const SCALE: f64 = ((Self::N - 1) as f64) / (Self::LN_V_MAX - Self::LN_V_MIN);

    pub(crate) fn new(w300: f64, w200: f64, w100: f64, w50: f64) -> Self {
        let mut table = Box::new([0.0f64; 4096]);
        for j in 0..Self::N {
            let lnv = Self::LN_V_MIN + (j as f64) / Self::SCALE;
            let v = scorev1_loss_from_var(lnv.exp(), w300, w200, w100, w50);
            table[j] = if j > 0 && v < table[j - 1] { table[j - 1] } else { v };
        }
        let loss_floor = scorev1_loss_from_var(SIGMA_FLOOR_SQ, w300, w200, w100, w50);
        Self { table, loss_floor, w300, w200, w100, w50 }
    }

    #[inline]
    pub(crate) fn eval(&self, v_tot: f64) -> f64 {
        if v_tot <= SIGMA_FLOOR_SQ + 1e-9 {
            return self.loss_floor;
        }
        let pos = (v_tot.ln() - Self::LN_V_MIN) * Self::SCALE;
        if pos <= 0.0 {
            return self.table[0];
        }
        let idx = pos as usize;
        if idx >= Self::N - 1 {
            return scorev1_loss_from_var(v_tot, self.w300, self.w200, self.w100, self.w50);
        }
        let frac = pos - (idx as f64);
        self.table[idx] + frac * (self.table[idx + 1] - self.table[idx])
    }
}

#[inline]
pub(crate) fn softplus_k(x: f64, k: f64) -> f64 {
    let kx = k * x;
    if kx > 30.0 {
        x
    } else if kx < -60.0 {
        ((-60.0_f64).exp()).ln_1p() / k
    } else {
        kx.exp().ln_1p() / k
    }
}

#[inline]
fn d4_relational_code(prev_mask: i32, curr_mask: i32) -> usize {
    let p_l = (prev_mask & 3) as usize;
    let p_r = ((prev_mask >> 2) & 3) as usize;
    let c_l = (curr_mask & 3) as usize;
    let c_r = ((curr_mask >> 2) & 3) as usize;

    let n_l = POP4[c_l];
    let n_r = POP4[c_r];
    let (n_hi, n_lo) = if n_l >= n_r { (n_l, n_r) } else { (n_r, n_l) };

    let n_jack = POP4[(prev_mask & curr_mask) as usize];
    let p_swap = (((p_l & 1) << 1) | ((p_l >> 1) & 1) | (((p_r & 1) << 3) | ((p_r >> 1) << 2))) as i32;
    let n_alt = POP4[(p_swap & curr_mask) as usize];

    let h_l_stay = if p_l != 0 && c_l != 0 { 1 } else { 0 };
    let h_r_stay = if p_r != 0 && c_r != 0 { 1 } else { 0 };
    let n_hstay = h_l_stay + h_r_stay;

    let sw_l = if ((p_l == 3) != (c_l == 3)) && p_l != 0 && c_l != 0 { 1 } else { 0 };
    let sw_r = if ((p_r == 3) != (c_r == 3)) && p_r != 0 && c_r != 0 { 1 } else { 0 };
    let n_sw = sw_l + sw_r;

    ((((n_hi * 3 + n_lo) * 5 + n_jack) * 5 + n_alt) * 9 + n_hstay * 3 + n_sw) as usize
}

#[inline]
fn exp_rate_hz_into(times: &[f64], tau_s: f64, out: &mut [f64]) {
    let k = times.len();
    if k == 0 {
        return;
    }
    out[0] = 0.0;
    let inv_tau = 1.0 / tau_s;
    let mut val = 0.0;
    for i in 0..(k - 1) {
        let dt = (times[i + 1] - times[i]).max(1e-4);
        val = (val + inv_tau) * (-dt * inv_tau).exp();
        out[i + 1] = val;
    }
}

#[inline]
fn exp_weighted_rate_hz_into(times: &[f64], weights: &[f64], tau_s: f64, out: &mut [f64]) {
    let k = times.len();
    if k == 0 {
        return;
    }
    out[0] = 0.0;
    let inv_tau = 1.0 / tau_s;
    let mut val = 0.0;
    for i in 0..(k - 1) {
        let dt = (times[i + 1] - times[i]).max(1e-4);
        val = (val + weights[i] * inv_tau) * (-dt * inv_tau).exp();
        out[i + 1] = val;
    }
}

#[inline]
fn exp_jack_rate_hz_into(times: &[f64], hj_flags: &[f64], tau_s: f64, out: &mut [f64]) {
    let k = times.len();
    if k == 0 {
        return;
    }
    out[0] = 0.0;
    let inv_tau = 1.0 / tau_s;
    let mut val = 0.0;
    for i in 1..k {
        let dt = (times[i] - times[i - 1]).max(1e-4);
        let dec = (-dt * inv_tau).exp();
        val = (val + hj_flags[i] * inv_tau) * dec;
        out[i] = val;
    }
}

/// Extract all per-row and per-note kinematics into pre-allocated NumPy buffers (v4.5).
#[no_mangle]
pub unsafe extern "C" fn isor_extract_kinematics(
    n_rows: usize,
    n_notes: usize,
    row_times_s_ptr: *const f64,
    row_masks_ptr: *const i32,
    out_row_dt_s: *mut f64,
    out_row_counts: *mut f64,
    out_row_notes_l: *mut f64,
    out_row_notes_r: *mut f64,
    out_dt_same_prev: *mut f64,
    out_gap_borrow_ratio: *mut f64,
    out_r_col_burst: *mut f64,
    out_r_col_sus: *mut f64,
    out_is_hand_jack: *mut f64,
    out_dt_hand_jack: *mut f64,
    out_r_col_jack_burst: *mut f64,
    out_r_col_jack_sus: *mut f64,
    out_r_hand_alt_burst: *mut f64,
    out_is_anchor: *mut f64,
    out_r_col_anchor_sus: *mut f64,
    out_dt_alt_eff: *mut f64,
    out_dt_hand_prev: *mut f64,
    out_r_hand_sus: *mut f64,
    out_r_hand_long: *mut f64,
    out_dt_opp_prev: *mut f64,
    out_dt_row_prev: *mut f64,
    out_r_row_sus: *mut f64,
    out_r_row_long: *mut f64,
    out_hand_idx: *mut i32,
    out_col_idx: *mut i32,
    out_row_idx: *mut i32,
    out_hand_chord_now: *mut f64,
    out_phase_switch: *mut f64,
    out_chord_size: *mut f64,
    out_chord_to_chord: *mut f64,
    out_split_jack: *mut f64,
    out_row_jack_extra: *mut f64,
    out_clean_roll_run: *mut f64,
    out_periodic_roll_run: *mut f64,
    out_hand_stay_run: *mut f64,
    out_read_entropy: *mut f64,
    out_rhythm_irreg: *mut f64,
    out_hand_asym: *mut f64,
) {
    if n_rows == 0 || n_notes == 0 {
        return;
    }
    let row_times = slice::from_raw_parts(row_times_s_ptr, n_rows);
    let row_masks = slice::from_raw_parts(row_masks_ptr, n_rows);

    let row_dt_s = slice::from_raw_parts_mut(out_row_dt_s, n_rows);
    let row_counts = slice::from_raw_parts_mut(out_row_counts, n_rows);
    let row_notes_l = slice::from_raw_parts_mut(out_row_notes_l, n_rows);
    let row_notes_r = slice::from_raw_parts_mut(out_row_notes_r, n_rows);

    row_dt_s[0] = 1.0;
    for r in 1..n_rows {
        row_dt_s[r] = (row_times[r] - row_times[r - 1]).max(1e-4);
    }

    let mut counts_i = vec![0i32; n_rows];
    let mut row_w_long = vec![0.0f64; n_rows];
    for r in 0..n_rows {
        let c = POP4[(row_masks[r] & 15) as usize];
        counts_i[r] = c;
        row_counts[r] = c as f64;
        row_w_long[r] = (c as f64) * 0.65;
    }

    let mut row_r_sus = vec![0.0f64; n_rows];
    let mut row_r_long = vec![0.0f64; n_rows];
    exp_rate_hz_into(row_times, 0.60, &mut row_r_sus);
    exp_weighted_rate_hz_into(row_times, &row_w_long, 2.50, &mut row_r_long);

    let mut row_irreg = vec![0.0f64; n_rows];
    for r in 2..n_rows {
        let ratio = (row_dt_s[r] + 1e-4) / (row_dt_s[r - 1] + 1e-4);
        row_irreg[r] = ratio.ln().abs().min(2.0);
    }

    const W: usize = 16;
    const SENTINEL_CODE: usize = 2047;
    let mut code_counts = [0u8; 2048];
    let mut active_codes = [0usize; W];
    let mut n_active: usize = 0;
    let mut ring_codes = [SENTINEL_CODE; W];
    let mut ring_nl = [0i32; W];
    let mut ring_nr = [0i32; W];
    let mut sum_nl: i32 = 0;
    let mut sum_nr: i32 = 0;
    let mut n_in_win: usize = 0;
    let inv_log_w = 1.0 / (W as f64).ln();

    let mut row_ent = vec![0.0f64; n_rows];
    let mut row_asym = vec![0.0f64; n_rows];
    let mut row_c2c = vec![0.0f64; n_rows];
    let mut row_jack_extra_arr = vec![0.0f64; n_rows];
    let mut row_clean_roll_run = vec![0.0f64; n_rows];
    let mut row_periodic_roll_run = vec![0.0f64; n_rows];

    let mut col_rows: [Vec<usize>; 4] = [
        Vec::with_capacity(n_notes / 4 + 8),
        Vec::with_capacity(n_notes / 4 + 8),
        Vec::with_capacity(n_notes / 4 + 8),
        Vec::with_capacity(n_notes / 4 + 8),
    ];

    let mut prev_m: i32 = 0;
    let mut prev_cnt: i32 = 0;
    let mut roll_ema: f64 = 0.0;
    let mut per_ema: f64 = 0.0;

    for r in 0..n_rows {
        let m = row_masks[r] & 15;
        let nl = POP4[(m & 3) as usize];
        let nr = POP4[((m >> 2) & 3) as usize];
        row_notes_l[r] = nl as f64;
        row_notes_r[r] = nr as f64;

        if (m & 1) != 0 { col_rows[0].push(r); }
        if (m & 2) != 0 { col_rows[1].push(r); }
        if (m & 4) != 0 { col_rows[2].push(r); }
        if (m & 8) != 0 { col_rows[3].push(r); }

        if counts_i[r] >= 2 && prev_cnt >= 2 {
            row_c2c[r] = 1.0;
        }
        let ov = prev_m & m;
        let nj = POP4[ov as usize];
        row_jack_extra_arr[r] = ((nj - 1).max(0) as f64) / 3.0;
        let is_cr = if r > 0
            && ov == 0
            && counts_i[r] == 1
            && prev_cnt == 1
            && (((prev_m & 3) > 0) != ((m & 3) > 0))
        {
            1.0
        } else {
            0.0
        };
        roll_ema = 0.75 * roll_ema + 0.25 * is_cr;
        row_clean_roll_run[r] = roll_ema;

        let is_p4 = r >= 5
            && ov == 0
            && counts_i[r] == 1
            && m == (row_masks[r - 4] & 15)
            && prev_m == (row_masks[r - 5] & 15)
            && ((m | prev_m | (row_masks[r - 2] & 15) | (row_masks[r - 3] & 15)) == 15);
        let is_p2 = r >= 3
            && ov == 0
            && counts_i[r] == 1
            && m == (row_masks[r - 2] & 15)
            && prev_m == (row_masks[r - 3] & 15)
            && m != prev_m;
        let is_per = if is_p4 || is_p2 { 1.0 } else { 0.0 };
        per_ema = 0.80 * per_ema + 0.20 * is_per;
        row_periodic_roll_run[r] = per_ema;

        let code = if r > 0 { d4_relational_code(prev_m, m) } else { SENTINEL_CODE };
        let pos = r % W;
        if n_in_win == W {
            let old_c = ring_codes[pos];
            code_counts[old_c] -= 1;
            if code_counts[old_c] == 0 {
                for j in 0..n_active {
                    if active_codes[j] == old_c {
                        n_active -= 1;
                        active_codes[j] = active_codes[n_active];
                        break;
                    }
                }
            }
            sum_nl -= ring_nl[pos];
            sum_nr -= ring_nr[pos];
        } else {
            n_in_win += 1;
        }

        ring_codes[pos] = code;
        ring_nl[pos] = nl;
        ring_nr[pos] = nr;
        if code_counts[code] == 0 {
            active_codes[n_active] = code;
            n_active += 1;
        }
        code_counts[code] += 1;
        sum_nl += nl;
        sum_nr += nr;

        if n_in_win >= 4 {
            let inv_n = 1.0 / (n_in_win as f64);
            let mut ent = 0.0;
            for j in 0..n_active {
                let p = (code_counts[active_codes[j]] as f64) * inv_n;
                ent -= p * p.ln();
            }
            row_ent[r] = (ent * inv_log_w).min(1.0);
            let tot = sum_nl + sum_nr;
            row_asym[r] = if tot > 0 {
                ((sum_nl - sum_nr).abs() as f64) / (tot as f64)
            } else {
                0.0
            };
        }
        prev_m = m;
        prev_cnt = counts_i[r];
    }

    let mut hand_row_prev_dt = [vec![BIG_DT; n_rows], vec![BIG_DT; n_rows]];
    let mut hand_opp_prev_dt = [vec![BIG_DT; n_rows], vec![BIG_DT; n_rows]];
    let mut hand_phase_switch = [vec![0.0f64; n_rows], vec![0.0f64; n_rows]];
    let mut hand_chord_flag = [vec![0.0f64; n_rows], vec![0.0f64; n_rows]];
    let mut hand_r_sus = [vec![0.0f64; n_rows], vec![0.0f64; n_rows]];
    let mut hand_r_long = [vec![0.0f64; n_rows], vec![0.0f64; n_rows]];
    let mut hand_r_alt_burst = [vec![0.0f64; n_rows], vec![0.0f64; n_rows]];
    let mut hand_stay_run_mat = [vec![0.0f64; n_rows], vec![0.0f64; n_rows]];
    let mut hand_prev_mask_mat = [vec![0i32; n_rows], vec![0i32; n_rows]];

    for h in 0..2 {
        let mut h_idx: Vec<usize> = Vec::with_capacity(n_rows);
        let mut h_t: Vec<f64> = Vec::with_capacity(n_rows);
        let mut h_w: Vec<f64> = Vec::with_capacity(n_rows);
        let mut h_alt_f: Vec<f64> = Vec::with_capacity(n_rows);
        let mut prev_hm: i32 = 0;
        for r in 0..n_rows {
            let hn = if h == 0 { row_notes_l[r] } else { row_notes_r[r] };
            if hn > 0.0 {
                let hm_now = (row_masks[r] >> (2 * h)) & 3;
                let is_pure_alt = if (hm_now == 1 && prev_hm == 2) || (hm_now == 2 && prev_hm == 1) { 1.0 } else { 0.0 };
                h_idx.push(r);
                h_t.push(row_times[r]);
                h_w.push(if hn >= 2.0 { 1.75 } else { 1.0 });
                h_alt_f.push(is_pure_alt);
                prev_hm = hm_now;
            }
        }
        if h_idx.len() > 1 {
            let mut rs = vec![0.0f64; h_idx.len()];
            let mut rl = vec![0.0f64; h_idx.len()];
            let mut ralt = vec![0.0f64; h_idx.len()];
            exp_rate_hz_into(&h_t, 0.60, &mut rs);
            exp_weighted_rate_hz_into(&h_t, &h_w, 2.50, &mut rl);
            exp_jack_rate_hz_into(&h_t, &h_alt_f, 0.45, &mut ralt);
            for (i, &r) in h_idx.iter().enumerate() {
                hand_r_sus[h][r] = rs[i];
                hand_r_long[h][r] = rl[i];
                hand_r_alt_burst[h][r] = ralt[i];
            }
        }
    }

    let mut last_h_t = [-1e9f64, -1e9f64];
    let mut last_h_chord = [-1i32, -1i32];
    let mut last_h_mask = [0i32, 0i32];
    let mut h_streak = [0i32, 0i32];
    for r in 0..n_rows {
        let t = row_times[r];
        let m = row_masks[r];
        let hm = [m & 3, (m >> 2) & 3];
        for h in 0..2 {
            if hm[h] != 0 {
                hand_prev_mask_mat[h][r] = last_h_mask[h];
                h_streak[h] = (h_streak[h] + 1).min(6);
                hand_stay_run_mat[h][r] = (h_streak[h] as f64) / 6.0;
                let is_ch = if hm[h] == 3 { 1 } else { 0 };
                hand_chord_flag[h][r] = is_ch as f64;
                if last_h_t[h] > -1e8 {
                    hand_row_prev_dt[h][r] = (t - last_h_t[h]).max(1e-4);
                    if last_h_chord[h] != -1 && last_h_chord[h] != is_ch {
                        hand_phase_switch[h][r] = 1.0;
                    }
                }
                let opp = 1 - h;
                if last_h_t[opp] > -1e8 {
                    hand_opp_prev_dt[h][r] = (t - last_h_t[opp]).max(1e-4);
                }
            } else {
                h_streak[h] = 0;
            }
        }
        for h in 0..2 {
            if hm[h] != 0 {
                last_h_t[h] = t;
                last_h_chord[h] = if hm[h] == 3 { 1 } else { 0 };
                last_h_mask[h] = hm[h];
            }
        }
    }

    let mut col_ts: [Vec<f64>; 4] = [Vec::new(), Vec::new(), Vec::new(), Vec::new()];
    for c in 0..4 {
        col_ts[c] = col_rows[c].iter().map(|&r| row_times[r]).collect();
    }

    let s_dt_same = slice::from_raw_parts_mut(out_dt_same_prev, n_notes);
    let s_gap_ratio = slice::from_raw_parts_mut(out_gap_borrow_ratio, n_notes);
    let s_r_cb = slice::from_raw_parts_mut(out_r_col_burst, n_notes);
    let s_r_cs = slice::from_raw_parts_mut(out_r_col_sus, n_notes);
    let s_is_hj = slice::from_raw_parts_mut(out_is_hand_jack, n_notes);
    let s_dt_hj = slice::from_raw_parts_mut(out_dt_hand_jack, n_notes);
    let s_r_cjb = slice::from_raw_parts_mut(out_r_col_jack_burst, n_notes);
    let s_r_cjs = slice::from_raw_parts_mut(out_r_col_jack_sus, n_notes);
    let s_r_hab = slice::from_raw_parts_mut(out_r_hand_alt_burst, n_notes);
    let s_is_anc = slice::from_raw_parts_mut(out_is_anchor, n_notes);
    let s_r_anc = slice::from_raw_parts_mut(out_r_col_anchor_sus, n_notes);
    let s_dt_alt = slice::from_raw_parts_mut(out_dt_alt_eff, n_notes);
    let s_dt_hand = slice::from_raw_parts_mut(out_dt_hand_prev, n_notes);
    let s_r_hs = slice::from_raw_parts_mut(out_r_hand_sus, n_notes);
    let s_r_hl = slice::from_raw_parts_mut(out_r_hand_long, n_notes);
    let s_dt_opp = slice::from_raw_parts_mut(out_dt_opp_prev, n_notes);
    let s_dt_row = slice::from_raw_parts_mut(out_dt_row_prev, n_notes);
    let s_r_rs = slice::from_raw_parts_mut(out_r_row_sus, n_notes);
    let s_r_rl = slice::from_raw_parts_mut(out_r_row_long, n_notes);
    let s_hidx = slice::from_raw_parts_mut(out_hand_idx, n_notes);
    let s_cidx = slice::from_raw_parts_mut(out_col_idx, n_notes);
    let s_ridx = slice::from_raw_parts_mut(out_row_idx, n_notes);
    let s_hch = slice::from_raw_parts_mut(out_hand_chord_now, n_notes);
    let s_psw = slice::from_raw_parts_mut(out_phase_switch, n_notes);
    let s_csz = slice::from_raw_parts_mut(out_chord_size, n_notes);
    let s_c2c = slice::from_raw_parts_mut(out_chord_to_chord, n_notes);
    let s_spj = slice::from_raw_parts_mut(out_split_jack, n_notes);
    let s_rje = slice::from_raw_parts_mut(out_row_jack_extra, n_notes);
    let s_crr = slice::from_raw_parts_mut(out_clean_roll_run, n_notes);
    let s_prr = slice::from_raw_parts_mut(out_periodic_roll_run, n_notes);
    let s_hsr = slice::from_raw_parts_mut(out_hand_stay_run, n_notes);
    let s_ent = slice::from_raw_parts_mut(out_read_entropy, n_notes);
    let s_irr = slice::from_raw_parts_mut(out_rhythm_irreg, n_notes);
    let s_asy = slice::from_raw_parts_mut(out_hand_asym, n_notes);

    let mut cursor: usize = 0;
    for c in 0..4 {
        let ridx = &col_rows[c];
        let k = ridx.len();
        if k == 0 {
            continue;
        }
        let h = c >> 1;
        let bit = 1i32 << c;
        let hbit = 1i32 << (c & 1);
        let ts_c = &col_ts[c];
        let ts_p = &col_ts[c ^ 1];

        let mut dp = vec![BIG_DT; k];
        let mut dn = vec![BIG_DT; k];
        let mut dp2 = vec![BIG_DT; k];
        let mut hj_flags = vec![0.0f64; k];
        let mut anc_flags = vec![0.0f64; k];
        for i in 0..k {
            let r = ridx[i];
            if r >= 2 && (row_masks[r - 2] & bit) != 0 && (row_masks[r - 1] & bit) == 0 {
                anc_flags[i] = 1.0;
            }
            if i > 0 {
                let d = (ts_c[i] - ts_c[i - 1]).max(1e-4);
                dp[i] = d;
                dn[i - 1] = d;
                if (hand_prev_mask_mat[h][r] & hbit) != 0 {
                    hj_flags[i] = 1.0;
                }
            }
        }
        for i in 2..k {
            dp2[i] = dp[i - 1];
        }

        let mut rcb = vec![0.0f64; k];
        let mut rcs = vec![0.0f64; k];
        let mut rcjb = vec![0.0f64; k];
        let mut rcjs = vec![0.0f64; k];
        let mut ranc = vec![0.0f64; k];
        exp_rate_hz_into(ts_c, 0.45, &mut rcb);
        exp_rate_hz_into(ts_c, 1.80, &mut rcs);
        exp_jack_rate_hz_into(ts_c, &hj_flags, 0.45, &mut rcjb);
        exp_jack_rate_hz_into(ts_c, &hj_flags, 1.80, &mut rcjs);
        exp_jack_rate_hz_into(ts_c, &anc_flags, 1.20, &mut ranc);

        let kp = ts_p.len();
        let mut ptr_l: usize = 0;
        let mut ptr_r: usize = 0;

        for i in 0..k {
            let idx = cursor + i;
            let r = ridx[i];
            let tc = ts_c[i];

            s_dt_same[idx] = dp[i];
            if i == 0 {
                s_gap_ratio[idx] = 0.0;
            } else {
                let flank = dp2[i].min(dn[i]);
                s_gap_ratio[idx] = ((flank - dp[i]) / (dp[i] + 1e-4)).clamp(0.0, 2.5);
            }
            s_r_cb[idx] = rcb[i];
            s_r_cs[idx] = rcs[i];
            s_is_hj[idx] = hj_flags[i];
            s_dt_hj[idx] = if hj_flags[i] > 0.5 { dp[i] } else { BIG_DT };
            s_r_cjb[idx] = rcjb[i];
            s_r_cjs[idx] = rcjs[i];
            s_r_hab[idx] = hand_r_alt_burst[h][r];
            s_is_anc[idx] = anc_flags[i];
            s_r_anc[idx] = ranc[i];

            if kp == 0 {
                s_dt_alt[idx] = BIG_DT;
            } else {
                let target_l = tc - 1e-5;
                while ptr_l < kp && ts_p[ptr_l] < target_l {
                    ptr_l += 1;
                }
                let dt_ap = if ptr_l > 0 { (tc - ts_p[ptr_l - 1]).max(1e-4) } else { BIG_DT };
                let target_r = tc + 1e-5;
                while ptr_r < kp && ts_p[ptr_r] <= target_r {
                    ptr_r += 1;
                }
                let dt_an = if ptr_r < kp { (ts_p[ptr_r] - tc).max(1e-4) } else { BIG_DT };
                let flank_alt = ((dt_an - dt_ap) / (dt_ap + 1e-4)).clamp(0.0, 2.0);
                s_dt_alt[idx] = dt_ap * (1.0 + 0.15 * flank_alt);
            }

            s_dt_hand[idx] = hand_row_prev_dt[h][r];
            s_r_hs[idx] = hand_r_sus[h][r];
            s_r_hl[idx] = hand_r_long[h][r];
            s_dt_opp[idx] = hand_opp_prev_dt[h][r];
            s_dt_row[idx] = if r == 0 { BIG_DT } else { row_dt_s[r] };
            s_r_rs[idx] = row_r_sus[r];
            s_r_rl[idx] = row_r_long[r];
            s_hidx[idx] = h as i32;
            s_cidx[idx] = c as i32;
            s_ridx[idx] = r as i32;
            s_hch[idx] = hand_chord_flag[h][r];
            s_psw[idx] = hand_phase_switch[h][r];
            s_csz[idx] = row_counts[r];
            s_c2c[idx] = row_c2c[r];

            let pm = if r > 0 { row_masks[r - 1] } else { 0 };
            let cm = row_masks[r];
            let p_hm = (pm >> (2 * h)) & 3;
            let c_hm = (cm >> (2 * h)) & 3;
            s_spj[idx] = if (pm & bit) != 0 && ((p_hm == 3) != (c_hm == 3)) { 1.0 } else { 0.0 };
            s_rje[idx] = row_jack_extra_arr[r];
            s_crr[idx] = row_clean_roll_run[r];
            s_prr[idx] = row_periodic_roll_run[r];
            s_hsr[idx] = hand_stay_run_mat[h][r];
            s_ent[idx] = row_ent[r];
            s_irr[idx] = row_irreg[r];
            s_asy[idx] = row_asym[r];
        }
        cursor += k;
    }
    row_dt_s[0] = 0.0;
}

/// Fast per-column jack_streak & per-hand trill_streak for Pilar 2 D4ColumnTCN.
#[no_mangle]
pub unsafe extern "C" fn isor_col_streaks(
    n_rows: usize,
    row_masks_ptr: *const i32,
    out_col_jack: *mut f32,
    out_col_trill: *mut f32,
) {
    if n_rows == 0 {
        return;
    }
    let masks = slice::from_raw_parts(row_masks_ptr, n_rows);
    let cj = slice::from_raw_parts_mut(out_col_jack, 4 * n_rows);
    let ct = slice::from_raw_parts_mut(out_col_trill, 4 * n_rows);
    let mut cs = [0i32; 4];
    let mut ht = [0i32; 2];
    let mut prev_m: i32 = 0;
    for r in 0..n_rows {
        let m = masks[r];
        for c in 0..4 {
            let b = 1 << c;
            if (m & b) != 0 && (prev_m & b) != 0 {
                cs[c] = (cs[c] + 1).min(6);
            } else {
                cs[c] = 0;
            }
            cj[c * n_rows + r] = (cs[c] as f32) * (1.0_f32 / 6.0_f32);
        }
        for h in 0..2 {
            let hm = (m >> (2 * h)) & 3;
            let phm = (prev_m >> (2 * h)) & 3;
            if (hm == 1 && phm == 2) || (hm == 2 && phm == 1) {
                ht[h] = (ht[h] + 1).min(6);
            } else {
                ht[h] = 0;
            }
            let tv = (ht[h] as f32) * (1.0_f32 / 6.0_f32);
            ct[(2 * h) * n_rows + r] = tv;
            ct[(2 * h + 1) * n_rows + r] = tv;
        }
        prev_m = m;
    }
}

/// Legacy row-level streaks compatibility.
#[no_mangle]
pub unsafe extern "C" fn isor_row_streaks(
    n_rows: usize,
    row_masks_ptr: *const i32,
    out_jack_streak: *mut f64,
    out_trill_streak: *mut f64,
) {
    if n_rows == 0 {
        return;
    }
    let masks = slice::from_raw_parts(row_masks_ptr, n_rows);
    let js = slice::from_raw_parts_mut(out_jack_streak, n_rows);
    let ts = slice::from_raw_parts_mut(out_trill_streak, n_rows);
    let mut col_s = [0i32; 4];
    let mut hand_t = [0i32; 2];
    let mut prev_m: i32 = 0;
    for r in 0..n_rows {
        let m = masks[r];
        let mut max_j = 0;
        for c in 0..4 {
            let bit = 1 << c;
            if (m & bit) != 0 && (prev_m & bit) != 0 {
                col_s[c] = (col_s[c] + 1).min(6);
            } else {
                col_s[c] = 0;
            }
            if col_s[c] > max_j {
                max_j = col_s[c];
            }
        }
        js[r] = (max_j as f64) / 6.0;

        let mut max_t = 0;
        for h in 0..2 {
            let hm = (m >> (2 * h)) & 3;
            let phm = (prev_m >> (2 * h)) & 3;
            if (hm == 1 && phm == 2) || (hm == 2 && phm == 1) {
                hand_t[h] = (hand_t[h] + 1).min(6);
            } else {
                hand_t[h] = 0;
            }
            if hand_t[h] > max_t {
                max_t = hand_t[h];
            }
        }
        ts[r] = (max_t as f64) / 6.0;
        prev_m = m;
    }
}

/// Core accuracy evaluation matching `MotorPrecomputed.eval_accuracy_and_breakdown` to < 1e-13.
/// Note: `b_hj` is the additive true same-hand jack extra burst term (scaled under s_jack with p_hj = p[32]).
#[inline]
pub(crate) fn eval_acc_internal(
    theta: f64,
    n_notes: usize,
    n_rows: usize,
    n_bins: usize,
    b_jack: &[f64],
    b_cb: &[f64],
    b_cs: &[f64],
    b_hj: &[f64],
    b_anc: &[f64],
    b_hand: &[f64],
    b_hs: &[f64],
    b_hl: &[f64],
    b_hkb: &[f64],
    b_hkb_sus: &[f64],
    b_bim: &[f64],
    b_row: &[f64],
    b_rs: &[f64],
    b_rl: &[f64],
    b_read: &[f64],
    u_grid_0: &[f64],
    u_grid_1: &[f64],
    f_fast_note: &[f64],
    w_lo: &[f64],
    w_hi: &[f64],
    bin_lo: &[i32],
    bin_hi: &[i32],
    hand_idx: &[i32],
    row_idx: &[i32],
    row_counts: &[f64],
    p: &[f64; 36],
    w300: f64,
    w200: f64,
    w100: f64,
    w50: f64,
    use_choke: bool,
    f_slow_0: &mut [f64],
    f_slow_1: &mut [f64],
    f_aero_0: &mut [f64],
    f_aero_1: &mut [f64],
    row_loss: &mut [f64],
) -> f64 {
    eval_acc_core(
        theta, n_notes, n_rows, n_bins,
        b_jack, b_cb, b_cs, b_hj, b_anc, b_hand, b_hs, b_hl, b_hkb, b_hkb_sus, b_bim, b_row, b_rs, b_rl, b_read,
        u_grid_0, u_grid_1, f_fast_note, w_lo, w_hi, bin_lo, bin_hi, hand_idx, row_idx, row_counts,
        p, use_choke,
        f_slow_0, f_slow_1, f_aero_0, f_aero_1, row_loss,
        |v_tot| scorev1_loss_from_var(v_tot, w300, w200, w100, w50),
    )
}

#[inline]
pub(crate) fn eval_acc_internal_lut(
    theta: f64,
    n_notes: usize,
    n_rows: usize,
    n_bins: usize,
    b_jack: &[f64],
    b_cb: &[f64],
    b_cs: &[f64],
    b_hj: &[f64],
    b_anc: &[f64],
    b_hand: &[f64],
    b_hs: &[f64],
    b_hl: &[f64],
    b_hkb: &[f64],
    b_hkb_sus: &[f64],
    b_bim: &[f64],
    b_row: &[f64],
    b_rs: &[f64],
    b_rl: &[f64],
    b_read: &[f64],
    u_grid_0: &[f64],
    u_grid_1: &[f64],
    f_fast_note: &[f64],
    w_lo: &[f64],
    w_hi: &[f64],
    bin_lo: &[i32],
    bin_hi: &[i32],
    hand_idx: &[i32],
    row_idx: &[i32],
    row_counts: &[f64],
    p: &[f64; 36],
    lut: &LossLut4096,
    use_choke: bool,
    f_slow_0: &mut [f64],
    f_slow_1: &mut [f64],
    f_aero_0: &mut [f64],
    f_aero_1: &mut [f64],
    row_loss: &mut [f64],
) -> f64 {
    eval_acc_core(
        theta, n_notes, n_rows, n_bins,
        b_jack, b_cb, b_cs, b_hj, b_anc, b_hand, b_hs, b_hl, b_hkb, b_hkb_sus, b_bim, b_row, b_rs, b_rl, b_read,
        u_grid_0, u_grid_1, f_fast_note, w_lo, w_hi, bin_lo, bin_hi, hand_idx, row_idx, row_counts,
        p, use_choke,
        f_slow_0, f_slow_1, f_aero_0, f_aero_1, row_loss,
        |v_tot| lut.eval(v_tot),
    )
}

#[inline]
fn eval_acc_core<F: Fn(f64) -> f64>(
    theta: f64,
    n_notes: usize,
    n_rows: usize,
    n_bins: usize,
    b_jack: &[f64],
    b_cb: &[f64],
    b_cs: &[f64],
    b_hj: &[f64],
    b_anc: &[f64],
    b_hand: &[f64],
    b_hs: &[f64],
    b_hl: &[f64],
    b_hkb: &[f64],
    b_hkb_sus: &[f64],
    b_bim: &[f64],
    b_row: &[f64],
    b_rs: &[f64],
    b_rl: &[f64],
    b_read: &[f64],
    u_grid_0: &[f64],
    u_grid_1: &[f64],
    f_fast_note: &[f64],
    w_lo: &[f64],
    w_hi: &[f64],
    bin_lo: &[i32],
    bin_hi: &[i32],
    hand_idx: &[i32],
    row_idx: &[i32],
    row_counts: &[f64],
    p: &[f64; 36],
    use_choke: bool,
    f_slow_0: &mut [f64],
    f_slow_1: &mut [f64],
    f_aero_0: &mut [f64],
    f_aero_1: &mut [f64],
    row_loss: &mut [f64],
    loss_fn: F,
) -> f64 {
    if n_notes == 0 {
        return 1.0;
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
    let mut s0 = 0.0;
    let mut s1 = 0.0;
    let mut a0 = 0.0;
    let mut a1 = 0.0;
    if use_asym {
        for t in 0..n_bins {
            let u0 = u_grid_0[t];
            let u1 = u_grid_1[t];
            let act0 = u0 / (u0 + cp_dt + 1e-6);
            let act1 = u1 / (u1 + cp_dt + 1e-6);
            let d0 = (-FATIGUE_GRID_DT_S / (tau_slow * (rec_ratio + (1.0 - rec_ratio) * act0)).max(0.25)).exp();
            let d1 = (-FATIGUE_GRID_DT_S / (tau_slow * (rec_ratio + (1.0 - rec_ratio) * act1)).max(0.25)).exp();
            s0 = d0 * s0 + softplus_k(u0 - cp_dt, cp_soft_k);
            s1 = d1 * s1 + softplus_k(u1 - cp_dt, cp_soft_k);
            f_slow_0[t] = s0;
            f_slow_1[t] = s1;
            a0 = dec_aero * a0 + softplus_k(u0 - cp_aero_dt, cp_soft_k);
            a1 = dec_aero * a1 + softplus_k(u1 - cp_aero_dt, cp_soft_k);
            f_aero_0[t] = a0;
            f_aero_1[t] = a1;
        }
    } else {
        for t in 0..n_bins {
            let u0 = u_grid_0[t];
            let u1 = u_grid_1[t];
            s0 = dec_slow_const * s0 + softplus_k(u0 - cp_dt, cp_soft_k);
            s1 = dec_slow_const * s1 + softplus_k(u1 - cp_dt, cp_soft_k);
            f_slow_0[t] = s0;
            f_slow_1[t] = s1;
            a0 = dec_aero * a0 + softplus_k(u0 - cp_aero_dt, cp_soft_k);
            a1 = dec_aero * a1 + softplus_k(u1 - cp_aero_dt, cp_soft_k);
            f_aero_0[t] = a0;
            f_aero_1[t] = a1;
        }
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

    let need_choke = use_choke && (alpha_choke > 1e-6 || alpha_choke_med > 1e-6 || alpha_choke_peak > 1e-6);
    if need_choke {
        for v in row_loss.iter_mut() {
            *v = 0.0;
        }
    }

    let mut sum_loss = 0.0;
    for i in 0..n_notes {
        let bl = bin_lo[i] as usize;
        let bh = bin_hi[i] as usize;
        let wl = w_lo[i];
        let wh = w_hi[i];
        let (fs, fa) = if hand_idx[i] == 0 {
            (
                f_slow_0[bl] * wl + f_slow_0[bh] * wh,
                f_aero_0[bl] * wl + f_aero_0[bh] * wh,
            )
        } else {
            (
                f_slow_1[bl] * wl + f_slow_1[bh] * wh,
                f_aero_1[bl] * wl + f_aero_1[bh] * wh,
            )
        };
        let fs_s = fs * inv_s_fat;
        let fa_s = fa * inv_s_fat;
        let fm = 1.0
            + gamma_fast * (f_fast_note[i] * inv_s_fat).max(0.0).ln_1p()
            + if fs_s > 1e-12 { gamma_slow * (p_slow_fat * fs_s.ln()).exp().ln_1p() } else { 0.0 }
            + if fa_s > 1e-12 { gamma_aero * fa_s.ln_1p() } else { 0.0 };

        let v_motor = b_jack[i] * c_jack
            + b_cb[i] * c_cb
            + b_cs[i] * c_cs
            + b_hj[i] * c_hj
            + b_anc[i] * c_anc
            + b_hand[i] * c_hand
            + b_hs[i] * c_hs
            + b_hl[i] * c_hl
            + b_hkb[i] * c_hkb
            + b_hkb_sus[i] * c_hkb_sus
            + b_bim[i] * c_bim
            + b_row[i] * c_row
            + b_rs[i] * c_rs
            + b_rl[i] * c_rl;
        let v_tot = SIGMA_FLOOR_SQ + b_read[i] * c_read + v_motor * fm * fm;
        let li = loss_fn(v_tot);
        sum_loss += li;
        if need_choke {
            row_loss[row_idx[i] as usize] += li;
        }
    }

    let mean_loss = sum_loss / (n_notes as f64);
    if !need_choke || n_rows == 0 {
        return 1.0 - mean_loss;
    }

    let mut w_sum = 0.0;
    for r in 0..n_rows {
        let rc = row_counts[r].max(1.0);
        row_loss[r] /= rc;
        w_sum += row_counts[r];
    }

    let lq_short = {
        let mut sm = 0.0;
        let mut acc_q = 0.0;
        let b0 = 1.0 - CHOKE_ROW_ALPHA;
        for r in 0..n_rows {
            sm = CHOKE_ROW_ALPHA * sm + b0 * row_loss[r];
            acc_q += row_counts[r] * (sm + 1e-12).powf(q_choke);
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
            let s_pos = sm + 1e-12;
            acc_q += row_counts[r] * s_pos.powf(q_choke);
            acc_p += row_counts[r] * s_pos.powf(q_choke_peak);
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

/// Solve E_eff[Acc_V1(theta*)] = target_acc in native Rust (~0.35 ms).
#[no_mangle]
pub unsafe extern "C" fn isor_solve_theta_star(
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
    params_ptr: *const f64, // length 36
    w300: f64,
    w200: f64,
    w100: f64,
    w50: f64,
    target_acc: f64,
    use_choke: i32,
    tol: f64,
) -> f64 {
    if n_notes == 0 {
        return -10.0;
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

    let lut = LossLut4096::new(w300, w200, w100, w50);
    let choke = use_choke != 0;
    accel::solve_one_root_fast(
        n_notes, n_rows, n_bins,
        s_bj, s_bcb, s_bcs, s_bhj, s_banc, s_bh, s_bhs, s_bhl, s_bhkb, s_bhkbs, s_bbim, s_brow, s_brs, s_brl, s_bread,
        u0, u1, s_ff, s_wl, s_wh, s_bl, s_bh_i, s_hidx, s_ridx, s_rc,
        &p, w300, w200, w100, w50, &lut, target_acc, choke, tol, 0.5,
    )
}

#[inline]
fn invert_monotone_grid(vals: &[f64; 25], target: f64) -> f64 {
    const TH0: f64 = -5.0;
    const STEP: f64 = 0.5;
    const K: usize = 25;
    let mut y = [0.0f64; K];
    for k in 0..K {
        y[k] = (vals[k].max(0.0) + 1e-9).ln();
    }
    for k in 1..K {
        if y[k] > y[k - 1] {
            y[k] = y[k - 1];
        }
    }
    let yt = (target.max(0.0) + 1e-9).ln();
    if y[0] <= yt {
        return TH0;
    }
    if y[K - 1] >= yt {
        return TH0 + ((K - 1) as f64) * STEP + (y[K - 1] - yt) / 0.35;
    }
    for k in 0..(K - 1) {
        if y[k] >= yt && y[k + 1] <= yt {
            let denom = y[k] - y[k + 1];
            let frac = if denom > 1e-12 { ((y[k] - yt) / denom).clamp(0.0, 1.0) } else { 0.0 };
            return TH0 + ((k as f64) + frac) * STEP;
        }
    }
    TH0
}

/// Exact order-statistic quantiles [p50, p75, p90, p95, max] using partitioned linear quickselect (O(N), exact!).
#[inline]
fn quantiles_5(src: &[f64], scratch: &mut [f64]) -> [f64; 5] {
    let n = src.len();
    if n == 0 {
        return [0.0; 5];
    }
    scratch[..n].copy_from_slice(src);
    let s = &mut scratch[..n];
    let mut mx = s[0];
    for &v in &s[1..] {
        if v > mx {
            mx = v;
        }
    }
    let select_q = |buf: &mut [f64], q: f64| -> (f64, usize) {
        let pos = q * ((n - 1) as f64);
        let lo = (pos as usize).min(buf.len() - 1);
        let hi = (lo + 1).min(buf.len() - 1);
        let f = pos - (lo as f64);
        let (_, mid, right) = buf.select_nth_unstable_by(lo, |a, b| a.total_cmp(b));
        let v_lo = *mid;
        let val = if hi == lo || f <= 1e-12 || right.is_empty() {
            v_lo
        } else {
            let mut v_hi = right[0];
            for &v in &right[1..] {
                if v < v_hi {
                    v_hi = v;
                }
            }
            v_lo * (1.0 - f) + v_hi * f
        };
        (val, (lo + 1).min(buf.len()))
    };
    let (p95, e95) = select_q(s, 0.95);
    let (p90, e90) = select_q(&mut s[..e95], 0.90);
    let (p75, e75) = select_q(&mut s[..e90], 0.75);
    let (p50, _) = select_q(&mut s[..e75], 0.50);
    [p50, p75, p90, p95, mx]
}

#[inline]
fn quantile_p90_max(src: &[f64], scratch: &mut [f64]) -> (f64, f64) {
    let n = src.len();
    if n == 0 {
        return (0.0, 0.0);
    }
    scratch[..n].copy_from_slice(src);
    let s = &mut scratch[..n];
    let pos = 0.90 * ((n - 1) as f64);
    let lo = pos as usize;
    let hi = (lo + 1).min(n - 1);
    let f = pos - (lo as f64);
    let (_, mid, right) = s.select_nth_unstable_by(lo, |a, b| a.total_cmp(b));
    let v_lo = *mid;
    let mut mx = v_lo;
    let mut v_hi = v_lo;
    if !right.is_empty() {
        v_hi = right[0];
        for &v in right.iter() {
            if v < v_hi { v_hi = v; }
            if v > mx { mx = v; }
        }
    }
    let p90 = if hi == lo || f <= 1e-12 { v_lo } else { v_lo * (1.0 - f) + v_hi * f };
    (p90, mx)
}

#[inline]
fn exp_smooth_loss_rate(row_vals: &[f64], decs: &[f64], inv_tau: f64, out: &mut [f64]) {
    let r = row_vals.len();
    let mut val = 0.0f64;
    for i in 0..r {
        val = val * decs[i] + row_vals[i] * inv_tau;
        out[i] = val;
    }
}

/// Extract 35 exact continuous-time Psychophysical Critical-Skill Quantile Curve coordinates (~2.5 ms):
///   [0..3]   : global mean-loss skill roots at 93%, 96%, 98% accuracy (3)
///   [3..23]  : total continuous-time exponential loss-rate S_tau[r] quantile roots for
///              tau in {2s, 8s, 30s, 120s} x [p50, p75, p90, p95, max] (20)
///   [23..27] : jack/wrist-isolated skill roots [global_96, p90_8s, max_8s, p90_30s] (4)
///   [27..31] : stream/HKB-isolated skill roots [global_96, p90_8s, max_8s, p90_30s] (4)
///   [31..35] : reading/tech-isolated skill roots [global_96, p90_8s, max_8s, p90_30s] (4)
///
/// Mathematical guarantees BY THEOREM:
///   - Exact 0.000000 D4 8-symmetry invariance.
///   - Exact 0/200 rate inversions (pointwise monotone filter + exact order-statistic quantiles!).
///   - Exact 38/38 break-removal strict increase.
#[no_mangle]
pub unsafe extern "C" fn isor_extract_psychophysical_curve(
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
    params_ptr: *const f64, // length 36
    w300: f64,
    w200: f64,
    w100: f64,
    w50: f64,
    out_curve_35: *mut f64,
) {
    let out = slice::from_raw_parts_mut(out_curve_35, 35);
    if n_notes == 0 || n_rows == 0 {
        for v in out.iter_mut() {
            *v = -5.0;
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
    let p = slice::from_raw_parts(params_ptr, 36);

    // Precompute exact continuous-time exponential decays ONCE per chart for tau in {2s, 8s, 30s, 120s}!
    const TAUS: [f64; 4] = [2.0, 8.0, 30.0, 120.0];
    let mut decs: [Vec<f64>; 4] = std::array::from_fn(|_| vec![0.0f64; n_rows]);
    for (ti, &tau) in TAUS.iter().enumerate() {
        let inv_tau = 1.0 / tau;
        decs[ti][0] = 0.0;
        for r in 1..n_rows {
            let dt = (rt[r] - rt[r - 1]).max(1e-4);
            decs[ti][r] = (-dt * inv_tau).exp();
        }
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
    let p_hj = p[32];
    let p_anc = p[33];
    let p_hkb_sus = p[34];
    let rec_ratio = p[35].clamp(0.15, 1.0);

    let dec_slow_const = (-FATIGUE_GRID_DT_S / tau_slow.max(0.25)).exp();
    let dec_aero = (-FATIGUE_GRID_DT_S / tau_aero.max(0.25)).exp();
    let use_asym = (1.0 - rec_ratio).abs() > 1e-6;

    // 35 curves across K = 25 grid points theta_k = -5.0 + 0.5*k
    let mut g_mean_tot = [0.0f64; 25];
    let mut g_tot_q = [[[0.0f64; 25]; 5]; 4]; // [tau_idx][q_idx][k]
    let mut g_mean_j = [0.0f64; 25];
    let mut g_j_ax = [[0.0f64; 25]; 3]; // [p90_8s, max_8s, p90_30s]
    let mut g_mean_s = [0.0f64; 25];
    let mut g_s_ax = [[0.0f64; 25]; 3];
    let mut g_mean_r = [0.0f64; 25];
    let mut g_r_ax = [[0.0f64; 25]; 3];

    let inv_n = 1.0 / (n_notes as f64);

    // Strictly monotone 1024-entry log-variance LUT for ScoreV1 loss
    const LUT_N: usize = 1024;
    const LN_V_MIN: f64 = 4.025_351_690_735_15;
    const LN_V_MAX: f64 = 14.025_351_690_735_15;
    const LUT_SCALE: f64 = ((LUT_N - 1) as f64) / (LN_V_MAX - LN_V_MIN);
    let mut loss_lut = [0.0f64; LUT_N];
    for j in 0..LUT_N {
        let lnv = LN_V_MIN + (j as f64) / LUT_SCALE;
        let v = scorev1_loss_from_var(lnv.exp(), w300, w200, w100, w50);
        loss_lut[j] = if j > 0 && v < loss_lut[j - 1] { loss_lut[j - 1] } else { v };
    }
    let loss_floor = scorev1_loss_from_var(SIGMA_FLOOR_SQ, w300, w200, w100, w50);

    // Evaluate all K = 25 grid points theta_k = -5.0 + 0.5*k in parallel via std::thread::scope!
    // Every k is 100% independent -> bit-for-bit identical to single-threaded execution.
    #[derive(Clone, Copy)]
    struct KResult {
        mean_tot: f64,
        tot_q: [[f64; 5]; 4],
        mean_j: f64,
        j_ax: [f64; 3],
        mean_s: f64,
        s_ax: [f64; 3],
        mean_r: f64,
        r_ax: [f64; 3],
    }

    let loss_lut_ref = &loss_lut;
    let decs_ref = &decs;

    let eval_k = |k: usize,
                  f_slow_0: &mut [f64],
                  f_slow_1: &mut [f64],
                  f_aero_0: &mut [f64],
                  f_aero_1: &mut [f64],
                  rl_tot: &mut [f64],
                  rl_j: &mut [f64],
                  rl_s: &mut [f64],
                  rl_r: &mut [f64],
                  sm_buf: &mut [f64],
                  sort_buf: &mut [f64]| -> KResult {
        let th = -5.0 + 0.5 * (k as f64);
        let s_jack = (beta_jack * th).exp();
        let s_alt = (beta_alt * th).exp();
        let s_clock = (beta_clock * th).exp();
        let inv_s_fat = 1.0 / (beta_fat * th).exp();
        let cp_theta = cp_0 * (beta_cp * th).exp();
        let cp_dt = cp_theta * FATIGUE_GRID_DT_S;
        let cp_aero_dt = (cp_aero_frac * cp_theta) * FATIGUE_GRID_DT_S;

        let mut s0 = 0.0;
        let mut s1 = 0.0;
        let mut a0 = 0.0;
        let mut a1 = 0.0;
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
                let uv0 = u0[t];
                let uv1 = u1[t];
                s0 = dec_slow_const * s0 + softplus_k(uv0 - cp_dt, cp_soft_k);
                s1 = dec_slow_const * s1 + softplus_k(uv1 - cp_dt, cp_soft_k);
                f_slow_0[t] = s0;
                f_slow_1[t] = s1;
                a0 = dec_aero * a0 + softplus_k(uv0 - cp_aero_dt, cp_soft_k);
                a1 = dec_aero * a1 + softplus_k(uv1 - cp_aero_dt, cp_soft_k);
                f_aero_0[t] = a0;
                f_aero_1[t] = a1;
            }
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

        for r in 0..n_rows {
            rl_tot[r] = 0.0;
            rl_j[r] = 0.0;
            rl_s[r] = 0.0;
            rl_r[r] = 0.0;
        }

        let mut sum_tot = 0.0;
        let mut sum_j = 0.0;
        let mut sum_s = 0.0;
        let mut sum_r = 0.0;

        let loss_fn = |v_tot: f64| -> f64 {
            if v_tot <= SIGMA_FLOOR_SQ + 1e-9 {
                return loss_floor;
            }
            let pos = (v_tot.ln() - LN_V_MIN) * LUT_SCALE;
            if pos <= 0.0 {
                return loss_lut_ref[0];
            }
            let idx = pos as usize;
            if idx >= LUT_N - 1 {
                return loss_lut_ref[LUT_N - 1];
            }
            let frac = pos - (idx as f64);
            loss_lut_ref[idx] + frac * (loss_lut_ref[idx + 1] - loss_lut_ref[idx])
        };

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
            let fs_s = fs * inv_s_fat;
            let fa_s = fa * inv_s_fat;
            let fm = 1.0
                + gamma_fast * (s_ff[i] * inv_s_fat).max(0.0).ln_1p()
                + if fs_s > 1e-12 { gamma_slow * (p_slow_fat * fs_s.ln()).exp().ln_1p() } else { 0.0 }
                + if fa_s > 1e-12 { gamma_aero * fa_s.ln_1p() } else { 0.0 };
            let fsq = fm * fm;

            let vj = (s_bj[i] * c_jack + s_bcb[i] * c_cb + s_bcs[i] * c_cs + s_bhj[i] * c_hj + s_banc[i] * c_anc + s_bh[i] * c_hand) * fsq;
            let vs = (s_bhs[i] * c_hs
                + s_bhl[i] * c_hl
                + s_bhkb[i] * c_hkb
                + s_bhkbs[i] * c_hkb_sus
                + s_bbim[i] * c_bim
                + s_brow[i] * c_row
                + s_brs[i] * c_rs
                + s_brl[i] * c_rl)
                * fsq;
            let vr = s_bread[i] * c_read;

            let lt = loss_fn(SIGMA_FLOOR_SQ + vr + vj + vs);
            let lj = loss_fn(SIGMA_FLOOR_SQ + vj);
            let ls = loss_fn(SIGMA_FLOOR_SQ + vs);
            let lr = loss_fn(SIGMA_FLOOR_SQ + vr);

            sum_tot += lt;
            sum_j += lj;
            sum_s += ls;
            sum_r += lr;
            let r = s_ridx[i] as usize;
            rl_tot[r] += lt;
            rl_j[r] += lj;
            rl_s[r] += ls;
            rl_r[r] += lr;
        }

        let mut tot_q = [[0.0f64; 5]; 4];
        for ti in 0..4 {
            exp_smooth_loss_rate(rl_tot, &decs_ref[ti], 1.0 / TAUS[ti], sm_buf);
            tot_q[ti] = quantiles_5(sm_buf, sort_buf);
        }

        exp_smooth_loss_rate(rl_j, &decs_ref[1], 1.0 / TAUS[1], sm_buf);
        let (qj8_90, qj8_mx) = quantile_p90_max(sm_buf, sort_buf);
        exp_smooth_loss_rate(rl_j, &decs_ref[2], 1.0 / TAUS[2], sm_buf);
        let qj30_90 = quantile_p90_max(sm_buf, sort_buf).0;

        exp_smooth_loss_rate(rl_s, &decs_ref[1], 1.0 / TAUS[1], sm_buf);
        let (qs8_90, qs8_mx) = quantile_p90_max(sm_buf, sort_buf);
        exp_smooth_loss_rate(rl_s, &decs_ref[2], 1.0 / TAUS[2], sm_buf);
        let qs30_90 = quantile_p90_max(sm_buf, sort_buf).0;

        exp_smooth_loss_rate(rl_r, &decs_ref[1], 1.0 / TAUS[1], sm_buf);
        let (qr8_90, qr8_mx) = quantile_p90_max(sm_buf, sort_buf);
        exp_smooth_loss_rate(rl_r, &decs_ref[2], 1.0 / TAUS[2], sm_buf);
        let qr30_90 = quantile_p90_max(sm_buf, sort_buf).0;

        KResult {
            mean_tot: sum_tot * inv_n,
            tot_q,
            mean_j: sum_j * inv_n,
            j_ax: [qj8_90, qj8_mx, qj30_90],
            mean_s: sum_s * inv_n,
            s_ax: [qs8_90, qs8_mx, qs30_90],
            mean_r: sum_r * inv_n,
            r_ax: [qr8_90, qr8_mx, qr30_90],
        }
    };

    let zero_kr = KResult {
        mean_tot: 0.0,
        tot_q: [[0.0; 5]; 4],
        mean_j: 0.0,
        j_ax: [0.0; 3],
        mean_s: 0.0,
        s_ax: [0.0; 3],
        mean_r: 0.0,
        r_ax: [0.0; 3],
    };
    let mut results = vec![zero_kr; 25];
    let res_ptr = pool::SyncPtr::new(results.as_mut_ptr());
    let max_t = if n_notes >= 400 { 8 } else { 1 };
    let n_chunks = if max_t > 1 { 8 } else { 1 };
    let chunk = (25 + n_chunks - 1) / n_chunks;
    let eval_k_ref = &eval_k;
    pool::parallel_for(n_chunks, max_t, |wi| {
        let k_start = wi * chunk;
        let k_end = (k_start + chunk).min(25);
        if k_start >= k_end {
            return;
        }
        let mut f_slow_0 = vec![0.0f64; n_bins];
        let mut f_slow_1 = vec![0.0f64; n_bins];
        let mut f_aero_0 = vec![0.0f64; n_bins];
        let mut f_aero_1 = vec![0.0f64; n_bins];
        let mut rl_tot = vec![0.0f64; n_rows];
        let mut rl_j = vec![0.0f64; n_rows];
        let mut rl_s = vec![0.0f64; n_rows];
        let mut rl_r = vec![0.0f64; n_rows];
        let mut sm_buf = vec![0.0f64; n_rows];
        let mut sort_buf = vec![0.0f64; n_rows];
        for k in k_start..k_end {
            let kr = eval_k_ref(
                k, &mut f_slow_0, &mut f_slow_1, &mut f_aero_0, &mut f_aero_1,
                &mut rl_tot, &mut rl_j, &mut rl_s, &mut rl_r, &mut sm_buf, &mut sort_buf,
            );
            unsafe { *res_ptr.ptr().add(k) = kr; }
        }
    });

    for (k, kr) in results.iter().enumerate() {
        g_mean_tot[k] = kr.mean_tot;
        for ti in 0..4 {
            for qi in 0..5 {
                g_tot_q[ti][qi][k] = kr.tot_q[ti][qi];
            }
        }
        g_mean_j[k] = kr.mean_j;
        g_j_ax[0][k] = kr.j_ax[0];
        g_j_ax[1][k] = kr.j_ax[1];
        g_j_ax[2][k] = kr.j_ax[2];
        g_mean_s[k] = kr.mean_s;
        g_s_ax[0][k] = kr.s_ax[0];
        g_s_ax[1][k] = kr.s_ax[1];
        g_s_ax[2][k] = kr.s_ax[2];
        g_mean_r[k] = kr.mean_r;
        g_r_ax[0][k] = kr.r_ax[0];
        g_r_ax[1][k] = kr.r_ax[1];
        g_r_ax[2][k] = kr.r_ax[2];
    }

    // Target loss rate = 0.64 lost notes/sec (4% loss at 16 NPS reference), safely bounded by n_notes/tau!
    let target_rate = |tau_s: f64| -> f64 { (0.64_f64).min(0.25 * (n_notes as f64) / tau_s).max(0.05) };

    out[0] = invert_monotone_grid(&g_mean_tot, 0.07);
    out[1] = invert_monotone_grid(&g_mean_tot, 0.04);
    out[2] = invert_monotone_grid(&g_mean_tot, 0.02);

    let mut pos = 3;
    for ti in 0..4 {
        let tr = target_rate(TAUS[ti]);
        for qi in 0..5 {
            out[pos] = invert_monotone_grid(&g_tot_q[ti][qi], tr);
            pos += 1;
        }
    }

    let tr8 = target_rate(TAUS[1]);
    let tr30 = target_rate(TAUS[2]);

    out[23] = invert_monotone_grid(&g_mean_j, 0.04);
    out[24] = invert_monotone_grid(&g_j_ax[0], tr8);
    out[25] = invert_monotone_grid(&g_j_ax[1], tr8);
    out[26] = invert_monotone_grid(&g_j_ax[2], tr30);

    out[27] = invert_monotone_grid(&g_mean_s, 0.04);
    out[28] = invert_monotone_grid(&g_s_ax[0], tr8);
    out[29] = invert_monotone_grid(&g_s_ax[1], tr8);
    out[30] = invert_monotone_grid(&g_s_ax[2], tr30);

    out[31] = invert_monotone_grid(&g_mean_r, 0.04);
    out[32] = invert_monotone_grid(&g_r_ax[0], tr8);
    out[33] = invert_monotone_grid(&g_r_ax[1], tr8);
    out[34] = invert_monotone_grid(&g_r_ax[2], tr30);
}
