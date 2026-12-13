#!/usr/bin/env python3
"""Runs a generated query for the four saved cases and compares each output with the original's.
Usage: python3 setup/compare.py generated/v1/run-1.sql
Verdicts: EXACT (identical text) | VALUES (same rows and numbers, different headers or number format)
          | DIFF (rows or numbers differ) | ERROR (the query failed)."""
import subprocess, sys, os
CASES = [("1", "-1", ".", "head_office_all"), ("2", "-1", ".", "branch_north_all"),
         ("1", "USD", ".", "head_office_usd"), ("1", "-1", ".2.", "head_office_seen_by_north_user")]
here = os.path.dirname(os.path.abspath(__file__))

def norm(cell):
    try: return "%.2f" % float(cell)
    except ValueError: return cell.strip()

def rows(text):
    return [line.split("\t") for line in text.strip("\n").split("\n")] if text.strip() else []

sql = sys.argv[1]
for office, cur, hier, name in CASES:
    p = subprocess.run([os.path.join(here, "run_sql.sh"), sql, office, cur, hier], capture_output=True, text=True)
    exp_text = open(os.path.join(here, "..", "expected", name + ".tsv")).read()
    if p.returncode != 0:
        print(f"{name}: ERROR  {p.stderr.strip().splitlines()[-1] if p.stderr.strip() else ''}"); continue
    if p.stdout == exp_text:
        print(f"{name}: EXACT"); continue
    exp, got = rows(exp_text), rows(p.stdout)
    e = [[norm(c) for c in r] for r in exp[1:]]; g = [[norm(c) for c in r] for r in got[1:]]
    if e == g:
        print(f"{name}: VALUES  (headers: {got[0] if got else []})"); continue
    print(f"{name}: DIFF  rows expected {len(e)}, got {len(g)}")
    for r in e:
        if r not in g: print("    missing :", " | ".join(r))
    for r in g:
        if r not in e: print("    extra   :", " | ".join(r))
