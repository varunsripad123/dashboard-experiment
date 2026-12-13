#!/usr/bin/env python3
"""Sanity check on the comparison itself: put one deliberate mistake at a time into an extracted query and see
(a) whether its output on the made-up data stops matching the untouched runs, and
(b) how many of each run's tests notice.        python3 mutants.py
"""
import json, os, shutil, subprocess, sys, tempfile
import compare
from compare import HERE, STAGE1, RUNS, WINDOWS, DASHBOARDS, DB, folder, dash

BASE = "run-2"   # the mistakes are made in a copy of this run's queries
MISTAKES = {
    "dgs-invoices": [
        ("window includes the boundary instant (> becomes >=)", "inv.UPDATED_DATE > CURDATE()", "inv.UPDATED_DATE >= CURDATE()"),
        ("window measured from the current time, not midnight", "inv.UPDATED_DATE > CURDATE()", "inv.UPDATED_DATE > NOW()"),
        ("contract also matched on release number", "con.DEPT_NBR_PRFX = 'DGS'", "con.DEPT_NBR_PRFX = 'DGS' AND con.RELEASE_NBR = inv.RELEASE_NBR"),
        ("contracts of any agency accepted", "AND con.DEPT_NBR_PRFX = 'DGS'", ""),
        ("invoice with a missing vendor is kept", "  JOIN VENDOR ven", "  LEFT JOIN VENDOR ven"),
        ("invoice with no status treated as open", "(inv.INVOICE_STATUS NOT IN ('4IP', '4IC')", "(inv.INVOICE_STATUS IS NULL OR inv.INVOICE_STATUS NOT IN ('4IP', '4IC')"),
        ("cancelled invoices always shown", "NOT IN ('4IP', '4IC')", "NOT IN ('4IP')"),
        ("status swap not applied to the invoice number column", "IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY i.invoice_nbr), i.invoice_nbr)", "i.invoice_nbr"),
        ("status swap ignores upper and lower case", "s.code = BINARY i.status", "s.code = i.status"),
        ("PO type decided by a contract being found, not by its end date", "IF(i.contract_end_date IS NULL", "IF(i.contract_release IS NULL"),
        ("agency filter on the purchase order dropped", "WHERE po.DEPT_NBR_PREFIX_REF = 'DGS'\n", "WHERE 1 = 1\n"),
    ],
    "dgs-receipt-queue": [
        ("window includes the boundary instant (> becomes >=)", "q.modified_date > CURDATE()", "q.modified_date >= CURDATE()"),
        ("window measured from the current time, not midnight", "q.modified_date > CURDATE()", "q.modified_date > NOW()"),
        ("one row per receipt even when approvers tie", "RANK() OVER", "ROW_NUMBER() OVER"),
        ("first approval step shown instead of the last", "ORDER BY a.ORDER_SEQUENCE DESC", "ORDER BY a.ORDER_SEQUENCE ASC"),
        ("receipt with a missing location is kept", "  JOIN LOCATION l", "  LEFT JOIN LOCATION l"),
        ("receipt with no approver is kept", "  JOIN RECEIPT_ROUTING a", "  LEFT JOIN RECEIPT_ROUTING a"),
        ("unknown status treated as waiting", "q.status IN ('5CR', '5CRT', '5CI')", "q.status <> '5CA'"),
        ("agency filter dropped", "  AND q.agency = 'DGS'\n", ""),
        ("status swap not applied to the description column", "IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY q.description), q.description)", "q.description"),
    ],
}


def tests_failing(run, d, query_text):
    tmp = tempfile.mkdtemp()
    shutil.copy(os.path.join(folder(run, d), "tests.json"), tmp)
    open(os.path.join(tmp, "query.sql"), "w").write(query_text)
    spec, own = json.load(open(os.path.join(folder(BASE, d), "spec.json"))), json.load(open(os.path.join(folder(run, d), "spec.json")))
    spec["layout"]["row_key"] = own["layout"]["row_key"]
    json.dump(spec, open(os.path.join(tmp, "spec.json"), "w"))
    out = subprocess.run([sys.executable, os.path.join(STAGE1, "dash.py"), "check", tmp], capture_output=True, text=True).stdout
    shutil.rmtree(tmp)
    return sum(l.startswith("FAIL") for l in out.split("\n"))


caught_by_data = total = 0
caught_by_tests = {r: 0 for r in RUNS}
for d, mistakes in MISTAKES.items():
    original = open(os.path.join(folder(BASE, d), "query.sql")).read()
    good = {w: compare.output(BASE, d, w) for w in WINDOWS}
    print(f"--- {d}")
    for name, old, new in mistakes:
        assert original.count(old) == 1, name
        text = original.replace(old, new)
        tmp = tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False); tmp.write(text); tmp.close()
        differs = sum(not compare.diff(good[w], dash.run(tmp.name, {DASHBOARDS[d]: w}, DB))[0] for w in WINDOWS)
        os.unlink(tmp.name)
        fails = {r: tests_failing(r, d, text) for r in RUNS}
        total += 1; caught_by_data += differs > 0
        for r in RUNS: caught_by_tests[r] += fails[r] > 0
        print(f"  {name}\n      output differs on {differs} of {len(WINDOWS)} inputs; tests failing: " + ", ".join(f"{r} {n}" for r, n in fails.items()))
print(f"\n{total} deliberate mistakes. Caught by comparing output on the made-up data: {caught_by_data}. "
      + "Caught by tests: " + ", ".join(f"{r} {n}" for r, n in caught_by_tests.items()))
