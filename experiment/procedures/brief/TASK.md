# Task: extract three dashboards from stored procedures

`legacy/OpensisProcsMysqlInc.sql` holds the stored procedures and functions of a school information system
(openSIS Classic, MySQL). They do not return tables. They change tables, and the application's screens then
read those tables. Three of those results are to be rebuilt as "stage 1" dashboards: for each, one read-only
query that returns, from the same starting data, exactly the rows the legacy would have left behind.

## What to extract

| Dashboard id | Legacy routines | Inputs (use exactly these names) |
|---|---|---|
| `opensis-gpa-rank` | `CALC_GPA_MP`, `SET_CLASS_RANK_MP` | `markingPeriodId`, default `13` |
| `opensis-missing-attendance-day` | `ATTENDANCE_CALC_BY_DATE` | `schoolDate`, default `2026-11-30`; `syear`, default `2026`; `schoolId`, default `1` |
| `opensis-missing-attendance-nightly` | `CALC_MISSING_ATTENDANCE` | none |

Follow whatever those routines call. How the legacy is run, and what counts as its result:

**`opensis-gpa-rank`** (grade point average and class rank for one marking period)
- Starting point: the table `student_gpa_calculated` is empty.
- In one new database session, for every `student_id` that has at least one row in
  `student_report_card_grades` whose `marking_period_id` equals the input (compared as text), lowest
  `student_id` first: `SELECT CALC_GPA_MP(<student_id>, <markingPeriodId>)`.
- Then, same session: `SELECT SET_CLASS_RANK_MP(<markingPeriodId>)`.
- Result: the rows of `student_gpa_calculated` for that marking period, one column each, with these headers:
  `Student ID` (student_id), `GPA` (gpa), `Weighted GPA` (weighted_gpa), `Unweighted GPA` (unweighted_gpa),
  `Cumulative Unweighted Factor` (cum_unweighted_factor), `Grade Level` (grade_level_short),
  `Class Rank` (class_rank). Values as that table stores them.
- Assume no call stops with an error. If you see data that would make one stop, say so in the notes.

**`opensis-missing-attendance-day`** (classes with no attendance taken on one date)
- `CALL ATTENDANCE_CALC_BY_DATE('<schoolDate>', <syear>, <schoolId>)`.
- Result: the rows of `missing_attendance` afterwards that have that school_date, syear and school_id, with
  these headers: `School ID` (school_id), `School Year` (syear), `School Date` (school_date),
  `Course Period ID` (course_period_id), `Period ID` (period_id), `Teacher ID` (teacher_id),
  `Secondary Teacher ID` (secondary_teacher_id).

**`opensis-missing-attendance-nightly`** (the missing-attendance list after the nightly job)
- `CALL CALC_MISSING_ATTENDANCE()` once, on the database as it stands.
- Result: every row of `missing_attendance` afterwards: rows that were there before and survived, and rows the
  job added. Same seven headers as above. If the table ends up holding the same row twice, the result has it
  twice.
- The query reads the tables as they are before the job runs, including `missing_attendance` and
  `program_config`.

Reproduce each result exactly: the same rows, the same values. Reproduce odd behaviour too, even where it
looks like a mistake; list anything like that in your notes. Where the legacy's result is not decided by its
own code (for example the database is left to pick one of several rows), choose something stable and say so.
Row order is yours to choose; make it stable.

## Facts about the database

- MariaDB 11.8. `target_schema.sql` has the tables and views involved, as the application defines them.
  `marking_periods` and `enroll_grade` are views; test rows go into the tables under them.
- The application runs with `sql_mode = 'NO_ENGINE_SUBSTITUTION'`. The routines were created under that mode
  and your query and your test rows run under it too.
- "Today" is the database's `CURDATE()`. In tests it is 2026-12-01, a Tuesday.
- No triggers are installed. The routines run only as described above.

## What to produce

Write these files, and nothing else, under the output folder you were given:

```
opensis-gpa-rank/query.sql        opensis-missing-attendance-day/query.sql        opensis-missing-attendance-nightly/query.sql
opensis-gpa-rank/spec.json        opensis-missing-attendance-day/spec.json        opensis-missing-attendance-nightly/spec.json
opensis-gpa-rank/tests.json       opensis-missing-attendance-day/tests.json       opensis-missing-attendance-nightly/tests.json
NOTES.md
```

`FORMAT.md` defines the three files. `spec.schema.json` is the exact schema for `spec.json`.
`example/` is a finished dashboard for a different system, to show the shape only.

`NOTES.md`: every rule and quirk you found in the legacy code for each dashboard, one line each; anything the
legacy does that one read-only query cannot do; and anything you were unsure about.

## Rules

- Work only from the files in the folder you were given. Do not read anything outside it.
- Do not run any program, query or database, and do not search the web. This is a reading task.
- The query must not call any stored procedure or function. None exist where it runs.
- Use owner `school-office` and version `1.0` in all three specs.
