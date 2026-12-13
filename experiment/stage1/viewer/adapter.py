"""Viewer adapter: runs inside Deephaven. For every dashboard folder it reads spec.json and query.sql,
runs the query as the read-only viewer user, and publishes the result as a Deephaven table.
It adds no logic: the numbers are whatever query.sql returns."""
import json, os, re
import connectorx as cx
import pyarrow as pa
from deephaven import arrow as dharrow
from deephaven import ui

DASHBOARDS = os.environ.get("DASHBOARDS_DIR", "/dashboards")
DB_URL = os.environ["DASH_DB_URL"]


def _name(header):
    """Deephaven column names cannot contain spaces: 'Days In Arrears' -> 'Days_In_Arrears'."""
    return re.sub(r"\W+", "_", header).strip("_")


def _query(url, sql, names=None):
    t = cx.read_sql(url, sql, return_type="arrow")
    cols = []
    for c in t.columns:   # decimals come back as exact decimals; show them as numbers
        cols.append(c.cast(pa.float64()) if pa.types.is_decimal(c.type) else c.cast(pa.string()) if pa.types.is_large_string(c.type) else c)
    return pa.table(cols, names=names or [_name(n) for n in t.column_names]), t.column_names


def _load(folder, **params):
    """Runs the dashboard's query. Returns (report, data-quality rows or None) as Arrow tables."""
    spec = json.load(open(os.path.join(folder, "spec.json")))
    sql = open(os.path.join(folder, spec["query"])).read()
    values = {**spec["delivery"].get("defaults", {}), **{k: str(v) for k, v in params.items()}}
    for p in spec["parameters"]:
        v = values.get(p["name"])
        if v is None or not re.fullmatch(r"[A-Za-z0-9.\-]+", v) or ("allowed" in p and v not in p["allowed"]):
            raise ValueError(f"{spec['dashboard_id']}: input {p['name']} is missing or not allowed: {v!r}")
        sql = sql.replace("${" + p["name"] + "}", v)
    want = [c["header"] for c in spec["layout"]["columns"]]
    data, got = _query(DB_URL, sql, [_name(h) for h in want])
    if got != want:
        raise ValueError(f"{spec['dashboard_id']}: query returned {got}, spec layout says {want}")
    quality = None
    flagged = [c for c in spec["data_contracts"] if c["on_unknown_value"].endswith("_flag")]
    if flagged:
        parts = []
        for c in flagged:
            table, col = c["field"].split(".")
            a = c["allowed_values"]
            parts.append(f"SELECT '{c['field']}' AS field, t.{col} AS unknown_value, COUNT(*) AS rows_affected, "
                         f"'{c['on_unknown_value']}' AS handling FROM {table} t LEFT JOIN {a['table']} a "
                         f"ON a.{a['column']} = t.{col} WHERE a.{a['column']} IS NULL GROUP BY t.{col}")
        quality = _query(DB_URL, " UNION ALL ".join(parts))[0]
    return data, quality


def open_dashboard(folder, **params):
    """Returns (report table, data-quality table or None). params override the spec's default inputs."""
    data, quality = _load(folder, **params)
    return dharrow.to_table(data), (None if quality is None else dharrow.to_table(quality))


@ui.component
def dashboard_view(folder):
    """The report with its inputs on top and a warning when data breaks a contract. Layout only."""
    spec = json.load(open(os.path.join(folder, "spec.json")))
    defaults = spec["delivery"]["defaults"]
    applied, set_applied = ui.use_state(defaults)

    def load():
        try:
            data, quality = _load(folder, **applied)
            return dharrow.to_table(data), ([] if quality is None else quality.to_pylist()), None
        except Exception as e:
            return None, [], str(e)

    report, unknown, error = ui.use_memo(load, [applied])
    inputs = [ui.picker(*p["allowed"], label=p["name"], description=p["meaning"], name=p["name"],
                        default_selected_key=defaults[p["name"]]) if "allowed" in p else
              ui.text_field(label=p["name"], description=p["meaning"], name=p["name"],
                            default_value=defaults[p["name"]]) for p in spec["parameters"]]
    parts = [ui.heading(f"{spec['title']}  (version {spec['version']}, owner {spec['owner']})", level=3),
             ui.form(ui.flex(*inputs, ui.button("Run", variant="accent", type="submit"),
                             direction="row", gap="size-200", align_items="start", wrap=True),
                     on_submit=lambda data: set_applied({p["name"]: str(data[p["name"]]) for p in spec["parameters"]}))]
    if error:
        parts.append(ui.inline_alert(ui.heading("Could not run"), ui.content(error), variant="negative"))
    if unknown:
        text = "; ".join(f"{u['field']} = {u['unknown_value']} ({u['rows_affected']} rows, {u['handling']})" for u in unknown)
        parts.append(ui.inline_alert(ui.heading("Data quality: values outside the data contract"), ui.content(text), variant="notice"))
    if report is not None:
        parts.append(ui.table(report))
    return ui.flex(*parts, direction="column", gap="size-200")


# Publish every dashboard found, using the version named in the CURRENT file of its folder.
for _d in sorted(os.listdir(DASHBOARDS)):
    _base = os.path.join(DASHBOARDS, _d)
    if not os.path.isfile(os.path.join(_base, "CURRENT")):
        continue
    _folder = os.path.join(_base, open(os.path.join(_base, "CURRENT")).read().strip())
    _var = _name(json.load(open(os.path.join(_folder, "spec.json")))["dashboard_id"])
    _report, _quality = open_dashboard(_folder)
    globals()[_var] = _report
    if _quality is not None:
        globals()[_var + "_data_quality"] = _quality
    globals()[_var + "_view"] = dashboard_view(_folder)
    del _report, _quality
