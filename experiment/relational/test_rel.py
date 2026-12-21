"""Checks the cross-table query builder against the database.

  python3 relational/test_rel.py            all checks
  python3 relational/test_rel.py quick      skip the slow "never changes" sweep

1. The model's claims about the tables hold (keys unique, links many-to-one).
2. Cases: a pick is run through the builder and compared with queries written by hand, one per measure, each going
   straight at its own table. The hand queries are merged here in Python, so they share nothing with the builder's way
   of putting tables side by side.
3. Never changes: a measure gives the same numbers alone as it does next to any other measures. A join that repeats
   rows cannot pass this.
4. Adds up: for sums and counts, the groups add up to the figure with no grouping.
5. Picks that cannot be answered correctly are refused, with the reason.
"""
import itertools, sys

import rel as R

M = R.load_model()
failed = 0
OK = lambda s: {"status": "ok", "filters": [], "period": {"kind": "all"}, "top": None, **s}

# short forms used in the hand-written queries
BR = "JOIN m_client c ON c.id = l.client_id JOIN m_office o ON o.id = c.office_id"            # loan -> client -> branch (drops loans with no client)
BRL = "LEFT JOIN m_client c ON c.id = l.client_id LEFT JOIN m_office o ON o.id = c.office_id"  # the same, keeping loans with no client
RG = BRL + " LEFT JOIN m_office r ON r.id = o.parent_id"
REPAY = "t.transaction_type_enum = 2 AND t.is_reversed = 0"
DUE = "s.principal_amount + s.interest_amount + IFNULL(s.fee_charges_amount, 0) + IFNULL(s.penalty_charges_amount, 0)"
Q3 = "BETWEEN '2026-09-01' AND '2026-11-30'"

