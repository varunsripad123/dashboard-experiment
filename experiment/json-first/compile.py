#!/usr/bin/env python3
"""Turns a dashboard spec (JSON) into SQL and a plain-English description. Plain code, no AI:
the same spec always gives the same files, byte for byte.

Usage: python3 compile.py spec/aging_summary.v1.0.json
Writes build/<version>/report.sql, description.md and, when the spec asks for flagging, data_quality.sql.
Supports one kind of dashboard only ("bucketed_summary"). Anything the schema does not allow is refused."""
import json, os, sys
import jsonschema

HERE = os.path.dirname(os.path.abspath(__file__))


def load(path):
    spec = json.load(open(path))
    jsonschema.validate(spec, json.load(open(os.path.join(HERE, "spec.schema.json"))))
    # Rules the schema cannot express.
    aliases = {spec["rows"]["alias"]} | {j["alias"] for j in spec["rows"]["joins"]}
    used = [spec["group_by"]["column"], spec["scope"]["office_column"], spec["bucket"]["measure"]["date_column"]]
    used += [f["column"] for f in spec["filters"]] + [c for col in spec["columns"] for c in col.get("sum", [])]
    for col in used:
        if col.split(".")[0] not in aliases:
            sys.exit(f"spec error: {col} uses a table alias that is not declared in rows")
    if spec["group_by"]["column"] not in spec["data_contracts"]:
        sys.exit("spec error: the group_by column needs a data contract (allowed values + on_unknown_value)")
    params = {p["name"] for p in spec["parameters"]}
    for p in [spec["scope"]["office_param"], spec["scope"]["user_hierarchy_param"]] + \
             [f["equals_param"] for f in spec["filters"] if "equals_param" in f]:
        if p not in params:
            sys.exit(f"spec error: parameter {p} is used but not declared")
    b = spec["bucket"]["buckets"]
    limits = [x.get("up_to_days") for x in b]
    if limits[-1] is not None or None in limits[:-1] or limits[:-1] != sorted(set(limits[:-1])):
        sys.exit("spec error: buckets need rising up_to_days, and only the last bucket is open-ended")
    if len({x["label"] for x in b}) != len(b) or len({c["header"] for c in spec["columns"]}) != len(spec["columns"]):
        sys.exit("spec error: bucket labels and column headers must be unique")
    return spec


def from_where(spec, lookup_join=None):
    """FROM ... WHERE ... shared by every query: the rows, their joins, the office scope and the filters."""
    r, s = spec["rows"], spec["scope"]
    lines = [f"    FROM {r['table']} {r['alias']}"]
    for j in r["joins"]:
        lines.append(f"    {j['type'].upper()} JOIN {j['table']} {j['alias']} ON {j['left']} = {j['right']}")
    lines.append(f"    INNER JOIN m_office scope_office ON scope_office.id = {s['office_column']}")
    lines.append(f"    INNER JOIN m_office scope_top ON scope_top.id = ${{{s['office_param']}}}")
    if lookup_join:
        lk, g = spec["group_by"]["lookup"], spec["group_by"]["column"]
        lines.append(f"    {lookup_join} JOIN {lk['table']} lk ON lk.{lk['code_column']} = {g}")
    lines.append("    WHERE scope_office.hierarchy LIKE CONCAT(scope_top.hierarchy, '%')")
    lines.append(f"      AND scope_office.hierarchy LIKE CONCAT('${{{s['user_hierarchy_param']}}}', '%')")
    for f in spec["filters"]:
        if "equals" in f:
            lines.append(f"      AND {f['column']} = {f['equals']}")
        else:
            p = "${" + f["equals_param"] + "}"
            lines.append(f"      AND ({f['column']} = '{p}' OR '{f['all_value']}' = '{p}')")
    return lines


