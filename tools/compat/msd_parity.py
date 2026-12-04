"""msd_parity.py -- prove two MinaCalc binaries print exactly the same thing.

`record` feeds every chart under the sample folders (at several rates, using the
engine's own .osu -> rows conversion) to one binary and stores its raw stdout
and exit code. `compare` diffs two recordings byte for byte. Recording on one OS
and comparing on another is the point: Windows msd.exe vs a Linux build.

    python tools/compat/msd_parity.py record --bin tools/bin/msd.exe \
        --samples path/to/samples --out msd_windows.json.gz
    python tools/compat/msd_parity.py compare msd_windows.json.gz msd_linux.json.gz

Read-only with respect to the engine: it only calls minacalc_bridge._parse_osu_rows.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import gzip
import json
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "src", "07_model"))
from minacalc_bridge import _parse_osu_rows  # noqa: E402


def _charts(dirs):
    seen = {}
    for base in dirs:
        for root, _d, files in os.walk(base):
            for f in files:
                if f.lower().endswith(".osu"):
                    seen.setdefault(f, os.path.join(root, f))
    return dict(sorted(seen.items()))


def cmd_record(args) -> int:
    charts = _charts(args.samples)
    rates = [float(r) for r in args.rates.split(",")]
    jobs = []
    for name, path in charts.items():
        for rate in rates:
            parsed = _parse_osu_rows(path, rate)
            if parsed is None or not parsed[0]:
                continue
            jobs.append(("%s@%s" % (name, rate), json.dumps(parsed[0])))
    flags = {"creationflags": 0x08000000} if sys.platform == "win32" else {}
    binary = os.path.abspath(args.bin)

    def run(job):
        key, payload = job
        p = subprocess.run([binary] + list(args.arg), input=payload, capture_output=True, text=True,
                           timeout=60, **flags)
        return key, {"code": p.returncode, "out": p.stdout, "err": p.stderr.strip()}

    out = {}
    with cf.ThreadPoolExecutor(max_workers=args.workers or os.cpu_count()) as pool:
        for i, (key, res) in enumerate(pool.map(run, jobs), 1):
            out[key] = res
            if i % 1000 == 0:
                print("  %d/%d" % (i, len(jobs)), file=sys.stderr)
    with gzip.open(args.out, "wt", encoding="utf-8") as fh:
        json.dump({"bin": os.path.basename(args.bin), "platform": sys.platform,
                   "results": out}, fh, sort_keys=True)
    print("recorded %d calls from %d charts -> %s" % (len(out), len(charts), args.out))
    return 0


def cmd_compare(args) -> int:
    a = json.load(gzip.open(args.a, "rt", encoding="utf-8"))
    b = json.load(gzip.open(args.b, "rt", encoding="utf-8"))
    ra, rb = a["results"], b["results"]
    keys = sorted(set(ra) | set(rb))
    bad = [k for k in keys if ra.get(k, {}).get("out") != rb.get(k, {}).get("out")
           or ra.get(k, {}).get("code") != rb.get(k, {}).get("code")]
    print("A=%s (%s)  B=%s (%s)" % (a["bin"], a["platform"], b["bin"], b["platform"]))
    for k in bad[:10]:
        print("  DIFF %s\n     A=%r\n     B=%r" % (k, ra.get(k), rb.get(k)))
    print("calls: %d | identical: %d | different: %d" % (len(keys), len(keys) - len(bad), len(bad)))
    return 0 if not bad else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("--bin", required=True)
    r.add_argument("--samples", required=True, action="append")
    r.add_argument("--rates", default="1.0,0.75,1.5")
    r.add_argument("--arg", action="append", default=[],
                   help="extra argument for the binary (repeatable), e.g. --arg 0.93 --arg ssr")
    r.add_argument("--workers", type=int, default=0)
    r.add_argument("--out", required=True)
    r.set_defaults(func=cmd_record)
    c = sub.add_parser("compare")
    c.add_argument("a")
    c.add_argument("b")
    c.set_defaults(func=cmd_compare)
    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
