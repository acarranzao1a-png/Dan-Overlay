<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-light.png">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png">
    <img alt="DanOverlay" src="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png" width="380">
  </picture>
</p>

# DanOverlay 4.0.6

A small patch, mostly for osu!lazer. The dan of the maps stays as it was, and so do your settings.

## New

- **Accuracy, in Course.** Choose between the accuracy of your game and the one of osu!stable. It is in the settings of the window and in the control panel, for OBS and tosu too

## Fixed

- **Clears in osu!lazer.** A play over 96% in osu!stable is a clear again. In 4.0.5 it could say *PASS* or *NO CLEAR*
- **Clears on LN maps.** They ask for 97% in ScoreV2, as the LN dan courses do. It was 96%. If you do not get it, the results screen of Course and Pulse says what it asks for
- **Performance while you play.** It is right on maps with a long intro
- **Start of a map.** The overlay follows the play from the beginning again. In 4.0.5 it could wait for the first note, and write an error report
- **Progress on the graph of Course.** The line slides instead of moving in ticks, in long marathons too
- **Pauses on the graph of Course.** On a dan with red in its colours they are ice blue, so they can be seen

---

# Causes and solutions

<details>
<summary><b>1. osu!lazer: a clear that did not count</b></summary>

**Problem.** Since 4.0.5, a play that is 96.60% in osu!stable could end in *PASS* in osu!lazer, or in *NO CLEAR* in a marathon. The same happened in osu!stable with ScoreV2.

**Cause.** 4.0.5 began to show the accuracy of the game. osu!lazer counts a rainbow 300 as 305, so all plain 300s are 98.36% there and 100% in osu!stable. The word (CLEAR, OVER CLEAR...) was decided with the number on screen, but the dans are measured with osu!stable's.

**Solution.** The word goes by osu!stable's accuracy, in every skin, whatever number is shown. If the number on screen would say another thing (95.74% and *CLEAR*), Course and Pulse also write the one it goes by: *STABLE 96.60%*.

**Code.** `src/01_overlay_ui/web/result/dan-levels.js`, `src/01_overlay_ui/web/result/result-splash.js`, `src/01_overlay_ui/web/ui-14/skin.js`

```diff
- TIERS.find((t) => r.acc >= t[0])
+ TIERS[4 - L.tierAt(L.goesBy({ v1: worth(r), v2: r.v2 }))]
```

**Checked.** With simulated osu!lazer plays, on single maps and in a marathon of four stages, in both sizes of Course. The dan you play at did not change: it already went by osu!stable's accuracy.

</details>

<details>
<summary><b>2. LN maps: the clear was too easy</b></summary>

**Problem.** On a 4K LN map, DanOverlay said *CLEAR* from 96%.

**Cause.** It used the same mark for every map. The 4K LN Dan Courses v2 ask for 97%, and with ScoreV2, where a plain 300 is worth a little less than a rainbow one.

**Solution.** On the maps shown as LN, everything goes one step up and by ScoreV2: *CLEAR* from 97%, *OVER CLEAR* from 98% and *HARD CLEAR* from 99%. In osu!stable without ScoreV2 it is worked out from your judgements, and Course and Pulse write it when it explains the word: *SCOREV2 97.27%*. Without the clear, their results screen also says what is asked: *SCOREV2 95.68% · CLEAR AT 97%*.

**Code.** `src/01_overlay_ui/web/result/dan-levels.js`, `src/02_runtime_bridge/tosu_source.py`

**Checked.** With simulated plays on a map of those courses: 96.55% in ScoreV2 is not a clear and 97.27% is.

</details>

<details>
<summary><b>3. The accuracy of osu!stable, while you play in osu!lazer</b></summary>

**Problem.** Before 4.0.5 DanOverlay always showed osu!stable's accuracy. Some players used it to know it while playing in osu!lazer, and it was gone.

**Cause.** It did not match the number of the game, so 4.0.5 changed one for the other instead of letting you choose.