CASES = [
 ("active loans and principal by client branch, every branch kept",
  OK({"measures": ["active_loans", "principal_outstanding"], "group_by": ["client_branch"], "keep_empty": True}),
  {"active_loans": "SELECT IFNULL(o.name, '(none)'), COUNT(*) FROM m_loan l %s WHERE l.loan_status_id = 300 GROUP BY 1" % BRL,
   "principal_outstanding": "SELECT IFNULL(o.name, '(none)'), SUM(l.principal_outstanding_derived) FROM m_loan l %s WHERE l.loan_status_id = 300 GROUP BY 1" % BRL},
  {"East Branch 5 (new)": [0, 0]}),
 ("overdue share by client region: arrears table over loan table",
  OK({"measures": ["principal_overdue", "principal_outstanding", "overdue_share"], "group_by": ["client_region"]}),
  {"principal_overdue": "SELECT IFNULL(r.name, '(none)'), SUM(a.principal_overdue_derived) FROM m_loan_arrears_aging a JOIN m_loan l ON l.id = a.loan_id %s WHERE l.loan_status_id = 300 GROUP BY 1" % RG,
   "principal_outstanding": "SELECT IFNULL(r.name, '(none)'), SUM(l.principal_outstanding_derived) FROM m_loan l %s WHERE l.loan_status_id = 300 GROUP BY 1" % RG,
   "overdue_share": lambda v: 100 * v["principal_overdue"] / v["principal_outstanding"] if v["principal_outstanding"] else None}, {}),
 ("collection rate by client branch, last 3 months: transactions over instalments",
  OK({"measures": ["repayments_received", "amount_due", "collection_rate"], "group_by": ["client_branch"], "period": {"kind": "last_n", "unit": "months", "n": 3}}),
  {"repayments_received": "SELECT IFNULL(o.name, '(none)'), SUM(t.amount) FROM m_loan_transaction t JOIN m_loan l ON l.id = t.loan_id %s WHERE %s AND t.transaction_date %s GROUP BY 1" % (BRL, REPAY, Q3),
   "amount_due": "SELECT IFNULL(o.name, '(none)'), SUM(%s) FROM m_loan_repayment_schedule s JOIN m_loan l ON l.id = s.loan_id %s WHERE s.duedate %s GROUP BY 1" % (DUE, BRL, Q3),
   "collection_rate": lambda v: 100 * v["repayments_received"] / v["amount_due"] if v["amount_due"] else None}, {}),
 ("repayments by the branch that took the money",
  OK({"measures": ["repayments_received", "repayment_count"], "group_by": ["taken_at_branch"], "period": {"kind": "last_n", "unit": "months", "n": 3}}),
  {"repayments_received": "SELECT o.name, SUM(t.amount) FROM m_loan_transaction t JOIN m_office o ON o.id = t.office_id WHERE %s AND t.transaction_date %s GROUP BY 1" % (REPAY, Q3),
   "repayment_count": "SELECT o.name, COUNT(*) FROM m_loan_transaction t JOIN m_office o ON o.id = t.office_id WHERE %s AND t.transaction_date %s GROUP BY 1" % (REPAY, Q3)}, {}),
 ("active loans by the officer's branch, not the client's",
  OK({"measures": ["active_loans"], "group_by": ["officer_branch"]}),
  {"active_loans": "SELECT o.name, COUNT(*) FROM m_loan l JOIN m_staff st ON st.id = l.loan_officer_id JOIN m_office o ON o.id = st.office_id WHERE l.loan_status_id = 300 GROUP BY 1"}, {}),
 ("active clients without an active loan, every branch kept: client table minus loan table",
  OK({"measures": ["active_clients", "clients_with_active_loan", "clients_without_active_loan"], "group_by": ["client_branch"], "keep_empty": True}),
  {"active_clients": "SELECT o.name, COUNT(*) FROM m_client c JOIN m_office o ON o.id = c.office_id WHERE c.status_enum = 300 GROUP BY 1",
   "clients_with_active_loan": "SELECT o.name, COUNT(*) FROM m_client c JOIN m_office o ON o.id = c.office_id WHERE EXISTS (SELECT 1 FROM m_loan l WHERE l.client_id = c.id AND l.loan_status_id = 300) GROUP BY 1",
   "clients_without_active_loan": lambda v: v["active_clients"] - v["clients_with_active_loan"]},
  {"East Branch 5 (new)": [0, 0, 0], "(none)": [0, 0, 0]}),
 ("loans and principal paid out by month, last 6 months",
  OK({"measures": ["loans_disbursed", "amount_disbursed"], "group_by": ["month"], "period": {"kind": "last_n", "unit": "months", "n": 6}}),
  {"loans_disbursed": "SELECT DATE_FORMAT(disbursedon_date, '%Y-%m'), COUNT(*) FROM m_loan WHERE disbursedon_date BETWEEN '2026-06-01' AND '2026-11-30' GROUP BY 1",
   "amount_disbursed": "SELECT DATE_FORMAT(disbursedon_date, '%Y-%m'), SUM(principal_disbursed_derived) FROM m_loan WHERE disbursedon_date BETWEEN '2026-06-01' AND '2026-11-30' GROUP BY 1"}, {}),
 ("loans paid out by product and borrower type",
  OK({"measures": ["loans_disbursed"], "group_by": ["product", "borrower_type"], "period": {"kind": "calendar_years", "from": 2026, "to": 2026}}),
  {"loans_disbursed": "SELECT p.name, IF(l.loan_type_enum = 1, 'Client', 'Group'), COUNT(*) FROM m_loan l JOIN m_product_loan p ON p.id = l.product_id WHERE l.disbursedon_date BETWEEN '2026-01-01' AND '2026-12-01' GROUP BY 1, 2"}, {}),
 ("principal overdue by officer, one region only",
  OK({"measures": ["principal_overdue", "loans_in_arrears"], "group_by": ["officer"], "filters": [{"field": "client_region", "op": "is", "values": ["North Region"]}]}),
  {"principal_overdue": "SELECT st.display_name, SUM(a.principal_overdue_derived) FROM m_loan_arrears_aging a JOIN m_loan l ON l.id = a.loan_id JOIN m_staff st ON st.id = l.loan_officer_id %s WHERE l.loan_status_id = 300 AND o.parent_id = 2 GROUP BY 1" % BR,
   "loans_in_arrears": "SELECT st.display_name, COUNT(*) FROM m_loan_arrears_aging a JOIN m_loan l ON l.id = a.loan_id JOIN m_staff st ON st.id = l.loan_officer_id %s WHERE l.loan_status_id = 300 AND o.parent_id = 2 GROUP BY 1" % BR}, {}),
 ("active loans by product, everything except one region (loans with no client stay in)",
  OK({"measures": ["active_loans"], "group_by": ["product"], "filters": [{"field": "client_region", "op": "is_not", "values": ["North Region"]}]}),
  {"active_loans": "SELECT p.name, COUNT(*) FROM m_loan l JOIN m_product_loan p ON p.id = l.product_id WHERE l.loan_status_id = 300 AND NOT EXISTS (SELECT 1 FROM m_client c JOIN m_office o ON o.id = c.office_id WHERE c.id = l.client_id AND o.parent_id = 2) GROUP BY 1"}, {}),
 ("one row from five tables, last month",
  OK({"measures": ["active_clients", "active_loans", "principal_overdue", "amount_due", "repayments_received", "collection_rate"], "group_by": [], "period": {"kind": "last_n", "unit": "months", "n": 1}}),
  {"active_clients": "SELECT COUNT(*) FROM m_client WHERE status_enum = 300",
   "active_loans": "SELECT COUNT(*) FROM m_loan WHERE loan_status_id = 300",
   "principal_overdue": "SELECT SUM(a.principal_overdue_derived) FROM m_loan_arrears_aging a WHERE (SELECT loan_status_id FROM m_loan WHERE id = a.loan_id) = 300",
   "amount_due": "SELECT SUM(%s) FROM m_loan_repayment_schedule s WHERE s.duedate BETWEEN '2026-11-01' AND '2026-11-30'" % DUE,
   "repayments_received": "SELECT SUM(t.amount) FROM m_loan_transaction t WHERE %s AND t.transaction_date BETWEEN '2026-11-01' AND '2026-11-30'" % REPAY,
   "collection_rate": lambda v: 100 * v["repayments_received"] / v["amount_due"]}, {}),
 ("reversed entries next to real repayments, by month",
  OK({"measures": ["reversed_entries", "repayment_count"], "group_by": ["month"], "period": {"kind": "months", "from": "2026-09", "to": "2026-11"}}),
  {"reversed_entries": "SELECT DATE_FORMAT(transaction_date, '%Y-%m'), COUNT(*) FROM m_loan_transaction WHERE is_reversed = 1 AND transaction_date " + Q3 + " GROUP BY 1",
   "repayment_count": "SELECT DATE_FORMAT(t.transaction_date, '%Y-%m'), COUNT(*) FROM m_loan_transaction t WHERE " + REPAY + " AND t.transaction_date " + Q3 + " GROUP BY 1"}, {}),
 ("instalments due and still unpaid by region",
  OK({"measures": ["instalments_due", "instalments_unpaid"], "group_by": ["client_region"], "period": {"kind": "months", "from": "2026-06", "to": "2026-08"}}),
  {"instalments_due": "SELECT IFNULL(r.name, '(none)'), COUNT(*) FROM m_loan_repayment_schedule s JOIN m_loan l ON l.id = s.loan_id %s WHERE s.duedate BETWEEN '2026-06-01' AND '2026-08-31' GROUP BY 1" % RG,
   "instalments_unpaid": "SELECT IFNULL(r.name, '(none)'), COUNT(*) FROM m_loan_repayment_schedule s JOIN m_loan l ON l.id = s.loan_id %s WHERE s.duedate BETWEEN '2026-06-01' AND '2026-08-31' AND s.completed_derived = 0 GROUP BY 1" % RG}, {}),
 ("principal outstanding per borrowing client by branch",
  OK({"measures": ["outstanding_per_borrowing_client"], "group_by": ["client_branch"]}),
  {"principal_outstanding": "SELECT IFNULL(o.name, '(none)'), SUM(l.principal_outstanding_derived) FROM m_loan l %s WHERE l.loan_status_id = 300 GROUP BY 1" % BRL,
   "clients_with_active_loan": "SELECT IFNULL(o.name, '(none)'), COUNT(DISTINCT l.client_id) FROM m_loan l %s WHERE l.loan_status_id = 300 GROUP BY 1" % BRL,
   "outstanding_per_borrowing_client": lambda v: v["principal_outstanding"] / v["clients_with_active_loan"] if v["clients_with_active_loan"] else None}, {}),
 ("write-offs in 2026 by the officer's branch",
  OK({"measures": ["loans_written_off", "principal_written_off"], "group_by": ["officer_branch"], "period": {"kind": "calendar_years", "from": 2026, "to": 2026}}),
  {"loans_written_off": "SELECT o.name, COUNT(*) FROM m_loan l JOIN m_staff st ON st.id = l.loan_officer_id JOIN m_office o ON o.id = st.office_id WHERE l.loan_status_id = 601 AND l.writtenoffon_date BETWEEN '2026-01-01' AND '2026-12-01' GROUP BY 1",
   "principal_written_off": "SELECT o.name, SUM(l.principal_writtenoff_derived) FROM m_loan l JOIN m_staff st ON st.id = l.loan_officer_id JOIN m_office o ON o.id = st.office_id WHERE l.loan_status_id = 601 AND l.writtenoffon_date BETWEEN '2026-01-01' AND '2026-12-01' GROUP BY 1"}, {}),
 ("client records by status",
  OK({"measures": ["clients"], "group_by": ["client_status"]}),
  {"clients": "SELECT ELT(FIELD(status_enum, 100, 300, 600), 'Applicant', 'Active', 'Closed'), COUNT(*) FROM m_client GROUP BY 1"}, {}),
 ("active loans by lending group, loans outside a group shown as (none)",
  OK({"measures": ["active_loans"], "group_by": ["lending_group"]}),
  {"active_loans": "SELECT IFNULL((SELECT display_name FROM m_group g WHERE g.id = l.group_id), '(none)'), COUNT(*) FROM m_loan l WHERE l.loan_status_id = 300 GROUP BY 1"}, {}),
 ("share of active loans in arrears by product",
  OK({"measures": ["loans_in_arrears_share"], "group_by": ["product"]}),
  {"loans_in_arrears": "SELECT p.name, COUNT(*) FROM m_loan l JOIN m_product_loan p ON p.id = l.product_id WHERE l.loan_status_id = 300 AND l.id IN (SELECT loan_id FROM m_loan_arrears_aging) GROUP BY 1",
   "active_loans": "SELECT p.name, COUNT(*) FROM m_loan l JOIN m_product_loan p ON p.id = l.product_id WHERE l.loan_status_id = 300 GROUP BY 1",
   "loans_in_arrears_share": lambda v: 100 * v["loans_in_arrears"] / v["active_loans"]}, {}),
 ("total overdue by branch and product",
  OK({"measures": ["total_overdue"], "group_by": ["client_branch", "product"]}),
  {"total_overdue": "SELECT IFNULL(o.name, '(none)'), p.name, SUM(a.total_overdue_derived) FROM m_loan_arrears_aging a JOIN m_loan l ON l.id = a.loan_id JOIN m_product_loan p ON p.id = l.product_id %s WHERE l.loan_status_id = 300 GROUP BY 1, 2" % BRL}, {}),
 ("applications waiting by officer, officers with none kept",
  OK({"measures": ["applications_waiting"], "group_by": ["officer"], "keep_empty": True}),
  {"applications_waiting": "SELECT st.display_name, (SELECT COUNT(*) FROM m_loan l WHERE l.loan_officer_id = st.id AND l.loan_status_id IN (100, 200)) FROM m_staff st"}, {}),
 ("what falls due in 2026, stopping at today even though the schedule runs on",
  OK({"measures": ["amount_due", "instalments_due"], "group_by": [], "period": {"kind": "calendar_years", "from": 2026, "to": 2026}}),
  {"amount_due": "SELECT SUM(%s) FROM m_loan_repayment_schedule s WHERE s.duedate BETWEEN '2026-01-01' AND '2026-12-01'" % DUE,
   "instalments_due": "SELECT COUNT(*) FROM m_loan_repayment_schedule s WHERE s.duedate BETWEEN '2026-01-01' AND '2026-12-01'"}, {}),
 ("top 3 branches by principal overdue",
  OK({"measures": ["principal_overdue"], "group_by": ["client_branch"], "top": {"n": 3, "order": "highest"}}),
  {"principal_overdue": "SELECT IFNULL(o.name, '(none)'), SUM(a.principal_overdue_derived) FROM m_loan_arrears_aging a JOIN m_loan l ON l.id = a.loan_id %s WHERE l.loan_status_id = 300 GROUP BY 1 ORDER BY 2 DESC LIMIT 3" % BRL}, {}),
]

