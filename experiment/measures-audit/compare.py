#!/usr/bin/env python3
"""Step 3: puts side by side what different Fineract reports print for the same number, on the same loans.

Which columns count as "the same number" is a judgement (made by the AI from the column names and formulas in
extracted/columns.json, then checked here by running the reports). Each claim below names the report, the
column and how it is totalled, so a person can disagree with any line of it.

Every difference is then explained by a direct count on the data ("because"), and the explanation has to
add up exactly or the script says so.

Usage: python3 compare.py [A|B]        (run run_reports.py first)"""
import os, sys, csv, json
from run_reports import mysql, BOOKS, SESSION

HERE = os.path.dirname(os.path.abspath(__file__))
BOOK = sys.argv[1] if len(sys.argv) > 1 else "A"
SYMBOL = {"USD": "$", "KES": "KSh"}
NAME = {"USD": "US Dollar", "KES": "Kenyan Shilling"}


def table(prefix):
    f = [x for x in os.listdir(os.path.join(HERE, "results", BOOK)) if x.startswith(prefix)][0]
    rows = list(csv.reader(open(os.path.join(HERE, "results", BOOK, f)), delimiter="\t", quoting=csv.QUOTE_NONE))
    return [dict(zip(rows[0], r)) for r in rows[1:]]


def total(prefix, column, where=lambda r: True):
    return round(sum(float(r[column]) for r in table(prefix) if where(r) and r[column] != "NULL"), 2)


def one(prefix, column, where=lambda r: True):
    rows = [r for r in table(prefix) if where(r)]
    assert len(rows) == 1, (prefix, column, len(rows))
    return float(rows[0][column])


def sql(q):
    code, out, err = mysql(SESSION + q, BOOKS[BOOK])
    assert code == 0, err
    v = out.strip().split("\n")[-1]
    return round(float(v), 2)


def cur(code, col="Currency"):
    return lambda r: r[col] in (SYMBOL[code], NAME[code])


ACTIVE = "m_loan l WHERE l.loan_status_id = 300"
found = []


def number(title, readings, because, slip=False):
    """readings: (report, column as printed, value). because: (text, amount that should explain a gap, the gap)."""
    values = sorted({v for _, _, v in readings})
    found.append({"slip_in_one_report": slip, "number": title, "readings": [{"report": a, "column": b, "value": v} for a, b, v in readings],
                  "different_values": len(values), "because": [{"text": t, "adds_up": abs(x - y) < 0.005} for t, x, y in because]})
    print(f"\n{title}")
    for a, b, v in readings:
        print(f"    {v:>16,.2f}   {a}  [{b}]")
    print("  -> one report, wrong on its own" if slip else f"  -> {len(values)} different value(s)" if len(values) > 1 else "  -> all agree")
    for t, x, y in because:
        print(f"     because: {t}  ({'adds up' if abs(x - y) < 0.005 else f'DOES NOT ADD UP: {x} vs {y}'})")


C = "USD"
usd = f"l.currency_code = '{C}'"

# 1 ---------------------------------------------------------------------------------------------------------------
par_a = one("015", "Portfolio at Risk %", cur(C))
par_b = one("114", "portfolioAtRiskPC", cur(C))
number("Portfolio at risk %, US dollar loans", [
    ("Portfolio at Risk", "Portfolio at Risk %", par_a),
    ("ProgramStats", "portfolioAtRiskPC", par_b)], [
    ("the first is overdue instalments / outstanding principal",
     sql(f"SELECT ROUND(100 * SUM(a.principal_overdue_derived) / SUM(l.principal_outstanding_derived), 2) FROM m_loan l JOIN m_client c ON c.id = l.client_id "
         f"LEFT JOIN m_loan_arrears_aging a ON a.loan_id = l.id WHERE l.loan_status_id = 300 AND {usd}"), par_a),
    ("the second is the whole balance of loans more than 28 days late / outstanding principal",
     sql(f"SELECT ROUND(100 * SUM(IF(DATEDIFF(CURDATE(), a.overdue_since_date_derived) > 28, l.principal_outstanding_derived, 0)) / SUM(l.principal_outstanding_derived), 2) "
         f"FROM m_loan l LEFT JOIN m_loan_arrears_aging a ON a.loan_id = l.id WHERE l.loan_status_id = 300 AND l.group_id = 1 AND l.client_id IS NOT NULL AND {usd}"), par_b)])

