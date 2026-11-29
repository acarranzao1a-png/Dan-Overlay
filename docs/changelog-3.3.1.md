# DanOverlay 3.3.1 — ISOR Accuracy, Biomechanical Physics & Smooth MoE

**Release date:** November 29, 2026
**Scope:** Algorithm-only maintenance release (`4K Rice` ISOR estimation engine & `config/rice_model.json`). UI, skins, chart exporter (`ISOR.csv`), Long Note (`LN`) estimation, and external binaries (`MinaCalc`, C#/Rust calculators) remain unchanged from [`DanOverlay 3.3`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/docs/changelog-3.3.md).

---

## Summary

`DanOverlay 3.3.1` upgrades the 4K Rice estimation pipeline in [`src/08_isor_engine/`](https://github.com/acarranzao1a-png/Dan-Overlay/tree/main/src/08_isor_engine) from the legacy calibrated Ridge/GBDT model (`3.3`) through temporal feature expansion (`E3`) to the `E4` smooth Mixture-of-Experts architecture (`isor-rice-e4-moe-phys96`, `schema: e4_v1`).

All development and model selection were carried out under strict **nested `5×4` Song-Group cross-validation** so rate-scaled variants (`x1.0`, `x1.1`, `x1.2`, etc.) of the same chart never span train and test folds, and feature selection / scaling are fitted inside each training fold.

Key measurable changes against `DanOverlay 3.3` ([`ISOR.csv`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/src/08_isor_engine/ISOR.csv)):

- **Common `1,106` Rice benchmark subset:** MAE improved from **`0.1741`** (`71.79%` within `<= 0.20 DP`) in `3.3` to **`0.1657`** (`72.97%`) in `E3` and **`0.1617`** (**`73.42%`** rounded CSV / `72.42%` unrounded OOF) in `3.3.1` (`-7.12%` MAE reduction vs `3.3` CSV; `-7.55%` vs `B0` Song-Group baseline `0.1749`).
- **Severe error tail reduction (`abs(err) > 0.50 DP`):** dropped `-30.19%` relatively on `n = 1,106`, from `4.79%` (`3.3`) and `4.43%` (`E3` CSV, `4.61%` unrounded) down to **`3.35%`** (`0.45%` for `abs(err) > 1.00 DP`).
- **Full `1,280` Rice scale & `OOS616` unseen charts:** MAE improved from `0.2047` (`3.3`) to **`0.1950`** (`68.12% <= 0.20`) across all `1,280` Rice charts (`1st -> Kappa+`), and from `0.1340` (`82.31%`) to **`0.1226`** (**`83.60%`**, raw `0.1225 / 82.63%`) on the `616` maps never seen by historical Ridge calibration (`OOS616`).
- **Cross-rate stability & official packs (`1st -> Kappa`):** rate-pair consistency improved to `SlopeMAE = 0.2357` across `420` real rate pairs (`0 / 280` monotonicity inversions across `20` charts × `15` rates); live exported accuracy on `152` official packs reached **`0.3060 MAE`** and **`126 / 152`** exact Dans (`34 / 48` on strictly content-disjoint packs).
- **Remaining gap vs `Koishi` (`1,106`):** `3.3.1` leads on `NEW 620` modern charts (`0.1257 MAE / 83.39%` vs `Koishi` `0.1632 / 69.35%`) and holds the highest `<= 0.20` accuracy on the `1,101` 5-algorithm intersection (`73.57%` vs `71.03%`), while still trailing `Koishi` in global `1,106` MAE (`0.1617` vs `0.1540`) due to historical `OLD 486` charts (`0.2077` vs `0.1422`).

Full benchmark tables are published in [`isor_2911/results_isor_2911.md`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/isor_2911/results_isor_2911.md) (English) and [`isor_2911/resultados_isor_2911.md`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/isor_2911/resultados_isor_2911.md) (Spanish), alongside predictions in [`isor_2911/isor_2911.csv`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/isor_2911/isor_2911.csv).

---

## 1. Contract Alignment, Mirror Invariance & Rate Monotonicity (`E0–E2`)

1. **Unified Scale Contract & Smooth `C¹` Boundary Blending:**
   - Replaced the discrete boundary jump in `3.3` (`12.0–15.0` step gate) with a smooth cubic Hermite transition window (`c1_ramp = [8.5, 10.0, 16.5, 18.0]`, operating on `dp - RICE_MODEL_DP_OFFSET` with `RICE_MODEL_DP_OFFSET = 0.5`).
   - Prevents sudden prediction discontinuities when increasing or reducing song playback rates near `12.5` or `15.5 DP`.
2. **Exact Mirror Symmetry Enforcement:**
   - Normalized column-pair features (`140 hand_sym_names`) and `e4_psych` psychometric aggregates use order-invariant `max`, `min`, symmetric averages, and hand-balance ratios.
   - Verified on `10` mirrored `.osu` charts (`D->N` / `S->J`): `0.0e+00` drift across `e4_psych`, `slices`, `phys96`, and model prediction at fixed upstream `MSD/SR`, with at most `<= 0.01 DP` end-to-end variation (`8/10` exact `0.00`) from fixed-precision upstream inputs.
3. **Song-Group Cross-Validation & Content-Disjoint Pack Audit:**
   - Replaced random/chart-level splits with grouped folds (`song_group_folds`) to eliminate rate-variant leakage between training and validation.
   - Content-hash deduplication revealed that `104 / 152` official packs share identical base charts with `bench_1280`; evaluation now reports strictly disjoint subsets (`48` official packs `pk48_disj` and `1,274` practice charts `pr1274_disj`).

---

## 2. Temporal, Psychometric & Spectral Feature Expansion (`E3–E4`)

Feature extraction in [`src/08_isor_engine/strain.py`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/src/08_isor_engine/strain.py) and [`src/02_runtime_bridge/primary_sr_bridge.py`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/src/02_runtime_bridge/primary_sr_bridge.py) was expanded cleanly with single-pass execution:

- **Base & Symmetry Descriptors:** `110 feature_names`, `11 curve_names`, `140 hand_sym_names`, and `30 bio_stat_names` (including `msd_full` summaries updated via [`src/07_model/feature_extractor.py`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/src/07_model/feature_extractor.py)).
- **`E3` Temporal Trajectory Block (`65 e3_temporal_names`):** window-to-window peak-to-plateau structure, Gini/entropy density concentration, burst acceleration, and sustained stamina decay features.
- **`E4` Psychometric 96%-Clear Physics (`20 e4_psych_names`):**
  - `extract_e4_psychometric_features` builds exact 2-level exponential fatigue filters via Toeplitz matrix products (`_toeplitz_for_tau`, `_exp_decay_grid_np`) and solves quadratic psychometric clear roots (`_solve_psych_roots`, `_solve_joint_psych_roots`) for sustained `96%`-clear effort across individual hands, jacks, trills, chords, and joint load (`e4_log_hand_eff_96`, `e4_log_joint_96`, `e4_fatigue_lift_96`, `e4_hand_balance_96`), plus micro-transition fractions (`e4_true_sjack_frac`, `e4_chord_jack_frac`, `e4_ovlp_trans_frac`, `e4_clean_alt_frac`).
- **SR-Aligned Slice & Regime Quantiles (`34 sr_stat_names`):**
  - `extract_sr_aligned_slices_and_stats` computes dense/mid/sparse active-slice quantiles and low- vs high-density regime ratios (`10–13.5` vs `13.5+`), reusing primary SR component curves cached inside `analyze_primary_sr(..., include_curves=False)` with zero redundant `sr_core` invocations.
- **Single-Pass Runtime Extractor (`extract_e4_bundle`):** consolidates tail-stripping (`_strip_ln_tails_to_tm`), psychometric extraction, E4 slice generation (`extract_e4_slices`), and SR-aligned stats into one pass with `0.0e+00` numerical discrepancy vs standalone extractors.

---

## 3. Model Architecture: Smooth `C¹` Band-Adaptive MoE & `ISOR-Phys96`

The pure-NumPy inference runtime in [`src/08_isor_engine/isor_engine.py`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/src/08_isor_engine/isor_engine.py) (`_hydrate_rice_model`, `_predict_e4_rice_model`) evaluates the `e4_v1` artifact [`config/rice_model.json`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/config/rice_model.json) (`trained_rows = 1,160`) using five orthogonal experts blended by an internal `C¹` band gate `[12.6, 13.4, 15.0, 15.8]` nested inside `[8.5, 10.0, 16.5, 18.0]`:

| Component | Type & Inputs | Target & Role | Inner Band Weight (`13.4–15.0`) | Wing Weight (`< 12.6` / `> 15.8`) |
| --- | --- | --- | --- | --- |
| `G_Hub45` | Huber GBDT bag (`_rice_gbdt_bag_predict`), 45 curated feats | Direct calibrated level in competitive core | `0.4805` | `0.0000` |
| `G_L1` | L1 GBDT bag (`_rice_gbdt_bag_predict`) | Median-robust direct level stabilizer | `0.0103` | `0.0000` |
| `RK32_tARD` | Matern-`3/2` Kernel Ridge + temporal-`ARD` (`_rice_kernel_block_predict`), `signed_log1p` | Smooth continuous residual surface & extrapolation | `0.4199` | `0.6701` |
| `S32_top65` | RBF-SVR residual on fold-selected Top-`65` (`_rice_kernel_block_predict`) | High-curvature local residual correction | `0.0215` | `0.2190` |
| `Phys96_v2a` | `ISOR-Phys96`: pairwise-stabilized Ridge + isotonic curve (`_rice_phys96_predict`, `_e4_slice_regime_summaries`) | Pure psychometric 96%-clear anchor (zero benchmark Ridge labels) | `0.0676` | `0.1110` |

This band-adaptive separation prevents tree leaf plateaus outside `[12.6, 15.8]`, shifting extrapolation smoothly onto continuous kernel and psychometric curves (`RK32_tARD + S32_top65 + Phys96_v2a`).

---

## 4. Benchmark Progression & Generalization Verification

| Version / Dataset | `1,106` MAE / `<= 0.20` | `> 0.50` Tail (`1,106`) | `1,114` (`11–17`) MAE / `<= 0.20` | `1,280` Full Rice MAE / `<= 0.20` | `OOS616` MAE / `<= 0.20` | `152` Official Packs (OOF MAE / Exact) |
| --- | --- | --- | --- | --- | --- | --- |
| `ISOR 3.3` (`ISOR.csv`) | `0.1741` / `71.79%` | `4.79%` | `0.1776` / `71.54%` | `0.2047` / `67.27%` | `0.1340` / `82.31%` | `0.3341` / `120` |
| `ISOR B0` (`3.3` Song-Group) | `0.1749` / `69.26%` | `4.52%` | `0.1789` / `68.94%` | `0.2055` / `65.00%` | `0.1313` / `79.55%` | `0.3341` / `120` |
| `ISOR E2` (`A8b_noM5`) | `0.1699` / `71.16%` | `4.43%` | `0.1737` / `70.74%` | `0.2015` / `66.56%` | `0.1271` / `80.84%` | `0.3262` / `121` |
| `ISOR E3` (`isor_2611`) | `0.1657` / `72.97%` | `4.43%` *(raw `4.61%`)* | `0.1693` / `72.53%` | `0.1979` / `68.05%` | `0.1233` / `82.63%` | `0.3133` / `124` |
| **`ISOR 3.3.1` (`E4`, `isor_2911`)** | **`0.1617` / `73.42%`** *(raw `72.42%`)* | **`3.35%`** *(raw `3.44%`)* | **`0.1655` / `72.80%`** | **`0.1950` / `68.12%`** | **`0.1226` / `83.60%`** | **`0.3049` / `125`** *(live `0.3060` / `126`)* |
| Clean Control `REF-B` (`0 dp` in `X`) | `0.1664` / `72.69%` | `4.16%` | `0.1701` / `72.26%` | `0.2000` / `67.27%` | `0.1202` | `0.3152` / `120` |

Pairwise `1-vs-1` results on strictly shared valid maps (`isor_2911.csv` 2-decimal outputs):
- vs `Mixed` (`n = 1,262`): `0.1864 / 68.78%` vs `0.2075 / 65.06%`, head-to-head `682–543–37` (`55.67%`).
- vs `XDC1` (`n = 1,144`): `0.1674 / 72.20%` vs `0.1803 / 66.87%`, head-to-head `574–525–45` (`52.23%`).
- vs `Roxy` (`n = 1,119`): `0.1656 / 72.83%` vs `0.2093 / 62.65%`, head-to-head `666–411–42` (`61.84%`).
- vs `Koishi` (`n = 1,106`): `0.1617 / 73.42%` vs `0.1540 / 70.89%`, head-to-head `549–557–0` (`49.64%`). On the strict `n = 1,101` common 5-algorithm set, `3.3.1` ranks `#1` in `<= 0.20` accuracy (`73.57%`) and P50 (`0.1200`), and `#2` in MAE (`0.1612`) behind `Koishi` (`0.1534`).

---

## 5. Optimizations Tested & Rejected (Negative Results)

The following approaches were benchmarked under nested Song-Group CV and explicitly left out of `3.3.1`:

1. **Replacing the legacy Ridge backbone (`E8 REF-C` / `E4_T7_REFC_P96`):** degraded `1,106` MAE to `0.1840–0.2113` (`-0.022` to `-0.050 DP`); the physical Ridge base remains necessary for global coarse scale alignment.
2. **Residual-only Top-K selection with a single unified tree (`E2_ressel`):** slipped to `0.1714 MAE / 70.98%` (`120/152` packs); keeping distinct level-targeted GBDTs (`G_Hub45`, `G_L1`) alongside residual kernels (`RK32_tARD`, `S32_top65`) performed better.
3. **Weak or interval-censored `practice_1343` supervision in core model (`E6_intprac` / `F3_wk08`):** shifted `<= 0.20` calibration down (`66.64%` / `70.34%` vs `72.42%` unrounded in `E4`), so `practice_1343` is retained strictly as an OOS sanity benchmark (`55.1%` disjoint round accuracy).
4. **Flat `1..20` full-scale training without MoE gating (`E4_fullsc`):** diluted mid-band precision (`0.1732 MAE / 69.17%`).
5. **Removing `Phys96_v2a` from MoE (`E4_T5_MoE_noP96`):** worsened cross-rate `SlopeMAE` (`0.2453` vs `0.2357`) and `48` content-disjoint pack MAE (`0.4248` vs `0.4124`).

---

## 6. Runtime Footprint & Verification Summary

Verified against the promoted `e4_v1` model in [`config/rice_model.json`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/config/rice_model.json) via `export_and_verify_e4.py`:

- **Artifact footprint:** `2,346.9 KB` (`2.29 MB`, `config/rice_model.json` `2,403,230` bytes) vs `<= 5.00 MB` budget (`PASS`).
- **Numerical parity (pure-NumPy runtime vs sklearn/offline):** `max_diff = 8.13e-08` across `1,414` charts; `Phys96_v2a` parity `1.94e-05` across `152` official packs.
- **Latency overhead (`5` `.osu` charts including `26.5k` and `28.7k` note courses):** incremental `E4` delta vs `E3` ranged from `+11.54 ms` (`2,098` notes, total `17.60 ms` = `15.79 ms` bundle + `1.81 ms` inference) to `+40.54 ms` (`28,678` notes, total `79.79 ms` = `76.64 ms` bundle + `3.16 ms` inference), within the `<= 50.0 ms` incremental budget (`PASS`).
- **Mirror invariance (`10` `.osu` charts):** `0.0e+00` max drift in `e4_psych`, `slices`, `phys96`, and fixed-input model inference; end-to-end DP delta `0.00` on `8/10` maps and `0.01` on `2/10` (`PASS`).
- **Monotonicity battery (`20` maps × `15` rates = `280` steps):** `20/20` crossed both `12.5` and `15.5 DP` transitions with `0 / 280` pre-clamp (`max drop = 0.00 DP`) and `0 / 280` post-clamp inversions (`PASS`).
- **Live pack verification (`152` official packs / `48` disjoint):** `0.3060 MAE`, `42.11% <= 0.20`, `126 / 152` exact Dans (`Beta 10/10`, `Delta 8/8`, `Epsilon 6/6`, `Zeta 10/10`, `Theta 4/4`, `Kappa 4/4`); `48` content-disjoint packs `0.4266 MAE`, `34 / 48` exact Dans.

---

## 7. Known Boundaries & Files Updated Since `3.3`

### Known Boundaries
- Multi-stage `course` charts remain the highest-error category (`0.2671 MAE`, `30.8% <= 0.20` on `13` shared `course` charts) because single chart-wide summaries compress heterogeneous stage clearances.
- `102` Long Note (`ln`) benchmark entries remain excluded from the Rice 4K engine.

### Core Files Updated Since DanOverlay `3.3`
- [`config/rice_model.json`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/config/rice_model.json) — promoted `isor-rice-e4-moe-phys96` (`schema: e4_v1`) weight & kernel bundle.
- [`src/08_isor_engine/isor_engine.py`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/src/08_isor_engine/isor_engine.py) — pure-NumPy `e4_v1` hydration, `MoE` band gate, `Phys96_v2a` evaluator, GBDT bag & Matern/RBF kernel predictors.
- [`src/08_isor_engine/strain.py`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/src/08_isor_engine/strain.py) — Toeplitz exponential fatigue filters, psychometric 96%-clear root solvers, SR-aligned slice regime summaries, and `extract_e4_bundle`.
- [`src/02_runtime_bridge/primary_sr_bridge.py`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/src/02_runtime_bridge/primary_sr_bridge.py) — lightweight curve cache & `include_curves` plumbing in `analyze_primary_sr` avoiding redundant `sr_core` calls.
- [`src/07_model/feature_extractor.py`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/src/07_model/feature_extractor.py) — `msd_full` & temporal alignment updates merged prior to E4.
- [`docs/changelog-3.3.1.md`](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/docs/changelog-3.3.1.md) & [`isor_2911/`](https://github.com/acarranzao1a-png/Dan-Overlay/tree/main/isor_2911) — `3.3.1` release notes, `1,382`-row benchmark export (`isor_2911.csv`), and bilingual evaluation reports.

---

**DanOverlay `3.3.1`** — Algorithm-only release: smoother physics-grounded `4K Rice` estimation, validated mirror & rate consistency, and full backwards compatibility with `3.3`.
