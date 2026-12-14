#!/usr/bin/env python3
"""Step 2: runs Fineract's reports, unmodified, on the made-up loan books and saves what each one prints.
Every report gets the same inputs: whole organisation, every currency, product, officer and fund, all dates.
"Today" is fixed at 2026-12-01 so the results do not change from day to day.
Usage: python3 run_reports.py            (writes results/<book>/<report>.tsv)"""
import os, re, sys, json, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
INPUTS = {"officeId": "1", "currentUserHierarchy": ".", "currencyId": "-1", "loanProductId": "-1", "loanOfficerId": "-1",
          "fundId": "-1", "loanPurposeId": "-1", "parType": "1", "groupId": "1", "programId": "1",
          "startDate": "2000-01-01", "endDate": "2026-12-01", "obligDateType": "1", "staffId": "1", "subStatus": "100"}
# reports use "double quotes" for text and loose GROUP BY, which is how Fineract runs MySQL
SESSION = "SET timestamp = UNIX_TIMESTAMP('2026-12-01 12:00:00'); SET sql_mode = '';\n"
BOOKS = {"A": "fin_audit_a", "B": "fin_audit_b"}


def mysql(sql, db):
    p = subprocess.run(["docker", "exec", "-i", "fineract-exp", "mariadb", "-uroot", "-pexp", "--batch", db],
                       input=sql, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr.strip()


def run(report_file, db, inputs=None):
    """Returns (header list, rows as lists of text) or raises."""
    sql = open(os.path.join(HERE, "reports", report_file)).read()
    values = dict(INPUTS, **(inputs or {}))
    sql = re.sub(r"\$\{(\w+)\}", lambda m: values[m.group(1)], sql)
    code, out, err = mysql(SESSION + sql, db)
    if code: raise RuntimeError(err.splitlines()[-1][:160] if err else "failed")
    lines = out.rstrip("\n").split("\n") if out.strip() else []
    return (lines[0].split("\t"), [l.split("\t") for l in lines[1:]]) if lines else ([], [])


def main():
    ix = json.load(open(os.path.join(HERE, "reports", "index.json")))["reports"]
    for book, db in BOOKS.items():
        os.makedirs(os.path.join(HERE, "results", book), exist_ok=True)
        ok = 0
        for r in ix:
            if "m_loan" not in open(os.path.join(HERE, "reports", r["file"])).read(): continue
            try:
                head, rows = run(r["file"], db)
            except Exception as e:
                print(f"  book {book}: {r['name']} did not run: {e}"); continue
            ok += 1
            with open(os.path.join(HERE, "results", book, r["file"].replace(".sql", ".tsv")), "w") as f:
                f.write("\t".join(head) + "\n" + "".join("\t".join(x) + "\n" for x in rows))
        print(f"book {book}: {ok} loan reports ran")


if __name__ == "__main__":
    main()
