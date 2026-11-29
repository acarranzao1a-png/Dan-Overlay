# ISOR 3.3.1 Comparative Evaluation — `isor_2911`

Cutoff date: `2026-11-29` | Model version: `isor-rice-e4-moe-phys96` (`schema: e4_v1`, DanOverlay `3.3.1`) | Benchmark coverage: **1,280 / 1,280 Rice charts (100.0%)** (+ 102 baseline LN rows from `ISOR.csv`, 1,382 rows in [`isor_2911.csv`](./isor_2911.csv))

---

## 1. Algorithm Improvements So Far

From DanOverlay `3.3` ([`ISOR.csv`](../src/08_isor_engine/ISOR.csv)) through the intermediate `E3` milestone ([`isor_2611.csv`](../isor_2611/isor_2611.csv)) to **3.3.1 (Phase E4, `E4_T3_MoE_clean`)**, all changes targeted strictly the 4K Rice estimation pipeline with no changes to UI, skins, chart exporters, or baseline LN handling:

- **Error reduction on `n = 1,106` (shared with `Koishi`):** MAE decreased from **`0.1741`** (`3.3`, `71.79%` within `<= 0.20`) to **`0.1657`** (`E3`, `72.97%`), and further to **`0.1617`** in `3.3.1` (**73.42%** on 2-decimal rounded CSV predictions; `72.42%` unrounded OOF). That is a **`7.12%`** MAE reduction vs `3.3` CSV (**`7.54%`** vs `ISOR B0` `3.3` under Song-Group splits at `0.1749`) and **`2.41%`** vs `E3`.
- **Tail error compression:** severe outliers `abs(err) > 0.50` on `n = 1,106` dropped **`30.19%`** relatively, from `4.79%` (`3.3`) and `4.43%` (`E3`) down to **`3.35%`** in `3.3.1` (`0.45%` for `abs(err) > 1.00`).
- **Out-of-sample and full-scale generalization:** across all `1,280` Rice charts, MAE improved from `0.2047` (`3.3`) to **`0.1950`** (`-4.73%`); on the `616` `OOS616` maps never seen by legacy Ridge calibration, MAE fell from `0.1340` to **`0.1226`** (`-8.54%`, **`83.60%`** within `<= 0.20`); on `152` official packs (`1st -> Kappa`), exact Dan match rose from `120/152` (`MAE 0.3341`) to **`125/152` (`MAE 0.3049`)** nested OOF (**`126/152`, `MAE 0.3060`** in the exported production artifact).
- **Cross-algorithm standing:** on the strict `n = 1,101` 5-algorithm intersection, `ISOR 3.3.1` records the **highest `<= 0.20` hit rate (`73.57%`)** and **lowest P50 median error (`0.1200`)**; in separate pairwise runs it leads `Mixed`, `XDC1`, and `Roxy` on MAE, `<= 0.20`, and head-to-head (`55.67%`, `52.23%`, `61.84%`), while trailing `Koishi` globally on `n = 1,106` by `+0.0077 DP` MAE (`0.1617` vs `0.1540`, `549–557` / `49.64%`), driven by the legacy `OLD 486` subset (`0.2077` vs `0.1422`) even though `3.3.1` leads strongly on `NEW 620` (`0.1257` vs `0.1632`).

---

## 2. How It Was Improved

Every design step from `3.3` through `3.3.1` was evaluated under strict **nested `5×4` Song-Group cross-validation**, preventing rate-shifted duplicates (`x1.1`, `x1.2`, etc.) from spanning train/test folds and fitting all scalers and feature selectors strictly inside each training fold.

### 2.1 Contract Alignment, Mirror Invariance & Rate Monotonicity (`E0 → E2`)
- **Scale alignment and `C¹` smooth boundary gating:** unified prediction offset (`dp_v33 - 0.5`) and replaced the `3.3` step discontinuity at `12.0`/`15.0` with a cubic Hermite smooth gate (`[8.5, 10.0, 16.5, 18.0]` in `3.3.1`), smoothly blending the learned inner predictor with physical peripheral behavior.
- **Mirror symmetry (`D → N` / `S → J`):** symmetrical hand descriptors (`140 hand_sym_names`) and psychometric aggregators use order-invariant `max/min`/sum combinations across hands. Runtime verification on `10` mirrored `.osu` maps shows `0.0e+00` drift on `e4_psych`, `slices`, and `phys96`, and `<= 0.01 DP` end-to-end variation (attributable solely to fixed-precision upstream `MSD/SR` inputs).
- **Rate monotonicity:** verified across `20` charts scaled across `15` playback rates (`280` adjacent steps crossing both `12.5` and `15.5` DP boundaries), yielding `0 / 280` inversions pre-clamp and post-clamp (`max drop = 0.00 DP`) while improving real cross-rate `SlopeMAE` across `420` rate pairs to `0.2357` (`ratio = 0.945`).

### 2.2 Temporal, Psychometric & Spectral Feature Expansion (`E3 → E4`)
- **`E3` temporal block (`65 e3_temporal_names`):** slice strain trajectory, peak-to-plateau ratios, Gini/entropy density concentration, burst acceleration, and `msd_full` statistical summaries.
- **`E4` psychometric block (`20 e4_psych_names`):** `extract_e4_psychometric_features` replaces heuristic peak maxima with exact 2-level Toeplitz exponential fatigue filters (`_exp_decay_grid_np`) and vectorized quadratic psychometric root solvers targeting 96%-clear sustained hand, jack, trill, global, and joint strain (`e4_log_hand_eff_96`, `e4_log_joint_96`, `e4_fatigue_lift_96`, `e4_hand_balance_96`), alongside micro-transition pattern ratios (`e4_true_sjack_frac`, `e4_chord_jack_frac`, `e4_ovlp_trans_frac`, `e4_clean_alt_frac`).
- **SR-aligned slice & regime summaries (`34 sr_stat_names`):** active/dense/sparse slice distribution quantiles and transition ratios across the `10–13.5` and `13.5+` SR regimes.

