# Stored-procedure test: long procedural SQL to query.sql + spec.json + tests.json, three times

The earlier extraction test used a Python program. The reports in `measures-audit/` are single queries. Neither
is the hard case: logic that lives in long stored procedures with variables, loops, cursors, temporary tables
and results that depend on what ran before. This test takes a real application that works that way and has AI
extract three of its results, three separate times, from the procedure text alone.

**Result: all three runs reproduce the procedures' output exactly for two of the three results (GPA with class
rank, and missing attendance for a date), on every input set tried. For the third (the nightly job) all three
miss the same single row out of 192, in the one place where the procedure leaves the outcome to the database,
which all three had flagged in their notes. 244 of the 246 tests the runs wrote hold when replayed against the
procedures themselves.** One application, three results, made-up data; see "Limits".

## The legacy application

[OS4ED/openSIS-Classic](https://github.com/OS4ED/openSIS-Classic), a school information system (GNU GPL),
commit `fc2aac6`. Its file `install/OpensisProcsMysqlInc.sql` is 823 lines of MySQL procedures and functions.
They do not return tables: they change tables, and the application's screens read those tables afterwards.

None of its code is kept in this repo. `get_source.py` downloads it into `tmp/`. The procedures and the table
definitions are loaded unchanged; the only thing left out is the tail of the procedures file that changes
server-wide settings and schedules the nightly jobs.

| Dashboard | Legacy routines | What is in them |
|---|---|---|
| `opensis-gpa-rank` | `CALC_GPA_MP` (76 lines), `SET_CLASS_RANK_MP` (51) | called once per student; results held in session variables; insert-or-update branches; a cursor loop writing ranks |
| `opensis-missing-attendance-day` | `ATTENDANCE_CALC_BY_DATE`, `isDateInMarkingPeriodWorkingDates` (67) | one 1,900-character statement with eight joins and a GROUP BY that leaves columns undecided; a function of five nested IF NOT EXISTS checks |
| `opensis-missing-attendance-nightly` | `CALC_MISSING_ATTENDANCE` (96), same function | a loop over schools with a loop over rows inside it, reading one row at a time by position; a helper table created and dropped; deletes, then inserts, then a settings update; text read into a number variable |

`CALC_CUM_GPA_MP` (133 lines) was left out: it reads a table that the application's PHP code creates, which is
not in the database files.

## What the procedures do before any AI is involved

Running the originals on the made-up data showed behaviour worth knowing about on its own:

- **A student can be given another student's GPA.** `CALC_GPA_MP` puts its result in session variables. When
  a student has no countable grade (for example they left the school), the variables still hold the previous
  call's values, and those are written to this student. Book A, current quarter: student 5 left in October and
  shows student 4's GPA.
- **Recalculating a past year gives almost everyone a copied GPA.** The function only counts grades whose
  enrolment is open today. Last year's enrolments are closed, so for last year's marking periods 90 students
  end up with 5 distinct GPA values between them, in both books.
- **Three routines decide "missing attendance" three different ways.** The by-date one matches on teacher and
  ignores the class; the nightly one matches on class and ignores the teacher; they also disagree on days with
  0 minutes, on classes with their own dates, and on whether today counts.
- **The nightly job's result depends on the order the database hands back the schools.** The loop has no
  ORDER BY. Here the database reads the schools through an index on school year, so the closed school comes
  first, not the one with the lowest id.

## How the test was run

- `brief/TASK.md` and `brief/FORMAT.md` are the whole instruction. Since a procedure has no output of its own,
  the task states how each one is run and which table rows count as its result. Each run also got the
  procedures file as downloaded, the definitions of the 24 tables and views involved, the spec schema, and one
  finished dashboard from another system as a shape example.
- Three runs, started separately, same model (Claude Fable 5.2, no extra tooling), same brief. A run could not
  see the other runs or the made-up data, could not run a database or a query, and got one attempt. Run 1
  reported listing the folder's files with one shell command before it read the rule against running anything.
- The queries may not call the legacy's functions; the logic has to be written out in the query.
- `db/make_data.py` makes two books of made-up school data (160 students, 37 classes, about 19,000 attendance
  marks each), written before the runs. It includes students who left, re-joined, were promoted mid-year or
  have duplicate enrolments, classes with two periods, block days, changed teachers, a day inside a term break,
  registers marked but not submitted, and a missing-attendance list left by an earlier nightly run. Book A has
  a third, closed school; in book B the second school has no "last checked" setting.
- `original.py` runs the legacy routines exactly as the task describes and saves what they leave behind. Two
  full passes gave identical files.

## Results

| Check | Result |
|---|---|
| Spec matches the schema; query is one read-only SELECT; inputs, tables, columns match the spec | 9 of 9 |
| Each run's own tests against its own query, first attempt | 245 of 246 |
| GPA and class rank against the procedures, 7 marking periods x 2 books | 14 of 14 identical in each run (820 rows each) |
| Missing attendance for a date against the procedure, 18 date/year/school sets x 2 books | 36 of 36 identical in each run (133 rows each) |
| Nightly job against the procedure, 2 books | 1 of 2 identical in each run; 191 of 192 rows |
| Same output from every pair of runs, all input sets | 156 of 156 comparisons |
| Each run's tests replayed against the legacy procedures | 244 of 246 hold |
| 18 deliberate mistakes planted in run 2's queries | 17 change the output on the made-up books; run 2's own tests catch 13 |

The queries are 94 to 195 lines each. None of the runs' files were edited.

### The one row all three runs got wrong

Book A, nightly job: a row for the second school that the procedure adds and keeps, and all three queries
remove. The queries assume the schools are visited in id order, so the closed school's pass comes last and
clears the row. The database visits the closed school first (see above), so nothing clears it. Each run's notes
list "the order of the schools: id order assumed" as a choice the legacy code does not decide. In book B, with
no closed school, all three match.

### The two tests that did not hold

- Run 1, nightly: the run believed a `2026-11-28` setting read into a number makes the job add nothing, and
  wrote a test saying so. Its query copied the legacy's comparison instead of the belief, so the query is right
  and the test fails against both the query and the procedure. The run named this as its main doubt.
- Run 3, GPA: a test with a marking period stored as `013` next to `13`. The legacy function stops with an
  error on that data; the test expected a row.

### The tests are weaker than the queries

`mutants.py` plants 18 single mistakes in run 2's queries (a `<=` made `<`, a LEFT JOIN made a JOIN, an AND
made an OR, and so on). Comparing with the procedures' output catches 17. Run 2's own tests catch 13. All five
they miss are a `<=` or `>=` turned into `<` or `>`: a boundary moved by one, which only data sitting exactly
on the boundary shows. So the comparison with the legacy is doing work the tests alone would not, and after the
legacy is switched off the tests are all that is left.

