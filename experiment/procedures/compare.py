#!/usr/bin/env python3
"""Compares the extraction runs with openSIS's own procedures.

  python3 compare.py checks      each run's own spec, query and tests (dash.py check)
  python3 compare.py original    each run's query against what the procedures leave behind, both books, every input set
  python3 compare.py agree       do the runs' queries agree with each other on the same inputs
  python3 compare.py tests       each run's tests replayed against the procedures themselves

Needs the test database container (fineract-exp) with opensis_a and opensis_b loaded: get_source.py, db/load.sh
"""
import collections, decimal, itertools, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
STAGE1 = os.path.join(HERE, "..", "stage1")
ENV = {"DASH_SCHEMA_FILE": os.path.join(HERE, "tmp", "schema_min.sql"), "DASH_SESSION_SQL": "SET sql_mode='NO_ENGINE_SUBSTITUTION';\n",
       "DASH_SCRATCH_DB": "opensis_test", "DASH_MEASURES": os.path.join(HERE, "no-shared-measures.json")}
os.environ.update(ENV)
sys.path.insert(0, STAGE1)
import dash  # noqa: E402
import original as orig  # noqa: E402

RUNS = sorted(d for d in os.listdir(os.path.join(HERE, "runs")) if d.startswith("run-"))
DASHBOARDS = list(orig.INPUTS)
BOOKS = ["a", "b"]


def folder(run, d): return os.path.join(HERE, "runs", run, d)


def norm(v):
    """One text form for a value from either side: blanks and numbers (3.250000 and 3.25 are the same number)."""
    if v in ("", "NULL"): return ""
    try: return str(decimal.Decimal(v).normalize() + 0)
    except decimal.InvalidOperation: return v


def output(run, d, params, db):
    """A run's query on a database. Returns (header, rows) or a text saying why it did not run."""
    try:
        spec = json.load(open(os.path.join(folder(run, d), "spec.json")))
        h, rows = dash.run(os.path.join(folder(run, d), spec["query"]), {**spec["delivery"]["defaults"], **params}, db)
        return h, [[norm(v) for v in r] for r in rows]
    except SystemExit as e:
        return str(e)
    except (OSError, KeyError, ValueError) as e:
        return f"files unusable: {e}"


def truth(d, params, db):
    (h, rows), errors = orig.original(d, params, db)
    return (h, [[norm(v) for v in r] for r in rows]), errors


def diff(a, b):
    ca, cb = collections.Counter(map(tuple, a[1])), collections.Counter(map(tuple, b[1]))
    return list((ca - cb).elements()), list((cb - ca).elements())


def checks():
    for run, d in itertools.product(RUNS, DASHBOARDS):
        print(f"--- {run} {d}", flush=True)
        subprocess.run([sys.executable, os.path.join(STAGE1, "dash.py"), "check", folder(run, d)], env={**os.environ, **ENV})


def original():
    keys = {}
    for d in DASHBOARDS:
        for book in BOOKS:
            for params in orig.INPUTS[d]:
                keys[d, book, orig.name(params)] = (params, truth(d, params, f"opensis_{book}")[0])
    for d in DASHBOARDS:
        for run in RUNS:
            same = n = rows_same = rows_all = 0
            notes = []
            for (d2, book, label), (params, key) in keys.items():
                if d2 != d: continue
                n += 1
                got = output(run, d, params, f"opensis_{book}")
                rows_all += len(key[1])
                if isinstance(got, str):
                    notes.append(f"book {book.upper()} {label}: {got[:160]}"); continue
                only_key, only_got = diff(key, got)
                ok = key[0] == got[0] and not only_key and not only_got
                same += ok
                rows_same += len(key[1]) - len(only_key)
                if not ok:
                    notes.append(f"book {book.upper()} {label}: {len(key[1])} rows in the original, {len(only_key)} not reproduced, {len(only_got)} rows the original does not have"
                                 + ("" if key[0] == got[0] else f"; headers differ: {got[0]}"))
                    for x in only_key[:2]: notes.append("      original: " + " | ".join(x))
                    for x in only_got[:2]: notes.append(f"      {run}   : " + " | ".join(x))
            print(f"{d} {run}: {same} of {n} input sets identical to the original; {rows_same} of {rows_all} original rows reproduced exactly")
            for x in notes: print("    " + x)


def agree():
    for d in DASHBOARDS:
        outs = {(r, book, orig.name(p)): output(r, d, p, f"opensis_{book}") for r in RUNS for book in BOOKS for p in orig.INPUTS[d]}
        for a, b in itertools.combinations(RUNS, 2):
            same = n = 0
            for book in BOOKS:
                for p in orig.INPUTS[d]:
                    x, y = outs[a, book, orig.name(p)], outs[b, book, orig.name(p)]
                    n += 1
                    same += (not isinstance(x, str)) and (not isinstance(y, str)) and x[0] == y[0] and diff(x, y) == ([], [])
            print(f"{d}: {a} and {b} give the same rows on {same} of {n} input sets")


def tests():
    """Loads each test's made-up rows, runs the legacy procedures on them, and checks the test's expectations against what they leave."""
    schema = open(ENV["DASH_SCHEMA_FILE"]).read() + open(os.path.join(HERE, "tmp", "routines.sql")).read()
    db = "opensis_replay"
    for run, d in itertools.product(RUNS, DASHBOARDS):
        try:
            spec, _, suite = dash.load(folder(run, d))
        except (OSError, KeyError, ValueError) as e:
            print(f"{d} {run}: files unusable: {e}"); continue
        key = spec["layout"]["row_key"]
        held, failed = 0, []
        for t in suite["tests"]:
            p = subprocess.run(["docker", "exec", "-i", "fineract-exp", "mariadb", "-uroot", "-pexp", "--batch"], capture_output=True, text=True,
                               input="\n".join([f"DROP DATABASE IF EXISTS {db}; CREATE DATABASE {db}; USE {db};", schema] + dash.fixture_sql(t, suite)))
            if p.returncode != 0:
                failed.append((t["case"], "test rows could not be loaded: " + p.stderr.strip()[:150])); continue
            (header, rows), errors = orig.original(d, {**spec["delivery"]["defaults"], **t.get("params", {})}, db)
            bad = []
            if "expect_rows" in t and len(rows) != t["expect_rows"]: bad.append(f"expected {t['expect_rows']} row(s), the legacy leaves {len(rows)}")
            for want in t.get("expect", []):
                ks = {k: want[k] for k in key if k in want}
                match = [r for r in rows if all(k in header and (r[header.index(k)] == ("NULL" if v is None else str(v)) or (v is not None and dash.same(r[header.index(k)], v))) for k, v in ks.items())]
                if len(match) != 1:
                    bad.append(f"no single row for {ks}"); continue
                for k, v in want.items():
                    if k not in header: bad.append(f"no column {k}")
                    elif not dash.same(match[0][header.index(k)], v): bad.append(f"{ks} {k}: test expects {v}, the legacy gives {match[0][header.index(k)]}")
            if bad: failed.append((t["case"], bad[0] + (f" (a legacy call stopped: {errors[0][:90]})" if errors else "")))
            else: held += 1
        print(f"{d} {run}: {held} of {len(suite['tests'])} tests hold against the legacy procedures")
        for case, why in failed: print(f"    {case[:110]}\n        {why}")
    subprocess.run(["docker", "exec", "-i", "fineract-exp", "mariadb", "-uroot", "-pexp", "-e", f"DROP DATABASE IF EXISTS {db}"])


if __name__ == "__main__":
    {"checks": checks, "original": original, "agree": agree, "tests": tests}[sys.argv[1]]()
