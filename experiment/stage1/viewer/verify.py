#!/usr/bin/env python3
"""Checks that what Deephaven shows equals what the query returns when run directly on the database.
Checks every dashboard, on every saved case for the database Deephaven was started on.
Usage (Deephaven running, from the stage1 folder): python3 viewer/verify.py"""
import os, sys
os.environ.setdefault("GRPC_VERBOSITY", "NONE")   # quiet a harmless warning when running the database client
from pydeephaven import Session

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import dash

DB = os.environ.get("DB", "fineract_exp")   # the database Deephaven was started on
s = Session(host="localhost", port=10000, auth_type="io.deephaven.authentication.psk.PskAuthenticationHandler", auth_token="exp")
failed = 0
for name in sorted(os.listdir(os.path.join(HERE, "..", "dashboards"))):
    base = os.path.join(HERE, "..", "dashboards", name)
    version = open(os.path.join(base, "CURRENT")).read().strip()
    folder = os.path.join(base, version)
    spec, qfile, _ = dash.load(folder)
    db = spec["delivery"].get("database", DB)   # a dashboard may name its own database
    cs = [c for c in dash.cases(folder)[1] if c["db"] == db]
    ok = cells = refused = 0
    allowed = {p["name"]: p["allowed"] for p in spec["parameters"] if "allowed" in p}
    for i, c in enumerate(cs):
        if any(c["params"][k] not in v for k, v in allowed.items()):
            try:   # an input outside the spec's allowed list must be refused by the viewer
                s.run_script(f"open_dashboard('/stage1/dashboards/{name}/{version}', " + ", ".join(f"{k}='{v}'" for k, v in c["params"].items()) + ")")
                print(f"  NOT REFUSED {name} {c['params']}"); failed += 1
            except Exception:
                refused += 1
            continue
        direct = dash.run(qfile, c["params"], db)[1]
        args = ", ".join(f"{k}='{v}'" for k, v in c["params"].items())
        s.run_script(f"_verify, _ = open_dashboard('/stage1/dashboards/{name}/{version}', {args})")
        shown = [list(r.values()) for r in s.open_table("_verify").to_arrow().to_pylist()]
        good = len(shown) == len(direct)
        for a, b in zip(direct, shown):
            for x, y in zip(a, b):
                cells += 1
                same = (y is None and x == "NULL") or x == y or (y is not None and not isinstance(y, str) and abs(float(x) - float(y)) < 0.005)
                good = good and same
        ok += good
        if not good: print(f"  MISMATCH {name} {c['params']}")
    if ok: s.run_script("del _verify, _")
    failed += ok != len(cs) - refused
    print(f"{name} {version}: {ok} of {len(cs) - refused} cases shown in Deephaven equal the direct query ({cells} cells)"
          + (f"; {refused} case(s) with an input outside the allowed list refused" if refused else ""))
s.close()
sys.exit(1 if failed else 0)
