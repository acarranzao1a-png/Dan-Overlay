<p align="center">
  <a href="../../README.md">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="../../docs/assets/danoverlay-wordmark-light.png">
      <source media="(prefers-color-scheme: light)" srcset="../../docs/assets/danoverlay-wordmark-dark.png">
      <img alt="DanOverlay" src="../../docs/assets/danoverlay-wordmark-dark.png" width="220">
    </picture>
  </a>
</p>

<h1 align="center">ISOR Rewrite</h1>

<p align="center">
  <b>Psychophysical-Generative 4K Dan Estimation Engine</b><br>
  A self-contained, first-principles difficulty engine for DanOverlay 4.0 (osu!mania 4K Rice &amp; Hybrid).
</p>

<p align="center"><img src="../../docs/assets/hairline.png" width="100%" height="3" alt=""></p>

<table align="center">
  <tr>
    <td align="center" width="25%"><h2>0.1662 / 0.0779</h2><sub><b>MAE (&cap; Koishi, 1,106 maps)</b><br>Unseen (OOF) &middot; Full Fit* (in-sample)</sub></td>
    <td align="center" width="25%"><h2>70.9% / 91.7%</h2><sub><b>&le; &plusmn;0.20 (&cap; Koishi, 1,106)</b><br>ALL 1,295: 65.3% &middot; 88.9%</sub></td>
    <td align="center" width="25%"><h2>1,295 / 1,295</h2><sub><b>100% Rice/Hybrid Coverage</b><br>1st Dan to Theta</sub></td>
    <td align="center" width="25%"><h2>0.00 / 0 inv.</h2><sub><b>Exact D4 &amp; Rate Guarantees</b><br>Zero mirror drift &middot; 0/200 rate inversions</sub></td>
  </tr>
</table>

<p align="center"><sub><b>DanOverlay 4.0</b> &middot; Model <code>isor-rewrite-4.0</code> (<code>config/isor_rewrite_model.json</code>) &middot; Evaluation date: <b>December 19, 2026</b> &middot; <a href="https://github.com/LeoBlackMT/VSRG-DanEstimation-Benchmark">Leo_Black's VSRG DanEstimation Benchmark</a> (1,295 Rice/Hybrid + 102 LN), Official Historic Reform Dan Packs, and Community Practice Packs.</sub></p>

**ISOR Rewrite** is DanOverlay 4.0's default difficulty engine for **osu!mania 4K Rice and Hybrid** charts. Unlike earlier ISOR generations (archived in `archive/isor_3_3_1_e4/`), ISOR Rewrite computes Dan **without** MinaCalc (`msd.exe`), **without** Sunny SR, and with **zero** ML frameworks (`scipy`, `torch`, `sklearn`, `pandas`) at runtime. It runs in pure NumPy accelerated by a small zero-dependency Rust shared library (`isor_v4_core`).

> [!IMPORTANT]
> **Operational Scope &amp; Coexistence**
> - **4K Rice &amp; Hybrid (`ln_ratio <= 0.18`):** Scored directly by **ISOR Rewrite** across the **Dan Reform** (1st Dan &rarr; Kappa), **Celestial** and **Signicial** ladders.
> - **4K Long Note (`ln_ratio > 0.18`) &amp; 7K Mode:** Delegated automatically to the **Legacy** pipeline (`src/07_model/`), stamped with `engine="legacy"` and `isor_delegated_reason` for honest attribution.
> - **Legacy Engine Preserved:** Users can switch freely between `ISOR` and `Legacy` in DanOverlay settings. Shoegazer, LN Course, and 7K remain on Legacy.

<br>

<img src="../../docs/assets/ticks.png" height="9" alt="">

## Table of Contents

<table>
  <tr>
    <td width="50%"><b>1.</b> <a href="#1-why-rewrite-isor-rewrite-vs-isor-331-e4">Why Rewrite: ISOR Rewrite vs. ISOR 3.3.1 (E4)</a></td>
    <td width="50%"><b>5.</b> <a href="#5-untouched-holdouts-official-packs--practice-packs">Untouched Holdouts, Official Packs &amp; Practice Packs</a></td>
  </tr>
  <tr>
    <td width="50%"><b>2.</b> <a href="#2-how-isor-rewrite-works-architecture">How ISOR Rewrite Works (Architecture)</a></td>
    <td width="50%"><b>6.</b> <a href="#6-the-7-verification-gates">The 7 Verification Gates</a></td>
  </tr>
  <tr>
    <td width="50%"><b>3.</b> <a href="#3-data-provenance-validation-protocol--full-fit-vs-unseen">Data Provenance, Validation Protocol &amp; Full Fit vs. Unseen</a></td>
    <td width="50%"><b>7.</b> <a href="#7-known-limitations-where-competitors-still-win">Known Limitations (Where Competitors Still Win)</a></td>
  </tr>
  <tr>
    <td width="50%"><b>4.</b> <a href="#4-benchmark-results-december-19-2026">Benchmark Results (December 19, 2026)</a></td>
    <td width="50%"><b>8.</b> <a href="#8-runtime-contract-scale-alignment--module-structure">Runtime Contract, Scale Alignment &amp; Module Structure</a></td>
  </tr>
</table>

<br>

<img src="../../docs/assets/ticks.png" height="9" alt="">

