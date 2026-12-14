#!/usr/bin/env python3
"""Checks for a stage-1 dashboard folder (query.sql + spec.json + tests.json). Nothing here writes SQL:
the query is written and reviewed by people. Needs the test database (../setup/start_db.sh).

  python3 dash.py check    dashboards/loan-aging/v1.0        spec vs schema, query vs spec, then the tests
  python3 dash.py parity   dashboards/loan-aging/v1.0        compare with the original report on the saved cases
  python3 dash.py regress  dashboards/loan-aging/v1.0 dashboards/loan-aging/v1.1
  python3 dash.py churn    dashboards/loan-aging/v1.0 dashboards/loan-aging/v1.1
  python3 dash.py quality  dashboards/loan-aging/v1.3        values that break a data contract
  python3 dash.py describe dashboards/loan-aging/v1.0        plain-English summary from spec + tests
"""
import difflib, json, os, re, subprocess, sys
import jsonschema, sqlglot
from sqlglot import exp

HERE = os.path.dirname(os.path.abspath(__file__))
SETUP = os.path.join(HERE, "..", "setup")
SCRATCH = os.environ.get("DASH_SCRATCH_DB", "fineract_accept")   # scratch database for tests; set it to run several checks at once
FIXED_NOW = "SET timestamp = UNIX_TIMESTAMP('2026-12-01 12:00:00');\n"


MEASURES_FILE = os.environ.get("DASH_MEASURES", os.path.join(HERE, "measures.json"))   # measures written once, used by any dashboard as {{name}}


def measures():
    return {m["name"]: m for m in json.load(open(MEASURES_FILE))["measures"]} if os.path.exists(MEASURES_FILE) else {}


def expand(sql, depth=0):
    """Replaces every {{name}} with that measure's SQL. A measure may be built from other measures."""
    ms = measures()
    def one(m):
        if m.group(1) not in ms: sys.exit(f"unknown measure {{{{{m.group(1)}}}}}")
        return "(" + ms[m.group(1)]["sql"] + ")"
    out = re.sub(r"\{\{(\w+)\}\}", one, sql)
    if "{{" in out and depth > 5: sys.exit("measures refer to each other in a loop")
    return expand(out, depth + 1) if "{{" in out else out


def load(folder):
    spec = json.load(open(os.path.join(folder, "spec.json")))
    return spec, os.path.join(folder, spec["query"]), json.load(open(os.path.join(folder, spec["tests"])))


def cases(folder):
    """The saved input sets for a dashboard: dashboards/<id>/cases.json."""
    c = json.load(open(os.path.join(folder, "..", "cases.json")))
    return (os.path.join(folder, "..", c["original"]) if "original" in c else None), c["cases"]


def run(sql_file, params, db):
    """Runs a query file with ${name} inputs filled in and 'today' fixed. Returns (header, rows) as text."""
    sql = expand(open(sql_file).read())
    for k, v in params.items():
        sql = sql.replace("${" + k + "}", str(v))
    p = subprocess.run(["docker", "exec", "-i", "fineract-exp", "mariadb", "-uroot", "-pexp", "--batch", db],
                       input=FIXED_NOW + os.environ.get("DASH_SESSION_SQL", "") + sql + ";\n", capture_output=True, text=True)   # DASH_SESSION_SQL: session settings a legacy database needs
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
    tests = tests["tests"] if isinstance(tests, dict) else tests
    problems = []
    try:
        jsonschema.validate(spec, json.load(open(os.path.join(HERE, "spec.schema.json"))))
    except jsonschema.ValidationError as e:
        return [f"spec.json: {e.message}"]
    raw_sql = open(qfile).read()
    ms = measures()
    used_measures = set(re.findall(r"\{\{(\w+)\}\}", raw_sql))
    if used_measures - set(ms): return [f"query uses measures that are not in measures.json: {sorted(used_measures - set(ms))}"]
    if used_measures != set(spec.get("measures", [])):
        problems.append(f"measures: query uses {sorted(used_measures)}, spec declares {sorted(spec.get('measures', []))}")
    as_measure = dict((h, n) for n, h in re.findall(r"\{\{(\w+)\}\}\s+AS\s+`([^`]+)`", raw_sql))
    types_in_spec = {c["header"]: c["type"] for c in spec["layout"]["columns"]}
    for m in ms.values():   # a column carrying a shared measure's name must come from the shared definition, with its type
        if m["header"] in types_in_spec and as_measure.get(m["header"]) != m["name"]:
            problems.append(f"column '{m['header']}' is a shared measure; the query must produce it with {{{{{m['name']}}}}}, not its own formula")
        if as_measure.get(m["header"]) == m["name"] and types_in_spec.get(m["header"]) != m["type"]:
            problems.append(f"column '{m['header']}' must have type {m['type']}, as in measures.json")
    for h, n in as_measure.items():
        if ms[n]["header"] != h: problems.append(f"measure {n} must be shown under its shared name '{ms[n]['header']}', not '{h}'")
    sql = expand(raw_sql)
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
        if c["field"].split(".")[0].lower() not in {t.lower() for t in tables}: problems.append(f"contract field {c['field']} is not in a table the query reads")
        if c["on_unknown_value"].endswith("_flag") and not any("expect_flagged" in t for t in tests):
            problems.append(f"contract on {c['field']} flags unknown values, but no test has expect_flagged")
    return problems


