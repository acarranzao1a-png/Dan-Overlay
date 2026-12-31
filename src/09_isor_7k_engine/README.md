<p align="center">
  <a href="../../README.md">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="../../docs/assets/danoverlay-wordmark-light.png">
      <source media="(prefers-color-scheme: light)" srcset="../../docs/assets/danoverlay-wordmark-dark.png">
      <img alt="DanOverlay" src="../../docs/assets/danoverlay-wordmark-dark.png" width="220">
    </picture>
  </a>
</p>

<h1 align="center">ISOR 7K</h1>

<p align="center">Estimates the 7K Regular Dan of an osu!mania chart, from 0th to Stellium.</p>

<p align="center"><img src="../../docs/assets/hairline.png" width="100%" height="3" alt=""></p>

With ISOR chosen in the settings, `pipeline.py` sends 4K charts to [ISOR Rewrite](../08_isor_engine/README.md) and 7K
charts to this engine. The two share the idea and nothing else: neither changes the numbers of the other.

| 7K chart | Engine |
|---|---|
| Up to 18 % long notes | ISOR 7K |
| More than 18 % long notes | Legacy 7K (Sunny SR against the course's medians, `config/sr_means_7k.json`) |
| ISOR 7K fails, or its model is missing | Legacy 7K |

## How it works

1. **Reading.** The notes are read at 1.0x and then moved to the rate being played, so DT, HT and any osu!lazer rate go
   through the same path.
2. **Hands.** A simulation of the seven fingers follows the chart in continuous time: how fast each finger can repeat,
   how much the fingers of one hand hold each other back, chords, reading, and fatigue with its recovery. The centre
   column is tried with the left thumb and with the right one, and the easier counts. That also makes a chart and its
   mirror equal.
3. **Channels.** The simulation gives 12 numbers. Eight are the skill needed to keep up overall, at the peak, in jacks
   (burst and sustained), tech, speed, streams and short bursts. Four are plain rates of notes, columns and jacks.
4. **Dan.** A small network turns them into a dan. Its weights cannot be negative, so a harder channel never lowers the
   result: a higher rate, one more note or a shorter break cannot make a chart easier.
5. **Marathons.** Charts of 6 minutes or more with at least 4 songs are split at the breaks (5 s, or 3 s if that finds
   fewer than 4). Each song gets its dan, and they are joined with the hardest ones counting more.

It also gives a dan for each skill (`skillsets_7k`), the strain graph, and a confidence that drops when the chart is far
from the ones it was trained with. The label with the type of chart comes from [`10_chart_type`](../10_chart_type/README.md).

Only NumPy is needed. A map takes about 240 ms on a laptop, Sunny SR included, which is worked out at the same time and
only for the screen.

**Scale.** Inside the engine a whole number is the middle of a dan (`dan`). On the screen it is the start (`dp_7k`):
Gamma goes from 11.00 to 11.99, and from 15.00 it says Beyond Stellium.

## How it was trained

6165 charts of 2835 songs:

| Charts | What they teach |
|---|---|
| 60 of Jinjin's 7K Regular Dan course | The scale: which dan is which |
| 163 from packs whose author wrote the dan, nearly all jack | The scale in jacks |
| The rest, from 8 BMS difficulty tables | Only the order: which of two charts is harder |

The simulation starts from the values of the 4K engine, which were fitted with real scores, and was fitted again with 4K
and 7K charts together. There were no 7K scores to use.

## How accurate it is

The first table is with songs or dans the model had not seen. This is the one that says how it does on a new map.

| Unseen | ISOR 7K | Sunny SR |
|---|---|---|
| Dan course, leaving out the whole dan: exact | **35 / 60** | 34 / 60 |
| Same, mean error in dans | **0.46** | 0.63 |
| 1010 BMS charts kept apart until the end: order (Spearman) | **0.925** | 0.859 |
| Jack packs (154): mean error in dans | 0.69 | 0.69 |
| Jack packs: order (Spearman) | 0.964 | **0.977** |

With the final model, which has seen the course, **51 of the 60** charts show their exact dan and the mean error is 0.30.

The results of every chart are in `isor_7k_unseen_oof.csv` (unseen) and `isor_7k_fullfit_seen.csv` (final model).

## Where it fails

- **Dense jacks read too high.** Large chords and very short flams can go 3 dans over: TECHNOPHOBIA, a 7th, gets 10.21.
  The confidence does not warn about it (0.85).
- **Charts from outside the course.** On 8 regular charts of another collection none was exact, 3 were within one dan and
  the mean was 1.9 dans too high.
- **From 0th to 10th** the scale has only been checked with the course and the jack packs.
- **Speed.** On 560 charts from Gamma up, rated by one person, Sunny SR orders the speed ones better (0.82 against 0.67).
- **Marathons** were only tried by joining the songs of the course. With breaks under 3 s they are read as one chart and
  come out 2 or 3 dans too high.
- **Etterna.** No real 7K chart of Etterna has been tried yet.

## Files

| File | |
|---|---|
| `isor_7k_engine.py` | What the program calls: `analyze_beatmap_isor_7k`, `warmup` |
| `isor_7k_core/chart_parser.py` | Reads the chart |
| `isor_7k_core/motor_physics.py` | The simulation of the hands and the 12 channels |
| `isor_7k_core/engine.py` | The network, the skills, marathons, confidence and strain graph |
| `config/isor_7k_model.json` | The trained model |

`DANOVERLAY_ISOR_7K=0` sends every 7K chart to Legacy, and `ISOR_7K_MODEL_PATH` loads another model.

## Credits

Dan scale: Jinjin's 7K Regular Dan course. Ideas taken from
[SPMRating](https://github.com/Ist1na07/SPMRating) (weights that cannot be negative, use of the BMS tables),
[proj7k](https://github.com/ka1z07/proj7k) (choosing the easier thumb, and the outside collection) and
[osumania_map_analyser](https://github.com/LeoBlackMT/osumania_map_analyser) (keeping the model small with few labels).