def report_sql(spec):
    g, bk = spec["group_by"], spec["bucket"]
    lk = g["lookup"]
    policy = spec["data_contracts"][g["column"]]["on_unknown_value"]
    shown = "g.grp_name" if g["show"] == "name" else "g.grp_code"
    if policy == "show_and_flag":
        shown = f"IF(g.grp_known = 1, {shown}, CONCAT(g.grp_code, ' (NOT CONFIGURED)'))"
    else:
        shown = f"IFNULL({shown}, g.grp_code)"
    out = [f"-- GENERATED from spec {spec['dashboard_id']} version {spec['version']} by compile.py. Do not edit by hand.",
           "SELECT", f"  {shown} AS `{g['header']}`,", f"  b.label AS `{bk['header']}`,"]
    for i, c in enumerate(spec["columns"], 1):
        zero = "0" if "count" in c else "0.0"
        out.append(f"  IFNULL(a.c{i}, {zero}) AS `{c['header']}`" + ("," if i < len(spec["columns"]) else ""))
    # 1. the groups (currencies) that appear in scope
    out += ["FROM (", f"    SELECT DISTINCT {g['column']} AS grp_code, lk.{lk['name_column']} AS grp_name,"
            f" (lk.{lk['code_column']} IS NOT NULL) AS grp_known"]
    out += from_where(spec, "LEFT" if policy == "show_and_flag" else "INNER")
    out += [") g"]
    # 2. the fixed list of buckets
    out += ["CROSS JOIN ("]
    n = len(bk["buckets"])
    for i, b in enumerate(bk["buckets"], 1):
        out.append(f"    SELECT {i} AS pid, '{b['label']}' AS label" + (" UNION ALL" if i < n else ""))
    out += [") b"]
    # 3. the totals per group and bucket
    out += [("LEFT" if bk["show_empty"] else "INNER") + " JOIN (", "  SELECT d.grp_code, d.pid,"]
    for i, c in enumerate(spec["columns"], 1):
        agg = "COUNT(*)" if "count" in c else f"SUM(d.c{i})"
        out.append(f"    {agg} AS c{i}" + ("," if i < len(spec["columns"]) else ""))
    m = bk["measure"]
    days = f"DATEDIFF(CURDATE(), IFNULL({m['date_column']}, CURDATE()))"
    out += ["  FROM (", f"    SELECT {g['column']} AS grp_code,", "      CASE"]
    for i, b in enumerate(bk["buckets"], 1):
        if "up_to_days" in b:
            out.append(f"        WHEN {days} <= {b['up_to_days']} THEN {i}")
        else:
            out.append(f"        ELSE {i}")
    out.append("      END AS pid" + ("," if any("sum" in c for c in spec["columns"]) else ""))
    sums = [(i, c) for i, c in enumerate(spec["columns"], 1) if "sum" in c]
    for k, (i, c) in enumerate(sums):
        expr = c["sum"][0] if len(c["sum"]) == 1 else " + ".join(f"IFNULL({x}, 0)" for x in c["sum"])
        out.append(f"      {expr} AS c{i}" + ("," if k < len(sums) - 1 else ""))
    out += from_where(spec)
    out += ["  ) d", "  GROUP BY d.grp_code, d.pid", ") a ON a.grp_code = g.grp_code AND a.pid = b.pid"]
    order = "g.grp_code" if g["sort_by"] == "code" else "g.grp_name"
    out.append(f"ORDER BY {order}, b.pid")
    return "\n".join(out) + "\n"


def data_quality_sql(spec):
    """Lists values that break a data contract, for the warning banner. None when nothing is flagged."""
    g = spec["group_by"]
    policy = spec["data_contracts"][g["column"]]["on_unknown_value"]
    if policy == "exclude_silently":
        return None
    out = [f"-- GENERATED from spec {spec['dashboard_id']} version {spec['version']} by compile.py. Do not edit by hand.",
           f"SELECT '{g['column']}' AS field, {g['column']} AS unknown_value, COUNT(*) AS rows_affected,"
           f" '{policy}' AS handling"]
    out += from_where(spec, "LEFT")
    out += [f"      AND lk.{g['lookup']['code_column']} IS NULL", f"    GROUP BY {g['column']}", f"    ORDER BY {g['column']}"]
    return "\n".join(out) + "\n"


