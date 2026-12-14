#!/usr/bin/env python3
"""Step 1, mechanical: lists every output column of every report with its formula, the tables it reads and
the conditions around it. No AI. Writes extracted/columns.json.
Usage: python3 extract.py"""
import os, re, json, sqlglot
from sqlglot import exp

HERE = os.path.dirname(os.path.abspath(__file__))


def clean(sql):
    """Report inputs like ${officeId} are not SQL; give them a parseable stand-in."""
    return re.sub(r"\$\{(\w+)\}", r"@\1", sql)


def norm(e):
    """Formula with table aliases removed and case folded, so the same formula written twice compares equal."""
    e = e.copy()
    for c in e.find_all(exp.Column):
        c.set("table", None)
    return re.sub(r"\s+", " ", e.sql(dialect="mysql").lower())


def main():
    ix = json.load(open(os.path.join(HERE, "reports", "index.json")))["reports"]
    out, failed = [], []
    for r in ix:
        sql = clean(open(os.path.join(HERE, "reports", r["file"])).read())
        try:
            tree = sqlglot.parse_one(sql, dialect="mysql")
        except Exception as e:
            failed.append((r["name"], str(e)[:80])); continue
        selects = list(tree.find_all(exp.Select))
        if not selects: failed.append((r["name"], "not a query")); continue
        top = tree if isinstance(tree, exp.Select) else selects[0]
        for depth, s in enumerate(selects):
            tables = sorted({t.name for t in s.find_all(exp.Table)})
            where = s.args.get("where")
            for col in s.expressions:
                inner = col.this if isinstance(col, exp.Alias) else col
                if not inner.find(exp.Column): continue
                out.append({"report_id": r["id"], "report": r["name"], "header": col.alias_or_name,
                            "outer": s is top, "aggregate": bool(inner.find(exp.AggFunc)),
                            "formula": inner.sql(dialect="mysql"), "normalized": norm(inner),
                            "tables": tables, "where": where.this.sql(dialect="mysql") if where else None})
    os.makedirs(os.path.join(HERE, "extracted"), exist_ok=True)
    json.dump(out, open(os.path.join(HERE, "extracted", "columns.json"), "w"), indent=1)
    print(f"{len(out)} column formulas from {len(ix) - len(failed)} of {len(ix)} reports")
    for f in failed: print("  could not parse:", f)


if __name__ == "__main__":
    main()
