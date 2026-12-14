#!/usr/bin/env python3
"""Runs openSIS's own procedures, unchanged, and returns what they leave behind, for the three dashboards.

  python3 original.py            writes results/<book>/<dashboard>.<inputs>.tsv for both books

How each one is run is the definition the extraction runs were given (brief/TASK.md):
  opensis-gpa-rank                    empty student_gpa_calculated; one session; CALC_GPA_MP(student, mp) for every student with a
                                      grade row for that marking period, lowest student_id first; then SET_CLASS_RANK_MP(mp)
  opensis-missing-attendance-day      CALL ATTENDANCE_CALC_BY_DATE(date, year, school); the rows for that date, year and school
  opensis-missing-attendance-nightly  CALL CALC_MISSING_ATTENDANCE(); every row of missing_attendance afterwards
The database is put back as it was after each run."""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SESSION = "SET timestamp = UNIX_TIMESTAMP('2026-12-01 12:00:00'); SET sql_mode='NO_ENGINE_SUBSTITUTION';\n"
MA = ("SELECT school_id AS `School ID`, syear AS `School Year`, school_date AS `School Date`, course_period_id AS `Course Period ID`, "
      "period_id AS `Period ID`, teacher_id AS `Teacher ID`, secondary_teacher_id AS `Secondary Teacher ID` FROM missing_attendance")
DEFAULTS = {"opensis-gpa-rank": {"markingPeriodId": "13"},
            "opensis-missing-attendance-day": {"schoolDate": "2026-11-30", "syear": "2026", "schoolId": "1"},
            "opensis-missing-attendance-nightly": {}}
INPUTS = {   # the input sets every comparison uses
    "opensis-gpa-rank": [{"markingPeriodId": m} for m in ("13", "21", "40", "42", "46", "14", "999")],
    "opensis-missing-attendance-day": [{"schoolDate": d, "syear": "2026", "schoolId": s} for d, s in (
        ("2026-11-30", "1"), ("2026-12-01", "1"), ("2026-10-12", "1"), ("2026-10-23", "1"), ("2026-10-26", "1"), ("2026-11-02", "1"), ("2026-11-05", "1"),
        ("2026-11-11", "1"), ("2026-11-14", "1"), ("2026-11-16", "1"), ("2026-11-24", "1"), ("2026-11-25", "1"), ("2026-12-07", "1"), ("2026-12-08", "1"),
        ("2026-11-30", "2"), ("2026-12-01", "2"), ("2026-11-30", "3"))] + [{"schoolDate": "2026-11-30", "syear": "2025", "schoolId": "1"}],
    "opensis-missing-attendance-nightly": [{}],
}


def sql(script, db, force=False):
    p = subprocess.run(["docker", "exec", "-i", "fineract-exp", "mariadb", "-uroot", "-pexp", "--batch"] + (["--force"] if force else []) + [db],
                       input=SESSION + script, capture_output=True, text=True)
    if p.returncode != 0 and not force:
        sys.exit(f"database error: {p.stderr.strip()}")
    lines = [l.split("\t") for l in p.stdout.strip("\n").split("\n")] if p.stdout.strip() else []
    return (lines[0], lines[1:]) if lines else ([], []), [e for e in p.stderr.strip().split("\n") if e.startswith("ERROR")]


def original(dashboard, params, db):
    """Returns ((header, rows), errors). Rows are text, as the database prints them; errors are calls the legacy itself failed on."""
    p = {**DEFAULTS[dashboard], **params}
    if dashboard == "opensis-gpa-rank":
        mp = p["markingPeriodId"]
        assert mp.isdigit()
        (_, students), _ = sql(f"SELECT DISTINCT student_id FROM student_report_card_grades WHERE marking_period_id = '{mp}' ORDER BY student_id + 0;", db)
        calls = "".join(f"SELECT CALC_GPA_MP({s[0]}, {mp}) INTO @done;\n" for s in students)   # SELECT, not DO: DO hides a failing call
        out, errors = sql("DELETE FROM student_gpa_calculated;\n" + calls + f"SELECT SET_CLASS_RANK_MP({mp}) INTO @done;\n"
                          "SELECT student_id AS `Student ID`, gpa AS `GPA`, weighted_gpa AS `Weighted GPA`, unweighted_gpa AS `Unweighted GPA`, "
                          "cum_unweighted_factor AS `Cumulative Unweighted Factor`, grade_level_short AS `Grade Level`, class_rank AS `Class Rank` "
                          f"FROM student_gpa_calculated WHERE marking_period_id = {mp} ORDER BY student_id;\nDELETE FROM student_gpa_calculated;\n", db, force=True)
        return out, errors
    keep = ("DROP TABLE IF EXISTS keep_ma, keep_pc; CREATE TABLE keep_ma AS SELECT * FROM missing_attendance; CREATE TABLE keep_pc AS SELECT * FROM program_config;\n",
            "DELETE FROM missing_attendance; INSERT INTO missing_attendance SELECT * FROM keep_ma; DELETE FROM program_config; INSERT INTO program_config SELECT * FROM keep_pc; DROP TABLE keep_ma, keep_pc;\n")
    if dashboard == "opensis-missing-attendance-day":
        d, y, s = p["schoolDate"], int(p["syear"]), int(p["schoolId"])
        return sql(keep[0] + f"CALL ATTENDANCE_CALC_BY_DATE('{d}', {y}, {s});\n{MA} WHERE school_date = '{d}' AND syear = {y} AND school_id = {s} ORDER BY 4, 5, 6;\n" + keep[1], db, force=True)
    return sql(keep[0] + f"CALL CALC_MISSING_ATTENDANCE();\n{MA} ORDER BY 1, 2, 3, 4, 5, 6, 7;\n" + keep[1], db, force=True)


def name(params):
    return "_".join(params.values()) or "all"


if __name__ == "__main__":
    for book in ("a", "b"):
        os.makedirs(os.path.join(HERE, "results", book), exist_ok=True)
        for d, sets in INPUTS.items():
            for params in sets:
                (header, rows), errors = original(d, params, f"opensis_{book}")
                open(os.path.join(HERE, "results", book, f"{d}.{name(params)}.tsv"), "w").write("\n".join("\t".join(r) for r in [header] + rows) + "\n")
                print(f"book {book.upper()} {d} {json.dumps(params)}: {len(rows)} rows" + (f", {len(errors)} call(s) failed: {errors[0][:120]}" if errors else ""))
