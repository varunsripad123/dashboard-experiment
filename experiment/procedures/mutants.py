#!/usr/bin/env python3
"""Can the checks catch a wrong query? Plants single mistakes in a copy of run 2's queries, one at a time,
and records whether (a) the output then differs from the legacy procedures on the made-up books and
(b) run 2's own tests fail. The mistakes are mechanical swaps, spread through each query.
Usage: python3 mutants.py"""
import json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compare as c  # noqa: E402

SWAPS = [("<=", "<"), (">=", ">"), (" IS NULL", " IS NOT NULL"), ("LEFT JOIN", "JOIN"), ("'Y'", "'N'"), (" AND ", " OR "), ("COUNT(DISTINCT ", "COUNT("), (" + 1", " + 0")]
PER_DASHBOARD = 6


def mutants(sql):
    """Up to PER_DASHBOARD single swaps, taken in turn from each kind, at places spread through the code lines."""
    code = [(m.start(), a, b) for a, b in SWAPS for m in re.finditer(re.escape(a), sql) if "--" not in sql[sql.rfind("\n", 0, m.start()) + 1:m.start()]]
    by_kind = {}
    for pos, a, b in code: by_kind.setdefault(a, []).append((pos, a, b))
    picked = []
    for i in range(3):
        for a, lst in by_kind.items():
            if len(lst) > i and len(picked) < PER_DASHBOARD: picked.append(lst[(len(lst) * (2 * i + 1)) // 6 if len(lst) > 2 else i])
    return [(f"'{a.strip()}' -> '{b.strip()}' at line {sql.count(chr(10), 0, pos) + 1}", sql[:pos] + b + sql[pos + len(a):]) for pos, a, b in picked]


def main():
    caught_out = caught_tests = n = 0
    for d in c.DASHBOARDS:
        src = c.folder("run-2", d)
        keys = [(book, p, c.truth(d, p, f"opensis_{book}")[0]) for book in c.BOOKS for p in c.orig.INPUTS[d]]
        for label, sql in mutants(open(os.path.join(src, "query.sql")).read()):
            tmp = tempfile.mkdtemp()
            for f in ("spec.json", "tests.json"): shutil.copy(os.path.join(src, f), tmp)
            open(os.path.join(tmp, "query.sql"), "w").write(sql)
            spec = json.load(open(os.path.join(tmp, "spec.json")))
            differs = False
            for book, p, key in keys:
                try:
                    h, rows = c.dash.run(os.path.join(tmp, "query.sql"), {**spec["delivery"]["defaults"], **p}, f"opensis_{book}")
                    got = (h, [[c.norm(v) for v in r] for r in rows])
                    differs = key[0] != got[0] or c.diff(key, got) != ([], [])
                except SystemExit:
                    differs = True
                if differs: break
            out = subprocess.run([sys.executable, os.path.join(c.STAGE1, "dash.py"), "check", tmp], capture_output=True, text=True, env={**os.environ, **c.ENV}).stdout
            last = out.strip().split("\n")[-1]
            tests_fail = "tests pass" not in last or last.split(" of ")[0] != last.split(" of ")[1].split(" ")[0]
            n += 1; caught_out += differs; caught_tests += tests_fail
            print(f"{d}: {label}: output {'differs from the legacy' if differs else 'SAME as the legacy'}; own tests {'fail' if tests_fail else 'STILL PASS'}", flush=True)
            shutil.rmtree(tmp)
    print(f"{caught_out} of {n} mistakes change the output on the made-up books; {caught_tests} of {n} are caught by run 2's own tests")


if __name__ == "__main__":
    main()
