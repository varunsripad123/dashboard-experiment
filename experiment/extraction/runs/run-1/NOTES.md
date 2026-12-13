# Notes

Nothing was run; everything below comes from reading the legacy code.

## dgs-invoices (`AgingReport.get_citibuy_data` -> `CitiBuy.get_invoices`)

Rules
- Reads INVOICE_HDR, joined to VENDOR (on the invoice's VENDOR_NBR), PO_HEADER (on PO_NBR and RELEASE_NBR) and, optionally, BLANKET_CONTROL.
- Only invoices whose purchase order has DEPT_NBR_PREFIX_REF = 'DGS'. The PO's status is not filtered: closed POs stay.
- Kept if INVOICE_STATUS is not 4IP (paid) or 4IC (cancelled), or if UPDATED_DATE is later than midnight at the start of (today - invoiceWindowDays).
- The cutoff is a date, not a date-and-time: the time of day "now" does not matter, and exactly midnight on the cutoff day is too old (strictly greater).
- An invoice with no vendor row, or no PO row with the same PO number and release number (including a NULL PO number or release number), is dropped (inner joins).
- Vendor ID and Vendor Name come from the invoice's vendor, not from the purchase order's VEND_ID.
- PO Type is "Open Market" when the contract end date is blank, otherwise "Release".
- Columns, in order: Invoice ID, PO Number, Release Number, Vendor ID, Vendor Name, Invoice Number, Invoice Date, Amount, Invoice Status, Last Modified, PO Status, PO Date, PO Cost, PO Type, Contract End Date, Contract Dollar Limit, Contract Amount Spent.
- Invoice status codes 4II, 4IR, 4IA, 4IP, 4IC, 4IRT and PO status codes 3PRS, 3PS, 3PRT, 3PRA, 3PPR, 3PI, 3PCR, 3PCO are shown as "CODE - Description".
- Amounts are shown as stored (the `Float(precision=2)` in the mapping does not round anything).

Quirks (reproduced)
- The contract is joined on PO number only, not on release number, and only rows with DEPT_NBR_PRFX = 'DGS'. So any DGS contract row for the PO number applies to every release, and an invoice is repeated once per DGS contract row for its PO number (BLANKET_CONTROL can hold several releases per PO number).
- Because of that, Invoice ID alone does not identify a row. I used row key (Invoice ID, Contract End Date); two contract rows with the same end date would still collide. No output column makes rows truly unique.
- A contract row of another agency (for example AGY) is ignored: the invoice reads "Open Market" with blank contract columns.
- A DGS contract row with a blank end date reads "Open Market" while its dollar limit and amount spent are still shown.
- An expired contract still reads "Release"; the end date is not compared with today.
- An invoice with NULL status is not "not paid": the NOT IN test is unknown for NULL, so it is shown only when UPDATED_DATE is inside the window.
- A paid or cancelled invoice with NULL UPDATED_DATE is never shown. An open invoice with NULL UPDATED_DATE is shown.
- An unknown invoice status code counts as open (always shown) and is shown as the bare code. An unknown PO status code (for example 3PCA, which the legacy mentions elsewhere but has no label for) is shown as the bare code.
- The code-to-label swap is done with pandas `DataFrame.replace` on the whole table, so it hits every text column: Invoice ID, PO Number, Vendor ID, Vendor Name, Invoice Number, Invoice Status, PO Status. A vendor literally named "4IP" shows as "4IP - Paid". Both code lists are applied to both status columns (a PO status of "4IP" becomes "4IP - Paid").
- The swap matches the whole cell exactly (capitals and spaces matter), whereas the database filters ('DGS', NOT IN ('4IP','4IC'), the joins) follow the database's collation. In the query the swap uses BINARY comparison to stay exact; the filters and joins use the columns' collation.
- When the query returns no rows the legacy program crashes (`rows[0]._fields` in `DatabaseRows.__init__`). The dashboard returns an empty table instead; this cannot be expressed in the format.

Row order
- The legacy has no ORDER BY. I order by Invoice ID (raw value), then the contract row's release number.

## dgs-receipt-queue (`AgingReport.get_receipt_queue` -> `CitiBuy.get_receipts`)

Rules
- Reads RECEIPT_HEADER joined to LOCATION (on LOCATION_NBR) and RECEIPT_ROUTING (on RECEIPT_ID). PO_HEADER is not read.
- Only receipts with DEPT_NBR_PREFIX = 'DGS'.
- Kept if CURRENT_HDR_STATUS is 5CR, 5CRT or 5CI, or if DATE_LAST_UPDATED is later than midnight at the start of (today - receiptWindowDays). Same date-only, strictly-greater cutoff as the invoices.
- Only the routing rows with the highest ORDER_SEQUENCE of each receipt are shown ("last approver").
- Business Unit is the location's DESC_TEXT. Approver, Proxy Approver and Date Requested come from the routing row.
- Columns, in order: Receipt ID, PO Number, Release Number, Receipt Status, Agency, Business Unit, Description, Date Created, Owner, Approver, Proxy Approver, Date Requested.
- Receipt status codes 5CA, 5CR, 5CRT, 5CI are shown as "CODE - Description".

Quirks (reproduced)
- A receipt with no LOCATION row (or NULL location) or with no RECEIPT_ROUTING row is dropped, even if it is waiting for approval (inner joins).
- The "last approver" uses RANK, so every routing row tied at the highest ORDER_SEQUENCE appears: one receipt can give several rows.
- Row key is (Receipt ID, Approver). The same approver listed twice at the top step with two different approver types gives two rows with the same key (approver type is not an output column); nothing in the output can tell them apart.
- APPROVAL_DATE is never used: the top step is shown whether or not it has been approved, and unapproved earlier steps are hidden. The code comment says "filter out approved receipts and previous approval paths", but approved receipts changed inside the window are in fact kept.
- An approved (5CA), unknown-status or NULL-status receipt is shown only when changed inside the window; with NULL DATE_LAST_UPDATED it is never shown. Unknown codes are shown bare. (In the data contract I put `show_silently` for unknown status codes; "shown only when recently changed" cannot be said in the format.)
- The receipt's PO number and release number are not checked against PO_HEADER; they are shown as stored, NULL included. In pandas a NULL release number turns the whole Release Number column into decimals (1.0 instead of 1); the SQL keeps whole numbers.
- The code-to-label swap again hits every text column (Receipt ID, PO Number, Receipt Status, Agency, Business Unit, Description, Owner, Approver, Proxy Approver) and matches the whole cell exactly. Agency is always 'DGS' after the filter, so the query does not repeat the swap there.
- When the query returns no rows the legacy program crashes, as for invoices. The dashboard returns an empty table.

Row order
- The legacy has no ORDER BY. I order by Receipt ID, Approver, then approver type (raw values).

## Unsure about / could not express

- Collation. The legacy database was SQL Server; whether 'DGS' and the status codes compare case-insensitively and ignore trailing spaces there depends on its collation, which the code does not show. I assumed the usual case-insensitive behaviour, which is also MariaDB's default, for filters and joins, and exact matching for the pandas swap. The "small letters" tests are built so they pass under either reading of the filter.
- Row keys are not truly unique in either dashboard (see above). In dgs-invoices the key includes Contract End Date, which is usually NULL; the tests rely on NULL in a key column matching NULL.
- `data_contracts` for BLANKET_CONTROL.DEPT_NBR_PRFX is `exclude_silently` in the sense that a non-DGS contract row is ignored; the invoice itself is still shown.
- INVOICE_HDR.VENDOR_NBR and RECEIPT_HEADER.LOCATION_NBR contracts point at the lookup tables; a NULL or unmatched value drops the row silently.
- I assumed the tests' `row_defaults` also apply to `base` rows and wrote the base rows out in full anyway.
- I took the column names the pandas code uses (`status`, `agency`, `unit`, `desc`, ...) as the keys SQLAlchemy returns for the mapped attributes; if the real result used the database column names the legacy would have failed, so this is the only reading under which it works.
- Negative or non-numeric window values are not guarded in the legacy (a negative number simply moves the cutoff into the future); the query behaves the same for negative numbers.
