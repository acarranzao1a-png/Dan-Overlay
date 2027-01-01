<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/danoverlay-wordmark-light.png">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/danoverlay-wordmark-dark.png">
    <img alt="DanOverlay" src="docs/assets/danoverlay-wordmark-dark.png" width="460">
  </picture>
</p>

<h3 align="center">What dan is this map?</h3>

<p align="center">
  A real-time dan estimation overlay for <b>osu!mania</b> and <b>Etterna</b>, 4K and 7K.<br>
  It reads the chart you have selected and puts its dan on screen. Change the rate and the number moves with it.
</p>

<p align="center">
  <a href="https://github.com/acarranzao1a-png/Dan-Overlay/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/acarranzao1a-png/Dan-Overlay?style=for-the-badge&label=release&labelColor=050a18&color=ff6a3d"></a>
  <img alt="Windows and Linux" src="https://img.shields.io/badge/Windows%20%C2%B7%20Linux-x64-050a18?style=for-the-badge&labelColor=050a18&color=1b1f2b">
  <img alt="4K and 7K" src="https://img.shields.io/badge/keys-4K%20%C2%B7%207K-050a18?style=for-the-badge&labelColor=050a18&color=1b1f2b">
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-050a18?style=for-the-badge&labelColor=050a18&color=1b1f2b"></a>
</p>

<p align="center">
  <a href="https://github.com/acarranzao1a-png/Dan-Overlay/releases/latest"><b>Download</b></a>
  &nbsp;·&nbsp;
  <a href="https://dan-overlay.pages.dev/">Website</a>
  &nbsp;·&nbsp;
  <a href="https://dan-overlay.pages.dev/try.html">Test ISOR in your browser</a>
  &nbsp;·&nbsp;
  <a href="src/08_isor_engine/README.md">How ISOR works</a>
  &nbsp;·&nbsp;
  <a href="docs/changelog-4.5.1.md">Changelog</a>
</p>

<p align="center"><sub><b>New in 4.5:</b> ISOR reads 7K, <b>Kaleido</b>, a tall skin for the side of your playfield, and a plus and a minus of its own for every dan. <a href="docs/changelog-4.5.md">See everything that changed</a>, <a href="docs/changelog-4.5.1.md">what 4.5.1 fixes</a>, or <a href="docs/changelog-4.0.md">what came with 4.0</a>.</sub></p>

<p align="center"><img src="docs/assets/screens/kaleido.webp" alt="Kaleido in 4K and 7K, in its four formats" width="860"></p>

<p align="center"><img src="docs/assets/hairline.png" width="100%" height="3" alt=""></p>

<table>
  <tr>
    <td align="center" width="25%"><h2>88.9% · 65.3%</h2><sub><b>Exact rate (&le; &plusmn;0.20)</b><br>all 1,295 maps: Full Fit* (in-sample) · Unseen (OOF)</sub></td>
    <td align="center" width="25%"><h2>0.0910 · 0.2025</h2><sub><b>Mean absolute error</b><br>in dans, all 1,295 maps: Full Fit* · Unseen (OOF)</sub></td>
    <td align="center" width="25%"><h2>1,295 / 1,295</h2><sub><b>Coverage</b><br>100% of Rice &amp; Hybrid maps (1st Dan to Theta)</sub></td>
    <td align="center" width="25%"><h2>~158 ms</h2><sub><b>Per analysis</b><br>mean with Rust native core (p95 ~296 ms; longer on marathons)</sub></td>
  </tr>
</table>

<p align="center"><sub><b>ISOR Rewrite</b> (DanOverlay <code>4.0</code>) on <a href="https://github.com/LeoBlackMT/VSRG-DanEstimation-Benchmark">Leo_Black's VSRG DanEstimation Benchmark</a> — all 1,295 osu!mania 4K Rice/Hybrid maps (*Full Fit is in-sample on dev songs; Unseen is held-out OOF). <a href="#benchmark">Full results below.</a></sub></p>

<br>

<img src="docs/assets/ticks.png" height="9" alt="">

## What it does

