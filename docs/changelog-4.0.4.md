<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-light.png">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png">
    <img alt="DanOverlay" src="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png" width="380">
  </picture>
</p>

# DanOverlay 4.0.4

Live performance in Etterna, less memory, and fixes for what you reported. The dan of every 4K and 7K map stays as it was, and so do your settings.

## New

- **Live performance in Etterna.** Course (skin 14) shows your percentage, grade, judge and the dan you are playing at. Pulse and Course show it on the results too. Restart Etterna once after updating
- **Maps without a dan.** With 5K, 6K, 8K or another osu! mode, every skin says *Format not supported*
- **Open error logs**, a button in the control panel

## Fixed

- **Marathons.** Every stage keeps its result, not only the last one
- **osu!lazer.** Your result shows with the new results screen too
- **Etterna's grades.** They are the game's own (AA from 93%), with the judge you play on
- **Name of the program.** After an update it says the version you really have, and your shortcuts follow it
- **Error logs.** They are not on your desktop any more, and the same error is not saved again

## Improved

- **Memory.** DanOverlay gives it back every time, not once for each map: about 7 to 15 MB at rest with OBS / tosu. The window on Linux uses about half
- **Update screen.** Simpler, and it fits in any window size

---

# Causes and solutions

<details>
<summary><b>1. Marathons: only the last stage had a result</b></summary>

**Problem.** At the end of a marathon the last stage had its accuracy and its dan, and the ones before it were blank.

**Cause.** Only the page of the overlay knew how many judgements there were at the end of each stage. If it lost the play halfway, it could not tell the finished stages apart. That happened when OBS or tosu reloaded the page, when the skin was changed, or when the game reported the menu or an empty score for a moment. Skins 14 and 15 also closed the play as soon as one report said "menu".

**Solution.** The program keeps the counts at the end of each stage while it runs, and sends them with every report of the play. A page that arrives late fills in the stages it did not see. Before closing a marathon, the skins wait 0.9 s in case the menu was only a wrong report.

**Code.** `src/01_overlay_ui/stage_marks.py` (new), `src/01_overlay_ui/bridge.py`, `src/01_overlay_ui/web/result/dan-levels.js`

```python
# stage_marks.py: a stage ends when the count reaches its last note
for k, end in enumerate(ends):
    if n < end:
        break
    if play.marks[k] is None:
        play.marks[k] = [n, w] if n - end <= FAR else False
```

```diff
  // ui-14/skin.js
- if (!P || P.results || V.phase !== "summary" || performance.now() - leftAt > 4000) {
+ const wait = !P || P.results ? 0 : V.phase === "summary" ? 4000 : courseOn && !single() ? 900 : 0;
```

**Checked.** Simulated marathons, with the page reloaded in the middle and with wrong reports from the game.

</details>

<details>
<summary><b>2. osu!lazer: no result with the new results screen</b></summary>

**Problem.** With *Use new results screen* on (osu!lazer 2026.1223 or newer), nothing showed after a play.

**Cause.** It is not in DanOverlay: tosu, up to 4.27.0, does not know that screen and reports state `0`, the main menu, instead of `7`, the results. tosu has already fixed it for its next version.

**Solution.** DanOverlay remembers the play in progress. If it reached the last note and lazer then says "menu", that is the results screen, and the last counts of the play are its result. A play left halfway is not taken for one.

**Code.** `src/02_runtime_bridge/tosu_source.py`

```python
if is_lazer and game_state == 0 and play and play["ended"] and play["md5"] == md5:
    return play          # treated as state 7
```

**Checked.** Simulated plays without mods, with DT and in a marathon, and seven cases that decide if it is a result. Not tried in the real osu!lazer.

</details>

<details>
<summary><b>3. Etterna: wrong grades, and no judge</b></summary>

**Problem.** Some scores had a lower grade than in the game: 95.24% was an A in DanOverlay and an AA in Etterna. The result did not say the judge either.

**Cause.** The cut-offs were written by hand in the page, and those of AAAA, AAA, AA and A were too high. Etterna uses the same ones for every judge.

