-- DGS receipt queue: receipts not yet approved, and other receipts touched within the window,
-- each with the last step of its approval path
-- Parameter: ${receiptWindowDays} (whole number of days, default 365)
WITH
status_names AS (  -- receipt status labels
  SELECT '5CA' AS code, '5CA - Approved' AS label
  UNION ALL SELECT '5CR',  '5CR - Ready for Approval'
  UNION ALL SELECT '5CRT', '5CRT - Returned'
  UNION ALL SELECT '5CI',  '5CI - In Progress'
),
receipts AS (  -- every receipt that has a known location, once per step of its approval path
  SELECT
    r.RECEIPT_ID          AS receipt_id,
    r.PO_NBR              AS po_nbr,
    r.RELEASE_NBR         AS release_nbr,
    r.CURRENT_HDR_STATUS  AS status,
    r.RECEIPT_OWNER_ID    AS owner,
    r.SHORT_DESC          AS description,
    r.DEPT_NBR_PREFIX     AS agency,
    r.DATE_CREATED        AS created_date,
    r.DATE_LAST_UPDATED   AS modified_date,
    a.RECEIPT_APPROVER    AS approver,
    a.PROXY_USER_ID       AS proxy_approver,
    a.RECEIPT_REQ_APP_DATE AS requested_date,
    a.RECEIPT_APPROVER_TYPE AS approver_type,  -- only used to give the rows a stable order
    l.DESC_TEXT           AS unit,
    -- 1 for the step with the highest order number. RANK, not ROW_NUMBER: steps that share the
    -- highest order number are all 1, so such a receipt appears once for each of them.
    -- Approval dates play no part in picking the step.
    RANK() OVER (PARTITION BY a.RECEIPT_ID ORDER BY a.ORDER_SEQUENCE DESC) AS approval_nbr
  FROM RECEIPT_HEADER r
  -- a receipt whose location is missing or unknown, or that has no approval path, is left out
  JOIN LOCATION l ON r.LOCATION_NBR = l.LOCATION_NBR
  JOIN RECEIPT_ROUTING a ON r.RECEIPT_ID = a.RECEIPT_ID
)
SELECT
  -- The legacy swaps a receipt status code for its label in EVERY text column, not only the status
  -- column: any cell that is exactly one of the four codes (same case, no extra spaces) is replaced.
  IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY q.receipt_id), q.receipt_id)         AS `Receipt ID`,
  IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY q.po_nbr), q.po_nbr)                 AS `PO Number`,
  q.release_nbr                                                                                         AS `Release Number`,
  IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY q.status), q.status)                 AS `Receipt Status`,
  q.agency                                                                                              AS `Agency`,  -- always DGS, so never a status code
  IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY q.unit), q.unit)                     AS `Business Unit`,
  IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY q.description), q.description)       AS `Description`,
  q.created_date                                                                                        AS `Date Created`,
  IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY q.owner), q.owner)                   AS `Owner`,
  IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY q.approver), q.approver)             AS `Approver`,
  IFNULL((SELECT s.label FROM status_names s WHERE s.code = BINARY q.proxy_approver), q.proxy_approver) AS `Proxy Approver`,
  q.requested_date                                                                                      AS `Date Requested`
FROM receipts q
WHERE q.approval_nbr = 1
  AND q.agency = 'DGS'
  -- receipts waiting (5CR), returned (5CRT) or in progress (5CI) always stay. Anything else (approved,
  -- an unknown status, no status) stays only while its last update is after midnight at the start of
  -- the day that is ${receiptWindowDays} days before today. The test is on the receipt's last update,
  -- not on any approval date.
  AND (q.status IN ('5CR', '5CRT', '5CI')
       OR q.modified_date > CURDATE() - INTERVAL ${receiptWindowDays} DAY)
-- the legacy has no order; this one is chosen so the result is stable
ORDER BY q.receipt_id, q.approver, q.approver_type
