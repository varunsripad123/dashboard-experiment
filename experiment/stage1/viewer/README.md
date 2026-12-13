# Viewer: Deephaven

Shows a stage-1 dashboard in Deephaven (open source, deephaven.io). The viewer adds no logic: it runs
`query.sql`, checks the columns against `spec.json`, and displays the result.

## What is here

| File | What it does |
|---|---|
| `Dockerfile` | Deephaven Community server plus `connectorx`, the driver used to read the SQL database |
| `start_viewer.sh` | Starts Deephaven next to the test database and creates a read-only database user for it |
| `adapter.py` | Runs inside Deephaven. Reads each dashboard's `spec.json` and `query.sql` and publishes it |
| `app.d/dashboards.app` | Tells Deephaven to run `adapter.py` at start-up |
| `verify.py` | Compares what Deephaven shows with the query run directly on the database |

Which version is shown is set by one line in each dashboard's `CURRENT` file
(loan-aging `v1.3`, portfolio-at-risk `v1.1`).

## What you get

For the loan-aging dashboard, three items appear under **Panels** in Deephaven
(portfolio-at-risk gets `portfolio_at_risk_view` and `portfolio_at_risk` the same way):

- `loan_aging_view`: title, version and owner, the three inputs with a Run button, a warning when data breaks
  the data contract, and the report table.
- `loan_aging`: the report table alone, with the default inputs.
- `loan_aging_data_quality`: the values that break the data contract.

All of it is built from the spec: the title, the inputs and their descriptions, the default input values, the
column list and the contract.

## Result

`verify.py`, data set 1, every saved case for each dashboard:

| Dashboard | Cases equal to the direct query | Cells |
|---|---|---|
| loan-aging v1.3 | 4 of 4 | 800 |
| portfolio-at-risk v1.1 | 48 of 48 | 1,040 |

One more portfolio-at-risk case asks for calculation type 9, which is outside the spec's allowed list.
The viewer refuses it, as intended.

Checked by hand in the browser: the panel opens, the warning shows the unconfigured GBP loan, and changing
`currencyId` to `USD` and pressing Run reloads the table with US Dollar rows only. The portfolio-at-risk panel
opens with eight inputs, the calculation type as a drop-down.

## What did not go cleanly

- **Column names change.** Deephaven does not allow spaces in column names, so "Days In Arrears" is shown as
  `Days_In_Arrears`. The old report's exact headers cannot be kept.
- **It is a snapshot, not live.** Deephaven is built for tables that update by themselves. Here the query runs
  once at start-up and again on Run. Nothing refreshes on its own.
- **Amounts are shown as ordinary decimal numbers** (converted from exact decimals) with four decimal places.
- **Inputs are free-text boxes.** There is no drop-down of offices or currencies.

## Limits

- **The user's office path is typed into a box.** In real use it has to come from the signed-in user, or anyone
  can type a wider one. Not built.
- **One shared read-only database user,** not each viewer's own role.
- Sign-in is a fixed test key (`exp`), reachable from this machine only.
- "Today" is fixed at 2026-12-01 for the viewer's database user so results match the saved ones.
- Not tried: charts, exporting to Excel, many users at once, large data, a comparison with Power BI.
- An AI assistant was used to write these files. Nothing uses AI when they run.

## Run it

Needs Docker and the test databases (see "Run it" in [../README.md](../README.md)). Run from the `stage1` folder.

```bash
./viewer/start_viewer.sh
python3 viewer/verify.py
```

Then open http://localhost:10000/ide/?psk=exp and choose **Panels**, then `loan_aging_view` or `portfolio_at_risk_view`.

To show the second data set: `DB=fineract_exp2 ./viewer/start_viewer.sh`
