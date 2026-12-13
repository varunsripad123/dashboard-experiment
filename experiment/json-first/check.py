#!/usr/bin/env python3
"""Checks for a built version. Needs the test database container (see ../setup/start_db.sh).

  python3 check.py accept  spec/aging_summary.v1.0.json      run the spec's hand-written examples
  python3 check.py regress build/v1.0 build/v1.1             compare two versions on 16 cases, cell by cell
  python3 check.py quality build/v1.3                        show values that break the data contract
  python3 check.py churn   1.0 1.1                           count the lines that changed between two versions
"""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(HERE, "..", "setup", "run_sql.sh")
CASES = [("fineract_exp", c) for c in [("1", "-1", "."), ("2", "-1", "."), ("1", "USD", "."), ("1", "-1", ".2.")]] + \
        [("fineract_exp2", c) for c in [("1","-1","."), ("1","USD","."), ("1","EUR","."), ("1","KES","."), ("1","GBP","."),
         ("1","JPY","."), ("2","-1","."), ("3","-1","."), ("5","-1","."), ("25","-1","."), ("1","-1",".2."), ("2","-1",".2.4.")]]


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


def same(got, want):
    try: return abs(float(got) - float(want)) < 0.005
    except ValueError: return got == str(want)


def accept(spec_path):
    spec = json.load(open(spec_path))
    build = os.path.join(HERE, "build", "v" + spec["version"])
    schema = open(os.path.join(HERE, "..", "setup", "schema.sql")).read().split("USE fineract_exp;")[1]
    amounts = ["principal", "interest", "principal_paid", "interest_paid"]
    failed = 0
    for ex in spec["acceptance_examples"]:
        sql = ["DROP DATABASE IF EXISTS fineract_accept; CREATE DATABASE fineract_accept; USE fineract_accept;", schema,
               "INSERT INTO m_office VALUES (1,'Head Office','.');", "INSERT INTO m_client VALUES (1,1);"]
        for code, name in ex["configured_currencies"].items():
            sql.append(f"INSERT INTO m_organisation_currency VALUES ('{code}','{name}');")
        for i, loan in enumerate(ex["loans"], 1):
            vals = ", ".join(str(loan.get(a, 0)) for a in amounts)
            sql.append(f"INSERT INTO m_loan VALUES ({i}, 1, '{loan['currency']}', {loan['status']}, {vals});")
            if "days_overdue" in loan:   # key absent = no overdue record; null = record with a blank date
                d = loan["days_overdue"]
                date = "NULL" if d is None else f"DATE '2026-12-01' - INTERVAL {d} DAY"
                sql.append(f"INSERT INTO m_loan_arrears_aging VALUES ({i}, {loan.get('principal_overdue', 0)}, "
                           f"{loan.get('interest_overdue', 0)}, {date});")
        mysql("\n".join(sql))
        header, rows = run(os.path.join(build, "report.sql"), ("1", "-1", "."), "fineract_accept")
        problems = []
        if "expect_row_count" in ex and len(rows) != ex["expect_row_count"]:
            problems.append(f"expected {ex['expect_row_count']} rows, got {len(rows)}")
        for want in ex["expect"]:
            keys = {k: v for k, v in want.items() if isinstance(v, str)}
            match = [r for r in rows if all(r[header.index(k)] == v for k, v in keys.items())]
            if len(match) != 1:
                problems.append(f"no single row for {keys}"); continue
            for k, v in want.items():
                if k not in header: problems.append(f"no column {k}")
                elif not same(match[0][header.index(k)], v): problems.append(f"{keys} {k}: expected {v}, got {match[0][header.index(k)]}")
        if "expect_flagged" in ex:
            qfile = os.path.join(build, "data_quality.sql")
            got = [{"unknown_value": r[1], "rows_affected": int(r[2])} for r in run(qfile, ("1", "-1", "."), "fineract_accept")[1]] \
                if os.path.exists(qfile) else "no data_quality.sql"
            if got != ex["expect_flagged"]: problems.append(f"flagged: expected {ex['expect_flagged']}, got {got}")
        failed += bool(problems)
        print(("FAIL  " if problems else "pass  ") + ex["case"])
        for p in problems: print("        " + p)
    mysql("DROP DATABASE IF EXISTS fineract_accept;")
    n = len(spec["acceptance_examples"])
    print(f"{n - failed} of {n} acceptance examples pass (version {spec['version']})")
    return failed


