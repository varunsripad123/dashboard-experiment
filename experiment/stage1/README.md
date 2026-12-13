# Stage 1: split spec

Same report as the rest of this folder (Apache Fineract, "Aging Summary (Arrears in Months)"), as three files
per dashboard:

| File | Holds | Written by |
|---|---|---|
| `query.sql` | The business logic, as plain SQL with named steps | A person, reviewed as SQL |
| `spec.json` | Title, owner, inputs, tables read, column layout, data contracts, viewer. No logic. | A person |
| `tests.json` | Small made-up loan sets with the expected numbers | The owner |

Nothing generates SQL. `dash.py` only checks: it never writes a query.

Two dashboards so far: `dashboards/loan-aging` (sections below) and `dashboards/portfolio-at-risk`
([second dashboard](#second-dashboard-portfolio-at-risk)).

Each version is a folder (`v1.0`, `v1.1`, …) so they can be run side by side. In a real repository a version
would be a commit, not a folder. Each dashboard also has `cases.json`, the saved input sets used to compare it
with the original report and with its previous version, and `CURRENT`, the version the viewer shows.

## What `dash.py check` does

1. `spec.json` must match `spec.schema.json`.
2. `query.sql` is parsed (sqlglot) and must be one read-only SELECT.
3. The inputs, the tables read and the output columns in the query must equal what the spec declares.
4. Every test in `tests.json` is loaded into an empty database and the query's result is compared with the expected numbers.

## Results

**Version 1.0 against the original report**

| Check | Result |
|---|---|
| Data set 1, 4 cases | 4 of 4 identical text |
| Data set 2 (unseen), 12 cases | 12 of 12 identical |
| Tests | 5 of 5 pass |

**The same three changes as the JSON-first test**, made by editing the files by hand:

| Change | `query.sql` lines (removed / added) | `spec.json` lines | Cells shared with previous version | Tests |
|---|---|---|---|---|
| 1.1 split "90 - 180" into "90 - 120" and "120 - 180" | 1 / 2 | 0 / 0 | 1,674 of 1,674 identical | 6 of 6 |
| 1.2 add a "Total Overdue" column | 2 / 4 | 1 / 2 | 2,232 of 2,232 identical | 7 of 7 |
| 1.3 show unconfigured currencies and flag them | 3 / 3 | 1 / 1 | 2,480 of 2,480 identical | 7 of 7 |

Line counts leave out the version number. Each change also added or edited one test (5 to 12 lines).

**Six deliberate mistakes**, each made on a copy:

| Mistake | Caught by |
|---|---|
| Column added to the query but not to the spec | check 3 (columns differ) |
| Second statement that deletes rows | check 2 (not one SELECT) |
| Query reads a table the spec does not list | check 3 (sources differ) |
| Gap typed into the buckets (121 changed to 131) | test for 120 / 121 days |
| Overlap typed into the buckets (91 changed to 85) | test "every active loan lands in exactly one bucket" |
| Spec says flag unknown currencies, query still drops them | test for the unconfigured currency |

## Second dashboard: Portfolio at Risk

A different kind of report: one row per currency, eight totals and a percentage, eight inputs
(five optional filters and a choice of four ways to calculate the percentage).

| Check | Result |
|---|---|
| Version 1.0 against the original, 98 saved cases over both data sets | 98 of 98 identical text |
| Tests | 9 of 9 pass |
| Shown in Deephaven against the direct query (version 1.1, data set 1) | 48 of 48 cases |

**A change to existing logic.** The original's fourth calculation divides by penalties *overdue* where the
other three divide by the amount *outstanding*. Version 1.0 copies that, with a test that states it. Version 1.1 corrects it:

| | |
|---|---|
| `query.sql` | 2 lines removed, 1 added |
| `spec.json` | no change |
| `tests.json` | 2 lines changed (the expected percentage goes from 14.77 to 12.19) |
| Cells shared with version 1.0, 98 cases | 3,160: 3,092 identical, 68 changed |
| The 68 changed cells | all in "Portfolio at Risk %", all with calculation type 4 |
| The old test run against the corrected query | fails (expected 14.77, got 12.19) |

So the comparison with the previous version shows exactly where a logic change lands, and the old test has to be
changed on purpose for the change to pass.

**What the second dashboard needed that the first did not.** The three-file shape and the spec format held.
The shared tooling did not, and was changed:

- `dash.py` assumed three inputs and the first report's test layout. It now takes any inputs, reads the saved
  cases from `cases.json`, and accepts tests written as rows per table.
- The spec format gained two things: an `allowed` list on an input (here the calculation type, 1 to 4), and
  `show_silently` as a fourth way to treat a value outside the data contract.
- The viewer adapter gained a drop-down for an input with an `allowed` list. It refuses any other value,
  where the old report prints "invalid PAR Type".
- The query leaves out four tables the original joins but never uses.

The first dashboard still passes everything after these changes (16 of 16 cases, all tests).

## Compared with the JSON-first test

| | JSON-first (`../json-first`) | Stage 1 |
|---|---|---|
| Where the logic lives | JSON, turned into SQL by `compile.py` | `query.sql` |
| SQL lines changed for the bucket split | 6 / 8 | 1 / 2 |
| New kind of report (for example a ratio) | new compiler code | new SQL |
| English description of the rules | generated from the spec | not generated; see below |
| A mistake in the logic | most are refused by the schema | caught only if a test covers it |

## What did not go cleanly

- **No generated English for the rules.** The logic is SQL, so plain code cannot turn it into a description.
  `dash.py describe` prints the columns, inputs, data rules and the test names from the spec and tests.
  The bucket boundaries are readable only in the SQL and in the test names.
- **The tests are the only guard on the logic.** The bucket gap was caught because a test loan sits at 121 days.
  A gap where no test loan sits would pass.
- **The data contract is declared in the spec but carried out in the SQL.** Nothing but a test links the two.
- **The data-quality check counts every loan in the table,** not only the ones the user may see
  (GBP 1 on data set 1; CHF 9 and GBP 15 on data set 2). Limiting it to the user's offices would need the query's logic.

## Limits

- Two reports, both from the same system and both tables of totals. Each `query.sql` was written fresh as named
  steps and checked against the original; it is not the legacy SQL.
- The first dashboard's tests still use their own shorthand; they have not been moved to the general layout.
- The tests were written for this experiment. In practice the owner supplies them.
- The viewer is a first pass in Deephaven: see [viewer/README.md](viewer/README.md).
- Small synthetic data sets.
- An AI assistant was used to write `query.sql`, the spec, the tests and `dash.py`. Nothing uses AI when they run.

## Run it

Needs Docker. From the `experiment` folder, set up the databases once:

```bash
./setup/start_db.sh
docker exec -i fineract-exp mariadb -uroot -pexp < setup/data2.sql
./setup/add_par.sh
```

Then from this folder:

```bash
python3 -m venv .venv && source .venv/bin/activate && python3 -m pip install -r ../requirements.txt
python3 dash.py check dashboards/loan-aging/v1.0
python3 dash.py parity dashboards/loan-aging/v1.0
python3 dash.py churn dashboards/loan-aging/v1.0 dashboards/loan-aging/v1.1
python3 dash.py regress dashboards/loan-aging/v1.0 dashboards/loan-aging/v1.1
python3 dash.py quality dashboards/loan-aging/v1.3
python3 dash.py describe dashboards/loan-aging/v1.3
python3 dash.py check dashboards/portfolio-at-risk/v1.0
python3 dash.py parity dashboards/portfolio-at-risk/v1.0
python3 dash.py regress dashboards/portfolio-at-risk/v1.0 dashboards/portfolio-at-risk/v1.1
```

To see them in Deephaven: [viewer/README.md](viewer/README.md).
