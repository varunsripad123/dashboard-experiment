#!/usr/bin/env python3
"""Checks for a stage-1 dashboard folder (query.sql + spec.json + tests.json). Nothing here writes SQL:
the query is written and reviewed by people. Needs the test database (../setup/start_db.sh).

  python3 dash.py check    dashboards/loan-aging/v1.0        spec vs schema, query vs spec, then the tests
  python3 dash.py regress  dashboards/loan-aging/v1.0 dashboards/loan-aging/v1.1
  python3 dash.py churn    dashboards/loan-aging/v1.0 dashboards/loan-aging/v1.1
  python3 dash.py quality  dashboards/loan-aging/v1.3        values that break a data contract
  python3 dash.py describe dashboards/loan-aging/v1.0        plain-English summary from spec + tests
"""
import difflib, json, os, re, subprocess, sys
import jsonschema, sqlglot
from sqlglot import exp

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(HERE, "..", "setup", "run_sql.sh")
CASES = [("fineract_exp", c) for c in [("1", "-1", "."), ("2", "-1", "."), ("1", "USD", "."), ("1", "-1", ".2.")]] + \
        [("fineract_exp2", c) for c in [("1","-1","."), ("1","USD","."), ("1","EUR","."), ("1","KES","."), ("1","GBP","."),
         ("1","JPY","."), ("2","-1","."), ("3","-1","."), ("5","-1","."), ("25","-1","."), ("1","-1",".2."), ("2","-1",".2.4.")]]


def load(folder):
    spec = json.load(open(os.path.join(folder, "spec.json")))
    return spec, os.path.join(folder, spec["query"]), json.load(open(os.path.join(folder, spec["tests"])))


def run(sql_file, case, db):
    p = subprocess.run([RUN, sql_file, *case], capture_output=True, text=True, env={**os.environ, "DB": db})
    if p.returncode != 0:
        sys.exit(f"query failed: {p.stderr.strip()}")
    lines = [l.split("\t") for l in p.stdout.strip("\n").split("\n")] if p.stdout.strip() else []
    return (lines[0], lines[1:]) if lines else ([], [])