REFUSED = [
 ("what fell due, split by where payments were taken", OK({"measures": ["amount_due"], "group_by": ["taken_at_branch"]}), "no way is agreed"),
 ("clients split by loan officer", OK({"measures": ["clients"], "group_by": ["officer"]}), "no way is agreed"),
 ("anything split by group membership (a client can be in two)", OK({"measures": ["active_clients"], "group_by": ["member_of_group"]}), "would repeat rows"),
 ("a figure as of today asked for a period", OK({"measures": ["active_loans"], "group_by": [], "period": {"kind": "last_n", "unit": "months", "n": 3}}), "as of today"),
 ("a figure as of today split by month", OK({"measures": ["principal_overdue"], "group_by": ["month"]}), "has no date"),
 ("a measure that is not in the model", OK({"measures": ["profit"], "group_by": []}), "not in the list"),
 ("a filter value that is not stored", OK({"measures": ["active_loans"], "group_by": [], "filters": [{"field": "product", "op": "is", "values": ["Car Loan"]}]}), "not stored"),
 ("keep every value, with two group fields", OK({"measures": ["active_loans"], "group_by": ["product", "officer"], "keep_empty": True}), "keep_empty"),
]


def num(x):
    return None if x in ("NULL", None) else round(float(x), 4)


def report(name, ok, detail=""):
    global failed
    failed += not ok
    print("%-86s %s" % (name[:86], "ok" if ok else "FAILED " + detail))


