"""chart_patterns.py -- What the notes of a chart look like, as a short list of numbers.

They describe shapes, not speed: how large the chords are, how many rows go by until a
column is hit again, how even the spacing is.  So they are the same for a chart, for its
mirror and at any rate (DT, HT, 1.1x), and they mean the same in 4K and in 7K.

A row is all the notes hit at the same time.  Each row counts as much as the chart is dense
around it: what a chart is gets decided where it is hard, not in its calm parts.
"""
from __future__ import annotations

import numpy as np

MIN_ROWS = 40            # fewer say nothing about a chart
AROUND = 24              # rows on each side that make the surroundings of one
DENSITY_POWER = 4        # how much more the dense parts count
SNAPS = np.log2([1, 2, 3, 4, 3 / 2, 4 / 3])      # the usual changes of spacing, up or down

NAMES = (
    # the size of the chords
    "single", "jump", "hand", "quad", "fill", "fill_change",
    # between a row and the next one: the columns they share
    "shared", "shared_all", "chord_no_share",
    # rows until the same column is hit again: a jack, a trill, a stream
    "return_1", "return_2", "return_3", "return_far", "long_jack",
    # rows that repeat: trills, and the balance of the hands
    "trill", "chord_trill", "one_hand", "stairs",
    # the spacing
    "uneven", "uneven_size", "off_snap", "gap_spread", "gap_kinds",
    # how the density goes
    "steady", "burst",
)


def rows_of(times, columns, keys: int):
    """The notes by rows: (time of each row, a table of rows x columns)."""
    times = np.asarray(times, dtype=np.float64)
    columns = np.asarray(columns, dtype=np.int64)
    at, row = np.unique(times, return_inverse=True)
    grid = np.zeros((len(at), keys), dtype=bool)
    grid[row, columns] = True
    return at, grid


def _around(values, reach: int):
    """The mean of the values around each one."""
    total = np.concatenate(([0.0], np.cumsum(values)))
    i = np.arange(len(values))
    lo, hi = np.maximum(0, i - reach), np.minimum(len(values), i + reach + 1)
    return (total[hi] - total[lo]) / (hi - lo)


def _density(at, size):
    """Notes per second around each row, against the densest place of the chart."""
    i = np.arange(len(at))
    lo, hi = np.maximum(0, i - AROUND), np.minimum(len(at) - 1, i + AROUND)
    notes = np.concatenate(([0.0], np.cumsum(size)))
    span = np.maximum(at[hi] - at[lo], 1.0)
    density = (notes[hi] - notes[lo]) / span
    return density / density.max()


def pattern_features(times, columns, keys: int):
    """The numbers of NAMES for a chart, or None if it is too short to say."""
    if len(times) == 0:
        return None
    at, grid = rows_of(times, columns, keys)
    if len(at) < MIN_ROWS:
        return None

    size = grid.sum(axis=1).astype(np.float64)
    density = _density(at, size)
    weight = density ** DENSITY_POWER
    row_w = weight / weight.sum()

    def share(mask, w):
        total = w.sum()
        return float((w * mask).sum() / total) if total > 0 else 0.0

    # ── chords
    fill = size / keys
    out = {
        "single": share(size == 1, row_w),
        "jump": share(size == 2, row_w),
        "hand": share(size == 3, row_w),
        "quad": share(size >= 4, row_w),
        "fill": share(fill, row_w),
        "fill_change": share(np.abs(np.diff(fill, prepend=fill[0])), row_w),
    }

    # ── a row and the next one.  A pause is not a pattern: it counts for nothing
    gap = np.diff(at)
    pace = np.exp(_around(np.log(gap), 6))
    link_w = row_w[1:] * (gap < 4 * pace)
    shared = (grid[1:] & grid[:-1]).sum(axis=1)
    smaller = np.minimum(size[1:], size[:-1])
    chords = smaller >= 2
    out["shared"] = share(shared / smaller, link_w)
    out["shared_all"] = share(shared == smaller, link_w)
    out["chord_no_share"] = share(chords & (shared == 0), link_w)

    # ── rows until each column comes back
    back, back_w, runs = [], [], 0.0
    for c in range(keys):
        hits = np.flatnonzero(grid[:, c])
        if len(hits) < 2:
            continue
        lag = np.diff(hits)
        w = row_w[hits[1:]]
        back.append(lag)
        back_w.append(w)
        runs += float((w[1:] * ((lag[1:] == 1) & (lag[:-1] == 1))).sum())       # three in a row, or more
    if not back:
        return None
    back, back_w = np.concatenate(back), np.concatenate(back_w)
    out["return_1"] = share(back == 1, back_w)
    out["return_2"] = share(back == 2, back_w)
    out["return_3"] = share(back == 3, back_w)
    out["return_far"] = share(back > keys, back_w)
    out["long_jack"] = runs / float(back_w.sum())

    # ── rows that come back, and hands
    same = (grid[2:] == grid[:-2]).all(axis=1) & (shared[1:] == 0)
    pair_w = link_w[1:] * (link_w[:-1] > 0)
    out["trill"] = share(same, pair_w)
    out["chord_trill"] = share(same & (smaller[1:] >= 2), pair_w)
    half = keys // 2
    left, right = grid[:, :half].any(axis=1), grid[:, keys - half:].any(axis=1)
    only_left, only_right = left & ~right, right & ~left
    out["one_hand"] = share((only_left[1:] & only_left[:-1]) | (only_right[1:] & only_right[:-1]), link_w)
    place = (grid * np.arange(keys)).sum(axis=1) / size
    step = np.diff(place)
    out["stairs"] = share((np.sign(step[1:]) == np.sign(step[:-1])) & (np.abs(step[1:]) <= 1.5) & (step[1:] != 0), pair_w)

    # ── the spacing: how it changes from a gap to the next, and against the pace around it
    change = np.abs(np.log2(gap[1:] / gap[:-1]))
    changes = change > 0.15
    out["uneven"] = share(changes, pair_w)
    out["uneven_size"] = share(np.minimum(change, 2.0), pair_w)
    out["off_snap"] = share(np.abs(change[:, None] - SNAPS).min(axis=1) > 0.12, pair_w)
    against = np.log2(gap / pace)
    out["gap_spread"] = share(np.minimum(np.abs(against), 2.0), link_w)
    kinds = np.bincount(np.clip(np.round(against * 3) + 6, 0, 12).astype(np.int64), weights=link_w, minlength=13)
    kinds = kinds[kinds > 0] / kinds.sum()
    out["gap_kinds"] = float(-(kinds * np.log2(kinds)).sum())

    # ── the density: a long effort, or bursts
    seconds = np.concatenate((gap, [0.0]))
    out["steady"] = float((seconds * (density > 0.6)).sum() / max(seconds.sum(), 1.0))
    out["burst"] = float(1.0 - _around(density, 4 * AROUND)[int(density.argmax())])
    return np.array([out[name] for name in NAMES], dtype=np.float64)
