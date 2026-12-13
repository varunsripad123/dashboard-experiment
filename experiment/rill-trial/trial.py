#!/usr/bin/env python3
"""Puts the Rill project through the same questions asked of the stage 1 format. Each experiment edits a copy of
the project files, restarts Rill, records what Rill itself reports, then recomputes the dashboard's numbers from
the raw files (check.py) to see what an outside check reports. The files are put back afterwards.

  python3 trial.py changes     three ordinary changes: lines changed, and whether existing numbers moved
  python3 trial.py unknown     real-looking rows with status codes the project was never told about
  python3 trial.py mistakes    seven deliberate mistakes: caught by Rill, or only by the outside check?
"""
import csv, difflib, glob, os, re, subprocess, sys, time
import check

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL, METRICS = "project/models/sba_loans.yaml", "project/metrics/sba_loans_metrics.yaml"
ORIG = {f: open(os.path.join(HERE, f)).read() for f in (MODEL, METRICS)}
RAW = None


def restart():
    """Restarts Rill on the current files. Returns the warnings and errors it logged while building."""
    subprocess.run(["docker", "rm", "-f", "rill-trial"], capture_output=True)
    subprocess.run([os.path.join(HERE, "rill.sh"), "start"], capture_output=True)
    for _ in range(120):
        time.sleep(2)
        log = subprocess.run(["docker", "logs", "rill-trial"], capture_output=True, text=True)
        log = log.stdout + log.stderr
        if '"type": "Explore"' in log and re.search(r'(Reconciled resource|Reconcile failed)\s+\{"name": "sba_loans_metrics", "type": "Explore"', log): break
    time.sleep(2)
    out = []
    for l in log.split("\n"):
        if "WARN" in l or "ERROR" in l:
            m = re.search(r'"error": "(.*?)"\}?$', l)
            out.append((m.group(1) if m else l[30:]).replace("\\n", " ")[:230])
    return out


def edit(changes):
    for f, old, new in changes:
        s = open(os.path.join(HERE, f)).read()
        assert s.count(old) == 1, (f, old[:50])
        open(os.path.join(HERE, f), "w").write(s.replace(old, new))


def restore():
    for f, s in ORIG.items(): open(os.path.join(HERE, f), "w").write(s)


def outside_check():
    """Number of the 920 served values that differ from the plain recomputation, or a note if Rill cannot answer."""
    global RAW
    RAW = RAW or check.from_raw()
    wrong = cells = 0
    for g in check.GROUPINGS:
        dim = "" if g == "all" else g + ", "
        try: got = check.rill(f"SELECT {dim}{', '.join(check.MEASURES)} FROM sba_loans_metrics")
        except SystemExit: return "dashboard does not answer"
        keys = {("" if g == "all" else str("" if r[g] is None else r[g])): r for r in got}
        for k, a in RAW[g].items():
            r = keys.get(check.LABEL.get(k, k) if g == "loan_status" else k)
            for m in check.MEASURES:
                cells += 1
                wrong += r is None or not check.close(a[m], r[m])
    return f"{wrong} of {cells} values differ"


def lines_changed(f, before):
    d = [l for l in difflib.ndiff(before.split("\n"), open(os.path.join(HERE, f)).read().split("\n")) if l[:2] in ("- ", "+ ")]
    return f"{os.path.basename(f)} -{sum(l[0] == '-' for l in d)} +{sum(l[0] == '+' for l in d)}"


BAND_V1 = """    CASE WHEN GrossApproval::DOUBLE <= 150000 THEN '1. Up to $150K'
         WHEN GrossApproval::DOUBLE <= 500000 THEN '2. $150K to $500K'
         WHEN GrossApproval::DOUBLE <= 1000000 THEN '3. $500K to $1M'
         ELSE '4. Over $1M' END              AS loan_size_band,
"""
CHANGES = [
    ("add a measure: average loan size", [
        (METRICS, "\nexplore:", "  - name: avg_loan_size\n    display_name: Average loan size\n    expression: SUM(gross_approval) / NULLIF(COUNT(*), 0)\n"
                                "    format_preset: currency_usd\n    valid_percent_of_total: false\n\nexplore:")]),
    ("add a dimension: loan size band (4 bands)", [
        (MODEL, "    LoanStatus                             AS loan_status_code,\n", BAND_V1 + "    LoanStatus                             AS loan_status_code,\n"),
        (METRICS, "\nmeasures:", "  - name: loan_size_band\n    display_name: Loan size\n    column: loan_size_band\n\nmeasures:")]),
    ("split the top band in two ($1M to $2M, over $2M)", [
        (MODEL, "         ELSE '4. Over $1M' END", "         WHEN GrossApproval::DOUBLE <= 2000000 THEN '4. $1M to $2M'\n         ELSE '5. Over $2M' END")]),
]
MISTAKES = [
    ("measure uses a column that does not exist", [(METRICS, "expression: SUM(sba_guaranteed)", "expression: SUM(sba_guarantee)")]),
    ("charge-off rate divided by all loans, not disbursed loans", [(METRICS, "COUNT(*) FILTER (WHERE is_charged_off) / NULLIF(COUNT(*) FILTER (WHERE is_disbursed), 0)", "COUNT(*) FILTER (WHERE is_charged_off) / NULLIF(COUNT(*), 0)")]),
    ("status code typed wrong in the mapping (PIF for P I F)", [(MODEL, "WHEN 'P I F'  THEN 'Paid in full'", "WHEN 'PIF'  THEN 'Paid in full'")]),
    ("cancelled loans counted as disbursed", [(MODEL, "LoanStatus IN ('P I F', 'CHGOFF', 'EXEMPT') AS is_disbursed", "LoanStatus IN ('P I F', 'CHGOFF', 'EXEMPT', 'CANCLD') AS is_disbursed")]),
    ("state dimension reads the lender's state, not the project's", [(MODEL, "    ProjectState                           AS project_state,", "    BankState                              AS project_state,")]),
    ("only one of the two data files is read", [(MODEL, "read_csv('data/FOIA_7a_*.csv'", "read_csv('data/FOIA_7a_FY2020*.csv'")]),
    ("amount approved sums the guaranteed amount", [(METRICS, "expression: SUM(gross_approval)\n    format_preset: currency_usd\n  - name: sba_guaranteed", "expression: SUM(sba_guaranteed)\n    format_preset: currency_usd\n  - name: sba_guaranteed")]),
]


