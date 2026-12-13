# Notes

Nothing was run; everything below comes from reading the legacy code.

## dgs-invoices (`AgingReport.get_citibuy_data` -> `CitiBuy.get_invoices`)

Rules
- One row per invoice (`INVOICE_HDR`) joined to its vendor, its purchase order and, if any, the DGS contract.
- Vendor join is an inner join on `INVOICE_HDR.VENDOR_NBR = VENDOR.VENDOR_NBR`: an invoice with a missing or unknown vendor is dropped.
- Purchase order join is an inner join on PO number AND release number: an invoice with no matching `PO_HEADER` row (or a NULL release number) is dropped.
- Only invoices whose purchase order has `DEPT_NBR_PREFIX_REF = 'DGS'` are kept (the agency is read from the purchase order, not the invoice).
- Kept if status is not `4IP` (paid) and not `4IC` (cancelled), OR if `UPDATED_DATE` is later than midnight at the start of (today - window days).
- The cutoff is a date (no time), strictly greater-than: an update at exactly 00:00:00 on the cutoff day is out, 00:00:01 is in.
- Contract is a left join to `BLANKET_CONTROL` on PO number only, restricted to `DEPT_NBR_PRFX = 'DGS'`.
- `PO Type` is `Open Market` when the contract end date is NULL, otherwise `Release`.
- Status codes are replaced by "code - description" using the 6 invoice codes and the 8 purchase order codes in `CitiBuy.INVOICE_STATUS` / `PO_STATUS`.
- Columns are selected and renamed in the order of `constants.CITIBUY["invoice_cols"]` (17 columns).
- `Vendor ID` is the invoice's vendor number; the purchase order's `VEND_ID` is not used.
- Closed purchase orders (`3PCO`) are not filtered out here (that filter exists only in `get_purchase_orders`, which this table does not use).

Quirks reproduced
- The docstring says "paid or cancelled within N days", but the test is on the invoice's last-updated date, not on when it was paid or cancelled.
- An invoice with a NULL status fails the "not paid/cancelled" test (SQL `NOT IN` with NULL), so it shows only when recently updated.
- An unknown status code counts as open: always shown, as the bare code.
- The contract join ignores the release number, so an invoice is repeated once for every DGS `BLANKET_CONTROL` row with its PO number. `Invoice ID` is therefore not strictly unique.
- A contract belonging to any agency other than DGS is ignored: the invoice shows as `Open Market` with blank contract columns.
- A DGS contract with a NULL end date shows as `Open Market` while its dollar limit and amount spent are still shown.
- pandas `df.replace(dict)` works on the whole table: any cell in any text column that is exactly a status code is replaced (for example a vendor named `4IP` becomes `4IP - Paid`). The query does this for Invoice ID, PO Number, Vendor ID, Vendor Name, Invoice Number, Invoice Status and PO Status.
- Both code lists are applied to both status columns, so a purchase order code in `Invoice Status` (or the reverse) also gets a description.
- The replace is an exact, case-sensitive whole-cell match; the query uses `BINARY` so MariaDB's case-insensitive, space-padding comparison does not widen it.

Row order
- The legacy has none. Chosen: `INVOICE_HDR.ID`, then the contract row's `RELEASE_NBR`.

## dgs-receipt-queue (`AgingReport.get_receipt_queue` -> `CitiBuy.get_receipts`)

Rules
- A `receipts` step joins `RECEIPT_HEADER` to `LOCATION` (inner, on location number) and to `RECEIPT_ROUTING` (inner, on receipt id): a receipt with a missing/unknown location or with no approval path is dropped.
- Each approval step is ranked within its receipt by `ORDER_SEQUENCE` descending; only rank 1 (the highest order number) is kept.
- Only receipts with `DEPT_NBR_PREFIX = 'DGS'` are kept.
- Kept if status is `5CR`, `5CRT` or `5CI`, OR if `DATE_LAST_UPDATED` is later than midnight at the start of (today - window days); same strict date cutoff as invoices.
- `Business Unit` is `LOCATION.DESC_TEXT`. The `DGS_LOCATIONS` list in the client is not used by this table, so any location qualifies.
- Status codes are replaced by "code - description" using the 4 codes in `CitiBuy.RECEIPT_STATUS`.
- Columns are selected and renamed in the order of `constants.CITIBUY["receipt_cols"]` (12 columns); `loc_id`, `modified_date`, `approval_date` and the rank are fetched but not shown.

