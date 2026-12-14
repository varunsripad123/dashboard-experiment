#!/usr/bin/env python3
"""Checks for the two SBA dashboards (real public data).

  python3 sba_check.py numbers     every value against a plain recomputation from the raw files, and SBA's published table
  python3 sba_check.py mistakes    the same seven deliberate mistakes planted in the Rill trial, planted here
"""
import csv, json, os, shutil, subprocess, sys, tempfile
import dash

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "rill-trial"))
import check as raw   # the plain-Python recomputation written for the Rill trial

COLS = {"Loans Approved": "loans", "Amount Approved": "gross_approved", "Amount Guaranteed": "sba_guaranteed", "Loans Disbursed": "disbursed_loans",
        "Loans Charged Off": "charged_off_loans", "Amount Charged Off": "charge_off_amount", "Charge-off Rate %": "charge_off_rate"}
ALL = {"fromFiscalYear": "2010", "toFiscalYear": "2026"}


def numbers():
    want = raw.from_raw()
    total = bad = 0
    for d, grouping in [("sba-by-year", "approval_fy"), ("sba-by-state", "project_state")]:
        h, rows = dash.run(os.path.join(HERE, "dashboards", d, "v1.0", "query.sql"), ALL, "sba")
        got = {r[0]: dict(zip(h, r)) for r in rows}
        if set(got) != set(want[grouping]): print(f"  {d}: groups differ")
        cells = wrong = 0
        for k, a in want[grouping].items():
            for col, m in COLS.items():
                expect = a[m] * 100 if m == "charge_off_rate" and a[m] is not None else a[m]
                v = got[k][col]
                cells += 1; wrong += not raw.close(expect, None if v == "NULL" else float(v))
        total += cells; bad += wrong
        print(f"  {d}: {len(got)} rows, {cells - wrong} of {cells} values equal the plain recomputation")
    print(f"{total - bad} of {total} values equal")
    ref = {r["fiscal_year"]: r for r in csv.DictReader(open(os.path.join(HERE, "..", "rill-trial", "reference", "sba_published_yearly_7a.csv")))}
    h, rows = dash.run(os.path.join(HERE, "dashboards", "sba-by-year", "v1.0", "query.sql"), ALL, "sba")
    exact = n = 0
    for r in rows:
        r = dict(zip(h, r))
        if r["Fiscal Year"] in ref:
            n += 2; exact += (int(r["Loans Approved"]) == int(ref[r["Fiscal Year"]]["approved_loans"])) + (abs(float(r["Amount Approved"]) - float(ref[r["Fiscal Year"]]["approved_dollars"])) < 0.01)
    print(f"{exact} of {n} yearly loan counts and dollar totals equal SBA's published table to the cent")


M = lambda name, old, new: ("measures.json", name, old, new)
MISTAKES = [
    ("measure uses a column that does not exist", [("measures.json", "SUM(l.gross_approval)", "SUM(l.gross_aproval)")]),
    ("charge-off rate divided by all loans, not disbursed loans", [("measures.json", "NULLIF({{disbursed_loans}}, 0)", "NULLIF({{loans}}, 0)")]),
    ("status code typed wrong (CHGOF for CHGOFF)", [("measures.json", "l.loan_status = 'CHGOFF'", "l.loan_status = 'CHGOF'")]),
    ("cancelled loans counted as disbursed", [("measures.json", "SUM(s.is_disbursed)", "SUM(s.is_disbursed OR l.loan_status = 'CANCLD')")]),
    ("state dashboard reads the borrower's state, not the project's", [("sba-by-state/v1.0/query.sql", "l.project_state AS `State`", "l.borrower_state AS `State`"),
                                                                        ("sba-by-state/v1.0/query.sql", "GROUP BY l.project_state\nORDER BY l.project_state", "GROUP BY l.borrower_state\nORDER BY l.borrower_state")]),
    ("part of the data is left out (only fiscal year 2020 on)", [("sba-by-year/v1.0/query.sql", "AND ${toFiscalYear}", "AND ${toFiscalYear} AND l.approval_fy >= 2020"),
                                                                  ("sba-by-state/v1.0/query.sql", "AND ${toFiscalYear}", "AND ${toFiscalYear} AND l.approval_fy >= 2020")]),
    ("amount approved sums the guaranteed amount", [("measures.json", "\"sql\": \"SUM(l.gross_approval)\"", "\"sql\": \"SUM(l.sba_guaranteed)\"")]),
    ("extra: a dashboard writes its own formula for a shared measure", [("sba-by-state/v1.0/query.sql", "{{disbursed_loans}}   AS `Loans Disbursed`", "COUNT(*)   AS `Loans Disbursed`")]),
]


def mistakes():
    caught = 0
    for name, edits in MISTAKES:
        tmp = tempfile.mkdtemp()
        shutil.copy(os.path.join(HERE, "measures.json"), tmp)
        for d in ("sba-by-year", "sba-by-state"): shutil.copytree(os.path.join(HERE, "dashboards", d), os.path.join(tmp, d))
        for f, old, new in edits:
            p = os.path.join(tmp, f); s = open(p).read()
            assert s.count(old) == 1, (name, old)
            open(p, "w").write(s.replace(old, new))
        said = []
        for d in ("sba-by-year", "sba-by-state"):
            p = subprocess.run([sys.executable, os.path.join(HERE, "dash.py"), "check", os.path.join(tmp, d, "v1.0")], capture_output=True, text=True,
                               env={**os.environ, "DASH_MEASURES": os.path.join(tmp, "measures.json")})
            out = p.stdout.strip().splitlines()
            if p.returncode and not out: said.append(f"{d}: stopped, {p.stderr.strip()[:110]}")
            elif any(l.startswith("FAIL") for l in out) and "static checks failed" in out[-1]: said.append(f"{d}: static check, {[l[6:] for l in out if l.startswith('FAIL')][0][:120]}")
            elif any(l.startswith("FAIL") for l in out): said.append(f"{d}: {sum(l.startswith('FAIL') for l in out)} tests fail")
            elif p.returncode: said.append(f"{d}: stopped, {p.stderr.strip()[:110]}")
        shutil.rmtree(tmp)
        caught += bool(said)
        print(f"- {name}\n    " + ("\n    ".join(said) if said else "NOT CAUGHT"))
    print(f"\n{caught} of {len(MISTAKES)} deliberate mistakes caught by the static checks or the tests, before anything is shown")


if __name__ == "__main__":
    {"numbers": numbers, "mistakes": mistakes}[sys.argv[1]]()
