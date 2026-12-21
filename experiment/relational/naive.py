"""What goes wrong without the rule "add up each table first": the query a person would naturally write, one SELECT
joining every table, next to the builder's answer for the same question.

  python3 relational/naive.py
"""
import rel as R

NAIVE = """SELECT r.name,
       COUNT(l.id)                          AS active_loans,
       SUM(l.principal_outstanding_derived) AS principal_outstanding,
       SUM(a.principal_overdue_derived)     AS principal_overdue,
       SUM(CASE WHEN t.transaction_type_enum = 2 AND t.is_reversed = 0 THEN t.amount END) AS repayments_received
FROM m_loan l
JOIN m_client c ON c.id = l.client_id
JOIN m_office o ON o.id = c.office_id
JOIN m_office r ON r.id = o.parent_id
LEFT JOIN m_loan_arrears_aging a ON a.loan_id = l.id
LEFT JOIN m_loan_transaction t ON t.loan_id = l.id AND t.transaction_date BETWEEN '2026-01-01' AND '2026-12-01'
WHERE l.loan_status_id = 300
GROUP BY r.name ORDER BY r.name"""

PICK = {"status": "ok", "measures": ["active_loans", "principal_outstanding", "principal_overdue", "repayments_received"],
        "group_by": ["client_region"], "filters": [{"field": "loan_status", "op": "is", "values": ["Active"]}],
        "period": {"kind": "calendar_years", "from": 2026, "to": 2026}, "top": None}

if __name__ == "__main__":
    m = R.load_model()
    right = {r[0]: [float(x) for x in r[1:]] for r in R.run(PICK, m)}
    names = PICK["measures"]
    print("%-14s %-24s %16s %16s %8s" % ("region", "measure", "one big join", "builder", "times"))
    for row in R.db(NAIVE):
        for n, a, b in zip(names, row[1:], right[row[0]]):
            a = float(a)
            print("%-14s %-24s %16s %16s %8s" % (row[0], n, format(round(a), ","), format(round(b), ","), "%.1fx" % (a / b) if b else ""))
    lost = right.get(R.NONE)
    if lost:
        print("\nThe one big join also drops the %s active loans that have no client (loans to a group itself)." % format(round(lost[0]), ","))