## 1. Why Rewrite: ISOR Rewrite vs. ISOR 3.3.1 (E4)

ISOR 3.3.1 (E4) wrapped external calculators (`MinaCalc msd.exe`, `Sunny SR`, and `msd527`) inside heuristic triangulation rulers and a post-hoc Mixture-of-Experts corrector. Any blind spot or binary bug in those third-party calculators leaked into ISOR, and rate monotonicity had to be patched externally with anchor-bracket clamping.

**ISOR Rewrite replaces that entire stack with an original motor-control core:**

| Dimension | Previous ISOR 3.3.1 (E4) *(archived)* | **ISOR Rewrite (DanOverlay 4.0)** |
| :--- | :--- | :--- |
| **Core Paradigm** | Meta-ensemble over external calculators (`Sunny SR` + `MinaCalc MSD` + `msd527`) | **Original psychophysical-generative motor simulator** + D4 Graph-TCN + monotone calibrators |
| **External Calculators in Dan Math** | Required `msd.exe`, `msd527.exe`, and `sr_core` | **Zero** (`display_scores` runs concurrently *only* for optional UI MSD/QSR display badges) |
| **Human Gameplay Grounding** | Fitted solely on Dan labels | **Pre-calibrated on real osu!mania 4K scores** (Beta-IRT, zero Dan labels) before Dan fitting |
| **Symmetry / Mirror Invariance** | Approximate (up to `0.01` DP drift from external binaries) | **Exact `0.00e+00` across all 8 symmetries of $D_4$** (mirror, hand-swap, intra-hand flips) |
| **Rate Monotonicity (HT/NM/DT/Lazer)** | Post-hoc PAVA clamps &amp; multi-run anchor bracketing | **Strict monotonicity by construction** (`0 / 200` inversions, `0` flat steps, single pass) |
| **Course / Break-Removal Physics** | Fixed-window slices | **3-compartment fatigue + event-driven asymmetric recovery tanks** (`38 / 38` strict break sensitivity) |
| **Runtime Dependencies** | Python + NumPy + external C++/Rust CLIs | **Pure NumPy + optional Rust cdylib** (zero `scipy`, `torch`, `sklearn`, or `msd.exe`) |
| **Live Strain Graph &amp; Breakdown** | Sunny SR (`Jbar`, `Pbar`, `Xbar`, `Abar`) | **Native motor-unit strain graph &amp; 4-axis breakdown** (Jack/Wrist, Stream/HKB, Tech/Reading, Stamina $`W'_{\text{bal}}`$) |
| **`17+` Extreme Band (Unseen)** | `0.370` MAE | **`0.314` MAE** (vs. Koishi `0.507`, Roxy `0.560`) |
| **`&cap; Koishi` MAE (1,106 shared)** | **`0.1617`** *(with OLD-fitted backbone)* | `0.1662` Unseen OOF / `0.0779` Full Fit *(in-sample)* |

