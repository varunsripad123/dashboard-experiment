"""Checks the board's arithmetic on made-up loans where the right answer is known by hand.

  python3 board/test_board.py

Makes a scratch database `board_test` with the same tables as the real one, puts a few dozen made-up loans in it,
runs rules against it, and compares what gets flagged with what should be. Drops the database at the end.
"""
import datetime, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import board as B
import pick as P

DB = "board_test"
rows = []


def loans(n, **cols):
    base = {"approval_date": "2016-03-01", "project_state": "ZZ", "loan_status": "P I F", "gross_approval": 1000, "sba_guaranteed": 500}
    base.update(cols)
    rows.extend([base] * n)


# Rule 1 rows: charge-off rate by state, loans approved FY2015 to FY2019
loans(5, project_state="AA", loan_status="CHGOFF"); loans(5, project_state="AA")                     # 5 of 10 = 50%
loans(2, project_state="BB", loan_status="CHGOFF"); loans(8, project_state="BB")                     # 2 of 10 = 20%, exactly on the watch line
loans(1, project_state="CC", loan_status="CHGOFF"); loans(9, project_state="CC")                     # 10%
loans(2, project_state="DD", loan_status="CHGOFF")                                                   # 100%, but only 2 loans
loans(5, project_state="EE", loan_status="CHGOFF", approval_date="2021-03-01")                       # outside the years
loans(3, project_state="AA", loan_status="CANCLD")                                                   # cancelled loans are not disbursed, so do not count
# State FF, for what is inside an item: 13 charged off of 22 = 59.09%
ff = dict(project_state="FF", loan_status="CHGOFF")
loans(6, lender="L1", industry_sector="Construction", charge_off_amount=100, **ff)
loans(3, lender="L2", industry_sector="Construction", charge_off_amount=300, **ff)
loans(1, lender="L3", industry_sector="Retail Trade", charge_off_amount=900, **ff)
loans(1, lender="L5", industry_sector="Retail Trade", charge_off_amount=50, **ff)
loans(9, lender="L4", industry_sector="Retail Trade", project_state="FF")                            # paid in full
loans(2, lender="L1", industry_sector="Utilities", charge_off_amount=10, **ff)                       # 100%, but only 2 loans
# Rules 2 and 3 rows: dollars charged off by sector and by lender. Period before = Oct 2024 to Sep 2025, now = Oct 2025 to Sep 2026.
co = dict(approval_date="2021-03-01", loan_status="CHGOFF")
loans(1, industry_sector="Construction", lender="L1", charge_off_date="2025-03-10", charge_off_amount=1000, **co)
loans(1, industry_sector="Construction", lender="L1", charge_off_date="2026-03-10", charge_off_amount=1700, **co)     # L1 up 700
loans(1, industry_sector="Construction", lender="L2", charge_off_date="2025-05-01", charge_off_amount=300, **co)
loans(1, industry_sector="Construction", lender="L2", charge_off_date="2026-05-01", charge_off_amount=100, **co)      # L2 down 200: sector 1300 to 1800, up 38.46%
loans(1, industry_sector="Retail Trade", lender="L2", charge_off_date="2024-10-01", charge_off_amount=1000, **co)     # first day of the period before
loans(1, industry_sector="Retail Trade", lender="L2", charge_off_date="2026-09-30", charge_off_amount=1100, **co)     # last day of now: up 10%
loans(1, industry_sector="Manufacturing", lender="L3", charge_off_date="2025-12-01", charge_off_amount=500, **co)     # nothing before
loans(1, industry_sector="Utilities", lender="L3", charge_off_date="2025-01-01", charge_off_amount=1000, **co)
loans(1, industry_sector="Utilities", lender="L3", charge_off_date="2026-01-01", charge_off_amount=50, **co)          # too small now
loans(1, industry_sector="Construction", lender="L1", charge_off_date="2024-09-30", charge_off_amount=9999, **co)     # a day too early for either period
# Rule 4 rows: dollars approved by district office, falling
loans(2, district_office="D1", approval_date="2025-02-01"); loans(1, district_office="D1", approval_date="2026-02-01")   # 2000 to 1000: down 50%
loans(20, district_office="D2", approval_date="2025-02-01", gross_approval=100); loans(18, district_office="D2", approval_date="2026-02-01", gross_approval=100)  # down 10%
loans(2, district_office="D3", approval_date="2025-02-01")                                                               # 2000 to nothing: down 100%
loans(2, district_office="D5", approval_date="2025-02-01"); loans(1, district_office="D5", approval_date="2026-02-01", gross_approval=1200)  # down 40%, exactly on the act line
loans(1, district_office="D4", approval_date="2025-02-01", gross_approval=500); loans(1, district_office="D4", approval_date="2026-02-01", gross_approval=100)  # too small before

