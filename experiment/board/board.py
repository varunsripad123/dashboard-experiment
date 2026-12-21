"""Decision board: works out which numbers need a person's attention, and writes one page that shows only those.

No model is used here. The rules are in rules.json, the numbers come from the catalog's measures (picker/catalog.json),
the queries are built by the same assembler the picker uses (picker/pick.py), and the comparison with each rule's
limit is plain arithmetic in this file.

  python3 board/board.py            write board/out/board.json and board/out/board.html
"""
import datetime, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "picker"))
import pick as P

LEVELS = {"ok": 0, "watch": 1, "act": 2}
UNITS = {  # how each measure is written on the page
    "approvals.charge_off_rate": "%", "approvals.loss_rate_dollars": "%", "approvals.guaranteed_share": "%",
    "charge_offs.share_of_original_lost": "%", "approvals.avg_interest_rate": "%",
    "approvals.gross_approved": "$", "approvals.sba_guaranteed": "$", "approvals.charge_off_amount": "$", "approvals.avg_loan_size": "$",
    "charge_offs.amount_charged_off": "$", "charge_offs.avg_charge_off": "$", "payoffs.paid_off_loan_amount": "$",
    "disbursements.first_disbursed_loan_amount": "$", "disbursements.avg_days_to_disburse": " days",
}


def fmt(x, unit):
    if x is None:
        return "none"
    if unit == "$":
        return "$%sM" % format(x / 1e6, ",.1f") if abs(x) >= 1e6 else "$%s" % format(round(x), ",")
    if unit == "%":
        return "%.1f%%" % x
    if unit == " days":
        return "%.0f days" % x
    return format(round(x), ",")


def previous_range(a, b):
    """The period of the same length that ends the day before `a`. Whole months stay whole months."""
    if a.day == 1 and (b + datetime.timedelta(days=1)).day == 1:
        months = (b.year - a.year) * 12 + b.month - a.month + 1
        return P.add_months(a, -months), a - datetime.timedelta(days=1)
    days = (b - a).days + 1
    return a - datetime.timedelta(days=days), a - datetime.timedelta(days=1)


def run(pick, cat, database, dates=None):
    """{group label: {measure: number}} for a pick, plus the query that produced it."""
    sql = P.assemble(pick, cat, dates)
    c = P.canonical(pick)
    out = {}
    for row in P.db(sql, database):
        k = len(c["group_by"])
        label = " / ".join(row[:k]) if k else "All loans"
        out[label] = {m: (None if v == "NULL" else float(v)) for m, v in zip(c["measures"], row[k:])}
    return out, sql


def level_of(x, check, direction):
    """ok, watch or act for a number against a rule's two lines. A number that is missing is "unknown", never ok:
    a row that could not be checked must not look the same as a row that passed."""
    if x is None:
        return "unknown"
    if direction in ("above", "up"):
        return "act" if x >= check["act"] else "watch" if x >= check["watch"] else "ok"
    if direction == "below":
        return "act" if x <= check["act"] else "watch" if x <= check["watch"] else "ok"
    return "act" if x <= -check["act"] else "watch" if x <= -check["watch"] else "ok"


def rule_text(rule, cat):
    """The rule in words, written by code from the rule itself, so the page cannot say something the rule does not."""
    c = rule["check"]; u = UNITS.get(rule["watch"], "")
    thing = "a row"
    if c["type"] == "limit":
        way = "less" if c["direction"] == "below" else "more"
        t = "Flag %s when the number is %s or %s (watch) or %s or %s (act)." % (thing, fmt(c["watch"], u), way, fmt(c["act"], u), way)
    elif c["type"] == "change":
        way = "risen" if c["direction"] == "up" else "fallen"
        t = "Flag %s when the number has %s by %s%% or more (watch) or %s%% or more (act) against the period of the same length just before." % (
            thing, way, c["watch"], c["act"])
    else:
        t = "Flag %s when it is %s%% or more (watch) or %s%% or more (act) of the total across all rows." % (thing, c["watch"], c["act"])
    s = rule.get("size")
    if s:
        t += " Only rows with at least %s %s%s are checked." % (
            fmt(s["at_least"], UNITS.get(s["measure"], "")), s.get("label") or cat["measures"][s["measure"]]["meaning"].lower(),
            " in the period before" if s.get("on") == "previous" else "")
    return t


