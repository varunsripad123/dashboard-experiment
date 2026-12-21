#!/usr/bin/env python3
"""A bigger made-up loan book in Apache Fineract's tables, for testing queries that cross tables. Prints SQL.
Nothing here is real data. Adapted from measures-audit/db/make_data.py.

Every loan is built from its instalments: the loan totals, the arrears row and the transactions are all summed
from the same instalment rows, the way Fineract derives them, so the tables agree with each other.

Things put in on purpose, because they are where joined queries go wrong:
  - a head office, 3 regions, 12 branches (the office table points at itself) and one branch with no clients
  - clients with no loans, and applicants who are not clients yet
  - about 15% of loans are handled by an officer from another branch than the client's
  - about 3% of repayments are taken at another branch than the client's
  - about 2% of repayments were entered, reversed and entered again (the reversed row stays in the table)
  - clients can be in no lending group, one, or two; some loans are to a group with no client
  - officers with no loans

"Today" is 2026-12-01. Usage: python3 db/make_book.py [scale]   (scale 25 gives about 10,000 loans)
"""
import sys, random, datetime as dt

TODAY = dt.date(2026, 12, 1)
SCALE = int(sys.argv[1]) if len(sys.argv) > 1 else 25
rnd = random.Random(20261220)


def months(d, k):
    y, m = divmod(d.month - 1 + k, 12)
    y += d.year; m += 1
    last = [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]
    return dt.date(y, m, min(d.day, last))


def q(v):
    if v is None: return "NULL"
    if isinstance(v, (int, float)): return str(v)
    if isinstance(v, Cents): return f"{v.c // 100}.{v.c % 100:02d}"
    return "'" + str(v).replace("'", "''") + "'"


class Cents:
    def __init__(self, c): self.c = int(c)


out = []


def insert(table, rows):
    if not rows: return
    cols = list(dict.fromkeys(c for r in rows for c in r))
    for i in range(0, len(rows), 400):
        vals = ",\n".join("(" + ",".join(q(r.get(c)) for c in cols) + ")" for r in rows[i:i + 400])
        out.append(f"INSERT INTO {table} ({','.join('`' + c + '`' for c in cols)}) VALUES\n{vals};")