### What the runs found by reading

All three found the copied-GPA behaviour, the closed-enrolment rule, the teacher-not-class match, the 0 = 0
removal, the row-added-then-removed-by-the-next-school chain, and the text-read-as-a-number comparison, and
wrote at least one test for each. On tied class ranks the legacy text reads as "1, 1, 2"; all three said the database
would in fact give "1, 1, 3", and it does. Each run also listed data that makes the legacy stop with an error,
and what a read-only query cannot do: it does not update the tables, does not move the "last checked" setting
forward, and so returns the same answer if run twice where the job would not.

### What a SQL parser makes of the same file

`parse_check.py` runs sqlglot (the parser the stage 1 checks use) over the 14 routines. It fails on 8 of
them and reads only the header of one more. Cut into single statements by hand, 54 of 160 are data statements it can read and 101 are control
flow with nothing to read. Where it does read a `SELECT ... INTO variable`, it reports the variables as tables.
A parser alone does not get the logic out of this file.

## Limits

- Matching the procedures means matching them on this made-up data and these input sets. A rule neither
  exercises is unchecked. The data and the brief were written with AI assistance, by the same hand that
  designed the comparison.
- One application. Three results, picked because the database files alone define them. The longest routine in
  the file was left out for needing application code.
- 823 lines is long for an open-source application and short next to a bank's procedures of several thousand
  lines. Nothing here says how this holds up at that size.
- No dynamic SQL (`PREPARE` / `EXECUTE`) anywhere in this file, and no logic in the screens was extracted:
  when the application calls these routines is PHP code and was given to the runs as a written rule.
- The task told the runs exactly which routines to read and how they are called. Working that out from the
  application is a separate job and was not tested.
- A query is not a procedure. Each result is "what the table would hold", not the table. Where the legacy's
  outcome depends on call order or on the database's choice of row, a query can only fix one order, and here
  that cost one row.
- Same model for all three runs.
- The planted mistakes are mechanical swaps in one run's queries, 6 per dashboard. They are not the mistakes
  a person changing the logic later would make.
- MySQL procedures run on MariaDB 11.8, under the sql_mode the application sets.
- `runs/` holds the extracted queries. They are close translations of GPL code, so they are not committed here
  along with `tmp/` and `results/`; the numbers above come from them.

## Run it

```bash
python3 get_source.py           # downloads openSIS's database files into tmp/
db/load.sh                      # two made-up books into the test database container
python3 original.py             # runs the legacy procedures, saves what they leave behind
python3 parse_check.py          # what a SQL parser reads of the procedures
python3 compare.py checks       # each run's own checks and tests
python3 compare.py original     # each run against the procedures
python3 compare.py agree        # do the runs agree with each other
python3 compare.py tests        # each run's tests replayed against the procedures
python3 mutants.py              # deliberate mistakes
```

Needs the `fineract-exp` container from `setup/` and the packages in `requirements.txt`.
