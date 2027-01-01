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
   how much the fingers of one hand hold each other back, chords, reading, and fatigue with its recovery. Three or
   four notes that go the same way in one hand are a roll, one gesture, and cost less than loose notes. The centre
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

Only NumPy is needed. A map takes about 240 ms on a laptop, Sunny SR included, which is worked out at the same time.
The stars on the screen are osu!'s. That Sunny is the one DanOverlay uses in 4K, so its numbers are not those of the
original, and it is only shown when the game gives no stars, as in Etterna.

**Scale.** Inside the engine a whole number is the middle of a dan (`dan`). On the screen it is the start (`dp_7k`):
Gamma goes from 11.00 to 11.99, and from 15.00 it says Beyond Stellium.

**The new course.** Jinjin is making the course again: Aphelion goes between Zenith and Stellium, Aeternium over Stellium,
and most of the others move. The setting *7K dan scale* shows the same result in it. Its limits are in
`config/isor_7k_scales.json`, taken from the two pictures of old and new dans in
[his maps](https://osu.ppy.sh/beatmapsets/2602703), so they are approximate, and the course is not finished.

## How it was trained

6165 charts of 2835 songs. No chart was made or rated for this engine: all of them were public already.

| Charts | Where they come from | What they teach |
|---|---|---|
| 60 | [Jinjin's 7K Regular Dan course](https://osu.ppy.sh/community/forums/topics/981680), as single charts (sets [1877617](https://osu.ppy.sh/beatmapsets/1877617), [1877625](https://osu.ppy.sh/beatmapsets/1877625), [1877636](https://osu.ppy.sh/beatmapsets/1877636) and [1877727](https://osu.ppy.sh/beatmapsets/1877727)) | The scale: which dan is which |
| 163 | [Merlodian's 7K packs](https://osu.ppy.sh/community/forums/topics/2271865). The dan of each one is the one written in the pack, nearly all jack | The scale in jacks |
| 5660 | BMS charts converted to osu! by [5ynt3ck](https://osu.ppy.sh/community/forums/topics/1628820), with their level in eight difficulty tables: Normal, Normal2, Starlight, Insane, Insane2, Satellite, Stella and Overjoy | Only the order: which of two charts of a table is harder |
| 282 | Merlodian's chordstream and delay packs | No dan and no level, so they do not teach difficulty |

**A BMS level is not a dan.** The CSVs give those charts an approximate one, converted with Merlodian's guide, and it can
be off by about one dan. The model was trained with the order of the table, not with that number.

The charts and songs are not in this repository, only their names and results. They belong to their authors.

The simulation starts from the values of the 4K engine, which were fitted with real scores
([where they come from](../08_isor_engine/README.md)), and was fitted again with 4K and 7K
charts together. No 7K scores were used.

## How accurate it is

The first table is with songs or dans the model had not seen. This is the one that says how it does on a new map.

| Unseen | ISOR 7K | Sunny SR |
|---|---|---|
| Dan course, leaving out the whole dan: exact | **43 / 60** | 34 / 60 |
| Same, mean error in dans | **0.39** | 0.63 |
| 1010 BMS charts that never trained it: order (Spearman) | **0.927** | 0.859 |
| Jack packs (154): mean error in dans | **0.68** | 0.69 |
| Jack packs: order (Spearman) | 0.965 | **0.977** |

With the final model, which has seen the course, **52 of the 60** charts show their exact dan and the mean error is 0.28.

The first version, in DanOverlay 4.5, had 35 of 60 unseen. The second one (4.5.1) changes how rolls are read and nothing else
in the simulation.

The results of every chart are in `isor_7k_unseen_oof.csv` (unseen) and `isor_7k_fullfit_seen.csv` (final model).

## Where it fails

- **Dense jacks read too high.** Large chords and very short flams can go 3 dans over: TECHNOPHOBIA, a 7th, gets 10.64.
  The confidence does not warn about it (0.83).
- **Very fast rolls read a bit high.** With less than 45 ms between notes, nearly chords, they are still 0.65 dans over in the
  BMS tables (1.0 before). The charts with the most rolls are 0.35 over the others of their level (0.76 before), and 0.2
  over in the dan course (0.57 before).
- **The new course** is only a guide for now: of the ten charts Jinjin has published, five say their dan in it, and the
  others the one next to it.
- **Charts from outside the course.** On 8 regular charts collected by [proj7k](https://github.com/ka1z07/proj7k) none was exact, 3 were within one dan and
  the mean was 1.8 dans too high.
- **From 0th to 10th** the scale has only been checked with the course and the jack packs.
- **Speed.** On 77 speed charts from Gamma up, rated by one person, Sunny SR orders them a little better (0.91 against 0.88).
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
| `config/isor_7k_scales.json` | The limits of each dan, in the course and in the new one |

`DANOVERLAY_ISOR_7K=0` sends every 7K chart to Legacy, and `ISOR_7K_MODEL_PATH` loads another model.

## Credits

**The charts and their levels**

- **Jinjin**, and the mappers of the 7K Regular Dan course: the scale this engine follows.
- **Merlodian**: the 7K packs, and the guide from BMS levels to dans.
- **5ynt3ck**: the BMS charts converted to osu!.
- The BMS community that keeps the eight tables, and the author of every chart and song.

**Ideas, from the public documentation of two projects**

- [SPMRating](https://github.com/Ist1na07/SPMRating): weights that cannot be negative, and learning from the BMS tables.
- [proj7k](https://github.com/ka1z07/proj7k): choosing the easier thumb. Its collection of charts was used only to test.

**Sunny SR**, by [sunnyxxy](https://github.com/sunnyxxy/Star-Rating-Rebirth), is what the results are compared with.

None of them took part in making ISOR 7K, and its mistakes are not theirs. If something of yours is here and you want it
credited in another way or taken out, write to `agent_ale` on Discord or open an
[issue](https://github.com/acarranzao1a-png/Dan-Overlay/issues).
