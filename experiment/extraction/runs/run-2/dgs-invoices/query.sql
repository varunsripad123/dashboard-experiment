-- DGS invoices: open invoices, and paid or cancelled ones touched within the window
-- Parameter: ${invoiceWindowDays} (whole number of days, default 365)
WITH
status_names AS (  -- invoice status labels and purchase order status labels, in one list
  SELECT '4II' AS code, '4II - In Progress' AS label
  UNION ALL SELECT '4IR',  '4IR - Ready for Approval'
  UNION ALL SELECT '4IA',  '4IA - Approved for Payment'
  UNION ALL SELECT '4IP',  '4IP - Paid'
  UNION ALL SELECT '4IC',  '4IC - Cancelled'
  UNION ALL SELECT '4IRT', '4IRT - Returned'
  UNION ALL SELECT '3PRS', '3PRS - Ready to Send'
  UNION ALL SELECT '3PS',  '3PS - Sent'
  UNION ALL SELECT '3PRT', '3PRT - Returned'
  UNION ALL SELECT '3PRA', '3PRA - Ready for Approval'
  UNION ALL SELECT '3PPR', '3PPR - Partial Receipt'
  UNION ALL SELECT '3PI',  '3PI - In Progress'
  UNION ALL SELECT '3PCR', '3PCR - Completed Receipt'
  UNION ALL SELECT '3PCO', '3PCO - Closed'
),
invoices AS (
  SELECT
    inv.ID              AS id,
    inv.PO_NBR          AS po_nbr,
    inv.RELEASE_NBR     AS release_nbr,
    inv.VENDOR_NBR      AS vendor_id,        -- the vendor number on the invoice, not the one on the purchase order
    ven.NAME            AS vendor_name,
    inv.INVOICE_NBR     AS invoice_nbr,
    inv.INVOICE_DATE    AS invoice_date,
    inv.INVOICE_AMT     AS amount,
    inv.INVOICE_STATUS  AS status,
    inv.UPDATED_DATE    AS modified,
    po.CURRENT_HDR_STATUS AS po_status,
    po.PO_DATE          AS po_date,
    po.ACTUAL_COST      AS po_cost,
    con.BLANKET_END_DATE      AS contract_end_date,
    con.BLANKET_DOLLAR_LIMIT  AS contract_dollar_limit,
    con.BLANKET_DOLLAR_TODATE AS contract_amount_spent,
    con.RELEASE_NBR     AS contract_release  -- only used to give the rows a stable order
  FROM INVOICE_HDR inv
  -- an invoice whose vendor or purchase order is missing is left out
  JOIN VENDOR ven ON inv.VENDOR_NBR = ven.VENDOR_NBR
  JOIN PO_HEADER po ON po.PO_NBR = inv.PO_NBR AND po.RELEASE_NBR = inv.RELEASE_NBR
  -- the contract is matched on the purchase order number only (not the release number) and only for
  -- agency DGS, so an invoice is repeated once for every DGS contract row of its purchase order
  LEFT JOIN BLANKET_CONTROL con ON inv.PO_NBR = con.PO_NBR AND con.DEPT_NBR_PRFX = 'DGS'
  WHERE po.DEPT_NBR_PREFIX_REF = 'DGS'
    -- paid (4IP) and cancelled (4IC) invoices stay only while their last update is after midnight at the
    -- start of the day that is ${invoiceWindowDays} days before today. An invoice with no status at all
    -- is treated the same way as a paid one (NOT IN gives no answer for NULL).
    AND (inv.INVOICE_STATUS NOT IN ('4IP', '4IC')
         OR inv.UPDATED_DATE > CURDATE() - INTERVAL ${invoiceWindowDays} DAY)
)
SELECT
  -- The legacy swaps a status code for its label in EVERY text column, not only the two status columns:
  -- any cell that is exactly one of the codes above (same case, no extra spaces) is replaced.
  IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY i.id), i.id)                   AS `Invoice ID`,
  IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY i.po_nbr), i.po_nbr)           AS `PO Number`,
  i.release_nbr                                                                                   AS `Release Number`,
  IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY i.vendor_id), i.vendor_id)     AS `Vendor ID`,
  IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY i.vendor_name), i.vendor_name) AS `Vendor Name`,
  IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY i.invoice_nbr), i.invoice_nbr) AS `Invoice Number`,
  i.invoice_date                                                                                  AS `Invoice Date`,
  i.amount                                                                                        AS `Amount`,
  IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY i.status), i.status)           AS `Invoice Status`,
  i.modified                                                                                      AS `Last Modified`,
  IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY i.po_status), i.po_status)     AS `PO Status`,
  i.po_date                                                                                       AS `PO Date`,
  i.po_cost                                                                                       AS `PO Cost`,
  -- decided by the contract END DATE, not by whether a contract was found:
  -- a DGS contract with no end date still shows as Open Market
  IF(i.contract_end_date IS NULL, 'Open Market', 'Release')                                       AS `PO Type`,
  i.contract_end_date                                                                             AS `Contract End Date`,
  i.contract_dollar_limit                                                                         AS `Contract Dollar Limit`,
  i.contract_amount_spent                                                                         AS `Contract Amount Spent`
FROM invoices i
-- the legacy has no order; this one is chosen so the result is stable
ORDER BY i.id, i.contract_release