| Grade | Before | Etterna |
| :--- | :---: | :---: |
| AAAA | 99.970 | **99.955** |
| AAA | 99.80 | **99.70** |
| AA | 96.50 | **93.00** |
| A | 85.00 | **80.00** |

**Solution.** The grade comes from the game (`GetGradeFromPercent`), and the correct cut-offs are only used if a theme has an older bridge. The result shows the judge (`AA 95.24% · J5`), and both are written again if you change it on the results screen.

**Code.** `src/02_runtime_bridge/etterna/bridges/dan_overlay_eval.lua`, `src/02_runtime_bridge/etterna/etterna_source.py`

```diff
- } else if (acc >= 96.50) {   // web/overlay.js
-   resultText = "AA";
+ wifeGrade = tostring(GetGradeFromPercent(percent / 100.0) or "")   -- dan_overlay_eval.lua
```

**Checked.** With simulated results, and with the judge changed the way Til Death and Rebirth do it.

</details>

<details>
<summary><b>4. Etterna: live performance</b></summary>

**Problem.** During a play in Etterna, DanOverlay did not know your hits, so there was no live dan and no *PLAYED AT* on the results.

**Cause.** Etterna's percentage cannot be used in the place of osu!'s. It is stricter and every judge changes it: the same play that is worth 96% in osu!mania (OD 8) is 91.0% on J4, 88.1% on J5 and 72.8% on J7.

**Solution.** The dan does not come from the percentage. Each note is judged again by its milliseconds, with the windows of osu!mania at OD 8. The same hits are worth the same dan in both games and with any judge.

**Code.** `src/02_runtime_bridge/etterna/bridges/dan_overlay_gameplay.lua`

```lua
if not ms or ms > 127 then miss = miss + 1
elseif ms <= 16 then best = best + 1
elseif ms <= 40 then good = good + 1
elseif ms <= 73 then okay = okay + 1
elseif ms <= 103 then bad = bad + 1
else worse = worse + 1 end
```

