"""engine_reference.py -- freeze the engine's live output and check it never moves.

Compatibility work (no window, Linux, tosu) must not change a single estimate.
This tool runs the unmodified pipeline over a list of charts, stores every
field it returns at full precision, and later compares two such snapshots.

It never imports anything it then modifies, never trains, never tunes: it is a
read-only observer of `pipeline.analyze_map`.

    # 1. snapshot (any OS)
    python tools/compat/engine_reference.py run \
        --list  path/to/data.csv            (needs a `name` column)
        --samples path/to/samples [--samples another/dir]
        --out   path/to/reference.json.gz

    # 2. compare two snapshots (exact by default)
    python tools/compat/engine_reference.py compare A.json.gz B.json.gz

No path is hardcoded: the repository root is found from this file's location,
everything else comes from the command line.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import contextlib
import csv
import gzip
import hashlib
import io
import json
import math
import os
import platform
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_SRC_DIRS = ("src", "src/01_overlay_ui", "src/02_runtime_bridge")


# ── helpers ──────────────────────────────────────────────────────────────────

def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _fingerprint() -> dict:
    """Hashes of everything that can change an estimate, so a snapshot says
    exactly which engine produced it."""
    groups = {"config": [], "engine_src": [], "binaries": []}
    for root, _dirs, files in os.walk(os.path.join(REPO, "config")):
        groups["config"] += [os.path.join(root, f) for f in files if f.endswith(".json")
                             and f != "settings.json"]
    for sub in ("src/03_engine_reference", "src/07_model", "src/08_isor_engine"):
        for root, _dirs, files in os.walk(os.path.join(REPO, sub)):
            groups["engine_src"] += [os.path.join(root, f) for f in files if f.endswith(".py")]
    # From the runtime bridge only what computes: the readers of tosu/Etterna and
    # the scheduling around them never change a number.
    for rel in ("src/pipeline.py", "src/02_runtime_bridge/parser.py",
                "src/02_runtime_bridge/validator.py", "src/02_runtime_bridge/primary_sr_bridge.py",
                "src/02_runtime_bridge/etterna/sm_parser.py"):
        groups["engine_src"].append(os.path.join(REPO, rel))
    for root, _dirs, files in os.walk(os.path.join(REPO, "tools", "bin")):
        groups["binaries"] += [os.path.join(root, f) for f in files]
    out = {}
    for group, paths in groups.items():
        out[group] = {os.path.relpath(p, REPO).replace("\\", "/"): _sha256(p)
                      for p in sorted(paths) if os.path.isfile(p)}
    return out


def _environment() -> dict:
    env = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
    }
    try:
        import numpy
        env["numpy"] = numpy.__version__
    except Exception as exc:  # noqa: BLE001
        env["numpy"] = "unavailable: %s" % exc
    return env


def _jsonable(value):
    """Convert numpy scalars/arrays and tuples so the snapshot is plain JSON.
    Floats keep full precision (json writes repr, which round-trips)."""
    try:
        import numpy as np
    except Exception:  # noqa: BLE001
        np = None
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if np is not None:
        if isinstance(value, np.ndarray):
            return [_jsonable(v) for v in value.tolist()]
        if isinstance(value, np.generic):
            return _jsonable(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return repr(value)  # 'nan' / 'inf' as text keeps the JSON strict
    return value


def _read_names(list_csv: str) -> list[str]:
    with open(list_csv, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    names = [(r.get("name") or "").strip() for r in rows]
    return [n for n in names if n]


def _index_samples(sample_dirs: list[str]) -> dict[str, list[str]]:
    index: dict[str, list[str]] = {}
    for base in sample_dirs:
        for root, _dirs, files in os.walk(base):
            for f in files:
                if f.lower().endswith(".osu"):
                    index.setdefault(f[:-4], []).append(os.path.join(root, f))
    return index


# ── worker ───────────────────────────────────────────────────────────────────

_ANALYZE = None


def _init_worker(display_mode: str = "both"):
    global _ANALYZE
    for p in _SRC_DIRS:
        full = os.path.join(REPO, p)
        if full not in sys.path:
            sys.path.insert(0, full)
    with contextlib.redirect_stdout(io.StringIO()):
        # Exactly what the app does at startup: a no-op on Windows, and on
        # Linux it only points the engine at the Linux builds of its binaries.
        import platform_compat
        platform_compat.apply()
        from pipeline import analyze_map  # noqa: WPS433 (import inside worker on purpose)
        # The "show MSD / QSR / both" preference is read from the user's
        # settings file; pin it so two machines' snapshots are comparable.
        import display_scores
        display_scores.display_mode = lambda: display_mode
    _ANALYZE = analyze_map


def _run_one(task):
    name, path, engines, mods = task
    out = {}
    for mod in mods:
        for eng in engines:
            key = eng if mod == "NM" else "%s@%s" % (eng, mod)
            sink = io.StringIO()
            try:
                with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                    res = _ANALYZE(path, mod=mod, engine=eng)
                out[key] = _jsonable(res)
            except Exception as exc:  # noqa: BLE001
                out[key] = {"__exception__": "%s: %s" % (type(exc).__name__, exc)}
    return name, out


# ── commands ─────────────────────────────────────────────────────────────────

def cmd_run(args) -> int:
    names = _read_names(args.list)
    if args.limit:
        names = names[: args.limit]
    index = _index_samples(args.samples)
    engines = [e.strip() for e in args.engines.split(",") if e.strip()]
    mods = [m.strip().upper() for m in args.mods.split(",") if m.strip()]

    tasks, missing, ambiguous = [], [], []
    rel_paths = {}
    for n in names:
        hits = index.get(n, [])
        if not hits:
            missing.append(n)
            continue
        if len(hits) > 1:
            ambiguous.append(n)
        path = sorted(hits)[0]
        for base in args.samples:
            try:
                rel = os.path.relpath(path, base)
            except ValueError:
                continue
            if not rel.startswith(".."):
                rel_paths[n] = rel.replace("\\", "/")
                break
        tasks.append((n, path, engines, mods))

    print("charts listed: %d | found: %d | missing: %d | ambiguous: %d"
          % (len(names), len(tasks), len(missing), len(ambiguous)), file=sys.stderr)

    workers = args.workers or max(1, (os.cpu_count() or 2) // 2)
    results: dict[str, dict] = {}
    t0 = time.time()
    with cf.ProcessPoolExecutor(max_workers=workers, initializer=_init_worker,
                                initargs=(args.display_mode,)) as pool:
        for i, (name, out) in enumerate(pool.map(_run_one, tasks, chunksize=1), 1):
            results[name] = {"file": rel_paths.get(name, ""), **out}
            if i % 50 == 0 or i == len(tasks):
                print("  %d/%d  (%.0fs)" % (i, len(tasks), time.time() - t0), file=sys.stderr)

    snapshot = {
        "meta": {
            "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "engines": engines,
            "display_mode": args.display_mode,
            "mods": mods,
            "list": os.path.basename(args.list),
            "environment": _environment(),
            "fingerprint": _fingerprint(),
            "missing": missing,
            "ambiguous": ambiguous,
            "seconds": round(time.time() - t0, 1),
        },
        "results": dict(sorted(results.items())),
    }
    opener = gzip.open if args.out.endswith(".gz") else open
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with opener(args.out, "wt", encoding="utf-8") as fh:
        json.dump(snapshot, fh, ensure_ascii=False, sort_keys=True)
    print("written: %s" % args.out, file=sys.stderr)
    return 0


def _load(path: str) -> dict:
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def _diff(a, b, where, tol, out, limit):
    if len(out) >= limit:
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append((where + "." + k, a.get(k, "<absent>"), b.get(k, "<absent>")))
            else:
                _diff(a[k], b[k], where + "." + k, tol, out, limit)
        return
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append((where + ".len", len(a), len(b)))
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _diff(x, y, "%s[%d]" % (where, i), tol, out, limit)
        return
    if isinstance(a, float) and isinstance(b, float) and tol > 0:
        if abs(a - b) <= tol:
            return
    if a != b or type(a) is not type(b):
        out.append((where, a, b))


def cmd_compare(args) -> int:
    a, b = _load(args.a), _load(args.b)
    ra, rb = a["results"], b["results"]
    only_a = sorted(set(ra) - set(rb))
    only_b = sorted(set(rb) - set(ra))
    common = sorted(set(ra) & set(rb))

    print("A: %s  (%s)" % (args.a, a["meta"]["environment"]))
    print("B: %s  (%s)" % (args.b, b["meta"]["environment"]))
    for group in ("config", "engine_src", "binaries"):
        fa = a["meta"]["fingerprint"].get(group, {})
        fb = b["meta"]["fingerprint"].get(group, {})
        changed = sorted(k for k in set(fa) & set(fb) if fa[k] != fb[k])
        only = sorted(set(fa) ^ set(fb))
        text = "identical" if not changed else "%d differ: %s" % (len(changed), ", ".join(changed[:8]))
        if only:
            text += " | only in one snapshot: %s" % ", ".join(only[:8])
        print("fingerprint %-10s: %s" % (group, text))

    differing = 0
    shown = 0
    for name in common:
        diffs: list = []
        _diff({k: v for k, v in ra[name].items() if k != "file"},
              {k: v for k, v in rb[name].items() if k != "file"},
              "", args.tol, diffs, 10_000)
        if diffs:
            differing += 1
            if shown < args.show:
                shown += 1
                print("\n[%s]  %d field(s) differ" % (name, len(diffs)))
                for where, x, y in diffs[:args.fields]:
                    print("   %-55s A=%r  B=%r" % (where.lstrip(".")[:55], x, y))

    print("\ncharts compared: %d | identical: %d | differing: %d | only in A: %d | only in B: %d"
          % (len(common), len(common) - differing, differing, len(only_a), len(only_b)))
    return 0 if differing == 0 and not only_a and not only_b else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="snapshot the engine output")
    r.add_argument("--list", required=True, help="CSV with a `name` column (e.g. benchmark data.csv)")
    r.add_argument("--samples", required=True, action="append",
                   help="folder searched recursively for <name>.osu (repeatable)")
    r.add_argument("--out", required=True, help="output .json or .json.gz")
    r.add_argument("--engines", default="isor,legacy")
    r.add_argument("--mods", default="NM", help="comma list of NM, DT, HT (default NM)")
    r.add_argument("--workers", type=int, default=0, help="processes (default: half the CPUs)")
    r.add_argument("--limit", type=int, default=0, help="only the first N charts")
    r.add_argument("--display-mode", default="both", choices=("both", "msd", "qsr", "off"),
                   help="pin the MSD/QSR display preference (default both)")
    r.set_defaults(func=cmd_run)

    c = sub.add_parser("compare", help="compare two snapshots")
    c.add_argument("a")
    c.add_argument("b")
    c.add_argument("--tol", type=float, default=0.0, help="float tolerance (default exact)")
    c.add_argument("--show", type=int, default=15, help="charts to print in detail")
    c.add_argument("--fields", type=int, default=8, help="fields to print per chart")
    c.set_defaults(func=cmd_compare)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
