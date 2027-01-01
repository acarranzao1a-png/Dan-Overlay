# Chart type

The label the overlay shows next to the dan: `JACK`, `SPEED`, `STAMINA` (`STREAM` in 7K) or `TECH`. It is only for
the screen, no dan reads it.

## How it works

`pipeline.py` calls `classify(parsed)` with the chart it has just read, and puts the answer in the result as
`chart_type`.

1. **Long notes first.** Over 18 % of them the answer is `LN HYBRID`, and from 45 % `LN`. The rest of the steps are
   skipped.
2. **Measures** (`chart_patterns.py`). The notes become 25 numbers:

   | Group | What is measured |
   |---|---|
   | Chords | Share of rows with 1, 2, 3 or 4+ notes, how full they are, how much that changes |
   | Shared columns | How many columns a row has in common with the one before |
   | Return | How many rows go by until a column is hit again: 1, 2, 3, or more than the number of keys |
   | Repetition | Rows that come back (trills), rows on one hand, stairs |
   | Spacing | How often and how much the gap between rows changes, and whether it is a usual snap |
   | Density | How much of the chart is near its hardest point |

   Each row counts by the density around it to the fourth power, so the hard parts decide. Every number is a ratio:
   DT, HT, other rates and mirror give the same result.
3. **Model** (`chart_type.py`). A linear model with softmax gives how likely each type is. There is one for 4K and one
   for 7K, both in `config/chart_type_model.json`.
4. **Mixes.** If the second type has at least 45 % of the chance of the first, both are shown: `SPEED/TECH`.

Charts with fewer than 40 rows, or with other key modes, get no type. If anything fails the label is left out and the
dan goes on as usual. It only needs NumPy and takes about 3 ms a map.

## How it was trained

Multinomial logistic regression, classes balanced, each measure standardized and cut at 3 deviations.

- **4K:** 2484 charts, from Leo_Black's VSRG-DanEstimation-Benchmark (1310) and practice packs (1174).
- **7K:** 483 charts, from packs of a single type (423) and Jinjin's dan course (60). The packs of 7K speed are *delay*
  packs, and most of their charts are full of chords: with fewer than 55 % of single notes they count as stream, as in
  the course. Counted as speed, they taught that any fast chordstream is speed.

Every chart is tested with a model that never saw its song, at any rate (5 folds, 4 rounds):

| Charts | Right | Jack | Speed | Stamina / Stream | Tech |
|---|---|---|---|---|---|
| 4K, benchmark | **96.5 %** | 99 % | 97 % | 96 % | 94 % |
| 4K, practice packs | **92.9 %** | 99 % | 82 % | 95 % | 90 % |
| 7K, packs | **94.8 %** | 96 % | 96 % | 93 % | - |
| 7K, dan course | **80.0 %** | 80 % | 87 % | 80 % | 73 % |

On 39 charts of the osu!mania 7K World Cup (2024 to 2026), whose mappers say the type, 37 are right: chordjack 7 of 7,
chordstream 16 of 16, speed 10 of 10 and tech 4 of 6. They did not teach the model, but the 55 % was chosen looking at
them and at the course.

Most mistakes are between speed and tech, and in 7K charts from 0th to 3rd dan. Only 15 of the 7K charts are
tech, so that figure is the least certain.

To train it again (scikit-learn is needed only for this):

```
python tools/chart_type/collect.py      # only if the measures or the labels change
python tools/chart_type/train.py        # writes the model and prints the table
```
