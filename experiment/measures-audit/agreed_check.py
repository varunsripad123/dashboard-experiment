#!/usr/bin/env python3
"""Step 4 checks on the agreed measures (agreed/measures.json) and the two dashboards built on them.

  python3 agreed_check.py agree      the two dashboards give the same totals per currency, on both loan books,
                                     and reproduce the two Fineract "portfolio at risk" figures under separate names
  python3 agreed_check.py mistakes   puts each disagreement found in Fineract's reports back into the agreed
                                     files, one at a time, and shows whether the tests notice
Run with the experiment's Python (needs the stage 1 tools)."""
import os, sys, json, shutil, tempfile, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
AGREED = os.path.join(HERE, "agreed")
ENV = dict(os.environ, DASH_MEASURES=os.path.join(AGREED, "measures.json"), DASH_SCHEMA_FILE=os.path.join(HERE, "db", "schema.sql"),
           DASH_SCRATCH_DB="fin_audit_test")
os.environ.update(ENV)
sys.path.insert(0, os.path.join(HERE, "..", "stage1"))
import dash
DASHBOARDS = ("portfolio-by-office", "portfolio-by-group")
ADDABLE = ("Active Loans", "Amount Approved", "Amount Disbursed", "Principal Outstanding", "Loans in Arrears", "Principal Overdue", "Balance at Risk (28 days)")


def totals(name, db):
    head, rows = dash.run(os.path.join(AGREED, "dashboards", name, "v1.0", "query.sql"), {}, db)
    out = {}
    for r in rows:
        r = dict(zip(head, r))
        for c in ADDABLE:
            out[(r["Currency"], c)] = round(out.get((r["Currency"], c), 0) + float(r[c]), 2)
    return out


def agree():
    bad = 0
    for db in ("fin_audit_a", "fin_audit_b"):
        a, b = totals(DASHBOARDS[0], db), totals(DASHBOARDS[1], db)
        same = sum(a[k] == b[k] for k in a)
        bad += same != len(a) or a.keys() != b.keys()
        print(f"{db}: by office and by group give the same total for {same} of {len(a)} currency totals")
        direct = dash.mysql("SELECT l.currency_code, COUNT(*), SUM(l.principal_disbursed_derived), SUM(l.principal_outstanding_derived), "
                            "(SELECT COUNT(*) FROM m_loan_arrears_aging a JOIN m_loan x ON x.id = a.loan_id WHERE x.loan_status_id = 300 AND x.currency_code = l.currency_code) "
                            "FROM m_loan l WHERE l.loan_status_id = 300 GROUP BY 1;", db).strip().split("\n")[1:]
        ok = 0
        for line in direct:
            cur, n, dis, out, arr = line.split("\t")
            ok += all(abs(a[(cur, c)] - float(v)) < 0.005 for c, v in (("Active Loans", n), ("Amount Disbursed", dis), ("Principal Outstanding", out), ("Loans in Arrears", arr)))
        bad += ok != len(direct)
        print(f"{db}: totals equal a direct count on the loan table for {ok} of {len(direct)} currencies")
    t = totals(DASHBOARDS[1], "fin_audit_a")
    share = round(100 * t[("USD", "Principal Overdue")] / t[("USD", "Principal Outstanding")], 2)
    par = round(100 * t[("USD", "Balance at Risk (28 days)")] / t[("USD", "Principal Outstanding")], 2)
    found = {f["number"]: f for f in json.load(open(os.path.join(HERE, "results", "compare_A.json")))}
    want = [r["value"] for r in found["Portfolio at risk %, US dollar loans"]["readings"]]
    print(f"fin_audit_a, US dollar: Overdue Share % = {share}, Portfolio at Risk % (28 days) = {par}; Fineract's two reports print {want[0]} and {want[1]}")
    bad += [share, par] != want
    return bad


MISTAKES = [
    ("amount disbursed adds up the amount approved (as in Funds Disbursed Between Dates)", "measure", "amount_disbursed", "COALESCE(SUM(l.principal_amount), 0)"),
    ("portfolio at risk uses overdue instalments, not the whole balance (as in Portfolio at Risk)", "measure", "balance_at_risk_28",
     "COALESCE(SUM(IF(DATEDIFF(CURDATE(), a.overdue_since_date_derived) > 28, a.principal_overdue_derived, 0)), 0)"),
    ("at risk from day 28, not after day 28", "measure", "balance_at_risk_28",
     "COALESCE(SUM(IF(DATEDIFF(CURDATE(), a.overdue_since_date_derived) >= 28, l.principal_outstanding_derived, 0)), 0)"),
    ("borrowers counts clients only (as in ProgramStats)", "measure", "borrowers", "COUNT(DISTINCT l.client_id)"),
    ("no check that the loan is active (as in GroupSummaryAmounts)", "query", "WHERE l.loan_status_id = 300\n", ""),
    ("currencies added together (as in TxnRunningBalances)", "query", "GROUP BY", None),
    ("a dashboard writes its own formula for a shared number", "query", "{{principal_outstanding}} AS", "SUM(l.principal_outstanding_derived) AS"),
]


def mistakes():
    caught = 0
    for text, where, target, new in MISTAKES:
        tmp = tempfile.mkdtemp()
        shutil.copytree(AGREED, os.path.join(tmp, "agreed"))
        results = []
        if where == "measure":
            p = os.path.join(tmp, "agreed", "measures.json"); m = json.load(open(p))
            for x in m["measures"]:
                if x["name"] == target: x["sql"] = new
            json.dump(m, open(p, "w"))
        for d in DASHBOARDS:
            q = os.path.join(tmp, "agreed", "dashboards", d, "v1.0", "query.sql")
            if where == "query":
                s = open(q).read()
                if new is None:   # drop the currency from the grouping, keep one currency label
                    s = s.replace("  l.currency_code AS `Currency`", "  MIN(l.currency_code) AS `Currency`").replace(", l.currency_code\nORDER", "\nORDER").replace(", l.currency_code\n", "\n")
                else:
                    assert target in s; s = s.replace(target, new)
                open(q, "w").write(s)
            p = subprocess.run([sys.executable, os.path.join(HERE, "..", "stage1", "dash.py"), "check", os.path.dirname(q)],
                               capture_output=True, text=True, env=dict(ENV, DASH_MEASURES=os.path.join(tmp, "agreed", "measures.json")))
            fails = sum(l.startswith("FAIL") for l in p.stdout.split("\n"))
            results.append(fails)
        shutil.rmtree(tmp)
        caught += all(results)
        print(("caught  " if all(results) else "MISSED  ") + text + f"  (failing checks per dashboard: {results})")
    print(f"{caught} of {len(MISTAKES)} caught before anything is shown")
    return caught != len(MISTAKES)


if __name__ == "__main__":
    sys.exit({"agree": agree, "mistakes": mistakes}[sys.argv[1]]())