### 2.3 Smooth `C¹` Band-Adaptive MoE & Physical `ISOR-Phys96` (`3.3.1`)
`E4_T3_MoE_clean` (`config/rice_model.json`, `2.29 MB`) upgrades the flat 2-member `E3` blend to a **5-expert smooth `C¹` Mixture-of-Experts** controlled by an inner band gate `[12.6, 13.4, 15.0, 15.8]` inside the `[8.5, 10.0, 16.5, 18.0]` outer ramp:

- **Direct-level tree experts:** `G_Hub45` (Huber-loss GBDT on 45 curated features) and `G_L1` (L1-loss GBDT) stabilize central predictions and limit sensitivity to label noise.
- **Residual kernel experts:** `S32_top65` (RBF-SVR predicting physical residual on Top-`65` selected features) and `RK32_tARD` (Matern-`3/2` Kernel Ridge with temporal-`ARD` scaling and `signed_log1p` + standard preprocessing) model smooth continuous surfaces.
- **Physical `Phys96_v2a` (`ISOR-Phys96`):** standalone physical expert using pairwise-stabilized Ridge + isotonic curve projection over psychometric 96%-clear predictors with zero dependency on historical benchmark Ridge targets (`SlopeMAE 0.2363`).
- **Adaptive weighting:** the middle plateau (`13.4–15.0`) blends tree stability and smooth kernels (`G_Hub45: 0.4805`, `RK32_tARD: 0.4199`, `Phys96_v2a: 0.0676`, `S32_top65: 0.0215`, `G_L1: 0.0103`), whereas the wings (`< 12.6` and `> 15.8`) shift smoothly to continuous kernel + physical extrapolation (`RK32_tARD: 0.6701`, `S32_top65: 0.2190`, `Phys96_v2a: 0.1110`), preventing tree leaf flat-lining near extremes.

### 2.4 Generalization Controls & Pack Overlap Audit
- **`REF-B` clean control (`E4_T6_REFB_clean`):** removing all `dp` features from `X` yields `0.1664 MAE` (`72.69%` raw on `1,106`), **`0.1202 MAE`** on `OOS616`, and `34/48` on content-disjoint official packs, confirming that gains come from physical/temporal predictors rather than prior-model memorization.
- **Content-hash pack audit:** hashing normalized chart contents revealed that `104 / 152` official packs share identical base charts with `bench_1280`; accordingly, `3.3.1` tracks strictly disjoint evaluation subsets (`pk48_disj = 48` official packs and `pr1274_disj = 1,274` practice charts).

### 2.5 Negative Hypotheses Tested & Rejected (`E3–E4`)

| Tested hypothesis | OOF outcome (`1,106`) | Decision & rationale |
| --- | --- | --- |
| Replace legacy Ridge backbone (`E8 REF-C`) | `0.1840` (`E4-lab`) / `0.2113` (`T7`) | Degrades MAE by `-0.022` to `-0.050` DP; Ridge preserves baseline scale alignment |
| Residual-only Top-K selection with unified tree (`E2_ressel`) | `0.1714` / `70.98%` (`120/152`) | Lost coarse level anchor compared to dedicated level + residual feature sets |
| Weak / interval `practice_1343` labels in core model (`E6`/`F3`) | `0.1783` / `66.64%` (`E6`) | Improved isolated practice accuracy at the cost of `-2` to `-5 pp` benchmark `<= 0.20` calibration |
| Flat full-range `1..20` training without MoE gating (`E4_fullsc`) | `0.1732` / `69.17%` | Without smooth MoE gating, `< 10` and `17+` extremes dilute mid-band `13–15` fits |
| Swap `HistGBDT_L1` into E3 / flat blend (`F1_3m` / `E5`) | `0.1656` (`71.88%`) | Lower `<= 0.20` rate than 2-member `GBDT + SVR` (`72.97%`) and 5-expert MoE (`73.42%`) |
| Ablate `Phys96_v2a` from E4 MoE (`E4_T5_MoE_noP96`) | `SlopeMAE 0.2453` (`+0.010`) | Removing `Phys96_v2a` degrades rate-pair monotonicity slope and disjoint pack MAE (`0.4248` vs `0.4124`) |

---

## 3. Results Obtained

### 3.1 ISOR Version Progression & E4 Audit

Precision note: exported benchmark CSVs (`ISOR.csv`, `isor_2611.csv`, `isor_2911.csv`) store `got` rounded to `2` decimal places (`f"{val:.2f}"`), which shifts marginal `0.201–0.204` errors relative to unrounded OOF predictions (`72.42%` raw vs `73.42%` CSV). `ISOR B0` evaluates the `3.3` architecture strictly under `5×4 Song-Group` splits.

| Dataset / Metric | ISOR 3.3 (`ISOR.csv`) | ISOR B0 (`3.3` Song-Group) | ISOR E2 (`A8b`) | ISOR E3 (`isor_2611`) | **ISOR 3.3.1 (E4, `isor_2911`)** |
| --- | --- | --- | --- | --- | --- |
| 1,106 shared (MAE / `<= 0.20`) | 0.1741 / 71.79 % | 0.1749 / 69.26 % | 0.1699 / 71.16 % | 0.1657 / 72.97 % (raw 72.24 %) | **0.1617 / 73.42 %** (raw 72.42 %) |
| Tail `abs(err) > 0.50` (`1,106`) | 4.79 % | 4.52 % | 4.43 % | 4.43 % | **3.35 %** (raw 3.44 %) |
| 1,114 high band 11–17 (MAE / `<= 0.20`) | 0.1776 / 71.54 % | 0.1789 / 68.94 % | 0.1737 / 70.74 % | 0.1693 / 72.53 % | **0.1655 / 72.80 %** |
| 1,280 full rice (MAE / `<= 0.20`) | 0.2047 / 67.27 % | 0.2055 / 65.00 % | 0.2015 / 66.56 % | 0.1979 / 68.05 % | **0.1950 / 68.12 %** |
| `OOS616` unseen by Ridge (MAE / `<= 0.20`) | 0.1340 / 82.31 % | 0.1313 / 79.55 % | 0.1271 / 80.84 % | 0.1233 / 82.63 % | **0.1226 / 83.60 %** |
| 152 official packs (OOF MAE / exact dans) | 0.3341 / 120 | 0.3341 / 120 | 0.3262 / 121 | 0.3133 / 124 | **0.3049 / 125** (live: 0.3060 / 126) |

