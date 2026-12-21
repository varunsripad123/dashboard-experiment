"""Queries across related tables, built from model.json. The same idea as picker/pick.py (a pick names things from
a list and code builds the query), for a database where the numbers live on different tables.

The one rule that keeps totals right: every measure is added up on its own table first, and only then are the
results put side by side. Tables are only ever joined from the "many" side to the "one" side (an instalment to
its loan, a loan to its client, a client to its branch), so a join can never repeat a row that is being counted.

  python3 relational/rel.py verify             check model.json against the database
  python3 relational/rel.py sql '<pick>'       print the query a pick becomes
  python3 relational/rel.py run '<pick>'       run it
"""
import calendar, datetime, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DB = "fin_rel"
MAX_MEASURES, MAX_GROUPS, MAX_N = 6, 2, 240
NONE = "(none)"


def db(query, database=DB):
    out = subprocess.run(["docker", "exec", "-i", "fineract-exp", "mariadb", "-uroot", "-pexp", "--batch", "--skip-column-names", database],
                         input=query, capture_output=True, text=True)
    if out.returncode:
        raise RuntimeError(out.stderr.strip())
    return [line.split("\t") for line in out.stdout.splitlines()]


def quote(v):
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


def load_model(path=None):
    m = json.load(open(path or os.path.join(HERE, "model.json")))
    m["_values"] = {}
    return m


# ---- periods -------------------------------------------------------------------------------------------------------