def contract_sql(c):
    """A query listing the values of a contract's field that are outside its allowed values."""
    table, col = c["field"].split(".")
    a = c["allowed_values"]
    head = f"SELECT '{c['field']}' AS field, t.{col} AS unknown_value, COUNT(*) AS rows_affected, '{c['on_unknown_value']}' AS handling FROM {table} t "
    if "values" in a:
        listed = ", ".join("'" + v.replace("'", "''") + "'" for v in a["values"])
        return head + f"WHERE t.{col} IS NOT NULL AND BINARY t.{col} NOT IN ({listed}) GROUP BY t.{col} ORDER BY t.{col};"
    return head + f"LEFT JOIN {a['table']} a ON a.{a['column']} = t.{col} WHERE a.{a['column']} IS NULL GROUP BY t.{col} ORDER BY t.{col};"


def same(got, want):
    if want is None: return got == "NULL"
    try: return abs(float(got) - float(want)) < 0.005
    except ValueError: return got == str(want)


def sql_value(v):
    if v is None: return "NULL"
    if isinstance(v, dict):   # {"days_ago": 30} or {"days_ago": 30, "time": "09:30:00"}; "today" in tests is 2026-12-01
        return f"TIMESTAMP('2026-12-01 {v.get('time', '00:00:00')}') - INTERVAL {int(v['days_ago'])} DAY"
    return str(v) if isinstance(v, (int, float)) else "'" + str(v).replace("'", "''") + "'"


def fixture_sql(t, suite):
    """INSERT statements for one test. Two shapes: named tables with rows (general), or the loan-aging shorthand."""
    out = []
    if "given" in t:
        tables = {**suite.get("base", {}), **t["given"]}
        for table, rows in tables.items():
            for row in rows:
                row = {**suite.get("row_defaults", {}).get(table, {}), **row}
                out.append(f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join(sql_value(v) for v in row.values())});")
        return out
    out += ["INSERT INTO m_office (id, name, hierarchy) VALUES (1,'Head Office','.');", "INSERT INTO m_client (id, office_id) VALUES (1,1);"]
    for code, name in t["configured_currencies"].items():
        out.append(f"INSERT INTO m_organisation_currency VALUES ('{code}','{name}');")
    for i, loan in enumerate(t["loans"], 1):
        vals = ", ".join(str(loan.get(a, 0)) for a in ["principal", "interest", "principal_paid", "interest_paid"])
        out.append("INSERT INTO m_loan (id, client_id, currency_code, loan_status_id, principal_disbursed_derived, interest_charged_derived, "
                   f"principal_repaid_derived, interest_repaid_derived) VALUES ({i}, 1, '{loan['currency']}', {loan['status']}, {vals});")
        if "days_overdue" in loan:   # key absent = no overdue record; null = record with a blank date
            d = loan["days_overdue"]
            date = "NULL" if d is None else f"DATE '2026-12-01' - INTERVAL {d} DAY"
            out.append("INSERT INTO m_loan_arrears_aging (loan_id, principal_overdue_derived, interest_overdue_derived, overdue_since_date_derived) "
                       f"VALUES ({i}, {loan.get('principal_overdue', 0)}, {loan.get('interest_overdue', 0)}, {date});")
    return out


