WITH loans AS (
  SELECT
    ml.currency_code AS currency_code,
    CASE
      WHEN laa.loan_id IS NULL
           OR laa.overdue_since_date_derived IS NULL
           OR DATEDIFF(CURDATE(), laa.overdue_since_date_derived) < 0 THEN 1
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 30 THEN 2
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 60 THEN 3
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 90 THEN 4
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 180 THEN 5
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 360 THEN 6
      ELSE 7
    END AS pid,
    ml.principal_disbursed_derived AS principal,
    ml.interest_charged_derived AS interest,
    ml.principal_repaid_derived AS prin_paid,
    ml.interest_repaid_derived AS int_paid,
    laa.principal_overdue_derived AS prin_overdue,
    laa.interest_overdue_derived AS int_overdue
  FROM m_office mo
  INNER JOIN m_office ounder
          ON ounder.hierarchy LIKE CONCAT(mo.hierarchy, '%')
         AND ounder.hierarchy LIKE CONCAT('${currentUserHierarchy}', '%')
  INNER JOIN m_client mc ON mc.office_id = ounder.id
  INNER JOIN m_loan ml ON ml.client_id = mc.id
  LEFT JOIN m_loan_arrears_aging laa ON laa.loan_id = ml.id
  WHERE mo.id = ${officeId}
    AND ml.loan_status_id = 300
    AND (ml.currency_code = '${currencyId}' OR '-1' = '${currencyId}')
),
periods AS (
  SELECT 1 AS pid, 'On Schedule' AS period_no
  UNION ALL SELECT 2, '0 - 30'
  UNION ALL SELECT 3, '30 - 60'
  UNION ALL SELECT 4, '60 - 90'
  UNION ALL SELECT 5, '90 - 180'
  UNION ALL SELECT 6, '180 - 360'
  UNION ALL SELECT 7, '> 360'
),
curs AS (
  SELECT DISTINCT l.currency_code AS code, IFNULL(moc.name, l.currency_code) AS currency_name
  FROM loans l
  LEFT JOIN m_organisation_currency moc ON moc.code = l.currency_code
)
SELECT
  curs.currency_name AS `Currency`,
  periods.period_no AS `Days In Arrears`,
  COUNT(l.pid) AS `No Of Loans`,
  IFNULL(SUM(IFNULL(l.principal, 0)), 0) AS `Original Principal`,
  IFNULL(SUM(IFNULL(l.interest, 0)), 0) AS `Original Interest`,
  IFNULL(SUM(IFNULL(l.prin_paid, 0)), 0) AS `Principal Paid`,
  IFNULL(SUM(IFNULL(l.int_paid, 0)), 0) AS `Interest Paid`,
  IFNULL(SUM(IFNULL(l.prin_overdue, 0)), 0) AS `Principal Overdue`,
  IFNULL(SUM(IFNULL(l.int_overdue, 0)), 0) AS `Interest Overdue`
FROM curs
CROSS JOIN periods
LEFT JOIN loans l ON l.currency_code = curs.code AND l.pid = periods.pid
GROUP BY curs.code, curs.currency_name, periods.pid, periods.period_no
ORDER BY curs.currency_name, curs.code, periods.pid