# 2 ---------------------------------------------------------------------------------------------------------------
d_active = total("011", "Total Loans Disbursed", cur(C))
d_prog = one("114", "disbursedAmount", cur(C))
d_group = one("097", "totalDisbursedAmount", cur(C, "currency"))
d_funds = total("020", "disbursed_amount", cur(C))
number("Amount disbursed, US dollar loans", [
    ("Active Loans - Summary", "Total Loans Disbursed", d_active),
    ("ProgramStats", "disbursedAmount", d_prog),
    ("GroupSummaryAmounts", "totalDisbursedAmount", d_group),
    ("Funds Disbursed Between Dates Summary (all dates)", "disbursed_amount", d_funds)], [
    ("GroupSummaryAmounts also counts loans that are closed, written off or overpaid",
     sql(f"SELECT SUM(l.principal_disbursed_derived) FROM m_loan l WHERE l.group_id = 1 AND l.loan_status_id IN (600, 601, 700) AND {usd}"),
     d_group - sql(f"SELECT SUM(l.principal_disbursed_derived) FROM m_loan l WHERE l.group_id = 1 AND l.loan_status_id = 300 AND {usd}")),
    ("Funds Disbursed adds up the amount approved, not the amount paid out; the gap is the part of part-disbursed loans not yet paid out",
     sql(f"SELECT SUM(l.principal_amount - l.principal_disbursed_derived) FROM m_loan l WHERE l.client_id IS NOT NULL AND l.disbursedon_date IS NOT NULL AND {usd}"),
     d_funds - sql(f"SELECT SUM(l.principal_disbursed_derived) FROM m_loan l WHERE l.client_id IS NOT NULL AND l.disbursedon_date IS NOT NULL AND {usd}"))])

# 3 ---------------------------------------------------------------------------------------------------------------
n_summary = total("011", "No. of Loans in Arrears")
n_counts = one("096", "overdueLoans")
n_amounts = total("097", "overdueLoans")
n_detail = float(len(table("052")))
n_aging = total("061", "No Of Loans", lambda r: r["Days In Arrears"] != "On Schedule")
number("Number of loans in arrears, all currencies", [
    ("Active Loans - Summary", "No. of Loans in Arrears", n_summary),
    ("Aging Detail", "rows listed", n_detail),
    ("Aging Summary (Arrears in Months)", "No Of Loans, all bands but On Schedule", n_aging),
    ("GroupSummaryCounts", "overdueLoans", n_counts),
    ("GroupSummaryAmounts", "overdueLoans", n_amounts)], [
    ("the office reports leave out loans made to a group with no client",
     sql("SELECT COUNT(*) FROM m_loan l JOIN m_loan_arrears_aging a ON a.loan_id = l.id WHERE l.loan_status_id = 300 AND l.client_id IS NULL"),
     n_counts - sql("SELECT COUNT(*) FROM m_loan l JOIN m_loan_arrears_aging a ON a.loan_id = l.id WHERE l.loan_status_id = 300 AND l.client_id IS NOT NULL AND l.group_id = 1")),
    ("the group reports leave out loans made to a client with no group",
     sql("SELECT COUNT(*) FROM m_loan l JOIN m_loan_arrears_aging a ON a.loan_id = l.id WHERE l.loan_status_id = 300 AND l.group_id IS NULL"),
     n_summary - sql("SELECT COUNT(*) FROM m_loan l JOIN m_loan_arrears_aging a ON a.loan_id = l.id WHERE l.loan_status_id = 300 AND l.client_id IS NOT NULL AND l.group_id = 1")),
    ("GroupSummaryAmounts does not check the loan is still active, so it counts loans paid off today whose arrears row is not cleared yet",
     sql("SELECT COUNT(*) FROM m_loan l JOIN m_loan_arrears_aging a ON a.loan_id = l.id WHERE l.loan_status_id <> 300 AND l.group_id = 1"),
     n_amounts - n_counts)])

# 4 ---------------------------------------------------------------------------------------------------------------
band_detail = float(sum(1 for r in table("052") if r["Weeks In Arrears Band"].strip() == "1"))
band_summary = total("053", "No Of Loans", lambda r: r["Weeks In Arrears (Up To)"] == "1")
number("Loans in the '1 week in arrears' band, all currencies", [
    ("Aging Detail", "Weeks In Arrears Band = 1", band_detail),
    ("Aging Summary (Arrears in Weeks)", "Weeks In Arrears (Up To) = 1", band_summary)], [
    ("Aging Detail puts loans 1 to 6 days late in a '<1' band and only day 7 in band 1; the summary puts days 1 to 7 in band 1",
     sql("SELECT COUNT(*) FROM m_loan l JOIN m_client c ON c.id = l.client_id JOIN m_loan_arrears_aging a ON a.loan_id = l.id "
         "WHERE l.loan_status_id = 300 AND DATEDIFF(CURDATE(), a.overdue_since_date_derived) BETWEEN 1 AND 6"), band_summary - band_detail)])

