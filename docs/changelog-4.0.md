<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-light.png">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png">
    <img alt="DanOverlay" src="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png" width="380">
  </picture>
</p>

# DanOverlay 4.0

**The biggest DanOverlay update so far. A new engine, no window needed, and now on Linux too.**

Thank you to everyone who has stayed with DanOverlay all the way here. This one is for you.

ISOR has been rewritten from scratch, and your dan can now live inside osu!, in OBS or in a much lighter window, all set from one control panel.

## Download

| System | File |
| :--- | :--- |
| **Windows** 10 / 11, 64-bit | `DanOverlay.4.0.exe` |
| **Linux** x86-64, glibc 2.38 or newer | `DanOverlay-4.0-linux-x64.tar.gz` |

There is no installer: open it and the control panel guides you. For osu! you also need [tosu](https://tosu.app) running. For Etterna, turn the window on in the panel.

**Coming from 3.3.1?** Download 4.0 from here, as that version does not update itself. From 4.0 on, DanOverlay tells you when there is a new one. The first time, it switches to the new Course skin and to ISOR; you can change both back.

---

## ISOR, rewritten

- **It no longer uses MinaCalc or Sunny SR.** ISOR simulates how fingers move, how patterns are read and how fatigue builds up, and finds how good a player has to be to reach 96 %.
- **A chart and its mirror read the same, and a higher rate never reads lower.**
- **It answers all 1,295 Rice and Hybrid maps** of [Leo_Black's benchmark](https://github.com/LeoBlackMT/VSRG-DanEstimation-Benchmark) (evaluated Dec 19, 2026), which go from 1st dan to Theta. Its own scale goes up to Kappa.

| 1,295 maps | Within ±0.20 dan | Within ±0.50 | Mean error |
| :--- | :---: | :---: | :---: |
| **Unseen**: songs kept out of training | **65.3 %** | **92.7 %** | **0.2025** |
| **Full Fit**: the model you download, on songs it trained with | 88.9 % | 98.2 % | 0.0910 |

Unseen is the one to expect on a new map. Full Fit is like taking an exam after seeing the questions. On this benchmark, Unseen is slightly behind 3.3.1 (0.1950 on 1,280 maps), and it gets there without anyone else's calculator. [Full results and every prediction](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/src/08_isor_engine/README.md).

**Three scales to choose from** with ISOR: Reform, **Celestial** and, new on it, **Signicial**, with its own logos. This is Signicial's first calibration on ISOR, and it will keep improving. Pick one in the panel or in the window's settings.

LN courses and 7K are still estimated by the Legacy engine, and DanOverlay switches to it by itself.

## tosu, OBS or a window

- **Inside osu!** with tosu (Windows), as a **Browser source in OBS**, or in its own **window**. Change between them without restarting.
- **One control panel for everything.** Each place can have its own skin, background, format and size, with a live preview.
- **Transparent background** for streaming.

[How to set up each one, step by step](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/src/01_overlay_ui/web_compat/README.md).
- **Automatic window recovery on Windows.** If WebView2 fails to start or opens black on a PC, DanOverlay switches rendering mode by itself, or falls back to Chrome / Edge in app mode.

<p align="center">
  <img src="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/screens/panel-obs.webp" alt="DanOverlay's control panel" width="760">
</p>

## Linux

The same engine and skins, with its own window and OBS support. On Linux, tosu's in-game overlay is not available yet, so use the window over the game. [Supported distributions](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/README.md#windows-and-linux).

## Lighter

| Window on Windows | Memory 3.3.1 | 4.0 |
| :--- | :---: | :---: |
| Playing osu! | 268 MB | **75 MB** |
| Etterna, choosing a song | 201 MB | **48 MB** |

<sub>Typical values (Dec 26, 2026), both versions at the same time on one laptop (Core i7-9750H, GTX 1650, Windows 11), with the same skin and simulated game data, once a map had been analysed.</sub>

- **The dan no longer waits for the extra numbers.** It shows as soon as it is ready; MSD and QSR follow. It makes the biggest difference when the game keeps the processor busy.
- **Behind a full-screen game, or minimised, the window stops drawing.** If it is pinned with `Tab`, or OBS is open, it keeps going.
- **A smaller file on Windows, about 45 MB.** It unpacks half as much at every start, so it opens sooner.
- **Going fast through the song list** no longer works out every map you pass over: only the one you stop at.

## Skins and music

- **15 skins, three of them new:** **Course**, **Pulse** and **Josh type shit v2**.
- **Pulses on the beat** of the chart, and the drops of the song, in play and in the menu preview: Pulse becomes a speaker that holds its breath and hits, Course runs one last lap, and Josh type shit v2 has three to choose from (Prism, Melt and Glass).
- **Live performance on every map** (Course): your accuracy, the level you are playing at and what is missing for the next clear, while you play. It can be left for marathons only.
- **The same accuracy as your game**: ScoreV1 in osu!stable, ScoreV2 with its mod and in osu!lazer.
- **Dan Reform marathons live** in the Course skin: accuracy by stage and of the whole course, breaks, pauses and a summary at the end.
- **Marathons in Josh type shit v2** too: your accuracy and a ring with one arc for each song while you play, and at the end the total with the accuracy of every song. It can be switched off.
- **The results screen** shows the mods of the score itself.

## Etterna

- Star rating, rate, density graph and beat pulses, while you play and in the song preview.
- Better reading of `.sm` files, and the right chart when a file has several.

---

## Good to know

- **At start, memory goes up to about 240 MB for a moment.** Loading the ISOR model takes around a second, longer on a slow PC. It happens once per start, and then it goes back down.
- **Etterna has no in-game overlay yet.** Play in windowed or borderless mode, and press `Tab` to keep the window on top.
- **On Windows, QSR needs [.NET 8](https://dotnet.microsoft.com/download/dotnet/8.0).** Without it everything else works, and QSR is simply not shown.
- **On Linux, install `ffmpeg`** from your distribution if you want the visualizer and the pulses that follow the audio. The rest works without it.
- **Windows may show a warning** the first time you open it, because the program is not signed.

## Thanks

[Daniel](https://github.com/TheBagelOfMan/Daniel) by TheBagelOfMan for the inspiration, [JoseMGS3](https://github.com/JoseMGS3/DanielEtterna) for the Etterna bridge reference, Leo_Black for the benchmark, Sign for the Signicial scale, [tosu](https://tosu.app), MinaCalc from Etterna, sunnyxxy's star rating, Quaver's QSR, icyilc for the dan letters, and everyone who tried the betas.

**And thank you all for your support.** Every report, idea and message helped shape this version. I hope DanOverlay now feels more like the overlay you wanted. Enjoy 4.0, and good luck with your next dan!

Questions or problems: `agent_ale` on Discord, or an [issue](https://github.com/acarranzao1a-png/Dan-Overlay/issues).

**By 8DOUL · MIT license**
