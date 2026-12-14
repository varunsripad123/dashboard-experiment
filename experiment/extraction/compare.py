#!/usr/bin/env python3
"""Compares separate extraction runs of the same legacy program.

  python3 compare.py checks            each run's own spec, query and tests (dash.py check)
  python3 compare.py agree             every run's query on the made-up data, same inputs: do the outputs agree?
  python3 compare.py cross             each run's tests against every other run's query
  python3 compare.py original <dir>    every run's query against the saved output of the original program

Needs the test database container (fineract-exp) with the `citibuy` database loaded: db/load.sh
"""
import collections, csv, itertools, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
STAGE1 = os.path.join(HERE, "..", "stage1")
sys.path.insert(0, STAGE1)
import dash  # noqa: E402

RUNS_DIR = os.environ.get("RUNS_DIR", "runs")   # runs = from the brief; runs-skill = from the skill
RUNS = sorted(d for d in os.listdir(os.path.join(HERE, RUNS_DIR)) if d.startswith("run-"))
DASHBOARDS = {"dgs-invoices": "invoiceWindowDays", "dgs-receipt-queue": "receiptWindowDays"}
WINDOWS = ["0", "1", "2", "30", "31", "90", "91", "365", "366", "100000"]   # days; the edge-case dates in the data sit on these
DB = "citibuy"


def folder(run, d): return os.path.join(HERE, RUNS_DIR, run, d)


def output(run, d, window):
    spec = json.load(open(os.path.join(folder(run, d), "spec.json")))
    return dash.run(os.path.join(folder(run, d), spec["query"]), {DASHBOARDS[d]: window}, DB)


def diff(a, b):
    """Compares two outputs (header, rows). Returns (same_ignoring_order, same_order, rows only in a, rows only in b)."""
    ca, cb = collections.Counter(map(tuple, a[1])), collections.Counter(map(tuple, b[1]))
    only_a, only_b = list((ca - cb).elements()), list((cb - ca).elements())
    return a[0] == b[0] and not only_a and not only_b, a == b, only_a, only_b


def checks():
    for run, d in itertools.product(RUNS, DASHBOARDS):
        print(f"--- {run} {d}")
        subprocess.run([sys.executable, os.path.join(STAGE1, "dash.py"), "check", folder(run, d)])


def agree():
    for d in DASHBOARDS:
        outs = {(r, w): output(r, d, w) for r in RUNS for w in WINDOWS}
        print(f"--- {d}: rows returned, by window in days")
        for r in RUNS: print(f"  {r}: " + ", ".join(f"{w}d={len(outs[r, w][1])}" for w in WINDOWS))
        for a, b in itertools.combinations(RUNS, 2):
            same = order = cells = 0
            first = None
            for w in WINDOWS:
                s, o, oa, ob = diff(outs[a, w], outs[b, w])
                same += s; order += o
                if s: cells += len(outs[a, w][0]) * len(outs[a, w][1])
                elif first is None: first = (w, outs[a, w][0], outs[b, w][0], oa, ob)
            print(f"  {a} vs {b}: {same} of {len(WINDOWS)} inputs give the same rows ({cells} cells), {order} also in the same order")
            if first:
                w, ha, hb, oa, ob = first
                print(f"    first difference at window {w}: {len(oa)} row(s) only in {a}, {len(ob)} only in {b}")
                if ha != hb: print(f"    headers differ:\n      {ha}\n      {hb}")
                for x in oa[:2]: print(f"      only {a}: " + " | ".join(x))
                for x in ob[:2]: print(f"      only {b}: " + " | ".join(x))


def cross():
    """Run A's tests against run B's query. A's spec supplies the row key and defaults; B's supplies the query."""
    for d in DASHBOARDS:
        print(f"--- {d}: tests (down) against queries (across); tests passed of total")
        for a in RUNS:
            cells = []
            for b in RUNS:
                tmp = tempfile.mkdtemp()
                shutil.copy(os.path.join(folder(a, d), "tests.json"), tmp)
                shutil.copy(os.path.join(folder(b, d), "query.sql"), tmp)
                spec_a, spec_b = (json.load(open(os.path.join(folder(r, d), "spec.json"))) for r in (a, b))
                spec_b["layout"]["row_key"] = spec_a["layout"]["row_key"]
                spec_b["query"], spec_b["tests"] = "query.sql", "tests.json"
                json.dump(spec_b, open(os.path.join(tmp, "spec.json"), "w"))
                p = subprocess.run([sys.executable, os.path.join(STAGE1, "dash.py"), "check", tmp], capture_output=True, text=True)
                last = p.stdout.strip().split("\n")[-1]
                cells.append(f"{b}: " + (last.split(" tests pass")[0] if "tests pass" in last else "did not run"))
                if a != b:
                    lines = p.stdout.split("\n")
                    for i, l in enumerate(lines):
                        if l.startswith("FAIL"): print(f"      [{a} test on {b} query] {l[6:]}\n          {lines[i + 1].strip() if i + 1 < len(lines) else ''}")
                shutil.rmtree(tmp)
            print(f"  {a} tests -> " + "; ".join(cells))


def norm(v):
    """One text form for a value from either side: blanks, numbers and dates."""
    if v in ("", "NULL", "None", "NaN", "nan", "NaT"): return ""
    try: return f"{float(v):.4f}"
    except ValueError: pass
    return v


def original(key_dir):
    """key_dir holds <dashboard>.<window>.csv files written by the original program."""
    for d in DASHBOARDS:
        for r in RUNS:
            same = n = cells = 0
            first = None
            for w in WINDOWS:
                f = os.path.join(key_dir, f"{d}.{w}.csv")
                if not os.path.exists(f): continue
                rows = list(csv.reader(open(f)))
                key = (rows[0], [[norm(v) for v in x] for x in rows[1:]])
                h, got = output(r, d, w)
                got = (h, [[norm(v) for v in x] for x in got])
                s, _, oa, ob = diff(key, got)
                n += 1; same += s
                if s: cells += len(h) * len(got[1])
                elif first is None: first = (w, key[0], h, oa, ob)
            print(f"{d} {r}: {same} of {n} inputs identical to the original ({cells} cells)")
            if first:
                w, hk, h, oa, ob = first
                print(f"    first difference at window {w}: {len(oa)} row(s) only in the original, {len(ob)} only in {r}")
                if hk != h: print(f"    headers differ:\n      {hk}\n      {h}")
                for x in oa[:2]: print("      original: " + " | ".join(x))
                for x in ob[:2]: print(f"      {r}   : " + " | ".join(x))


if __name__ == "__main__":
    {"checks": checks, "agree": agree, "cross": cross, "original": lambda: original(sys.argv[2])}[sys.argv[1]]()
