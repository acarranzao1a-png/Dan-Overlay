<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-light.png">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png">
    <img alt="DanOverlay" src="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png" width="380">
  </picture>
</p>

# DanOverlay 4.0.1

**Marathons rated song by song, a window that recovers by itself, and a golden surprise.**

Almost everything here comes from your reports in the first days of 4.0. Thank you! The engine is the same as in 4.0, so the dan of every map stays as it was.

## Download

| System | File |
| :--- | :--- |
| **Windows** 10 / 11, 64-bit | `DanOverlay.4.0.1.exe` |
| **Linux** x86-64, glibc 2.38 or newer | `DanOverlay-4.0.1-linux-x64.tar.gz` |

**Already on 4.0?** DanOverlay tells you about this version and can update itself. From 3.3.1 or older, download it from here.

---

## Marathons

- **Each song has its own dan.** Choosing a marathon still shows the dan of the whole course, but once you play it every song is rated by itself, as if it were a single map. Before, a song took the dan of the whole marathon. On 57 songs that also exist as single maps, both ways agree within 0.04.
- **Course** (skin 14) shows the dan of each song that is left, and **Josh type shit v2** (skin 15) changes its name and emblem with the song. At the end you see the dan you played each one at, and the total.
- **More marathons are recognised:** the ones without "Marathon" in their name, and reuploads that lost a break and showed 3 stages instead of 4.
- **Fixed:** a finished marathon could end as "NOT TRACKED".

## Live performance

- **Played part**, a new option in Course: your level goes by the part of the map you have played so far, so an easy intro no longer shows a level you have not reached yet. *Whole map* is still the default, and both end in the same result.
- **Accuracy is always ScoreV1**, in osu!stable and in lazer. In lazer it can differ from the number the game shows.

## The window

- **It recovers by itself.** If the window turns black, closes or stops responding, DanOverlay notices and opens it again another way, instead of staying stuck in front of your game.
- **Fixed: it got smaller every time you closed the settings** on screens with a display scale other than 100 %. With that scale, every skin also opened too small.
- **Skins shrink instead of being cut** when you make the window smaller, and each one has a minimum size.
- Some numbers were cut in the expanded layout of skins 4, 6 and 8. Not any more.

## New looks

- **7K has its own medals**, with seven sides, from 0 to Stellium.
- **The AI dans get the treatment they deserve.** Pick an Epsifeng, a SiFeng or one of their friends, wait a few seconds and see what happens. It works in skins 13, 14 and 15, and their marathons have something too. It is only for show: the dan is estimated like any other.
- **DP scale**, an option for the number: *Standard* (a mid is 14.50) or *Leo_Black* (a mid is 14.00). The dan and its level do not change.

---

## Good to know

- The dan of each song, *Played part* and the golden dans need the **Reform** scale.
- If your window still stays black, please send me `%APPDATA%\DanOverlay\window.log`. It says exactly what happened.
- Windows may show a warning the first time you open it, because the program is not signed.

Everything new in 4.0 is in [its own changelog](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/docs/changelog-4.0.md).

**Thank you to everyone who sent a report, a screenshot or a map.** Most of this version exists because of you.

Questions or problems: `agent_ale` on Discord, or an [issue](https://github.com/acarranzao1a-png/Dan-Overlay/issues).

**By 8DOUL · MIT license**
