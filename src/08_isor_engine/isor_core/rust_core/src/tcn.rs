//! Zero-dependency Native Rust D4-Equivariant Per-Column Anatomical Graph-TCN.
//!
//! Features:
//!   - Cache-line-aligned `[R][4][C]` tensor layout (for C=16, one finger = 64 B = 1 cache line).
//!   - Zero-spawn-overhead persistent thread pool (`pool::parallel_for`, 0% CPU when idle).
//!   - Runtime-detected 8-wide AVX2+FMA 4-column register-blocked Conv1D kernel on x86_64
//!     (holds all 4 columns x 16 channels in 8 YMM registers, zero register spills!) with
//!     automatic clean portable fallback on older x86 / ARM64.
//!   - Parallelized D4 anatomical mix, Conv1D+SiLU+residual, output heads, and p90 macro pooling.
//!   - Exact < 1e-6 f32 parity with `D4ColumnTCNNumPy`.

use std::slice;

use crate::pool::{parallel_for, SyncPtr};

const PARTNER: [usize; 4] = [1, 0, 3, 2];
const OPP0: [usize; 4] = [2, 2, 0, 0];
const OPP1: [usize; 4] = [3, 3, 1, 1];

#[inline]
fn silu_f32(z: f32) -> f32 {
    let zc = z.clamp(-20.0, 20.0);
    z / (1.0 + (-zc).exp())
}

#[inline]
fn sigmoid_f32(z: f32) -> f32 {
    let zc = z.clamp(-20.0, 20.0);
    1.0 / (1.0 + (-zc).exp())
}

/// Build D4-equivariant anatomical mix buffer `(R, 4, 4*c_in)` for rows `r_start..r_end`.
#[inline]
unsafe fn build_d4_mix_range(
    h: &[f32],
    mix_ptr: *mut f32,
    r_start: usize,
    r_end: usize,
    c_in: usize,
) {
    let m_in = 4 * c_in;
    for r in r_start..r_end {
        let h_row = &h[r * 4 * c_in..(r + 1) * 4 * c_in];
        let m_row = slice::from_raw_parts_mut(mix_ptr.add(r * 4 * m_in), 4 * m_in);
        for col in 0..4 {
            let h_self = &h_row[col * c_in..(col + 1) * c_in];
            let p = PARTNER[col];
            let o0 = OPP0[col];
            let o1 = OPP1[col];
            let h_part = &h_row[p * c_in..(p + 1) * c_in];
            let h_o0 = &h_row[o0 * c_in..(o0 + 1) * c_in];
            let h_o1 = &h_row[o1 * c_in..(o1 + 1) * c_in];
            let dst = &mut m_row[col * m_in..(col + 1) * m_in];
            dst[0..c_in].copy_from_slice(h_self);
            dst[c_in..2 * c_in].copy_from_slice(h_part);
            for c in 0..c_in {
                let a = h_o0[c];
                let b = h_o1[c];
                dst[2 * c_in + c] = a + b;
                dst[3 * c_in + c] = (a - b).abs();
            }
        }
    }
}

