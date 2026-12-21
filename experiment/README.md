# Can English be the source for a report?

A small test on public code and made-up data.

**Question:** if a banking report is described in English and code is generated from the description, does the same result come out every time, and does it match the original?

**Report used:** "Aging Summary (Arrears in Months)" from [Apache Fineract](https://github.com/apache/fineract), an open-source core banking platform. Fineract stores the report as SQL, so there is an exact original to compare against.

## Result

| Description | Form | Generated queries matching the original |
|---|---|---|
| [v1](description-v1.md) | 15 lines, plain English | 0 of 3 |
| [v2](description-v2.md) | 31 lines, plain English plus edge-case rules | 3 of 3 |
| [v3](description-v3.md) | same rules under fixed headings | 3 of 3 |

- Each query was generated in a separate session that saw only the description and the table definitions.
- v2 and v3 queries were also checked on a second set of 300 random loans built afterwards: 12 of 12 cases matched for each.
- The generated code was different every time, including when the output was identical.
- The edge-case rules in v2 were found by reading the original SQL and seeing which rows differed.

Limits: one report, three runs per round, one AI model. An AI assistant was used for the setup and the generations.

Details and the list of traps are in [TEST-CASE.md](TEST-CASE.md).

## Run it

Needs Docker and Python 3.

```bash
./setup/start_db.sh
docker exec -i fineract-exp mariadb -uroot -pexp < setup/data2.sql
python3 setup/compare.py generated/v1/run-1.sql     # first data set, 21 loans
python3 setup/compare2.py generated/v2/run-1.sql    # second data set, 300 loans
```

## Contents

- `original/` Fineract's report SQL, unmodified (Apache License 2.0).
- `setup/` table definitions, synthetic loans, run and compare scripts.
- `expected/` output of the original on the first data set.
- `generated/` the nine generated queries.
- `json-first/` follow-up test: a JSON spec as the source, SQL and English generated from it by plain code. See [json-first/README.md](json-first/README.md).
- `stage1/` the current shape: `query.sql` + `spec.json` + `tests.json` per dashboard, with checks and a Deephaven viewer. Two dashboards. See [stage1/README.md](stage1/README.md).
- `extraction/` test of the step before stage 1: AI pulls the three files out of a non-SQL program from GitHub, three separate times, and the results are compared with each other and with the original program. See [extraction/README.md](extraction/README.md).
- `measures-audit/` do existing reports agree on the same number? Fineract's 51 built-in reports run unmodified on one made-up loan book, the figures put side by side, then each number written once with tests. See [measures-audit/README.md](measures-audit/README.md).
- `procedures/` the same extraction test on long stored procedures: a real school system's GPA, class rank and missing-attendance procedures (cursors, loops, session variables), extracted three times from the procedure text and compared with what the procedures themselves leave behind. See [procedures/README.md](procedures/README.md).
- `picker/` plain-English requests answered by picking from a fixed catalog instead of writing a query: a model picks the dataset, measures, fields and period from lists, code builds the query. 222 requests on public SBA loan data, each asked five times, scored on whether the picks repeat and whether the rows are right. See [picker/README.md](picker/README.md).
- `board/` a decision board on the same loan data: rules in a file, code checks each rule and shows only the rows that crossed a line, each with what to do and how its number was made. No model at run time. Written so each piece can be rebuilt inside a bank. See [board/README.md](board/README.md).
- `relational/` the same approach on numbers that live on different tables: Fineract's lending tables with 10,150 made-up loans, a model of which table each number sits on and how tables link, and a query builder that adds each table up before putting results side by side. Checked against hand-written queries, with the decision board run on top. See [relational/README.md](relational/README.md).
- `rill-trial/` trial of Rill (dashboards as SQL and YAML files) on real public data: 949,395 SBA loans. Numbers checked against a plain recomputation and SBA's published totals; small changes, unknown values and deliberate mistakes tested. See [rill-trial/README.md](rill-trial/README.md).

All loan data is synthetic, except in `rill-trial/`, which uses public SBA data that is downloaded, not stored here.
