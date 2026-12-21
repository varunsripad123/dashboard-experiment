"""The decision board (board/board.py) run on related tables: same engine, same page, with the cross-table query
builder (rel.py) in place of the single-table one.

  python3 relational/board_rel.py       writes relational/out/board.json and relational/out/board.html

Nothing in the board's arithmetic changes. This file only tells it where queries come from.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "board"))
import board as B
import rel as R


class Queries:
    """What board.py asks of its query builder, answered by rel.py."""
    DB = R.DB
    add_months = staticmethod(R.add_months)
    quote = staticmethod(R.quote)
    db = staticmethod(R.db)
    check = staticmethod(R.check)

    @staticmethod
    def load_catalog():
        m = R.load_model()
        for name, d in m["measures"].items():
            d["from"] = "relational/model.json"
            d["sql"] = d.get("formula") or "%s on the %s table" % (d["agg"], d["table"])
        return m

    @staticmethod
    def assemble(pick, model, dates=None):
        return R.assemble(pick, model, dates)

    @staticmethod
    def date_range(period):
        return R.date_range(period, MODEL)

    @staticmethod
    def canonical(pick):
        r = R.date_range(pick["period"], MODEL)
        return {"measures": list(pick["measures"]), "group_by": list(pick.get("group_by", [])),
                "filters": [[f["field"], f["op"], sorted(f["values"])] for f in pick.get("filters", [])],
                "dates": [r[0].isoformat(), r[1].isoformat()] if r else None}


def breakdown(rule, model, database, label, by, measures, dates=None):
    """One flagged row split by another field: the rule's own pick, narrowed to the row, grouped by `by`.
    It goes through the same check as any pick, so a breakdown that would repeat rows is refused like any other."""
    pick = dict(rule["pick"]); group = pick.get("group_by", [])
    if label == R.NONE or (group and by == group[0]):
        return {}, ""                      # a row with no value cannot be narrowed to; nothing is said about it
    pick.update(measures=list(measures), group_by=[by], top=None, keep_empty=False,
                filters=list(pick.get("filters", [])) + ([{"field": group[0], "op": "is", "values": [label]}] if group else []))
    if not dates and not any(model["measures"][b].get("date") for b in R.base_measures(model, measures)):
        pick["period"] = {"kind": "all"}
    bad = R.check(pick, model)
    if bad:
        raise ValueError("rule %s: explain by %s: %s" % (rule["id"], by, "; ".join(bad)))
    sql = R.assemble(pick, model, dates)
    return {r[0]: [None if v == "NULL" else float(v) for v in r[1:]] for r in R.db(sql, database)}, sql


MODEL = Queries.load_catalog()
B.P = Queries
B.breakdown = breakdown
B.UNITS.update({name: {"$": "$", "%": "%"}.get(m.get("unit"), "") for name, m in MODEL["measures"].items()})
B.NOUNS.update({"client_branch": "branch", "client_region": "region", "officer": "officer", "officer_branch": "officer's branch",
                "taken_at_branch": "branch", "product": "product", "lending_group": "lending group", "loan_status": "status"})

if __name__ == "__main__":
    board = B.build(database=R.DB, rules_file=os.path.join(HERE, "rules.json"), decisions_file=os.path.join(HERE, "decisions.json"),
                    data="Made-up loan book in Apache Fineract's tables")
    B.write(board, os.path.join(HERE, "out"))
