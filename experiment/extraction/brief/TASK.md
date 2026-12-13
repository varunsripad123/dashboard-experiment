# Task: extract two dashboards from a legacy program

You are given the source code of a legacy reporting program (folder `legacy/`). It is Python: it reads a
purchasing database through database-mapping code (SQLAlchemy) and then reshapes the result with pandas.
Two of the tables it produces are to be rebuilt as "stage 1" dashboards.

## What to extract

| Dashboard id | The table to reproduce | Input (use exactly this name) |
|---|---|---|
| `dgs-invoices` | what `AgingReport.get_citibuy_data(invoice_window)` returns, in `legacy/app/src/dgs_fiscal/etl/aging_report/main.py` | `invoiceWindowDays`, default 365 |
| `dgs-receipt-queue` | what `AgingReport.get_receipt_queue(receipt_window)` returns, same file | `receiptWindowDays`, default 365 |

Follow the code those two methods call, wherever it leads inside `legacy/`. Reproduce the table exactly as the
legacy program produces it: the same rows, the same columns with the same headers in the same order, the same
values. Reproduce odd behaviour too, even where it looks like a mistake; list anything like that in your notes.
Where the legacy leaves the row order undefined, choose a stable order and say so.

The legacy tables exist in a MariaDB 11 database with the structure in `target_schema.sql`.

## What to produce

Write these files, and nothing else, under the output folder you were given:

```
dgs-invoices/query.sql        dgs-receipt-queue/query.sql
dgs-invoices/spec.json        dgs-receipt-queue/spec.json
dgs-invoices/tests.json       dgs-receipt-queue/tests.json
NOTES.md
```

`FORMAT.md` defines the three files. `spec.schema.json` is the exact schema for `spec.json`.
`example/` is a finished dashboard for a different system, to show the shape only.

`NOTES.md`: every rule and quirk you found in the legacy code for each dashboard, one line each, and anything
you were unsure about or could not express in the format.

## Rules

- Work only from the files in the folder you were given. Do not read anything outside it.
- Do not run any program, query or database, and do not search the web. This is a reading task.
- Use owner `dgs-fiscal` and version `1.0` in both specs.
