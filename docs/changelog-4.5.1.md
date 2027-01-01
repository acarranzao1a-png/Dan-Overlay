<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-light.png">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png">
    <img alt="DanOverlay" src="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png" width="380">
  </picture>
</p>

# DanOverlay 4.5.1

7K reads better, and a new version stays when you open it. Thank you to the 7K players who sent their maps. The dan of 4K maps stays as it was.

## Fixed

- **Going back to an old version.** If an older DanOverlay was open, opening the new one showed the old one again
- **7K rolls.** Maps with many rolls or sweeps read too high, up to one dan and a half. On the 7K Regular Dan course, the dans the engine had never seen go from 35 to 43 right out of 60
- **7K star rating.** It is the one of osu! now, with the same decimals
- **7K type of chart.** Fast chordstreams said *SPEED*. Now they say *STREAM*
- **Kaleido.** A map with two types of chart no longer cuts its stars and BPM, and long titles move without stopping

## New

- **Aphelion and Aeternium.** Jinjin is making the 7K course again, with these two dans. *7K dan scale* in the settings shows your maps in it, with their own icons. It is not finished, so the course as it is stays as the default

---

# Each change, one by one

<details>
<summary><b>1. The overlay went back to an older version</b></summary>

**Problem.** After getting a new version, DanOverlay could open as the old one, as 4.0.5 instead of 4.0.6.

**Cause.** Only one copy runs at a time. When another was already open, the new one showed it and closed, without looking at which one was newer. And after a download by hand, *Start with Windows* still opened the old file.

**Solution.** The newer one stays: it asks the older to close and takes its place, unless it is in the middle of an update. *Start with Windows* changes to the newer file by itself.

**Code.** `src/01_overlay_ui/main.py`, `src/01_overlay_ui/shortcuts.py`, `src/platform_compat.py`

**Checked.** With the published 4.0.5 and 4.0.6 open, on Windows and Linux. Opening the same version, or an older one, does what it did before.

</details>

<details>
<summary><b>2. 7K: rolls read too high</b></summary>

**Problem.** Maps with many rolls or sweeps came out higher than they play. *F-777 - Vortex [Stage 2: Tempestuous]* said 7th dan.

**Cause.** Each note of a roll was read as one more row, at 20 rows per second or more, and the hand makes it in one movement.

**Solution.** Three or four notes that go the same way in one hand are one gesture. There is no limit in milliseconds: the cheaper way to play each group is the one that counts, so a higher rate or one more note never lowers the dan. Trills and delays cost the same as before.

**Code.** `src/09_isor_7k_engine/`, `config/isor_7k_model.json`

**Checked.** On songs and dans the engine had not seen:

| | 4.5 | 4.5.1 |
|---|---|---|
| 7K Regular Dan course: exact dan | 35 / 60 | **43 / 60** |
| Same, mean error in dans | 0.46 | **0.39** |
| BMS maps with the most rolls: how much they are over | 0.76 | **0.35** |

*Vortex* says 6th dan low now. 90 readings of 45 4K maps with ISOR, and 45 with Legacy, are the same as in 4.5.

</details>

<details>
<summary><b>3. 7K: star rating and type of chart</b></summary>

**Problem.** The stars of 7K maps were not those of osu!: 11.00 on a map of 11.88. And fast chordstreams, as those of the osu!mania 7K World Cup, said *SPEED*.

**Cause.** The stars came from a Sunny SR adjusted for 4K. The type was learned from packs of delay counted as speed, and most of their maps are full of chords.

**Solution.** The stars of osu!, cut at two decimals as the game does and not rounded, and ours only when the game gives none, as in Etterna. Delay maps with many chords count as stream.

**Code.** `src/01_overlay_ui/web/overlay.js`, `src/02_runtime_bridge/tosu_source.py`, `tools/chart_type/collect.py`, `config/chart_type_model.json`

**Checked.** On 39 maps of the World Cup whose mappers say the type, 37 are right. It was 26.

</details>

<details>
<summary><b>4. 7K: Aphelion and Aeternium</b></summary>

**What it is.** Jinjin is making the 7K Regular Dan course again. Aphelion goes between Zenith and Stellium, Aeternium over Stellium, and most of the other dans move.

**How it works.** *7K dan scale* in the settings: *Current course* or *New course*. Both come from the same result. The limits of the new one are taken from the pictures Jinjin published.

**Code.** `config/isor_7k_scales.json`, `src/pipeline.py`, `src/01_overlay_ui/web/signs/`, `tools/skins/make_7k_emblems.py`

**Checked.** In the 16 skins and on the results screen. Of the ten maps Jinjin has published for it, five say their dan and the other five the one next to it.

</details>

<details>
<summary><b>5. Kaleido: two types of chart, and long titles</b></summary>

**Problem.** With two types, as *STREAM/SPEED*, the line did not fit and the BPM was cut. Long titles stopped for a second and a half at each turn.

**Solution.** When they do not fit, the type goes over the stars and the BPM. A long title waits once, to read how it starts, and then it does not stop.

**Code.** `src/01_overlay_ui/web/ui-16/kaleido.js`, `src/01_overlay_ui/web/ui-16/skin.js`

</details>

# Known limits

<details>
<summary><b>What this version does not do yet</b></summary>

- Very fast 7K rolls, nearly chords, can still read about half a dan high.
- In 7K, very dense jacks can read up to 3 dans high.
- 7K maps with more than 18% long notes are still read by Legacy.
- The new 7K course is not finished, so its limits can change.
- An older version that is open wins over 4.5 or older. Close it before opening this one if you are not sure.

</details>

[Every change in the code](https://github.com/acarranzao1a-png/Dan-Overlay/compare/4.5...4.5.1) · Questions or problems: `agent_ale` on Discord, or an [issue](https://github.com/acarranzao1a-png/Dan-Overlay/issues) · **By 8DOUL**
