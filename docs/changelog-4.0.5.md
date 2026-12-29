<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-light.png">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png">
    <img alt="DanOverlay" src="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/danoverlay-wordmark-dark.png" width="380">
  </picture>
</p>

# DanOverlay 4.0.5

New dan icons, a fairer performance estimate, and the same accuracy as your game. The dan of every 4K and 7K map stays as it was, and so do your settings.

## New

- **Dan icons.** Alpha to Iota are drawn again from the originals, clean and sharp. In 7K each dan has its own color, and the LN ones are in 3D
- **Red Zeta.** Zeta maps by [GB]Thaumiel show their own red Zeta
- **Live performance in Course.** The dan of the map, your accuracy and your performance are now apart, with the difference between them (▲ 1.3 DAN)

## Fixed

- **Accuracy.** In osu!lazer, and in osu!stable with ScoreV2, it is the same as in your game
- **Performance while you play.** It does not run ahead any more when a map begins easy
- **LN dans.** Their icons are not squeezed, and Josh type shit says which dan it is
- **DP.** The one of the map before does not come back any more

## Improved

- **Estimated performance.** 97 to 99% were worth a little too much. They are now measured with the plays of 3,144 players
- **Size.** The program is 1 MB smaller, without code and pictures that nothing used

---

# Causes and solutions

<details>
<summary><b>1. The performance ran ahead at the start of a map</b></summary>

**Problem.** In Course, the live performance could say one or two dans more than the results screen of the same play.

**Cause.** Most maps begin easy. The live number took the accuracy so far as if the whole map were like that. In 123 real plays the first quarter was played at 98.2% and the last one at 94.6%.

**Solution.** The notes that are still to come count too. DanOverlay already knows how hard each part of the map is, so it works out how much of your accuracy the rest is expected to cost. What you have lost stays lost, and the number ends exactly where the results screen does.

**Code.** `src/01_overlay_ui/web/result/dan-levels.js`

```diff
- const a = notes === undefined ? acc : (notes * acc + FEW * CLEAR_ACC) / (notes + FEW);
- return level(dp + accWorth(a));
+ const all = Math.max(way.total, notes), seen = way.share(notes / all) * all, lost = notes * (100 - acc);
+ const pace = (lost + FEW_ON_ROAD * (100 - CLEAR_ACC)) / (seen + FEW_ON_ROAD);
+ return level(dp + accWorth(100 - (lost + (all - seen) * pace) / all));
```

`way.share` says which part of the cost of the whole map lies in its first notes: the strain to the 6th power, and a little more towards the end of the map.

**Checked.** With 123 plays of Etterna, note by note, against what each one said at its end. With a fifth of the map played:

| | 4.0.4 | 4.0.5 |
| :--- | :---: | :---: |
| Over its own end, usually | +0.8 dans | **+0.1** |
| Plays more than one dan over | 42% | **15%** |

This is for *Live Performance: Whole map*. *Played part* works as before. Most of those plays are of one person.

</details>

<details>
<summary><b>2. 97 to 99% were worth too much</b></summary>

**Problem.** The estimated performance, on the results and during a play, was a little high for good accuracies.

**Cause.** 96% is worth the dan of the map. Over it there were very few plays to measure with, so that part was an estimate.

**Solution.** It was measured with public plays of osu!mania: 30,512 of them, of 3,144 players whose level is known by their other maps of the same day. No names were kept. It is a fixed table: nothing was trained with them.

| Accuracy | 4.0.4 | 4.0.5 |
| :---: | :---: | :---: |
| 97% | +0.50 dans | **+0.25** |
| 98% | +1.10 | **+0.85** |
| 99% | +1.75 | **+1.55** |
| 100% | +2.50 | +2.50 |

**Code.** `src/01_overlay_ui/web/result/dan-levels.js`

```diff
- const OVER = [0, 0.5, 1.1, 1.75, 2.5];
+ const OVER = [0, 0.25, 0.85, 1.55, 2.5];        // at 96, 97, 98, 99 and 100 %
```

**Checked.** Adjusted with half of the players and tried on the other half, several times: the values stay within 0.1, and they are closer for players that were not used than the ones before. Under 96% nothing changes.

</details>

<details>
<summary><b>3. The accuracy was not the one of the game</b></summary>

**Problem.** osu!lazer said 98.45% and DanOverlay 98.90% for the same play.

**Cause.** DanOverlay always counted as ScoreV1, where a rainbow 300 is worth 300. In osu!lazer, and in osu!stable with ScoreV2, it is worth 305, so every other judgement takes away a little more.

**Solution.** The formula is the one that gives the percentage the game itself says. osu!lazer cuts the decimals it does not show, and DanOverlay does it too. The dan you are playing at still comes from ScoreV1, so the same play is worth the same in both games.

**Code.** `src/02_runtime_bridge/tosu_source.py`

```diff
- return 100.0 * (300 * hits["geki"] + ...) / (300 * total)
+ return 100.0 * (best * hits["geki"] + ...) / (best * total)
```