NOUNS = {"lender": "lender", "industry_sector": "sector", "project_state": "state", "loan_size_band": "loan size",
         "processing_method": "processing method", "business_age": "business age", "district_office": "district office", "term_band": "term"}
LOAN_COLUMNS = {  # what a loan row on the page may show; the rules file picks its sort column from these names
    "approval_date": ("Approved", "l.approval_date", "date"), "lender": ("Lender", "l.lender", ""), "industry": ("Industry", "l.industry", ""),
    "project_state": ("State", "l.project_state", ""), "processing_method": ("Method", "l.processing_method", ""),
    "gross_approval": ("Amount approved", "l.gross_approval", "$"), "loan_status": ("Status", "l.loan_status", ""),
    "charge_off_date": ("Charged off on", "l.charge_off_date", "date"), "charge_off_amount": ("Amount charged off", "l.charge_off_amount", "$"),
    "first_disbursement_date": ("First disbursed", "l.first_disbursement_date", "date"),
    "days_to_disburse": ("Days to disburse", "DATEDIFF(l.first_disbursement_date, l.approval_date)", " days"),
}


def item_where(rule, cat, label, dates=None, extra=()):
    """The conditions that pick out one item's loans: the rule's period and filters, plus the item's own value."""
    c = P.canonical(rule["pick"])
    if dates:
        c["dates"] = [dates[0].isoformat(), dates[1].isoformat()]
    d = cat["datasets"][c["measures"][0].split(".")[0]]["date"]
    where = P.where_parts(c, cat)
    if c["group_by"]:
        col = cat["fields"][c["group_by"][0]]["sql"].format(d=d)
        where.append("%s IS NULL" % col if label == "NULL" else "%s = %s" % (col, P.quote(label)))
    for f in extra:
        field = cat["fields"][f["field"]]
        if any(v not in (field["values"] or {}) for v in f["values"]):
            raise ValueError("rule %s: loans filter value not in the catalog" % rule["id"])
        where.append("%s %s (%s)" % (field["sql"], "IN" if f["op"] == "is" else "NOT IN", ", ".join(P.quote(v) for v in f["values"])))
    return where


def breakdown(rule, cat, database, label, by, measures, dates=None):
    """{value of `by`: [numbers]} for one item, and the query."""
    ds = rule["pick"]["measures"][0].split(".")[0]
    if by not in cat["fields"] or any(m not in cat["measures"] or m.split(".")[0] != ds for m in measures):
        raise ValueError("rule %s: explain names something outside the catalog or the rule's dataset" % rule["id"])
    d = cat["datasets"][ds]["date"]
    sql = "SELECT %s AS `%s`,\n       %s\n%s\nWHERE %s\nGROUP BY 1" % (
        cat["fields"][by]["sql"].format(d=d), by, ",\n       ".join("%s AS `%s`" % (cat["measures"][m]["sql"], m.split(".")[1]) for m in measures),
        P.FROM, "\n  AND ".join(item_where(rule, cat, label, dates)))
    return {r[0]: [None if v == "NULL" else float(v) for v in r[1:]] for r in P.db(sql, database)}, sql