/// Portable scalar / auto-vectorized dilated Conv1D + fused SiLU + residual for arbitrary c_out.
unsafe fn conv1d_range_portable(
    mix: &[f32],
    h_in: &[f32],
    h_out_ptr: *mut f32,
    w_kmc: &[f32],
    bias: &[f32],
    r_total: usize,
    r_start: usize,
    r_end: usize,
    m_in: usize,
    c_out: usize,
    dilation: usize,
    residual: bool,
) {
    let w_tap_stride = m_in * c_out;
    let w0 = &w_kmc[0..w_tap_stride];
    let w1 = &w_kmc[w_tap_stride..2 * w_tap_stride];
    let w2 = &w_kmc[2 * w_tap_stride..3 * w_tap_stride];
    let mut acc = vec![0.0f32; 4 * c_out];

    for r in r_start..r_end {
        for col in 0..4 {
            acc[col * c_out..(col + 1) * c_out].copy_from_slice(bias);
        }
        let base_c = r * 4 * m_in;
        for m in 0..m_in {
            let wm = &w1[m * c_out..(m + 1) * c_out];
            for col in 0..4 {
                let x = mix[base_c + col * m_in + m];
                let dst = &mut acc[col * c_out..(col + 1) * c_out];
                for c in 0..c_out {
                    dst[c] += x * wm[c];
                }
            }
        }
        if r >= dilation {
            let base_l = (r - dilation) * 4 * m_in;
            for m in 0..m_in {
                let wm = &w0[m * c_out..(m + 1) * c_out];
                for col in 0..4 {
                    let x = mix[base_l + col * m_in + m];
                    let dst = &mut acc[col * c_out..(col + 1) * c_out];
                    for c in 0..c_out {
                        dst[c] += x * wm[c];
                    }
                }
            }
        }
        if r + dilation < r_total {
            let base_r = (r + dilation) * 4 * m_in;
            for m in 0..m_in {
                let wm = &w2[m * c_out..(m + 1) * c_out];
                for col in 0..4 {
                    let x = mix[base_r + col * m_in + m];
                    let dst = &mut acc[col * c_out..(col + 1) * c_out];
                    for c in 0..c_out {
                        dst[c] += x * wm[c];
                    }
                }
            }
        }

        let out_row = slice::from_raw_parts_mut(h_out_ptr.add(r * 4 * c_out), 4 * c_out);
        if residual {
            let in_row = &h_in[r * 4 * c_out..(r + 1) * 4 * c_out];
            for idx in 0..(4 * c_out) {
                out_row[idx] = in_row[idx] + silu_f32(acc[idx]);
            }
        } else {
            for idx in 0..(4 * c_out) {
                out_row[idx] = silu_f32(acc[idx]);
            }
        }
    }
}