RULES = {
    "r1": {"pick": {"status": "ok", "measures": ["approvals.charge_off_rate", "approvals.disbursed_loans"], "group_by": ["project_state"], "filters": [],
                    "period": {"kind": "fiscal_years", "from": 2015, "to": 2019}, "top": None},
           "watch": "approvals.charge_off_rate", "check": {"type": "limit", "direction": "above", "watch": 20, "act": 40},
           "size": {"measure": "approvals.disbursed_loans", "at_least": 4},
           "explain": [{"by": "lender", "kind": "share", "measure": "approvals.charged_off_loans", "of": "the charged-off loans"},
                       {"by": "industry_sector", "kind": "worst", "size": {"measure": "approvals.disbursed_loans", "at_least": 5, "label": "loans disbursed"}}],
           "loans": {"what": "charged-off loans", "filters": [{"field": "loan_status", "op": "is", "values": ["CHGOFF"]}], "sort": "charge_off_amount",
                     "columns": ["lender", "charge_off_amount"], "show": 3}},
    "r2": {"pick": {"status": "ok", "measures": ["charge_offs.amount_charged_off"], "group_by": ["industry_sector"], "filters": [],
                    "period": {"kind": "last_n", "unit": "months", "n": 12}, "top": None},
           "watch": "charge_offs.amount_charged_off", "check": {"type": "change", "direction": "up", "watch": 15, "act": 30},
           "size": {"measure": "charge_offs.amount_charged_off", "at_least": 100}, "explain": [{"by": "lender", "kind": "delta"}]},
    "r3": {"pick": {"status": "ok", "measures": ["charge_offs.amount_charged_off"], "group_by": ["lender"], "filters": [],
                    "period": {"kind": "last_n", "unit": "months", "n": 12}, "top": None},
           "watch": "charge_offs.amount_charged_off", "check": {"type": "share", "watch": 30, "act": 45}},
    "r4": {"pick": {"status": "ok", "measures": ["approvals.gross_approved"], "group_by": ["district_office"], "filters": [],
                    "period": {"kind": "last_n", "unit": "months", "n": 12}, "top": None},
           "watch": "approvals.gross_approved", "check": {"type": "change", "direction": "down", "watch": 25, "act": 40},
           "size": {"measure": "approvals.gross_approved", "at_least": 1000, "on": "previous"}},
}
EXPECT = {  # rule: (rows checked, [(label, level, the number it was judged on)])
    "r1": (4, [("FF", "act", 100.0 * 13 / 22), ("AA", "act", 50.0), ("BB", "watch", 20.0)]),
    "r2": (3, [("Construction", "act", 100.0 * 500 / 1300), ("Manufacturing", "watch", None)]),
    "r3": (3, [("L1", "act", 100.0 * 1700 / 3450), ("L2", "watch", 100.0 * 1200 / 3450)]),
    "r4": (4, [("D3", "act", -100.0), ("D1", "act", -50.0), ("D5", "act", -40.0)]),
}