def infer(rule, cat, database, label, dates, prev_dates):
    """Short statements about what is inside one flagged item. Each is a breakdown query and a sentence filled in by code."""
    out = []
    for e in rule.get("explain", []):
        noun = NOUNS.get(e["by"], e["by"]); kind = e["kind"]
        if kind == "share":      # how concentrated an amount is
            m = e["measure"]; u = UNITS.get(m, "")
            now, sql = breakdown(rule, cat, database, label, e["by"], [m])
            total = sum(v[0] or 0 for v in now.values())
            top = [kv for kv in sorted(now.items(), key=lambda kv: (-(kv[1][0] or 0), kv[0]))[:3] if (kv[1][0] or 0) > 0]
            if total <= 0:
                continue
            text = "By %s: the top %d of %s hold %.0f%% of %s. %s." % (
                noun, len(top), format(len(now), ","), 100.0 * sum(v[0] or 0 for _, v in top) / total, e["of"],
                ", ".join("%s %.0f%%" % (k, 100.0 * (v[0] or 0) / total) for k, v in top))
            parts = [{"label": k, "value": v[0], "share": 100.0 * (v[0] or 0) / total} for k, v in top]
        elif kind == "delta":    # which parts moved the number
            m = rule["watch"]; u = UNITS.get(m, ""); up = rule["check"]["direction"] == "up"
            now, sql = breakdown(rule, cat, database, label, e["by"], [m])
            before, _ = breakdown(rule, cat, database, label, e["by"], [m], prev_dates)
            moves = {k: (now.get(k, [0])[0] or 0) - (before.get(k, [0])[0] or 0) for k in set(now) | set(before)}
            top = [kv for kv in sorted(moves.items(), key=lambda kv: (-kv[1] if up else kv[1], kv[0])) if (kv[1] > 0) == up and kv[1] != 0][:3]
            if not top:
                continue
            net = sum(moves.values()); word = "up" if up else "down"
            text = "By %s, the biggest moves %s: %s. The whole change is %s %s." % (
                noun, word, ", ".join("%s %s" % (k, fmt(abs(v), u)) for k, v in top), "up" if net >= 0 else "down", fmt(abs(net), u))
            parts = [{"label": k, "value": v} for k, v in top]
        else:                    # "worst" / "worst_low": where the watched number is highest (or lowest) inside the item
            m = rule["watch"]; u = UNITS.get(m, ""); sm = e["size"]["measure"]
            now, sql = breakdown(rule, cat, database, label, e["by"], [m, sm])
            big = [(k, v) for k, v in now.items() if v[0] is not None and (v[1] or 0) >= e["size"]["at_least"]]
            low = kind == "worst_low"
            top = sorted(big, key=lambda kv: (kv[1][0] if low else -kv[1][0], kv[0]))[:2]
            if not top:
                continue
            text = "By %s (those with at least %s %s): %s is %s." % (
                noun, fmt(e["size"]["at_least"], UNITS.get(sm, "")), e["size"]["label"], "lowest" if low else "highest",
                ", then ".join("%s at %s" % (k, fmt(v[0], u)) for k, v in top))
            parts = [{"label": k, "value": v[0], "size": v[1]} for k, v in top]
        out.append({"by": e["by"], "kind": kind, "text": text, "parts": parts, "query": sql})
    return out


def loans_behind(rule, cat, database, label):
    """The largest loans behind one item, and how many there are in all. No borrower names: the table does not hold them."""
    spec = rule.get("loans")
    if not spec:
        return None
    cols = spec["columns"]
    if spec["sort"] not in cols or any(c not in LOAN_COLUMNS for c in cols):
        raise ValueError("rule %s: loans names a column that is not allowed" % rule["id"])
    where = "\n  AND ".join(item_where(rule, cat, label, None, spec.get("filters", [])))
    sql = "SELECT %s\n%s\nWHERE %s\nORDER BY %s DESC\nLIMIT %d" % (
        ", ".join("%s AS `%s`" % (LOAN_COLUMNS[c][1], c) for c in cols), P.FROM, where, LOAN_COLUMNS[spec["sort"]][1], spec.get("show", 10))
    count = int(P.db("SELECT COUNT(*)\n%s\nWHERE %s" % (P.FROM, where), database)[0][0])
    rows = []
    for r in P.db(sql, database):
        row = []
        for c, v in zip(cols, r):
            u = LOAN_COLUMNS[c][2]
            row.append("" if v == "NULL" else fmt(float(v), u) if u in ("$", " days") else v)
        rows.append(row)
    return {"total": count, "what": spec["what"], "sorted_by": LOAN_COLUMNS[spec["sort"]][0], "columns": [LOAN_COLUMNS[c][0] for c in cols],
            "right": [LOAN_COLUMNS[c][2] in ("$", " days") for c in cols], "rows": rows, "query": sql}


