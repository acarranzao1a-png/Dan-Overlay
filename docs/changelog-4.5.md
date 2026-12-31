<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-light.png">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png">
    <img alt="DanOverlay" src="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png" width="380">
  </picture>
</p>

# DanOverlay 4.5

ISOR reads 7K now, there is a tall skin for the side of your playfield, and every dan has its own plus and minus. The dan of 4K maps stays as it was. **The dan of most 7K maps changes, and it is usually higher:** the old engine read them low.

## New

- **ISOR for 7K.** From 0th to Stellium, with the same setting as in 4K. On the 60 charts of the 7K Regular Dan course it says the exact dan in 51, and it was 12 before
- **Kaleido.** A tall skin made of the map's own picture, for the game or a stream. Four formats with *L*: only the picture, with the dan, complete, or only words
- **Plus and minus.** Each dan has its own in Course and Kaleido, with its colours and its motion
- **Type of chart.** It is worked out from the patterns, in 4K and 7K: jack, speed, stamina, tech, or a mix of two
- **7K icons.** Modern, Classic and Graph have them too
- **Accuracy in marathons.** In Course and Kaleido, the large number can be the one of the stage or the one of the whole course, as in the game

## Fixed

- **Changing the engine.** The dan of the map on screen changes at once
- **7K in the older skins.** The star rating is not called MSD any more
- **Graph skin.** It does not keep the graph of the map before
- **Marathons with four songs.** Some Reform packs showed three stages
- **Accuracy in osu!lazer.** It does not drop for a moment, up to 1.6%, during a play

---

# Causes and solutions

<details>
<summary><b>1. 7K maps read one dan low</b></summary>

**Problem.** A 7K map with the difficulty of a Gamma was shown as a 10th. It happened with all of them.

**Cause.** The Legacy engine compares the star rating of a map with the middle value of each dan. The limits between two dans were written one place off, so each map got the name of the dan below.

**Solution.** 7K charts with up to 18% long notes are read by a new engine, ISOR 7K, which does not use the star rating. The ones with more long notes stay on Legacy, with its limits corrected.

**Code.** `src/09_isor_7k_engine/`, `src/pipeline.py`

```diff
- boundaries.append((lo, hi, i))        # centred in the dan i + 1
+ edges = [lo_0] + mids + [hi_last]     # the dan i goes from edges[i] to edges[i + 1]
```

**Checked.** On the 60 charts of Jinjin's 7K Regular Dan course: 12 exact before, 51 now, and the mean error went from 1.17 dans to 0.30. The engine knows those charts. Leaving out the whole dan each time, so that it has never seen it, 35 of 60 are exact and the mean error is 0.46. [How it works and where it fails](https://github.com/acarranzao1a-png/Dan-Overlay/blob/main/src/09_isor_7k_engine/README.md).

260 readings of 110 4K maps, with DT and other rates, are the same as in 4.0.6.

</details>

<details>
<summary><b>2. The type of chart was often wrong</b></summary>

**Problem.** Many speed maps said *TECH* or *HYBRID*, and in 7K there was no type.

**Cause.** The type was the highest of the MSD skillsets. They measure how hard each skill is, which is not the same as what the chart is made of, and there are none for 7K.

**Solution.** A small model looks at the notes: the size of the chords, how soon a column comes back, and how even the spacing is. It takes about 3 ms and does not change with the rate. When two types are close it shows both, like *SPEED/TECH*.

**Code.** `src/10_chart_type/`

**Checked.** With songs it had not seen: 96.5% right on the 4K charts of Leo_Black's benchmark (87.0% before) and 92.9% on practice packs (83.6% before). In 7K, 94.3% on packs of one type and 85% on the dan course.

</details>

<details>
<summary><b>3. The dan did not change with the engine</b></summary>

**Problem.** After choosing ISOR or Legacy, the map on screen could keep its old dan until another map was selected.

**Cause.** On a map that had been seen before, DanOverlay worked out again the last map it had calculated, not the one on screen.

**Solution.** It remembers which map is on screen, and calculates that one.

**Code.** `src/02_runtime_bridge/analysis_coordinator.py`

```diff
- self._on_map_changed(self._pending_map, force=True)
+ self._on_map_changed(current, force=True)
```

**Checked.** In the 16 skins, changing from ISOR to Legacy and back on 4K and 7K maps.

</details>

<details>
<summary><b>4. Where the images are</b></summary>

**Problem.** The icons of the dans were spread over ten folders of the code.

**Solution.** They are all in [`src/01_overlay_ui/web/images`](https://github.com/acarranzao1a-png/Dan-Overlay/tree/main/src/01_overlay_ui/web/images), a folder for each scale, with a list of what each file is.

**Checked.** Every skin loads exactly the same picture for every dan as before.

</details>

<details>
<summary><b>5. Four songs, three stages</b></summary>

**Problem.** In 14 Reform marathons, two songs were shown as one stage.

**Cause.** A stage ends at a break that has a new timing after it. The timing could come up to 5 ms after the first note, and in these files it comes 8 ms after.

**Solution.** Up to 15 ms, and a Reform course left with fewer than four songs is also searched by its rests.

**Code.** `src/01_overlay_ui/course_data.py`

**Checked.** On 941 maps of dan packs: those 14 now have four stages, and the others are the same as before.

</details>

<details>
<summary><b>6. The accuracy could drop for a moment</b></summary>

**Problem.** In osu!lazer and with ScoreV2, the accuracy on the card could be up to 1.6% low, and stay so for a while.

**Cause.** DanOverlay finds out if a rainbow 300 is worth 300 or 305 by comparing its accuracy with the game's. When the two are read some notes apart, the wrong value can match once by chance, and once was enough.

**Solution.** It has to match four times in a row.

**Code.** `src/02_runtime_bridge/tosu_source.py`

**Checked.** In 300 simulated plays with the readings out of step, none kept the wrong value.

</details>

# Known limits

<details>
<summary><b>What this version does not do yet</b></summary>

- 7K maps with more than 18% long notes are still read by Legacy.
- In 7K, very dense jacks can read up to 3 dans high.
- Speed and tech are the two types it confuses most.
- 7K and Kaleido were tried with a simulated osu!. If something looks wrong in your game, tell me the name of the map.

</details>

[Every change in the code](https://github.com/acarranzao1a-png/Dan-Overlay/compare/4.0.6...4.5) · Questions or problems: `agent_ale` on Discord, or an [issue](https://github.com/acarranzao1a-png/Dan-Overlay/issues) · **By 8DOUL**
