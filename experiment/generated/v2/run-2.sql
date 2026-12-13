WITH loans AS (
  SELECT
    l.id AS loan_id,
    l.currency_code,
    CASE
      WHEN laa.overdue_since_date_derived IS NULL THEN 1
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 0 THEN 1
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 30 THEN 2
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 60 THEN 3
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 90 THEN 4
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 180 THEN 5
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 360 THEN 6
      ELSE 7
    END AS bucket_id,
    l.principal_disbursed_derived,
    l.interest_charged_derived,
    l.principal_repaid_derived,
    l.interest_repaid_derived,
    laa.principal_overdue_derived,
    laa.interest_overdue_derived
  FROM m_office o
  JOIN m_office ounder
    ON ounder.hierarchy LIKE CONCAT(o.hierarchy, '%')
   AND ounder.hierarchy LIKE CONCAT('${currentUserHierarchy}', '%')
  JOIN m_client c ON c.office_id = ounder.id
  JOIN m_loan l ON l.client_id = c.id
  JOIN m_organisation_currency oc ON oc.code = l.currency_code
  LEFT JOIN m_loan_arrears_aging laa ON laa.loan_id = l.id
  WHERE o.id = ${officeId}
    AND l.loan_status_id = 300
    AND ('${currencyId}' = '-1' OR l.currency_code = '${currencyId}')
),
buckets AS (
  SELECT 1 AS bucket_id, 'On Schedule' AS label
  UNION ALL SELECT 2, '0 - 30'
  UNION ALL SELECT 3, '30 - 60'
  UNION ALL SELECT 4, '60 - 90'
  UNION ALL SELECT 5, '90 - 180'
  UNION ALL SELECT 6, '180 - 360'
  UNION ALL SELECT 7, '> 360'
)
SELECT
  cur.name AS `currency`,
  b.label AS `Days In Arrears`,
  COUNT(lo.loan_id) AS `No Of Loans`,
  COALESCE(SUM(lo.principal_disbursed_derived), 0) AS `Original Principal`,
  COALESCE(SUM(lo.interest_charged_derived), 0) AS `Original Interest`,
  COALESCE(SUM(lo.principal_repaid_derived), 0) AS `Principal Paid`,
  COALESCE(SUM(lo.interest_repaid_derived), 0) AS `Interest Paid`,
  COALESCE(SUM(lo.principal_overdue_derived), 0) AS `Principal Overdue`,
  COALESCE(SUM(lo.interest_overdue_derived), 0) AS `Interest Overdue`
FROM m_organisation_currency cur
CROSS JOIN buckets b
LEFT JOIN loans lo
  ON lo.currency_code = cur.code
 AND lo.bucket_id = b.bucket_id
WHERE cur.code IN (SELECT lx.currency_code FROM loans lx)
GROUP BY cur.code, cur.name, b.bucket_id, b.label
ORDER BY cur.code, b.bucket_id
