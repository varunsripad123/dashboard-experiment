"""Hands out the requests and scores what comes back.

  python3 picker/score.py expected            check every right answer in questions.txt builds and runs
  python3 picker/score.py packs DIR RUNS SLICES   write the request files a model is given, shuffled differently for each run
  python3 picker/score.py collect DIR NAME    copy the answer files from DIR into picker/runs/NAME/
  python3 picker/score.py score NAME          score picker/runs/NAME/ and write picker/results/NAME.json
"""
import collections, concurrent.futures, decimal, hashlib, itertools, json, os, random, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pick as P

SHORT = {"a": "approvals", "d": "disbursements", "p": "payoffs", "c": "charge_offs"}
STATUS = {"CANNOT": "cannot_answer", "UNCLEAR": "unclear"}


def parse_answer(cols):
    """One right answer from questions.txt, as a pick. top '*' is kept as {"n": "*", ...} until scoring."""
    if cols[0] in STATUS:
        return {"status": STATUS[cols[0]]}
    measures, group, filters, period, top = cols
    pick = {"status": "ok",
            "measures": [SHORT[m.strip().split(".")[0]] + "." + m.strip().split(".")[1] for m in measures.split(",")],
            "group_by": [] if group == "-" else [g.strip() for g in group.split(",")],
            "filters": [], "top": None}
    if filters != "-":
        for f in filters.split(" && "):
            op = "is_not" if "!=" in f else "is"
            field, values = f.split("!=" if op == "is_not" else "=", 1)
            pick["filters"].append({"field": field.strip(), "op": op, "values": [v.strip() for v in values.split(" ^^ ")]})
    w = period.split()
    if w[0] == "all":
        pick["period"] = {"kind": "all"}
    elif w[0] in ("cy", "fy"):
        a, _, b = w[1].partition("-")
        pick["period"] = {"kind": "calendar_years" if w[0] == "cy" else "fiscal_years", "from": int(a), "to": int(b or a)}
    elif w[0] == "m":
        a, b = w[1].split("..")
        pick["period"] = {"kind": "months", "from": a, "to": b}
    elif w[0] == "last":
        pick["period"] = {"kind": "last_n", "unit": w[2], "n": int(w[1])}
    else:
        raise ValueError("period? " + period)
    if top != "-":
        order, n = top.split()
        pick["top"] = {"n": "*" if n == "*" else int(n), "order": {"top": "highest", "bottom": "lowest"}[order]}
    return pick


def questions():
    out = []
    for line in open(os.path.join(HERE, "questions.txt")):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        cols = [c.strip() for c in line.split(" | ")]
        if cols[0] == "+":
            out[-1]["right"].append(parse_answer(cols[1:]))
        else:
            out.append({"id": "q%03d" % (len(out) + 1), "set": cols[0], "text": cols[1], "right": [parse_answer(cols[2:])]})
    for q in out:
        first = q["right"][0]["status"]
        q["kind"] = {"ok": "answer", "cannot_answer": "cannot", "unclear": "unclear"}[first]
    return out


# ---- running queries, with a file cache so a query runs once ---------------------------------------------------------

CACHE_FILE = os.path.join(HERE, "tmp", "query_cache.json")
_cache = None


def norm(v):
    if v == "NULL":
        return None
    try:
        return str(round(decimal.Decimal(v), 4).normalize())
    except decimal.InvalidOperation:
        return v


def run_all(sqls):
    """{sql: sorted rows} for every query given, running the ones not seen before, eight at a time."""
    global _cache
    if _cache is None:
        _cache = json.load(open(CACHE_FILE)) if os.path.exists(CACHE_FILE) else {}
    todo = sorted({s for s in sqls if hashlib.sha1(s.encode()).hexdigest() not in _cache})

    def one(sql):
        return sql, sorted([[norm(v) for v in row] for row in P.db(sql)], key=lambda r: json.dumps(r))
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for sql, rows in pool.map(one, todo):
            _cache[hashlib.sha1(sql.encode()).hexdigest()] = rows
    if todo:
        os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
        json.dump(_cache, open(CACHE_FILE, "w"))
    return {s: _cache[hashlib.sha1(s.encode()).hexdigest()] for s in sqls}


