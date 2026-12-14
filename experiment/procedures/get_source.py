#!/usr/bin/env python3
"""Downloads openSIS Classic's database files at a fixed commit into tmp/ (not kept in this repo).
Source: https://github.com/OS4ED/openSIS-Classic (GNU GPL), files install/Opensis*MysqlInc.sql.

Writes:
  tmp/OpensisSchemaMysqlInc.sql   the application's tables and views, as downloaded
  tmp/OpensisProcsMysqlInc.sql    its stored procedures and functions, as downloaded
  tmp/routines.sql                the same procedures and functions, cut off before the part that changes
                                  server-wide settings and schedules nightly jobs (nothing else removed)
  tmp/schema_min.sql              the CREATE statements and unique keys, copied unchanged, of the tables and
                                  views the three procedures in this test touch. Used for the small test databases.
Usage: python3 get_source.py"""
import os, re, urllib.request

COMMIT = "fc2aac6d4ea04f4fb0e834a73eecadb1d6f864ef"
BASE = f"https://raw.githubusercontent.com/OS4ED/openSIS-Classic/{COMMIT}/install/"
HERE = os.path.dirname(os.path.abspath(__file__))
TMP = os.path.join(HERE, "tmp")
SQL_MODE = "SET sql_mode='NO_ENGINE_SUBSTITUTION';\n"   # the mode the application itself sets (last lines of its procedures file)
TABLES = ["schools", "school_years", "school_semesters", "school_quarters", "history_marking_periods", "marking_periods",
          "school_gradelevels", "students", "student_enrollment", "enroll_grade", "staff", "school_periods",
          "report_card_grade_scales", "course_periods", "course_period_var", "schedule", "teacher_reassignment",
          "attendance_calendar", "attendance_completed", "attendance_period", "missing_attendance", "program_config",
          "student_report_card_grades", "student_gpa_calculated"]


def fetch(name):
    os.makedirs(TMP, exist_ok=True)
    path = os.path.join(TMP, name)
    if not os.path.exists(path):
        urllib.request.urlretrieve(BASE + name, path)
    return open(path).read()


def main():
    schema, procs = fetch("OpensisSchemaMysqlInc.sql"), fetch("OpensisProcsMysqlInc.sql")
    open(os.path.join(TMP, "routines.sql"), "w").write(SQL_MODE + procs[:procs.index("-- EVENT: SET EVENT SCHEDULER")])
    parts = []
    for t in TABLES:
        m = re.search(r"CREATE (TABLE|VIEW) (IF NOT EXISTS )?`?%s`?\b.*?;" % t, schema, re.S)
        assert m, t
        parts.append(m.group(0))
    for m in re.finditer(r"^ALTER TABLE `?(\w+)`?[^;]*;", schema, re.M):   # the unique keys the application adds to those tables
        if m.group(1) in TABLES and ("PRIMARY KEY" in m.group(0) or "UNIQUE" in m.group(0)):
            parts.append(m.group(0))
    open(os.path.join(TMP, "schema_min.sql"), "w").write(SQL_MODE + "\n\n".join(parts) + "\n")
    print(f"openSIS Classic at {COMMIT[:7]}: {len(procs.splitlines())} lines of procedures, {len(TABLES)} tables and views kept for tests")


if __name__ == "__main__":
    main()