def check(folder):
    spec, qfile, suite = load(folder)
    tests = suite["tests"] if isinstance(suite, dict) else suite
    suite = suite if isinstance(suite, dict) else {}
    problems = static_checks(folder)
    for p in problems: print("FAIL  " + p)
    if problems:
        print("static checks failed; tests not run"); return 1
    print("pass  spec matches the schema; query is one read-only SELECT; parameters, sources and columns match the spec")
    schema = open(os.path.join(SETUP, "schema.sql")).read().split("USE fineract_exp;")[1] + \
             open(os.path.join(SETUP, "par_extension.sql")).read().split("-- PAR-DATA")[0] + \
             open(os.path.join(HERE, "..", "extraction", "db", "citibuy_schema.sql")).read() + \
             "".join(open(os.path.join(HERE, "schemas", f)).read() for f in sorted(os.listdir(os.path.join(HERE, "schemas"))))
    if os.environ.get("DASH_SCHEMA_FILE"):   # a set of dashboards outside this folder brings its own table definitions
        schema = open(os.environ["DASH_SCHEMA_FILE"]).read()
    types = {c["header"]: c["type"] for c in spec["layout"]["columns"]}
    key = spec["layout"]["row_key"]
    failed = 0
    for t in tests:
        mysql("\n".join([f"DROP DATABASE IF EXISTS {SCRATCH}; CREATE DATABASE {SCRATCH}; USE {SCRATCH};", schema]
                        + fixture_sql(t, suite)))
        header, rows = run(qfile, {**spec["delivery"]["defaults"], **t.get("params", {})}, SCRATCH)
        bad = []
        for r in rows:
            for h, v in zip(header, r):
                if v == "NULL": continue
                if types[h] == "count" and not re.fullmatch(r"\d+", v): bad.append(f"{h} is not a whole number: {v}")
                if types[h] == "amount" and not re.fullmatch(r"-?\d+(\.\d+)?", v): bad.append(f"{h} is not an amount: {v}")
                if types[h] == "date" and not re.fullmatch(r"\d{4}-\d\d-\d\d( \d\d:\d\d:\d\d)?", v): bad.append(f"{h} is not a date: {v}")
        if "expect_sections" in t:
            n = len({r[0] for r in rows})
            if n != t["expect_sections"]: bad.append(f"expected {t['expect_sections']} section(s), got {n}")
        if "expect_rows" in t and len(rows) != t["expect_rows"]:
            bad.append(f"expected {t['expect_rows']} row(s), got {len(rows)}")
        for col, want in t.get("expect_totals", {}).items():
            got = sum(float(r[header.index(col)]) for r in rows)
            if not same(str(got), want): bad.append(f"total {col}: expected {want}, got {got:g}")
        for want in t.get("expect", []):
            keys = {k: want[k] for k in key if k in want}
            match = [r for r in rows if all(r[header.index(k)] == ("NULL" if v is None else str(v)) for k, v in keys.items())]
            if len(match) != 1:
                bad.append(f"no single row for {keys}"); continue
            for k, v in want.items():
                if k not in header: bad.append(f"no column {k}")
                elif not same(match[0][header.index(k)], v): bad.append(f"{keys} {k}: expected {v}, got {match[0][header.index(k)]}")
        if "expect_flagged" in t:
            out = mysql("\n".join(contract_sql(c) for c in spec["data_contracts"]), SCRATCH).strip().split("\n")
            got = [{"unknown_value": l.split("\t")[1], "rows_affected": int(l.split("\t")[2])} for l in out[1:] if l]
            if got != t["expect_flagged"]: bad.append(f"flagged: expected {t['expect_flagged']}, got {got}")
        failed += bool(bad)
        print(("FAIL  " if bad else "pass  ") + t["case"])
        for b in bad[:8]: print("        " + b)
    mysql(f"DROP DATABASE IF EXISTS {SCRATCH};")
    print(f"{len(tests) - failed} of {len(tests)} tests pass ({spec['dashboard_id']} version {spec['version']})")
    return failed