def with_top(right, model_pick):
    """A right answer whose top is '*' takes the model's n, or no top if the model gave none."""
    if not right.get("top") or right["top"]["n"] != "*":
        return right
    r = dict(right)
    mt = model_pick.get("top") if model_pick else None
    r["top"] = {"n": mt["n"], "order": right["top"]["order"]} if mt else None
    return r


# ---- commands ------------------------------------------------------------------------------------------------------

def cmd_expected():
    cat = P.load_catalog(); qs = questions(); sqls = []; bad = 0
    for q in qs:
        for r in q["right"]:
            if r["status"] != "ok":
                continue
            r = with_top(r, {"top": {"n": 10}})
            errs = P.check(r, cat)
            if errs:
                bad += 1; print(q["id"], q["text"], errs)
            else:
                sqls.append(P.assemble(r, cat))
    res = run_all(sqls)
    empty = [s for s in sqls if not res[s]]
    kinds = collections.Counter((q["set"], q["kind"]) for q in qs)
    print("%d requests: %s" % (len(qs), ", ".join("%s %s %d" % (s, k, n) for (s, k), n in sorted(kinds.items()))))
    print("%d right answers that are queries, %d refused by the check, %d ran, %d returned no rows" % (len(sqls) + bad, bad, len(res), len(empty)))
    for s in empty:
        print("NO ROWS:\n" + s)


def cmd_packs(folder, runs, slices):
    qs = questions()
    for run in range(1, runs + 1):
        order = qs[:]; random.Random(1000 + run).shuffle(order)
        d = os.path.join(folder, "run-%d" % run); os.makedirs(d, exist_ok=True)
        for k in range(slices):
            part = order[k::slices]
            open(os.path.join(d, "slice-%d.questions.txt" % (k + 1)), "w").write("".join("%s: %s\n" % (q["id"], q["text"]) for q in part))
    for f in ("INSTRUCTIONS.md", "CATALOG.md"):
        shutil.copy(os.path.join(HERE, "pack", f), folder)
    print("%d requests, %d runs of %d slices, in %s" % (len(qs), runs, slices, folder))


def cmd_collect(folder, name):
    n = 0
    for run in sorted(os.listdir(folder)):
        if not run.startswith("run-"):
            continue
        dest = os.path.join(HERE, "runs", name, run); os.makedirs(dest, exist_ok=True)
        for f in sorted(os.listdir(os.path.join(folder, run))):
            if f.endswith(".answers.jsonl"):
                shutil.copy(os.path.join(folder, run, f), dest); n += 1
    print("%d answer files copied to runs/%s" % (n, name))


def read_run(folder):
    """{id: pick or None when the line is not JSON}. A later line for the same id is ignored."""
    got = {}
    for f in sorted(os.listdir(folder)):
        for line in open(os.path.join(folder, f)):
            line = line.strip()
            if not line:
                continue
            try:
                p = json.loads(line)
                got.setdefault(p["id"], p)
            except (ValueError, KeyError, TypeError):
                got.setdefault("unreadable-%d" % len(got), None)
    return got


