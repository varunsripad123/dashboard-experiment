#!/usr/bin/env python3
"""Runs every extraction's tests against the ORIGINAL program instead of the extracted query: each test's made-up
rows are loaded into a scratch database, the original program is run on it, and the test's expectations are
checked against what the original returned.      python3 tests_vs_original.py      (needs original/run_original.sh run once)"""
import csv, json, os, subprocess, sys
from compare import HERE, STAGE1, RUNS, DASHBOARDS, folder, dash

SCHEMA = open(os.path.join(HERE, "db", "citibuy_schema.sql")).read()
ORIG = os.path.join(HERE, "original")
dash.mysql("GRANT SELECT ON fineract_accept.* TO 'viewer'@'%';")
total = failed = crashed_empty = 0
for run in RUNS:
    for d, pname in DASHBOARDS.items():
        spec = json.load(open(os.path.join(folder(run, d), "spec.json")))
        suite = json.load(open(os.path.join(folder(run, d), "tests.json")))
        key, bad_here = spec["layout"]["row_key"], 0
        for t in suite["tests"]:
            dash.mysql("\n".join(["DROP DATABASE IF EXISTS fineract_accept; CREATE DATABASE fineract_accept; USE fineract_accept;", SCHEMA]
                                 + dash.fixture_sql(t, suite)))
            window = {**spec["delivery"]["defaults"], **t.get("params", {})}[pname]
            p = subprocess.run(["docker", "run", "--rm", "--network", "dash-net", "-v", f"{ORIG}:/work", "-e",
                                "CITIBUY_URL=mysql+pymysql://viewer:viewer@fineract-exp:3306/fineract_accept", "dgs-original",
                                "faketime", "2026-12-01 12:00:00", "python", "/work/run_one.py", d, str(window), "/work/output/one.csv"],
                               capture_output=True, text=True)
            if p.returncode != 0: sys.exit(p.stderr[-800:])
            rows = list(csv.reader(open(os.path.join(ORIG, "output", "one.csv"))))
            crashed_empty += not rows
            header, rows = (rows[0], [["NULL" if v == "" else v for v in r] for r in rows[1:]]) if rows else ([], [])
            bad = []
            if "expect_rows" in t and len(rows) != t["expect_rows"]: bad.append(f"expected {t['expect_rows']} row(s), original gave {len(rows)}")
            for want in t.get("expect", []):
                keys = {k: want[k] for k in key if k in want}
                match = [r for r in rows if all(dash.same(r[header.index(k)], v) for k, v in keys.items())]
                if len(match) != 1: bad.append(f"no single row for {keys}"); continue
                for k, v in want.items():
                    if not dash.same(match[0][header.index(k)], v): bad.append(f"{keys} {k}: test expects {v}, original gave {match[0][header.index(k)]}")
            total += 1; failed += bool(bad); bad_here += bool(bad)
            if bad:
                print(f"DIFFERS  [{run} {d}] {t['case']}")
                for b in bad[:4]: print("           " + b)
        print(f"{run} {d}: {len(suite['tests']) - bad_here} of {len(suite['tests'])} tests hold against the original program")
dash.mysql("DROP DATABASE IF EXISTS fineract_accept;")
os.remove(os.path.join(ORIG, "output", "one.csv"))
print(f"\n{total - failed} of {total} tests hold against the original program. In {crashed_empty} of them the original crashed on an empty result, counted as zero rows.")