def parity(folder):
    """Runs the original report and this version on every saved case and compares the output text."""
    spec, qfile, _ = load(folder)
    original, cs = cases(folder)
    ok = 0
    for c in cs:
        a, b = run(original, c["params"], c["db"]), run(qfile, c["params"], c["db"])
        if a == b: ok += 1
        else:
            print(f"  DIFF {c['db']} {c['params']}")
            for x in [r for r in a[1] if r not in b[1]][:3]: print("     original:", " | ".join(x))
            for x in [r for r in b[1] if r not in a[1]][:3]: print("     this    :", " | ".join(x))
            if a[0] != b[0]: print("     headers differ:", a[0], b[0])
    print(f"{spec['dashboard_id']} v{spec['version']}: {ok} of {len(cs)} cases identical to the original")
    return ok != len(cs)


def regress(old, new):
    (so, qo, _), (sn, qn, _) = load(old), load(new)
    _, cs = cases(new)
    key = sn["layout"]["row_key"]
    same_n = 0
    only_old, only_new, cols_old, cols_new, diffs = set(), set(), set(), set(), []
    for c in cs:
        (ho, ro), (hn, rn) = run(qo, c["params"], c["db"]), run(qn, c["params"], c["db"])
        if not ho or not hn:
            ko, kn = ({tuple(r[:len(key)]): r for r in rows} for rows in (ro, rn))
        else:
            ko = {tuple(r[ho.index(k)] for k in key): r for r in ro}
            kn = {tuple(r[hn.index(k)] for k in key): r for r in rn}
            cols_old |= set(ho) - set(hn); cols_new |= set(hn) - set(ho)
        only_old |= {k for k in ko if k not in kn}; only_new |= {k for k in kn if k not in ko}
        for k in ko.keys() & kn.keys():
            for col in [x for x in ho if x in hn]:
                a, b = ko[k][ho.index(col)], kn[k][hn.index(col)]
                if a == b: same_n += 1
                else: diffs.append((c, k, col, a, b))
    print(f"{so['dashboard_id']} v{so['version']} -> v{sn['version']}, {len(cs)} cases")
    print(f"  cells present in both versions: {same_n + len(diffs)}, identical: {same_n}, changed: {len(diffs)}")
    if diffs:
        by_col, by_input = {}, {}
        for c, k, col, a, b in diffs:
            by_col[col] = by_col.get(col, 0) + 1
            for name, v in c["params"].items(): by_input.setdefault(name, {}).setdefault(str(v), 0); by_input[name][str(v)] += 1
        print("  changed cells by column:", by_col)
        for name, counts in by_input.items():
            if len(counts) == 1: print(f"  every changed cell has {name} = {next(iter(counts))}")
        for c, k, col, a, b in diffs[:4]: print(f"    e.g. {c['db']} {' / '.join(k)} {col}: {a} -> {b}")
    print("  rows only in old version:", sorted({' / '.join(k) for k in only_old})[:12] or "none", f"({len(only_old)} in all)")
    print("  rows only in new version:", sorted({' / '.join(k) for k in only_new})[:12] or "none", f"({len(only_new)} in all)")
    print("  columns only in old version:", sorted(cols_old) or "none")
    print("  columns only in new version:", sorted(cols_new) or "none")
    return len(diffs)


def churn(old, new):
    for name in ["query.sql", "spec.json", "tests.json"]:
        a = [l for l in open(os.path.join(old, name)).read().split("\n") if '"version"' not in l]
        b = [l for l in open(os.path.join(new, name)).read().split("\n") if '"version"' not in l]
        d = [l for l in difflib.ndiff(a, b) if l[:2] in ("- ", "+ ")]
        print(f"  {name:11} {sum(l[0] == '-' for l in d)} lines removed, {sum(l[0] == '+' for l in d)} added, of {len(a)}")


