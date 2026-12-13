# JSON-first test

> Superseded by [../stage1](../stage1/README.md), which keeps the logic in SQL. Kept for comparison.

Same report as the rest of this folder (Apache Fineract, "Aging Summary (Arrears in Months)"), built the other
way round: a JSON spec is the source, and the SQL and the English are produced from it by plain code.

Two questions:
1. Can a small change stay small, in the spec and in the code?
2. With no old dashboard to compare against, what checks a change?

## What is here

| File | What it is |
|---|---|
| `spec/aging_summary.v1.0.json` | The report as a JSON spec. 77 lines of rules plus 4 worked examples. |
| `spec.schema.json` | What a spec may contain. Anything else is refused. |
| `compile.py` | Spec in, `report.sql` + `description.md` (+ `data_quality.sql`) out. 182 lines of Python, no AI. |
| `check.py` | Runs the worked examples, compares two versions cell by cell, counts changed lines. |
| `build/v1.0` … `v1.3` | The generated files for each version. |

## Results

**Version 1.0 against the original report**

| Check | Result |
|---|---|
| Data set 1, 4 cases | 4 of 4 identical text |
| Data set 2 (unseen), 12 cases | 12 of 12 identical |
| Worked examples in the spec | 4 of 4 pass |
| Build twice | identical file both times |

**Three later changes**, each made by editing the spec only:

| Change | Spec lines (removed / added) | SQL lines | English lines | Cells shared with previous version | New worked example |
|---|---|---|---|---|---|
| 1.1 split "90 - 180" into "90 - 120" and "120 - 180" | 1 / 2 | 6 / 8 | 3 / 4 | 1,674 of 1,674 identical | 120 and 121 days |
| 1.2 add a "Total Overdue" column | 1 / 2 | 3 / 6 | 1 / 2 | 2,232 of 2,232 identical | 100 + 10 and 300 + 30 |
| 1.3 show unconfigured currencies and flag them | 1 / 1 | 2 / 2 | 1 / 1 | 2,480 of 2,480 identical | GBP loan shown and flagged |

Line counts leave out the version number and the worked examples. Cells are counted over the same 16 cases.

Other checks:
- 1.1: the two new buckets add up to the old "90 - 180" row in 31 of 31 rows.
- 1.2: Total Overdue equals Principal Overdue plus Interest Overdue in 376 of 376 rows.
- 1.3: the data-quality query lists GBP (1 loan) on data set 1, and CHF (7) and GBP (11) on data set 2.
  Versions 1.0 to 1.2 leave those loans out with no warning, as the original does.
- The schema refuses a spec with no rule for unknown values, and one with an expression typed into a column name.

## What did not go cleanly

- **An old worked example broke.** After the bucket split, an example from 1.0 that expected 7 rows failed
  (there are now 8). It had to be corrected by hand. The examples need upkeep like the rules do.
- **The SQL change is bigger than the spec change.** One bucket added to the spec renumbers the buckets after it,
  so 6 to 8 SQL lines move for a 1-to-2-line spec change. Still small enough to read.
- **The comparison with the previous version does not cover what the change touches.** It proves the untouched
  cells. The new buckets, the new column and the new section are checked only by the worked examples and the
  two sums above.

## Limits

- One report, and the spec format was designed around it. `compile.py` handles one kind of dashboard
  (rows grouped by one field and put into buckets). A ratio report such as Portfolio at Risk would need new
  compiler code, which is an engineering change, not a spec change.
- Some rules live in the compiler, not the spec: how the office hierarchy is applied, treating a blank amount
  as 0 when two fields are added, the "(NOT CONFIGURED)" label.
- The spec was written by hand with the 12 traps from the earlier rounds already known. Having AI extract the
  spec from the old SQL, and doing that several times to see if the result is the same, is not tested.
- The worked examples were written for this test. In practice the business owner would supply them.
- Screens, charts and the viewing layer are not covered. Data sets are small and synthetic.
- An AI assistant was used to write the spec, `compile.py` and `check.py`. Nothing uses AI when they run.

## Run it

Needs the test database (`../setup/start_db.sh`) and the `jsonschema` Python package. Run from this folder.

```bash
python3 -m venv .venv && source .venv/bin/activate && python3 -m pip install jsonschema
python3 compile.py spec/aging_summary.v1.0.json
python3 ../setup/compare.py build/v1.0/report.sql
python3 ../setup/compare2.py build/v1.0/report.sql
python3 check.py accept spec/aging_summary.v1.1.json
python3 check.py regress build/v1.0 build/v1.1
python3 check.py churn 1.0 1.1
python3 check.py quality build/v1.3
```
