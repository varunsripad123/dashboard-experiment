WITH loans AS (
  SELECT
    l.id AS loan_id,
    l.currency_code AS currency_code,
    CASE
      WHEN laa.overdue_since_date_derived IS NULL THEN 1
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 0 THEN 1
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 30 THEN 2
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 60 THEN 3
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 90 THEN 4
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 180 THEN 5
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 360 THEN 6
      ELSE 7
    END AS bucket_no,
    COALESCE(l.principal_disbursed_derived, 0) AS principal_disbursed,
    COALESCE(l.interest_charged_derived, 0) AS interest_charged,
    COALESCE(l.principal_repaid_derived, 0) AS principal_repaid,
    COALESCE(l.interest_repaid_derived, 0) AS interest_repaid,
    COALESCE(laa.principal_overdue_derived, 0) AS principal_overdue,
    COALESCE(laa.interest_overdue_derived, 0) AS interest_overdue
  FROM m_office o
  JOIN m_office ounder
    ON ounder.hierarchy LIKE CONCAT(o.hierarchy, '%')
   AND ounder.hierarchy LIKE CONCAT('${currentUserHierarchy}', '%')
  JOIN m_client c ON c.office_id = ounder.id
  JOIN m_loan l ON l.client_id = c.id AND l.loan_status_id = 300
  JOIN m_organisation_currency oc ON oc.code = l.currency_code
  LEFT JOIN m_loan_arrears_aging laa ON laa.loan_id = l.id
  WHERE o.id = ${officeId}
    AND (l.currency_code = '${currencyId}' OR '-1' = '${currencyId}')
),
buckets AS (
  SELECT 1 AS bucket_no, 'On Schedule' AS label
  UNION ALL SELECT 2, '0 - 30'
  UNION ALL SELECT 3, '30 - 60'
  UNION ALL SELECT 4, '60 - 90'
  UNION ALL SELECT 5, '90 - 180'
  UNION ALL SELECT 6, '180 - 360'
  UNION ALL SELECT 7, '> 360'
),
loan_currencies AS (
  SELECT DISTINCT currency_code FROM loans
)
SELECT
  cur.name AS `currency`,
  b.label AS `Days In Arrears`,
  COUNT(ln.loan_id) AS `No Of Loans`,
  COALESCE(SUM(ln.principal_disbursed), 0) AS `Original Principal`,
  COALESCE(SUM(ln.interest_charged), 0) AS `Original Interest`,
  COALESCE(SUM(ln.principal_repaid), 0) AS `Principal Paid`,
  COALESCE(SUM(ln.interest_repaid), 0) AS `Interest Paid`,
  COALESCE(SUM(ln.principal_overdue), 0) AS `Principal Overdue`,
  COALESCE(SUM(ln.interest_overdue), 0) AS `Interest Overdue`
FROM loan_currencies lc
JOIN m_organisation_currency cur ON cur.code = lc.currency_code
CROSS JOIN buckets b
LEFT JOIN loans ln
  ON ln.currency_code = lc.currency_code
 AND ln.bucket_no = b.bucket_no
GROUP BY cur.code, cur.name, b.bucket_no, b.label
ORDER BY cur.code, b.bucket_no
