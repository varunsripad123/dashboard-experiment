# What to do

You turn a plain-English reporting request into picks from a fixed catalog. You do not write a query and you do not
calculate anything. Code builds the query from your picks. If a pick is not in the catalog, the code refuses it.

Read `CATALOG.md` (in this folder) first. Then answer every request in the questions file you were given.

## One answer per request

For each request write one JSON object on one line:

    {"id": "...", "status": "ok", "measures": [...], "group_by": [...], "filters": [...], "period": {...}, "top": null}

- `id`: copied from the request.
- `status`:
  - `"ok"` when the catalog can answer the request.
  - `"cannot_answer"` when the request needs something the catalog does not have: data that is not there, a calculation
    no measure provides, a value that is not in a field's list, or a field that cannot be filtered.
  - `"unclear"` when the request could reasonably mean two different picks and nothing on this page settles it, or
    when you cannot tell what number is wanted. A person would be asked to clarify.
  - With `cannot_answer` or `unclear`, write only `id` and `status`.
- `measures`: 1 to 4 measure names, all from the same dataset. If the request ranks things, put the measure to rank by first.
- `group_by`: 0, 1 or 2 field names. One row comes back for each value.
- `filters`: a list of `{"field": ..., "op": "is" or "is_not", "values": [...]}`. Values must be copied exactly from the
  field's list. Several values in one filter mean "any of these".
- `period`: applies to the dataset's own date. One of:
  - `{"kind": "all"}` when no time is mentioned
  - `{"kind": "calendar_years", "from": 2021, "to": 2021}`
  - `{"kind": "fiscal_years", "from": 2021, "to": 2023}` (SBA fiscal year 2021 is 1 Oct 2020 to 30 Sep 2021)
  - `{"kind": "months", "from": "2024-01", "to": "2024-03"}` (whole months; use this for quarters and half-years)
  - `{"kind": "last_n", "unit": "days" or "months" or "years", "n": 6}` (counted back from today, today included;
    months are whole calendar months ending with the current month)
- `top`: `null`, or `{"n": 10, "order": "highest" or "lowest"}` to keep only the first n rows ranked by the first measure.
  Needs a `group_by`.

## Rules that settle common cases

- Today is 2026-09-30. The data starts on 2009-10-01.
- A year on its own ("in 2021") is a calendar year. "FY" or "fiscal" means the SBA fiscal year.
- "Since 2020" runs from 2020 to 2026. "Year to date" is calendar year 2026. "Fiscal year to date" is fiscal year 2026.
- "State" on its own is `project_state`.
- Choose the dataset by the date the request is about. "Charged off in 2023" is about the charge-off date, so `charge_offs`.
  "Loans approved in 2019 that were later charged off" is about the approval date, so `approvals`.
- If no dataset fits the date the request is about, the status is `cannot_answer`.
- Do not add filters, groups or a period the request did not ask for.
- Do not guess. If two picks are equally reasonable, the status is `unclear`.

## Examples (format only)

    {"id": "x1", "status": "ok", "measures": ["approvals.jobs_supported"], "group_by": ["business_type"], "filters": [{"field": "project_state", "op": "is", "values": ["ME", "VT"]}], "period": {"kind": "fiscal_years", "from": 2012, "to": 2012}, "top": null}
    {"id": "x2", "status": "ok", "measures": ["payoffs.loans_paid_off"], "group_by": ["industry"], "filters": [], "period": {"kind": "last_n", "unit": "months", "n": 3}, "top": {"n": 5, "order": "highest"}}
    {"id": "x3", "status": "cannot_answer"}

## How to hand it in

Write all the answers to the answers file you were given, one JSON object per line, in the same order as the requests,
and nothing else in the file. Do not run commands, do not read any file other than the three you were given, and do
not search for anything. Each request is separate: one request never refers to another.
