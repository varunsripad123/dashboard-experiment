-- DGS invoices: open invoices, and paid or cancelled ones changed in the last ${invoiceWindowDays} days,
-- on purchase orders that belong to agency DGS. One row per invoice per matching DGS contract row.
WITH
invoices AS (
  SELECT
    inv.ID             AS invoice_id,
    inv.PO_NBR         AS po_nbr,
    inv.RELEASE_NBR    AS release_nbr,
    inv.VENDOR_NBR     AS vendor_id,       -- the invoice's vendor, not the purchase order's
    ven.NAME           AS vendor_name,
    inv.INVOICE_NBR    AS invoice_nbr,
    inv.INVOICE_DATE   AS invoice_date,
    inv.INVOICE_AMT    AS amount,
    inv.INVOICE_STATUS AS invoice_status,
    inv.UPDATED_DATE   AS modified,
    po.CURRENT_HDR_STATUS AS po_status,
    po.PO_DATE         AS po_date,
    po.ACTUAL_COST     AS po_cost,
    con.BLANKET_END_DATE      AS contract_end_date,
    con.BLANKET_DOLLAR_LIMIT  AS contract_dollar_limit,
    con.BLANKET_DOLLAR_TODATE AS contract_amount_spent,
    con.RELEASE_NBR    AS contract_release_nbr   -- only used to give the rows a stable order
  FROM INVOICE_HDR inv
  -- an invoice whose vendor or purchase order (number and release) is not found is left out
  JOIN VENDOR ven ON ven.VENDOR_NBR = inv.VENDOR_NBR
  JOIN PO_HEADER po ON po.PO_NBR = inv.PO_NBR AND po.RELEASE_NBR = inv.RELEASE_NBR
  -- the contract is matched on PO number only, NOT on release number: every DGS contract row
  -- for that PO number matches, so an invoice is repeated once per such row
  LEFT JOIN BLANKET_CONTROL con ON con.PO_NBR = inv.PO_NBR AND con.DEPT_NBR_PRFX = 'DGS'
  WHERE po.DEPT_NBR_PREFIX_REF = 'DGS'
    -- paid (4IP) and cancelled (4IC) invoices are kept only if changed after midnight at the start of
    -- the day that many days ago (exactly midnight is too old). Any other status is always kept.
    -- An invoice with no status at all is kept only if it was changed inside the window.
    AND (inv.INVOICE_STATUS NOT IN ('4IP', '4IC')
         OR inv.UPDATED_DATE > CURDATE() - INTERVAL ${invoiceWindowDays} DAY)
)
-- The legacy program swaps status codes for longer labels in EVERY text column, not only the two status
-- columns, and only when the whole cell is exactly the code (same capitals, no extra spaces).
-- So the same swap is written out for each text column below. BINARY makes the match exact.
SELECT
  CASE BINARY i.invoice_id
    WHEN '4II' THEN '4II - In Progress' WHEN '4IR' THEN '4IR - Ready for Approval' WHEN '4IA' THEN '4IA - Approved for Payment'
    WHEN '4IP' THEN '4IP - Paid' WHEN '4IC' THEN '4IC - Cancelled' WHEN '4IRT' THEN '4IRT - Returned'
    WHEN '3PRS' THEN '3PRS - Ready to Send' WHEN '3PS' THEN '3PS - Sent' WHEN '3PRT' THEN '3PRT - Returned'
    WHEN '3PRA' THEN '3PRA - Ready for Approval' WHEN '3PPR' THEN '3PPR - Partial Receipt' WHEN '3PI' THEN '3PI - In Progress'
    WHEN '3PCR' THEN '3PCR - Completed Receipt' WHEN '3PCO' THEN '3PCO - Closed'
    ELSE i.invoice_id END AS `Invoice ID`,
  CASE BINARY i.po_nbr
    WHEN '4II' THEN '4II - In Progress' WHEN '4IR' THEN '4IR - Ready for Approval' WHEN '4IA' THEN '4IA - Approved for Payment'
    WHEN '4IP' THEN '4IP - Paid' WHEN '4IC' THEN '4IC - Cancelled' WHEN '4IRT' THEN '4IRT - Returned'
    WHEN '3PRS' THEN '3PRS - Ready to Send' WHEN '3PS' THEN '3PS - Sent' WHEN '3PRT' THEN '3PRT - Returned'
    WHEN '3PRA' THEN '3PRA - Ready for Approval' WHEN '3PPR' THEN '3PPR - Partial Receipt' WHEN '3PI' THEN '3PI - In Progress'
    WHEN '3PCR' THEN '3PCR - Completed Receipt' WHEN '3PCO' THEN '3PCO - Closed'
    ELSE i.po_nbr END AS `PO Number`,
  i.release_nbr AS `Release Number`,
  CASE BINARY i.vendor_id
    WHEN '4II' THEN '4II - In Progress' WHEN '4IR' THEN '4IR - Ready for Approval' WHEN '4IA' THEN '4IA - Approved for Payment'
    WHEN '4IP' THEN '4IP - Paid' WHEN '4IC' THEN '4IC - Cancelled' WHEN '4IRT' THEN '4IRT - Returned'
    WHEN '3PRS' THEN '3PRS - Ready to Send' WHEN '3PS' THEN '3PS - Sent' WHEN '3PRT' THEN '3PRT - Returned'
    WHEN '3PRA' THEN '3PRA - Ready for Approval' WHEN '3PPR' THEN '3PPR - Partial Receipt' WHEN '3PI' THEN '3PI - In Progress'
    WHEN '3PCR' THEN '3PCR - Completed Receipt' WHEN '3PCO' THEN '3PCO - Closed'
    ELSE i.vendor_id END AS `Vendor ID`,
  CASE BINARY i.vendor_name
    WHEN '4II' THEN '4II - In Progress' WHEN '4IR' THEN '4IR - Ready for Approval' WHEN '4IA' THEN '4IA - Approved for Payment'
    WHEN '4IP' THEN '4IP - Paid' WHEN '4IC' THEN '4IC - Cancelled' WHEN '4IRT' THEN '4IRT - Returned'
    WHEN '3PRS' THEN '3PRS - Ready to Send' WHEN '3PS' THEN '3PS - Sent' WHEN '3PRT' THEN '3PRT - Returned'
    WHEN '3PRA' THEN '3PRA - Ready for Approval' WHEN '3PPR' THEN '3PPR - Partial Receipt' WHEN '3PI' THEN '3PI - In Progress'
    WHEN '3PCR' THEN '3PCR - Completed Receipt' WHEN '3PCO' THEN '3PCO - Closed'
    ELSE i.vendor_name END AS `Vendor Name`,
  CASE BINARY i.invoice_nbr
    WHEN '4II' THEN '4II - In Progress' WHEN '4IR' THEN '4IR - Ready for Approval' WHEN '4IA' THEN '4IA - Approved for Payment'
    WHEN '4IP' THEN '4IP - Paid' WHEN '4IC' THEN '4IC - Cancelled' WHEN '4IRT' THEN '4IRT - Returned'
    WHEN '3PRS' THEN '3PRS - Ready to Send' WHEN '3PS' THEN '3PS - Sent' WHEN '3PRT' THEN '3PRT - Returned'
    WHEN '3PRA' THEN '3PRA - Ready for Approval' WHEN '3PPR' THEN '3PPR - Partial Receipt' WHEN '3PI' THEN '3PI - In Progress'
    WHEN '3PCR' THEN '3PCR - Completed Receipt' WHEN '3PCO' THEN '3PCO - Closed'
    ELSE i.invoice_nbr END AS `Invoice Number`,
  i.invoice_date AS `Invoice Date`,
  i.amount AS `Amount`,
  CASE BINARY i.invoice_status
    WHEN '4II' THEN '4II - In Progress' WHEN '4IR' THEN '4IR - Ready for Approval' WHEN '4IA' THEN '4IA - Approved for Payment'
    WHEN '4IP' THEN '4IP - Paid' WHEN '4IC' THEN '4IC - Cancelled' WHEN '4IRT' THEN '4IRT - Returned'
    WHEN '3PRS' THEN '3PRS - Ready to Send' WHEN '3PS' THEN '3PS - Sent' WHEN '3PRT' THEN '3PRT - Returned'
    WHEN '3PRA' THEN '3PRA - Ready for Approval' WHEN '3PPR' THEN '3PPR - Partial Receipt' WHEN '3PI' THEN '3PI - In Progress'
    WHEN '3PCR' THEN '3PCR - Completed Receipt' WHEN '3PCO' THEN '3PCO - Closed'
    ELSE i.invoice_status END AS `Invoice Status`,
  i.modified AS `Last Modified`,
  CASE BINARY i.po_status
    WHEN '4II' THEN '4II - In Progress' WHEN '4IR' THEN '4IR - Ready for Approval' WHEN '4IA' THEN '4IA - Approved for Payment'
    WHEN '4IP' THEN '4IP - Paid' WHEN '4IC' THEN '4IC - Cancelled' WHEN '4IRT' THEN '4IRT - Returned'
    WHEN '3PRS' THEN '3PRS - Ready to Send' WHEN '3PS' THEN '3PS - Sent' WHEN '3PRT' THEN '3PRT - Returned'
    WHEN '3PRA' THEN '3PRA - Ready for Approval' WHEN '3PPR' THEN '3PPR - Partial Receipt' WHEN '3PI' THEN '3PI - In Progress'
    WHEN '3PCR' THEN '3PCR - Completed Receipt' WHEN '3PCO' THEN '3PCO - Closed'
    ELSE i.po_status END AS `PO Status`,
  i.po_date AS `PO Date`,
  i.po_cost AS `PO Cost`,
  -- decided by the contract END DATE alone: a DGS contract row with no end date still reads "Open Market"
  IF(i.contract_end_date IS NULL, 'Open Market', 'Release') AS `PO Type`,
  i.contract_end_date AS `Contract End Date`,
  i.contract_dollar_limit AS `Contract Dollar Limit`,
  i.contract_amount_spent AS `Contract Amount Spent`
FROM invoices i
-- the legacy leaves the order undefined; this order is chosen here so the result is stable
ORDER BY i.invoice_id, i.contract_release_nbr