*Tradeoff stated plainly:* Moving off MinaCalc + Sunny SR trades **`+0.0045` MAE** on `&cap; Koishi` Unseen (`0.1662` vs. E4's `0.1617`) for complete independence from third-party calculators, exact `0.00e+00` symmetry invariance, native single-pass rate monotonicity, `38/38` break-removal sensitivity, and stronger `17+` tail behavior.

<br>

<img src="../../docs/assets/ticks.png" height="9" alt="">

## 2. How ISOR Rewrite Works (Architecture)

Rather than recombining external star-rating scores, ISOR Rewrite solves a physical inverse problem:

> **What latent human skill level $\theta^*$ makes a stochastic model of fingers, wrists, bimanual coordination, visual reading, and neuromuscular fatigue achieve 96% ScoreV1 accuracy on this chart?**

```mermaid
flowchart TD
    IN["Beatmap + Rate"] --> ROUTE{"4K Rice/Hybrid?"}
    ROUTE -- "7K or LN > 18%" --> LEG["Legacy Pipeline"]

    ROUTE -- "Yes" --> PARSE["D4 Canonical Parser"]
    ROUTE -- "Parallel (UI only)" --> DISP["Optional MSD / QSR Badges"]

    PARSE --> KIN["Kinematics Extractor (Rust / NumPy)"]

    subgraph BACKBONES["Dual Psychophysical Backbones"]
        direction LR
        PHYS_A["Motor Physics"] --> ROOT_A["b50, z50"]
        TCN["D4 Graph-TCN"] --> MOD["Note Deltas"]
        MOD --> PHYS_B["TCN Motor Physics"]
        PHYS_B --> ROOT_B["b_tcn, z_tcn"]
    end

    KIN --> PHYS_A
    KIN --> TCN

    ROOT_A --> FEAT["405-D Event-Driven Features"]
    ROOT_B --> FEAT

    subgraph ENSEMBLE["4 Physics-Anchored Specialists"]
        direction LR
        S1["MonoCore GBDT (50%)"]
        S2["MonoTail GBDT (5%)"]
        S3["SharpLap Kernel (35%)"]
        S4["ARD-Tail Kernel (10%)"]
    end

    FEAT --> S1
    FEAT --> S2
    FEAT --> S3
    FEAT --> S4

    S1 --> BLEND["Weighted Blend (dan_raw)"]
    S2 --> BLEND
    S3 --> BLEND
    S4 --> BLEND

    BLEND --> DP["Dan Reform + Celestial + Signicial (+0.5 DP)"]
    PHYS_A --> GRAPH["Live Strain Graph"]
    PHYS_A --> AXES["4-Axis Breakdown"]
```

### 2.1 Key Components
1. **D4 Canonical Parser (`isor_core/chart_parser.py`):** Shifts the first note to $t = 0$ ms, scales timestamps by $1 / r$, and maps every chart to its unique deterministic representative under the 8-element hand/finger symmetry group $D_4$. Every downstream layer inherits exact `0.00e+00` bitwise invariance to mirroring, hand swapping, and leading silence.
2. **Stochastic Human Motor Physics (`isor_core/motor_physics.py`):** Models per-note timing variance $\sigma_i(\theta)$ from:
   - Wing–Kristofferson baseline jitter (`7.5 ms`) and entropy-gated reading load,
   - true same-hand jack refractory ceilings (chordjacks, minijacks, anchors, split-jump trills) separated from forearm-rocking alternating returns, with ballistic vibro saturation,
   - Zatsiorsky finger enslaving and HKB anti-phase alternation dynamics (decoupling periodic roll reading ease from physical finger speed limits),
   - 3-compartment neuromuscular fatigue on a `0.25 s` causal grid (Fast Central, Asymmetric Skiba $W'_{\text{bal}}$, Marathon Aerobic),
   - ScoreV1 OD hit-window projection (`erf`) with multi-scale row-smoothed $L_q$ choke pooling and a Bayesian sprint buffer, solved to unique monotone roots $`\theta^{\ast}(96\%)`$ and $`\theta^{\ast}(98\%)`$.
3. **D4-Equivariant Anatomical Graph-TCN (`isor_core/residual_encoder.py`):** A pure-NumPy 2-seed ensemble (dilated convolutions `1, 2, 4, 8, 16`) over `(4 cols × 24 dimensionless rate-invariant channels)`. Each finger mixes anatomically symmetric messages from itself, its same-hand partner (`c ^ 1`), and opposite-hand sum/asymmetry, emitting monotonic speed-gated residual modulations $\delta(c, r) = a + b^+\cdot s$.
4. **405-D Event-Driven Calibration (`isor_core/power_duration.py`, `engine.py`):** Both backbones (`w_b50 = 0.45`, `w_btcn = 0.55`) feed 405 phase-invariant features (**335 strictly rate- &amp; break-monotone**, **70 strictly invariant**), including **35 exact continuous-time critical-skill quantile roots** $\theta^*(\tau, q)$, unattenuated Power-Duration curves, conditional per-pattern peak speeds, and event-driven asymmetric recovery tanks (no fixed 15s/30s bin walls). Four specialists combine with $C^\infty$ unit-slope tail anchors:
   - `50%` L1-Heavy Monotone Core GBDT (`6 L1 + 2 L2`, $\alpha=0.34, b_{\text{hi}}=15.2$)
   - `5%` Tail-Augmented Monotone GBDT (`3 L2 + 3 L1`, $\alpha=0.40, b_{\text{hi}}=15.0$)
   - `35%` Break-Safe Sharp-Laplacian/Matérn-3/2 Kernel (`K=165`, 5 break-jumping columns excluded)
   - `10%` Break-Safe Balanced ARD-Tail Kernel (`K=145`, Laplacian/Matérn-3/2/RBF)
5. **Optional Rust Native Core (`isor_core/rust_core/`):** Zero-dependency `isor_v4_core.dll` (Windows) / `libisor_v4_core.so` (Linux) accelerates kinematics, root solving, and the 35-root curve ~35–50&times;, with automatic pure-NumPy fallback (`< 1e-4` Dan parity, zero `scipy`).

<br>

<img src="../../docs/assets/ticks.png" height="9" alt="">

## 3. Data Provenance, Validation Protocol &amp; Full Fit vs. Unseen

### 3.1 Exact Dataset Roles &amp; Splits

Every dataset is deduplicated by `geometry_hash` so identical charts across packs or rates cannot silently cross split boundaries.

| Dataset | Exact Role | What Is Excluded From Training | How Labels Are Weighted |
| :--- | :--- | :--- | :--- |
| **Real osu!mania 4K Gameplay Scores** *(osu! API v2, Beta-IRT)* | Pretrains Pillar 1 motor physics (Stage 2A) &amp; Graph-TCN (Stage 2.5); mild human anchor in fine-tuning | **`val_zeroshot`** (`679` maps / `9,752` scores evaluated in Gate 1) | Zero Dan labels — empirical player accuracy curves only |
| **Leo Black VSRG Benchmark** *(1,295 Rice/Hybrid, eval. Dec 19, 2026)* | **`1,262`** non-`new18` / non-`new15_speed` charts (`bench_train`) + **`495`** real multi-rate pairs | **`new18`** (`18` charts) &amp; **`new15_speed`** (`15` charts) — **never trained in any stage** | Highest weight (`1.00`, band-balanced); exact continuous Dan targets |
| **Official Historic Reform Packs** *(`1st` &rarr; `Kappa`)* | **`49`** geometry-disjoint official charts (`official_extra`, folded by song group) | Overlapping `104 / 152` charts already present in benchmark are deduplicated | High anchor weight (`0.85–0.90`), `±0.12` integer dead-zone |
| **Community Practice Packs** *(`10th` &rarr; `Epsilon`)* | ~80% of geometry-disjoint packs (`practice_train`, folded by `pack_id`) | **`practice_holdout`** (`10` entire packs / **`264` charts**) — **never trained in any stage** | Down-weighted weak supervision (`0.04` Stage 4, `0.14–0.22` Stages 2B–3) with `±0.42` **Dan-tier-only dead-zone** (zero gradient inside the target integer, ignoring noisy Low/Mid/High subtiers) |

### 3.2 Exact Scope of the 5-Fold Unseen (OOF) Evaluation

To avoid overstating independence, here is **exactly** what is held out per fold vs. shared globally:

- **Evaluated strictly out-of-fold across 5 song-grouped folds** (all rate variants of a song stay in the same fold):
  - Pillar 2 D4-Equivariant Graph-TCN (`stage3_v4_5_oof_folds.json`).
  - All Stage-4 calibration specialists (`MonoCore GBDT`, `MonoTail GBDT`, `SharpLap Kernel`, `ARD-Tail Kernel`), feature scalers, ARD weights, and the `RateSlopeLaw` augmentation model.
  - Note: the shipped `config/isor_rewrite_model.json` uses a 2-seed TCN bag (folds `[1, 4]`) paired with Stage-4 specialists fit on all development songs (`bench_train` + `official_extra` + `practice_train`).
- **Shared globally across folds (not refit per fold):**
  - Low-DOF Stage-2B motor-physics parameters (`motor_physics`, `dan_spline`) and Stage-3 base physics parameters, which are regularized with multi-source balanced weighting and the real-human Beta-IRT anchor. *(Because those global physics scalars were fitted on `bench_train`, `Unseen` is a strong Stage-3/4 song-grouped OOF check—not a full nested refit of the base physics equations.)*
- **Strictly untouched by ALL stages (including base physics and Full Fit):**
  - `new18` (`18` charts), `new15_speed` (`15` charts), `practice_holdout` (`264` charts / 10 packs), and Gate-1 `val_zeroshot` (`9,752` real scores / `679` maps).

### 3.3 Full Fit vs. Unseen — Honest Interpretation (and Why We Report Both)

There is a **large, real gap** between **Full Fit** and **Unseen**:

- **`Full Fit` (`0.0779` &cap; Koishi MAE, `91.7%` &le; 0.20):** **In-sample** performance of the shipped model on charts whose song families were seen during Stage-3/4 training. Sharp SVR kernels (`Laplacian` / `Matérn-3/2`) and depth 5–6 GBDTs fit training neighborhoods tightly, so `Full Fit` must **never** be read as expected accuracy on brand-new charts.
- **`Unseen` (`0.1662` &cap; Koishi MAE, `70.9%` &le; 0.20):** Out-of-fold performance when held-out songs are removed from the TCN and all Stage-4 specialists. **This (`0.1662`, and `0.2050` on untouched `new15_speed`) is the honest estimate for a chart the model has never seen.**

**Why report both — and what actual advantage this gives:**
1. **No hidden overfitting during selection:** Because we see the `+0.0883` Dan gap openly, model candidates were promoted by **Unseen OOF + untouched holdouts + Hard Gates**, not by chasing lower Full Fit.
2. **Map A vs. Map B behavior stays constrained by physics:** If **Map A** is in the training benchmark and **Map B** is a similar unseen chart, a memorized lookup table has no physical constraints on Map B. ISOR Rewrite cannot guarantee zero gap between Map A (`Full Fit`) and Map B (`Unseen`)—no empirical model with `0.0779` in-sample vs. `0.1662` OOF can—but its **structural invariants** enforce coherent behavior on Map B: exact `0.00e+00` mirror invariance, `0/200` rate inversions, `38/38` break sensitivity, and smooth $C^\infty$ unit-slope extrapolation in extreme bands (`17+`).
3. **100% transparent comparison:** Several external engines abstain on hard/edge bands (`< 10`, `17+`, or newly added maps) without disclosing training overlap. Publishing **both** Full Fit and Unseen alongside `100%` coverage lets reviewers judge the engine directly on shared maps without cherry-picking.

<p align="center"><img src="assets/benchmark_fit_optimism.png" width="100%" alt="Full Fit vs Unseen gap"></p>

<br>

<img src="../../docs/assets/ticks.png" height="9" alt="">

## 4. Benchmark Results (December 19, 2026)

Evaluated on **December 19, 2026** against [Leo_Black's VSRG DanEstimation Benchmark](https://github.com/LeoBlackMT/VSRG-DanEstimation-Benchmark) (**1,295** Rice/Hybrid + **102** LN = **1,397** total; raw row-by-row predictions exported in [ISOR_Rewrite_FullFit.csv](ISOR_Rewrite_FullFit.csv) and [ISOR_Rewrite_Unseen.csv](ISOR_Rewrite_Unseen.csv)). Because external engines abstain on different subsets, fair head-to-head comparisons use the **exact 1,106-map shared intersection (`&cap; Koishi`)** alongside each engine's coverage of all 1,295 Rice/Hybrid charts.

### 4.1 Overall Leaderboard

**All 1,295 maps**

| Engine | Evaluation Type | Coverage *(of 1,295)* | ALL MAE | ALL &le; &plusmn;0.20 | Balanced-6 | SlopeMAE |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **ISOR Rewrite (Full Fit\*)** | Original &middot; **In-sample (dev songs)** | **1,295 (100.0%)** | **0.0910** | **88.9%** | **0.1248** | **0.1170** |
| **Koishi 5.1** | External &middot; Partial | 1,106 (85.4%) | 0.1540 | 70.9% | &mdash; | **0.1746** |
| **ISOR 3.3.1 (E4)** | Archived &middot; MinaCalc+Sunny *(OLD-fitted)* | 1,280 (98.8%) | 0.1950 | 68.1% | **0.3172** | 0.2417 |
| **ISOR Rewrite (Unseen)** | **Original &middot; Song-Group OOF (Stage 3–4)** | **1,295 (100.0%)** | 0.2025 | 65.3% | 0.3389 | 0.2440 |
| **Mixed** | External ensemble | **1,295 (100.0%)** | 0.2122 | 64.7% | 0.3674 | 0.2391 |
| **DanOverlayV3** | Legacy &middot; MinaCalc+Sunny | 1,280 (98.8%) | 0.2047 | 67.3% | 0.3179 | 0.2500 |
| **XDC1** | External &middot; Partial | 1,171 (90.4%) | 0.1825 | 66.4% | &mdash; | 0.2183 |
| **Roxy** | External &middot; Partial | 1,145 (88.4%) | 0.2118 | 62.5% | &mdash; | 0.2347 |
| **Azusa** | External | 1,293 (99.8%) | 0.2617 | 55.1% | 0.4183 | 0.2580 |

**The 1,106 maps shared with Koishi**

| Engine | &cap; Koishi MAE *(1,106)* | &cap; K RMSE | &cap; K &le; &plusmn;0.20 | &gt; 0.50 *(&cap; K)* | OLD *(486)* | NEW *(620)* |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **ISOR Rewrite (Full Fit\*)** | **0.0779** | **0.1162** | **91.7%** | **0.5%** | **0.0969** | **0.0631** |
| **Koishi 5.1** | **0.1540** | **0.2046** | 70.9% | **2.5%** | **0.1422** | 0.1632 |
| **ISOR 3.3.1 (E4)** | 0.1617 | 0.2316 | **73.4%** | 3.3% | 0.2077 | **0.1257** |
| **ISOR Rewrite (Unseen)** | 0.1662 | 0.2305 | 70.9% | 3.5% | 0.2178 | **0.1258** |
| **Mixed** | 0.1711 | 0.2321 | 69.7% | 4.2% | 0.2017 | 0.1471 |
| **DanOverlayV3** | 0.1741 | 0.2556 | 71.8% | 4.8% | 0.2181 | 0.1397 |
| **XDC1** | 0.1747 | 0.2398 | 67.8% | 4.6% | 0.2145 | 0.1436 |
| **Roxy** | 0.2019 | 0.2814 | 63.3% | 5.5% | 0.2243 | 0.1846 |
| **Azusa** | 0.2196 | 0.3087 | 59.0% | 7.1% | 0.2786 | 0.1734 |

<sub>*In Full Fit, the 33 recently added charts (`new18` + `new15_speed`) remain completely unseen. Notice why `ALL ≤ ±0.20` (e.g. Full Fit `88.9%`, Unseen `65.3%`) is slightly lower than `∩ K ≤ ±0.20` (`91.7%`, `70.9%`): the **189 extra maps** outside `∩ Koishi` are the harder `<8`, `8–10`, most `17+`, and all 33 new charts where Koishi abstains. Among non-in-sample rows, bold highlights best non-Full-Fit metric.</sub>

<table>
  <tr>
    <td width="50%"><img src="assets/benchmark_leaderboard.png" width="100%" alt="Complete 14-engine benchmark leaderboard"></td>
    <td width="50%"><img src="assets/benchmark_coverage.png" width="100%" alt="Benchmark Rice/Hybrid coverage"></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/benchmark_scatter_plot.png" width="100%" alt="Expected vs estimated scatter plot — Unseen (OOF)"></td>
    <td width="50%"><img src="assets/benchmark_scatter_plot_fullfit.png" width="100%" alt="Expected vs estimated scatter plot — Full Fit (in-sample)"></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/benchmark_accuracy_breakdown.png" width="100%" alt="Tolerance accuracy breakdown"></td>
    <td width="50%"><img src="assets/benchmark_delta_distribution.png" width="100%" alt="Signed error distribution"></td>
  </tr>
</table>

### 4.2 Skillset MAE Breakdown (`&cap; Koishi`, 1,106 shared maps)

| Engine | Jack *(355)* | Speed *(250)* | Stamina *(282)* | Tech *(206)* | Course *(13)* |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **ISOR Rewrite (Full Fit\*)** | 0.0709 | 0.0954 | 0.0687 | 0.0810 | 0.0843 |
| **Koishi 5.1** | **0.1472** | **0.1659** | **0.1369** | **0.1751** | **0.1443** |
| **ISOR 3.3.1 (E4)** | 0.1545 | 0.1777 | 0.1416 | 0.1757 | 0.2685 |
| **ISOR Rewrite (Unseen)** | 0.1575 | 0.1908 | 0.1432 | 0.1776 | 0.2460 |
| **Mixed** | 0.1617 | 0.1930 | 0.1476 | 0.1833 | 0.3231 |
| **XDC1** | 0.1629 | 0.1894 | 0.1551 | 0.1920 | 0.3638 |
| **Roxy** | 0.1992 | 0.2200 | 0.1747 | 0.2159 | 0.3108 |

<p align="center"><img src="assets/benchmark_pattern_breakdown.png" width="100%" alt="Error by skillset pattern"></p>

### 4.3 Head-to-Head Versus (Map-by-Map Wins on Shared Charts)

*Full Fit and Unseen are never compared against each other (same model architecture under two evaluation protocols).*

| Matchup | All Shared (W–L &amp; MAE) | Modern `NEW` (W–L &amp; MAE) | Historical `OLD` (W–L &amp; MAE) |
| :--- | :---: | :---: | :---: |
| **ISOR Rewrite (Unseen) vs. Koishi 5.1** | `552 – 554` (`0.1662 vs 0.1540`) | **`401 – 219`** (**`0.1258 vs 0.1632`**) | `151 – 335` (`0.2178 vs 0.1422`) |
| **ISOR Rewrite (Unseen) vs. XDC1** | **`627 – 544`** (**`0.1742 vs 0.1825`**) | **`375 – 274`** (**`0.1324 vs 0.1493`**) | `252 – 270` (`0.2262 vs 0.2239`) |
| **ISOR Rewrite (Unseen) vs. Mixed** | **`692 – 603`** (**`0.2025 vs 0.2122`**) | **`386 – 269`** (**`0.1384 vs 0.1606`**) | `306 – 334` (`0.2681 vs 0.2651`) |
| **ISOR Rewrite (Unseen) vs. Roxy** | **`659 – 486`** (**`0.1722 vs 0.2118`**) | **`401 – 245`** (**`0.1315 vs 0.1901`**) | **`258 – 241`** (**`0.2249 vs 0.2400`**) |
| **ISOR Rewrite (Full Fit\*) vs. Koishi 5.1** | `840 – 266` (`0.0779 vs 0.1540`) | `529 – 91` (`0.0631 vs 0.1632`) | `311 – 175` (`0.0969 vs 0.1422`) |

On modern **`NEW (620)`** charts specifically, ISOR Rewrite (Unseen) beats Koishi 5.1 on **all four skillsets** (`Jack 0.1053 vs 0.1665`, `Speed 0.1551 vs 0.1715`, `Stamina 0.1140 vs 0.1392`, `Tech 0.1395 vs 0.1847`), winning **401 / 620** (`64.7%`). On **`OLD (486)`**, Koishi 5.1 leads clearly (`0.1422 vs 0.2178`, `335 – 151`).

<table>
  <tr>
    <td width="50%"><img src="assets/benchmark_head_to_head.png" width="100%" alt="Head to head win rates — Unseen (OOF)"></td>
    <td width="50%"><img src="assets/benchmark_head_to_head_fullfit.png" width="100%" alt="Head to head win rates — Full Fit (in-sample)"></td>
  </tr>
</table>

<p align="center"><img src="assets/benchmark_new_vs_old.png" width="100%" alt="Modern NEW vs historical OLD"></p>

### 4.4 Difficulty Band Breakdown (MAE by Expected Dan Band)

| Engine | &lt; 8 *(1st–7th, n=76)* | 8–10 *(8th–9th, n=27)* | 10–13 *(10th–Beta, n=146)* | 13–15 *(Gamma–Delta, n=872)* | 15–17 *(Epsilon–Zeta, n=153)* | 17+ *(Eta–Theta, n=21)* | Balanced-6 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **ISOR Rewrite (Full Fit\*)** | 0.133 | 0.181 | 0.155 | 0.073 | 0.095 | 0.113 | 0.1248 |
| **ISOR Rewrite (Unseen)** | 0.439 | 0.572 | 0.362 | **0.140** | 0.206 | 0.314 | 0.3389 |
| **Koishi 5.1** | *abstains* | *abstains* | **0.204** *(n=96)* | 0.150 *(n=861)* | **0.132** *(n=143)* | 0.507 *(n=6)* | &mdash; |
| **ISOR 3.3.1 (E4)** | **0.326** | **0.507** | 0.368 | 0.141 *(n=864)* | 0.193 *(n=146)* | 0.370 | **0.3172** |
| **Mixed** | 0.458 | 0.781 | 0.350 | 0.153 | 0.186 | **0.276** | 0.3674 |
| **XDC1** | *abstains* | *abstains* | 0.359 *(n=125)* | 0.150 | 0.209 | 0.310 | &mdash; |
| **Roxy** | *abstains* | *abstains* | 0.369 *(n=116)* | 0.189 *(n=870)* | 0.203 | 0.778 *(n=6)* | &mdash; |

<sub>Band intervals are half-open `[lo, hi)` on the benchmark Reform Dan numeric scale (`10.0 = 10th`, `13.0 = Gamma`, `14.0 = Delta`, `15.0 = Epsilon`, `16.0 = Zeta`, `17.0 = Eta`, `18.0 = Theta`; max expected chart in the benchmark is `18.3`). Where an engine has partial coverage in a band, its exact evaluated count `(n=...)` is shown in parentheses; `ISOR 3.3.1 (E4)` was evaluated on the 1,280-chart pre-`new15_speed` benchmark (`-8` in `13–15`, `-7` in `15–17`).</sub>

<p align="center"><img src="assets/benchmark_bands.png" width="100%" alt="Error by difficulty band"></p>

<br>

<img src="../../docs/assets/ticks.png" height="9" alt="">

## 5. Untouched Holdouts, Official Packs &amp; Practice Packs

| Evaluation Set | Charts | Truly Untouched by Training? | Measured Result |
| :--- | :---: | :---: | :--- |
| **`new15_speed`** *(added Dec 2026)* | **15** | **Yes** *(excluded from all stages)* | **MAE `0.2050`** (`bias = -0.176`, `60.0% <= 0.20`) — vs. XDC1 `0.1673`, Mixed `0.1500`; Koishi abstains |
| **`new18`** *(extreme edge cases)* | **18** | **Yes** *(excluded from all stages)* | **MAE `0.5081`** (`bias = -0.242`, `r = 0.9813`, `tau = 0.9216`); Koishi abstains |
| **`practice_holdout`** *(10 packs)* | **264** | **Yes** *(excluded from all stages)* | **Tier Acc `56.1%`**, `tau = 0.8180`, `MAE = 0.6795` (`bias = +0.5349`) |
| **`official_extra`** *(disjoint official)* | **49** | **OOF only** *(Stage 3–4 out-of-fold; in Full Fit)* | **OOF `36 / 49` (`73.5%`) exact tier**, `MAE = 0.4105` |
| **`practice_train`** *(pack-grouped OOF)* | ~996 | **OOF only** *(folded by `pack_id`; in Full Fit)* | **OOF Tier Acc `56.6%`**, `MAE = 0.5563` |
| **`packs_152`** *(104 overlap w/ bench)* | **152** | **No** *(Full Fit reference only)* | `140 / 152` (`92.1%`), `MAE = 0.1820` (`packs_disj48`: `MAE = 0.2076`; `packs_clean27`: `26 / 27`, `MAE = 0.1608`) |

> **Why community practice-pack tier accuracy sits at ~56%:** Pack labels (`10th` &rarr; `Epsilon`) come from heterogeneous community authors with shifting subtier definitions. High rank correlation (`tau = 0.8180` on the untouched 264-chart holdout) confirms consistent global ordering without overfitting noisy community labels, though the `+0.535` positive bias reflects conservative tier alignment relative to pack labels.

<p align="center"><img src="assets/benchmark_external_holdouts.png" width="100%" alt="Untouched external holdouts and 7 verification gates"></p>

<br>

<img src="../../docs/assets/ticks.png" height="9" alt="">

## 6. The 7 Verification Gates

Every check below was verified directly on the promoted `isor-rewrite-4.0` artifact (`config/isor_rewrite_model.json`):

| Gate | Requirement | Verified Result | Status |
| :---: | :--- | :--- | :---: |
| **1** | **Zero-Shot Human Gameplay Accuracy** *(osu! API v2, zero Dan labels)* | `9,752` scores / `679` maps: `Acc MAE = 0.0117`, `r = 0.7542`, map `b96 r = 0.9322` | **PASS** |
| **2** | **Balanced Multi-Band Benchmark Check** | `&cap; Koishi`: `0.1662` Unseen OOF / `0.0779` Full Fit; `ALL 1,295`: `0.2025` Unseen / `0.0910` Full Fit | **PASS** |
| **3** | **Untouched External Holdouts** | `new15_speed 0.2050`, `new18 r = 0.9813`, `practice_holdout tau = 0.8180`, `official_extra OOF 36/49` | **PASS** |
| **4** | **Empirical Rate-Pair Fidelity** *(495 real multi-rate pairs)* | Sign agreement `98.8%`, mean slope ratio `0.986`, `SlopeMAE = 0.2440` (Unseen) / `0.1170` (Full Fit) | **PASS** |
| **5** | **Exact Mathematical Invariances** *(D4 + rate monotonicity)* | `max D4 drift = 0.00e+00`, `0 / 200` rate inversions, `0` flat steps | **PASS** |
| **6** | **Endurance &amp; Break-Removal Counterfactual** *(courses &ge; 300s)* | `38 / 38` (`100%`) strict increase when breaks are removed (`+0.0532` mean); 70 long maps `r = 0.9993` | **PASS** |
| **7** | **Zero-Dependency Purity &amp; Latency** | Zero MinaCalc / Sunny / SciPy / PyTorch / sklearn; `157.8 ms` mean (`p95 = 296.4 ms`) w/ Rust core (longer on marathon courses) | **PASS** |

<br>

<img src="../../docs/assets/ticks.png" height="9" alt="">

## 7. Known Limitations (Where Competitors Still Win)

Stating weaknesses plainly avoids overpromising:

| Where | What to expect |
| :--- | :--- |
| **Overall `&cap; Koishi` &amp; `OLD (486)` Unseen** | Koishi 5.1 still leads `OLD` (`0.1422 vs 0.2178`), overall `&cap; Koishi` MAE (`0.1540 vs 0.1662`), `RMSE` (`0.2046 vs 0.2305`), and `SlopeMAE` (`0.1746 vs 0.2440`). |
| **Low Bands (`< 10`)** | Sparse training data leads to elevated Unseen error (`< 8`: `0.439`, `8–10`: `0.572`), even though full coverage is preserved where Koishi/XDC1/Roxy abstain. |
| **Untouched `new15_speed`** | ISOR Rewrite (`0.2050`, `bias = -0.176`) currently trails `XDC1` (`0.1673`) and `Mixed` (`0.1500`) on these 15 new speed charts. |
| **Sparse-Jack Edge Cases (`new18`)** | High rank correlation (`r = 0.9813`) but elevated absolute error (`0.5081`, `bias = -0.242`). |
| **Full Fit vs. Unseen Gap** | A `0.0883` Dan gap remains between in-sample `Full Fit` (`0.0779`) and `Unseen` (`0.1662`); always use `Unseen` when judging generalization to unseen charts. |
| **Base Physics Sharing in CV** | As noted in Section 3.2, Stage-2B/3 base physics parameters were shared globally across the 5 folds rather than refit inside each fold. |

<br>

<img src="../../docs/assets/ticks.png" height="9" alt="">

## 8. Runtime Contract, Scale Alignment &amp; Module Structure

### 8.1 Directory Layout

```text
src/08_isor_engine/
├── __init__.py                   # Public package exports (analyze_beatmap_isor, warmup, ...)
├── isor_engine.py                # Public DanOverlay facade, +0.5 DP scale mapping & singleton loader
├── ISOR_Rewrite_FullFit.csv      # Dec 19, 2026 shipped-model benchmark CSV (1,397 rows; 88.9% <= ±0.20, MAE 0.0910 on ALL 1,295)
├── ISOR_Rewrite_Unseen.csv       # Dec 19, 2026 held-out OOF benchmark CSV (1,397 rows; 65.3% <= ±0.20, MAE 0.2025 on ALL 1,295)
├── README.md                     # This document
├── assets/                       # Regenerated Dec 19, 2026 benchmark charts (13 PNGs)
└── isor_core/
    ├── __init__.py
    ├── chart_parser.py           # Fast 4K .osu parser + exact D4 8-symmetry canonicalization
    ├── motor_physics.py          # Pillar 1: stochastic human motor-control physics (zero SciPy)
    ├── residual_encoder.py       # Pillar 2: D4-equivariant per-column Graph-TCN (pure NumPy)
    ├── power_duration.py         # 405-D event-driven spectrum + monotone GBDT & kernel evaluators
    ├── engine.py                 # Unified ISOR Rewrite engine + native strain_graph builder
    ├── native_bridge.py          # Cross-platform Rust cdylib loader (dev / PyInstaller / tools/bin)
    ├── isor_v4_core.dll          # Prebuilt Windows x64 zero-dependency Rust native core
    └── rust_core/                # Rust source (Cargo.toml, Cargo.lock, src/lib.rs) for Linux builds

config/
├── isor_rewrite_model.json       # Frozen production weights (version: "isor-rewrite-4.0")
├── celestial_ruler.json          # From the dan to the 35 Celestial slots
└── signicial_ruler.json          # From the dan to the 18 Signicial stages

archive/isor_3_3_1_e4/            # Preserved previous ISOR 3.3.1 (E4) code & models
```

### 8.2 Scale Alignment Contract (`DP_SCALE_OFFSET = +0.5`)
- Internally, ISOR Rewrite outputs `dan` on the **Benchmark Reform Dan numeric scale**, where `14.0` is **Mid Delta** (`[13.5, 14.5)` = Delta).
- DanOverlay's UI skins and `config/celestial_ruler.json` use the **+0.5 DP ladder scale**, where `14.50` is **Mid Delta** (`[14.00, 15.00)` = Delta, clamped to `[1.00, 20.99]`).
- `isor_engine.analyze_beatmap_isor(...)` applies `dp = round(min(20.99, max(1.00, dan + 0.5)), 2)` for UI labels, sublevel quintiles (`Low` / `Mid-Low` / `Mid` / `Mid-High` / `High`), `celestial_estimator.estimate_from_isor_dp(dp)` and `signicial_estimator.estimate_from_isor_dp(dp, raw_dan=dan)`, while preserving the exact `dan` value under `debug["isor"]["dan_raw"]`.

### 8.3 Integration &amp; Packaging
- **Pipeline dispatch:** `src/pipeline.py` routes 4K Rice/Hybrid (`ln_ratio <= 0.18`) directly to `isor_engine.analyze_beatmap_isor`, runs `display_scores` concurrently solely for optional MSD/QSR UI display badges, and delegates 7K and LN (`ln_ratio > 0.18`) charts cleanly to the Legacy pipeline.
- **Warmup:** `AnalysisCoordinator._warmup()` invokes `isor_engine.warmup()` on a background thread at startup.
- **Environment overrides:** `ISOR_MODEL_PATH`, `ISOR_NATIVE_LIB_PATH`, `ISOR_DISABLE_RUST=1`.
- **Builds:** Both `build.bat` (Windows PyInstaller) and `build_linux.sh` (Linux PyInstaller + Cargo build of `libisor_v4_core.so`) bundle `config/isor_rewrite_model.json`, `isor_core.*`, and the native Rust core while keeping `--exclude-module scipy` and `--exclude-module sklearn`.