def mysql(sql, db=""):
    p = subprocess.run(["docker", "exec", "-i", "fineract-exp", "mariadb", "-uroot", "-pexp", "--batch"] + ([db] if db else []),
                       input=sql, capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit(f"database error: {p.stderr.strip()}")
    return p.stdout


def static_checks(folder):
    """Spec against the schema, and the query against the spec, without running anything."""
    spec, qfile, tests = load(folder)
    problems = []
    try:
        jsonschema.validate(spec, json.load(open(os.path.join(HERE, "spec.schema.json"))))
    except jsonschema.ValidationError as e:
        return [f"spec.json: {e.message}"]
    sql = open(qfile).read()
    used = set(re.findall(r"\$\{(\w+)\}", "\n".join(l.split("--")[0] for l in sql.split("\n"))))
    declared = {p["name"] for p in spec["parameters"]}
    if used != declared:
        problems.append(f"parameters: query uses {sorted(used)}, spec declares {sorted(declared)}")
    try:
        parsed = sqlglot.parse(re.sub(r"\$\{\w+\}", "1", sql), read="mysql")
    except sqlglot.errors.ParseError as e:
        return problems + [f"query.sql does not parse: {str(e).splitlines()[0]}"]
    parsed = [s for s in parsed if s is not None]
    if len(parsed) != 1 or not isinstance(parsed[0], (exp.Select, exp.Union)):
        return problems + ["query.sql must be exactly one SELECT statement (read-only)"]
    tree = parsed[0]
    ctes = {c.alias for c in tree.find_all(exp.CTE)}
    tables = {t.name for t in tree.find_all(exp.Table)} - ctes
    if tables != set(spec["sources"]):
        problems.append(f"sources: query reads {sorted(tables)}, spec declares {sorted(spec['sources'])}")
    headers = [s.alias_or_name for s in tree.selects]
    want = [c["header"] for c in spec["layout"]["columns"]]
    if headers != want:
        problems.append(f"columns: query returns {headers}, spec layout says {want}")
    for k in spec["layout"]["row_key"]:
        if k not in want: problems.append(f"row_key {k} is not a column")
    for c in spec["data_contracts"]:
        if c["field"].split(".")[0] not in tables: problems.append(f"contract field {c['field']} is not in a table the query reads")
        if c["on_unknown_value"] != "exclude_silently" and not any("expect_flagged" in t for t in tests):
            problems.append(f"contract on {c['field']} flags unknown values, but no test has expect_flagged")
    return problems


def contract_sql(c):
    table, col = c["field"].split(".")
    a = c["allowed_values"]
    return (f"SELECT '{c['field']}' AS field, t.{col} AS unknown_value, COUNT(*) AS rows_affected, '{c['on_unknown_value']}' AS handling "
            f"FROM {table} t LEFT JOIN {a['table']} a ON a.{a['column']} = t.{col} WHERE a.{a['column']} IS NULL "
            f"GROUP BY t.{col} ORDER BY t.{col};")


def same(got, want):
    try: return abs(float(got) - float(want)) < 0.005
    except ValueError: return got == str(want)


def check(folder):
    spec, qfile, tests = load(folder)
    problems = static_checks(folder)
    for p in problems: print("FAIL  " + p)
    if problems:
        print("static checks failed; tests not run"); return 1
    print("pass  spec matches the schema; query is one read-only SELECT; parameters, sources and columns match the spec")
    schema = open(os.path.join(HERE, "..", "setup", "schema.sql")).read().split("USE fineract_exp;")[1]
    amounts = ["principal", "interest", "principal_paid", "interest_paid"]
    types = {c["header"]: c["type"] for c in spec["layout"]["columns"]}
    failed = 0
    for t in tests:
        sql = ["DROP DATABASE IF EXISTS fineract_accept; CREATE DATABASE fineract_accept; USE fineract_accept;", schema,
               "INSERT INTO m_office VALUES (1,'Head Office','.');", "INSERT INTO m_client VALUES (1,1);"]
        for code, name in t["configured_currencies"].items():
            sql.append(f"INSERT INTO m_organisation_currency VALUES ('{code}','{name}');")
        for i, loan in enumerate(t["loans"], 1):
            vals = ", ".join(str(loan.get(a, 0)) for a in amounts)
            sql.append(f"INSERT INTO m_loan VALUES ({i}, 1, '{loan['currency']}', {loan['status']}, {vals});")
            if "days_overdue" in loan:   # key absent = no overdue record; null = record with a blank date
                d = loan["days_overdue"]
                date = "NULL" if d is None else f"DATE '2026-12-01' - INTERVAL {d} DAY"
                sql.append(f"INSERT INTO m_loan_arrears_aging VALUES ({i}, {loan.get('principal_overdue', 0)}, "
                           f"{loan.get('interest_overdue', 0)}, {date});")
        mysql("\n".join(sql))
        header, rows = run(qfile, ("1", "-1", "."), "fineract_accept")
        bad = []
        for r in rows:
            for h, v in zip(header, r):
                if types[h] == "count" and not re.fullmatch(r"\d+", v): bad.append(f"{h} is not a whole number: {v}")
                if types[h] == "amount" and not re.fullmatch(r"-?\d+\.\d+", v): bad.append(f"{h} is not an amount: {v}")
        if "expect_sections" in t:
            n = len({r[0] for r in rows})
            if n != t["expect_sections"]: bad.append(f"expected {t['expect_sections']} section(s), got {n}")
        for col, want in t.get("expect_totals", {}).items():
            got = sum(float(r[header.index(col)]) for r in rows)
            if not same(str(got), want): bad.append(f"total {col}: expected {want}, got {got:g}")
        for want in t["expect"]:
            keys = {k: v for k, v in want.items() if isinstance(v, str)}
            match = [r for r in rows if all(r[header.index(k)] == v for k, v in keys.items())]
            if len(match) != 1:
                bad.append(f"no single row for {keys}"); continue
            for k, v in want.items():
                if k not in header: bad.append(f"no column {k}")
                elif not same(match[0][header.index(k)], v): bad.append(f"{keys} {k}: expected {v}, got {match[0][header.index(k)]}")
        if "expect_flagged" in t:
            out = mysql("\n".join(contract_sql(c) for c in spec["data_contracts"]), "fineract_accept").strip().split("\n")
            got = [{"unknown_value": l.split("\t")[1], "rows_affected": int(l.split("\t")[2])} for l in out[1:] if l]
            if got != t["expect_flagged"]: bad.append(f"flagged: expected {t['expect_flagged']}, got {got}")
        failed += bool(bad)
        print(("FAIL  " if bad else "pass  ") + t["case"])
        for b in bad[:8]: print("        " + b)
    mysql("DROP DATABASE IF EXISTS fineract_accept;")
    print(f"{len(tests) - failed} of {len(tests)} tests pass (version {spec['version']})")
    return failed


def regress(old, new):
    (so, qo, _), (sn, qn, _) = load(old), load(new)
    same_n = diff_n = 0
    only_old, only_new, cols_old, cols_new, diffs = set(), set(), set(), set(), []
    for db, case in CASES:
        (ho, ro), (hn, rn) = run(qo, case, db), run(qn, case, db)
        ko, kn = {(r[0], r[1]): r for r in ro}, {(r[0], r[1]): r for r in rn}
        only_old |= {k for k in ko if k not in kn}; only_new |= {k for k in kn if k not in ko}
        if ho and hn: cols_old |= set(ho) - set(hn); cols_new |= set(hn) - set(ho)
        for k in ko.keys() & kn.keys():
            for col in [c for c in ho if c in hn]:
                a, b = ko[k][ho.index(col)], kn[k][hn.index(col)]
                if a == b: same_n += 1
                else: diff_n += 1; diffs.append((db, case, k, col, a, b))
    print(f"v{so['version']} -> v{sn['version']}, {len(CASES)} cases")
    print(f"  cells present in both versions: {same_n + diff_n}, identical: {same_n}, changed: {diff_n}")
    for d in diffs[:10]: print("    CHANGED", d)
    print("  rows only in old version:", sorted({f'{k[0]} / {k[1]}' for k in only_old})[:12] or "none", f"({len(only_old)} in all)")
    print("  rows only in new version:", sorted({f'{k[0]} / {k[1]}' for k in only_new})[:12] or "none", f"({len(only_new)} in all)")
    print("  columns only in old version:", sorted(cols_old) or "none")
    print("  columns only in new version:", sorted(cols_new) or "none")
    return diff_n


def churn(old, new):
    for name in ["query.sql", "spec.json", "tests.json"]:
        a = [l for l in open(os.path.join(old, name)).read().split("\n") if '"version"' not in l]
        b = [l for l in open(os.path.join(new, name)).read().split("\n") if '"version"' not in l]
        d = [l for l in difflib.ndiff(a, b) if l[:2] in ("- ", "+ ")]
        print(f"  {name:11} {sum(l[0] == '-' for l in d)} lines removed, {sum(l[0] == '+' for l in d)} added, of {len(a)}")


def quality(folder):
    spec, _, _ = load(folder)
    flagged = [c for c in spec["data_contracts"] if c["on_unknown_value"] != "exclude_silently"]
    if not flagged:
        print(f"v{spec['version']}: no contract asks for flagging (exclude_silently)"); return
    for db in ["fineract_exp", "fineract_exp2"]:
        out = mysql("\n".join(contract_sql(c) for c in flagged), db).strip().split("\n")
        print(f"v{spec['version']} on {db}:")
        for l in out[1:] or ["nothing outside the contract"]: print("   ", l.replace("\t", " | "))


def describe(folder):
    spec, _, tests = load(folder)
    print(f"{spec['title']} (version {spec['version']}, owner {spec['owner']})\n\nColumns:")
    for c in spec["layout"]["columns"]: print(f"- {c['header']}: {c['meaning']}")
    print("\nInputs:")
    for p in spec["parameters"]: print(f"- {p['name']}: {p['meaning']}")
    print("\nData rules:")
    word = {"exclude_silently": "left out, with no warning", "exclude_and_flag": "left out, and listed in a warning",
            "show_and_flag": "shown in its own section, and listed in a warning"}
    for c in spec["data_contracts"]:
        print(f"- {c['field']} must be a value in {c['allowed_values']['table']}.{c['allowed_values']['column']}; anything else is {word[c['on_unknown_value']]}")
    print("\nBehaviour that is tested:")
    for t in tests: print(f"- {t['case']}")
    print(f"\nReads: {', '.join(spec['sources'])}")


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    sys.exit(1 if {"check": check, "regress": regress, "churn": churn, "quality": quality, "describe": describe}[cmd](*args) else 0)