def evaluate(rule, cat, database=None):
    """One rule against the data. Returns the rule's card for the board."""
    bad = P.check(rule["pick"], cat)
    if bad or rule["watch"] not in rule["pick"]["measures"]:
        raise ValueError("rule %s: %s" % (rule["id"], bad or "watch is not one of the pick's measures"))
    database = database or P.DB
    c = rule["check"]; w = rule["watch"]; u = UNITS.get(w, ""); size = rule.get("size")
    cur, sql = run(rule["pick"], cat, database)
    dates = P.date_range(rule["pick"]["period"])
    prev, prev_sql, prev_dates = {}, None, None
    if c["type"] == "change" or (size and size.get("on") == "previous"):
        prev_dates = previous_range(*dates)
        prev, prev_sql = run(rule["pick"], cat, database, prev_dates)
    total = sum(v[w] or 0 for v in cur.values())
    items, rows, skipped = [], [], 0
    for label in sorted(set(cur) | set(prev)):
        now = cur.get(label, {}).get(w); before = prev.get(label, {}).get(w)
        if size:
            sv = (prev if size.get("on") == "previous" else cur).get(label, {}).get(size["measure"])
            if sv is None or sv < size["at_least"]:
                skipped += 1
                continue
        item = {"label": label, "value": now, "value_text": fmt(now if now is not None else 0, u)}
        if size and size["measure"] != w:
            item["size_text"] = "%s %s" % (fmt(sv, UNITS.get(size["measure"], "")), size.get("label") or cat["measures"][size["measure"]]["meaning"].lower())
        if c["type"] == "limit":
            item["level"] = level_of(now, c, c["direction"])
            item["why"] = "%s. Watch at %s, act at %s." % (item["value_text"], fmt(c["watch"], u), fmt(c["act"], u))
            if now is None:
                item["value_text"] = "no value"; item["why"] = "The number could not be worked out for this row, so it was not checked."
        elif c["type"] == "share":
            share = 100.0 * (now or 0) / total if total else 0.0
            item["level"] = level_of(share, c, "above"); item["compare"] = share
            item["why"] = "%.1f%% of the total (%s of %s). Watch at %s%%, act at %s%%." % (share, item["value_text"], fmt(total, u), c["watch"], c["act"])
        else:
            if not before:
                # nothing to compare with: worth a look if it is going up from nothing, not a fall
                item["level"] = "watch" if c["direction"] == "up" and now else "ok"
                item["why"] = "%s now, nothing in the period before." % item["value_text"]
            else:
                change = 100.0 * ((now or 0) - before) / before
                item["level"] = level_of(change, c, c["direction"]); item["compare"] = change
                item["why"] = "%s now, %s in the period before: %s %.1f%%. Watch at %s%%, act at %s%%." % (
                    item["value_text"], fmt(before, u), "up" if change >= 0 else "down", abs(change), c["watch"], c["act"])
        item["before_text"] = fmt(before, u) if c["type"] == "change" and before else None
        rows.append({k: item.get(k) for k in ("label", "level", "value_text", "before_text", "compare", "size_text")})
        if item["level"] in ("watch", "act"):
            item["inference"] = infer(rule, cat, database, label, dates, prev_dates)
            item["loans"] = loans_behind(rule, cat, database, label)
            items.append(item)
    order = lambda i: (-LEVELS[i["level"]], -abs(i["compare"] if i.get("compare") is not None else i.get("value") or 0))
    items.sort(key=order)
    checked = len(rows)
    p = P.canonical(rule["pick"])
    if len(p["group_by"]) > 1:
        raise ValueError("rule %s: a rule splits by one field at most" % rule["id"])
    return {
        "id": rule["id"], "title": rule["title"], "owner": rule["owner"], "action": rule["action"],
        "rule_text": rule_text(rule, cat), "checked": checked, "not_checked": skipped, "items": items, "rows": rows,
        "could_not_check": sum(r["level"] == "unknown" for r in rows),
        "compare_kind": c["type"], "split_by": NOUNS.get(p["group_by"][0], p["group_by"][0]) if p["group_by"] else None,
        "level": max([i["level"] for i in items], key=LEVELS.get, default="ok"),
        "made_from": {
            "measures": [{"name": m, "meaning": cat["measures"][m]["meaning"], "defined_in": cat["measures"][m]["from"], "sql": cat["measures"][m]["sql"]} for m in p["measures"]],
            "split_by": [{"name": g, "meaning": cat["fields"][g]["meaning"]} for g in p["group_by"]],
            "filters": ["%s %s %s" % (f, "is" if op == "is" else "is not", ", ".join(vs)) for f, op, vs in p["filters"]],
            "dates": p["dates"], "previous_dates": [d.isoformat() for d in prev_dates] if prev_dates else None,
            "query": sql, "previous_query": prev_sql,
        },
    }