def english(spec):
    g, bk, r = spec["group_by"], spec["bucket"], spec["rows"]
    c = spec["data_contracts"][g["column"]]
    L = [f"REPORT: {spec['title']}", f"Version {spec['version']}. Owner: {spec['owner']}.",
         "Generated from the JSON spec. To change the report, change the spec, not this text.", "", "DATA",
         f"- One row of data per {r['what'][:-1]} (table {r['table']})."]
    for j in r["joins"]:
        L.append(f"- {'Always has' if j['type'] == 'inner' else 'May have'} a matching record in {j['table']}.")
    for f in spec["filters"]:
        L.append(f"- Filter: {f['meaning']} ({f['column']}" + (f" = {f['equals']})." if "equals" in f else
                 f" = the {f['equals_param']} parameter, or everything when it is {f['all_value']})."))
    L += ["", "DATA CONTRACT",
          f"- {g['column']} must be one of the values in {c['allowed_values']['from_table']}.{c['allowed_values']['column']}.",
          "- A value not on that list: " + {
              "exclude_silently": "the rows are left out of the report, with no warning.",
              "exclude_and_flag": "the rows are left out of the report, and listed in the data-quality warning.",
              "show_and_flag": "the rows are shown in their own section marked (NOT CONFIGURED), and listed in the data-quality warning.",
          }[c["on_unknown_value"]], "", "RULES",
          f"- Days = days from {bk['measure']['date_column']} until today. A missing record or blank date counts as today (0 days).",
          f"- Each row falls in exactly one bucket ({bk['header']}):"]
    prev = None
    for i, b in enumerate(bk["buckets"], 1):
        if prev is None:
            rng = f"{b['up_to_days']} days or fewer (includes blank and future dates)"
        elif "up_to_days" in b:
            rng = f"{prev + 1} to {b['up_to_days']} days"
        else:
            rng = f"{prev + 1} days or more"
        L.append(f"  {i}. {b['label']}: {rng}")
        prev = b.get("up_to_days")
    L.append("- Amounts are added up for whichever bucket the row falls in, including the first one.")
    L += ["", "LAYOUT", f"- One section per {g['header']} that has at least one row in scope, ordered by its {g['sort_by']}, showing its {g['show']}.",
          "- Every section shows all buckets in the order above; an empty bucket shows zeros." if bk["show_empty"]
          else "- Buckets with no rows are not shown.",
          f"- Columns, in this order: {g['header']}, {bk['header']}, " + ", ".join(x["header"] for x in spec["columns"]) + "."]
    for x in spec["columns"]:
        L.append(f"  - {x['header']}: " + (f"number of {r['what']}" if "count" in x else
                 "total of " + " plus ".join(x["sum"]) + (" (a blank amount counts as 0)" if len(x["sum"]) > 1 else "")))
    s = spec["scope"]
    L += ["", "ACCESS", f"- Covers the office given by {s['office_param']} and the offices under it,",
          f"  limited to offices under the user's own office path ({s['user_hierarchy_param']}).", "", "ACCEPTANCE EXAMPLES"]
    L += [f"- {e['case']}" for e in spec["acceptance_examples"]]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    spec = load(sys.argv[1])
    out = os.path.join(HERE, "build", "v" + spec["version"])
    os.makedirs(out, exist_ok=True)
    files = {"report.sql": report_sql(spec), "description.md": english(spec), "data_quality.sql": data_quality_sql(spec)}
    for name, text in files.items():
        path = os.path.join(out, name)
        if text is None:
            if os.path.exists(path): os.remove(path)
            continue
        open(path, "w").write(text)
        print("wrote", os.path.relpath(path, HERE))