**E4 architecture ablations, content-disjoint packs & cross-rate slopes (`5×4 Song-Group`):**

| `E4` Audit Metric (5×4 Unrounded OOF) | **ISOR 3.3.1 (`E4_T3_MoE_clean`)** | No `Phys96` (`E4_T5`) | Flat 3-mem (`E4_T1`) | `REF-B` Control (0 `dp` in `X`) | Pure `Phys96_v2a` |
| --- | --- | --- | --- | --- | --- |
| 1,106 shared (MAE / `<= 0.20`) | **0.1617 / 72.42%** | 0.1632 / 71.97% | 0.1629 / 71.52% | 0.1664 / 72.69% | 0.2113 / 60.67% |
| Tail `> 0.50` / `> 1.00` (`1,106`) | **3.44% / 0.45%** | 3.80% / 0.45% | 3.80% / 0.45% | 4.16% / 0.72% | 7.78% / 1.08% |
| `OLD 486` / `NEW 620` MAE | **0.2078 / 0.1256** | 0.2103 / 0.1264 | 0.2096 / 0.1263 | 0.2227 / 0.1223 | 0.2500 / 0.1811 |
| `OOS616` (MAE) / `1,280` (MAE) | **0.1225 / 0.1950** | 0.1231 / 0.1954 | 0.1232 / 0.1961 | 0.1202 / 0.2000 | 0.1795 / 0.2591 |
| `152` official packs (OOF MAE / dans) | **0.3049 / 125** | 0.3040 / 126 | 0.3092 / 125 | 0.3152 / 120 | 0.4534 / 96 |
| `48` content-disjoint packs (MAE / dans) | **0.4124 / 35** | 0.4248 / 34 | 0.4158 / 35 | 0.4070 / 34 | 0.5030 / 27 |
| `1,274` disjoint practice charts (round acc) | **55.1%** | 55.5% | 55.5% | 56.3% | 52.9% |
| Cross-rate slope `420` pairs (`SlopeMAE`) | **0.2357** | 0.2453 | 0.2391 | 0.2419 | 0.2363 |

### 3.2 Full Rice Scale Comparison (`n = 1,280` charts)

`ISOR` covers all **1,280 / 1,280 Rice charts (`100.0%`)** from `1st` to `Kappa+`. Other algorithms output `Invalid` outside their supported difficulty bounds, so their columns summarize metrics strictly on their respective covered sets (`n` shown in row 1).

| Metric (`1,280` scale) | ISOR 3.3 | ISOR E3 (`isor_2611`) | **ISOR 3.3.1 (E4)** | Koishi | Mixed | XDC1 | Roxy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Coverage on 1,280 rice | 1280 / 1,280 (100.0 %) | 1280 / 1,280 (100.0 %) | 1280 / 1,280 (100.0 %) | 1106 / 1,280 (86.4 %) | 1262 / 1,280 (98.6 %) | 1144 / 1,280 (89.4 %) | 1119 / 1,280 (87.4 %) |
| Accuracy `abs(err) <= 0.10` (on covered) | 37.81 % | 41.02 % | 42.58 % | 42.68 % | 37.48 % | 39.77 % | 35.92 % |
| Accuracy `abs(err) <= 0.15` (on covered) | 54.06 % | 57.11 % | 57.27 % | 58.86 % | 53.17 % | 54.90 % | 50.67 % |
| Accuracy `abs(err) <= 0.20` (benchmark) | 67.27 % | 68.05 % | 68.12 % | 70.89 % | 65.06 % | 66.87 % | 62.65 % |
| Median error (P50) | 0.1400 | 0.1300 | 0.1300 | 0.1225 | 0.1400 | 0.1400 | 0.1500 |
| Tail `abs(err) > 0.50` / `> 1.00` | 8.05 % / 1.41 % | 7.73 % / 1.25 % | 7.11 % / 1.33 % | 2.53 % / 0.09 % | 8.80 % / 1.27 % | 5.33 % / 0.52 % | 6.34 % / 1.34 % |
| MAE (on covered) | 0.2047 | 0.1979 | 0.1950 | 0.1540 | 0.2075 | 0.1803 | 0.2093 |
| RMSE (on covered) | 0.3107 | 0.3013 | 0.2949 | 0.2046 | 0.3020 | 0.2498 | 0.2966 |

### 3.3 High Competitive Band (`11–17`, `n = 1,114`) & Common 5-Algorithm Intersection (`n = 1,101`)

**A. High competitive band `11–17` (`n = 1,114` charts):**