#[cfg(any(target_arch = "x86", target_arch = "x86_64"))]
#[target_feature(enable = "avx2", enable = "fma")]
unsafe fn conv1d_range_c16_avx2(
    mix: &[f32],
    h_in: &[f32],
    h_out_ptr: *mut f32,
    w_kmc: &[f32],
    bias: &[f32],
    r_total: usize,
    r_start: usize,
    r_end: usize,
    m_in: usize,
    dilation: usize,
    residual: bool,
) {
    #[cfg(target_arch = "x86")]
    use std::arch::x86::*;
    #[cfg(target_arch = "x86_64")]
    use std::arch::x86_64::*;

    let w_tap_stride = m_in * 16;
    let w0_ptr = w_kmc.as_ptr();
    let w1_ptr = w0_ptr.add(w_tap_stride);
    let w2_ptr = w1_ptr.add(w_tap_stride);
    let b0 = _mm256_loadu_ps(bias.as_ptr());
    let b1 = _mm256_loadu_ps(bias.as_ptr().add(8));
    let mix_ptr = mix.as_ptr();

    let mut tmp = [0.0f32; 64];

    for r in r_start..r_end {
        let mut a0_lo = b0;
        let mut a0_hi = b1;
        let mut a1_lo = b0;
        let mut a1_hi = b1;
        let mut a2_lo = b0;
        let mut a2_hi = b1;
        let mut a3_lo = b0;
        let mut a3_hi = b1;

        let rc_base = mix_ptr.add(r * 4 * m_in);
        let c0 = rc_base;
        let c1 = rc_base.add(m_in);
        let c2 = rc_base.add(2 * m_in);
        let c3 = rc_base.add(3 * m_in);
        for m in 0..m_in {
            let wp = w1_ptr.add(m * 16);
            let wl = _mm256_loadu_ps(wp);
            let wh = _mm256_loadu_ps(wp.add(8));
            let x0 = _mm256_broadcast_ss(&*c0.add(m));
            a0_lo = _mm256_fmadd_ps(x0, wl, a0_lo);
            a0_hi = _mm256_fmadd_ps(x0, wh, a0_hi);
            let x1 = _mm256_broadcast_ss(&*c1.add(m));
            a1_lo = _mm256_fmadd_ps(x1, wl, a1_lo);
            a1_hi = _mm256_fmadd_ps(x1, wh, a1_hi);
            let x2 = _mm256_broadcast_ss(&*c2.add(m));
            a2_lo = _mm256_fmadd_ps(x2, wl, a2_lo);
            a2_hi = _mm256_fmadd_ps(x2, wh, a2_hi);
            let x3 = _mm256_broadcast_ss(&*c3.add(m));
            a3_lo = _mm256_fmadd_ps(x3, wl, a3_lo);
            a3_hi = _mm256_fmadd_ps(x3, wh, a3_hi);
        }

        if r >= dilation {
            let rl_base = mix_ptr.add((r - dilation) * 4 * m_in);
            let l0 = rl_base;
            let l1 = rl_base.add(m_in);
            let l2 = rl_base.add(2 * m_in);
            let l3 = rl_base.add(3 * m_in);
            for m in 0..m_in {
                let wp = w0_ptr.add(m * 16);
                let wl = _mm256_loadu_ps(wp);
                let wh = _mm256_loadu_ps(wp.add(8));
                let x0 = _mm256_broadcast_ss(&*l0.add(m));
                a0_lo = _mm256_fmadd_ps(x0, wl, a0_lo);
                a0_hi = _mm256_fmadd_ps(x0, wh, a0_hi);
                let x1 = _mm256_broadcast_ss(&*l1.add(m));
                a1_lo = _mm256_fmadd_ps(x1, wl, a1_lo);
                a1_hi = _mm256_fmadd_ps(x1, wh, a1_hi);
                let x2 = _mm256_broadcast_ss(&*l2.add(m));
                a2_lo = _mm256_fmadd_ps(x2, wl, a2_lo);
                a2_hi = _mm256_fmadd_ps(x2, wh, a2_hi);
                let x3 = _mm256_broadcast_ss(&*l3.add(m));
                a3_lo = _mm256_fmadd_ps(x3, wl, a3_lo);
                a3_hi = _mm256_fmadd_ps(x3, wh, a3_hi);
            }
        }

        if r + dilation < r_total {
            let rr_base = mix_ptr.add((r + dilation) * 4 * m_in);
            let r0 = rr_base;
            let r1 = rr_base.add(m_in);
            let r2 = rr_base.add(2 * m_in);
            let r3 = rr_base.add(3 * m_in);
            for m in 0..m_in {
                let wp = w2_ptr.add(m * 16);
                let wl = _mm256_loadu_ps(wp);
                let wh = _mm256_loadu_ps(wp.add(8));
                let x0 = _mm256_broadcast_ss(&*r0.add(m));
                a0_lo = _mm256_fmadd_ps(x0, wl, a0_lo);
                a0_hi = _mm256_fmadd_ps(x0, wh, a0_hi);
                let x1 = _mm256_broadcast_ss(&*r1.add(m));
                a1_lo = _mm256_fmadd_ps(x1, wl, a1_lo);
                a1_hi = _mm256_fmadd_ps(x1, wh, a1_hi);
                let x2 = _mm256_broadcast_ss(&*r2.add(m));
                a2_lo = _mm256_fmadd_ps(x2, wl, a2_lo);
                a2_hi = _mm256_fmadd_ps(x2, wh, a2_hi);
                let x3 = _mm256_broadcast_ss(&*r3.add(m));
                a3_lo = _mm256_fmadd_ps(x3, wl, a3_lo);
                a3_hi = _mm256_fmadd_ps(x3, wh, a3_hi);
            }
        }

        let tp = tmp.as_mut_ptr();
        _mm256_storeu_ps(tp, a0_lo);
        _mm256_storeu_ps(tp.add(8), a0_hi);
        _mm256_storeu_ps(tp.add(16), a1_lo);
        _mm256_storeu_ps(tp.add(24), a1_hi);
        _mm256_storeu_ps(tp.add(32), a2_lo);
        _mm256_storeu_ps(tp.add(40), a2_hi);
        _mm256_storeu_ps(tp.add(48), a3_lo);
        _mm256_storeu_ps(tp.add(56), a3_hi);

        let out_row = slice::from_raw_parts_mut(h_out_ptr.add(r * 64), 64);
        if residual {
            let in_row = &h_in[r * 64..(r + 1) * 64];
            for idx in 0..64 {
                out_row[idx] = in_row[idx] + silu_f32(tmp[idx]);
            }
        } else {
            for idx in 0..64 {
                out_row[idx] = silu_f32(tmp[idx]);
            }
        }
    }
}