def by_hand(pick, hand, extra):
    """{labels: [values]} from the hand-written queries, merged here."""
    k = len(pick["group_by"]); got = {}
    for m, sql in hand.items():
        if callable(sql):
            continue
        for row in R.db(sql):
            got.setdefault(tuple(row[:k]), {})[m] = num(row[k])
    out = {}
    for labels, vals in got.items():
        v = {m: vals.get(m) or 0 for m in hand if not callable(hand[m])}
        for m, f in hand.items():
            if callable(f):
                r = f(v); v[m] = None if r is None else round(r, 4)
        out[labels] = [v[m] for m in pick["measures"]]
    for label, vals in extra.items():
        out.setdefault((label,), vals)
    return out


def main(quick):
    lines, wrong = R.verify(M)
    report("1. the model's claims about the tables: %d checked" % len(lines), wrong == 0)

    for name, pick, hand, extra in CASES:
        bad = R.check(pick, M)
        if bad:
            report("2. " + name, False, "refused: " + "; ".join(bad)); continue
        k = len(pick["group_by"])
        got = {tuple(r[:k]): [num(x) for x in r[k:]] for r in R.db(R.assemble(pick, M))}
        want = by_hand(pick, hand, extra)
        if pick.get("top"):
            want = {l: v for l, v in want.items() if l in got} if set(got) <= set(want) and len(got) == pick["top"]["n"] else want
        same = set(got) == set(want) and all(
            all((a is None and b is None) or (a is not None and b is not None and abs(a - b) < 0.001) for a, b in zip(got[l], want[l])) for l in got)
        diff = ""
        if not same:
            miss = sorted(set(want) ^ set(got))[:3]
            off = [(l, got[l], want[l]) for l in got if l in want and got[l] != want[l]][:2]
            diff = "rows only on one side: %s; different: %s" % (miss, off)
        report("2. %s (%d rows)" % (name, len(got)), same, diff)

    for name, pick, why in REFUSED:
        bad = R.check(pick, M)
        report("5. refused: " + name, bool(bad) and any(why in b for b in bad), "got %r" % (bad,))

    if quick:
        print("\n(skipped the never-changes sweep)")
    else:
        sweep()
    print("\n%s" % ("all passed" if not failed else "%d FAILED" % failed))
    sys.exit(1 if failed else 0)