| Metric (`11–17`, `n = 1,114`) | ISOR 3.3 | ISOR E3 (`isor_2611`) | **ISOR 3.3.1 (E4)** | Koishi | Mixed | XDC1 | Roxy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Coverage in 11–17 band (`n = 1,114`) | 1114 / 1,114 (100.0 %) | 1114 / 1,114 (100.0 %) | 1114 / 1,114 (100.0 %) | 1096 / 1,114 (98.4 %) | 1103 / 1,114 (99.0 %) | 1102 / 1,114 (98.9 %) | 1096 / 1,114 (98.4 %) |
| Accuracy `abs(err) <= 0.15` | 57.63 % | 61.31 % | 61.22 % | 59.40 % | 57.39 % | 55.81 % | 51.64 % |
| Accuracy `abs(err) <= 0.20` (benchmark) | 71.54 % | 72.53 % | 72.80 % | 71.53 % | 69.72 % | 67.97 % | 63.78 % |
| Tail `abs(err) > 0.50` | 5.03 % | 4.58 % | 3.59 % | 2.01 % | 3.99 % | 4.26 % | 5.02 % |
| MAE / RMSE | 0.1776 / 0.2682 | 0.1693 / 0.2549 | 0.1655 / 0.2446 | 0.1510 / 0.1996 | 0.1699 / 0.2275 | 0.1717 / 0.2314 | 0.1980 / 0.2740 |

**B. Strict common 5-algorithm intersection (`n = 1,101` identical charts, `100%` overlap):**

| Metric (`n = 1,101` identical) | ISOR 3.3 | ISOR E3 | ISOR 3.3.1 (E4) | Koishi | Mixed | XDC1 | Roxy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Common coverage | 1,101 / 1,101 (100.0 %) | 1,101 / 1,101 (100.0 %) | 1,101 / 1,101 (100.0 %) | 1,101 / 1,101 (100.0 %) | 1,101 / 1,101 (100.0 %) | 1,101 / 1,101 (100.0 %) | 1,101 / 1,101 (100.0 %) |
| Accuracy `abs(err) <= 0.10` | 40.78 % | 44.78 % | **45.87 %** | 42.69 % | 41.05 % | 40.24 % | 36.33 % |
| Accuracy `abs(err) <= 0.15` | 57.77 % | 61.67 % | **61.85 %** | 58.95 % | 57.58 % | 55.68 % | 51.14 % |
| Accuracy `abs(err) <= 0.20` (benchmark) | 71.93 % | 73.12 % | **73.57 %** | 71.03 % | 69.85 % | 67.85 % | 63.31 % |
| Median error (P50) | 0.1300 | **0.1200** | **0.1200** | 0.1223 | 0.1300 | 0.1400 | 0.1500 |
| Accuracy `abs(err) <= 0.30` | 86.19 % | 86.83 % | 87.01 % | **88.19 %** | 84.65 % | 84.92 % | 79.29 % |
| Accuracy `abs(err) <= 0.50` | 95.37 % | 95.64 % | 96.64 % | **97.55 %** | 95.91 % | 95.46 % | 94.46 % |
| Tail `abs(err) > 0.50` | 4.63 % | 4.36 % | 3.36 % | **2.45 %** | 4.09 % | 4.54 % | 5.54 % |
| Extreme tail `abs(err) > 1.00` | 0.54 % | 0.45 % | 0.45 % | **0.09 %** | 0.27 % | 0.45 % | 0.82 % |
| MAE | 0.1730 | 0.1651 | 0.1612 | **0.1534** | 0.1704 | 0.1743 | 0.2019 |
| RMSE | 0.2538 | 0.2406 | 0.2310 | **0.2034** | 0.2310 | 0.2392 | 0.2814 |

### 3.4 Separate 1-vs-1 Pairwise Comparisons (Strictly Shared Maps)

#### 3.4.1 `ISOR 3.3.1` vs `Koishi` (`n = 1,106` shared maps)
Evaluated **strictly** on the `n = 1,106` maps where **both** (`ISOR` and `Koishi`) emit valid numerical estimates. Global summary between `3.3.1 (E4)` and `Koishi`: `4/10` favorable global metrics, `3/7` bands by `abs(err) <= 0.20` accuracy, and `3/5` patterns; map-by-map head-to-head: **549–557** (0 ties, **49.64%** excl. ties), compared to 49.73% in `E3` and 47.38% in `3.3`.

| Metric (`n = 1,106` shared) | ISOR 3.3 | ISOR E3 (`isor_2611`) | **ISOR 3.3.1 (E4)** | Koishi | Delta (`3.3.1` vs `Koishi`) |
| --- | --- | --- | --- | --- | --- |
| Accuracy `abs(err) <= 0.10` | 40.69 % | 44.67 % | **45.75 %** | 42.68 % | +3.07 pp |
| Accuracy `abs(err) <= 0.15` | 57.69 % | 61.57 % | **61.75 %** | 58.86 % | +2.89 pp |
| Accuracy `abs(err) <= 0.20` (benchmark) | 71.79 % | 72.97 % | **73.42 %** | 70.89 % | +2.53 pp |
| Median error (P50) | 0.1300 | 0.1200 | **0.1200** | 0.1225 | -0.0025 |
| Accuracy `abs(err) <= 0.30` | 85.99 % | 86.62 % | 86.89 % | **88.16 %** | -1.27 pp |
| Accuracy `abs(err) <= 0.50` | 95.21 % | 95.57 % | 96.65 % | **97.47 %** | -0.81 pp |
| Tail `abs(err) > 0.50` | 4.79 % | 4.43 % | 3.35 % | **2.53 %** | +0.81 pp |
| Extreme tail `abs(err) > 1.00` | 0.54 % | 0.45 % | 0.45 % | **0.09 %** | +0.36 pp |
| MAE | 0.1741 | 0.1657 | 0.1617 | **0.1540** | +0.0078 |
| RMSE | 0.2556 | 0.2412 | 0.2316 | **0.2046** | +0.0270 |
| `OLD` subset (`n = 486`, MAE / `<= 0.20`) | 0.2181 / 58.64 % | 0.2151 / 60.70 % | 0.2077 / 60.70 % | 0.1422 / 72.84 % | +0.0656 / -12.14 pp |
| `NEW` subset (`n = 620`, MAE / `<= 0.20`) | 0.1397 / 82.10 % | 0.1271 / 82.58 % | **0.1257 / 83.39 %** | 0.1632 / 69.35 % | -0.0375 / +14.03 pp |
| Map-by-map head-to-head (W–L–T) | 524–582–0 (47.38 %) | 550–556–0 (49.73 %) | 549–557–0 (**49.64 %**) | 557–549–0 (50.36 %) | -8 |