/// Full native Rust forward pass for one `D4ColumnTCNNumPy` member.
/// Writes `out_col_deltas` in `(4, 3, R)` f64 layout and returns `delta_macro: f64`.
#[no_mangle]
pub unsafe extern "C" fn isor_tcn_forward(
    n_rows: usize,
    n_layers: usize,
    layer_c_in_ptr: *const i32,
    layer_c_out_ptr: *const i32,
    layer_dilation_ptr: *const i32,
    layer_residual_ptr: *const i32,
    layer_w_offsets_ptr: *const i32,
    layer_b_offsets_ptr: *const i32,
    weights_flat_ptr: *const f32,
    weights_total_len: usize,
    biases_flat_ptr: *const f32,
    biases_total_len: usize,
    ctx_w_ptr: *const f32,
    ctx_b_ptr: *const f32,
    head_w_ptr: *const f32,
    head_b_ptr: *const f32,
    has_speed_head: i32,
    head_speed_w_ptr: *const f32,
    head_speed_b_ptr: *const f32,
    macro_hid: usize,
    macro_out_dim: usize,
    macro_w1_ptr: *const f32,
    macro_b1_ptr: *const f32,
    macro_w2_ptr: *const f32,
    macro_b2_ptr: *const f32,
    eps_max: f32,
    eps_speed: f32,
    eps_macro: f32,
    col_feats_ptr: *const f32,
    speed_gates_ptr: *const f32,
    s_chart: f64,
    log_n_norm: f64,
    out_col_deltas_ptr: *mut f64,
) -> f64 {
    if n_rows == 0 || n_layers == 0 {
        return 0.0;
    }

    let c_ins = slice::from_raw_parts(layer_c_in_ptr, n_layers);
    let c_outs = slice::from_raw_parts(layer_c_out_ptr, n_layers);
    let dilations = slice::from_raw_parts(layer_dilation_ptr, n_layers);
    let residuals = slice::from_raw_parts(layer_residual_ptr, n_layers);
    let w_offs = slice::from_raw_parts(layer_w_offsets_ptr, n_layers);
    let b_offs = slice::from_raw_parts(layer_b_offsets_ptr, n_layers);
    let w_flat = slice::from_raw_parts(weights_flat_ptr, weights_total_len);
    let b_flat = slice::from_raw_parts(biases_flat_ptr, biases_total_len);

    let c_in_0 = c_ins[0] as usize;
    let cf = slice::from_raw_parts(col_feats_ptr, 4 * c_in_0 * n_rows);

    let mut h_cur = vec![0.0f32; n_rows * 4 * c_in_0];
    for col in 0..4 {
        for c in 0..c_in_0 {
            let src_base = (col * c_in_0 + c) * n_rows;
            for r in 0..n_rows {
                h_cur[(r * 4 + col) * c_in_0 + c] = cf[src_base + r];
            }
        }
    }

    #[cfg(any(target_arch = "x86", target_arch = "x86_64"))]
    let use_avx2 = is_x86_feature_detected!("avx2") && is_x86_feature_detected!("fma");
    #[cfg(not(any(target_arch = "x86", target_arch = "x86_64")))]
    let use_avx2 = false;

    let max_m_in = c_ins.iter().map(|&v| (v as usize) * 4).max().unwrap_or(64);
    let mut mix_buf = vec![0.0f32; n_rows * 4 * max_m_in];
    let mut h_next: Vec<f32> = Vec::new();
    let n_chunks = if n_rows >= 256 { 16.min((n_rows + 127) / 128) } else { 1 };
    let chunk_r = (n_rows + n_chunks - 1) / n_chunks;

    for idx in 0..n_layers {
        let c_in = c_ins[idx] as usize;
        let c_out = c_outs[idx] as usize;
        let m_in = 4 * c_in;
        let dil = dilations[idx] as usize;
        let res = residuals[idx] != 0;
        let wo = w_offs[idx] as usize;
        let bo = b_offs[idx] as usize;
        let w_kmc = &w_flat[wo..wo + 3 * m_in * c_out];
        let bias = &b_flat[bo..bo + c_out];

        // Parallel D4 mix using persistent pool
        let mix_mp = SyncPtr::new(mix_buf.as_mut_ptr());
        let h_ref = &h_cur;
        parallel_for(n_chunks, 8, |ci| {
            let rs = ci * chunk_r;
            if rs >= n_rows { return; }
            let re = (rs + chunk_r).min(n_rows);
            unsafe { build_d4_mix_range(h_ref, mix_mp.ptr(), rs, re, c_in); }
        });

        h_next.resize(n_rows * 4 * c_out, 0.0);
        let out_mp = SyncPtr::new(h_next.as_mut_ptr());
        let mix_ro = &mix_buf[0..n_rows * 4 * m_in];
        parallel_for(n_chunks, 8, |ci| {
            let rs = ci * chunk_r;
            if rs >= n_rows { return; }
            let re = (rs + chunk_r).min(n_rows);
            unsafe {
                #[cfg(any(target_arch = "x86", target_arch = "x86_64"))]
                if use_avx2 && c_out == 16 {
                    conv1d_range_c16_avx2(mix_ro, h_ref, out_mp.ptr(), w_kmc, bias, n_rows, rs, re, m_in, dil, res);
                    return;
                }
                conv1d_range_portable(mix_ro, h_ref, out_mp.ptr(), w_kmc, bias, n_rows, rs, re, m_in, c_out, dil, res);
            }
        });
        std::mem::swap(&mut h_cur, &mut h_next);

        // Global anatomical context modulation right after layer (n_layers - 2)
        if n_layers >= 2 && idx == n_layers - 2 {
            let ch = c_out;
            let inv_r = 1.0f64 / (n_rows as f64);
            let mut mc = vec![0.0f64; 4 * ch];
            for r in 0..n_rows {
                let row = &h_cur[r * 4 * ch..(r + 1) * 4 * ch];
                for j in 0..(4 * ch) {
                    mc[j] += row[j] as f64;
                }
            }
            let mut mc32 = vec![0.0f32; 4 * ch];
            for j in 0..(4 * ch) {
                mc[j] *= inv_r;
                mc32[j] = mc[j] as f32;
            }
            let mut var = vec![0.0f64; 4 * ch];
            for r in 0..n_rows {
                let row = &h_cur[r * 4 * ch..(r + 1) * 4 * ch];
                for j in 0..(4 * ch) {
                    let d = (row[j] - mc32[j]) as f64;
                    var[j] += d * d;
                }
            }
            let mut sc32 = vec![0.0f32; 4 * ch];
            for j in 0..(4 * ch) {
                sc32[j] = ((var[j] * inv_r).max(1e-6)).sqrt() as f32;
            }

            let ctx_w = slice::from_raw_parts(ctx_w_ptr, ch * 7 * ch);
            let ctx_b = slice::from_raw_parts(ctx_b_ptr, ch);
            let mut g_in = vec![0.0f32; 7 * ch];
            let mut ctx_bias = vec![0.0f32; 4 * ch];

            for col in 0..4 {
                let p = PARTNER[col];
                let o0 = OPP0[col];
                let o1 = OPP1[col];
                for c in 0..ch {
                    g_in[c] = mc32[col * ch + c];
                    g_in[ch + c] = mc32[p * ch + c];
                    let a = mc32[o0 * ch + c];
                    let b = mc32[o1 * ch + c];
                    g_in[2 * ch + c] = a + b;
                    g_in[3 * ch + c] = (a - b).abs();
                    g_in[4 * ch + c] = sc32[col * ch + c];
                    g_in[5 * ch + c] = sc32[p * ch + c];
                    g_in[6 * ch + c] = sc32[o0 * ch + c] + sc32[o1 * ch + c];
                }
                for oc in 0..ch {
                    let wrow = &ctx_w[oc * 7 * ch..(oc + 1) * 7 * ch];
                    let mut s = ctx_b[oc];
                    for k in 0..(7 * ch) {
                        s += wrow[k] * g_in[k];
                    }
                    ctx_bias[col * ch + oc] = silu_f32(s);
                }
            }
            for r in 0..n_rows {
                let row = &mut h_cur[r * 4 * ch..(r + 1) * 4 * ch];
                for j in 0..(4 * ch) {
                    row[j] += ctx_bias[j];
                }
            }
        }
    }

    // Parallel Heads + h_inv construction
    let h_dim = c_outs[n_layers - 1] as usize;
    let head_w = slice::from_raw_parts(head_w_ptr, 3 * h_dim);
    let head_b = slice::from_raw_parts(head_b_ptr, 3);
    let use_speed = has_speed_head != 0 && !speed_gates_ptr.is_null();
    let head_sw = if use_speed { slice::from_raw_parts(head_speed_w_ptr, 3 * h_dim) } else { &[] };
    let head_sb = if use_speed { slice::from_raw_parts(head_speed_b_ptr, 3) } else { &[] };
    let sg = if use_speed { slice::from_raw_parts(speed_gates_ptr, 4 * 3 * n_rows) } else { &[] };

    let n_inv = 3 * h_dim;
    let mut h_inv = vec![0.0f32; n_inv * n_rows];
    let cd_mp = SyncPtr::new(out_col_deltas_ptr);
    let hinv_mp = SyncPtr::new(h_inv.as_mut_ptr());
    let h_final = &h_cur;

    parallel_for(n_chunks, 8, |ci| {
        let rs = ci * chunk_r;
        if rs >= n_rows { return; }
        let re = (rs + chunk_r).min(n_rows);
        for r in rs..re {
            for col in 0..4 {
                let hv = &h_final[(r * 4 + col) * h_dim..(r * 4 + col + 1) * h_dim];
                for k in 0..3 {
                    let hw = &head_w[k * h_dim..(k + 1) * h_dim];
                    let mut oa = head_b[k];
                    for c in 0..h_dim {
                        oa += hw[c] * hv[c];
                    }
                    let mut cd = eps_max * oa.tanh();
                    if use_speed {
                        let hsw = &head_sw[k * h_dim..(k + 1) * h_dim];
                        let mut ob = head_sb[k];
                        for c in 0..h_dim {
                            ob += hsw[c] * hv[c];
                        }
                        let bp = eps_speed * sigmoid_f32(ob);
                        cd += bp * sg[(col * 3 + k) * n_rows + r];
                    }
                    unsafe { *cd_mp.ptr().add((col * 3 + k) * n_rows + r) = cd as f64; }
                }
            }
            let base = r * 4 * h_dim;
            for c in 0..h_dim {
                let v0 = h_final[base + c];
                let v1 = h_final[base + h_dim + c];
                let v2 = h_final[base + 2 * h_dim + c];
                let v3 = h_final[base + 3 * h_dim + c];
                let mean = 0.25 * (v0 + v1 + v2 + v3);
                let mx = v0.max(v1).max(v2).max(v3);
                let d0 = v0 - mean;
                let d1 = v1 - mean;
                let d2 = v2 - mean;
                let d3 = v3 - mean;
                let std = (0.25 * (d0 * d0 + d1 * d1 + d2 * d2 + d3 * d3)).max(1e-6).sqrt();
                unsafe {
                    *hinv_mp.ptr().add(c * n_rows + r) = mean;
                    *hinv_mp.ptr().add((h_dim + c) * n_rows + r) = mx;
                    *hinv_mp.ptr().add((2 * h_dim + c) * n_rows + r) = std;
                }
            }
        }
    });

    // Parallel macro pooling across n_inv channels (48 channels)
    let pool_dim = 3 * n_inv + 1;
    let mut g_pool = vec![0.0f32; pool_dim];
    let gp_mp = SyncPtr::new(g_pool.as_mut_ptr());
    let inv_r = 1.0f64 / (n_rows as f64);
    let h_inv_ref = &h_inv;

    parallel_for(n_inv, 8, |j| {
        let row = &h_inv_ref[j * n_rows..(j + 1) * n_rows];
        let mut s = 0.0f64;
        for &v in row {
            s += v as f64;
        }
        let gm = (s * inv_r) as f32;
        let mut vs = 0.0f64;
        for &v in row {
            let d = (v - gm) as f64;
            vs += d * d;
        }
        let gs = ((vs * inv_r).max(1e-6)).sqrt() as f32;

        let gp90 = if n_rows > 1 {
            let mut qbuf = row.to_vec();
            let pos = 0.90 * ((n_rows - 1) as f64);
            let lo = pos as usize;
            let hi = (lo + 1).min(n_rows - 1);
            let frac = (pos - (lo as f64)) as f32;
            let (_, mid, right) = qbuf.select_nth_unstable_by(lo, |a, b| a.total_cmp(b));
            let v_lo = *mid;
            if hi == lo || right.is_empty() {
                v_lo
            } else {
                let mut v_hi = right[0];
                for &v in &right[1..] {
                    if v < v_hi {
                        v_hi = v;
                    }
                }
                v_lo * (1.0 - frac) + v_hi * frac
            }
        } else {
            row[0]
        };
        unsafe {
            *gp_mp.ptr().add(j) = gm;
            *gp_mp.ptr().add(n_inv + j) = gp90;
            *gp_mp.ptr().add(2 * n_inv + j) = gs;
        }
    });
    g_pool[3 * n_inv] = log_n_norm as f32;

    let mw1 = slice::from_raw_parts(macro_w1_ptr, macro_hid * pool_dim);
    let mb1 = slice::from_raw_parts(macro_b1_ptr, macro_hid);
    let mw2 = slice::from_raw_parts(macro_w2_ptr, macro_out_dim * macro_hid);
    let mb2 = slice::from_raw_parts(macro_b2_ptr, macro_out_dim);

    let mut m_hid = vec![0.0f32; macro_hid];
    for i in 0..macro_hid {
        let wrow = &mw1[i * pool_dim..(i + 1) * pool_dim];
        let mut s = mb1[i];
        for k in 0..pool_dim {
            s += wrow[k] * g_pool[k];
        }
        m_hid[i] = silu_f32(s);
    }

    let mut m_out = vec![0.0f32; macro_out_dim];
    for i in 0..macro_out_dim {
        let wrow = &mw2[i * macro_hid..(i + 1) * macro_hid];
        let mut s = mb2[i];
        for k in 0..macro_hid {
            s += wrow[k] * m_hid[k];
        }
        m_out[i] = s;
    }

    let a_macro = (eps_macro as f64) * (m_out[0] as f64).tanh();
    if macro_out_dim >= 2 {
        let b_macro = (eps_macro as f64) / (1.0 + (-(m_out[1] as f64).clamp(-20.0, 20.0)).exp());
        a_macro + b_macro * s_chart
    } else {
        a_macro
    }
}
