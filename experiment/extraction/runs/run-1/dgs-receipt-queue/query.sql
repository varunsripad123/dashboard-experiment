-- DGS receipt queue: receipts not yet approved, and other receipts changed in the last ${receiptWindowDays} days,
-- each with the approver(s) at the last step of its approval path.
WITH
receipts AS (
  SELECT
    r.RECEIPT_ID         AS receipt_id,
    r.PO_NBR             AS po_nbr,
    r.RELEASE_NBR        AS release_nbr,
    r.CURRENT_HDR_STATUS AS status,
    r.DEPT_NBR_PREFIX    AS agency,
    loc.DESC_TEXT        AS unit,
    r.SHORT_DESC         AS description,
    r.DATE_CREATED       AS created_date,
    r.DATE_LAST_UPDATED  AS modified_date,
    r.RECEIPT_OWNER_ID   AS owner,
    a.RECEIPT_APPROVER   AS approver,
    a.PROXY_USER_ID      AS proxy_approver,
    a.RECEIPT_REQ_APP_DATE  AS requested_date,
    a.RECEIPT_APPROVER_TYPE AS approver_type,   -- only used to give the rows a stable order
    -- 1 for the routing rows with the highest ORDER_SEQUENCE of the receipt. RANK, not ROW_NUMBER:
    -- several approvers sharing the highest sequence all get 1 and all appear.
    -- Whether a step has an approval date plays no part.
    RANK() OVER (PARTITION BY a.RECEIPT_ID ORDER BY a.ORDER_SEQUENCE DESC) AS approval_nbr
  FROM RECEIPT_HEADER r
  -- a receipt whose location is not found, or that has no approval path, is left out
  JOIN LOCATION loc ON loc.LOCATION_NBR = r.LOCATION_NBR
  JOIN RECEIPT_ROUTING a ON a.RECEIPT_ID = r.RECEIPT_ID
),
queue AS (
  SELECT *
  FROM receipts
  WHERE approval_nbr = 1
    AND agency = 'DGS'
    -- ready (5CR), returned (5CRT) and in progress (5CI) are always kept. Anything else (approved 5CA, an unknown
    -- code, no status) is kept only if changed after midnight at the start of the day that many days ago.
    AND (status IN ('5CR', '5CRT', '5CI')
         OR modified_date > CURDATE() - INTERVAL ${receiptWindowDays} DAY)
)
-- The legacy program swaps receipt status codes for longer labels in EVERY text column, not only the status
-- column, and only when the whole cell is exactly the code (same capitals, no extra spaces).
-- So the same swap is written out for each text column below. BINARY makes the match exact.
-- (Agency is always DGS at this point, so it can never be a status code.)
SELECT
  CASE BINARY q.receipt_id
    WHEN '5CA' THEN '5CA - Approved' WHEN '5CR' THEN '5CR - Ready for Approval'
    WHEN '5CRT' THEN '5CRT - Returned' WHEN '5CI' THEN '5CI - In Progress'
    ELSE q.receipt_id END AS `Receipt ID`,
  CASE BINARY q.po_nbr
    WHEN '5CA' THEN '5CA - Approved' WHEN '5CR' THEN '5CR - Ready for Approval'
    WHEN '5CRT' THEN '5CRT - Returned' WHEN '5CI' THEN '5CI - In Progress'
    ELSE q.po_nbr END AS `PO Number`,
  q.release_nbr AS `Release Number`,
  CASE BINARY q.status
    WHEN '5CA' THEN '5CA - Approved' WHEN '5CR' THEN '5CR - Ready for Approval'
    WHEN '5CRT' THEN '5CRT - Returned' WHEN '5CI' THEN '5CI - In Progress'
    ELSE q.status END AS `Receipt Status`,
  q.agency AS `Agency`,
  CASE BINARY q.unit
    WHEN '5CA' THEN '5CA - Approved' WHEN '5CR' THEN '5CR - Ready for Approval'
    WHEN '5CRT' THEN '5CRT - Returned' WHEN '5CI' THEN '5CI - In Progress'
    ELSE q.unit END AS `Business Unit`,
  CASE BINARY q.description
    WHEN '5CA' THEN '5CA - Approved' WHEN '5CR' THEN '5CR - Ready for Approval'
    WHEN '5CRT' THEN '5CRT - Returned' WHEN '5CI' THEN '5CI - In Progress'
    ELSE q.description END AS `Description`,
  q.created_date AS `Date Created`,
  CASE BINARY q.owner
    WHEN '5CA' THEN '5CA - Approved' WHEN '5CR' THEN '5CR - Ready for Approval'
    WHEN '5CRT' THEN '5CRT - Returned' WHEN '5CI' THEN '5CI - In Progress'
    ELSE q.owner END AS `Owner`,
  CASE BINARY q.approver
    WHEN '5CA' THEN '5CA - Approved' WHEN '5CR' THEN '5CR - Ready for Approval'
    WHEN '5CRT' THEN '5CRT - Returned' WHEN '5CI' THEN '5CI - In Progress'
    ELSE q.approver END AS `Approver`,
  CASE BINARY q.proxy_approver
    WHEN '5CA' THEN '5CA - Approved' WHEN '5CR' THEN '5CR - Ready for Approval'
    WHEN '5CRT' THEN '5CRT - Returned' WHEN '5CI' THEN '5CI - In Progress'
    ELSE q.proxy_approver END AS `Proxy Approver`,
  q.requested_date AS `Date Requested`
FROM queue q
-- the legacy leaves the order undefined; this order is chosen here so the result is stable
ORDER BY q.receipt_id, q.approver, q.approver_type
