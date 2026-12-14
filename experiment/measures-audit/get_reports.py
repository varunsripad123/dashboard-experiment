#!/usr/bin/env python3
"""Writes Apache Fineract's built-in loan reports to reports/, one SQL file per report, unmodified.
Source: https://github.com/apache/fineract (Apache License 2.0), pinned commit below. The reports are rows in
the seed data (0002_initial_data.xml); two later upstream changes to those rows are applied
(0087 renames two reports, 0293 fixes three GROUP BY lists for MySQL). Postgres-only changes are skipped.
Usage: python3 get_reports.py"""
import os, re, json, urllib.request, xml.etree.ElementTree as ET

COMMIT = "7b90ff0d09034946e5427ff4f3156261138edf37"
BASE = f"https://raw.githubusercontent.com/apache/fineract/{COMMIT}/fineract-provider/src/main/resources/db/changelog/tenant/parts/"
NS = {"l": "http://www.liquibase.org/xml/ns/dbchangelog"}
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "tmp")


def fetch(name):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        urllib.request.urlretrieve(BASE + name, path)
    return path


def rows(table):
    for cs in ET.parse(fetch("0002_initial_data.xml")).getroot().findall("l:changeSet", NS):
        for ins in cs.findall("l:insert", NS):
            if ins.get("tableName") == table:
                yield {c.get("name"): c.get("value") or c.get("valueNumeric") or c.text for c in ins.findall("l:column", NS)}


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def main():
    reports = [r for r in rows("stretchy_report") if r["report_type"] == "Table" and r.get("report_sql")]
    by_name = {r["report_name"]: r for r in reports}
    # 0293, MySQL: three GROUP BY fixes, written upstream as text replacements
    fix = open(fetch("0293_fix_stretchy_report_sql.xml")).read()
    block = fix[fix.index("mysql-reports-only-full-group-by"):]
    for m in re.finditer(r"UPDATE stretchy_report\s+SET report_sql = (.*?)WHERE report_name = '([^']+)';", block, re.S):
        pairs = re.findall(r"'((?:[^']|'')*)',\s*'((?:[^']|'')*)'\)", m.group(1))
        for old, new in pairs:
            r = by_name[m.group(2)]
            assert old in r["report_sql"], (m.group(2), old)
            r["report_sql"] = r["report_sql"].replace(old, new)
    for old, new in (("Disbursal_Vs_Awaitingdisbursal", "Disbursal Vs Awaitingdisbursal"), ("Demand_Vs_Collection", "Demand Vs Collection")):
        by_name[old]["report_name"] = new   # 0087
    params = {p["id"]: p for p in rows("stretchy_parameter")}
    links = {}
    for l in rows("stretchy_report_parameter"):
        links.setdefault(l["report_id"], []).append(params[l["parameter_id"]]["parameter_variable"])
    out = os.path.join(HERE, "reports"); os.makedirs(out, exist_ok=True)
    index = []
    for r in reports:
        f = f"{int(r['id']):03d}-{slug(r['report_name'])}.sql"
        open(os.path.join(out, f), "w").write(r["report_sql"].strip() + "\n")
        index.append({"id": int(r["id"]), "name": r["report_name"], "category": r.get("report_category"),
                      "file": f, "description": r.get("description"), "parameters": sorted(links.get(r["id"], []))})
    json.dump({"source": "https://github.com/apache/fineract", "commit": COMMIT, "license": "Apache-2.0", "reports": index},
              open(os.path.join(out, "index.json"), "w"), indent=1)
    print(f"{len(index)} reports written to reports/")


if __name__ == "__main__":
    main()