# 5 ---------------------------------------------------------------------------------------------------------------
c_group = one("096", "activeClients")
c_borrow = one("096", "activeBorrowers")
c_prog = total("114", "activeClients")
c_office = total("011", "No. of Clients")
number("Active clients, all currencies", [
    ("GroupSummaryCounts", "activeClients", c_group),
    ("GroupSummaryCounts", "activeBorrowers", c_borrow),
    ("ProgramStats", "activeClients, added over its currency rows", c_prog),
    ("Active Loans - Summary", "No. of Clients, added over its rows", c_office)], [
    ("GroupSummaryCounts counts every client marked active; the gap to its own borrowers figure is active clients with no active loan",
     sql("SELECT COUNT(*) FROM m_client c JOIN m_group_client gc ON gc.client_id = c.id WHERE c.status_enum = 300 AND NOT EXISTS "
         "(SELECT 1 FROM m_loan l WHERE l.client_id = c.id AND l.group_id = 1 AND l.loan_status_id = 300)"),
     c_group - one("096", "activeClientBorrowers")),
    ("ProgramStats counts borrowers once per currency, so a client with loans in two currencies is counted twice when its rows are added",
     sql("SELECT COUNT(*) FROM (SELECT l.client_id FROM m_loan l WHERE l.loan_status_id = 300 AND l.group_id = 1 AND l.client_id IS NOT NULL "
         "GROUP BY l.client_id HAVING COUNT(DISTINCT l.currency_code) > 1) x"),
     c_prog - sql("SELECT COUNT(DISTINCT l.client_id) FROM m_loan l WHERE l.loan_status_id = 300 AND l.group_id = 1 AND l.client_id IS NOT NULL"))])

# 6 ---------------------------------------------------------------------------------------------------------------
o_usd = total("011", "Principal Outstanding", cur(C))
o_kes = total("011", "Principal Outstanding", cur("KES"))
o_txn = float(table("106")[-1]["Outstanding Principal"])
number("Principal outstanding", [
    ("Active Loans - Summary", "Principal Outstanding, $ rows", o_usd),
    ("Portfolio at Risk", "Principal Outstanding, $ row", one("015", "Principal Outstanding", cur(C))),
    ("ProgramStats", "loanOutstandingAmount, $ row", one("114", "loanOutstandingAmount", cur(C))),
    ("GroupSummaryAmounts", "totalLoanOutstandingAmount, $ row", one("097", "totalLoanOutstandingAmount", cur(C, "currency"))),
    ("TxnRunningBalances (all dates)", "Outstanding Principal, last line", o_txn)], [
    ("TxnRunningBalances keeps one running total and never looks at the currency: its figure is the dollar balance plus the shilling balance",
     sql("SELECT SUM(l.principal_outstanding_derived) FROM m_loan l WHERE l.client_id IS NOT NULL"), o_txn)])

# 7 ---------------------------------------------------------------------------------------------------------------
paid = float(table("155")[0]["AmountPaid"])
number("Amount paid today (Demand Vs Collection)", [("Demand Vs Collection", "AmountPaid", paid)], [
    ("the formula takes written-off amounts away from what was paid, so instalments of written-off loans that fall due today make it negative",
     sql("SELECT -SUM(IFNULL(s.principal_writtenoff_derived,0) + IFNULL(s.interest_writtenoff_derived,0) + IFNULL(s.fee_charges_writtenoff_derived,0) "
         "+ IFNULL(s.penalty_charges_writtenoff_derived,0)) FROM m_loan_repayment_schedule s JOIN m_loan l ON l.id = s.loan_id "
         "WHERE l.client_id IS NOT NULL AND s.duedate = CURDATE()")
     + sql("SELECT IFNULL(SUM(IFNULL(s.principal_completed_derived,0) + IFNULL(s.interest_completed_derived,0) + IFNULL(s.fee_charges_completed_derived,0) "
           "+ IFNULL(s.penalty_charges_completed_derived,0) - IFNULL(s.interest_waived_derived,0)), 0) FROM m_loan_repayment_schedule s JOIN m_loan l ON l.id = s.loan_id "
           "WHERE l.client_id IS NOT NULL AND s.duedate = CURDATE()"), paid)], slip=True)

# 8 ---------------------------------------------------------------------------------------------------------------
copies = sorted(f for f in os.listdir(os.path.join(HERE, "reports")) if f.endswith(".sql") and
                "penalties_overdue), 2)" in open(os.path.join(HERE, "reports", f)).read().replace("`Penalties Overdue`", "penalties_overdue").replace("x.", ""))
print(f"\nPortfolio at risk, type 4: the bottom of the fraction adds penalties overdue where it should add penalties outstanding.\n"
      f"  -> the same slip is in {len(copies)} reports: " + ", ".join(c[:3] for c in copies))
found.append({"slip_in_one_report": True, "number": "Portfolio at risk type 4 denominator", "copies": copies, "readings": [], "different_values": 0, "because": []})

json.dump(found, open(os.path.join(HERE, "results", f"compare_{BOOK}.json"), "w"), indent=1)
compared = [f for f in found if not f["slip_in_one_report"]]
differ = sum(f["different_values"] > 1 for f in compared)
ok = all(b["adds_up"] for f in found for b in f["because"])
print(f"\nbook {BOOK}: {len(compared)} numbers compared across reports, {differ} printed with more than one value; "
      f"{len(found) - len(compared)} slips inside single reports; explanations " + ("all add up" if ok else "DO NOT all add up"))
sys.exit(0 if ok else 1)
