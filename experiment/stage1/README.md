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

## Two ideas taken from Rill, added on top

After trying Rill on real data ([../rill-trial](../rill-trial/README.md)), two things it does well were added
here, keeping the tests and contracts as they are. Shown on the same public SBA loan data (949,395 loans).

![The SBA by-state dashboard in Deephaven, built from its spec](viewer/sba_by_state.jpg)

### 1. A measure is written once

`measures.json` holds each measure once: name, column header, type, meaning, SQL. A dashboard uses one by
writing `{{name}}` in its `query.sql`; plain text substitution puts the SQL in before the query runs. A measure
can be built from other measures (`charge_off_rate` is `{{charged_off_loans}}` over `{{disbursed_loans}}`).

Two dashboards use the same seven measures: `sba-by-year` and `sba-by-state`. Each query is 14 lines.

The static checks now also refuse:

- a `{{name}}` that is not in `measures.json`, or not listed in the spec;
- a column that carries a shared measure's header but is produced by the dashboard's own formula;
- a shared measure shown under a different header or type.

`python3 dash.py impact <edited measures file>` says what a change to a measure would do before it is made.
Example, rounding the charge-off rate to one decimal (one line changed in one file):

| Dashboard | Result |
|---|---|
| loan-aging, portfolio-at-risk | not affected |
| sba-by-state | 277 cells change, all in "Charge-off Rate %"; 1,955 identical; 13 of 13 tests still pass |
| sba-by-year | 36 cells change, all in "Charge-off Rate %"; 252 identical; 12 of 12 tests still pass |

### 2. The screen builds itself from the spec

`viewer/adapter.py` (141 lines, shared by every dashboard) now builds the whole screen from `spec.json`:
the input form from `parameters`, column names and number formats from `layout`, a chart from
`delivery.chart` with a selector for which column to plot, a filter row on the table, the column meanings
underneath, and the warning banner from `data_contracts`. There is no viewer code per dashboard: the two SBA
screens appeared when their folders were added.

It is still far short of Rill's viewer: no drill-down, no pivot, no time comparison.

### Checks on the SBA dashboards

| Check | Result |
|---|---|
| Tests (made-up rows, expected output) | 12 of 12 and 13 of 13 |
| Every value against a plain Python recomputation from the raw files | 525 of 525 |
| Yearly loan counts and dollars against SBA's published table, 2010 to 2025 | 32 of 32 to the cent |
| Shown in Deephaven equals the direct query | 12 of 12 cases (2,520 cells) |
| The seven mistakes planted in the Rill trial, planted here | 7 of 7 caught by the tests or the query failing, before anything is shown (Rill reported 1 of 7) |
| Extra: a dashboard writes its own formula for a shared measure | caught by the static check |

Limits of this comparison:

- The same person wrote the tests and chose the mistakes, in both trials. The tests were written after the
  mistakes were known, so 7 of 7 shows the mechanism works, not that the tests would catch a mistake nobody
  thought of.
- Two of the seven had to be restated, because here the status table is data and the loading is a script:
  "cancelled counted as disbursed" was planted in the measure, and "one file not read" as a filter in the query.
  A wrong row in the status table itself, or a failed load, would not be caught by these tests.
- Shared measures are text substitution with a naming convention (the query must use the aliases `l` and `s`).
  It is not a semantic layer; it does not work out joins or grain.
- One data set, two dashboards.

```bash
../rill-trial/download_data.sh && ../setup/load_sba.sh   # public data into the test database
python3 dash.py check dashboards/sba-by-year/v1.0
python3 sba_check.py numbers
python3 sba_check.py mistakes
python3 dash.py impact examples/measures_rate_rounded.json
viewer/start_viewer.sh && python3 viewer/verify.py
```
