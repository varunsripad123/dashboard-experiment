-- DGS receipt queue: DGS receipts not yet approved, and other receipts changed in the last ${receiptWindowDays} days,
-- each with the last approver (highest step) on its approval path.
-- Parameter: ${receiptWindowDays} (whole number of days, default 365)
WITH
status_labels AS (  -- the legacy "more descriptive" names for receipt status codes
  SELECT '5CA' AS code, '5CA - Approved' AS label
  UNION ALL SELECT '5CR',  '5CR - Ready for Approval'
  UNION ALL SELECT '5CRT', '5CRT - Returned'
  UNION ALL SELECT '5CI',  '5CI - In Progress'
),
receipts AS (  -- every receipt with every step of its approval path, numbered from the last step backwards
  SELECT
    r.RECEIPT_ID         AS receipt_id,
    r.PO_NBR             AS po_nbr,
    r.RELEASE_NBR        AS release_nbr,
    r.CURRENT_HDR_STATUS AS status,
    r.RECEIPT_OWNER_ID   AS owner,
    r.SHORT_DESC         AS description,
    r.DEPT_NBR_PREFIX    AS agency,
    r.DATE_CREATED       AS created_date,
    r.DATE_LAST_UPDATED  AS modified_date,
    a.RECEIPT_APPROVER   AS approver,
    a.RECEIPT_APPROVER_TYPE AS approver_type,   -- only used to keep the row order stable
    a.PROXY_USER_ID      AS proxy_approver,
    a.RECEIPT_REQ_APP_DATE AS requested_date,
    loc.DESC_TEXT        AS unit,
    -- RANK, not ROW_NUMBER: approvers sharing the highest step all get 1, so each of them gets a row
    RANK() OVER (PARTITION BY a.RECEIPT_ID ORDER BY a.ORDER_SEQUENCE DESC) AS approval_nbr
  FROM RECEIPT_HEADER r
  -- inner joins: a receipt with no (or an unknown) location, or with no approval path, is dropped
  JOIN LOCATION loc ON loc.LOCATION_NBR = r.LOCATION_NBR
  JOIN RECEIPT_ROUTING a ON a.RECEIPT_ID = r.RECEIPT_ID
),
queue AS (
  SELECT *
  FROM receipts
  WHERE approval_nbr = 1          -- the highest step only, whether or not that step has been approved yet
    AND agency = 'DGS'
    AND (
      status IN ('5CR', '5CRT', '5CI')   -- not yet approved: always shown
      -- anything else (approved, unknown code, no status) only when changed strictly after
      -- midnight at the start of the day N days ago; no last-updated date means not shown
      OR modified_date > CURDATE() - INTERVAL ${receiptWindowDays} DAY
    )
)
SELECT
  -- The legacy swaps status codes for their labels in EVERY text column, not just Receipt Status:
  -- a cell that is exactly a code (same case, no extra spaces) is replaced, whatever column it is in.
  COALESCE(l_id.label,    q.receipt_id)     AS `Receipt ID`,
  COALESCE(l_po.label,    q.po_nbr)         AS `PO Number`,
  q.release_nbr                             AS `Release Number`,
  COALESCE(l_st.label,    q.status)         AS `Receipt Status`,
  COALESCE(l_ag.label,    q.agency)         AS `Agency`,
  COALESCE(l_unit.label,  q.unit)           AS `Business Unit`,
  COALESCE(l_desc.label,  q.description)    AS `Description`,
  q.created_date                            AS `Date Created`,
  COALESCE(l_own.label,   q.owner)          AS `Owner`,
  COALESCE(l_app.label,   q.approver)       AS `Approver`,
  COALESCE(l_proxy.label, q.proxy_approver) AS `Proxy Approver`,
  q.requested_date                          AS `Date Requested`
FROM queue q
LEFT JOIN status_labels l_id    ON BINARY l_id.code    = BINARY q.receipt_id
LEFT JOIN status_labels l_po    ON BINARY l_po.code    = BINARY q.po_nbr
LEFT JOIN status_labels l_st    ON BINARY l_st.code    = BINARY q.status
LEFT JOIN status_labels l_ag    ON BINARY l_ag.code    = BINARY q.agency
LEFT JOIN status_labels l_unit  ON BINARY l_unit.code  = BINARY q.unit
LEFT JOIN status_labels l_desc  ON BINARY l_desc.code  = BINARY q.description
LEFT JOIN status_labels l_own   ON BINARY l_own.code   = BINARY q.owner
LEFT JOIN status_labels l_app   ON BINARY l_app.code   = BINARY q.approver
LEFT JOIN status_labels l_proxy ON BINARY l_proxy.code = BINARY q.proxy_approver
-- the legacy has no defined order; this one is chosen to be stable
ORDER BY q.receipt_id, q.approver, q.approver_type
