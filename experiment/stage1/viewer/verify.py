#!/usr/bin/env python3
"""Checks that what Deephaven shows equals what the query returns when run directly on the database.
Usage (Deephaven running, from the stage1 folder): python3 viewer/verify.py"""
import json, os, subprocess, sys
from pydeephaven import Session

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, "..", "dashboards", "loan-aging")
version = open(os.path.join(BASE, "CURRENT")).read().strip()
folder = os.path.join(BASE, version)
spec = json.load(open(os.path.join(folder, "spec.json")))
CASES = [("1", "-1", "."), ("2", "-1", "."), ("1", "USD", "."), ("1", "-1", ".2.")]

s = Session(host="localhost", port=10000, auth_type="io.deephaven.authentication.psk.PskAuthenticationHandler", auth_token="exp")
ok = 0
for i, (office, cur, hier) in enumerate(CASES):
    direct = subprocess.run([os.path.join(HERE, "..", "..", "setup", "run_sql.sh"), os.path.join(folder, spec["query"]), office, cur, hier],
                            capture_output=True, text=True, check=True).stdout.strip("\n").split("\n")
    direct = [l.split("\t") for l in direct[1:]]
    s.run_script(f"_verify_{i}, _ = open_dashboard('/stage1/dashboards/loan-aging/{version}', "
                 f"officeId='{office}', currencyId='{cur}', currentUserHierarchy='{hier}')")
    shown = s.open_table(f"_verify_{i}").to_arrow().to_pylist()
    shown = [list(r.values()) for r in shown]
    cells = bad = 0
    same_shape = len(shown) == len(direct)
    for a, b in zip(direct, shown):
        for x, y in zip(a, b):
            cells += 1
            if not (x == y or (not isinstance(y, str) and abs(float(x) - float(y)) < 0.005)): bad += 1
    good = same_shape and bad == 0
    ok += good
    print(f"office={office} currency={cur} user={hier}: {len(shown)} rows, {cells - bad} of {cells} cells equal" + ("" if good else "  MISMATCH"))
    s.run_script(f"del _verify_{i}, _")
s.close()
print(f"{spec['dashboard_id']} {version}: {ok} of {len(CASES)} cases shown in Deephaven equal the direct query")
sys.exit(0 if ok == len(CASES) else 1)