def changes():
    for name, edits in CHANGES:
        before = {f: open(os.path.join(HERE, f)).read() for f in ORIG}
        edit(edits)
        said = restart()
        print(f"- {name}\n    lines changed: {', '.join(lines_changed(f, before[f]) for f in ORIG if open(os.path.join(HERE, f)).read() != before[f])}"
              f"\n    existing numbers: {outside_check()}\n    Rill reported: {[s for s in said if 'charged_off_loan_has_a_date' not in s] or 'nothing new'}")
    raw = {}
    for f in sorted(glob.glob(os.path.join(HERE, "project", "data", "FOIA_7a_*.csv"))):
        for r in csv.DictReader(open(f, newline="", encoding="utf-8")):
            v = float(r["GrossApproval"])
            b = "1. Up to $150K" if v <= 150000 else "2. $150K to $500K" if v <= 500000 else "3. $500K to $1M" if v <= 1000000 else "4. $1M to $2M" if v <= 2000000 else "5. Over $2M"
            raw[b] = raw.get(b, 0) + 1
    got = {r["loan_size_band"]: r for r in check.rill("SELECT loan_size_band, loans, gross_approved, avg_loan_size FROM sba_loans_metrics")}
    print("  new band counts, raw files vs Rill:", {b: (n, got[b]["loans"]) for b, n in sorted(raw.items())},
          "equal" if all(got[b]["loans"] == n for b, n in raw.items()) and sum(raw.values()) == 949395 else "DIFFER")
    print("  new average loan size equals amount / loans in every band:", all(check.close(r["avg_loan_size"], r["gross_approved"] / r["loans"]) for r in got.values()))
    restore(); restart()


def unknown():
    src = sorted(glob.glob(os.path.join(HERE, "project", "data", "FOIA_7a_FY2020*.csv")))[0]
    rows = list(csv.reader(open(src, newline="", encoding="utf-8")))[:4]
    i = rows[0].index("LoanStatus")
    for r, code in zip(rows[1:], ["CLOSED", "chgoff", ""]): r[i] = code
    extra = os.path.join(HERE, "project", "data", "FOIA_7a_zz_unknown_status_test.csv")
    csv.writer(open(extra, "w", newline="", encoding="utf-8"), quoting=csv.QUOTE_ALL).writerows(rows)
    said = restart()
    print("3 rows added with status CLOSED, chgoff (lower case) and blank")
    print("  Rill reported:", said)
    try:
        print("  dashboard status list:", {r["loan_status"]: r["loans"] for r in check.rill("SELECT loan_status, loans FROM sba_loans_metrics")})
        print("  dashboard total loans:", check.rill("SELECT loans, charged_off_loans FROM sba_loans_metrics"))
    except SystemExit: print("  dashboard does not answer")
    os.remove(extra); restart()


def mistakes():
    by_rill = by_check = 0
    for name, edits in MISTAKES:
        edit(edits)
        said = [s for s in restart() if "charged_off_loan_has_a_date" not in s or "tests failed" not in s or s.count(":") > 2]
        said = [s for s in said if s.strip() != "tests failed: charged_off_loan_has_a_date: test did not pass"]
        outside = outside_check()
        by_rill += bool(said); by_check += not outside.startswith("0 of")
        print(f"- {name}\n    Rill reported: {said or 'nothing'}\n    outside check: {outside}")
        restore()
    restart()
    print(f"\n{len(MISTAKES)} deliberate mistakes. Reported by Rill itself: {by_rill}. Caught by recomputing from the raw files: {by_check}.")


if __name__ == "__main__":
    try: {"changes": changes, "unknown": unknown, "mistakes": mistakes}[sys.argv[1]]()
    finally: restore()