It keeps six numbers and writes one short line at most every 0.35 s. With *Live performance* off it counts nothing. [How it works](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/src/02_runtime_bridge/etterna/bridges/README.md#4-live-performance).

**Checked.** The counts are the same as in 152 real replays, one by one, at about 2.4 millionths of a second for each note.

</details>

<details>
<summary><b>5. 5K, 6K and other modes had a false dan</b></summary>

**Problem.** A 6K map showed the dan of a 4K one, or *1st Dan, DP 0*.

**Cause.** There were two. Nobody looked at the number of keys before computing, so some 5K and 6K maps with long notes reached the older engine and came back with a dan. And when the engine did reject a map, the page drew that empty answer as if it were a result: a DP of 0 is the first dan of the list.

**Solution.** The map is looked at first. If it is not 4K or 7K, nothing is computed and the 15 skins show the same screen, with the shape of their card. An empty answer is not drawn as a dan any more. For osu! the file itself is read, because EZ and HR change the CS that tosu gives.

**Code.** `src/02_runtime_bridge/map_format.py` (new), `src/02_runtime_bridge/analysis_coordinator.py`, `src/01_overlay_ui/web/overlay.js`

```python
# analysis_coordinator.py
if getattr(map_info, "unsupported", ""):      # "6K", "osu!taiko"
    self._pending_map = self._pending_token = self._pending_key = None
    return
```

```diff
  // overlay.js
+ if (payload.state === "error") { _showNoDan(""); _danArrived(true); return; }
```

**Checked.** The 15 skins with a 6K chart and back to 4K, and 5K, 6K and taiko maps of osu!.

</details>

<details>
<summary><b>6. The memory was not given back</b></summary>

**Problem.** With only OBS / tosu on, DanOverlay could stay at 40 MB, when it needs much less at rest.

**Cause.** It gave back its idle memory once after each map. What a play took later stayed until the next map. On Windows, closing the window did not ask for it either. And the window on Linux, which is a process of its own, never did it.

**Solution.** It looks again and gives it back whenever it has grown. While you go through songs on Windows it also has a limit. On Linux the window does the same in steps of 1 MB.

**Code.** `src/01_overlay_ui/memory_saver.py`, `src/01_overlay_ui/live_session.py`, `src/01_overlay_ui/qt_window.py`

```diff
  # memory_saver.py
- if not self._due or time.monotonic() - self._busy_at < QUIET_S:
-     continue
+ elif now > self._low + GROWN_MB and time.monotonic() >= self._again_at:
+     self._trim()
```

```diff
  # live_session.py, when the window closes
+ if self._saver is not None:
+     self._saver.again()
```

**Checked.**

| | 4.0.3 | 4.0.4 |
| :--- | :---: | :---: |
| Windows, OBS / tosu, after closing the window | 15.5 MB | **about 8 MB** |
| Windows, window, highest while going through songs | 317 MB | **254 MB** |
| Linux, window, at rest | about 330 MB | **about 160 MB** |

The window stays at 60 FPS while it happens. In the first try on Linux all of it was given back at once and the picture stood still for 0.35 s; that is why it goes in small steps. The figure of Linux needs zram or a swap on an SSD, and DanOverlay opened from the menu.

</details>

<details>
<summary><b>7. The name of the file said an old version</b></summary>

**Problem.** After updating from inside, `DanOverlay 4.0.1.exe` could have 4.0.3 inside.

**Cause.** The new program took the place of the old one with its same name, and that name has the version of the first download.

**Solution.** Each update puts its own version in the name. The shortcuts, the start with Windows and the Linux menu entry follow it. A name that you chose stays. If the update comes from 4.0.3 or older, the program fixes its name the first time it opens.

**Code.** `src/01_overlay_ui/updater.py`, `src/01_overlay_ui/shortcuts.py` (new)

```diff
- _rename(staged_path, target_path)
+ final_path = path_of_version(target_path, version)
+ _rename(staged_path, final_path)
```

**Checked.** A real update from 4.0.3 to 4.0.4 with the compiled programs.

</details>

<details>
<summary><b>8. Error logs on the desktop</b></summary>

**Problem.** A folder with error logs appeared on the desktop, and it could fill with files that said the same.

**Cause.** The folder was there on purpose, to be easy to find. An error was only remembered until DanOverlay closed, so one that failed at every start made a new file each time.

**Solution.** They are in `error logs`, next to the settings, and the control panel opens it. The ones on the desktop move there. A known error is not written again, and only the last ten files stay.

**Code.** `src/error_report.py`

```diff
- for folder in (desktop_dir() / FOLDER, Path.home() / FOLDER):
+ if mark in known:                          # another day's: it is there, and it was told
+     return str(folder / known[mark])
```

</details>

<details>
<summary><b>9. The update screen did not fit</b></summary>

**Problem.** In small windows, or with a skin that has its own zoom, the update screen was too large and full of text.

**Cause.** It read the zoom of the page once, when it opened. The skin could change it afterwards.

**Solution.** It follows the zoom all the time, and it only says what matters: the version you have, the new one and the buttons *Update*, *Not now* and *Skip this version*.

**Code.** `src/01_overlay_ui/web/overlay.js`

```diff
- const rawZoom = parseFloat(document.documentElement.style.zoom || "1") || 1;
+ const _updZoomWatch = new MutationObserver(_fitUpdatePrompt);
```

</details>

# Known limits

<details>
<summary><b>What this version does not do yet</b></summary>

- **osu!lazer:** an old score opened from song select, with the new results screen, needs the next version of tosu.
- **Marathons:** if DanOverlay is opened in the middle of one, the stages that were already over say *NOT TRACKED*. The Shoegazer, Malody and Joker dans are not recognised as marathons yet.
- **Etterna:** on charts full of long notes the live dan is less exact, because Etterna does not judge how you release them. There are no pauses in Etterna, so none are shown.
- **Very short maps:** one with only a few notes can still show *1st Dan*.
- **osu!lazer's Inverse mod** is not taken into account.
- Live performance in Etterna and the result in osu!lazer were checked with replays and simulated plays. If something looks wrong in your game, please report it.

</details>

[Every change in the code](https://github.com/acarranzao1a-png/Dan-Overlay/compare/4.0.3...4.0.4) · Questions or problems: `agent_ale` on Discord, or an [issue](https://github.com/acarranzao1a-png/Dan-Overlay/issues) · **By 8DOUL**
