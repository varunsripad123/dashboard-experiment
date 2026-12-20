"""The catalog a model may pick from, the check on a pick, and the code that turns a pick into one query.

The model never writes SQL. It returns names from the lists in the catalog. Everything in the final query
comes from this file, from stage1/measures.json, or from the value lists read out of the database.

  python3 picker/pick.py catalog     write picker/catalog.json and picker/pack/CATALOG.md
  python3 picker/pick.py sql '<pick as JSON>'    print the query a pick becomes
"""
import calendar, datetime, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DB = "sba_wide"
AS_OF = datetime.date(2026, 9, 30)          # the date of the public snapshot; "today" for every question
FROM = "FROM loans l LEFT JOIN loan_status s ON s.code = l.loan_status"
MAX_MEASURES, MAX_GROUPS, MAX_N = 4, 2, 240

DATASETS = {
    "approvals": {
        "date": "l.approval_date",
        "meaning": "Loans counted by the date SBA approved them. One row per approved loan. Use it for anything about lending "
                   "done in a period, and for how the loans approved in a period turned out later.",
    },
    "disbursements": {
        "date": "l.first_disbursement_date",
        "meaning": "Loans counted by the date of their first disbursement. Only loans that have a first disbursement date.",
    },
    "payoffs": {
        "date": "l.paid_in_full_date",
        "meaning": "Loans counted by the date they were paid in full. Only loans that have a paid-in-full date.",
    },
    "charge_offs": {
        "date": "l.charge_off_date",
        "meaning": "Loans counted by the date they were charged off. Only loans that have a charge-off date. Use it for losses "
                   "that happened in a period, whenever the loans were approved.",
    },
}

# Measures for `approvals` that are not already in stage1/measures.json, and the measures of the other datasets.
EXTRA = {
    "approvals": [
        ("avg_loan_size", "Average approved amount per loan, in dollars", "AVG(l.gross_approval)"),
        ("guaranteed_share", "SBA-guaranteed amount as a percentage of the approved amount", "100e0 * SUM(l.sba_guaranteed) / NULLIF(SUM(l.gross_approval), 0)"),
        ("loss_rate_dollars", "Amount charged off as a percentage of the amount approved (a dollar rate, not a count rate)", "100e0 * COALESCE(SUM(l.charge_off_amount), 0) / NULLIF(SUM(l.gross_approval), 0)"),
        ("paid_in_full_loans", "Of the loans approved, how many are now paid in full", "COALESCE(SUM(l.loan_status = 'P I F'), 0)"),
        ("cancelled_loans", "Of the loans approved, how many were cancelled", "COALESCE(SUM(l.loan_status = 'CANCLD'), 0)"),
        ("jobs_supported", "Total jobs supported, as reported on the loans", "COALESCE(SUM(l.jobs_supported), 0)"),
        ("avg_interest_rate", "Average initial interest rate, in percent", "AVG(l.interest_rate)"),
        ("avg_term_months", "Average loan term, in months", "AVG(l.term_months)"),
        ("lenders", "Number of different lenders", "COUNT(DISTINCT l.lender)"),
    ],
    "disbursements": [
        ("loans_first_disbursed", "Number of loans first disbursed", "COUNT(*)"),
        ("first_disbursed_loan_amount", "Approved amount of the loans first disbursed, in dollars (the data has no disbursed-dollar figure)", "SUM(l.gross_approval)"),
        ("avg_days_to_disburse", "Average days from approval to first disbursement", "AVG(DATEDIFF(l.first_disbursement_date, l.approval_date))"),
    ],
    "payoffs": [
        ("loans_paid_off", "Number of loans paid in full", "COUNT(*)"),
        ("paid_off_loan_amount", "Approved amount of the loans paid in full, in dollars", "SUM(l.gross_approval)"),
        ("avg_months_to_payoff", "Average months from approval to being paid in full", "AVG(TIMESTAMPDIFF(MONTH, l.approval_date, l.paid_in_full_date))"),
    ],
    "charge_offs": [
        ("loans_charged_off", "Number of loans charged off", "COUNT(*)"),
        ("amount_charged_off", "Total balance charged off, in dollars", "COALESCE(SUM(l.charge_off_amount), 0)"),
        ("avg_charge_off", "Average balance charged off per charged-off loan, in dollars", "AVG(l.charge_off_amount)"),
        ("avg_months_to_charge_off", "Average months from approval to charge-off", "AVG(TIMESTAMPDIFF(MONTH, l.approval_date, l.charge_off_date))"),
        ("share_of_original_lost", "Amount charged off as a percentage of what those loans were approved for", "100e0 * COALESCE(SUM(l.charge_off_amount), 0) / NULLIF(SUM(l.gross_approval), 0)"),
    ],
}