# ---- reference rows -------------------------------------------------------------------------------------------
REGIONS = {2: "North Region", 3: "South Region", 4: "East Region"}
BRANCHES = {4 + i: (2 + (i - 1) // 4, f"{'North South East'.split()[(i - 1) // 4]} Branch {(i - 1) % 4 + 1}") for i in range(1, 13)}
insert("m_office", [dict(id=1, parent_id=None, hierarchy=".", name="Head Office", opening_date="2015-01-01")] +
       [dict(id=i, parent_id=1, hierarchy=f".{i}.", name=n, opening_date="2015-06-01") for i, n in REGIONS.items()] +
       [dict(id=i, parent_id=p, hierarchy=f".{p}.{i}.", name=n, opening_date="2016-01-01") for i, (p, n) in BRANCHES.items()] +
       [dict(id=17, parent_id=4, hierarchy=".4.17.", name="East Branch 5 (new)", opening_date="2026-11-01")])
insert("m_currency", [dict(id=1, code="USD", decimal_places=2, display_symbol="$", name="US Dollar")])
insert("m_organisation_currency", [dict(id=1, code="USD", decimal_places=2, name="US Dollar", display_symbol="$")])
STAFF_OFFICE = {i: 5 + (i - 1) % 12 for i in range(1, 41)}
insert("m_staff", [dict(id=i, is_loan_officer=1, office_id=o, firstname="Officer", lastname=str(i),
                        display_name=f"Officer {i:02d}", is_active=1) for i, o in STAFF_OFFICE.items()] +
       [dict(id=i, is_loan_officer=1, office_id=17 if i == 41 else 5 + i % 12, firstname="Officer", lastname=str(i),
             display_name=f"Officer {i:02d}", is_active=1) for i in (41, 42, 43)])          # three officers with no loans
OFFICERS_AT = {}
for i, o in STAFF_OFFICE.items(): OFFICERS_AT.setdefault(o, []).append(i)
insert("m_product_loan", [dict(id=i, short_name=sn, name=n, currency_code="USD") for i, sn, n in
                          ((1, "BUS", "Business Loan"), (2, "AGR", "Agriculture Loan"), (3, "EDU", "Education Loan"), (4, "HOU", "Housing Loan"))])
insert("m_fund", [dict(id=1, name="Own Funds"), dict(id=2, name="Donor Fund")])
insert("m_code_value", [dict(id=1, code_id=1, code_value="Working capital", order_position=1),
                        dict(id=2, code_id=1, code_value="Equipment", order_position=2)])
insert("r_enum_value", [dict(enum_name="loan_status_id", enum_id=i, enum_message_property=n, enum_value=n, enum_type=0)
                        for i, n in ((100, "Submitted and awaiting approval"), (200, "Approved"), (300, "Active"),
                                     (600, "Closed"), (601, "Written-Off"), (700, "Overpaid"))] +
                       [dict(enum_name="transaction_type_enum", enum_id=i, enum_message_property=n, enum_value=n, enum_type=0)
                        for i, n in ((1, "Disbursement"), (2, "Repayment"), (4, "Waive Interest"), (6, "Write-Off"))] +
                       [dict(enum_name="status_enum", enum_id=i, enum_message_property=n, enum_value=n, enum_type=0)
                        for i, n in ((100, "Pending"), (300, "Active"), (600, "Closed"))])
GROUP_OFFICE = {g: 5 + (g - 1) % 12 for g in range(1, 37)}
insert("m_group", [dict(id=g, status_enum=300, activation_date="2018-01-01", office_id=o, staff_id=OFFICERS_AT[o][0], parent_id=None,
                        level_id=1, display_name=f"Group {g:02d}", hierarchy=f".{g}.", account_no=f"G{g:04d}") for g, o in GROUP_OFFICE.items()])

# ---- clients --------------------------------------------------------------------------------------------------
N_CLIENTS = 160 * SCALE
clients, CLIENT_OFFICE, CLIENT_GROUPS, members = [], {}, {}, []
for i in range(1, N_CLIENTS + 1):
    office = rnd.choice([5, 5, 5, 6, 6, 7, 8, 9, 9, 9, 9, 10, 11, 12, 13, 13, 14, 15, 16])      # branches differ in size
    share = i / N_CLIENTS
    status = 100 if share > 0.95 else 600 if share > 0.93 else 300          # applicants, closed clients, active clients
    CLIENT_OFFICE[i] = office
    clients.append(dict(id=i, account_no=f"C{i:06d}", status_enum=status, activation_date="2019-01-01" if status != 100 else None,
                        office_id=office, display_name=f"Client {i:05d}", is_staff=0))
    groups_here = [g for g, o in GROUP_OFFICE.items() if o == office]
    k = rnd.choice((0, 0, 0, 1, 1, 1, 1, 1, 1, 2))                           # no group, one group, or two
    CLIENT_GROUPS[i] = rnd.sample(groups_here, k)
    members += [dict(group_id=g, client_id=i) for g in CLIENT_GROUPS[i]]
LENDABLE = int(N_CLIENTS * 0.85)                                             # the last active clients have no loans at all
insert("m_client", clients)
insert("m_group_client", members)

# ---- loans ----------------------------------------------------------------------------------------------------
loans, schedule, txns, arrears, advance = [], [], [], [], []
PARTS = ("principal", "interest", "fee", "penalty")


def build(kind, days_late=None, with_client=True, client=None):
    """One loan. kind: good | late | partial | advance | waived | closed | writtenoff | overpaid | tranche |
    pending | approved | due_today | paid_off_today"""
    lid = len(loans) + 1
    cur = "USD"
    n = rnd.choice((6, 12, 12, 18, 24))
    P = Cents(rnd.randrange(5, 60) * 10000 * (100 if cur == "KES" else 1))      # 500 to 5,900 in units of 100
    approved = Cents(P.c * 2) if kind == "tranche" else P                    # half disbursed so far
    interest_total = P.c * rnd.choice((12, 18, 24)) // 100 * n // 12
    fee_each = rnd.choice((0, 0, 500, 1000)) * (100 if cur == "KES" else 1)
    client = client or rnd.randrange(1, LENDABLE + 1)
    if with_client:
        home = CLIENT_OFFICE[client]
        group = rnd.choice(CLIENT_GROUPS[client]) if CLIENT_GROUPS[client] and rnd.random() < 0.8 else None
    else:
        group = rnd.randrange(1, 37); home = GROUP_OFFICE[group]
    officer = rnd.choice(OFFICERS_AT[home]) if rnd.random() < 0.85 else rnd.randrange(1, 41)   # sometimes an officer from elsewhere
    base = dict(id=lid, account_no=f"L{lid:06d}", client_id=client if with_client else None,
                group_id=group, loan_type_enum=1 if with_client else 2,
                product_id=rnd.choice((1, 1, 1, 2, 2, 3, 4)), fund_id=(1 + lid % 2) if lid % 5 else None, loan_officer_id=officer,
                loanpurpose_cv_id=1 + lid % 2, currency_code=cur, currency_digits=2,
                principal_amount_proposed=approved, principal_amount=approved, approved_principal=approved,
                number_of_repayments=n, repay_every=1, repayment_period_frequency_enum=2, loan_counter=1)

    if kind in ("pending", "approved"):
        sub = TODAY - dt.timedelta(days=rnd.randrange(3, 30))
        exp = TODAY if (kind == "approved" and lid % 3 == 0) else TODAY + dt.timedelta(days=rnd.randrange(1, 20))
        loans.append(dict(base, loan_status_id=100 if kind == "pending" else 200, submittedon_date=sub,
                          approvedon_date=sub if kind == "approved" else None, expected_disbursedon_date=exp))
        return

    # where the loan is in its life: instalment j is due on the anchor date, everything before it is paid
    if kind in ("late", "partial", "paid_off_today"):
        j = rnd.randrange(1, n); anchor = TODAY - dt.timedelta(days=days_late)   # first unpaid instalment
    elif kind in ("closed", "overpaid"):
        j = n; anchor = months(TODAY, -rnd.randrange(0, 11))                     # all paid; anchor is one month after the last
    elif kind == "writtenoff":
        j = rnd.randrange(1, n); anchor = months(TODAY, -rnd.randrange(8, 14))
    elif kind == "due_today":
        j = rnd.randrange(1, n); anchor = TODAY                                  # falls due today, not yet paid
    else:
        j = rnd.randrange(1, n); anchor = TODAY + dt.timedelta(days=rnd.randrange(2, 27))   # next due date is ahead
    paid_upto = j
    dues = [months(anchor, k - j) for k in range(n)]
    d0 = months(anchor, -j - 1)
    penalty_loan = kind in ("late", "partial") and days_late > 30 and lid % 2 == 0

    inst = []
    for k in range(n):
        prin = P.c // n + (P.c - P.c // n * n if k == n - 1 else 0)
        intr = interest_total // n + (interest_total - interest_total // n * n if k == n - 1 else 0)
        pen = 1500 * (100 if cur == "KES" else 1) if penalty_loan and k >= paid_upto and dues[k] < TODAY else 0
        r = dict(due=dues[k], amount=dict(principal=prin, interest=intr, fee=fee_each, penalty=pen),
                 paid=dict.fromkeys(PARTS, 0), waived=dict.fromkeys(PARTS, 0), writtenoff=dict.fromkeys(PARTS, 0), paid_on=None)
        if k < paid_upto:
            r["paid"] = dict(r["amount"]); r["paid_on"] = dues[k]
        inst.append(r)
    if kind == "partial":                                                    # charges and interest paid, half the principal
        r = inst[paid_upto]
        r["paid"] = dict(r["amount"], principal=r["amount"]["principal"] // 2); r["paid_on"] = r["due"] + dt.timedelta(days=1)
        if r["paid_on"] >= TODAY: r["paid_on"] = r["due"]
    if kind == "advance":                                                    # the next instalment was paid early
        r = inst[paid_upto]; r["paid"] = dict(r["amount"]); r["paid_on"] = TODAY - dt.timedelta(days=2)
    if kind == "waived":                                                     # interest waived on the last paid instalment
        r = inst[paid_upto - 1]; r["waived"]["interest"] = r["amount"]["interest"]; r["paid"]["interest"] = 0
    if kind == "paid_off_today":
        for r in inst:
            if r["paid_on"] is None: r["paid"] = dict(r["amount"]); r["paid_on"] = TODAY
    writeoff_on = None
    if kind == "writtenoff":
        writeoff_on = TODAY - dt.timedelta(days=rnd.randrange(5, 90))
        for r in inst[paid_upto:]:
            r["writtenoff"] = dict(r["amount"])

    status = {"closed": 600, "paid_off_today": 600, "writtenoff": 601, "overpaid": 700}.get(kind, 300)
    tot = {p: {w: sum(r[w][p] for r in inst) for w in ("amount", "paid", "waived", "writtenoff")} for p in PARTS}
    outstanding = {p: tot[p]["amount"] - tot[p]["paid"] - tot[p]["waived"] - tot[p]["writtenoff"] for p in PARTS}
    overpaid = 2500 if kind == "overpaid" else 0
    loans.append(dict(
        base, loan_status_id=status, submittedon_date=d0 - dt.timedelta(days=7), approvedon_date=d0 - dt.timedelta(days=3),
        expected_disbursedon_date=d0, disbursedon_date=d0, expected_maturedon_date=dues[-1], maturedon_date=dues[-1],
        closedon_date=TODAY if kind == "paid_off_today" else dues[-1] if status in (600, 700) else writeoff_on,
        writtenoffon_date=writeoff_on,
        principal_disbursed_derived=P, principal_repaid_derived=Cents(tot["principal"]["paid"]),
        principal_writtenoff_derived=Cents(tot["principal"]["writtenoff"]), principal_outstanding_derived=Cents(outstanding["principal"]),
        interest_charged_derived=Cents(tot["interest"]["amount"]), interest_repaid_derived=Cents(tot["interest"]["paid"]),
        interest_waived_derived=Cents(tot["interest"]["waived"]), interest_writtenoff_derived=Cents(tot["interest"]["writtenoff"]),
        interest_outstanding_derived=Cents(outstanding["interest"]),
        fee_charges_charged_derived=Cents(tot["fee"]["amount"]), fee_charges_repaid_derived=Cents(tot["fee"]["paid"]),
        fee_charges_waived_derived=Cents(0), fee_charges_writtenoff_derived=Cents(tot["fee"]["writtenoff"]),
        fee_charges_outstanding_derived=Cents(outstanding["fee"]),
        penalty_charges_charged_derived=Cents(tot["penalty"]["amount"]), penalty_charges_repaid_derived=Cents(tot["penalty"]["paid"]),
        penalty_charges_waived_derived=Cents(0), penalty_charges_writtenoff_derived=Cents(tot["penalty"]["writtenoff"]),
        penalty_charges_outstanding_derived=Cents(outstanding["penalty"]),
        total_expected_repayment_derived=Cents(sum(tot[p]["amount"] for p in PARTS)),
        total_repayment_derived=Cents(sum(tot[p]["paid"] for p in PARTS)),
        total_waived_derived=Cents(sum(tot[p]["waived"] for p in PARTS)),
        total_writtenoff_derived=Cents(sum(tot[p]["writtenoff"] for p in PARTS)),
        total_outstanding_derived=Cents(sum(outstanding.values())), total_overpaid_derived=Cents(overpaid)))

    office = home
    txns.append(dict(loan_id=lid, office_id=office, is_reversed=0, transaction_type_enum=1, transaction_date=d0, amount=P,
                     principal_portion_derived=None, interest_portion_derived=None, fee_charges_portion_derived=None,
                     penalty_charges_portion_derived=None, overpayment_portion_derived=None, submitted_on_date=d0))
    for k, r in enumerate(inst):
        done = all(r["paid"][p] + r["waived"][p] + r["writtenoff"][p] == r["amount"][p] for p in PARTS)
        schedule.append(dict(
            loan_id=lid, fromdate=d0 if k == 0 else dues[k - 1], duedate=r["due"], installment=k + 1,
            principal_amount=Cents(r["amount"]["principal"]), principal_completed_derived=Cents(r["paid"]["principal"]) if r["paid"]["principal"] else None,
            principal_writtenoff_derived=Cents(r["writtenoff"]["principal"]) if r["writtenoff"]["principal"] else None,
            interest_amount=Cents(r["amount"]["interest"]), interest_completed_derived=Cents(r["paid"]["interest"]) if r["paid"]["interest"] else None,
            interest_writtenoff_derived=Cents(r["writtenoff"]["interest"]) if r["writtenoff"]["interest"] else None,
            interest_waived_derived=Cents(r["waived"]["interest"]) if r["waived"]["interest"] else None,
            fee_charges_amount=Cents(r["amount"]["fee"]) if r["amount"]["fee"] else None,
            fee_charges_completed_derived=Cents(r["paid"]["fee"]) if r["paid"]["fee"] else None,
            fee_charges_writtenoff_derived=Cents(r["writtenoff"]["fee"]) if r["writtenoff"]["fee"] else None,
            penalty_charges_amount=Cents(r["amount"]["penalty"]) if r["amount"]["penalty"] else None,
            penalty_charges_completed_derived=Cents(r["paid"]["penalty"]) if r["paid"]["penalty"] else None,
            penalty_charges_writtenoff_derived=Cents(r["writtenoff"]["penalty"]) if r["writtenoff"]["penalty"] else None,
            completed_derived=1 if done else 0, obligations_met_on_date=(r["paid_on"] or writeoff_on) if done else None,
            recalculated_interest_component=0))
        if r["paid_on"]:
            extra = overpaid if (kind == "overpaid" and k == n - 1) else 0
            taken_at = office if rnd.random() < 0.97 else rnd.randrange(5, 17)          # paid in at another branch
            if rnd.random() < 0.02:                                                     # entered, reversed, entered again
                txns.append(dict(loan_id=lid, office_id=taken_at, is_reversed=1, transaction_type_enum=2, transaction_date=r["paid_on"],
                                 amount=Cents(sum(r["paid"].values()) + 100), principal_portion_derived=Cents(r["paid"]["principal"] + 100),
                                 interest_portion_derived=Cents(r["paid"]["interest"]), fee_charges_portion_derived=Cents(r["paid"]["fee"]),
                                 penalty_charges_portion_derived=Cents(r["paid"]["penalty"]), overpayment_portion_derived=None,
                                 submitted_on_date=r["paid_on"]))
            txns.append(dict(loan_id=lid, office_id=taken_at, is_reversed=0, transaction_type_enum=2, transaction_date=r["paid_on"],
                             amount=Cents(sum(r["paid"].values()) + extra), principal_portion_derived=Cents(r["paid"]["principal"]),
                             interest_portion_derived=Cents(r["paid"]["interest"]), fee_charges_portion_derived=Cents(r["paid"]["fee"]),
                             penalty_charges_portion_derived=Cents(r["paid"]["penalty"]),
                             overpayment_portion_derived=Cents(extra) if extra else None, submitted_on_date=r["paid_on"]))
        if r["waived"]["interest"]:
            txns.append(dict(loan_id=lid, office_id=office, is_reversed=0, transaction_type_enum=4, transaction_date=r["due"],
                             amount=Cents(r["waived"]["interest"]), principal_portion_derived=None,
                             interest_portion_derived=Cents(r["waived"]["interest"]), fee_charges_portion_derived=None,
                             penalty_charges_portion_derived=None, overpayment_portion_derived=None, submitted_on_date=r["due"]))
    if writeoff_on:
        w = {p: tot[p]["writtenoff"] for p in PARTS}
        txns.append(dict(loan_id=lid, office_id=office, is_reversed=0, transaction_type_enum=6, transaction_date=writeoff_on,
                         amount=Cents(sum(w.values())), principal_portion_derived=Cents(w["principal"]),
                         interest_portion_derived=Cents(w["interest"]), fee_charges_portion_derived=Cents(w["fee"]),
                         penalty_charges_portion_derived=Cents(w["penalty"]), overpayment_portion_derived=None, submitted_on_date=writeoff_on))

    # arrears row, as the nightly job writes it: active loans only, instalments due before today and not complete
    late = [r for r in inst if r["due"] < TODAY and any(r["paid"][p] + r["waived"][p] + r["writtenoff"][p] < r["amount"][p] for p in PARTS)]
    if kind == "paid_off_today":      # what last night's job saw, before today's payment
        late = [r for r in inst if r["due"] < TODAY and r["paid_on"] == TODAY]
        od = {p: sum(r["amount"][p] for r in late) for p in PARTS}
    else:
        od = {p: sum(r["amount"][p] - r["paid"][p] - r["waived"][p] - r["writtenoff"][p] for r in late) for p in PARTS}
    if late and sum(od.values()) > 0 and (status == 300 or kind == "paid_off_today"):
        arrears.append(dict(loan_id=lid, principal_overdue_derived=Cents(od["principal"]), interest_overdue_derived=Cents(od["interest"]),
                            fee_charges_overdue_derived=Cents(od["fee"]), penalty_charges_overdue_derived=Cents(od["penalty"]),
                            total_overdue_derived=Cents(sum(od.values())), overdue_since_date_derived=min(r["due"] for r in late)))
    early = [r for r in inst if r["due"] >= TODAY and r["paid_on"]]
    if early and status == 300:
        e = {p: sum(r["paid"][p] for r in early) for p in PARTS}
        advance.append(dict(loan_id=lid, principal_in_advance_derived=Cents(e["principal"]), interest_in_advance_derived=Cents(e["interest"]),
                            fee_charges_in_advance_derived=Cents(e["fee"]), penalty_charges_in_advance_derived=Cents(e["penalty"]),
                            total_in_advance_derived=Cents(sum(e.values()))))


LATE_DAYS = (1, 2, 3, 4, 5, 6, 6, 7, 7, 8, 10, 14, 15, 20, 21, 22, 27, 28, 28, 29, 29, 30, 31, 35, 45, 60, 61, 75, 90, 91,
             100, 120, 150, 180, 181, 200, 250, 300, 360, 361, 400, 500)
plan = (["good"] * 150 + ["advance"] * 12 + ["waived"] * 8 + ["tranche"] * 14 + ["due_today"] * 6 + ["closed"] * 70 +
        ["writtenoff"] * 22 + ["overpaid"] * 8 + ["pending"] * 15 + ["approved"] * 15 + ["paid_off_today"] * 2) * SCALE
plan += [("late", d) for d in LATE_DAYS] * SCALE + [("partial" if d % 2 else "late", d) for d in LATE_DAYS] * SCALE
rnd.shuffle(plan)
for item in plan:
    kind, d = item if isinstance(item, tuple) else (item, 40 if item == "paid_off_today" else None)
    build(kind, d, with_client=rnd.random() >= 0.04)                         # about 4% of loans are to a group itself

for i, s in enumerate(schedule, 1): s["id"] = i
for i, t in enumerate(txns, 1): t["id"] = i
insert("m_loan", loans); insert("m_loan_repayment_schedule", schedule); insert("m_loan_transaction", txns)
insert("m_loan_arrears_aging", arrears); insert("m_loan_paid_in_advance", advance)
print("\n".join(out))