def quality(folder):
    spec, _, _ = load(folder)
    flagged = [c for c in spec["data_contracts"] if c["on_unknown_value"].endswith("_flag")]
    if not flagged:
        print(f"v{spec['version']}: no contract asks for flagging"); return
    for db in sorted({c["db"] for c in cases(folder)[1]}):
        out = mysql("\n".join(contract_sql(c) for c in flagged), db).strip().split("\n")
        print(f"v{spec['version']} on {db}:")
        for l in out[1:] or ["nothing outside the contract"]: print("   ", l.replace("\t", " | "))


def describe(folder):
    spec, _, tests = load(folder)
    tests = tests["tests"] if isinstance(tests, dict) else tests
    print(f"{spec['title']} (version {spec['version']}, owner {spec['owner']})\n\nColumns:")
    for c in spec["layout"]["columns"]: print(f"- {c['header']}: {c['meaning']}")
    print("\nInputs:")
    for p in spec["parameters"]: print(f"- {p['name']}: {p['meaning']}")
    print("\nData rules:")
    word = {"exclude_silently": "left out, with no warning", "exclude_and_flag": "left out, and listed in a warning",
            "show_and_flag": "shown in its own section, and listed in a warning", "show_silently": "shown as it is, with no warning"}
    for c in spec["data_contracts"]:
        a = c["allowed_values"]
        where = "one of " + ", ".join(a["values"]) if "values" in a else f"a value in {a['table']}.{a['column']}"
        print(f"- {c['field']} must be {where}; anything else is {word[c['on_unknown_value']]}")
    print("\nBehaviour that is tested:")
    for t in tests: print(f"- {t['case']}")
    print(f"\nReads: {', '.join(spec['sources'])}")


def impact(proposed):
    """What a change to the shared measures would do: which dashboards use a changed measure, which of their cells
    move on the saved cases, and whether their tests still pass. proposed = path of the edited measures file."""
    global MEASURES_FILE
    current_file = MEASURES_FILE
    old = measures(); MEASURES_FILE = proposed; new = measures(); MEASURES_FILE = current_file
    changed = {n for n in set(old) | set(new) if old.get(n) != new.get(n)}
    print("measures changed:", sorted(changed) or "none")
    def uses(n, ms, seen=()):   # a measure and every measure it is built from
        return {n} | {x for d in re.findall(r"\{\{(\w+)\}\}", ms.get(n, {}).get("sql", "")) for x in uses(d, ms)}
    root = os.path.join(HERE, "dashboards")
    for d in sorted(os.listdir(root)):
        if not os.path.isfile(os.path.join(root, d, "CURRENT")): continue
        folder = os.path.join(root, d, open(os.path.join(root, d, "CURRENT")).read().strip())
        spec, qfile, _ = load(folder)
        hit = sorted(m for m in spec.get("measures", []) if (uses(m, old) | uses(m, new)) & changed)
        if not hit:
            print(f"  {d}: not affected"); continue
        same_n, by_col = 0, {}
        for c in cases(folder)[1]:
            MEASURES_FILE = current_file; ha, ra = run(qfile, c["params"], c["db"])
            MEASURES_FILE = proposed; hb, rb = run(qfile, c["params"], c["db"])
            for x, y in zip(ra, rb):
                for h, u, v in zip(ha, x, y):
                    if u == v: same_n += 1
                    else: by_col[h] = by_col.get(h, 0) + 1
        MEASURES_FILE = current_file
        p = subprocess.run([sys.executable, os.path.abspath(__file__), "check", folder], capture_output=True, text=True, env={**os.environ, "DASH_MEASURES": proposed})
        print(f"  {d}: uses {hit}. cells identical {same_n}, changed {sum(by_col.values())} {by_col or ''}. tests with the change: {p.stdout.strip().splitlines()[-1]}")


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    sys.exit(1 if {"check": check, "parity": parity, "regress": regress, "churn": churn, "quality": quality, "describe": describe, "impact": impact}[cmd](*args) else 0)