<table>
  <tr>
    <td width="33%" valign="top">
      <h4>osu!mania and Etterna</h4>
      Live tracking for osu! <b>stable and lazer</b> through <a href="https://tosu.app">tosu</a>, and for <b>Etterna</b> through small Lua bridges it installs in Til Death, Rebirth, Simply Love and <code>_fallback</code>.
    </td>
    <td width="33%" valign="top">
      <h4>Two engines</h4>
      <b>ISOR</b>, our own motor-physics engine, for 4K rice and hybrids and for 7K, and <b>Legacy</b> (Sunny SR + MinaCalc), which reads the maps with many long notes. Switch in settings.
    </td>
    <td width="33%" valign="top">
      <h4>Every rate</h4>
      HT, DT, NC, lazer custom rates and Etterna music rates from <b>0.5×</b> to <b>2.0×</b>. Faster never reads lower: the dan is monotonic in the rate.
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      <h4>16 skins</h4>
      <b>Course</b> (the default), <b>Pulse</b>, <b>Josh type shit v2</b> (the dan over the map's picture, to fill a stream) and <b>Kaleido</b> (a tall card, for the side of the playfield), plus Modern, Classic, Density Graph, Vertical Monolith, Broadcast Bar, Dark Vignette, Sunny Rebirth, Hero-Dan Lazer, Josh type shit, Dynamic Orbital Island, Chrono-Tachometer Blade and Swiss Brutalist Ticker. Course, Josh type shit v2 and Kaleido follow <b>marathons</b> live, song by song.
    </td>
    <td width="33%" valign="top">
      <h4>OBS, tosu and Linux</h4>
      The same skins and engine without a window: as an <b>OBS Browser source</b>, inside <b>tosu</b>, or in any browser, with a transparent background. On <a href="#windows-and-linux">Windows and Linux</a>.
    </td>
    <td width="33%" valign="top">
      <h4>Every ladder</h4>
      <b>Reform</b> (1st dan to Kappa), <b>Celestial</b> and <b>Signicial</b> on both engines; <b>Shoegazer</b> and <b>LN Course</b> on Legacy. In 7K, the <b>7K Regular Dan</b> (0th to Stellium), or the new course Jinjin is making, with <b>Aphelion</b> and <b>Aeternium</b>.
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      <h4>Any chart format</h4>
      Native <code>.osu</code>, <code>.sm</code> and <code>.ssc</code>, with split timing, BPM changes, stops and delays, parsed in under 15 ms.
    </td>
    <td width="33%" valign="top">
      <h4>Etterna scoring</h4>
      Live Wife%, your judge and the game's own grades, <code>D</code> to <code>AAAAA</code>. The dan you play at is the one the same hits are worth in osu!.
    </td>
    <td width="33%" valign="top">
      <h4>Small and light</h4>
      One file: about <b>45 MB</b> on Windows, <b>190 MB</b> on Linux (it carries its own window). A few seconds after the last map it hands its idle memory back to the system.
    </td>
  </tr>
</table>

<br>

<img src="docs/assets/ticks.png" height="9" alt="">

## Setting it up

DanOverlay runs as it is, with no installer. The first time, it opens its **control panel** in your browser. What you do next depends on the game.

<table>
  <tr>
    <th width="50%" align="left">osu!mania</th>
    <th width="50%" align="left">Etterna</th>
  </tr>
  <tr>
    <td valign="top">
      <b>1 · Open osu!</b><br><sub>Stable or lazer, at song select.</sub><br><br>
      <b>2 · Run <a href="https://tosu.app">tosu</a></b><br><sub>A small background program that reads osu!'s memory. The overlay needs it.</sub><br><br>
      <b>3 · Run DanOverlay</b><br><sub>It finds tosu on its own. In the panel, pick where to see it: <a href="src/01_overlay_ui/web_compat/README.md#tosu-while-you-play">tosu</a>, <a href="src/01_overlay_ui/web_compat/README.md#obs-while-you-stream">OBS</a> or the <a href="src/01_overlay_ui/web_compat/README.md#window-on-your-desktop">window</a>.</sub>
    </td>
    <td valign="top">
      <b>1 · Run DanOverlay</b><br><sub>It detects your Etterna install and the themes you have. In the panel, turn the <a href="src/01_overlay_ui/web_compat/README.md#window-on-your-desktop">window</a> on.</sub><br><br>
      <b>2 · Let it bridge your theme</b><br><sub>Til Death, Rebirth, Simply Love and <code>_fallback</code>. A <code>.dan_backup</code> is kept.</sub><br><br>
      <b>3 · Play</b><br><sub>Dan, MSD, Wife% and grade update live, rates included.</sub>
    </td>
  </tr>
</table>

> [!TIP]
> On a custom Etterna theme (or read-only AppImage/system theme folder) that the bridge could not patch automatically, follow the [manual bridge guide](src/02_runtime_bridge/etterna/bridges/README.md) or ask on Discord (`agent_ale`).

<table>
  <tr>
    <td width="50%" valign="top">
      <h4>Shortcuts</h4>
      <kbd>Tab</kbd> pin or unpin the overlay above the game<br>
      <kbd>Ctrl</kbd> + <kbd>,</kbd> settings<br>
      <kbd>G</kbd> make the chart image<br>
      <kbd>R</kbd> free or locked window size
    </td>
    <td width="50%" valign="top">
      <h4>Mods and rates</h4>
      <b>DT / NC</b> 1.5× on stable, 1.01×–2.0× on lazer<br>
      <b>HT</b> 0.75× on stable, 0.5×–0.99× on lazer<br>
      <b>Etterna</b> music rates, 0.5× to 2.0×<br>
      <sub>Other mods do not change timing, so they do not change the dan.</sub>
    </td>
  </tr>
</table>

<br>

<img src="docs/assets/ticks.png" height="9" alt="">

## Where you see it: tosu, OBS or a window

DanOverlay runs a small local server, so the same skins show wherever a web page can. The engine and the numbers are the same in all of them.

The **control panel** is at `http://127.0.0.1:24051/__compat/panel.html` while DanOverlay runs. It shows the current map and its dan, says what each place is doing, and gives you three steps to connect the one you pick. Everything changes live, with no restart.

| | Best for | Windows | Linux |
| :--- | :--- | :---: | :---: |
| **tosu** | Playing osu! | ✅ inside the game | ✅ reads osu! for the window and OBS |
| **OBS** | Streaming and recording | ✅ | ✅ |
| **Window** | Etterna, a second monitor, playing on Linux | ✅ | ✅ |

### Everything is set from the panel

You connect tosu or OBS once. After that, **every option is changed in DanOverlay's own panel** and shows up right away: nothing to reinstall, nothing to restart, and no need to open the settings of tosu or OBS.

<p align="center">
  <img src="docs/assets/screens/panel-options.webp" alt="Control panel: live preview, background, format, size and dan scale" width="820">
</p>

**[Step-by-step guide, with pictures](src/01_overlay_ui/web_compat/README.md)**: how to connect [tosu](src/01_overlay_ui/web_compat/README.md#tosu-while-you-play), [OBS](src/01_overlay_ui/web_compat/README.md#obs-while-you-stream) and the [window](src/01_overlay_ui/web_compat/README.md#window-on-your-desktop), every option, the skins and what to do if something does not work.

These are the three looks of the Course skin over a game:

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/assets/screens/obs-text-only.webp" alt="Text only, over a game" width="100%"><br><sub><b>Text only</b>: letters and numbers, with the game behind</sub></td>
    <td align="center" width="50%"><img src="docs/assets/screens/obs-map.webp" alt="With the map's picture, over a game" width="100%"><br><sub><b>Map</b>: a card with the map's own picture</sub></td>
  </tr>
  <tr>
    <td align="center" colspan="2"><img src="docs/assets/screens/obs-wide.webp" alt="Wide format, over a game" width="70%"><br><sub><b>Wide</b> format</sub></td>
  </tr>
</table>

### The window, much lighter

**There is no in-game overlay for Etterna yet**, only tosu has one, for osu!. That is why the window was made much lighter in 4.0, with the same design and still at 60 FPS:

| Window on Windows | Memory 3.3.1 | 4.0 | CPU 3.3.1 | 4.0 |
| :--- | :---: | :---: | :---: | :---: |
| Playing osu! | 268 MB | **75 MB** | 136 % | **64 %** |
| Etterna, choosing a song | 201 MB | **48 MB** | 98 % | **18 %** |

<sub>Typical values (Dec 26, 2026), with both versions running at the same time for about a minute on one laptop (Core i7-9750H, GTX 1650, 16 GB, Windows 11), with the same skin (Modern), once a map had been analysed and with simulated game data. Memory as in Task Manager, CPU as a share of one core. The memory of 4.0 goes up and down while you play, and other skins use more or less.</sub>

- **Behind a full-screen game, or minimised, the window stops drawing** and uses almost nothing. It comes back by itself. If it is pinned with <kbd>Tab</kbd>, or OBS is open, it keeps drawing.
- **When DanOverlay starts, memory goes up to about 240 MB for a moment.** Loading the ISOR model takes around a second, longer on a slow PC. It happens once per start, and then the memory goes back down.

If you do not need the window, **Only tosu and OBS** is the lightest option.

Scaling modes, URL options and command line are in [docs/compatibility.md](docs/compatibility.md).

<br>

<img src="docs/assets/ticks.png" height="9" alt="">

## Windows and Linux

**Windows:** 10 or 11, 64-bit. The window uses WebView2 (usually already installed); if it fails or stays black on your PC, DanOverlay switches rendering mode automatically or falls back to Chrome / Edge in app mode.

**Linux:** 64-bit (x86-64) desktop with **glibc 2.38 or newer**. `ldd --version` tells you yours.

| Distribution | Works from | glibc |
| :--- | :--- | :---: |
| **Fedora**, Nobara, Bazzite | Fedora 39 base | 2.38 |
| **Ubuntu**, Kubuntu, Pop!_OS | 24.04 | 2.39 |
| **Linux Mint** | 22 | 2.39 |
| **Debian** | 13 | 2.41 |
| **openSUSE** | Leap 15.6, Tumbleweed | 2.38 |
| **RHEL**, AlmaLinux, Rocky | 10 | 2.39 |
| **Arch**, CachyOS, EndeavourOS, Manjaro | up to date | 2.44 |

<sub>The table comes from the glibc each system ships and what DanOverlay asks for. Reports from any system are welcome.</sub>

**Too old for the ready-made build:** Ubuntu 22.04, Mint 21, Pop!_OS 22.04, Debian 12 and RHEL 9. Building with `./build_linux.sh` on that same system makes one that fits it. Alpine and other musl systems are not supported.

### An example on Linux

<p align="center">
  <img src="docs/assets/screens/linux-bazzite.webp" alt="DanOverlay in its own window on Bazzite, showing a Zeta Low map" width="560">
</p>

<p align="center"><sub>DanOverlay on <b>Bazzite</b>, with osu! and OBS open.</sub></p>

<p align="center">
  <img src="docs/assets/screens/linux-processes.webp" alt="Process list on Bazzite: DanOverlay's main process using 49 MB" width="820">
</p>

DanOverlay's main process stays at around **49 to 52 MB with the window open**. (**RES** is the memory in use, in KB.)

**Why it is so low:** a few seconds after the last map, DanOverlay hands the memory it is not using back to Linux. What it needs comes back by itself with the next map.

<sub>Measured on one computer, as an example. The window that draws the skin is a process of its own, listed apart and not included in this figure; in OBS / tosu mode it does not run.</sub>

### Installing it on Linux

1. Extract `DanOverlay-<version>-linux-x64.tar.gz` and double-click **DanOverlay**. Its window opens and, the first time, the control panel too.
2. Run [tosu](https://tosu.app) for osu! data. osu!stable works through Wine (osu-winello), osu!lazer as AppImage or Flatpak.
3. Press <kbd>Tab</kbd> on the window to keep it over the game, and add the OBS link if you stream.

On Wayland without XWayland the window works, but it cannot stay on top of a full-screen game. Etterna is looked for in `~/.etterna*`, portable folders and Wine, and its themes are bridged when the folder can be written. If it does not find yours, use the [manual bridge guide](src/02_runtime_bridge/etterna/bridges/README.md).

### What comes next

Wider Linux support (older distributions included), an even lighter window, and an in-game option for players who do not use tosu.

<br>

<img src="docs/assets/ticks.png" height="9" alt="">

## Two engines: ISOR and Legacy

With ISOR chosen, DanOverlay looks at the map and uses the engine it needs: **ISOR Rewrite** in 4K and **ISOR 7K** in 7K. There is nothing else to set. The table is about 4K; 7K has [its own page](src/09_isor_7k_engine/README.md).

| 7K Regular Dan course, 60 charts | Exact dan | Mean error |
| :--- | :---: | :---: |
| **ISOR 7K**, on dans it had never seen | **43 / 60** | **0.39** |
| **ISOR 7K**, the model in the app *(it knows these charts)* | **52 / 60** | **0.28** |
| Before 4.5 | 12 / 60 | 1.17 |

| | **ISOR Rewrite** *(recommended)* | **Legacy** |
| :--- | :--- | :--- |
| **Method** | Stochastic motor-control physics + $D_4$-equivariant Graph-TCN + 405-D monotone GBDT/kernel calibration (`isor-rewrite-4.0`, zero MinaCalc/Sunny) | Sunny Star Rating Rebirth + MinaCalc MSD skillset frontier interpolation |
| **Charts** | **4K rice &amp; hybrid** (`ln_ratio ≤ 0.18`): streams, chordjacks, speed, tech, marathons (`0.00e+00` mirror drift, strictly rate-monotone) | **4K rice, 4K LN courses, and 7K** *(by default only with more than 18% long notes)* |
| **Ladders** | **Reform** (1st dan → Kappa), **Celestial** (35 slots) and **Signicial** | **Reform**, **Celestial**, **Signicial**, **Shoegazer**, **LN Course** |
| **Benchmark (all 1,295 maps)** | **88.9 % exact · MAE 0.0910** *(Full Fit\*, in-sample)* · **65.3 % exact · MAE 0.2025** *(Unseen OOF)* · **1,295 / 1,295** (`91.7 %` / `0.0779` & `70.9 %` / `0.1662` on 1,106 `∩ Koishi`) | MAE 0.5693 (Sunny) / heuristic |
| **Sub-tier** | Quintiles (`Low`, `Mid-Low`, `Mid`, `Mid-High`, `High`) straight from $DP$ (`dan_raw + 0.5`) | Zone boundary confidence heuristic |
| **Physiology** | 3-compartment neuromuscular fatigue ($W'_{\text{bal}}$) + 4-axis motor-unit strain graph | 4 Sunny strain components (Jbar, Pbar, Xbar, Abar) |

> [!NOTE]
> **Switching engines:** press <kbd>Ctrl</kbd> + <kbd>,</kbd> (or right-click the overlay) to open Settings, pick the algorithm under **Estimation Engine** and click **Save**.

<br>

<img src="docs/assets/ticks.png" height="9" alt="">

<a id="benchmark"></a>

## How close it gets

Every public dan estimator, evaluated locally on [Leo_Black's VSRG DanEstimation Benchmark](https://github.com/LeoBlackMT/VSRG-DanEstimation-Benchmark) (**1,295** 4K Rice/Hybrid + **102** LN = **1,397** total rows, evaluated Dec 19, 2026). For full reproducibility across all 1,397 benchmark rows, ISOR Rewrite (`4.0`) predictions are published in [ISOR_Rewrite_FullFit.csv](src/08_isor_engine/ISOR_Rewrite_FullFit.csv) (*Full Fit\**, shipped model) and [ISOR_Rewrite_Unseen.csv](src/08_isor_engine/ISOR_Rewrite_Unseen.csv) (*Unseen*, held-out Song-Group OOF).

<table>
  <tr>
    <td width="50%"><img src="src/08_isor_engine/assets/benchmark_scatter_plot_fullfit.png" alt="Expected vs estimated scatter plot across all 1,295 Rice/Hybrid maps — Full Fit (in-sample)" width="100%"></td>
    <td width="50%"><img src="src/08_isor_engine/assets/benchmark_scatter_plot.png" alt="Expected vs estimated scatter plot across all 1,295 Rice/Hybrid maps — Unseen (OOF)" width="100%"></td>
  </tr>
</table>

### Full benchmark · all 1,295 Rice/Hybrid maps

Every Rice and Hybrid chart of the benchmark, from **1st Dan to Theta** (ISOR's own scale goes up to Kappa), including low bands (`< 10`), `17+`, and newly added edge cases where several external engines abstain.

| Engine | Evaluation Type | Valid maps | Coverage | MAE ↓ | RMSE | Exact ($\le 0.20$) | Close ($\le 0.50$) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **ISOR Rewrite (Full Fit\*)** | **4.0 shipped model *(in-sample dev songs)*** | **1295 / 1295** | **100.0%** | **0.0910** | **0.1509** | **88.9%** | **98.2%** |
| **Koishi 5.1** *(partial)* | External | 1106 / 1295 | 85.4% | **0.1540** | **0.2046** | **70.9%** | **97.5%** |
| **XDC1** *(partial)* | External | 1171 / 1295 | 90.4% | 0.1825 | 0.2568 | 66.4% | 94.5% |
| **ISOR 3.3.1 (E4)** *(archived)* | Archived *(pre-`new15_speed`, 1,280)* | 1280 / 1295 | 98.8% | 0.1950 | 0.2949 | 68.1% | 92.9% |
| **ISOR Rewrite (Unseen)** | **4.0 held-out *(Song-Group OOF, Stage 3–4)*** | **1295 / 1295** | **100.0%** | 0.2025 | 0.2972 | 65.3% | 92.7% |
| **Roxy** *(partial)* | External | 1145 / 1295 | 88.4% | 0.2118 | 0.3068 | 62.5% | 93.4% |
| **Mixed** | External ensemble | **1295 / 1295** | **100.0%** | 0.2122 | 0.3140 | 64.7% | 90.6% |
| **Azusa** *(partial)* | External | 1293 / 1295 | 99.8% | 0.2617 | 0.3854 | 55.1% | 87.8% |
| **Daniel** *(partial)* | External | 1166 / 1295 | 90.0% | 0.4228 | 0.5031 | 22.8% | 66.1% |
| **Companella** | External | **1295 / 1295** | **100.0%** | 0.4327 | 0.6518 | 37.1% | 72.8% |
| **Sunny (native)** | External | **1295 / 1295** | **100.0%** | 0.5693 | 0.7723 | 34.7% | 54.7% |

<sub><b>Full 1,295-map results:</b> ISOR Rewrite covers <b>100% (1,295 / 1,295)</b> of Rice/Hybrid charts at <b>0.0910 MAE / 88.9% exact</b> in <b>Full Fit*</b> (in-sample) and <b>0.2025 MAE / 65.3% exact</b> in <b>Unseen</b> (out-of-fold, outperforming Mixed, Roxy, Azusa, Daniel, Companella, and Sunny on the full corpus). On the 1,106 maps where Koishi 5.1 does not abstain, ISOR Rewrite reaches <b>0.0779 MAE / 91.7%</b> (Full Fit*) and <b>0.1662 MAE / 70.9%</b> (Unseen, leading Koishi <code>401–219</code> / <code>0.1258 vs 0.1632</code> on modern <code>NEW</code> maps). Full breakdown in <a href="src/08_isor_engine/README.md#4-benchmark-results-december-19-2026">the engine README</a>.</sub>

### Head to head · all shared maps

Map-by-map wins on every benchmark chart both engines answer (exact closer prediction, zero abstention):

| Against | Common maps | Unseen MAE vs Rival | Unseen W–L *(win %)* | Full Fit\* MAE vs Rival | Full Fit\* W–L *(win %)* |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Koishi 5.1 *(partial)* | 1106 | 0.1662 vs **0.1540** | `552 – 554` *(49.9% · `401–219` on NEW)* | **0.0779** vs 0.1540 | **`840 – 266`** *(75.9%)* |
| XDC1 *(partial)* | 1171 | **0.1742** vs 0.1825 | **`627 – 544`** *(53.5%)* | **0.0841** vs 0.1825 | **`932 – 239`** *(79.6%)* |
| Mixed *(full)* | 1295 | **0.2025** vs 0.2122 | **`692 – 603`** *(53.4%)* | **0.0910** vs 0.2122 | **`1042 – 253`** *(80.5%)* |
| Roxy *(partial)* | 1145 | **0.1722** vs 0.2118 | **`659 – 486`** *(57.6%)* | **0.0842** vs 0.2118 | **`923 – 222`** *(80.6%)* |
| Azusa *(partial)* | 1293 | **0.2024** vs 0.2617 | **`765 – 528`** *(59.2%)* | **0.0910** vs 0.2617 | **`1042 – 251`** *(80.6%)* |
| Companella *(full)* | 1295 | **0.2025** vs 0.4327 | **`921 – 374`** *(71.1%)* | **0.0910** vs 0.4327 | **`1108 – 187`** *(85.6%)* |

<table>
  <tr>
    <td width="50%"><img src="src/08_isor_engine/assets/benchmark_head_to_head.png" alt="Head to head win rates across all shared maps — Unseen (OOF)" width="100%"></td>
    <td width="50%"><img src="src/08_isor_engine/assets/benchmark_head_to_head_fullfit.png" alt="Head to head win rates across all shared maps — Full Fit (in-sample)" width="100%"></td>
  </tr>
</table>

<p align="center">
  <img src="src/08_isor_engine/assets/benchmark_coverage.png" alt="Engine coverage across all 1,295 Rice/Hybrid maps" width="840">
</p>

> [!IMPORTANT]
> **Full Fit\* vs. Unseen:** `ISOR Rewrite (Unseen)` holds out entire song groups from the Graph-TCN and Stage-4 calibration specialists (`0.2025` MAE / `65.3%` within `±0.20` on all 1,295 maps) and represents honest generalization to unseen charts. `ISOR Rewrite (Full Fit*)` evaluates the shipped model in-sample on development songs (`0.0910` MAE / `88.9%` within `±0.20`, with `new18` + `new15_speed` strictly untouched) and must not be read as out-of-sample error. Full provenance, untouched holdouts, and all 7 verification gates are documented in [src/08_isor_engine/README.md](src/08_isor_engine/README.md).

<br>

<img src="docs/assets/ticks.png" height="9" alt="">

## Under the hood

Architecture diagrams, a module-by-module reference and the maths of every ladder. Open what you need.

<details>
<summary><b>Architecture</b> &nbsp;·&nbsp; data flow, pipeline, directory structure</summary>

### System Architecture Flowcharts

#### Complete Data Flow Diagram

Full end-to-end flow: from game clients → live data bridge → analysis pipeline → overlay display.

```mermaid
flowchart TD
    subgraph GAME["Game Clients"]
        OSU["osu! / osu!lazer"]
        ETT["Etterna"]
    end

    subgraph SOURCES["Live Data Sources"]
        subgraph TOSU["osu! Bridge (tosu.app)"]
            MEM["Memory Reader"]
            WS["WebSocket :24050/ws"]
            HTTP["HTTP Fallback :24050/json"]
            OSU --> MEM --> WS & HTTP
        end
        subgraph ETT_BRIDGE["Etterna Bridge (Lua Actors)"]
            LUA["Lua Actors (ScreenSelectMusic / Gameplay)"]
            TXT["DanOverlayBridge.txt / DanOverlayEval.txt"]
            ETT --> LUA --> TXT
        end
    end

    subgraph BRIDGE["Runtime Bridge — src/02_runtime_bridge/"]
        TS["tosu_source.py"]
        ES["etterna_source.py"]
        AC["analysis_coordinator.py\nsingle worker, one map at a time\nstale-token invalidation\n64-entry LRU cache\nEngine Hot-Switching"]
        WS & HTTP --> TS
        TXT --> ES
        TS & ES -->|MAP_CHANGED\nMUSIC_TIME| EBUS["events.py\npub/sub event bus"]
        EBUS --> AC
    end

    subgraph PIPELINE["Analysis Pipeline — src/pipeline.py"]
        VAL["validator.py\nkey count check\nnote count ≥20\ndrain time ≥5s\nLN ratio bands"]
        PARSER["parser.py\nhit objects\ntiming points\nBPM / OD / key count"]
        AC -->|spawn thread| VAL
        VAL -->|valid| PARSER
        VAL -->|7K flag| K7["7K\nISOR 7K (src/09_isor_7k_engine/)\nLegacy over 18% LN: sr_means_7k.json"]

        subgraph ENGINES["Selectable Estimation Engines"]
            direction TB
            subgraph ISOR_ENGINE["ISOR Rewrite (src/08_isor_engine/)"]
                ISOR_CORE["isor_engine.py + isor_core/\nMotor Physics + D4 Graph-TCN\n405-D Monotone Calibration"]
                ISOR_RUST["isor_v4_core (.dll / .so)\nZero-Dep Native Rust Core"]
                ISOR_MODEL["isor_rewrite_model.json\nProduction Weights (4.0)"]
                ISOR_CEL["celestial_ruler.json\n35-Slot Frontier Mapping"]
                ISOR_SIG["signicial_ruler.json\n18 Stages"]
                ISOR_CORE --> ISOR_RUST --> ISOR_MODEL --> ISOR_CEL & ISOR_SIG
            end

            subgraph LEGACY_ENGINE["Legacy Engine (src/07_model/)"]
                PSR["primary_sr_bridge.py\nalgorithm.calculate\nSunny SR Rebirth"]
                FE["feature_extractor.py\n40+ structural features"]
                CLS["classifier.py\nfamily detection"]
                RE["rank_engine.py\nper-skillset SR ruler"]
                MCB["minacalc_bridge.py + msd.exe\n7 MinaCalc Skillsets"]
                PSR --> FE --> CLS --> RE
                MCB --> RE
            end
        end

        PARSER --> ENGINES

        subgraph ESTIMATORS["Mode Estimators"]
            CEL["celestial_estimator.py\n35 slots: 7 tiers × 5 cats"]
            SIG["signicial_estimator.py\n18 stages: I–X, Alpha–Theta"]
            SHO["shoegazer_estimator.py\n12 stages: 1st–Tachyon"]
            LNC["ln_course_estimator.py\n16 stages + OLS regression"]
            ENGINES --> CEL & SIG & SHO & LNC
        end
    end

    subgraph OVERLAY["Overlay UI — src/01_overlay_ui/"]
        EBUS2["events.py\nANALYSIS_COMPLETE\nAUDIO_BANDS"]
        BRG["bridge.py\nJSON serialization\nevaluate_js()"]
        OVH["overlay_host.py\npywebview window\nWin32 frameless\naspect-ratio lock\nHWND_TOPMOST"]
        WV["WebView2\nChromium renderer"]
        JS["overlay.js\nstate machine\nScoring modes\nEngine selector"]

        subgraph SKINS["16 Built-In Skins"]
            S1["ui-1 Modern"]
            S2["ui-2 Classic"]
            S3["ui-3 Density Graph"]
            S4["ui-4 Monolith"]
            S5["ui-5 Broadcast"]
            S6["ui-6 Dark Vignette"]
            S7["ui-7 Sunny Rebirth"]
            S8["ui-8 Hero-Dan Lazer"]
            S9["ui-9 Josh type shit"]
            S10["ui-10 Orbital Island"]
            S11["ui-11 Tachometer"]
            S12["ui-12 Brutalist Ticker"]
            S13["ui-13 Pulse"]
            S14["ui-14 Course"]
            S15["ui-15 Josh type shit v2"]
            S16["ui-16 Kaleido"]
        end

        AV["audio_visualizer.py\nffmpeg decode\nFFT bands"]
        AS["audio_service.py\nMAP_CHANGED listener"]

        ESTIMATORS --> EBUS2
        EBUS2 --> BRG --> OVH --> WV --> JS
        JS --> SKINS
        AS --> EBUS2
        AV --> AS
    end
```

#### Pipeline Path Detail
```mermaid
graph LR
    A[pipeline.py] --> B{Key Count}
    B -- 7K --> C[ISOR 7K]
    B -- 7K, over 18% LN --> L7[7K Boundary Interpolation]
    B -- 4K --> D[Primary SR Path]
    B -- 4K --> E[MinaCalc Path]
    
    D --> F[feature_extractor]
    F --> G[classifier]
    G --> H[rank_engine]
    H --> I[Merged Result]
    
    E --> J[msd.exe]
    J --> K[minacalc_estimator]
    K --> I
```

### Directory Structure

- **`src/08_isor_engine/`** — ISOR Rewrite 4K Rice & Hybrid estimation engine (zero MinaCalc/Sunny runtime dependencies)
  - `isor_engine.py` — DanOverlay facade, +0.5 DP scale mapping, singleton model loader
  - `isor_core/` — `chart_parser.py` ($D_4$ canonicalizer), `motor_physics.py`, `residual_encoder.py` (Graph-TCN), `power_duration.py`, `engine.py`, `native_bridge.py`, and `rust_core/` (`isor_v4_core`)
  - `ISOR_Rewrite_FullFit.csv` — Shipped-model (in-sample) benchmark predictions (1,397 rows / 1,295 Rice & Hybrid)
  - `ISOR_Rewrite_Unseen.csv` — Held-out Song-Group OOF benchmark predictions (1,397 rows / 1,295 Rice & Hybrid)
  - `README.md` — Full technical documentation, 7 Verification Gates, and complete benchmark breakdown
- **`src/02_runtime_bridge/`** — runtime data flow
  - `tosu_source.py` — Client that reads tosu JSON, emits events
  - `osu_clients.py` — Which osu! to follow when two are open
  - `analysis_coordinator.py` — Single-worker scheduling, LRU cache, hot-swappable engine selection
  - `map_pace.py` — Leaves the heavy work for later while the player passes over maps
  - `extra_scores.py` — MSD and QSR, which the dan does not wait for
  - `primary_sr_bridge.py` — Wraps Sunny SR algorithm.calculate() with native-rate interpolation
  - `parser.py` — .osu file parser
  - `validator.py` — Domain validation (note count, drain, LN)
- **`src/07_model/`** — legacy estimation engine
  - `feature_extractor.py` — Extracts structural features from parsed
  - `classifier.py` — Family detection (jack/speed/stamina/…)
  - `rhythm_profile.py` — Pattern-based chart family classifier
  - `rank_engine.py` — SR→DP→Dan label (per-skillset rulers)
  - `minacalc_bridge.py` — Subprocess wrapper for msd.exe (MinaCalc)
  - `minacalc_estimator.py` — MSD→Dan (fallback path)
  - `*_estimator.py` — Celestial, Signicial, Shoegazer, LN
- **`src/03_engine_reference/`** — vendored Sunny engine
  - `sr_core/algorithm.py` — Sunny SR Rebirth engine (vendored; vectorised in 3.1, see the note in the module reference)
  - `sr_core/osu_file_parser.py` — .osu parser (vendored, patched for robustness)
- **`src/09_isor_7k_engine/`** — ISOR 7K ([how it works](src/09_isor_7k_engine/README.md))
- **`src/10_chart_type/`** — What kind of chart it is, for the label of the skins ([how it works](src/10_chart_type/README.md))
- **`src/01_overlay_ui/`** — desktop overlay
  - `main.py` — Entry point, crash log, CLR fix
  - `overlay_host.py` — Window creation, Win32 API, skin loader, live engine bridge
  - `bridge.py` — Python→JS event serialisation
  - `audio_service.py` — Bridges AudioVisualizer to event bus
  - `audio_visualizer.py` — FFT bands from decoded audio file
  - `chart_export.py` — NPS/density chart generator
  - `course_data.py` — Timeline of the map: note density, marathon songs, drops
  - `live_session.py` — Window, OBS and tosu, on and off while running
  - `web_server.py` — The local server that OBS, tosu and browsers read
  - `window_doctor.py` — Finds a way to draw when the window stays black (Windows)
  - `updater.py` — Looks for new versions and installs them
  - `web/` — HTML/JS/CSS: 16 skins + chart renderer. Every image is in [`web/images`](src/01_overlay_ui/web/images), a folder for each dan scale
  - `web_compat/` — Control panel and the pages for OBS and tosu, with their [guide](src/01_overlay_ui/web_compat/README.md)
  - `ffmpeg/` — ffmpeg.exe (Git LFS, for audio decoding), an audio-only build of 3 MB made with `tools/ffmpeg/build_ffmpeg.sh`
- **`config/`**
  - `isor_rewrite_model.json` — Frozen ISOR Rewrite `4.0` weights (motor physics, D4 Graph-TCN, monotone GBDT/kernel specialists)
  - `isor_7k_model.json` — The model of ISOR 7K
  - `isor_7k_scales.json` — The limits of each 7K dan, in the course and in the new one
  - `chart_type_model.json` — The model of the chart type, 4K and 7K
  - `celestial_ruler.json` — 35-slot monotonic frontier rulers for Celestial mode
  - `signicial_ruler.json` — From ISOR's dan to the 18 Signicial stages
  - `sr_means.json` — SR means per Dan (20 general + 4 skillsets)
  - `sr_means_7k.json` — SR means per Tier for 7K (Legacy)
  - `celestial_profiles.json` — 35 slots (7 tiers × 5 categories)
  - `signicial_profiles.json` — 18 Signicial stages
  - `shoegazer_profiles.json` — 12 Shoegazer stages
  - `ln_course_profiles.json` — 16 LN Course stages + OLS regression
  - `family_profiles.json` — Per-family classifier parameters
  - `role_scales.json` — Role weighting for MinaCalc path


### Data flow

1. **tosu** sends live game data via WebSocket (or HTTP fallback)
2. **tosu_source** reads the JSON, detects mods, and emits `MAP_CHANGED`
3. **analysis_coordinator** receives the event, leaves out the maps that are only
   passed over (`map_pace.py`), checks its cache, and queues the map on a **single worker thread** that runs
   the **pipeline**
4. **pipeline** runs two parallel tasks:
   - Primary SR path: parse .osu → extract features → run Sunny SR algorithm
     → classify family → apply per-skillset SR ruler → DP + Dan label
   - MinaCalc path: subprocess to `msd.exe` → 7 skillset MSD values → Dan estimation
5. Results are merged (with marathon duration correction), enriched with
   Celestial/Signicial/Shoegazer/LN Course estimates, and emitted as `ANALYSIS_COMPLETE`
6. **bridge** serialises the result to JSON and calls `window.__overlayFromPython()`
   in the WebView, which updates the overlay display



#### Pipeline Internal Flow

```mermaid
flowchart LR
    subgraph Input["Input"]
        osu[".osu file"]
        mod["DT/HT/NC/NM"]
    end
    subgraph Primary["Primary SR Path"]
        direction TB
        P1["parser.py
        parse .osu"] --> P2["feature_extractor.py
        40 structural features"]
        P2 --> P3["algorithm.py
        Sunny SR calculator"]
        P3 --> P4["classifier.py
        jack/speed/stamina/tech/stream"]
        P4 --> P5["rank_engine.py
        per-skillset rulers
        boundary interpolation
        confidence gate"]
    end
    subgraph MSD["MinaCalc Path"]
        direction TB
        M1["minacalc_bridge.py
        Etterna row format"] --> M2["msd.exe
        7 skillset scores"]
        M2 --> M3["minacalc_estimator.py
        MSD -> Dan estimate"]
    end
    subgraph Merge["Merge"]
        MG1["merge primary + MSD\nmarathon correction"] --> MG2["apply mode estimators
        Celestial / Signicial
        Shoegazer / LN Course"]
    end
    subgraph Output["Output"]
        O1["ANALYSIS_COMPLETE
        DP, Dan, sublevel,
        confidence, family,
        mode estimates"]
    end
    osu --> P1
    osu --> M1
    P5 --> MG1
    M3 --> MG1
    MG2 --> O1
```

#### Rank Engine Detail

```mermaid
flowchart TB
    SR["Sunny SR + features"] --> GATE{"Confidence >= 0.50?"}
    GATE -->|"Yes"| RULER["Select per-skillset ruler
    jack / speed / stamina / tech
    from config/sr_means.json"]
    GATE -->|"No"| GENERAL["Use general ruler
    (average across all skillsets)"]
    SR --> CORRECTIONS["Corrections & Rescues
    speedjack rescue
    jack peak bonus
    stamina BPM rescue"]
    CORRECTIONS --> INTERP
    RULER --> INTERP["Boundary Interpolation
    Each Dan has a SR zone defined
    by midpoint between adjacent means
    DP = floor(dan) + (SR - lo)/(hi - lo)"]
    GENERAL --> INTERP
    INTERP --> SUB{"DP fraction"}
    SUB -->|"0.00-0.20"| LOW["Low"]
    SUB -->|"0.21-0.40"| ML["Mid-Low"]
    SUB -->|"0.41-0.60"| MID["Mid"]
    SUB -->|"0.61-0.80"| MH["Mid-High"]
    SUB -->|"0.81-1.00"| HIGH["High"]
    LOW --> CACHE["Cache result
    LRU 64 entries
    keyed by path+mod+rate"]
    ML --> CACHE
    MID --> CACHE
    MH --> CACHE
    HIGH --> CACHE
```

#### Overlay JS Rendering

```mermaid
flowchart LR
    PY["Python bridge: evaluate_js()"] --> FN["window.__overlayFromPython(payload)"]
    FN --> STATE["Update state machine
    idle -> analyzing -> ready -> error"]
    FN --> TYPE{"Payload type?"}
    TYPE -->|"analysis"| RENDER["_renderAnalysisPayload()"]
    TYPE -->|"music_time"| PROGRESS["Update drainBar %
    + timer display
    + accuracy values"]
    TYPE -->|"map_info"| MAPINFO["Update background image
    artist, title, version
    mod badge"]
    TYPE -->|"state"| CONN["tosu connection status
    waiting / connected / error"]
    RENDER --> MODE{"Scoring mode?"}
    MODE -->|"reform"| REFORM["applyDanResult()
    Dan name + DP + sublevel
    + chart family label"]
    MODE -->|"celestial"| CEL["Tier + Category I-V
    + confidence %"]
    MODE -->|"signicial"| SIG["Stage + subtitle
    + sublevel label"]
    MODE -->|"shoegazer"| SHOE["Stage + sublevel"]
    MODE -->|"ln_course"| LN["Stage + sublevel
    (overrides rice mode)"]
    RENDER --> SKIN["Skin-specific:
    [ui-4] ring SVG stroke-dashoffset
    [ui-5] left panel gradient
    [ui-6] large typography shadow"]
    RENDER --> PALETTE["Set CSS --c1 --c2 --c3
    from dan palette"]
    RENDER --> BARS["Update 5 sub-bars
    progressive lighting
    from DP fraction"]
    RENDER --> VIZ["Update audio visualizer
    FFT spectrum bars"]
```

</details>

<details>
<summary><b>Module reference</b> &nbsp;·&nbsp; every file in the runtime, engines, overlay and config</summary>

### Runtime (`src/02_runtime_bridge/`)

#### `tosu_source.py`
Connects to tosu (WebSocket preferred, HTTP fallback) and emits two event types:
- `MAP_CHANGED` — fired when the selected beatmap or active mod changes. Carries
  a `MapInfo` dataclass with metadata (artist, title, diff, mod speed, background
  image path, etc.)
- `MUSIC_TIME` — fired periodically during gameplay with current position, total
  time, playback speed, and accuracy values

Mod detection reads both osu!stable bit flags (`mods.num`) and osu!lazer's custom
clock rate (`mods.rate`). When a lazer custom rate is detected it overrides the
hardcoded 1.5× (DT) / 0.75× (HT) defaults.

#### `analysis_coordinator.py`
Listens for `MAP_CHANGED` and runs the analysis pipeline on a single worker thread.
Implements:
- **Single worker + pace** — one analysis thread processes requests; going fast
  through the song list, only the map the player stops at is analysed (`map_pace.py`)
- **Result caching** by `(path, mod_label, mod_speed)` — revisiting a map or
  toggling mods is instant (64-entry LRU eviction)
- **Stale-result invalidation** — a monotonically increasing token prevents
  late-running analyses from overwriting newer map results on rapid switches
- **Warmup** — pre-imports numpy and sr_core in a background thread so the
  first analysis doesn't pay cold-start cost

#### `primary_sr_bridge.py`
Wraps `algorithm.calculate()` from the Sunny SR Rebirth engine. Caches SR results
by `(path, mtime, mod)`. Custom osu!lazer clock rates (anything other than the
native HT 0.75× / NM 1.0× / DT 1.5×) are linearly interpolated between the two
nearest native rates — this keeps SR monotonic in rate without modifying
`algorithm.py` itself.

#### `parser.py`
Parses `.osu` files in the `osu file format v2` (used by both osu!stable and
osu!lazer). Extracts hit objects, timing points, BPM, key count, OD, and metadata.
This is a custom parser independent of the vendored `osu_file_parser` in `sr_core/`.

#### `validator.py`
Validates the parsed domain for minimum note count (≥20), minimum drain time (≥5 s),
and LN ratio bands. Returns a confidence multiplier per LN band (high/degraded/gray/
out-of-domain).

```mermaid
flowchart TD
    subgraph TO_SU["tosu websocket"]
        WS["WebSocket Listener\n(tosu_source.py)"]
    end

    subgraph EVENT_BUS["Event Bus"]
        MAP_EV["MAP_CHANGED\n(emitted when map/mod changes)"]
        TIME_EV["MUSIC_TIME\n(emitted during gameplay)"]
    end

    WS -->|"reads new map md5/path"| MAP_EV
    WS -->|"reads current position/acc"| TIME_EV
    
    subgraph COORD["analysis_coordinator.py (Coordination Thread)"]
        CACHE_CHECK{"Is key\n(path, mod, rate)\nin LRU Cache?"}
        MAP_EV --> CACHE_CHECK
        
        CACHE_CHECK -->|"Yes (Hit)"| CACHED_OUT["Directly emit\nANALYSIS_COMPLETE\n(instant display)"]
        CACHE_CHECK -->|"No (Miss)"| RUN_PIPELINE["Increment stale_token\nSpawn background thread"]
    end
    
    subgraph PIPELINE["Analysis Execution (pipeline.py Thread)"]
        RUN_PIPELINE --> PARSE["Parse .osu file\n(parser.py)"]
        PARSE --> VALIDATE{"Validate Beatmap\n(validator.py)"}
        
        VALIDATE -->|"Invalid"| ERR_PAYLOAD["Return error payload\n(domain_out_of_range)"]
        
        VALIDATE -->|"Valid (4K)"| RUN_4K["Primary SR Bridge & MSD Path\n(Sunny SR + MinaCalc)"]
        VALIDATE -->|"Valid (7K)"| RUN_7K["7K Path\n(ISOR 7K, or Boundary\nInterpolation over 18% LN)"]
        
        RUN_4K --> SCALE_CHECK{"Is Lazer custom rate\n(e.g., 1.25x)?"}
        
        SCALE_CHECK -->|"Yes"| TEMP_SCALE["primary_sr_bridge.py\nInterpolate between native rates\n(HT 0.75x / NM 1.0x / DT 1.5x)"]
        SCALE_CHECK -->|"No"| DIRECT_ANALYZE["primary_sr_bridge.py\nAnalyze directly with mod rate"]
        
        TEMP_SCALE & DIRECT_ANALYZE --> SunnySR["sunny_analyze() → Sunny SR\n& component strains"]
        
        SunnySR --> MERGE["Merge & Enrich with alternative estimators\n(Celestial, Signicial, Shoegazer, LN)"]
        RUN_7K --> MERGE
    end
    
    MERGE --> TOKEN_CHECK{"Thread stale_token\n== latest coordinator token?"}
    
    TOKEN_CHECK -->|"Yes"| UPDATE_CACHE["Save result to 64-entry LRU Cache\nEmit ANALYSIS_COMPLETE"]
    TOKEN_CHECK -->|"No"| DISCARD["Discard stale result\n(newer map selected)"]
    
    UPDATE_CACHE & CACHED_OUT --> WEB_BRIDGE["bridge.py\nJSON serialize\nevaluate_js()"]
    WEB_BRIDGE --> WEBVIEW["WebView2 (overlay.js)\nUpdate HTML/badge/skin display"]
```

### Engine (`src/07_model/` + `src/03_engine_reference/`)

#### `sr_core/algorithm.py` (`src/03_engine_reference/sr_core/`)
The Sunny Star Rating Rebirth algorithm for osu!mania 4K. Computes a star rating
from note timing and column data using strain analysis with four component metrics:
- **Jbar** (Same-Column Pressure) — same-column density
- **Pbar** (Pressing Intensity) — overall pressing frequency
- **Xbar** (Cross-Column Pressure) — cross-column density
- **Abar** (Unevenness) — distribution irregularity

The SR is a weighted combination of high-percentile strain values with
logarithmic compression at the high end. This file is vendored from
[Star-Rating-Rebirth](https://github.com/sunnyxxy/Star-Rating-Rebirth).

> ⚠️ **Deviation from upstream (3.1):** `algorithm.py` was **modified** in 3.1 for
> NumPy vectorisation (the inner strain loop was rewritten). It is therefore *not*
> bit-identical to upstream; `osu_file_parser.py` carries a robustness patch
> (lazer files may omit `Source:`). Both are flagged here because "vendored =
> untouched" was previously claimed in this document.

#### `feature_extractor.py`
Extracts structural features from a parsed `.osu` file: stream purity, jack density,
density CV, transition variance, chord complexity, anchor ratio, NPS percentiles,
LN duration CV, and about 40 other metrics used by the classifier and corrections.

#### `classifier.py`
Classifies a map into one of 6 families: **jack**, **speed**, **stamina**, **tech**,
**stream**, or **hybrid**. Uses Sunny SR components (jbar, pbar, xbar, abar means)
combined with structural features from `feature_extractor.py`. The classifier also
detects tech subtypes (chaos / control / hybrid) for UI display.

The pipeline uses a **hybrid family classifier**: `rhythm_profile.py` (pattern-based
texture detection) is the primary source for mid-tier maps (SR < 7.0), with
`classifier.py` used as the bar-ratio fallback and for high-tier maps (SR ≥ 7.0).

Family detection includes a tiebreak rule: maps with >120s drain time AND
high chord fraction are forced to **stamina** to prevent marathon hybrid charts
from being misclassified as jack.

```mermaid
flowchart TD
    INPUT["Input: Sunny SR internals & Feature Extractor metrics"] --> COMPUTE_SCORES["Compute Raw Scores for 5 Families"]
    
    subgraph FAMILIES["Family Scoring Abstractions"]
        COMPUTE_SCORES -->|"Jack"| JS["is_repetitive*50 + jack_density*45\n+ chord_fraction*20 + jack_excess*15\n+ vibro_density*20 + anchor*15 + jack_dom*10"]
        COMPUTE_SCORES -->|"Stream"| SS["stream_purity*45 + (1-chord_fraction*3)*15\n- chord_fraction*12 + stream_dom*20\n+ (1-density_cv)*15 + (0.5-jack_density)*10"]
        COMPUTE_SCORES -->|"Tech"| TS["density_cv*55 + pattern_irreg*25\n+ nps_active_cv*20 + tech_dom*20\n+ transition_var*12 + chord_fraction*8"]
        COMPUTE_SCORES -->|"Speed"| SPS["(bpm_sig*42 + purity*22 + (1-density_cv)*10 + peak*12)\n* speed_chord_gate * speed_regularity"]
        COMPUTE_SCORES -->|"Stamina"| STS["(drain_gate*28 + chord*25 - purity*20\n+ active_ratio*12 + (1-density_cv)*8 + sustained*0.3\n+ drain/150*12) * chord_req * (1-short_pen*0.5)\n* repetitive_penalty"]
    end
    
    JS & SS & TS & SPS & STS --> RANK["Sort Families by Raw Score\nIdentify winner (top_family)"]
    RANK --> CONF{"Confidence Gap\n(top - second) / total*0.10 >= 0.15?"}
    
    CONF -->|"Yes"| CHOOSE_WINNER["Set family = top_family"]
    CONF -->|"No"| HYBRID["Set family = 'hybrid'"]
    
    CHOOSE_WINNER --> TIEBREAKS["Apply Post-Classification Tiebreaks / Guardrails"]
    HYBRID --> TIEBREAKS
    
    subgraph TIEBREAKS_SUB["Tiebreak Logic"]
        TIEBREAKS --> T1{"family in (hybrid, stream)\n& density_cv > 0.35\n& tech_score > 0.75 * stream?"}
        T1 -->|"Yes"| FORCE_TECH["Set family = 'tech'"]
        
        TIEBREAKS --> T2{"family == 'stream'\n& bpm >= 155\n& purity > 0.70\n& chords < 0.30?"}
        T2 -->|"Yes"| FORCE_SPEED["Set family = 'speed'"]
        
        TIEBREAKS --> T3{"family == 'jack'\n& total_notes > 15,000?"}
        T3 -->|"Yes"| FORCE_STAM_HYB["Set family = 'stamina' or 'hybrid'\n(based on stamina vs tech score)"]
        
        TIEBREAKS --> T4{"family in (stream, tech)\n& drain > 120s\n& chords > 0.25\n& stamina > max*0.85?"}
        T4 -->|"Yes"| FORCE_STAMINA["Set family = 'stamina'"]
        
        TIEBREAKS --> T5{"family not in (tech, jack)\n& timing_irreg > 0.4\n& dumpstream traits?"}
        T5 -->|"Yes"| FORCE_TECH2["Set family = 'tech'"]
    end
    
    FORCE_TECH & FORCE_SPEED & FORCE_STAM_HYB & FORCE_STAMINA & FORCE_TECH2 & T1 & T2 & T3 & T4 & T5 --> SUBTYPE{"family is 'tech' or 'hybrid'\n& tech_score >= top_score * 0.85?"}
    
    SUBTYPE -->|"Yes"| CLASSIFY_SUB["Classify Tech Subtype\n(chaos_tech, control_tech, hybrid_tech)\nbased on transition_var, hand_ratio, etc."]
    SUBTYPE -->|"No"| SUB_GENERIC["Set subtype = 'generic'"]
    
    CLASSIFY_SUB --> OUT["Output: dict\n(family, confidence, subtype, subtype_scores, reason)"]
    SUB_GENERIC --> OUT
```

#### `rhythm_profile.py`
Pattern-based chart family classifier. Detects rhythmic textures (streams, jacks,
chords, coordination patterns) directly from the parsed note sequence instead of
Sunny SR component ratios — immune to SR compression at mid-tier levels. Primary
classifier for maps with SR < 7.0, with `classifier.py` as the high-tier fallback.

#### `rank_engine.py`
The core ranking engine. Converts Sunny SR to DP (Dan Points) using per-skillset
SR rulers calibrated from 1500+ maps:

1. **Ruler selection** — chooses the general ruler or a per-skillset ruler
   (jack/speed/stamina/tech) based on the classifier's family and confidence
2. **Boundary interpolation** — each Dan occupies a SR zone defined by midpoints
   between adjacent Dan mean SR values. Maps are interpolated linearly within
   each zone to produce a continuous DP value.
3. **DP = integer + fraction** — the integer part is the Dan number (Alpha = 11,
   Beta = 12, etc.), the decimal indicates position within that Dan.
4. **Speedjack rescue** — when jbar_max ≥ 70 AND jbar_share ≥ 0.55 AND
   pbar_max < 55, forces the jack ruler with a two-stage peak correction.
5. **Jack peak bonus** — additional SR compensation for peak-heavy jack charts
   where raw Sunny SR underrates the difficulty.

SR means are loaded from `config/sr_means.json` (20 general + 80 per-skillset values).
Monotonicity is enforced: each successive Dan must have a higher SR mean.

#### `minacalc_bridge.py`
Runs `msd.exe` (MinaCalc CLI) as a subprocess. Converts `.osu` hit objects to
Etterna row format and pipes them to msd.exe via stdin. Returns 7 skillset scores:
stream, jumpstream, handstream, stamina, jackspeed, chordjack, technical.

#### `minacalc_estimator.py`
Converts MinaCalc MSD scores to Dan estimates. Used as a fallback when the primary
SR path fails, and to feed the alternative mode estimators (Celestial, Signicial,
Shoegazer, LN Course).

#### `celestial_estimator.py`
Celestial Dan estimation (7 tiers × 5 categories = 35 slots). Uses SR boundary
interpolation with per-type rulers (jack/speed/stamina/tech) with shrinkage
toward the general mean. Maps SR to one of: Beginner, Intermediate, Expert,
Mastery, Ascension, Transcendence, Singularity (each subdivided I–V).

#### `signicial_estimator.py`
Signicial stage estimation (18 stages: I–X, Alpha–Theta). Same boundary
interpolation architecture as rank_engine, with per-type rulers and shrinkage.

#### `shoegazer_estimator.py`
Shoegazer stage estimation (12 stages: 1st–10th, Luminal, Tachyon).

#### `ln_course_estimator.py`
LN Course stage estimation (16 stages: 1st–10th, Yoake–Yokaze). Supports 4 LN
subfamilies (allround, jack_technical, inverse, speed_density). Uses SR boundary
interpolation followed by an OLS regression correction based on LN structural
features (hold occupancy, release density, duration CV, etc.).

### ISOR Rewrite Engine (`src/08_isor_engine/`)

DanOverlay `4.0`'s default 4K Rice &amp; Hybrid estimation engine (`ln_ratio <= 0.18`), replacing external Sunny SR / MinaCalc dependencies with an original motor-control simulator calibrated directly on real osu!mania 4K scores before Dan fitting.

#### `isor_engine.py` &amp; `isor_core/`
Unified estimation pipeline in pure NumPy + optional zero-dependency Rust core (`isor_v4_core`):
- **D4 Symmetry Canonicalizer (`chart_parser.py`)** — Shifts the first note to `t = 0 ms`, scales by `1 / rate`, and selects the unique deterministic canonical chart across the 8 symmetries of $D_4$ (`0.00e+00` mirror drift).
- **Stochastic Human Motor Physics (`motor_physics.py`)** — Wing–Kristofferson jitter, same-hand jack vs forearm-rocking ceilings, HKB alternation dynamics, 3-compartment neuromuscular fatigue ($W'_{\text{bal}}$), and ScoreV1 root solving (`96%` / `98%`).
- **$D_4$-Equivariant Graph-TCN (`residual_encoder.py`)** — Anatomically symmetric multi-scale dilated convolutions emitting monotone speed-gated modulations.
- **405-D Event-Driven Calibration (`power_duration.py`, `engine.py`)** — 35 critical-skill quantile roots, unattenuated Power-Duration curves, and four monotone physics-anchored GBDT/kernel specialists blended into `dan_raw` (`dp = dan_raw + 0.5`).
- **Native Rust Core &amp; Rate Monotonicity (`native_bridge.py`, `rust_core/`)** — Zero-dependency `isor_v4_core.dll` / `libisor_v4_core.so` (~158 ms mean per chart) with `0 / 200` rate inversions and `38 / 38` break-removal sensitivity.
- **Honest Engine Attribution** — 4K charts outside ISOR Rewrite's scope (`ln_ratio > 0.18`) are delegated to the Legacy engine and stamped as such (`engine`, `engine_requested`, `isor_delegated_reason`).

#### `README.md`
Exhaustive technical documentation, 7 Verification Gates, data provenance, and benchmark breakdown.

### Overlay (`src/01_overlay_ui/`)

#### `main.py`
Entry point. Sets up:
- **Global exception hook** — saves a report with the full traceback in
  `error logs`, next to the settings (`error_report.py`)
- **PyInstaller CLR fix** — sets `PYTHONNET_PYDLL` and DLL search paths for
  frozen builds
- **Error dialog** — native Windows MessageBox when the overlay crashes before
  the window opens

#### `overlay_host.py`
Window launcher. Creates the pywebview window with:
- **16 built-in skins** — reads `skin` from `%APPDATA%/DanOverlay/settings.json`
- **Dynamic engine switching** — live coordination with `AnalysisCoordinator.set_engine()`
- **Frameless toggle** — Win32 `SetWindowLong` to remove/add title bar
- **Aspect-ratio lock** — subclasses the Win32 WndProc to intercept `WM_SIZING`
  and enforce width/height ratio
- **Overlay pin** — `SetWindowPos(HWND_TOPMOST)` to keep overlay above osu!
- **Audio visualizer** — starts `AudioService` on a background thread
- **Chart generation** — exposes `on_generate_chart` and `save_chart` to JS via
  `window.expose()`
- **WebView2 auto-detect** — scans registry and filesystem for the runtime
- **Skin switching** — `load_url()` to a different HTML file, then `resync()`

#### `bridge.py`
The sole Python→JS communication channel. Subscribes to all event bus events
and serialises them to JSON payloads sent via `window.evaluate_js()`:
- `map_info` — metadata, background image (base64 inline or fallback to tosu)
- `music_time` — playback position, accuracy
- `analysis` — DP, Dan label, sublevel, confidence, mode estimates
- `visualizer` — FFT band data for the audio spectrum
- `state` — overlay state transitions (idle/analyzing/ready/error)
- `notification` — user-facing messages

Also handles JS callbacks for chart saving and settings persistence.

#### `audio_service.py`
Bridges `AudioVisualizer` to the event-driven runtime. Listens for `MAP_CHANGED`
and `MUSIC_TIME` events, emits `AUDIO_BANDS` with FFT data for the spectrum
visualizer.

#### `audio_visualizer.py`
Downloads the current beatmap's audio file from tosu, decodes it with ffmpeg,
and computes real-time FFT bands at the current playback position. Runs in a
background thread with RMS-based silence gating.

#### `chart_export.py`
Generates NPS (notes per second) density charts as PNG images. Prepares the data
for the JS frontend to render via HTML/Canvas, then saves the result.

### Shared (`src/`)

#### `pipeline.py`
Orchestrates the full analysis. Runs two parallel tasks in a `ThreadPoolExecutor`:
- **Primary SR path**: parser → feature extractor → Sunny SR → classifier →
  rank_engine → DP
- **MinaCalc path**: msd.exe → 7 skillsets → Dan estimate

Merges results, applies the marathon duration correction,
and generates Celestial/Signicial/Shoegazer/LN Course estimates.

#### `contracts.py`
Canonical data contracts for the overlay runtime:
- `MapInfo` — metadata about the selected beatmap (md5, path, mods, times)
- `AnalysisResult` — structured output from one analysis pass (DP, label,
  confidence, mode estimates, debug info)
- State constants: `STATE_IDLE`, `STATE_WAITING_TOSU`, `STATE_ANALYZING`,
  `STATE_READY`, `STATE_WARNING`, `STATE_ERROR`

#### `events.py`
Minimal thread-safe publish/subscribe event bus. String-typed events:
`TOSU_STATUS`, `MAP_CHANGED`, `MUSIC_TIME`, `ANALYSIS_STARTED`,
`ANALYSIS_COMPLETE`, `ANALYSIS_ERROR`, `AUDIO_BANDS`, `NOTIFICATION`,
`OVERLAY_STATE`.

#### `resource_path.py`
Path resolver for development and PyInstaller frozen builds. In development mode
it walks up from the module file to the project root; in frozen mode it returns
`sys._MEIPASS`. All file access should go through this helper.

### Web frontend (`src/01_overlay_ui/web/`)

#### `overlay.js`
The overlay frontend (~8000 lines). Handles:
- **State machine** — transitions between `waiting_tosu`, `idle`, `analyzing`,
  `ready`, `warning`, `error`
- **Dan display** — animated Dan badge with label, sublevel, confidence meter
- **Skillset details** — expandable panel showing class probabilities, component
  breakdown, corrections
- **5 dan scales** — Reform, Celestial, Signicial, Shoegazer, LN Course
- **Settings panel** — customizable display options (always on top, frameless,
  aspect ratio lock, UI scale, resize mode, color palette)
- **Skins** — changes between the 15 of them
- **Audio visualizer** — real-time FFT spectrum bars
- **Chart export** — renders NPS/density chart via a canvas-based renderer
- **Animations** — fade transitions, pulse effects, smooth badge updates
- **Keyboard shortcuts** — Tab (pin overlay), Ctrl+, (settings), G (chart image), R (free or locked size)

#### Skins

- **Modern** (`index.html` + `style.css`) — default vertical layout with gradient
  backgrounds, animated Dan badge, spectrum visualizer
- **Classic** (`ui-2/index.html` + `skin.css`) — horizontal layout, compact display
- **Density Graph** (`ui-3/index.html` + `style.css`) — includes a real-time
  density graph canvas alongside the Dan estimate
- **Vertical Monolith** (`ui-4/index.html` + `skin.css`) — SVG ring with radial
  gradient, sub-bars for DP fraction
- **Broadcast Bar** (`ui-5/index.html` + `skin.css`) — horizontal bar with colored
  left panel, compact streamer-friendly layout
- **Dark Vignette** (`ui-6/index.html` + `skin.css`) — floating big-type skin with
  dark anchor gradient, expanded stats drawer
- **Sunny Rebirth** (`ui-7/`) and **Hero-Dan Lazer** (`ui-8/`) — star rating and strain,
  and a compact bar in osu!lazer's style
- **Josh type shit** (`ui-9/`) — the dan alone, for a stream
- **Dynamic Orbital Island** (`ui-10/`), **Chrono-Tachometer Blade** (`ui-11/`) and **Swiss Brutalist
  Ticker** (`ui-12/`) — small bars with an expanded format
- **Pulse** (`ui-13/`) — dan ruler, visualizer and pulses on the beat
- **Course** (`ui-14/`) — density graph, live performance and marathons by stage
- **Josh type shit v2** (`ui-15/`) — the dan over the map's picture, with its own
  marathon mode (`marathon.js`)
- **Kaleido** (`ui-16/`) — a tall card where the map's picture is a kaleidoscope: `kaleido.js` draws it,
  `play.js` follows a play and its stages
- Shared by the last four: `beat/` (beats and drops) and `result/` (dans and results screen). Also `calc/` (the wait
  for a dan), `signs/` (the plus and minus of each dan) and `ai/` (the dans in gold)

#### `graph/chart_renderer.js`
Standalone canvas-based chart renderer. Injected into the WebView when the user
clicks "Export Chart". Draws NPS curve, strain graph, BPM markers, and map
metadata onto a high-resolution canvas, then sends the PNG data back to Python
for saving.

### Config files (`config/`)

| File | Contents |
|---|---|
| `isor_rewrite_model.json` | ISOR Rewrite `4.0`: the frozen weights of the engine |
| `celestial_ruler.json` | Monotonic rulers from ISOR's dan to the 35 Celestial slots |
| `sr_means.json` | SR→DP calibration data: 20 general means (official-only recalibrated) + 4×20 per-skillset means, calibrated from 146 official maps |
| `sr_means_7k.json` | Legacy: SR means for the 15 7K tiers (0th–Stellium), general + per-skillset |
| `celestial_profiles.json` | SR means for all 35 Celestial slots (7 tiers × 5 categories) with per-type overrides |
| `signicial_ruler.json` | Knots of the smooth curve from ISOR's dan to the Signicial scale |
| `signicial_profiles.json` | SR means for all 18 Signicial stages (I–Theta) with per-type overrides |
| `shoegazer_profiles.json` | SR means for all 12 Shoegazer stages (1st–Tachyon) |
| `ln_course_profiles.json` | SR means for 16 LN Course stages + OLS regression model for feature correction |
| `family_profiles.json` | Per-family classifier parameters (signal weights, correction bounds) |
| `role_scales.json` | Role aggregation weights for the MinaCalc path |
| `skin_dimensions.json` | Size and zoom of every skin and format |

</details>

<details>
<summary><b>Estimation systems</b> &nbsp;·&nbsp; Reform, 7K, Shoegazer, Celestial, Signicial, LN Course</summary>

### 4K Reform Dan System

The overlay uses a 20-tier Dan system based on the official Reform Dan packs. Each dan has a **general SR mean** (used as fallback) and **per-skillset SR means** (jack, speed, stamina, tech) that are applied when the classifier is confident (≥50%).

Sublevel thresholds (inclusive upper bound): Low (0–20) · Mid-Low (21–40) · Mid (41–60) · Mid-High (61–80) · High (81–99)

| # | Dan | DP | General SR | Jack SR | Speed SR | Stamina SR | Tech SR |
|---|-----|----|------------|---------|----------|------------|---------|
| 1 | 1st Dan | 1.0–2.0 | 2.94 | 2.34 | 2.94 | 3.38 | 2.84 |
| 2 | 2nd Dan | 2.0–3.0 | 3.23 | 2.35 | 3.50 | 3.48 | 3.08 |
| 3 | 3rd Dan | 3.0–4.0 | 3.51 | 3.17 | 3.78 | 3.79 | 3.09 |
| 4 | 4th Dan | 4.0–5.0 | 4.16 | 3.48 | 4.16 | 4.69 | 3.90 |
| 5 | 5th Dan | 5.0–6.0 | 4.71 | 3.98 | 4.86 | 5.23 | 4.18 |
| 6 | 6th Dan | 6.0–7.0 | 5.12 | 4.75 | 5.29 | 5.65 | 4.50 |
| 7 | 7th Dan | 7.0–8.0 | 5.36 | 4.97 | 5.36 | 5.75 | 5.43 |
| 8 | 8th Dan | 8.0–9.0 | 5.83 | 5.84 | 5.71 | 6.15 | 5.69 |
| 9 | 9th Dan | 9.0–10.0 | 6.15 | 5.85 | 5.98 | 6.26 | 6.31 |
| 10 | 10th Dan | 10.0–11.0 | 6.55 | 6.50 | 6.22 | 6.41 | 6.46 |
| 11 | Alpha | 11.0–12.0 | 6.56 | 6.66 | 6.58 | 6.70 | 6.63 |
| 12 | Beta | 12.0–13.0 | 6.94 | 6.90 | 6.92 | 7.04 | 7.00 |
| 13 | Gamma | 13.0–14.0 | 7.41 | 7.28 | 7.23 | 7.37 | 7.31 |
| 14 | Delta | 14.0–15.0 | 7.91 | 7.91 | 7.91 | 8.04 | 7.99 |
| 15 | Epsilon | 15.0–16.0 | 9.03 | 9.13 | 9.25 | 9.32 | 9.22 |
| 16 | Zeta | 16.0–17.0 | 9.40 | 9.35 | 9.55 | 9.60 | 9.60 |
| 17 | Eta | 17.0–18.0 | 10.13 | 10.38 | 10.05 | 9.96 | 10.25 |
| 18 | Theta | 18.0–19.0 | 10.74 | 10.96 | 10.67 | 10.81 | 10.64 |
| 19 | Iota | 19.0–20.0 | 11.68 | 12.27 | 11.16 | 11.66 | 11.69 |
| 20 | Kappa | 20.0+ | 12.25 | 13.13 | 12.05 | 12.41 | 12.10 |

```mermaid
flowchart TD
    INPUT["Input: Sunny SR & Classifier Results"] --> CONF_CHECK{"Classifier\nConfidence >= 0.50?"}
    
    CONF_CHECK -->|"Yes"| RULER["Select per-skillset ruler\n(jack/speed/stamina/tech)\nfrom config/sr_means.json"]
    CONF_CHECK -->|"No"| GENERAL["Use general ruler\n(average across all skillsets)"]
    
    RULER --> RESCUE{"Is jack family?"}
    RESCUE -->|"Yes"| JACK_RESCUE["Apply Speedjack Rescue\n& Jack Peak Bonus\n(SR correction)"]
    RESCUE -->|"No"| STAM_CHECK{"Is stamina family?"}
    
    STAM_CHECK -->|"Yes"| STAM_RESCUE["Apply Stamina BPM Rescue"]
    STAM_CHECK -->|"No"| INTERP
    JACK_RESCUE --> INTERP
    STAM_RESCUE --> INTERP
    GENERAL --> INTERP
    
    INTERP["Boundary Interpolation\nEach Dan has a SR zone defined\nby midpoint between adjacent means\nDP = floor(dan) + (SR - lo) / (hi - lo)"]
    INTERP --> SUB{"DP Fraction"}
    
    SUB -->|"0.00-0.20"| LOW["Low"]
    SUB -->|"0.21-0.40"| ML["Mid-Low"]
    SUB -->|"0.41-0.60"| MID["Mid"]
    SUB -->|"0.61-0.80"| MH["Mid-High"]
    SUB -->|"0.81-1.00"| HIGH["High"]
    
    LOW & ML & MID & MH & HIGH --> OUT["Output: DP, Dan Label,\nSublevel, Confidence"]
```

---

### 7K Dan System

7K has 15 tiers (0th–Stellium). Charts with up to 18% long notes are read by [ISOR 7K](src/09_isor_7k_engine/README.md). What follows is the Legacy engine, which reads the rest. It is calibrated from 7K dan packs (45 maps, 3 per tier). The pipeline runs a dedicated path: raw SR is computed via `algorithm.calculate()`, then mapped to a tier using boundary interpolation (midpoints between adjacent tier medians) — consistent with the 4K Reform system.

**Classification method:** Given a raw SR, find the tier whose limits contain the SR (the midpoints between its median and the ones beside it), then interpolate: `DP = tier_index + (SR - lo_boundary) / (hi_boundary - lo_boundary)`. Sublevels use symmetric 20% thresholds (Low, Mid-Low, Mid, Mid-High, High), same as all other modes.

#### General 7K SR Means

| Tier | DP Base | Median SR | Mean SR | Min SR | Max SR | Maps (n) |
|------|---------|-----------|---------|--------|--------|----------|
| 0th | 0.0 | 3.7392 | 3.7037 | 3.3056 | 4.0664 | 3 |
| 1st | 1.0 | 4.7131 | 4.6596 | 4.2308 | 5.0348 | 3 |
| 2nd | 2.0 | 4.9136 | 5.1143 | 4.7514 | 5.6780 | 3 |
| 3rd | 3.0 | 5.4499 | 5.4877 | 5.1288 | 5.8844 | 3 |
| 4th | 4.0 | 5.8615 | 5.8614 | 5.5744 | 6.1483 | 3 |
| 5th | 5.0 | 6.0782 | 6.1033 | 5.9730 | 6.2587 | 3 |
| 6th | 6.0 | 6.4382 | 6.5724 | 6.2160 | 7.0631 | 3 |
| 7th | 7.0 | 6.9917 | 6.9788 | 6.7263 | 7.2184 | 3 |
| 8th | 8.0 | 7.6337 | 7.5220 | 7.1528 | 7.7794 | 3 |
| 9th | 9.0 | 7.6437 | 7.7837 | 7.4582 | 8.0920 | 3 |
| 10th | 10.0 | 8.2582 | 8.2658 | 7.9061 | 8.6330 | 3 |
| Gamma (11th) | 11.0 | 8.7916 | 8.6916 | 8.3442 | 8.9389 | 3 |
| Azimuth (12th) | 12.0 | 9.2473 | 9.2493 | 9.1104 | 9.3902 | 3 |
| Zenith (13th) | 13.0 | 9.9851 | 9.9485 | 9.8685 | 9.9918 | 3 |
| Stellium (14th) | 14.0 | 10.5680 | 10.4853 | 10.2731 | 10.6147 | 3 |

Maps below 0th → "Below 0th" (DP < 0.0). Maps above Stellium → "Beyond Stellium" (DP > 15.0).

```mermaid
flowchart LR
    SR7["Raw SR\nalgorithm.calculate"] --> BOUND{"Boundary interpolation\nfind bracket containing SR"}
    BOUND --> G["SR in 4th/5th bracket → tier 4th"]
    BOUND --> A["SR in Gamma/Azimuth bracket → tier Gamma"]
    BOUND --> Z["SR in Zenith/Stellium bracket → tier Zenith"]
    G --> POS["DP = tier_index + (SR-lo)/(hi-lo)"]
    A --> POS
    Z --> POS
    POS --> SUB{"sublevel (DP fraction)"}
    SUB -->|"frac <= 0.20"| SL["Low"]
    SUB -->|"0.21-0.40"| SML["Mid-Low"]
    SUB -->|"0.41-0.60"| SM["Mid"]
    SUB -->|"0.61-0.80"| SMH["Mid-High"]
    SUB -->|"frac >= 0.81"| SH["High"]
```

---

### Shoegazer
12-stage system (1st–10th, Luminal, Tachyon). Calibrated from Shoegazer Dan packs.

| Stage | SR Mean | SR Range (Min – Max) | Overall MSD | MSD Range (Min – Max) | Maps (n) |
|-------|---------|----------------------|-------------|-----------------------|----------|
| 1st | 3.1267 | 3.1267 – 3.1267 | 14.8740 | 14.8740 – 14.8740 | 1 |
| 2nd | 3.5070 | 3.5070 – 3.5070 | 17.1051 | 17.1051 – 17.1051 | 1 |
| 3rd | 3.9562 | 3.9562 – 3.9562 | 18.1818 | 18.1818 – 18.1818 | 1 |
| 4th | 4.6767 | 4.6767 – 4.6767 | 20.7681 | 20.7681 – 20.7681 | 1 |
| 5th | 4.9451 | 4.9451 – 4.9451 | 21.5229 | 21.5229 – 21.5229 | 1 |
| 6th | 5.5769 | 5.5769 – 5.5769 | 23.7762 | 23.7762 – 23.7762 | 1 |
| 7th | 5.6621 | 5.5689 – 5.7553 | 24.2646 | 24.0537 – 24.4755 | 2 |
| 8th | 6.0305 | 6.0012 – 6.0597 | 24.9806 | 24.9306 – 25.0305 | 2 |
| 9th | 5.9935 | 5.9820 – 6.0050 | 25.6022 | 25.5078 – 25.6965 | 2 |
| 10th | 6.6190 | 6.5946 – 6.6434 | 26.5345 | 26.4291 – 26.6400 | 2 |
| Luminal | 7.0461 | 7.0321 – 7.0602 | 28.1662 | 27.5946 – 28.7379 | 2 |
| Tachyon | 7.5711 | 7.4949 – 7.7039 | 29.7369 | 28.7712 – 30.6693 | 3 |

```mermaid
flowchart TD
    INPUT["Input: Sunny SR & MSD Skillsets"] --> VAL{"Has SR > 0?"}
    
    subgraph SR_PATH["SR Interpolation Path"]
        VAL -->|"Yes"| RULER["Build 12-slot SR Ruler\n(general sr_mean per stage)"]
        RULER --> MONO["Enforce Strict Monotonicity"]
        MONO --> MIDPOINTS["Pre-compute Midpoint Boundaries\nbetween adjacent means"]
        MIDPOINTS --> INTERP["Boundary Interpolation\ndp_shoegazer = stage_idx + pos"]
        INTERP --> CLAMP["Clamp dp ∈ [0.5, 12.99]"]
    end
    
    subgraph MSD_PATH["MSD Fallback Path"]
        VAL -->|"No"| MAX_MSD["Get max MSD skillset value\n(overall_msd)"]
        MAX_MSD --> MSD_RULER["Build stage MSD means ruler"]
        MSD_RULER --> MSD_INTERP["Linear Interpolation against ruler\ndp_shoegazer"]
    end
    
    CLAMP --> MAP_STAGE["Map dp_shoegazer to stage key\n(1st to Tachyon)"]
    MSD_INTERP --> MAP_STAGE
    
    MAP_STAGE --> CONF["Calculate Cosine-Smoothed Confidence\nfrom fractional position in slot"]
    CONF --> OUT["Output: ShoegazerResult\n(stage_key, label, confidence, dp_shoegazer)"]
```

### Celestial
35-slot system (7 tiers × 5 categories I–V). Uses SR boundary interpolation with per-type ruler shrinkage toward the general mean.

| Tier | Tier I SR | Tier II SR | Tier III SR | Tier IV SR | Tier V SR |
|------|---------------|----------------|-----------------|----------------|---------------|
| Beginner | 0.3521 | 0.4778 | 1.1373 | 1.8640 | 2.1939 |
| Intermediate | 2.3688 | 2.7081 | 2.9057 | 3.2388 | 3.6187 |
| Expert | 3.7680 | 4.3309 | 4.5624 | 4.5416 | 4.6808 |
| Mastery | 5.1045 | 5.3629 | 5.7535 | 5.7191 | 5.9995 |
| Ascension | 6.0801 | 6.5801 | 6.8393 | 6.9687 | 7.3377 |
| Transcendence | 7.4964 | 7.8092 | 8.0300 | 8.3215 | 8.5645 |
| Singularity | 8.8056 | 8.9126 | 9.4519 | 9.8404 | 10.0878 |

```mermaid
flowchart TD
    INPUT["Input: Sunny SR, MSD Skillsets & Family Hint"] --> VAL{"Has SR > 0?"}
    
    subgraph SR_PATH["SR Category-Specific Ruler Path"]
        VAL -->|"Yes"| TYPE_MAP["Map Family Hint to category key\n(jack/speed/stamina/tech)"]
        TYPE_MAP --> RULER["Build 35-slot Category Ruler\n(blend type-specific SR + general mean)"]
        RULER --> MONO["Enforce Monotonicity"]
        MONO --> MIDPOINTS["Pre-compute Midpoint Boundaries\nbetween adjacent means"]
        MIDPOINTS --> INTERP["Boundary Interpolation\ndp_celestial = slot_idx + pos"]
        INTERP --> CLAMP["Clamp dp ∈ [0.5, 35.99]"]
    end
    
    subgraph MSD_PATH["MSD Weighted-Distance Path"]
        VAL -->|"No"| DIST["Calculate Weighted RMS Distance\n(overall and skillset MSD vs. 35 profile slots)"]
        DIST --> MIN_DIST["Find best slot with minimum distance"]
        MIN_DIST --> MSD_DP["Calculate fractional dp_celestial\nbased on overall MSD difference"]
    end
    
    CLAMP --> MAP_SLOT["Map dp_celestial to slot key\n(Tier + Category I–V)"]
    MSD_DP --> MAP_SLOT
    
    MAP_SLOT --> CONF["Calculate Raised-Cosine Confidence\nfrom fractional position in slot"]
    CONF --> OUT["Output: CelestialResult\n(tier, category, short, label, confidence, dp_celestial)"]
```

### Signicial
18-stage system: Stages I to X, then Alpha to Theta. The table and the diagram are the Legacy engine's, calibrated from the Signicial Dan packs. On ISOR the stage comes straight from its own dan, through a smooth ruler that never goes down (`config/signicial_ruler.json`).

| Stage Key     | Display Name | Subtitle (Stages I-X) | SR Mean | SR Range (Min – Max) | Overall MSD | Maps (n) |
| ---------------| --------------| -----------------------| ---------| ----------------------| -------------| ----------|
| I             | Stage I      | Prelude               | 2.6840  | 1.9220 – 3.0910      | 14.4040     | 4        |
| II            | Stage II     | Abnormality           | 2.9170  | 2.4400 – 3.2530      | 14.6340     | 4        |
| III           | Stage III    | Termination           | 3.3740  | 2.7400 – 3.7680      | 16.1590     | 4        |
| IV            | Stage IV     | Resuscitation         | 3.9750  | 3.6180 – 4.3560      | 18.5230     | 4        |
| V             | Stage V      | Disturbance           | 4.3410  | 3.9230 – 4.7470      | 19.5500     | 4        |
| VI            | Stage VI     | Revitalization        | 4.6610  | 4.4420 – 5.0650      | 20.2360     | 4        |
| VII           | Stage VII    | Motivation            | 5.0060  | 4.8060 – 5.2960      | 21.5980     | 4        |
| VIII          | Stage VIII   | Misfortune            | 5.3020  | 5.0720 – 5.6830      | 22.8840     | 4        |
| IX            | Stage IX     | Catastrophe           | 5.6050  | 5.3300 – 5.8440      | 23.8680     | 4        |
| X             | Stage X      | Finale                | 5.9780  | 5.7350 – 6.2220      | 24.5880     | 4        |
| XI            | Alpha        | —                     | 6.3020  | 6.2300 – 6.4420      | 26.3330     | 4        |
| XII           | Beta         | —                     | 6.6440  | 6.4640 – 6.9570      | 26.7640     | 4        |
| XIII          | Gamma        | —                     | 7.2420  | 6.7190 – 7.6370      | 29.6740     | 4        |
| XIV           | Delta        | —                     | 7.9650  | 7.9010 – 8.0480      | 31.6280     | 4        |
| LastStage     | Epsilon      | —                     | 8.9280  | 8.7340 – 9.2510      | 32.7160     | 4        |
| ExtraStageI   | Zeta         | —                     | 9.5163  | 8.9814 – 9.7821      | 37.5800     | 4        |
| ExtraStageII  | Eta          | —                     | 9.9816  | 9.3905 – 10.3899     | 41.0000     | 4        |
| ExtraStageIII | Theta        | —                     | 10.8000 | 10.4700 – 11.1300    | 45.0000     | 4        |

```mermaid
flowchart TD
    INPUT["Input: Sunny SR, MSD Skillsets & Family Hint"] --> VAL{"Has SR > 0?"}
    
    subgraph SR_PATH["SR Type-Specific Ruler Path"]
        VAL -->|"Yes"| TYPE_MAP["Map Family Hint to skillset key\n(jack/speed/stamina/tech)"]
        TYPE_MAP --> RULER["Build 18-stage Ruler\n(blend type SR × 0.6 + general × 0.4)"]
        RULER --> MONO["Enforce Monotonicity"]
        MONO --> MIDPOINTS["Pre-compute Midpoint Boundaries"]
        MIDPOINTS --> INTERP["Boundary Interpolation\ndp_signicial = stage_idx + pos"]
        INTERP --> CLAMP["Clamp dp ∈ [0.5, 18.99]"]
    end
    
    subgraph MSD_PATH["MSD Fallback Path"]
        VAL -->|"No"| MAX_MSD["Get max MSD skillset value\n(overall_msd)"]
        MAX_MSD --> MSD_RULER["Build stage overall_msd ruler"]
        MSD_RULER --> MSD_INTERP["Linear Interpolation against ruler\ndp_signicial"]
    end
    
    CLAMP --> MAP_STAGE["Map dp_signicial to stage key\n(I–X, Alpha–Theta)"]
    MSD_INTERP --> MAP_STAGE
    
    MAP_STAGE --> CONF["Calculate Cosine-Smoothed Confidence\nfrom fractional position in stage slot"]
    CONF --> OUT["Output: SignicialResult\n(stage_key, label, subtitle, confidence, dp_signicial)"]
```

### LN Course
16-stage system (1st–10th, Yoake–Yokaze). Combines SR boundary interpolation with an OLS regression that adjusts the estimate based on LN-specific structural features (hold occupancy, release density, LN duration CV, simultaneous hold). Supports 4 LN subfamilies: allround, jack_technical, inverse, speed_density.

| Stage | Global SR Mean | Allround SR Mean | Jack Technical SR Mean | Inverse SR Mean | Speed Density SR Mean |
|-------|----------------|------------------|------------------------|-----------------|-----------------------|
| 1st | 1.3050 | 2.3246 | 0.9170 | 0.3730 | 1.6052 |
| 2nd | 2.1515 | 1.7897 | 2.1146 | 1.6848 | 3.0169 |
| 3rd | 2.8504 | 2.7561 | 3.5099 | 2.3061 | 3.4553 |
| 4th | 2.8504 | 2.6084 | 2.9725 | 1.6863 | 3.5086 |
| 5th | 3.2971 | 3.4770 | 3.0857 | 3.4617 | 3.5691 |
| 6th | 3.2971 | 3.1132 | 1.9911 | 3.1251 | 4.5535 |
| 7th | 3.8084 | 4.1950 | 3.6810 | 2.2816 | 5.0759 |
| 8th | 3.9410 | 4.4407 | 2.8157 | 3.4850 | 5.0227 |
| 9th | 4.5798 | 4.9033 | 3.9959 | 4.3624 | 5.0577 |
| 10th | 5.0721 | 5.5391 | 4.7784 | 4.4354 | 5.5354 |
| Yoake | 5.3570 | 5.7238 | 4.0904 | 5.9052 | 5.7086 |
| Yuugure | 5.7562 | 6.0091 | 5.0529 | 5.9866 | 5.9762 |
| Yoru | 6.4753 | 6.3930 | 6.0788 | 6.8257 | 6.6037 |
| Yami | 6.8382 | 6.8910 | 7.0452 | 6.4333 | 6.9833 |
| Yume | 7.1861 | 7.4672 | 6.9865 | 7.1386 | 7.1522 |
| Yokaze | 7.5488 | 6.9452 | 7.5334 | 7.3977 | 8.3187 |

```mermaid
flowchart TD
    INPUT["Input: Sunny SR, MSD Skillsets, LN Family & Features"] --> VAL{"Has SR > 0?"}
    
    subgraph SR_PATH["SR Global Ruler + OLS Regression Path"]
        VAL -->|"Yes"| RULER["Build 16-stage Global SR Ruler"]
        RULER --> MONO["Enforce Monotonicity"]
        MONO --> MIDPOINTS["Pre-compute Midpoint Boundaries"]
        MIDPOINTS --> INTERP["Boundary Interpolation → dp_sr_raw"]
        INTERP --> FEAT_CHECK{"Has LN features?"}
        
        FEAT_CHECK -->|"Yes"| OLS["Apply OLS Linear Regression:\ndp = 0.768*dp_sr + 0.579*hold_occupancy\n+ 5.110*simultaneous_hold + 0.325*release_density\n+ 0.224*ln_duration_cv - 0.265*(dp_sr*hold_occupancy)\n- 3.190"]
        FEAT_CHECK -->|"No"| FALLBACK_SR["Use dp_sr_raw directly"]
        OLS --> CLAMP["Clamp dp ∈ [1.0, 16.99]"]
        FALLBACK_SR --> CLAMP
    end
    
    subgraph MSD_PATH["MSD Fallback Path"]
        VAL -->|"No"| MAX_MSD["Get max MSD skillset value\n(overall)"]
        MAX_MSD --> MSD_RULER["Build global stage MSD ruler"]
        MSD_RULER --> MSD_INTERP["Linear Interpolation against ruler\ndp_ln"]
    end
    
    CLAMP --> MAP_STAGE["Map final dp_ln to stage key\n(1st–10th, Yoake–Yokaze)"]
    MSD_INTERP --> MAP_STAGE
    
    MAP_STAGE --> CONF["Calculate Cosine-Smoothed Confidence\nfrom fractional position in stage slot"]
    CONF --> OUT["Output: LnCourseResult\n(stage_key, label, confidence, dp_ln, ln_family)"]
```

</details>

<br>

<img src="docs/assets/ticks.png" height="9" alt="">

## Building from source

<table>
  <tr>
    <td width="50%" valign="top">
      <h4>You need</h4>
      Python ≥ 3.12, and the pip packages in <code>src/04_packaging_and_launch/requirements.txt</code><br><br>
      <b>WebView2 Runtime</b> (Windows), detected on start; get it from Microsoft if it is missing<br><br>
      <code>tools/bin/msd.exe</code>, the MinaCalc CLI, included in the repository<br><br>
      <b>ffmpeg</b> for the audio visualizer, stored with Git LFS in <code>src/01_overlay_ui/ffmpeg/</code>; looked for next to the executable, then on PATH
    </td>
    <td width="50%" valign="top">
      <h4>Run it</h4>

```bash
python -m venv .venv
.venv\Scripts\pip install -r src/04_packaging_and_launch/requirements.txt
.venv\Scripts\python src/01_overlay_ui/main.py
```

<h4>Package it</h4>

```bash
build.bat          # single-file executable
build.bat --dev    # --onedir, faster to compile
./build_linux.sh   # Linux .tar.gz (run it on Linux)
```

<sub>The build checks that every required file exists (config JSONs, msd.exe, ffmpeg, web assets) before compiling.</sub>
    </td>
  </tr>
</table>

<br>

<img src="docs/assets/ticks.png" height="9" alt="">

## Acknowledgements

- **[Daniel](https://github.com/TheBagelOfMan/Daniel) (TheBagelOfMan)** — The primary inspiration for the DanOverlay project and pioneering real-time Dan estimation overlays for osu!mania.
- **[DanielEtterna](https://github.com/JoseMGS3/DanielEtterna) by [JoseMGS3](https://github.com/JoseMGS3)** — Special thanks and credit for sharing his codebase, providing valuable knowledge, and serving as the primary architectural reference for the Etterna Lua theme bridge integration.
- **ROXY ([Algorithm Specification](https://github.com/LeoBlackMT/osumania_map_analyser/blob/main/docs/roxy_algorithm.md) | [Source Code](https://github.com/LeoBlackMT/osumania_map_analyser/blob/main/ManiaMapAnalyser%20by%20Leo_Black/js/estimator/roxyEstimator.js)) by Leo_Black (MIT)** — Key inspiration for dual burst/sustain strain decay, pattern entropy, and biomechanical modeling, as well as providing the reference VSRG Benchmark dataset.
- **ISOR Engine & VSRG Research** — Developed for DanOverlay, locally evaluated on the [VSRG DanEstimation Benchmark](https://github.com/LeoBlackMT/VSRG-DanEstimation-Benchmark) corpus. Full raw predictions across all 1,397 benchmark rows are available in [ISOR_Rewrite_FullFit.csv](src/08_isor_engine/ISOR_Rewrite_FullFit.csv) (shipped model, in-sample) and [ISOR_Rewrite_Unseen.csv](src/08_isor_engine/ISOR_Rewrite_Unseen.csv) (held-out OOF).
- **[Sunny Star Rating Rebirth](https://github.com/sunnyxxy/Star-Rating-Rebirth)** (sunnyxxy) — Core primary Star Rating difficulty engine.
- **Signicial** — Authorised use of the Signicial Dan scale in the overlay.
- **Etterna MinaCalc MSD** — Multi-skillset difficulty ratings utilized for pattern characterization.
- **tosu** — Real-time osu! memory and WebSocket data provider.

<p align="center"><b>Thank you to everyone who has supported DanOverlay and stayed with it all the way to 4.5.</b><br>I hope you like it more than ever.</p>

<p align="center"><img src="docs/assets/hairline.png" width="100%" height="3" alt=""></p>

<p align="center">
  <sub>Made by <b>8DOUL</b> · Discord <code>agent_ale</code> · <a href="https://dan-overlay.pages.dev/">dan-overlay.pages.dev</a> · MIT license</sub>
</p>