def cmd_score(name):
    cat = P.load_catalog(); qs = questions()
    base = os.path.join(HERE, "runs", name)
    runs = [read_run(os.path.join(base, r)) for r in sorted(os.listdir(base)) if r.startswith("run-")]
    # what each answer is: missing, refused by the check, a non-answer status, or a query
    cells = {}; sqls = set()
    for q in qs:
        for i, run in enumerate(runs):
            p = run.get(q["id"])
            if p is None:
                cells[q["id"], i] = {"what": "missing"}; continue
            errs = P.check(p, cat)
            if errs:
                cells[q["id"], i] = {"what": "refused", "why": errs, "pick": p}; continue
            if p["status"] != "ok":
                cells[q["id"], i] = {"what": p["status"], "sig": p["status"]}; continue
            sql = P.assemble(p, cat); sqls.add(sql)
            c = {"what": "query", "pick": p, "sql": sql, "sig": json.dumps(P.canonical(p), sort_keys=True), "right_sqls": []}
            for r in q["right"]:
                if r["status"] == "ok":
                    rs = P.assemble(with_top(r, p), cat); c["right_sqls"].append(rs); sqls.add(rs)
            # the same pick with some measures left out, to spot "the right number plus extra columns"
            c["part_sqls"] = []
            ms = p["measures"]
            for k in range(1, len(ms)):
                for part in itertools.combinations(ms, k):
                    if p.get("top") and ms[0] not in part:
                        continue                      # a top list stays ranked by the measure the model ranked by
                    part = [ms[0]] + [m for m in part if m != ms[0]] if ms[0] in part else list(part)
                    ps = P.assemble(dict(p, measures=part), cat); c["part_sqls"].append(ps); sqls.add(ps)
            cells[q["id"], i] = c
    res = run_all(sqls)
    # outcome of each answer
    for q in qs:
        ok_status = {r["status"] for r in q["right"] if r["status"] != "ok"}
        for i in range(len(runs)):
            c = cells[q["id"], i]
            if c["what"] in ("missing", "refused"):
                c["outcome"] = c["what"]
            elif c["what"] != "query":
                c["outcome"] = "right" if c["what"] in ok_status else "declined"
            else:
                c["rsig"] = hashlib.sha1(json.dumps(res[c["sql"]]).encode()).hexdigest()
                if any(res[c["sql"]] == res[r] for r in c["right_sqls"]):
                    c["outcome"] = "right"
                elif any(res[ps] == res[r] for ps in c["part_sqls"] for r in c["right_sqls"]):
                    c["outcome"] = "extra"            # every right number is there, with measure columns nobody asked for
                else:
                    c["outcome"] = "wrong"

    def table(rows):
        n = collections.Counter(cells[q["id"], i]["outcome"] for q in rows for i in range(len(runs)))
        t = sum(n.values())
        return {"answers": t, **{k: n[k] for k in ("right", "extra", "declined", "refused", "missing", "wrong")}, "right_pct": round(100.0 * n["right"] / t, 1), "wrong_pct": round(100.0 * n["wrong"] / t, 1)}

    def same(rows, key):
        """How many requests got the same thing in every run. key: sig = same picks, rsig = same result rows."""
        k = 0
        for q in rows:
            sigs = {cells[q["id"], i].get(key) or cells[q["id"], i].get("sig") or cells[q["id"], i]["what"] + str(i) for i in range(len(runs))}
            k += len(sigs) == 1
        return k

    def agree_then_answer(rows, n):
        """A system that asks n times and only answers when all n picks give the same rows; otherwise it asks the person."""
        out = collections.Counter()
        for q in rows:
            for combo in itertools.combinations(range(len(runs)), n):
                cs = [cells[q["id"], i] for i in combo]
                sigs = {c.get("rsig") or c.get("sig") or c["what"] for c in cs}
                if len(sigs) > 1 or cs[0]["what"] != "query":
                    out["not answered"] += 1          # disagreed, or agreed on cannot/unclear, or refused
                else:
                    out["answered " + cs[0]["outcome"]] += 1
        return dict(out)

    groups = {"all": qs, "set A": [q for q in qs if q["set"] == "A"], "set B": [q for q in qs if q["set"] == "B"],
              "expects an answer": [q for q in qs if q["kind"] == "answer"],
              "catalog cannot answer": [q for q in qs if q["kind"] == "cannot"],
              "a person should be asked": [q for q in qs if q["kind"] == "unclear"]}
    report = {"name": name, "runs": len(runs), "requests": len(qs), "outcomes": {}, "same_every_run": {}, "agree_then_answer": {}, "per_run": [], "not_right": []}
    for g, rows in groups.items():
        report["outcomes"][g] = dict(requests=len(rows), **table(rows))
        report["same_every_run"][g] = {"requests": len(rows), "same_picks": same(rows, "sig"), "same_rows": same(rows, "rsig")}
    for i in range(len(runs)):
        n = collections.Counter(cells[q["id"], i]["outcome"] for q in qs)
        report["per_run"].append({k: n[k] for k in ("right", "extra", "declined", "refused", "missing", "wrong")})
    for n in (1, 2, 3, len(runs)):
        if n <= len(runs):
            report["agree_then_answer"][str(n)] = agree_then_answer(qs, n)
    right_every_run = sum(all(cells[q["id"], i]["outcome"] == "right" for i in range(len(runs))) for q in qs)
    wrong_any_run = sum(any(cells[q["id"], i]["outcome"] == "wrong" for i in range(len(runs))) for q in qs)
    report["right_in_every_run"] = right_every_run; report["wrong_in_at_least_one_run"] = wrong_any_run
    report["refusal_reasons"] = collections.Counter(w.split(":")[0] for c in cells.values() if c["what"] == "refused" for w in c["why"]).most_common()
    for q in qs:
        outs = [cells[q["id"], i]["outcome"] for i in range(len(runs))]
        if set(outs) != {"right"}:
            seen = collections.Counter()
            for i in range(len(runs)):
                c = cells[q["id"], i]
                seen[(c["outcome"], c.get("sig") or json.dumps(c.get("why") or c["what"]))] += 1
            report["not_right"].append({"id": q["id"], "set": q["set"], "kind": q["kind"], "text": q["text"], "outcomes": outs,
                                        "answers": [{"runs": n, "outcome": o, "answer": s} for (o, s), n in seen.most_common()]})
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    json.dump(report, open(os.path.join(HERE, "results", name + ".json"), "w"), indent=1)

    print("%s: %d runs of %d requests\n" % (name, len(runs), len(qs)))
    print("%-26s %8s %6s %6s %8s %8s %8s %6s   %s" % ("", "answers", "right", "extra", "declined", "refused", "missing", "wrong", "right %  wrong %"))
    for g, o in report["outcomes"].items():
        print("%-26s %8d %6d %6d %8d %8d %8d %6d   %6.1f  %6.1f" % (g, o["answers"], o["right"], o["extra"], o["declined"], o["refused"], o["missing"], o["wrong"], o["right_pct"], o["wrong_pct"]))
    print("\nper run (right, extra, declined, refused, missing, wrong): " + "  ".join("%d/%d/%d/%d/%d/%d" % (r["right"], r["extra"], r["declined"], r["refused"], r["missing"], r["wrong"]) for r in report["per_run"]))
    print("right in every run: %d of %d. wrong in at least one run: %d of %d." % (right_every_run, len(qs), wrong_any_run, len(qs)))
    print("\nsame in every run:")
    for g, s in report["same_every_run"].items():
        print("  %-26s same picks %3d of %3d, same rows %3d of %3d" % (g, s["same_picks"], s["requests"], s["same_rows"], s["requests"]))
    print("\nask n times, answer only when all n give the same rows (every way of choosing n runs):")
    for n, o in report["agree_then_answer"].items():
        t = sum(o.values()); a = o.get("answered right", 0) + o.get("answered extra", 0); w = o.get("answered wrong", 0)
        print("  n=%s: a query ran for %d of %d (%.1f%%), of those wrong %d (%.2f%%)" % (n, a + w, t, 100.0 * (a + w) / t, w, 100.0 * w / max(a + w, 1)))
    print("\nrefusal reasons:", report["refusal_reasons"])


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["expected"]:
        cmd_expected()
    elif a[:1] == ["packs"]:
        cmd_packs(a[1], int(a[2]), int(a[3]))
    elif a[:1] == ["collect"]:
        cmd_collect(a[1], a[2])
    elif a[:1] == ["score"]:
        cmd_score(a[1])
    else:
        print(__doc__)
