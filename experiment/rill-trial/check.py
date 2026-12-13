#!/usr/bin/env python3
"""Checks the numbers the Rill dashboard serves.

  python3 check.py recompute    every measure, recomputed from the raw files with plain Python (no SQL engine),
                                compared with what Rill's metrics layer returns, for several groupings
  python3 check.py published    yearly loan counts and dollars compared with SBA's own published yearly table

Needs the Rill server running: ./rill.sh start
"""
import collections, csv, glob, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
MEASURES = ["loans", "gross_approved", "sba_guaranteed", "disbursed_loans", "charged_off_loans", "charge_off_amount",
            "charge_off_rate", "charge_off_rate_amount"]
GROUPINGS = {"all": None, "approval_fy": "ApprovalFY", "loan_status": "LoanStatus", "project_state": "ProjectState",
             "business_type": "BusinessType", "processing_method": "ProcessingMethod"}
LABEL = {"P I F": "Paid in full", "CHGOFF": "Charged off", "EXEMPT": "Disbursed, status withheld", "COMMIT": "Undisbursed", "CANCLD": "Cancelled"}


def rill(sql):
    p = subprocess.run(["docker", "exec", "rill-trial", "rill", "query", "--local", "--path", "/project", "--format", "json", "--limit", "100000",
                        "--resolver", "metrics_sql", "--properties", f"sql={sql}"], capture_output=True, text=True)
    if p.returncode != 0: sys.exit(f"Rill refused the query (it gave no message): {sql}\n{p.stderr[-600:]}")
    return json.loads(p.stdout[p.stdout.index("["):])


def from_raw():
    """One pass over the raw files; sums per grouping value."""
    acc = {g: collections.defaultdict(lambda: collections.Counter()) for g in GROUPINGS}
    for f in sorted(glob.glob(os.path.join(HERE, "project", "data", "FOIA_7a_*.csv"))):
        with open(f, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                disbursed, off = r["LoanStatus"] in ("P I F", "CHGOFF", "EXEMPT"), r["LoanStatus"] == "CHGOFF"
                ga, co = float(r["GrossApproval"]), float(r["GrossChargeOffAmount"] or 0)
                for g, col in GROUPINGS.items():
                    a = acc[g][r[col] if col else ""]
                    a["loans"] += 1; a["gross_approved"] += ga; a["sba_guaranteed"] += float(r["SBAGuaranteedApproval"])
                    a["disbursed_loans"] += disbursed; a["charged_off_loans"] += off; a["charge_off_amount"] += co
                    a["disbursed_amount"] += ga if disbursed else 0
    for g in acc:
        for a in acc[g].values():
            a["charge_off_rate"] = a["charged_off_loans"] / a["disbursed_loans"] if a["disbursed_loans"] else None
            a["charge_off_rate_amount"] = a["charge_off_amount"] / a["disbursed_amount"] if a["disbursed_amount"] else None
    return acc


def close(a, b):
    if a is None or b is None: return a is None and b is None
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def recompute():
    raw = from_raw()
    total = bad = 0
    for g, col in GROUPINGS.items():
        dim = "" if g == "all" else g + ", "
        got = rill(f"SELECT {dim}{', '.join(MEASURES)} FROM sba_loans_metrics")
        want = raw[g]
        keys = {("" if g == "all" else str("" if r[g] is None else r[g])): r for r in got}
        names = {(LABEL.get(k, k) if g == "loan_status" else k) for k in want}
        if set(keys) != names: print(f"  {g}: groups differ. only in raw: {sorted(names - set(keys))[:5]} only in Rill: {sorted(set(keys) - names)[:5]}")
        cells = wrong = 0
        for k, a in want.items():
            r = keys.get(LABEL.get(k, k) if g == "loan_status" else k)
            if r is None: continue
            for m in MEASURES:
                cells += 1
                if not close(a[m], r[m]):
                    wrong += 1
                    if wrong <= 3: print(f"    {g}={k} {m}: raw files {a[m]}, Rill {r[m]}")
        total += cells; bad += wrong
        print(f"  by {g:18} {len(want):3} groups, {cells - wrong} of {cells} values equal")
    print(f"{total - bad} of {total} values served by Rill equal the plain recomputation from the raw files")


def published():
    ref = {int(r["fiscal_year"]): r for r in csv.DictReader(open(os.path.join(HERE, "reference", "sba_published_yearly_7a.csv")))}
    got = {r["approval_fy"]: r for r in rill("SELECT approval_fy, loans, gross_approved, sba_guaranteed FROM sba_loans_metrics")}
    not_cancelled = {r["approval_fy"]: r for r in rill("SELECT approval_fy, loans, gross_approved FROM sba_loans_metrics WHERE loan_status NOT IN ('Cancelled')")}
    exact = 0
    print("FY     published loans   dashboard   diff %   excl. cancelled   diff %  |  published $bn   dashboard $bn   diff %")
    for fy in sorted(got):
        if fy not in ref: print(f"{fy}   not in the published table (it ends at fiscal year 2025)"); continue
        p, d, n = ref[fy], got[fy], not_cancelled[fy]
        pl, pd = int(p["approved_loans"]), float(p["approved_dollars"])
        exact += (d["loans"] == pl) + (abs(d["gross_approved"] - pd) < 0.01) + (abs(d["sba_guaranteed"] - float(p["approved_sba_guaranty"])) < 0.01)
        print(f"{fy}   {pl:>13,}   {d['loans']:>9,}   {100 * (d['loans'] - pl) / pl:+6.1f}   {n['loans']:>15,}   {100 * (n['loans'] - pl) / pl:+6.1f}  |"
              f"  {pd / 1e9:>12.2f}   {d['gross_approved'] / 1e9:>13.2f}   {100 * (d['gross_approved'] - pd) / pd:+6.1f}")
    years = len([fy for fy in got if fy in ref])
    print(f"{exact} of {3 * years} yearly figures (loans, dollars approved, dollars guaranteed; {years} years) equal SBA's published table to the cent")


if __name__ == "__main__":
    {"recompute": recompute, "published": published}[sys.argv[1]]()