YN = {"Y": "yes", "N": "no"}
# name, meaning, column, where its values come from: None = group only, dict = fixed values with labels, str = SQL that lists them
FIELDS = [
    ("project_state", "State where the business is located. This is what \"state\" means when nothing else is said.", "l.project_state", "states"),
    ("borrower_state", "State in the borrower's mailing address", "l.borrower_state", "states"),
    ("lender_state", "State where the lender is based", "l.lender_state", "states"),
    ("district_office", "SBA district office for the loan", "l.district_office", "SELECT DISTINCT district_office FROM loans ORDER BY 1"),
    ("project_county", "County where the business is located", "l.project_county", None),
    ("lender", "Name of the lender. Can be filtered only to the 30 largest lenders listed.", "l.lender",
     "SELECT lender FROM loans GROUP BY 1 ORDER BY COUNT(*) DESC, 1 LIMIT 30"),
    ("industry_sector", "Broad industry group (NAICS sector)", "l.industry_sector",
     "SELECT DISTINCT industry_sector FROM loans WHERE industry_sector <> 'Not recorded' ORDER BY 1"),
    ("industry", "Detailed industry (NAICS description), over 1,000 values", "l.industry", None),
    ("is_franchise", "Whether the business is a franchise", "l.is_franchise", YN),
    ("franchise_name", "Franchise brand", "l.franchise_name", None),
    ("business_type", "Legal form of the business", "l.business_type", "SELECT DISTINCT business_type FROM loans WHERE business_type <> '' ORDER BY 1"),
    ("business_age", "Age of the business as recorded on the loan. The categories overlap because the form changed over the years.", "l.business_age",
     "SELECT DISTINCT business_age FROM loans WHERE business_age <> '' ORDER BY 1"),
    ("processing_method", "SBA programme or delivery method the loan went through", "l.processing_method",
     "SELECT processing_method FROM loans GROUP BY 1 ORDER BY COUNT(*) DESC, 1"),
    ("loan_status", "Current status of the loan", "l.loan_status",
     {"P I F": "paid in full", "CHGOFF": "charged off", "CANCLD": "cancelled", "COMMIT": "approved, not yet disbursed", "EXEMPT": "disbursed and still open"}),
    ("rate_type", "Fixed or variable interest rate", "l.rate_type", {"F": "fixed", "V": "variable"}),
    ("revolver", "Whether the loan is a revolving line of credit (no = term loan)", "l.revolver", YN),
    ("collateral", "Whether the loan has collateral", "l.collateral", YN),
    ("sold_secondary", "Whether the loan was sold on the secondary market. Only \"yes\" is recorded reliably.", "l.sold_secondary", {"Y": "yes"}),
    ("loan_size_band", "Approved amount, in bands", "l.loan_size_band", "SELECT DISTINCT loan_size_band FROM loans ORDER BY 1"),
    ("term_band", "Loan term, in bands", "l.term_band", "SELECT DISTINCT term_band FROM loans WHERE term_band <> 'Not recorded' ORDER BY 1"),
]
# Time fields are worked out from the dataset's own date ({d}). Group only.
TIME_FIELDS = [
    ("fiscal_year", "SBA fiscal year of the dataset's date (FY2021 is 1 Oct 2020 to 30 Sep 2021)", "YEAR({d}) + (MONTH({d}) >= 10)"),
    ("calendar_year", "Calendar year of the dataset's date", "YEAR({d})"),
    ("quarter", "Calendar quarter of the dataset's date, like 2024-Q1", "CONCAT(YEAR({d}), '-Q', QUARTER({d}))"),
    ("month", "Month of the dataset's date, like 2024-03", "DATE_FORMAT({d}, '%Y-%m')"),
]


def db(query, database=DB):
    out = subprocess.run(["docker", "exec", "-i", "fineract-exp", "mariadb", "-uroot", "-pexp", "--batch", "--skip-column-names", database],
                         input=query, capture_output=True, text=True)
    if out.returncode:
        raise RuntimeError(out.stderr.strip())
    return [line.split("\t") for line in out.stdout.splitlines()]