```python
# which of the two formulas the game is using
off = {best: abs(_accuracy_of(hits, best) - told) for best in (300, 305)}
near, far = sorted(off, key=off.get)
if off[near] <= 0.015 and off[far] > 0.04:
    state["best"] = near
```

**Checked.** Ten tests with both games, and simulated plays of osu!lazer in single maps and marathons. Not tried in the real osu!lazer.

</details>

<details>
<summary><b>4. The performance looked like the dan of the map</b></summary>

**Problem.** In Course, people who watched a stream took the big icon for the dan of the map. It was the one of the player's performance.

**Cause.** The live view had one icon and one name, and nothing said which of the two it was. With the top of the overlay covered, there was no way to know.

**Solution.** Three places, always in the same order: the map with its dan, your accuracy, and *PERFORMANCE* with its dan and how far it is from the map's (`▲ 1.3 DAN`, `▼ 0.4 DAN` or `SAME DAN`). In marathons it does the same with each stage and with the whole course.

**Code.** `src/01_overlay_ui/web/ui-14/index.html`, `skin.css`, `skin.js`

**Checked.** Single maps and marathons, in the compact and the wide view, and in Celestial and LN, which have no performance.

</details>

<details>
<summary><b>5. New dan icons</b></summary>

<p align="center">
  <img alt="The dan icons of DanOverlay 4.0.5" src="https://raw.githubusercontent.com/acarranzao1a-png/Dan-Overlay/main/docs/assets/dan-icons.webp" width="700">
</p>

**Problem.** Some Greek letters did not look like the original ones, and others were so broken by the glitch effect that they were hard to read.

**Solution.** Alpha to Iota are drawn again from the icons of the maps they come from, by DDMythical, [GB]Thaumiel, CloverWisp and the Zeta Map Pack: the same shapes, outlines, colors and shadows, at a larger size. Kappa is the one it was. On a Zeta map by [GB]Thaumiel, the letter and the name are red.

In 7K each dan has a color of its own, the same in the icon and in the name. The LN kanji have the relief of the ones in their maps.

**Code.** `tools/skins/make_greek_emblems.py`, `make_7k_emblems.py`, `make_ln_emblems.py`, `src/01_overlay_ui/web/overlay.js`

```js
const _redZeta = () => /^\s*\[GB\]Thaumiel\s*$/i.test(_lastMapPayload?.mapper || "");
```

**Checked.** All of them in the 15 skins, and the red Zeta with two real Zeta maps, one of theirs and one that is not.

</details>

<details>
<summary><b>6. LN dans: squeezed icons, and no name in Josh type shit</b></summary>

**Problem.** Yoake, Yuugure and Yokaze were smaller than the others. In Josh type shit (skin 9) every LN dan said *LN COURSE*.

**Cause.** The place of the icon was always a square, and those names have two or three characters. Skin 9 wrote the name of the mode where the dan goes.

**Solution.** Each icon has the width it needs, and the text stays in the center. Skin 9 says the dan.

**Code.** `src/01_overlay_ui/web/calc/calc.js`

```js
const WIDE = { "ln-11": 2.827, "ln-12": 2.819, "ln-16": 1.958 };
```

</details>

<details>
<summary><b>7. The DP of the map before came back</b></summary>

**Problem.** In Pulse and Course, the DP could go back to the one of the map before when the calculation ended.

**Cause.** While a dan is worked out, the numbers spin. The page knew that the real number had arrived by comparing texts. If the number that was passing by was the same, it did not notice, and at the end it put the old one back.

**Solution.** It looks at whether the text was written again, not at what it says.

**Code.** `src/01_overlay_ui/web/calc/calc.js`

```diff
- if (q.el.textContent === q.wrote) q.el.textContent = q.text;
+ const ours = (q) => q.el.firstChild === q.wrote;
+ if (ours(q)) q.el.textContent = q.text;
```

</details>

# Known limits

<details>
<summary><b>What this version does not do yet</b></summary>

- **Estimated performance:** it is an estimate. One play alone can be almost a dan away, because of its patterns and the day. A single map usually says more than a marathon, where you do not choose the patterns. There were few plays over Gamma to measure with.
- **osu!lazer:** an old score opened from song select, with the new results screen, needs a version of tosu newer than 4.27.0.
- **Marathons:** if DanOverlay is opened in the middle of one, the stages that were already over say *NOT TRACKED*. The Shoegazer, Malody and Joker dans are not recognised as marathons yet.
- **Etterna:** on charts full of long notes the live dan is less exact, because Etterna does not judge how you release them.
- **Very short maps:** one with only a few notes can still show *1st Dan*.
- **osu!lazer's Inverse mod** is not taken into account.

</details>

[Every change in the code](https://github.com/acarranzao1a-png/Dan-Overlay/compare/4.0.4...4.0.5) · Questions or problems: `agent_ale` on Discord, or an [issue](https://github.com/acarranzao1a-png/Dan-Overlay/issues) · **By 8DOUL**
