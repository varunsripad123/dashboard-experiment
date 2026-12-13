# Notes

Code followed: `etl/aging_report/main.py` (`get_citibuy_data`, `get_receipt_queue`), `etl/aging_report/constants.py`
(headers and column order), `systems/citibuy/client.py` (`get_invoices`, `get_receipts`, the status dictionaries,
`DatabaseRows`), `systems/citibuy/models/*.py` (table and column names).

## dgs-invoices — rules and quirks

- Source rows: INVOICE_HDR inner-joined to VENDOR on the invoice's VENDOR_NBR; an invoice with no/unknown vendor is dropped.
- Inner join to PO_HEADER on PO_NBR and RELEASE_NBR together; an invoice with no matching PO, or a NULL PO number or release number, is dropped.
- Only invoices whose purchase order has agency `DEPT_NBR_PREFIX_REF = 'DGS'` (the PO's agency; the invoice has no agency column).
- Shown if status is not `4IP`/`4IC`, or if `UPDATED_DATE` is later than midnight at the start of (today − invoiceWindowDays).
- The date test is strict "greater than" a date with no time: exactly midnight N days ago is out, one second later is in; it is counted from today's date, not from the current time.
- Paid/cancelled invoice with NULL `UPDATED_DATE` is never shown.
- Quirk: NULL status is not "open" (`NOT IN` on NULL is unknown), so such an invoice is shown only when modified inside the window.
- Unknown status codes count as open: always shown, bare code displayed.
- No filter on PO status: invoices on closed (`3PCO`) or cancelled (`3PCA`) POs are shown. `3PCA` has no label, so it shows as the bare code.
- Vendor ID / Vendor Name come from the invoice's vendor; the PO's own vendor (`VEND_ID`) is not used or checked.
- Contract: left join to BLANKET_CONTROL on PO_NBR only, and only rows with `DEPT_NBR_PRFX = 'DGS'`.
- Quirk: the contract's RELEASE_NBR is not compared, so a contract row for any release of the PO number applies to every invoice on that PO number.
- Quirk: several DGS contract rows for one PO number (different releases) repeat the invoice once per contract row. Then `Invoice ID` is not unique; no set of output columns is guaranteed unique. I kept `row_key = ["Invoice ID"]` and the duplicate test checks the row count only.
- Contract rows of other agencies (including `AGY`, which another legacy query does accept) are ignored here.
- `PO Type` = "Open Market" when the contract end date is NULL, otherwise "Release".
- Quirk: a matched DGS contract with a NULL end date gives "Open Market" while its dollar limit and amount spent are still shown.
- Quirk: "Release" is given even when the invoice sits on release 0 (the blanket itself), and for expired contracts; no date check on the contract.
- Status recoding (`df.replace`) runs over the whole table, not just the status columns: any text cell that is exactly one of the 6 invoice codes or 8 PO codes is replaced by "CODE - Description". Affects Invoice ID, PO Number, Vendor ID, Vendor Name, Invoice Number, Invoice Status, PO Status.
- Consequence: both code lists apply to both status columns (a PO code in the invoice status column is spelled out, and the other way round).
- Recoding is exact and case-sensitive (pandas), so the query compares with `BINARY`; "4ip" or "4IP " is not rewritten.
- `PO Type` can never equal a code; numeric and date columns are untouched.
- Columns and order from `constants.CITIBUY["invoice_cols"]`: Invoice ID, PO Number, Release Number, Vendor ID, Vendor Name, Invoice Number, Invoice Date, Amount, Invoice Status, Last Modified, PO Status, PO Date, PO Cost, PO Type, Contract End Date, Contract Dollar Limit, Contract Amount Spent.
- Amounts are passed through as stored (`Float(precision=2)` in the mapping does not round anything).
- Row order: undefined in the legacy. Chosen: raw invoice ID, then the contract row's release number.

## dgs-receipt-queue — rules and quirks

- Source rows: RECEIPT_HEADER inner-joined to LOCATION on LOCATION_NBR and to RECEIPT_ROUTING on RECEIPT_ID.
- A receipt with no/unknown location is dropped; a receipt with no routing rows is dropped (even if it is awaiting approval).
- No join to PO_HEADER or VENDOR: the receipt's PO does not have to exist.
- Each routing row is ranked within its receipt by ORDER_SEQUENCE descending; only rank 1 is kept.
- Quirk: this is the highest step of the path, not the step currently waiting; APPROVAL_DATE is never looked at (the legacy comment says it is meant to drop "previous approval paths").
- Quirk: `RANK()` is used, so approvers tied on the highest ORDER_SEQUENCE each produce a row for the same receipt.
- Only receipts with `DEPT_NBR_PREFIX = 'DGS'`.
- Shown if status is `5CR`, `5CRT` or `5CI`, or if `DATE_LAST_UPDATED` is later than midnight at the start of (today − receiptWindowDays). Same strict, date-only comparison as the invoices.
- So `5CA` (approved), unknown codes and NULL status are shown only when updated inside the window; with a NULL last-updated date they are never shown.
- Unknown status codes are displayed as the bare code.
- Status recoding runs over the whole table: any text cell exactly equal to `5CA`, `5CR`, `5CRT` or `5CI` is replaced by its label. Affects Receipt ID, PO Number, Receipt Status, Agency, Business Unit, Description, Owner, Approver, Proxy Approver. Exact and case-sensitive.
- `Date Requested` is the kept routing row's RECEIPT_REQ_APP_DATE; `Date Created` is the receipt's DATE_CREATED. RECEIPT_DATE, DATE_LAST_UPDATED, APPROVAL_DATE and the location number are not output.
- Columns and order from `constants.CITIBUY["receipt_cols"]`: Receipt ID, PO Number, Release Number, Receipt Status, Agency, Business Unit, Description, Date Created, Owner, Approver, Proxy Approver, Date Requested.
- Row order: undefined in the legacy. Chosen: raw receipt ID, approver, approver type.
- `row_key = ["Receipt ID", "Approver"]`. Not strictly guaranteed unique: the same approver could appear twice at the top step under two approver types (approver type is not an output column).

## Unsure / could not express

- Empty result: the legacy crashes (`DatabaseRows.__init__` reads `rows[0]` and raises IndexError) when no row qualifies. The queries return an empty table instead; a crash cannot be expressed in the format.
- Upper/lower case and trailing spaces in the filters (`= 'DGS'`, the status lists): the legacy ran on SQL Server, where this depends on the database collation, which is not in the code. The queries use MariaDB's default comparison (normally case-insensitive, trailing spaces ignored). The recoding step, done in pandas, is exact, and is reproduced as exact. So e.g. a status stored as `4ip` would be filtered as paid but displayed un-recoded. No tests written for this because the outcome depends on the collation.
- Receipt queue column names: the final legacy select reads from a CTE, and I could not confirm by reading alone that SQLAlchemy returns the Python attribute names (`receipt_id`, `status`, `desc`, `unit` ...) that `df[cols.keys()]` then needs, rather than the database column names. I assumed it works as the author intended (`subq.c.status`, `subq.c.agency`, `subq.c.modified_date` are used the same way in the code).
- Release Number in the receipt queue: if any shown receipt has a NULL release number, pandas turns the whole column into decimals (1.0, NaN). The query returns whole numbers and NULL; numerically equal.
- Blank values: pandas shows missing values as None/NaN/NaT; the queries return NULL.
- Duplicate invoice rows (several DGS contract rows per PO number) and duplicate receipt rows (ties) mean the declared row keys are not strictly unique; the format has no way to say "no unique key".
- Data contracts: `on_unknown_value` is a rough fit in three places. (1) Receipt status: an unknown code is shown, but only inside the date window (`show_silently`). (2) Invoices `BLANKET_CONTROL.DEPT_NBR_PRFX`: `exclude_silently` means the contract row is ignored; the invoice itself is still shown as Open Market. (3) `INVOICE_HDR.PO_NBR` → `PO_HEADER.PO_NBR` really is a two-column match (PO number + release number), which the format cannot name.
- The window inputs are pasted into `INTERVAL ${...} DAY`; they must be whole numbers. Zero and negative values behave as in the legacy (cutoff at midnight today or in the future). The schema's `allowed`/default pattern cannot express "any whole number".
- `row_defaults` in tests use only plain values (no relative dates) because the format does not say whether relative dates are allowed there.
- Nothing was run; the SQL and expected results were checked by reading only.