Quirks reproduced
- The rank uses `RANK()`, so steps tied on the highest order number all survive and the receipt appears once per tied step.
- The "last approver" is simply the highest-numbered step; approval dates are ignored, so it may be someone who has already approved, or not the person the receipt is actually waiting on.
- The code comment says "approved within the last year", but the window test is on the receipt's last-updated date.
- Approved (`5CA`), unknown and NULL statuses are all treated the same: shown only when recently updated. Unknown codes are shown as the bare code.
- A not-open receipt with a NULL last-updated date is dropped.
- The whole-table replace applies here too: a status code that is the entire content of Receipt ID, PO Number, Business Unit, Description, Owner, Approver or Proxy Approver is replaced with its description. Exact, case-sensitive match (`BINARY` in the query). `Agency` is skipped in the query because it always equals `DGS`.

Row order
- The legacy has none. Chosen: receipt id, approver, approver type.

## Unsure / could not express

- Empty result: the legacy crashes (`DatabaseRows.__init__` reads `rows[0]` and raises `IndexError`) when the query returns no rows. The dashboards return an empty table instead.
- "Today": the legacy uses the clock of the machine running Python (`date.today()`); the query uses the database's `CURDATE()`. These can differ around midnight or across time zones.
- Text comparison done by the database (`= 'DGS'`, the status lists, the joins): the legacy ran on SQL Server, whose usual collation ignores case and trailing spaces. The query uses MariaDB's plain `=` (also case-insensitive and space-padding by default), which I believe is the closest match, but the real source collation is not in the code. The pandas replace, by contrast, is exact, which is why only that part uses `BINARY`. One consequence: a status stored as `4ip` would be filtered as paid but shown without a description.
- `row_key` for dgs-invoices is `["Invoice ID"]`, which is not unique when a purchase order number has more than one DGS contract row (see quirk above). No output column identifies the contract row, so no true key exists; the duplicate-row test therefore checks only the row count.
- `row_key` for dgs-receipt-queue is `["Receipt ID", "Approver"]`. It can still repeat if the same approver is on two tied top steps with different `RECEIPT_APPROVER_TYPE` (the type is not an output column).
- `Release Number` in the receipt queue: when any receipt has a NULL release number, pandas turns the whole column into decimals (1 shows as 1.0, NULL as NaN). The query returns whole numbers and NULL.
- Number and date presentation in general (pandas NaN/NaT for blanks, float display) is not reproduced; values are returned as the database holds them. `Float(precision=2)` in the mapping is a column type only; the legacy does no rounding and neither does the query.
- Data contracts cannot express "depends on another column": for `INVOICE_HDR.INVOICE_STATUS` and `RECEIPT_HEADER.CURRENT_HDR_STATUS` I put `show_silently`, but for receipts an unknown status is shown only when the receipt was updated inside the window.
- The invoice-to-purchase-order link is on two columns (PO number and release number); the data contract format takes one column, so the contract lists `INVOICE_HDR.PO_NBR` against `PO_HEADER.PO_NBR` only.
- `BLANKET_CONTROL.DEPT_NBR_PRFX` (only `DGS` contracts are used; others are ignored but the invoice still shows) has no data contract, because none of the four `on_unknown_value` choices describes "row kept, contract ignored".
- How SQLAlchemy picks the left side of the first `join()` when the select lists columns from several tables could not be confirmed without running it; I assumed the evident intent (invoice -> vendor -> purchase order -> contract; receipt -> location -> approval path).
- Tests assume an explicit `null` in a `given` row overrides `row_defaults` (FORMAT.md says defaults fill columns a row "leaves out").
- A negative or zero window is passed straight through, as in the legacy (the cutoff just moves to today or into the future).
