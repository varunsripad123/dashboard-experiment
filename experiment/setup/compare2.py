#!/usr/bin/env python3
"""Second-data-set check: runs the ORIGINAL query and a generated query on fineract_exp2 for 12 parameter
sets and reports how many give identical output. Usage: python3 setup/compare2.py generated/v2/run-1.sql"""
import subprocess, sys, os
here = os.path.dirname(os.path.abspath(__file__))
CASES = [(o, c, h) for o, c, h in [
    ("1","-1","."), ("1","USD","."), ("1","EUR","."), ("1","KES","."), ("1","GBP","."), ("1","JPY","."),
    ("2","-1","."), ("3","-1","."), ("5","-1","."), ("25","-1","."), ("1","-1",".2."), ("2","-1",".2.4.")]]
def run(sql, case):
    p = subprocess.run([os.path.join(here, "run_sql.sh"), sql, *case], capture_output=True, text=True, env={**os.environ, "DB": "fineract_exp2"})
    return p.stdout if p.returncode == 0 else "ERROR " + p.stderr
ok = 0
for case in CASES:
    a, b = run(os.path.join(here, "..", "original", "aging_summary.sql"), case), run(sys.argv[1], case)
    if a == b and not a.startswith("ERROR"): ok += 1
    else:
        A, B = a.strip().split("\n"), b.strip().split("\n")
        print(f"  office={case[0]} currency={case[1]} user={case[2]}: DIFF (original {len(A)-1} rows, generated {len(B)-1} rows)")
        for x in [l for l in A if l not in B][:3]: print("     original :", x)
        for x in [l for l in B if l not in A][:3]: print("     generated:", x)
print(f"{sys.argv[1]}: {ok} of {len(CASES)} cases identical to the original")
