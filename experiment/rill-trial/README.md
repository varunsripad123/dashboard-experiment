# Rill trial on public data

[Rill](https://github.com/rilldata/rill) keeps a dashboard as files in Git: SQL for the model, YAML for the
metrics, YAML for the dashboard. This trial builds one on real public data and asks the same questions that
were asked of the stage 1 format: are the numbers right, do small changes stay small, what happens with
values nobody planned for, and what guards the logic.

**Short version.** The numbers are right and changes are small. What Rill does not have is a guard on the
logic: of seven deliberate mistakes, Rill itself reported one. All seven were caught only by recomputing
the numbers outside Rill.

![The dashboard in Rill](dashboard.jpg)

## Data

U.S. Small Business Administration 7(a) loans, loan-level, approved in fiscal years 2010 to 2026, snapshot as
of 2026-09-30. 949,395 loans, $419.1 billion approved. Published by SBA as U.S. Government Works at
<https://data.sba.gov/dataset/7a-504-foia>. The files (445 MB) are not in this repo; `download_data.sh`
fetches them.

Nothing in the data was made up or cleaned by hand.

## The project

| File | Lines | What it holds |
|---|---|---|
| `project/models/sba_loans.yaml` | 51 | SQL: one row per loan, status code to label, "disbursed" and "charged off" flags. Five data tests. |
| `project/metrics/sba_loans_metrics.yaml` | 81 | 8 dimensions, 8 measures (loans, amounts, charge-off rate by count and by amount), and the dashboard's defaults. |
| `project/rill.yaml`, `project/connectors/duckdb.yaml` | 7 | Project settings. |

Rill v0.93.5, run from its container image (`rill.sh`), local developer mode, DuckDB inside.

## Results

### 1. Are the numbers right?

| Check | Result |
|---|---|
| Every measure recomputed from the raw files with plain Python (no SQL engine), for 6 groupings, compared with what Rill's metrics layer serves | 920 of 920 values equal |
| Loans approved and dollars approved per fiscal year against SBA's own published yearly table, 2010 to 2025 | 32 of 32 figures equal to the cent |
| Dollars guaranteed per fiscal year against the same table | 5 of 16 years equal; the other 11 differ by under 0.02%, except 2025 at 0.17% |

The published table is as of 2025-09-30 and the loan file is a year newer, which is a likely reason for the
small guarantee differences; that was not confirmed. `reference/sba_published_yearly_7a.csv` is the published
table.

### 2. Do small changes stay small?

| Change | Lines changed | Existing 920 values |
|---|---|---|
| Add a measure (average loan size) | metrics +5 | none moved |
| Add a dimension (loan size, 4 bands) | model +4, metrics +3 | none moved |
| Split the top band in two | model -1 +2 | none moved |

The new band counts equal a plain recount of the raw files (5 of 5 bands, summing to 949,395).

### 3. Values nobody planned for

**Already in the real data:** 21 loans have status "charged off" with no charge-off date and no amount.
The data test written for this (`charged_off_loan_has_a_date`) failed on the first build.

**Added on purpose:** three rows with status `CLOSED`, `chgoff` (lower case) and blank.

What Rill did in both cases:

- The build log and `rill validate` say which test failed. They do not say how many rows or which ones.
- The dashboard is still served, with every number, and nothing on the dashboard page says a test failed.
  The only sign in the app is the model file name shown in red in the editor's file list.
- The three odd rows show up as "UNKNOWN: CLOSED" and so on only because the model's SQL was written to
  label them. Rill has no notion of allowed values for a field; without that line they would appear as raw
  codes with no flag.

This was checked in local developer mode only. A deployed Rill Cloud project may behave differently.

### 4. What guards the logic?

Seven deliberate mistakes, one at a time (`trial.py mistakes`):

| Mistake | Rill reported | Values wrong (of 920), found by recomputing outside Rill |
|---|---|---|
| Measure uses a column that does not exist | yes, clear error | dashboard does not answer |
| Charge-off rate divided by all loans, not disbursed loans | nothing | 102 |
| Status code typed wrong in the mapping (`PIF` for `P I F`) | nothing | 8 |
| Cancelled loans counted as disbursed | nothing | 309 |
| State dimension reads the lender's state, not the project's | nothing | 463 |
| Only one of the two data files is read | nothing | 797 |
| Amount approved sums the guaranteed amount | nothing | 115 |

Rill catches what does not compile. It has no way to say "given these rows, the dashboard must show this".
Its tests are checks on the loaded data (each row must satisfy a condition), they live on the model only,
and there is nothing equivalent for measures.

## Side by side with stage 1

| | Stage 1 (this repo) | Rill |
|---|---|---|
| Logic as reviewable SQL in Git | yes | yes |
| Layout and labels as a file | `spec.json` | metrics and dashboard YAML |
| Small change, small diff | yes | yes |
| Static check that query, inputs and columns agree with the description | yes (sqlglot) | yes (build fails on a bad reference) |
| Tests as made-up rows with expected output | yes (`tests.json`) | no |
| Checks on the loaded data | allowed-values contracts | per-row assertions on models; broader than ours |
| Declared allowed values and what to do with others | yes, four policies | no; has to be written into the SQL |
| Warning on the dashboard when data breaks a rule | yes (Deephaven panel) | not seen |
| Comparison with previous version, cell by cell | yes (`regress`) | no; done here from outside |
| A viewer people would actually use | basic table and form | far better: drill-down, time series, pivot, export |
| Metrics defined once, reused across dashboards | no | yes (this is a level 2 feature) |

## Limits

- One dataset, one dashboard, one day of use. Not an evaluation of Rill as a product.
- Local developer mode from a container. Rill Cloud, access rules, alerts, scheduled reports, canvas
  dashboards and incremental loading were not tried.
- The five data tests and the seven mistakes were chosen for this trial.
- The outside check (`check.py`) recomputes with the same definitions written here; it shows Rill computes
  what the files say, and the published table shows two measures agree with SBA. The charge-off rate has no
  published figure to compare with.
- In this container setup Rill did not pick up file edits while running, so each change needed a restart.
  That is likely the setup, not Rill.
- One query through Rill's command line (`!=` in a filter) failed with no message; `NOT IN` worked.
- The project and checks were written with AI assistance.

## Run it

```bash
./download_data.sh           # 445 MB from data.sba.gov
./rill.sh validate           # build and run the data tests (one fails on the real data, as described)
./rill.sh start              # dashboard at http://localhost:9009
python3 check.py recompute   # 920 values against a plain recomputation
python3 check.py published   # against SBA's published yearly table
python3 trial.py changes     # and: unknown, mistakes
```