def build_catalog():
    """Reads the shared measures and the stored values, and returns the whole catalog as one dict."""
    shared = json.load(open(os.path.join(HERE, "..", "stage1", "measures.json")))["measures"]
    by_name = {m["name"]: m["sql"] for m in shared}

    def expand(sql):                      # a shared measure may be built from other shared measures: {{name}}
        while "{{" in sql:
            a = sql.index("{{"); b = sql.index("}}", a)
            sql = sql[:a] + "(" + by_name[sql[a + 2:b]] + ")" + sql[b + 2:]
        return sql

    measures = {}
    for m in shared:
        measures["approvals." + m["name"]] = {"meaning": m["meaning"], "sql": expand(m["sql"]), "from": "stage1/measures.json"}
    measures["approvals.charged_off_loans"]["meaning"] = "Of the loans approved, how many have since been charged off"
    measures["approvals.charge_off_amount"]["meaning"] = "Of the loans approved, the total balance since charged off, in dollars"
    for ds, rows in EXTRA.items():
        for name, meaning, sql in rows:
            measures[ds + "." + name] = {"meaning": meaning, "sql": sql, "from": "picker/pick.py"}

    states = [r[0] for r in db("SELECT DISTINCT project_state FROM loans UNION SELECT DISTINCT borrower_state FROM loans "
                               "UNION SELECT DISTINCT lender_state FROM loans ORDER BY 1") if r and r[0]]
    fields = {}
    for name, meaning, sql, src in FIELDS:
        if src is None:
            values = None
        elif isinstance(src, dict):
            values = src
        elif src == "states":
            values = {s: "" for s in states}
        else:
            values = {r[0]: "" for r in db(src)}
        fields[name] = {"meaning": meaning, "sql": sql, "values": values}
    for name, meaning, sql in TIME_FIELDS:
        fields[name] = {"meaning": meaning, "sql": sql, "values": None, "time": True}
    return {"as_of": AS_OF.isoformat(), "datasets": DATASETS, "measures": measures, "fields": fields}


def load_catalog():
    return json.load(open(os.path.join(HERE, "catalog.json")))


# ---- the check: every part of a pick must be in the catalog, or the pick is refused -------------------------------

def month_start(text):
    y, m = text.split("-")
    return datetime.date(int(y), int(m), 1)


def month_end(d):
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


