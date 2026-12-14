# Stage 1 dashboard format

A dashboard is three files in one folder.

## query.sql

The business logic, as SQL that a person will read and review.

- Exactly one read-only `SELECT` statement. `WITH` steps (CTEs) are encouraged; give them plain names.
- MariaDB 11 dialect. No calls to stored procedures or functions.
- Inputs appear as `${name}` and are replaced as text before the query runs. Quote them yourself where needed.
- "Today" is the database's `CURDATE()` / `NOW()`.
- The result's column headers must be exactly the dashboard's headers, in order. Use backticks for headers with spaces.
- Short comments for anything a reviewer would not expect.

## spec.json

Describes the dashboard. No logic. Must match `spec.schema.json`.

- `dashboard_id`, `title`, `version`, `owner`.
- `query`: `"query.sql"`. `tests`: `"tests.json"`.
- `sources`: every database table the query reads, and no others.
- `parameters`: every `${name}` input the query uses, each with a plain `meaning`. An input with a fixed set of
  values may list them in `allowed`. A dashboard with no inputs has an empty list.
- `layout.columns`: every column of the result, in order: `header`, `type`, `meaning`.
  Types: `text`, `count` (whole number), `amount` (number), `date` (date or date and time).
- `layout.row_key`: the column or columns that identify one row.
- `data_contracts`: at least one. For a field whose values the logic depends on (status codes and the like), name the
  field as `TABLE.COLUMN`, give its `allowed_values`, either `{"table": ..., "column": ...}` (the values listed in
  another table) or `{"values": [...]}` (a fixed list), and say in `on_unknown_value` what the dashboard does with
  any other value: `exclude_silently`, `exclude_and_flag`, `show_silently` or `show_and_flag`. Describe what the
  legacy does today.
- `delivery`: `{"viewer": "deephaven", "defaults": {...}}` with a default (as a string) for every input
  (`{}` when there are none).

## tests.json

Small made-up data sets with the expected result. These are the only guard on the logic, so cover every rule and
every edge case you found, one behaviour per test, with the surprising ones stated plainly in the test's name.

```json
{
  "base": { "TABLE": [ {row}, ... ] },
  "row_defaults": { "TABLE": {column: value, ...} },
  "tests": [
    {
      "case": "one plain sentence saying what behaviour this proves",
      "given": { "TABLE": [ {row}, ... ] },
      "params": { "inputName": "value" },
      "expect_rows": 2,
      "expect": [ { ... } ]
    }
  ]
}
```

- Each test starts from an empty copy of the tables. `base` rows are loaded for every test, then the test's `given`.
  A table named in `given` replaces the same table from `base`.
- `row_defaults` fills in columns a row leaves out. Columns left out everywhere are NULL.
- A row is `{column: value}` using the real table and column names.
- Values: a number, a string, `null`, or a date and time relative to the test's "today":
  `{"days_ago": 30}` is midnight 30 days before today; `{"days_ago": 30, "time": "09:30:00"}` adds a time;
  a negative number is in the future. In tests "today" is 2026-12-01 and the clock reads 12:00:00. A plain date
  can also be written as text, `"2026-11-30"`.
- `params` overrides the spec's default inputs for that test. Optional.
- `expect_rows`: the number of rows the result must have. Optional.
- `expect`: rows that must be in the result. The `row_key` columns pick the row (it must match exactly one);
  every other column listed is compared. Numbers are compared as numbers, text exactly, and `null` means NULL.
  Dates are compared as text: a DATE column prints as `2026-11-01`, a date and time as `2026-11-01 09:30:00`.
  Columns you leave out are not checked.
- If a result can hold the same row twice, `expect` cannot pick one of them; use `expect_rows` in those tests.