def main():
    cat = P.load_catalog(); failed = 0

    def check(name, got, want):
        nonlocal failed
        ok = got == want
        failed += not ok
        print("%-58s %s" % (name, "ok" if ok else "FAILED\n   got  %r\n   want %r" % (got, want)))

    P.db("DROP DATABASE IF EXISTS %s; CREATE DATABASE %s; CREATE TABLE %s.loans LIKE sba_wide.loans; CREATE TABLE %s.loan_status LIKE sba_wide.loan_status; "
         "INSERT INTO %s.loan_status SELECT * FROM sba_wide.loan_status;" % ((DB,) * 5), "sba_wide")
    cols = sorted({k for r in rows for k in r})
    values = ", ".join("(" + ", ".join("NULL" if r.get(c) is None else P.quote(str(r[c])) for c in cols) + ")" for r in rows)
    P.db("INSERT INTO loans (%s) VALUES %s;" % (", ".join(cols), values), DB)
    try:
        cards = {}
        for rid, r in RULES.items():
            card = B.evaluate(dict(r, id=rid, title=rid, owner="-", action="-"), cat, DB); cards[rid] = card
            got = (card["checked"], [(i["label"], i["level"], None if "compare" not in i and r["check"]["type"] != "limit" else round(i.get("compare", i["value"]), 6))
                                     for i in card["items"]])
            want = (EXPECT[rid][0], [(l, lv, None if x is None else round(x, 6)) for l, lv, x in EXPECT[rid][1]])
            check("%s %s, %d made-up rows" % (rid, r["check"]["type"], len(rows)), got, want)
        # what is inside an item, the loans behind it, and the full rows
        ff = cards["r1"]["items"][0]
        check("share: how concentrated, ties broken by name", ff["inference"][0]["text"],
              "By lender: the top 3 of 5 hold 92% of the charged-off loans. L1 62%, L2 23%, L3 8%.")
        check("worst: highest inside the item, small groups left out", ff["inference"][1]["text"],
              "By sector (those with at least 5 loans disbursed): highest is Construction at 100.0%, then Retail Trade at 18.2%.")
        check("delta: what moved, and the whole change", cards["r2"]["items"][0]["inference"][0]["text"],
              "By lender, the biggest moves up: L1 $700. The whole change is up $500.")
        check("loans behind an item: count, order, filter", (ff["loans"]["total"], ff["loans"]["rows"]), (13, [["L3", "$900"], ["L2", "$300"], ["L2", "$300"]]))
        check("full view: every checked row, and how many were too small",
              ([(r["label"], r["level"]) for r in cards["r1"]["rows"]], cards["r1"]["not_checked"]),
              ([("AA", "act"), ("BB", "watch"), ("CC", "ok"), ("FF", "act")], 1))
        try:
            B.loans_behind(dict(RULES["r1"], id="x", loans=dict(RULES["r1"]["loans"], columns=["lender", "borrower_name"])), cat, DB, "FF")
            check("a loan column that is not on the allowed list is refused", "ran", "refused")
        except ValueError:
            check("a loan column that is not on the allowed list is refused", "refused", "refused")
        # decisions: one still holds, one was made at a lower level, one has run out
        B.apply_decisions(list(cards.values()), [
            {"rule": "r1", "item": "BB", "level": "watch", "decision": "-", "by": "-", "on": "2026-09-01", "until": "2026-12-31"},
            {"rule": "r1", "item": "AA", "level": "watch", "decision": "-", "by": "-", "on": "2026-09-01", "until": "2026-12-31"},
            {"rule": "r2", "item": "Construction", "level": "act", "decision": "-", "by": "-", "on": "2025-09-01", "until": "2026-01-01"}], cat["as_of"])
        state = {(c, i["label"]): "decided" if i.get("decided") else "back" if i.get("reopened") else "open" for c, card in cards.items() for i in card["items"]}
        check("decision still holds: shown as decided", state["r1", "BB"], "decided")
        check("decided at watch, now act: back on the board", state["r1", "AA"], "back")
        check("decision ran out: back on the board", state["r2", "Construction"], "back")
        check("no decision recorded: open", state["r3", "L1"], "open")
        # a missing number is never "within limits", and limits can run downwards
        lim = {"watch": 85, "act": 80}
        check("no value: could not check, not ok", [B.level_of(None, lim, d) for d in ("above", "below", "up", "down")], ["unknown"] * 4)
        check("limit below: on the lines and either side", [B.level_of(x, lim, "below") for x in (85.1, 85, 80.1, 80, 79)], ["ok", "watch", "watch", "act", "act"])
        P.db("INSERT INTO loans (approval_date, project_state, loan_status, gross_approval) VALUES " + ", ".join(["('2016-03-01', 'GG', 'CANCLD', 1000)"] * 6), DB)
        card = B.evaluate(dict(RULES["r1"], id="r1b", title="", owner="-", action="-", size={"measure": "approvals.loans", "at_least": 4},
                               pick=dict(RULES["r1"]["pick"], measures=["approvals.charge_off_rate", "approvals.loans"])), cat, DB)
        gg = [r for r in card["rows"] if r["label"] == "GG"][0]
        check("a rate with nothing to divide by: shown as could not check", (gg["level"], gg["value_text"], card["could_not_check"], "GG" in [i["label"] for i in card["items"]]),
              ("unknown", "no value", 1, False))
        # the period before
        d = datetime.date
        check("12 whole months before", B.previous_range(d(2025, 10, 1), d(2026, 9, 30)), (d(2024, 10, 1), d(2025, 9, 30)))
        check("3 whole months before", B.previous_range(d(2026, 7, 1), d(2026, 9, 30)), (d(2026, 4, 1), d(2026, 6, 30)))
        check("20 days before", B.previous_range(d(2026, 9, 11), d(2026, 9, 30)), (d(2026, 8, 22), d(2026, 9, 10)))
        # a rule that names something outside the catalog must not run
        try:
            B.evaluate({"id": "bad", "title": "", "owner": "", "action": "", "watch": "approvals.profit", "check": {"type": "limit", "direction": "above", "watch": 1, "act": 2},
                        "pick": dict(RULES["r1"]["pick"], measures=["approvals.profit"])}, cat, DB)
            check("rule with a measure not in the catalog is refused", "ran", "refused")
        except ValueError:
            check("rule with a measure not in the catalog is refused", "refused", "refused")
    finally:
        P.db("DROP DATABASE IF EXISTS %s;" % DB, "sba_wide")
    print("\n%s" % ("all passed" if not failed else "%d FAILED" % failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