def sweep():
    """Checks 3 and 4, over every measure and every field it can be split by."""
    bases = [n for n, m in M["measures"].items() if "formula" not in m]
    fields = [f for f in M["fields"] if f != "member_of_group"]
    period = {"kind": "calendar_years", "from": 2026, "to": 2026}
    alone, compared, added, bad3, bad4 = {}, 0, 0, [], []
    for g in [None] + fields:
        gb = [g] if g else []
        can = [m for m in bases if not R.check(OK({"measures": [m], "group_by": gb, "period": period if M["measures"][m].get("date") else {"kind": "all"}}), M)]
        for m in can:
            p = period if M["measures"][m].get("date") else {"kind": "all"}
            alone[g, m] = {tuple(r[:len(gb)]): num(r[-1]) for r in R.db(R.assemble(OK({"measures": [m], "group_by": gb, "period": p}), M))}
        # next to other measures: every measure appears with every other at least once, in sets of up to six from different tables
        dated = [m for m in can if M["measures"][m].get("date")]
        order = sorted(can, key=lambda m: (M["measures"][m]["table"], m))
        sets = set()
        for shift in range(1, len(order)):
            for i in range(len(order)):
                sets.add(tuple(sorted({order[i], order[(i + shift) % len(order)]})))
        todo = sorted(s for s in sets if len(s) == 2)
        while todo:
            chunk, rest = [], []
            for pair in todo:
                if len(set(chunk) | set(pair)) <= R.MAX_MEASURES:
                    chunk = list(dict.fromkeys(chunk + list(pair)))
                else:
                    rest.append(pair)
            todo = [p for p in rest if not set(p) <= set(chunk)]
            if g and "time" in M["fields"][g] and not all(m in dated for m in chunk):
                continue
            p = period if any(m in dated for m in chunk) else {"kind": "all"}
            rows = R.db(R.assemble(OK({"measures": chunk, "group_by": gb, "period": p}), M))
            for j, m in enumerate(chunk):
                together = {tuple(r[:len(gb)]): num(r[len(gb) + j]) for r in rows}
                compared += 1
                want = alone[g, m]
                if any(abs((together.get(l) or 0) - (v or 0)) > 0.001 for l, v in want.items()) or any((v or 0) != 0 for l, v in together.items() if l not in want):
                    bad3.append((g, m, chunk))
        if g and "time" not in M["fields"][g]:
            for m in can:
                if M["measures"][m]["agg"] in ("sum", "count"):
                    added += 1
                    if abs(sum(v or 0 for v in alone[g, m].values()) - (alone[None, m][()] or 0)) > 0.01:
                        bad4.append((g, m))
    report("3. never changes: %d measure-and-grouping results equal next to other measures" % compared, not bad3, str(bad3[:3]))
    report("4. adds up: %d grouped sums and counts equal the ungrouped figure" % added, not bad4, str(bad4[:3]))


if __name__ == "__main__":
    main(len(sys.argv) > 1 and sys.argv[1] == "quick")
