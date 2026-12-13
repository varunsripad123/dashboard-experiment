-- Aging Summary (Arrears in Months)
-- Parameters: ${officeId}, ${currencyId} (a code, or -1 for all), ${currentUserHierarchy}
WITH
buckets AS (  -- one line per bucket: label, days overdue from, days overdue to
  SELECT 'On Schedule' AS label, -999999 AS from_days, 0 AS to_days UNION ALL
  SELECT '0 - 30', 1, 30 UNION ALL
  SELECT '30 - 60', 31, 60 UNION ALL
  SELECT '60 - 90', 61, 90 UNION ALL
  SELECT '90 - 120', 91, 120 UNION ALL
  SELECT '120 - 180', 121, 180 UNION ALL
  SELECT '180 - 360', 181, 360 UNION ALL
  SELECT '> 360', 361, 999999
),
loans AS (  -- active loans in the chosen office and the offices under it, as far as the user may see
  SELECT
    ml.id,
    ml.currency_code,
    -- no overdue record or a blank date counts as 0 days
    DATEDIFF(CURDATE(), IFNULL(laa.overdue_since_date_derived, CURDATE())) AS days_overdue,
    ml.principal_disbursed_derived AS principal,
    ml.interest_charged_derived AS interest,
    ml.principal_repaid_derived AS principal_paid,
    ml.interest_repaid_derived AS interest_paid,
    laa.principal_overdue_derived AS principal_overdue,
    laa.interest_overdue_derived AS interest_overdue
  FROM m_office chosen
  JOIN m_office o ON o.hierarchy LIKE CONCAT(chosen.hierarchy, '%')
                 AND o.hierarchy LIKE CONCAT('${currentUserHierarchy}', '%')
  JOIN m_client mc ON mc.office_id = o.id
  JOIN m_loan ml ON ml.client_id = mc.id
  LEFT JOIN m_loan_arrears_aging laa ON laa.loan_id = ml.id
  WHERE chosen.id = ${officeId}
    AND ml.loan_status_id = 300
    AND (ml.currency_code = '${currencyId}' OR '-1' = '${currencyId}')
),
currencies AS (  -- every currency with at least one loan above; one that is not configured is marked
  SELECT DISTINCT l.currency_code AS code, IFNULL(cur.name, CONCAT(l.currency_code, ' (NOT CONFIGURED)')) AS name
  FROM loans l
  LEFT JOIN m_organisation_currency cur ON cur.code = l.currency_code
),
totals AS (
  SELECT
    l.currency_code,
    b.label,
    COUNT(*) AS loans,
    SUM(l.principal) AS principal,
    SUM(l.interest) AS interest,
    SUM(l.principal_paid) AS principal_paid,
    SUM(l.interest_paid) AS interest_paid,
    SUM(l.principal_overdue) AS principal_overdue,
    SUM(l.interest_overdue) AS interest_overdue,
    SUM(IFNULL(l.principal_overdue, 0) + IFNULL(l.interest_overdue, 0)) AS total_overdue
  FROM loans l
  JOIN buckets b ON l.days_overdue BETWEEN b.from_days AND b.to_days
  GROUP BY l.currency_code, b.label
)
SELECT
  c.name AS `currency`,
  b.label AS `Days In Arrears`,
  IFNULL(t.loans, 0) AS `No Of Loans`,
  IFNULL(t.principal, 0.0) AS `Original Principal`,
  IFNULL(t.interest, 0.0) AS `Original Interest`,
  IFNULL(t.principal_paid, 0.0) AS `Principal Paid`,
  IFNULL(t.interest_paid, 0.0) AS `Interest Paid`,
  IFNULL(t.principal_overdue, 0.0) AS `Principal Overdue`,
  IFNULL(t.interest_overdue, 0.0) AS `Interest Overdue`,
  IFNULL(t.total_overdue, 0.0) AS `Total Overdue`
FROM currencies c
CROSS JOIN buckets b
LEFT JOIN totals t ON t.currency_code = c.code AND t.label = b.label
ORDER BY c.code, b.from_days