def regress(old, new):
    cells_same = cells_diff = 0
    only_old, only_new, cols_old, cols_new, diffs = set(), set(), set(), set(), []
    for db, case in CASES:
        ho, ro = run(os.path.join(old, "report.sql"), case, db)
        hn, rn = run(os.path.join(new, "report.sql"), case, db)
        ko, kn = {(r[0], r[1]): r for r in ro}, {(r[0], r[1]): r for r in rn}
        only_old |= {k for k in ko if k not in kn}; only_new |= {k for k in kn if k not in ko}
        if ho and hn: cols_old |= set(ho) - set(hn); cols_new |= set(hn) - set(ho)
        for k in ko.keys() & kn.keys():
            for col in [c for c in ho if c in hn]:
                a, b = ko[k][ho.index(col)], kn[k][hn.index(col)]
                if a == b: cells_same += 1
                else: cells_diff += 1; diffs.append((db, case, k, col, a, b))
    print(f"{os.path.basename(old)} -> {os.path.basename(new)}, {len(CASES)} cases")
    print(f"  cells present in both versions: {cells_same + cells_diff}, identical: {cells_same}, changed: {cells_diff}")
    for d in diffs[:10]: print("    CHANGED", d)
    print("  rows only in old version:", sorted({f'{k[0]} / {k[1]}' for k in only_old})[:12] or "none", f"({len(only_old)} group/bucket pairs)")
    print("  rows only in new version:", sorted({f'{k[0]} / {k[1]}' for k in only_new})[:12] or "none", f"({len(only_new)} group/bucket pairs)")
    print("  columns only in old version:", sorted(cols_old) or "none")
    print("  columns only in new version:", sorted(cols_new) or "none")
    return cells_diff


def quality(build):
    q = os.path.join(build, "data_quality.sql")
    if not os.path.exists(q):
        print(f"{os.path.basename(build)}: no data_quality.sql (spec says exclude_silently)"); return
    for db, case in [CASES[0], CASES[4]]:
        header, rows = run(q, case, db)
        print(f"{os.path.basename(build)} on {db}, head office, all currencies:")
        for r in rows or [["nothing outside the contract"]]: print("   ", " | ".join(r))


def churn(old_v, new_v):
    """Counts lines removed/added between two versions, leaving out version stamps and the examples."""
    import difflib
    def body(path, stop):
        out = []
        for line in open(os.path.join(HERE, path)).read().split("\n"):
            if stop in line: break
            if '"version"' in line or line.startswith(("-- GENERATED", "Version ")): continue
            out.append(line)
        return out
    def examples(v):
        return len(json.load(open(os.path.join(HERE, f"spec/aging_summary.v{v}.json")))["acceptance_examples"])
    print(f"v{old_v} -> v{new_v}")
    for name, a, b, stop in [("spec (JSON)", f"spec/aging_summary.v{old_v}.json", f"spec/aging_summary.v{new_v}.json", '"acceptance_examples"'),
                             ("report.sql", f"build/v{old_v}/report.sql", f"build/v{new_v}/report.sql", "\0"),
                             ("description.md", f"build/v{old_v}/description.md", f"build/v{new_v}/description.md", "ACCEPTANCE EXAMPLES")]:
        d = [l for l in difflib.ndiff(body(a, stop), body(b, stop)) if l[:2] in ("- ", "+ ")]
        print(f"  {name:15} {sum(l[0] == '-' for l in d)} lines removed, {sum(l[0] == '+' for l in d)} added, of {len(body(a, stop))}")
    print(f"  acceptance examples: {examples(old_v)} -> {examples(new_v)}")


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    sys.exit(1 if {"accept": accept, "regress": regress, "quality": quality, "churn": churn}[cmd](*args) else 0)
