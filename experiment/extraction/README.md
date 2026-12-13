# Extraction test: from a non-SQL program to query.sql + spec.json + tests.json, three times

Stage 1 assumes someone hands you `query.sql`, `spec.json` and `tests.json`. For a legacy dashboard whose
logic is buried in program code, that hand-over is the risky step. This test has AI do it three separate
times from the same source and checks whether the three results agree.

**Result: the three runs agree with each other completely, and all three match the output of the original
program cell for cell on the made-up data. All 154 extracted tests also hold when run against the original
program itself.** One program, two tables; see "Limits".

## The legacy program

[department-of-general-services/priority-vendor-aging-report](https://github.com/department-of-general-services/priority-vendor-aging-report)
(MIT licence), commit `7c88c92`. A city fiscal team's reporting tool. The logic is Python: database mapping
code (SQLAlchemy) builds the queries, then pandas reshapes the result. No SQL text anywhere. None of its code
is copied into this repo.

Two tables it produces were extracted:

| Dashboard | Legacy method | Reads |
|---|---|---|
| `dgs-invoices` | `AgingReport.get_citibuy_data` | invoices, vendors, purchase orders, contracts |
| `dgs-receipt-queue` | `AgingReport.get_receipt_queue` | receipts, approval steps, locations |

## How the test was run

- `brief/TASK.md` and `brief/FORMAT.md` are the whole instruction. Each run also got the legacy source files,
  the table structure (`db/citibuy_schema.sql`), the spec schema, and one finished dashboard from another
  system as a shape example.
- Three runs, started separately, same model, same brief. A run could not see the other runs, could not run
  anything (no database, no program), and got one attempt. Reading only.
- `runs/run-1`, `run-2`, `run-3` are exactly what came back. Nothing in them was edited.
- `db/make_data.py` makes the made-up data: 322 invoices, 184 purchase orders, 97 contracts, 221 receipts,
  383 approval steps, with blanks, unknown status codes, missing vendors and locations, tied approvers, and
  dates placed exactly on the window boundaries. It was written before the runs and the runs never saw it.

## Results

| Check | Result |
|---|---|
| Spec matches the schema; query is one read-only SELECT; inputs, tables, columns match the spec | 6 of 6 |
| Each run's own tests against its own query, first attempt | 154 of 154 (run 1: 31 + 24, run 2: 25 + 22, run 3: 31 + 21) |
| Same output on the made-up data, 10 window settings per dashboard, every pair of runs | 60 of 60 comparisons identical, same row order too (23,545 cells per pair for invoices, 13,116 for receipts) |
| Each run's tests against the other two runs' queries | 308 of 308 |
| Each run's output against the **original program's** output, same data, 10 window settings per dashboard | 60 of 60 identical (23,545 cells per run for invoices, 13,116 for receipts) |
| Each run's tests run against the **original program** instead of the extracted query | 154 of 154 hold |

The three queries are not copies. The same rule (status codes swapped for descriptions) is written three
different ways: a lookup sub-query, a join, and a CASE list. The outputs are still cell for cell the same.

All three runs found the same non-obvious behaviour by reading, and wrote a test for each:

- An invoice appears once per contract row of its purchase order number, because the contract is matched on
  PO number only. In the made-up data 17 invoices appear twice.
- "Open Market" is decided by the contract end date being blank, not by there being no contract.
- An invoice with no status is treated like a paid one.
- The time window starts at midnight and excludes the boundary instant.
- Status codes are swapped for descriptions in every text column, so an invoice whose *number* happens to be
  `4IA` shows as "4IA - Approved for Payment".
- A receipt with tied last approvers appears once per approver; approval dates are ignored.
- Receipts with no location or no approver silently disappear.

### How the original was run

`original/run_original.sh` builds a container that fetches the program at the fixed commit, installs the
library versions it pins, and calls the two methods on the same made-up data with the clock set to the same
day. The program's code is not changed. Three things are done around it, all in `original/run_original.py`:

- Its constructor also signs in to SharePoint, which is not available, so the object is created without the
  constructor and given only its database client.
- It imports an Excel driver library (used by another report) that cannot load on Linux; an empty stand-in
  is registered. Neither method touches it.
- It reads the MariaDB copy of the tables, not the SQL Server it was written for.

`tests_vs_original.py` loads each test's made-up rows into a scratch database, runs the original on it and
checks the test's expectations against what the original returned. In 11 tests the expected result is no
rows; the original crashes on an empty result, and that crash is counted as zero rows.

### Can the comparison actually catch a wrong query?

`mutants.py` plants 20 single mistakes in a copy of run 2's queries, one at a time.

- 19 of 20 change the output on the made-up data. The one that does not (status swap ignoring upper and
  lower case) needs a lower-case status code to reach the output, and the made-up data has none that does.
- Tests: run 1 catches 20 of 20, run 2 and run 3 catch 19 of 20. Same miss.

So agreement between runs is not a blunt instrument here, but the made-up data has at least one hole, found
only because one run wrote a test for it. That test does hold against the original program.

### Where the three runs differ

- **Row key.** Run 1 used `Invoice ID` + `Contract End Date`; runs 2 and 3 used `Invoice ID` alone. None is
  truly unique (see the duplicate rule above), and all three said so in their notes.
- **Data contracts.** Same core list in all three. Run 1 left out "invoice's purchase order must exist";
  run 2 left out "contract agency must be DGS".
- **Number of tests.** 55, 47 and 52.

### What all three flagged as not answerable from the code

- Upper/lower case and trailing-space matching depend on the legacy database's settings, which are not in
  the code. All three guessed the same way.
- The legacy crashes when the result is empty; the queries return an empty table.
- pandas turns a whole-number column into decimals when it contains a blank; SQL does not.

## Fixes made to the checking tool, not to the runs

Two gaps in `stage1/dash.py` showed up on the first pass and were fixed before any result was recorded:
`expect` is optional in `FORMAT.md` but the tool required it, and a row key holding a blank could not be
matched. Before the second fix, 8 of run 1's tests failed for that reason alone.

The spec format was extended before the runs: a `date` column type, and data contracts with a fixed list of
allowed values. The two existing dashboards still pass (16 of 16 and 98 of 98 identical to their originals).

## Limits

- Matching the original here means matching it on this made-up data and these tests. A rule that neither
  exercises is unchecked.
- One program, two tables, about 600 lines of legacy code. Mostly filters and joins, no arithmetic.
- Same model for all three runs. A different model or a weaker brief was not tried.
- The brief named the two methods to extract. Finding which code produces a dashboard was not tested.
- The made-up data and the brief were written with AI assistance.
- The legacy ran on SQL Server; the queries here are MariaDB.

## Run it

```bash
db/load.sh                      # tables and made-up data into the test database container
python3 compare.py checks       # each run's own checks and tests
python3 compare.py agree        # do the three outputs agree
python3 compare.py cross        # each run's tests against the other runs' queries
python3 mutants.py              # deliberate mistakes
original/run_original.sh        # build and run the original program (downloads it from GitHub)
python3 compare.py original original/output    # each run against the original's output
python3 tests_vs_original.py    # each run's tests against the original program (a few minutes)
```

Needs the `fineract-exp` container from `setup/` and the packages in `requirements.txt`.