def apply_decisions(cards, decisions, as_of):
    """Marks an item as decided when a recorded decision still covers it; otherwise says why it came back."""
    by_key = {(d["rule"], d["item"]): d for d in decisions}
    for card in cards:
        for item in card["items"]:
            d = by_key.get((card["id"], item["label"]))
            if not d:
                continue
            item["decision"] = d
            if d["until"] < as_of:
                item["reopened"] = "The decision of %s ran out on %s." % (d["on"], d["until"])
            elif LEVELS[item["level"]] > LEVELS[d["level"]]:
                item["reopened"] = "Decided on %s when it was at \"%s\". It is now at \"%s\"." % (d["on"], d["level"], item["level"])
            else:
                item["decided"] = True


def build(database=None, rules_file=None, decisions_file=None, data="U.S. SBA 7(a) loans, public snapshot"):
    cat = P.load_catalog()
    rules = json.load(open(rules_file or os.path.join(HERE, "rules.json")))["rules"]
    decisions = json.load(open(decisions_file or os.path.join(HERE, "decisions.json")))["decisions"]
    cards = [evaluate(r, cat, database or P.DB) for r in rules]
    apply_decisions(cards, decisions, cat["as_of"])
    return {"as_of": cat["as_of"], "data": data, "cards": cards}


def write(board, out):
    """Writes board.json and the one-file page, and prints a line per rule."""
    os.makedirs(out, exist_ok=True)
    json.dump(board, open(os.path.join(out, "board.json"), "w"), indent=1)
    page = open(os.path.join(HERE, "template.html")).read().replace("/*BOARD*/null", json.dumps(board).replace("</", "<\\/"))
    open(os.path.join(out, "board.html"), "w").write(page)
    n = {"act": 0, "watch": 0, "decided": 0}
    for c in board["cards"]:
        for i in c["items"]:
            n["decided" if i.get("decided") else i["level"]] += 1
        print("%-34s %-5s %2d flagged of %3d checked%s  %s" % (c["id"], c["level"], len(c["items"]), c["checked"],
              ", %d could not be checked" % c["could_not_check"] if c["could_not_check"] else "",
              ", ".join("%s (%s)" % (i["label"], i["level"]) for i in c["items"][:4])))
    print("needs action %d, watch %d, already decided %d, rules within limits %d of %d, rows that could not be checked %d" % (
        n["act"], n["watch"], n["decided"], sum(c["level"] == "ok" for c in board["cards"]), len(board["cards"]),
        sum(c["could_not_check"] for c in board["cards"])))


if __name__ == "__main__":
    board = build(decisions_file=sys.argv[sys.argv.index("--decisions") + 1] if "--decisions" in sys.argv else None)
    write(board, os.path.join(HERE, "out"))