**Solution.** *Accuracy* in Course: *Same as the game*, as in 4.0.5, or *Stable (ScoreV1)*, as before. It changes the number during a play, in the stages of a marathon and on the results screen. In osu!stable without ScoreV2 both are the same.

**Code.** `src/01_overlay_ui/web/look-options.js`, `src/01_overlay_ui/web/overlay.js`, `src/01_overlay_ui/web/ui-14/skin.js`

</details>

<details>
<summary><b>4. The performance on maps with a long intro</b></summary>

**Problem.** In Course, the live performance was too high on maps whose first note comes late.

**Cause.** The curve of how hard the map is starts counting at the first note, and it was read as if it started with the song. With an intro of 17 seconds, everything was 17 seconds out of place.

**Solution.** Both are lined up now.

**Code.** `src/01_overlay_ui/web/ui-14/skin.js`

**Checked.** On a map with 17 seconds of intro, 99.4% at half of it said +1.6 dans and now says +0.8. With 2 seconds or less nothing changes.

</details>

<details>
<summary><b>5. Nothing until the first note</b></summary>

**Problem.** Since 4.0.5, the overlay could stay as in the menu from the start of a map to its first note, and leave an error report: *unsupported operand type(s) for -: 'NoneType' and 'float'*.

**Cause.** Before the first note the game already says 100%, but there are no judgements yet. DanOverlay tried to compare that number with an accuracy that did not exist, and the whole message of the game was lost, with the time of the song in it.

**Solution.** It waits for the first judgement to compare them. The rest of the message is used from the beginning.

**Code.** `src/02_runtime_bridge/tosu_source.py`

```diff
- if told > 0 and hits:
+ if told > 0 and hits and any(hits.values()):
```

**Checked.** With the message that failed, as osu!stable and osu!lazer send it. There is a test for it now.

</details>

<details>
<summary><b>6. Course: the progress line moved in ticks</b></summary>

**Problem.** In long maps, the line over the graph moved about once a second. In short ones it was better, but not smooth.

**Cause.** It was drawn on whole pixels. In a marathon it only moves a pixel or two a second, so that was all you could see. A thin line also looks dimmer between two pixels, so just moving it by fractions made it blink at every pixel.

**Solution.** It moves by fractions of a pixel now, with soft sides, so its light hardly changes on the way. The dot goes over the corners of the curve in one movement. Only the part around the line is drawn again.

**Code.** `src/01_overlay_ui/web/ui-14/skin.js`

**Checked.** On a single map and a marathon, in both sizes and with pauses. It leaves no trace behind, and the CPU and memory use are the same.

</details>

---

# Known limits

<details>
<summary><b>What this version does not do yet</b></summary>

- **Estimated performance:** it is an estimate. One play alone can be almost a dan away, because of its patterns and the day. A single map usually says more than a marathon, where you do not choose the patterns. There were few plays over Gamma to measure with.
- **osu!lazer:** an old score opened from song select, with the new results screen, needs a version of tosu newer than 4.27.0.
- **LN maps:** they have no live performance. It was measured with regular 4K plays, and on LN it would be a made-up number.
- **7K:** the clear is 96% on every map, LN ones too.
- **Marathons:** if DanOverlay is opened in the middle of one, the stages that were already over say *NOT TRACKED*. The Shoegazer, Malody and Joker dans are not recognised as marathons yet.
- **Etterna:** on charts full of long notes the live dan is less exact, because Etterna does not judge how you release them.
- **Very short maps:** one with only a few notes can still show *1st Dan*.
- **osu!lazer's Inverse mod** is not taken into account.

</details>

[Every change in the code](https://github.com/acarranzao1a-png/Dan-Overlay/compare/4.0.5...4.0.6) · Questions or problems: `agent_ale` on Discord, or an [issue](https://github.com/acarranzao1a-png/Dan-Overlay/issues) · **By 8DOUL**