**Breakdown by band (`ISOR 3.3.1` vs `Koishi`, `n = 1,106`)**

| Band | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `Koishi` MAE / `<= 0.20` | Leader (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `< 12` | 34 | 0.3412 / 38.24 % | 0.4074 / 26.47 % | 0.2532 / 44.12 % | Koishi (+5.88 pp) |
| `12–13` | 62 | 0.2984 / 50.00 % | 0.3006 / 45.16 % | 0.1765 / 62.90 % | Koishi (+12.90 pp) |
| `13–14` | 253 | 0.1692 / 71.15 % | 0.1671 / 71.54 % | 0.1488 / 73.52 % | Koishi (+2.37 pp) |
| `14–15` | 608 | 0.1283 / 81.09 % | 0.1300 / 80.92 % | 0.1498 / 72.53 % | ISOR (+8.55 pp) |
| `15–16` | 97 | 0.1736 / 64.95 % | 0.1873 / 62.89 % | 0.1162 / 79.38 % | Koishi (+14.43 pp) |
| `16–17` | 46 | 0.2065 / 58.70 % | 0.2024 / 71.74 % | 0.1669 / 56.52 % | ISOR (+2.17 pp) |
| `17+` | 6 | 0.2750 / 83.33 % | 0.3417 / 50.00 % | 0.5065 / 0.00 % | ISOR (+83.33 pp) |

**Breakdown by pattern (`ISOR 3.3.1` vs `Koishi`, `n = 1,106`)**

| Pattern | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `Koishi` MAE / `<= 0.20` | Leader (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `stamina` | 282 | 0.1416 / 80.50 % | 0.1482 / 78.72 % | 0.1369 / 75.18 % | ISOR (+5.32 pp) |
| `tech` | 206 | 0.1757 / 70.39 % | 0.1815 / 71.36 % | 0.1751 / 63.59 % | ISOR (+6.80 pp) |
| `jack` | 355 | 0.1545 / 76.34 % | 0.1542 / 76.62 % | 0.1472 / 72.96 % | ISOR (+3.38 pp) |
| `speed` | 250 | 0.1777 / 66.00 % | 0.1838 / 64.40 % | 0.1659 / 69.60 % | Koishi (+3.60 pp) |
| `course` | 13 | 0.2685 / 30.77 % | 0.2654 / 38.46 % | 0.1443 / 61.54 % | Koishi (+30.77 pp) |

#### 3.4.2 `ISOR 3.3.1` vs `XDC1` (`n = 1,144` shared maps)
Evaluated **strictly** on the `n = 1,144` maps where **both** (`ISOR` and `XDC1`) emit valid numerical estimates. Global summary between `3.3.1 (E4)` and `XDC1`: `10/10` favorable global metrics, `5/7` bands by `abs(err) <= 0.20` accuracy, and `5/5` patterns; map-by-map head-to-head: **574–525** (45 ties, **52.23%** excl. ties), compared to 51.81% in `E3` and 50.09% in `3.3`.

| Metric (`n = 1,144` shared) | ISOR 3.3 | ISOR E3 (`isor_2611`) | **ISOR 3.3.1 (E4)** | XDC1 | Delta (`3.3.1` vs `XDC1`) |
| --- | --- | --- | --- | --- | --- |
| Accuracy `abs(err) <= 0.10` | 39.95 % | 43.62 % | **45.10 %** | 39.77 % | +5.33 pp |
| Accuracy `abs(err) <= 0.15` | 56.91 % | 60.66 % | **60.75 %** | 54.90 % | +5.86 pp |
| Accuracy `abs(err) <= 0.20` (benchmark) | 70.98 % | 72.12 % | **72.20 %** | 66.87 % | +5.33 pp |
| Median error (P50) | 0.1400 | 0.1200 | **0.1200** | 0.1400 | -0.0200 |
| Accuracy `abs(err) <= 0.30` | 85.05 % | 85.75 % | **85.75 %** | 83.74 % | +2.01 pp |
| Accuracy `abs(err) <= 0.50` | 94.58 % | 94.93 % | **95.89 %** | 94.67 % | +1.22 pp |
| Tail `abs(err) > 0.50` | 5.42 % | 5.07 % | **4.11 %** | 5.33 % | -1.22 pp |
| Extreme tail `abs(err) > 1.00` | 0.52 % | 0.44 % | **0.44 %** | 0.52 % | -0.09 pp |
| MAE | 0.1793 | 0.1710 | **0.1674** | 0.1803 | -0.0129 |
| RMSE | 0.2627 | 0.2482 | **0.2397** | 0.2498 | -0.0101 |
| `OLD` subset (`n = 522`, MAE / `<= 0.20`) | 0.2259 / 58.05 % | 0.2224 / 59.96 % | 0.2163 / 59.20 % | 0.2239 / 57.09 % | -0.0076 / +2.11 pp |
| `NEW` subset (`n = 622`, MAE / `<= 0.20`) | 0.1402 / 81.83 % | 0.1277 / 82.32 % | **0.1263 / 83.12 %** | 0.1437 / 75.08 % | -0.0174 / +8.04 pp |
| Map-by-map head-to-head (W–L–T) | 548–546–50 (50.09 %) | 572–532–40 (51.81 %) | 574–525–45 (**52.23 %**) | 525–574–45 (47.77 %) | +49 |

**Breakdown by band (`ISOR 3.3.1` vs `XDC1`, `n = 1,144`)**

| Band | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `XDC1` MAE / `<= 0.20` | Leader (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `< 12` | 57 | 0.3426 / 38.60 % | 0.3754 / 36.84 % | 0.4363 / 33.33 % | ISOR (+5.26 pp) |
| `12–13` | 62 | 0.2984 / 50.00 % | 0.3006 / 45.16 % | 0.3023 / 33.87 % | ISOR (+16.13 pp) |
| `13–14` | 254 | 0.1698 / 70.87 % | 0.1677 / 71.26 % | 0.1681 / 67.32 % | ISOR (+3.54 pp) |
| `14–15` | 609 | 0.1286 / 80.95 % | 0.1303 / 80.79 % | 0.1413 / 74.71 % | ISOR (+6.24 pp) |
| `15–16` | 97 | 0.1736 / 64.95 % | 0.1873 / 62.89 % | 0.1878 / 65.98 % | XDC1 (+1.03 pp) |
| `16–17` | 46 | 0.2065 / 58.70 % | 0.2024 / 71.74 % | 0.2472 / 54.35 % | ISOR (+4.35 pp) |
| `17+` | 19 | 0.2974 / 52.63 % | 0.3200 / 47.37 % | 0.2258 / 52.63 % | Tie |

**Breakdown by pattern (`ISOR 3.3.1` vs `XDC1`, `n = 1,144`)**

| Pattern | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `XDC1` MAE / `<= 0.20` | Leader (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `stamina` | 289 | 0.1469 / 79.58 % | 0.1551 / 77.51 % | 0.1567 / 72.66 % | ISOR (+6.92 pp) |
| `tech` | 214 | 0.1827 / 68.69 % | 0.1865 / 70.56 % | 0.1929 / 59.81 % | ISOR (+8.88 pp) |
| `jack` | 361 | 0.1573 / 75.35 % | 0.1554 / 76.18 % | 0.1635 / 73.13 % | ISOR (+2.22 pp) |
| `speed` | 263 | 0.1841 / 65.02 % | 0.1890 / 63.88 % | 0.2043 / 60.84 % | ISOR (+4.18 pp) |
| `course` | 17 | 0.2794 / 35.29 % | 0.2953 / 41.18 % | 0.4071 / 17.65 % | ISOR (+17.65 pp) |

#### 3.4.3 `ISOR 3.3.1` vs `Mixed` (`n = 1,262` shared maps)
Evaluated **strictly** on the `n = 1,262` maps where **both** (`ISOR` and `Mixed`) emit valid numerical estimates. Global summary between `3.3.1 (E4)` and `Mixed`: `10/10` favorable global metrics, `3/7` bands by `abs(err) <= 0.20` accuracy, and `5/5` patterns; map-by-map head-to-head: **682–543** (37 ties, **55.67%** excl. ties), compared to 55.05% in `E3` and 52.30% in `3.3`.

| Metric (`n = 1,262` shared) | ISOR 3.3 | ISOR E3 (`isor_2611`) | **ISOR 3.3.1 (E4)** | Mixed | Delta (`3.3.1` vs `Mixed`) |
| --- | --- | --- | --- | --- | --- |
| Accuracy `abs(err) <= 0.10` | 38.11 % | 41.36 % | **43.03 %** | 37.48 % | +5.55 pp |
| Accuracy `abs(err) <= 0.15` | 54.44 % | 57.69 % | **57.84 %** | 53.17 % | +4.68 pp |
| Accuracy `abs(err) <= 0.20` (benchmark) | 67.83 % | 68.78 % | **68.78 %** | 65.06 % | +3.72 pp |
| Median error (P50) | 0.1400 | 0.1300 | **0.1300** | 0.1400 | -0.0100 |
| Accuracy `abs(err) <= 0.30` | 81.93 % | 82.49 % | **82.41 %** | 79.16 % | +3.25 pp |
| Accuracy `abs(err) <= 0.50` | 92.63 % | 92.95 % | **93.58 %** | 91.20 % | +2.38 pp |
| Tail `abs(err) > 0.50` | 7.37 % | 7.05 % | **6.42 %** | 8.80 % | -2.38 pp |
| Extreme tail `abs(err) > 1.00` | 0.87 % | 0.79 % | **0.87 %** | 1.27 % | -0.40 pp |
| MAE | 0.1962 | 0.1889 | **0.1864** | 0.2075 | -0.0211 |
| RMSE | 0.2875 | 0.2759 | **0.2715** | 0.3020 | -0.0305 |
| `OLD` subset (`n = 640`, MAE / `<= 0.20`) | 0.2505 / 54.22 % | 0.2484 / 55.62 % | 0.2447 / 54.84 % | 0.2651 / 54.84 % | -0.0204 / +0.00 pp |
| `NEW` subset (`n = 622`, MAE / `<= 0.20`) | 0.1402 / 81.83 % | 0.1277 / 82.32 % | **0.1263 / 83.12 %** | 0.1483 / 75.56 % | -0.0219 / +7.56 pp |
| Map-by-map head-to-head (W–L–T) | 637–581–44 (52.30 %) | 670–547–45 (55.05 %) | 682–543–37 (**55.67 %**) | 543–682–37 (44.33 %) | +139 |

**Breakdown by band (`ISOR 3.3.1` vs `Mixed`, `n = 1,262`)**

| Band | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `Mixed` MAE / `<= 0.20` | Leader (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `< 12` | 175 | 0.3615 / 36.57 % | 0.3671 / 36.57 % | 0.4811 / 29.14 % | ISOR (+7.43 pp) |
| `12–13` | 62 | 0.2984 / 50.00 % | 0.3006 / 45.16 % | 0.2526 / 43.55 % | ISOR (+6.45 pp) |
| `13–14` | 254 | 0.1698 / 70.87 % | 0.1677 / 71.26 % | 0.1609 / 72.83 % | Mixed (+1.97 pp) |
| `14–15` | 609 | 0.1286 / 80.95 % | 0.1303 / 80.79 % | 0.1499 / 73.73 % | ISOR (+7.22 pp) |
| `15–16` | 97 | 0.1736 / 64.95 % | 0.1873 / 62.89 % | 0.1677 / 72.16 % | Mixed (+7.22 pp) |
| `16–17` | 46 | 0.2065 / 58.70 % | 0.2024 / 71.74 % | 0.2202 / 60.87 % | Mixed (+2.17 pp) |
| `17+` | 19 | 0.2974 / 52.63 % | 0.3200 / 47.37 % | 0.1826 / 57.89 % | Mixed (+5.26 pp) |

**Breakdown by pattern (`ISOR 3.3.1` vs `Mixed`, `n = 1,262`)**

| Pattern | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `Mixed` MAE / `<= 0.20` | Leader (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `stamina` | 311 | 0.1643 / 76.21 % | 0.1708 / 73.95 % | 0.1799 / 73.31 % | ISOR (+2.89 pp) |
| `tech` | 237 | 0.2029 / 66.24 % | 0.2080 / 68.35 % | 0.2116 / 59.92 % | ISOR (+6.33 pp) |
| `jack` | 395 | 0.1787 / 71.39 % | 0.1759 / 72.15 % | 0.1965 / 69.62 % | ISOR (+1.77 pp) |
| `speed` | 285 | 0.1932 / 63.51 % | 0.1968 / 62.81 % | 0.2165 / 59.30 % | ISOR (+4.21 pp) |
| `course` | 34 | 0.3050 / 32.35 % | 0.3074 / 35.29 % | 0.4841 / 20.59 % | ISOR (+11.76 pp) |

#### 3.4.4 `ISOR 3.3.1` vs `Roxy` (`n = 1,119` shared maps)
Evaluated **strictly** on the `n = 1,119` maps where **both** (`ISOR` and `Roxy`) emit valid numerical estimates. Global summary between `3.3.1 (E4)` and `Roxy`: `10/10` favorable global metrics, `5/7` bands by `abs(err) <= 0.20` accuracy, and `4/5` patterns; map-by-map head-to-head: **666–411** (42 ties, **61.84%** excl. ties), compared to 60.83% in `E3` and 57.70% in `3.3`.

| Metric (`n = 1,119` shared) | ISOR 3.3 | ISOR E3 (`isor_2611`) | **ISOR 3.3.1 (E4)** | Roxy | Delta (`3.3.1` vs `Roxy`) |
| --- | --- | --- | --- | --- | --- |
| Accuracy `abs(err) <= 0.10` | 40.57 % | 44.24 % | **45.58 %** | 35.92 % | +9.65 pp |
| Accuracy `abs(err) <= 0.15` | 57.55 % | 61.22 % | **61.30 %** | 50.67 % | +10.63 pp |
| Accuracy `abs(err) <= 0.20` (benchmark) | 71.58 % | 72.56 % | **72.83 %** | 62.65 % | +10.19 pp |
| Median error (P50) | 0.1300 | 0.1200 | **0.1200** | 0.1500 | -0.0300 |
| Accuracy `abs(err) <= 0.30` | 85.70 % | 86.33 % | **86.33 %** | 78.46 % | +7.86 pp |
| Accuracy `abs(err) <= 0.50` | 94.82 % | 95.08 % | **95.98 %** | 93.66 % | +2.32 pp |
| Tail `abs(err) > 0.50` | 5.18 % | 4.92 % | **4.02 %** | 6.34 % | -2.32 pp |
| Extreme tail `abs(err) > 1.00` | 0.54 % | 0.45 % | **0.45 %** | 1.34 % | -0.89 pp |
| MAE | 0.1764 | 0.1689 | **0.1656** | 0.2093 | -0.0437 |
| RMSE | 0.2595 | 0.2465 | **0.2390** | 0.2966 | -0.0576 |
| `OLD` subset (`n = 499`, MAE / `<= 0.20`) | 0.2220 / 58.52 % | 0.2208 / 60.12 % | 0.2151 / 59.72 % | 0.2400 / 58.32 % | -0.0248 / +1.40 pp |
| `NEW` subset (`n = 620`, MAE / `<= 0.20`) | 0.1397 / 82.10 % | 0.1271 / 82.58 % | **0.1257 / 83.39 %** | 0.1846 / 66.13 % | -0.0589 / +17.26 pp |
| Map-by-map head-to-head (W–L–T) | 622–456–41 (57.70 %) | 660–425–34 (60.83 %) | 666–411–42 (**61.84 %**) | 411–666–42 (38.16 %) | +255 |

**Breakdown by band (`ISOR 3.3.1` vs `Roxy`, `n = 1,119`)**

| Band | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `Roxy` MAE / `<= 0.20` | Leader (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `< 12` | 50 | 0.3740 / 36.00 % | 0.4034 / 32.00 % | 0.5098 / 24.00 % | ISOR (+12.00 pp) |
| `12–13` | 61 | 0.2951 / 50.82 % | 0.2982 / 45.90 % | 0.2615 / 55.74 % | Roxy (+4.92 pp) |
| `13–14` | 253 | 0.1692 / 71.15 % | 0.1671 / 71.54 % | 0.1961 / 68.77 % | ISOR (+2.37 pp) |
| `14–15` | 608 | 0.1283 / 81.09 % | 0.1300 / 80.92 % | 0.1860 / 63.65 % | ISOR (+17.43 pp) |
| `15–16` | 97 | 0.1736 / 64.95 % | 0.1873 / 62.89 % | 0.1789 / 69.07 % | Roxy (+4.12 pp) |
| `16–17` | 46 | 0.2065 / 58.70 % | 0.2024 / 71.74 % | 0.2265 / 56.52 % | ISOR (+2.17 pp) |
| `17+` | 4 | 0.3575 / 75.00 % | 0.4575 / 25.00 % | 0.5600 / 25.00 % | ISOR (+50.00 pp) |

**Breakdown by pattern (`ISOR 3.3.1` vs `Roxy`, `n = 1,119`)**

| Pattern | `n` | `3.3.1` MAE / `<= 0.20` | `E3` MAE / `<= 0.20` | `Roxy` MAE / `<= 0.20` | Leader (`<= 0.20`) |
| --- | --- | --- | --- | --- | --- |
| `stamina` | 288 | 0.1454 / 79.86 % | 0.1533 / 77.78 % | 0.1844 / 69.44 % | ISOR (+10.42 pp) |
| `tech` | 208 | 0.1806 / 69.71 % | 0.1852 / 71.15 % | 0.2219 / 60.10 % | ISOR (+9.62 pp) |
| `jack` | 358 | 0.1581 / 75.70 % | 0.1552 / 76.54 % | 0.2039 / 64.25 % | ISOR (+11.45 pp) |
| `speed` | 251 | 0.1808 / 65.74 % | 0.1858 / 64.14 % | 0.2241 / 56.57 % | ISOR (+9.16 pp) |
| `course` | 14 | 0.2750 / 28.57 % | 0.2921 / 35.71 % | 0.4036 / 28.57 % | Tie |

### 3.5 Final Cross-Algorithm Summary Table

| Algorithm | Rice coverage (`1,280`) | MAE (`1,101`) | RMSE (`1,101`) | `<= 0.20` (`1,101`) | Tail `>0.50` / `>1.00` (`1,101`) | Pairwise MAE (`3.3.1` vs algo) | `ISOR 3.3.1` 1-vs-1 record |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **ISOR 3.3.1 (E4, `isor_2911`)** | 1,280 / 1,280 (100.0%) | 0.1612 | 0.2310 | 73.57% | 3.36% / 0.45% | 0.1950 / 68.12% (`n=1,280`) | Report reference baseline |
| ISOR E3 (`isor_2611`) | 1,280 / 1,280 (100.0%) | 0.1651 | 0.2406 | 73.12% | 4.36% / 0.45% | 0.1979 / 68.05% (`n=1,280`) | Previous build (`isor_2611`) |
| ISOR 3.3 (`ISOR.csv`) | 1,280 / 1,280 (100.0%) | 0.1730 | 0.2538 | 71.93% | 4.63% / 0.54% | 0.2047 / 67.27% (`n=1,280`) | Baseline (`3.3`) |
| Koishi | 1,106 / 1,280 (86.4%) | 0.1534 | 0.2034 | 71.03% | 2.45% / 0.09% | 0.1617 vs 0.1540 (`n=1,106`) | ISOR wins 549–557–0 (49.64%) |
| Mixed | 1,262 / 1,280 (98.6%) | 0.1704 | 0.2310 | 69.85% | 4.09% / 0.27% | 0.1864 vs 0.2075 (`n=1,262`) | ISOR wins 682–543–37 (55.67%) |
| XDC1 | 1,144 / 1,280 (89.4%) | 0.1743 | 0.2392 | 67.85% | 4.54% / 0.45% | 0.1674 vs 0.1803 (`n=1,144`) | ISOR wins 574–525–45 (52.23%) |
| Roxy | 1,119 / 1,280 (87.4%) | 0.2019 | 0.2814 | 63.31% | 5.54% / 0.82% | 0.1656 vs 0.2093 (`n=1,119`) | ISOR wins 666–411–42 (61.84%) |

---

## 4. Potential Estimation Failure Modes

Even after the `3.3.1 (E4)` upgrade, four concrete failure modes and operational boundaries remain visible in the validation data:

1. **Multi-stage `course` / medley charts (`n = 34` of `1,280`; `13` in `1,106`):** remain the highest-error category (`MAE 0.2671`, `30.8%` within `<= 0.20`). Course charts chain `4` heterogeneous stages with sharp stamina and pattern transitions; compressing the entire medley into chart-wide summary features obscures stage-specific bottleneck clears.
2. **`OLD 486` historical consensus vs `NEW 620` modern charts:** on modern `NEW 620` charts, `ISOR 3.3.1` reaches `MAE 0.1257` (`83.39%` `<= 0.20`) ahead of `Koishi` (`0.1632` / `69.35%`), whereas on historical `OLD 486` charts `ISOR 3.3.1` sits at `0.2077` (`60.70%`) vs `Koishi`'s `0.1422`. Older community Dan labels carry legacy rating conventions that cannot be eliminated without risking overfitting to historical dataset quirks.
3. **Residual tail outliers & out-of-band packs:** although `abs(err) > 0.50` tails fell `30.2%` relative to `3.3`, `3.35%` (`37/1,106`) exceed `0.50 DP` and `5` (`0.45%`) exceed `1.00 DP`. On strictly content-disjoint official packs (`pk48_disj`), OOF MAE is `0.4124` (`35/48` exact dans OOF; `0.4266` / `34/48` exported), partly amplified by integer-dan discretization relative to `~0.2 DP` consensus thresholds.
4. **LN exclusion boundary & upstream mirror rounding:** the `102` Long Note (`ln`) benchmark entries remain outside Rice 4K scope (`Invalid` baseline preserved verbatim from `ISOR.csv`). In addition, tiny `<= 0.01 DP` end-to-end mirror differences stem from fixed-precision rounding in upstream `MSD/SR` values, while `e4_psych`, `slices`, and `phys96` are exact `0.0e+00` mirror-invariant.