def add_months(d, n):
    k = d.year * 12 + d.month - 1 + n
    return datetime.date(k // 12, k % 12 + 1, 1)


def date_range(period, model):
    """(first day, last day) for a period, or None for all dates. Nothing after the as-of date is included."""
    as_of = datetime.date.fromisoformat(model["as_of"])
    kind = period.get("kind")
    if kind == "all":
        need, got = set(), None
    elif kind == "calendar_years":
        need = {"from", "to"}; got = (datetime.date(int(period["from"]), 1, 1), datetime.date(int(period["to"]), 12, 31))
    elif kind == "months":
        need = {"from", "to"}
        a = datetime.date(*map(int, period["from"].split("-")), 1); b = datetime.date(*map(int, period["to"].split("-")), 1)
        got = (a, b.replace(day=calendar.monthrange(b.year, b.month)[1]))
    elif kind == "last_n":
        need = {"unit", "n"}; n = period["n"]
        if type(n) is not int or not 1 <= n <= MAX_N:
            raise ValueError("n must be a whole number from 1 to %d" % MAX_N)
        if period["unit"] == "days":
            got = (as_of - datetime.timedelta(days=n - 1), as_of)
        elif period["unit"] == "months":       # the last n whole months before the as-of month
            first = as_of.replace(day=1)
            got = (add_months(first, -n), first - datetime.timedelta(days=1))
        else:
            raise ValueError("unit must be days or months")
    else:
        raise ValueError("unknown period kind %r" % kind)
    if set(period) - {"kind"} != need:
        raise ValueError("period %s takes exactly: %s" % (kind, ", ".join(sorted(need)) or "nothing else"))
    if got is None:
        return None
    a, b = got
    if not (datetime.date(2000, 1, 1) <= a <= b):
        raise ValueError("period runs backwards or starts before 2000")
    return a, min(b, as_of)


# ---- the model: what can be reached from where ------------------------------------------------------------------------

class Refused(ValueError):
    pass


def alias_of(path):
    return "f" if not path else "j_" + "__".join(l.replace(".", "_") for l in path)


def base_measures(model, names):
    """The measures that are added up on a table, in order, behind the names picked (a formula names others)."""
    out = []
    for n in names:
        m = model["measures"][n]
        for b in (re.findall(r"\{(\w+)\}", m["formula"]) if "formula" in m else [n]):
            if b not in out:
                out.append(b)
    return out


def field_path(model, fact, fname):
    """The links from a table being added up to the table a field sits on, or None when no way is agreed."""
    f = model["fields"][fname]
    route = model["routes"].get(fact, {}).get(f["from"])
    return None if route is None else tuple(route) + tuple(f["path"])


def joins(model, fact, paths):
    """LEFT JOINs for every link on the given paths. Refuses any link that is not many-to-one."""
    out, done = [], set()
    for path in sorted(paths):
        table = fact
        for i, name in enumerate(path):
            link = model["links"][name]
            if link["kind"] != "many_to_one":
                raise Refused("the link %s is %s: following it would repeat rows" % (name, link["kind"].replace("_", " ")))
            if link["from"] != table:
                raise ValueError("model.json: link %s does not start at %s" % (name, table))
            prefix = path[:i + 1]
            if prefix not in done:
                done.add(prefix)
                to = model["tables"][link["to"]]
                out.append("LEFT JOIN %s %s ON %s.%s = %s.%s" % (to["table"], alias_of(prefix), alias_of(prefix), to["key"], alias_of(path[:i]), link["column"]))
            table = link["to"]
    return out


def unit_of(model, name):
    """(table, date) a measure is added up on. Measures that share both are computed in one pass over the table."""
    m = model["measures"][name]
    return m["table"], m.get("date")


def field_sql(model, fact, fname, date_sql):
    """(key, label, path) for a field as seen from one table."""
    f = model["fields"][fname]
    if "time" in f:
        e = "DATE_FORMAT(%s, %s)" % (date_sql, quote(f["time"]))
        return e, e, ()
    path = field_path(model, fact, fname)
    a = alias_of(path)
    if "labels" in f:
        col = f["column"].format(a=a)
        return col, "CASE %s %s END" % (col, " ".join("WHEN %s THEN %s" % (k, quote(v)) for k, v in f["labels"].items())), path
    return f["key"].format(a=a), f["label"].format(a=a), path


def field_values(model, fname):
    f = model["fields"][fname]
    if fname not in model["_values"]:
        if "labels" in f:
            model["_values"][fname] = list(f["labels"].values())
        elif "all_values" in f:
            model["_values"][fname] = [r[1] for r in db(f["all_values"])]
        else:
            model["_values"][fname] = None
    return model["_values"][fname]


# ---- the check on a pick ----------------------------------------------------------------------------------------------

def check(pick, model):
    """Reasons the pick is refused. Empty list = everything is in the model and can be reached without repeating rows."""
    bad = []
    if not isinstance(pick, dict):
        return ["not an object"]
    if pick.get("status") in ("cannot_answer", "unclear"):
        return []
    if pick.get("status") != "ok":
        return ["status must be ok, cannot_answer or unclear"]
    extra = set(pick) - {"id", "status", "measures", "group_by", "filters", "period", "top", "keep_empty"}
    if extra:
        bad.append("unknown keys: %s" % ", ".join(sorted(extra)))
    ms = pick.get("measures")
    if not isinstance(ms, list) or not 1 <= len(ms) <= MAX_MEASURES or len(set(map(str, ms))) != len(ms):
        bad.append("measures must be a list of 1 to %d different names" % MAX_MEASURES); ms = []
    for m in ms:
        if m not in model["measures"]:
            bad.append("measure not in the list: %r" % (m,))
    ms = [m for m in ms if m in model["measures"]]
    gs = pick.get("group_by", [])
    if not isinstance(gs, list) or len(gs) > MAX_GROUPS or len(set(map(str, gs))) != len(gs):
        bad.append("group_by must be a list of at most %d different fields" % MAX_GROUPS); gs = []
    fs = pick.get("filters", [])
    if not isinstance(fs, list):
        bad.append("filters must be a list"); fs = []
    used, seen = [], set()
    for g in gs:
        if g not in model["fields"]:
            bad.append("group_by field not in the list: %r" % (g,))
        else:
            used.append(g)
    for f in fs:
        if not isinstance(f, dict) or set(f) != {"field", "op", "values"}:
            bad.append("a filter needs exactly field, op, values"); continue
        name = f["field"]
        if not isinstance(name, str) or name not in model["fields"] or "time" in model["fields"][name]:
            bad.append("field cannot be filtered: %r" % (name,)); continue
        if name in seen:
            bad.append("field filtered twice: %s" % name)
        seen.add(name); used.append(name)
        if f["op"] not in ("is", "is_not"):
            bad.append("op must be is or is_not")
        vs = f["values"]
        if not isinstance(vs, list) or not vs:
            bad.append("filter values must be a non-empty list"); continue
        try:
            stored = field_values(model, name) or []
        except Exception:
            stored = []
        for v in vs:
            if v not in stored:
                bad.append("value not stored for %s: %r" % (name, v))
    bases = base_measures(model, ms)
    for b in bases:
        table, date = unit_of(model, b)
        for name in dict.fromkeys(used):
            f = model["fields"][name]
            if "time" in f:
                if not date:
                    bad.append("%s cannot be split by %s: it is a figure as of today and has no date" % (b, name))
                continue
            path = field_path(model, table, name)
            if path is None:
                bad.append("%s cannot be split by %s: no way is agreed from the %s table to the %s table" % (b, name, table, f["from"]))
                continue
            for link in path:
                if model["links"][link]["kind"] != "many_to_one":
                    bad.append("%s cannot be split by %s: the link %s is %s and would repeat rows" % (b, name, link, model["links"][link]["kind"].replace("_", " ")))
    try:
        r = date_range(pick.get("period") if isinstance(pick.get("period"), dict) else {}, model)
        if r and bases and not any(unit_of(model, b)[1] for b in bases):
            bad.append("period: none of these measures has a date; they are figures as of today, so the period must be all")
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        bad.append("period: %s" % e)
    if pick.get("keep_empty") not in (None, False, True):
        bad.append("keep_empty must be true or false")
    if pick.get("keep_empty") and not (len(gs) == 1 and gs[0] in model["fields"] and "all_values" in model["fields"][gs[0]]):
        bad.append("keep_empty needs exactly one group_by field that has a list of all its values")
    top = pick.get("top")
    if top is not None:
        if (not isinstance(top, dict) or set(top) != {"n", "order"} or type(top["n"]) is not int or not 1 <= top["n"] <= MAX_N
                or top["order"] not in ("highest", "lowest")):
            bad.append("top must be null or {n: 1 to %d, order: highest or lowest}" % MAX_N)
        elif not gs:
            bad.append("top needs a group_by")
    return bad


def canonical(pick, model):
    """The same pick written one way, so two picks that differ only in order compare equal."""
    if pick.get("status") != "ok":
        return {"status": pick.get("status")}
    r = date_range(pick["period"], model)
    top = pick.get("top")
    return {"status": "ok", "measures": sorted(pick["measures"]), "group_by": sorted(pick.get("group_by", [])),
            "filters": sorted([f["field"], f["op"], sorted(f["values"])] for f in pick.get("filters", [])),
            "dates": [r[0].isoformat(), r[1].isoformat()] if r else None, "keep_empty": bool(pick.get("keep_empty")),
            "top": [top["n"], top["order"], pick["measures"][0]] if top else None}


# ---- the assembler ----------------------------------------------------------------------------------------------------

def assemble(pick, model, dates=None):
    """One read-only query for a pick that passed check(). Columns: group fields, then measures, both in the order picked.
    dates = (first day, last day) replaces the pick's own period."""
    r = dates or date_range(pick["period"], model)
    groups = list(pick.get("group_by", [])); filters = pick.get("filters", [])
    bases = base_measures(model, pick["measures"])
    units = {}
    for b in bases:
        units.setdefault(unit_of(model, b), []).append(b)
    ctes, where_of = [], {}
    for i, ((table, date), names) in enumerate(units.items()):
        t = model["tables"][table]
        al = {name: alias_of(tuple(route)) for name, route in model["routes"][table].items()}
        date_sql = date.format(**al) if date else None
        paths, cols, keys = set(), [], []
        for j, g in enumerate(groups):
            key, label, path = field_sql(model, table, g, date_sql)
            paths.add(path); cols += ["%s AS k%d" % (key, j), "%s AS g%d" % (label, j)]; keys += [key, label]
        where = []
        if date_sql:
            where.append("%s IS NOT NULL" % date_sql)
            if r:
                where.append("%s BETWEEN '%s' AND '%s'" % (date_sql, r[0].isoformat(), r[1].isoformat()))
        for f in filters:
            _, label, path = field_sql(model, table, f["field"], date_sql)
            paths.add(path); vals = ", ".join(quote(v) for v in sorted(f["values"]))
            where.append("%s IN (%s)" % (label, vals) if f["op"] == "is" else "(%s NOT IN (%s) OR %s IS NULL)" % (label, vals, label))
        for n in names:
            m = model["measures"][n]
            text = (m.get("where", "") + " " + m.get("expr", ""))
            for used in re.findall(r"\{(\w+)\}", text):
                paths.add(tuple(model["routes"][table][used]))
            cond = m["where"].format(**al) if "where" in m else None
            expr = m["expr"].format(**al) if "expr" in m else "1"
            inner = "CASE WHEN %s THEN %s END" % (cond, expr) if cond else expr
            if m["agg"] == "count":
                cols.append("%s AS `%s`" % ("COUNT(%s)" % inner if cond else "COUNT(*)", n))
            elif m["agg"] == "sum":
                cols.append("COALESCE(SUM(%s), 0) AS `%s`" % (inner, n))
            elif m["agg"] == "count_distinct":
                cols.append("COUNT(DISTINCT %s) AS `%s`" % (inner, n))
            else:
                raise ValueError("model.json: unknown agg %r on %s" % (m["agg"], n))
        sql = "SELECT " + ",\n         ".join(cols) + "\n  FROM %s f" % t["table"]
        for jn in joins(model, table, paths - {()}):
            sql += "\n  " + jn
        if where:
            sql += "\n  WHERE " + "\n    AND ".join(where)
        if keys:
            sql += "\n  GROUP BY " + ", ".join(str(2 * j + 1) + ", " + str(2 * j + 2) for j in range(len(groups)))
        ctes.append("u%d AS (\n  %s\n)" % (i, sql)); where_of[i] = names
    place = {n: i for i, names in where_of.items() for n in names}

    def value(n):
        return "COALESCE(u%d.`%s`, 0)" % (place[n], n)

    out = []
    for n in pick["measures"]:
        m = model["measures"][n]
        out.append("%s AS `%s`" % (re.sub(r"\{(\w+)\}", lambda x: value(x.group(1)), m["formula"]) if "formula" in m else value(n), n))
    if groups:
        ks = ", ".join("k%d, g%d" % (j, j) for j in range(len(groups)))
        parts = ["SELECT %s FROM u%d" % (ks, i) for i in where_of]
        if pick.get("keep_empty"):
            parts.insert(0, "SELECT v.* FROM (%s) v" % model["fields"][groups[0]]["all_values"])
        ctes.append("spine (%s) AS (\n  %s\n)" % (ks, "\n  UNION\n  ".join(parts)))
        sel = ["COALESCE(spine.g%d, %s) AS `%s`" % (j, quote(NONE), g) for j, g in enumerate(groups)] + out
        frm = "FROM spine" + "".join("\nLEFT JOIN u%d ON %s" % (i, " AND ".join("u%d.k%d <=> spine.k%d" % (i, j, j) for j in range(len(groups)))) for i in where_of)
        order = ", ".join("spine.g%d, spine.k%d" % (j, j) for j in range(len(groups)))
        top = pick.get("top")
        if top:
            order = "%d %s, %s\nLIMIT %d" % (len(groups) + 1, "DESC" if top["order"] == "highest" else "ASC", order, top["n"])
    else:
        sel, order = out, None
        frm = "FROM " + " CROSS JOIN ".join("u%d" % i for i in where_of)
    return "WITH " + ",\n".join(ctes) + "\nSELECT " + ",\n       ".join(sel) + "\n" + frm + ("\nORDER BY " + order if order else "")


def run(pick, model, database=DB, dates=None):
    bad = check(pick, model)
    if bad:
        raise Refused("; ".join(bad))
    return db(assemble(pick, model, dates), database)


# ---- checking the model against the database --------------------------------------------------------------------------

def verify(model, database=DB):
    """What the model claims about the tables, checked: keys are unique, and each link really is many-to-one.
    Returns (lines to print, number of claims that do not hold)."""
    lines, wrong = [], 0
    for name, t in model["tables"].items():
        n, d, nulls = db("SELECT COUNT(*), COUNT(DISTINCT %s), SUM(%s IS NULL) FROM %s" % (t["key"], t["key"], t["table"]), database)[0]
        ok = n == d and nulls in ("0", "NULL")
        wrong += not ok
        lines.append("%-12s %-28s %8s rows  key %-8s %s" % (name, t["table"], format(int(n), ","), t["key"], "unique" if ok else "NOT UNIQUE (%s different, %s empty)" % (d, nulls)))
    for name, l in model["links"].items():
        if l["kind"] == "many_to_many":
            worst = db("SELECT MAX(c) FROM (SELECT COUNT(*) c FROM %s GROUP BY client_id) x" % l["through"], database)[0][0]
            lines.append("%-20s many to many through %s: up to %s rows per %s. Never followed" % (name, l["through"], worst, l["from"]))
            continue
        a, b = model["tables"][l["from"]], model["tables"][l["to"]]
        empty, orphan = db("SELECT SUM(x.%s IS NULL), SUM(x.%s IS NOT NULL AND y.%s IS NULL) FROM %s x LEFT JOIN %s y ON y.%s = x.%s" % (
            l["column"], l["column"], b["key"], a["table"], b["table"], b["key"], l["column"]), database)[0]
        wrong += orphan not in ("0", "NULL")
        lines.append("%-20s %s.%s -> %s.%s   %s with none, %s pointing at a row that does not exist" % (
            name, a["table"], l["column"], b["table"], b["key"], format(int(empty or 0), ","), orphan))
    return lines, wrong


if __name__ == "__main__":
    model = load_model()
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "verify":
        lines, wrong = verify(model)
        print("\n".join(lines)); print("\n%s" % ("every claim holds" if not wrong else "%d claims do NOT hold" % wrong))
        sys.exit(1 if wrong else 0)
    elif cmd in ("sql", "run"):
        pick = json.loads(sys.argv[2])
        bad = check(pick, model)
        if bad:
            print("refused: " + "; ".join(bad)); sys.exit(1)
        if cmd == "sql":
            print(assemble(pick, model))
        else:
            for row in db(assemble(pick, model)):
                print("\t".join(row))
    else:
        print(__doc__)
