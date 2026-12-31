"""train.py -- From measures.csv to config/chart_type_model.json, with how often it is right.

    python tools/chart_type/train.py

Needs scikit-learn (the program does not).  Two linear models, 4K and 7K.  Each chart is examined
by a model that never saw its song.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression

from charts import ROOT

from chart_patterns import NAMES
from chart_type import LIMIT, SECOND_FROM, chances

STRENGTH = 0.5           # of the regression (C)
FOLDS, ROUNDS = 5, 4


def fit(x, y) -> dict:
    mean, scale = x.mean(axis=0), x.std(axis=0) + 1e-9
    z = np.clip((x - mean) / scale, -LIMIT, LIMIT)
    model = LogisticRegression(C=STRENGTH, max_iter=5000, class_weight="balanced").fit(z, y)
    return {"types": list(model.classes_), "mean": mean, "scale": scale, "weights": model.coef_, "bias": model.intercept_}


def ask(model, x):
    return np.array([chances(v, model) for v in x])


def unseen(x, y, song):
    """The chances of each chart from models that never saw its song."""
    total = 0
    for round_ in range(ROUNDS):
        fold = np.random.RandomState(round_).randint(0, FOLDS, song.max() + 1)[song]
        part = np.zeros((len(y), len(set(y))))
        for k in range(FOLDS):
            part[fold == k] = ask(fit(x[fold != k], y[fold != k]), x[fold == k])
        total = total + part
    return total / ROUNDS


def report(title, p, y, types) -> None:
    said, order = np.array(types)[p.argmax(axis=1)], np.sort(p, axis=1)
    mixed = order[:, -2] >= SECOND_FROM * order[:, -1]
    each = "  ".join(f"{t} {np.mean(said[y == t] == t):.0%}" for t in types if (y == t).any())
    print(f"  {title:34}{len(y):5} charts  right {np.mean(said == y):.1%}   {each}   mixes {mixed.mean():.0%}")


def main() -> None:
    with Path(__file__).with_name("measures.csv").open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    models = {}
    for keys in (4, 7):
        part = [r for r in rows if int(r["keys"]) == keys]
        x = np.array([[float(r[n]) for n in NAMES] for r in part])
        y, source, song = (np.array([r[k] for r in part]) for k in ("type", "source", "song"))
        song = song.astype(int)
        models[keys] = model = fit(x, y)
        print(f"{keys}K")
        p = unseen(x, y, song)
        report("songs it never saw", p, y, model["types"])
        for name in dict.fromkeys(source):
            here = source == name
            report(f"  of them, {name}", p[here], y[here], model["types"])
            alone = ~here & ~np.isin(song, song[here])
            if set(y[alone]) == set(y):
                report(f"  {name}, without teaching it any", ask(fit(x[alone], y[alone]), x[here]), y[here], model["types"])
    out = ROOT / "config/chart_type_model.json"
    data = {"measures": list(NAMES), "models": {
        str(k): {"types": m["types"], **{n: np.round(m[n], 5).tolist() for n in ("mean", "scale", "weights", "bias")}} for k, m in models.items()}}
    out.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