def add_months(d, n):
    k = d.year * 12 + d.month - 1 + n
    return datetime.date(k // 12, k % 12 + 1, 1)


def date_range(period):
    """(first day, last day) for a period pick, or None for all dates. Nothing after the as-of date is included."""
    kind = period.get("kind")
    if kind == "all":
        need, got = set(), None
    elif kind == "calendar_years":
        need = {"from", "to"}; a, b = int(period["from"]), int(period["to"])
        got = (datetime.date(a, 1, 1), datetime.date(b, 12, 31))
    elif kind == "fiscal_years":
        need = {"from", "to"}; a, b = int(period["from"]), int(period["to"])
        got = (datetime.date(a - 1, 10, 1), datetime.date(b, 9, 30))
    elif kind == "months":
        need = {"from", "to"}
        got = (month_start(period["from"]), month_end(month_start(period["to"])))
    elif kind == "last_n":
        need = {"unit", "n"}; n = period["n"]
        if type(n) is not int or not 1 <= n <= MAX_N:
            raise ValueError("n must be a whole number from 1 to %d" % MAX_N)
        if period["unit"] == "days":
            got = (AS_OF - datetime.timedelta(days=n - 1), AS_OF)
        elif period["unit"] in ("months", "years"):
            got = (add_months(AS_OF.replace(day=1), -(n * (12 if period["unit"] == "years" else 1) - 1)), AS_OF)
        else:
            raise ValueError("unit must be days, months or years")
    else:
        raise ValueError("unknown period kind %r" % kind)
    if set(period) - {"kind"} != need:
        raise ValueError("period %s takes exactly: %s" % (kind, ", ".join(sorted(need)) or "nothing else"))
    if got is None:
        return None
    a, b = got
    if not (datetime.date(2009, 1, 1) <= a <= b <= datetime.date(2026, 12, 31)):
        raise ValueError("period is outside 2009 to 2026 or runs backwards")
    return a, min(b, AS_OF)


def check(pick, cat):
    """Returns a list of reasons the pick is refused. Empty list = every part is in the catalog."""
    bad = []
    if not isinstance(pick, dict):
        return ["not an object"]
    status = pick.get("status")
    if status in ("cannot_answer", "unclear"):
        return []
    if status != "ok":
        return ["status must be ok, cannot_answer or unclear"]
    extra = set(pick) - {"id", "status", "measures", "group_by", "filters", "period", "top"}
    if extra:
        bad.append("unknown keys: %s" % ", ".join(sorted(extra)))
    ms = pick.get("measures")
    if not isinstance(ms, list) or not 1 <= len(ms) <= MAX_MEASURES or len(set(map(str, ms))) != len(ms):
        bad.append("measures must be a list of 1 to %d different names" % MAX_MEASURES)
        ms = []
    for m in ms:
        if m not in cat["measures"]:
            bad.append("measure not in the list: %r" % (m,))
    if len({str(m).split(".")[0] for m in ms}) > 1:
        bad.append("measures come from more than one dataset")
    gs = pick.get("group_by", [])
    if not isinstance(gs, list) or len(gs) > MAX_GROUPS or len(set(map(str, gs))) != len(gs):
        bad.append("group_by must be a list of at most %d different fields" % MAX_GROUPS)
        gs = []
    for g in gs:
        if g not in cat["fields"]:
            bad.append("group_by field not in the list: %r" % (g,))
    fs = pick.get("filters", [])
    if not isinstance(fs, list):
        bad.append("filters must be a list"); fs = []
    seen = set()
    for f in fs:
        if not isinstance(f, dict) or set(f) != {"field", "op", "values"}:
            bad.append("a filter needs exactly field, op, values"); continue
        field = cat["fields"].get(f["field"]) if isinstance(f["field"], str) else None
        if not field or not field["values"]:
            bad.append("field cannot be filtered: %r" % (f["field"],)); continue
        if f["field"] in seen:
            bad.append("field filtered twice: %s" % f["field"])
        seen.add(f["field"])
        if f["op"] not in ("is", "is_not"):
            bad.append("op must be is or is_not")
        vs = f["values"]
        if not isinstance(vs, list) or not vs:
            bad.append("filter values must be a non-empty list"); continue
        for v in vs:
            if v not in field["values"]:
                bad.append("value not stored for %s: %r" % (f["field"], v))
    try:
        date_range(pick.get("period") if isinstance(pick.get("period"), dict) else {})
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        bad.append("period: %s" % e)
    top = pick.get("top")
    if top is not None:
        if (not isinstance(top, dict) or set(top) != {"n", "order"} or type(top["n"]) is not int or not 1 <= top["n"] <= MAX_N
                or top["order"] not in ("highest", "lowest")):
            bad.append("top must be null or {n: 1 to %d, order: highest or lowest}" % MAX_N)
        elif not gs:
            bad.append("top needs a group_by")
    return bad


# ---- the assembler: a checked pick becomes one read-only query ---------------------------------------------------

def quote(v):
    return "'" + v.replace("\\", "\\\\").replace("'", "''") + "'"


def canonical(pick):
    """The same pick written one way, so two picks that differ only in order or in how a period is said compare equal."""
    if pick.get("status") != "ok":
        return {"status": pick.get("status")}
    r = date_range(pick["period"])
    top = pick.get("top")
    return {
        "status": "ok",
        "measures": sorted(pick["measures"]),
        "group_by": sorted(pick.get("group_by", [])),
        "filters": sorted([f["field"], f["op"], sorted(f["values"])] for f in pick.get("filters", [])),
        "dates": [r[0].isoformat(), r[1].isoformat()] if r else None,
        "top": [top["n"], top["order"], pick["measures"][0]] if top else None,   # a top list is ranked by the first measure picked
    }


def where_parts(c, cat):
    """The conditions of a canonical pick: the dataset's date is present, the period, and the filters."""
    d = cat["datasets"][c["measures"][0].split(".")[0]]["date"]
    where = ["%s IS NOT NULL" % d]
    if c["dates"]:
        where.append("%s BETWEEN '%s' AND '%s'" % (d, c["dates"][0], c["dates"][1]))
    for field, op, values in c["filters"]:
        where.append("%s %s (%s)" % (cat["fields"][field]["sql"].format(d=d), "IN" if op == "is" else "NOT IN", ", ".join(quote(v) for v in values)))
    return where


def assemble(pick, cat, dates=None):
    """SQL for a pick that passed check(). Column order: group fields A to Z, then measures A to Z.
    dates = (first day, last day) replaces the pick's own period; the decision board uses it for "the period before"."""
    c = canonical(pick)
    if dates:
        c["dates"] = [dates[0].isoformat(), dates[1].isoformat()]
    ds = cat["datasets"][c["measures"][0].split(".")[0]]
    d = ds["date"]
    groups = [(g, cat["fields"][g]["sql"].format(d=d)) for g in c["group_by"]]
    cols = ["%s AS `%s`" % (sql, g) for g, sql in groups]
    cols += ["%s AS `%s`" % (cat["measures"][m]["sql"], m.split(".")[1]) for m in c["measures"]]
    where = where_parts(c, cat)
    sql = "SELECT " + ",\n       ".join(cols) + "\n" + FROM + "\nWHERE " + "\n  AND ".join(where)
    if groups:
        sql += "\nGROUP BY " + ", ".join(str(i + 1) for i in range(len(groups)))
        if c["top"]:
            first = "`%s`" % c["top"][2].split(".")[1]
            sql += "\nORDER BY %s %s, %s\nLIMIT %d" % (first, "DESC" if c["top"][1] == "highest" else "ASC",
                                                        ", ".join(str(i + 1) for i in range(len(groups))), c["top"][0])
        else:
            sql += "\nORDER BY " + ", ".join(str(i + 1) for i in range(len(groups)))
    return sql


# ---- what the model is shown ---------------------------------------------------------------------------------------

def catalog_text(cat):
    out = ["# Catalog", "",
           "Everything you may pick is on this page. Today is %s (the date of the data)." % cat["as_of"], "",
           "## Datasets and their measures", "",
           "All four datasets are the same loans, counted by a different date. Pick the dataset by which date the request is about.", ""]
    for ds, info in cat["datasets"].items():
        out += ["### %s" % ds, info["meaning"], ""]
        out += ["- `%s`: %s" % (m, v["meaning"]) for m, v in cat["measures"].items() if m.startswith(ds + ".")]
        out.append("")
    out += ["## Fields", "",
            "Every field works with every dataset. A field marked \"group only\" can go in group_by but not in filters.", ""]
    shared_states = None
    for name, f in cat["fields"].items():
        if f["values"] is None:
            out.append("- `%s`: %s. Group only." % (name, f["meaning"].rstrip(".")))
        elif name.endswith("_state"):
            shared_states = f["values"]
            out.append("- `%s`: %s. Values: the state codes listed below." % (name, f["meaning"].rstrip(".")))
        elif len(f["values"]) <= 6:
            vals = ", ".join("`%s`%s" % (v, " (%s)" % label if label else "") for v, label in f["values"].items())
            out.append("- `%s`: %s. Values: %s" % (name, f["meaning"].rstrip("."), vals))
        else:
            out.append("- `%s`: %s. Values: see the list below." % (name, f["meaning"].rstrip(".")))
    out += ["", "### State codes (for project_state, borrower_state, lender_state)", "", ", ".join(shared_states), ""]
    for name, f in cat["fields"].items():
        if f["values"] and not name.endswith("_state") and len(f["values"]) > 6:
            out += ["### Values of %s" % name, ""] + ["- `%s`" % v for v in f["values"]] + [""]
    return "\n".join(out)


if __name__ == "__main__":
    if sys.argv[1:2] == ["catalog"]:
        cat = build_catalog()
        json.dump(cat, open(os.path.join(HERE, "catalog.json"), "w"), indent=1)
        os.makedirs(os.path.join(HERE, "pack"), exist_ok=True)
        open(os.path.join(HERE, "pack", "CATALOG.md"), "w").write(catalog_text(cat))
        print("%d datasets, %d measures, %d fields, %d stored values" % (
            len(cat["datasets"]), len(cat["measures"]), len(cat["fields"]),
            sum(len(f["values"]) for f in cat["fields"].values() if f["values"])))
    elif sys.argv[1:2] == ["sql"]:
        cat = load_catalog(); p = json.loads(sys.argv[2]); bad = check(p, cat)
        print("\n".join("REFUSED: " + b for b in bad) if bad else assemble(p, cat))
    else:
        print(__doc__)
