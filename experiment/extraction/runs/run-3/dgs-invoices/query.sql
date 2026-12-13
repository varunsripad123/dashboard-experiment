-- DGS invoices: open invoices, and paid or cancelled ones changed in the last ${invoiceWindowDays} days,
-- raised against DGS purchase orders, with the DGS blanket contract of the purchase order where there is one.
-- Parameter: ${invoiceWindowDays} (whole number of days, default 365)
WITH
status_labels AS (  -- the legacy "more descriptive" names for invoice status codes and PO status codes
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
    inv.ID             AS id,
    inv.PO_NBR         AS po_nbr,
    inv.RELEASE_NBR    AS release_nbr,
    inv.VENDOR_NBR     AS vendor_id,      -- the vendor on the invoice, not the vendor on the purchase order
    ven.NAME           AS vendor_name,
    inv.INVOICE_NBR    AS invoice_nbr,
    inv.INVOICE_DATE   AS invoice_date,
    inv.INVOICE_AMT    AS amount,
    inv.INVOICE_STATUS AS status,
    inv.UPDATED_DATE   AS modified,
    po.CURRENT_HDR_STATUS AS po_status,
    po.PO_DATE         AS po_date,
    po.ACTUAL_COST     AS po_cost,
    con.BLANKET_END_DATE      AS contract_end_date,
    con.BLANKET_DOLLAR_LIMIT  AS contract_dollar_limit,
    con.BLANKET_DOLLAR_TODATE AS contract_amount_spent,
    con.RELEASE_NBR    AS contract_release_nbr   -- only used to keep the row order stable
  FROM INVOICE_HDR inv
  -- inner joins: an invoice whose vendor or purchase order (number + release) does not exist is dropped
  JOIN VENDOR ven ON ven.VENDOR_NBR = inv.VENDOR_NBR
  JOIN PO_HEADER po ON po.PO_NBR = inv.PO_NBR AND po.RELEASE_NBR = inv.RELEASE_NBR
  -- the contract is matched on PO number only (the release number is NOT compared) and only for agency DGS;
  -- several DGS contract rows for one PO number therefore repeat the invoice once per contract row
  LEFT JOIN BLANKET_CONTROL con ON con.PO_NBR = inv.PO_NBR AND con.DEPT_NBR_PRFX = 'DGS'
  WHERE po.DEPT_NBR_PREFIX_REF = 'DGS'   -- the purchase order's agency, not the invoice's
    AND (
      -- anything that is not paid/cancelled counts as open and is always shown (unknown codes included);
      -- an invoice with no status at all falls through to the date test
      inv.INVOICE_STATUS NOT IN ('4IP', '4IC')
      -- strictly after midnight at the start of the day N days ago; no modified date means not shown
      OR inv.UPDATED_DATE > CURDATE() - INTERVAL ${invoiceWindowDays} DAY
    )
)
SELECT
  -- The legacy swaps status codes for their labels in EVERY text column, not just the two status columns:
  -- a cell that is exactly a code (same case, no extra spaces) is replaced, whatever column it is in.
  COALESCE(l_id.label,   i.id)          AS `Invoice ID`,
  COALESCE(l_po.label,   i.po_nbr)      AS `PO Number`,
  i.release_nbr                         AS `Release Number`,
  COALESCE(l_vid.label,  i.vendor_id)   AS `Vendor ID`,
  COALESCE(l_vn.label,   i.vendor_name) AS `Vendor Name`,
  COALESCE(l_nbr.label,  i.invoice_nbr) AS `Invoice Number`,
  i.invoice_date                        AS `Invoice Date`,
  i.amount                              AS `Amount`,
  COALESCE(l_st.label,   i.status)      AS `Invoice Status`,
  i.modified                            AS `Last Modified`,
  COALESCE(l_pst.label,  i.po_status)   AS `PO Status`,
  i.po_date                             AS `PO Date`,
  i.po_cost                             AS `PO Cost`,
  -- decided by the contract END DATE: a matched contract with no end date still says Open Market
  IF(i.contract_end_date IS NULL, 'Open Market', 'Release') AS `PO Type`,
  i.contract_end_date                   AS `Contract End Date`,
  i.contract_dollar_limit               AS `Contract Dollar Limit`,
  i.contract_amount_spent               AS `Contract Amount Spent`
FROM invoices i
LEFT JOIN status_labels l_id  ON BINARY l_id.code  = BINARY i.id
LEFT JOIN status_labels l_po  ON BINARY l_po.code  = BINARY i.po_nbr
LEFT JOIN status_labels l_vid ON BINARY l_vid.code = BINARY i.vendor_id
LEFT JOIN status_labels l_vn  ON BINARY l_vn.code  = BINARY i.vendor_name
LEFT JOIN status_labels l_nbr ON BINARY l_nbr.code = BINARY i.invoice_nbr
LEFT JOIN status_labels l_st  ON BINARY l_st.code  = BINARY i.status
LEFT JOIN status_labels l_pst ON BINARY l_pst.code = BINARY i.po_status
-- the legacy has no defined order; this one is chosen to be stable
ORDER BY i.id, i.contract_release_nbr
