-- GENERATED from spec aging-summary-arrears-in-months version 1.3 by compile.py. Do not edit by hand.
SELECT
  IF(g.grp_known = 1, g.grp_name, CONCAT(g.grp_code, ' (NOT CONFIGURED)')) AS `currency`,
  b.label AS `Days In Arrears`,
  IFNULL(a.c1, 0) AS `No Of Loans`,
  IFNULL(a.c2, 0.0) AS `Original Principal`,
  IFNULL(a.c3, 0.0) AS `Original Interest`,
  IFNULL(a.c4, 0.0) AS `Principal Paid`,
  IFNULL(a.c5, 0.0) AS `Interest Paid`,
  IFNULL(a.c6, 0.0) AS `Principal Overdue`,
  IFNULL(a.c7, 0.0) AS `Interest Overdue`,
  IFNULL(a.c8, 0.0) AS `Total Overdue`
FROM (
    SELECT DISTINCT ml.currency_code AS grp_code, lk.name AS grp_name, (lk.code IS NOT NULL) AS grp_known
    FROM m_loan ml
    INNER JOIN m_client mc ON mc.id = ml.client_id
    LEFT JOIN m_loan_arrears_aging laa ON laa.loan_id = ml.id
    INNER JOIN m_office scope_office ON scope_office.id = mc.office_id
    INNER JOIN m_office scope_top ON scope_top.id = ${officeId}
    LEFT JOIN m_organisation_currency lk ON lk.code = ml.currency_code
    WHERE scope_office.hierarchy LIKE CONCAT(scope_top.hierarchy, '%')
      AND scope_office.hierarchy LIKE CONCAT('${currentUserHierarchy}', '%')
      AND ml.loan_status_id = 300
      AND (ml.currency_code = '${currencyId}' OR '-1' = '${currencyId}')
) g
CROSS JOIN (
    SELECT 1 AS pid, 'On Schedule' AS label UNION ALL
    SELECT 2 AS pid, '0 - 30' AS label UNION ALL
    SELECT 3 AS pid, '30 - 60' AS label UNION ALL
    SELECT 4 AS pid, '60 - 90' AS label UNION ALL
    SELECT 5 AS pid, '90 - 120' AS label UNION ALL
    SELECT 6 AS pid, '120 - 180' AS label UNION ALL
    SELECT 7 AS pid, '180 - 360' AS label UNION ALL
    SELECT 8 AS pid, '> 360' AS label
) b
LEFT JOIN (
  SELECT d.grp_code, d.pid,
    COUNT(*) AS c1,
    SUM(d.c2) AS c2,
    SUM(d.c3) AS c3,
    SUM(d.c4) AS c4,
    SUM(d.c5) AS c5,
    SUM(d.c6) AS c6,
    SUM(d.c7) AS c7,
    SUM(d.c8) AS c8
  FROM (
    SELECT ml.currency_code AS grp_code,
      CASE
        WHEN DATEDIFF(CURDATE(), IFNULL(laa.overdue_since_date_derived, CURDATE())) <= 0 THEN 1
        WHEN DATEDIFF(CURDATE(), IFNULL(laa.overdue_since_date_derived, CURDATE())) <= 30 THEN 2
        WHEN DATEDIFF(CURDATE(), IFNULL(laa.overdue_since_date_derived, CURDATE())) <= 60 THEN 3
        WHEN DATEDIFF(CURDATE(), IFNULL(laa.overdue_since_date_derived, CURDATE())) <= 90 THEN 4
        WHEN DATEDIFF(CURDATE(), IFNULL(laa.overdue_since_date_derived, CURDATE())) <= 120 THEN 5
        WHEN DATEDIFF(CURDATE(), IFNULL(laa.overdue_since_date_derived, CURDATE())) <= 180 THEN 6
        WHEN DATEDIFF(CURDATE(), IFNULL(laa.overdue_since_date_derived, CURDATE())) <= 360 THEN 7
        ELSE 8
      END AS pid,
      ml.principal_disbursed_derived AS c2,
      ml.interest_charged_derived AS c3,
      ml.principal_repaid_derived AS c4,
      ml.interest_repaid_derived AS c5,
      laa.principal_overdue_derived AS c6,
      laa.interest_overdue_derived AS c7,
      IFNULL(laa.principal_overdue_derived, 0) + IFNULL(laa.interest_overdue_derived, 0) AS c8
    FROM m_loan ml
    INNER JOIN m_client mc ON mc.id = ml.client_id
    LEFT JOIN m_loan_arrears_aging laa ON laa.loan_id = ml.id
    INNER JOIN m_office scope_office ON scope_office.id = mc.office_id
    INNER JOIN m_office scope_top ON scope_top.id = ${officeId}
    WHERE scope_office.hierarchy LIKE CONCAT(scope_top.hierarchy, '%')
      AND scope_office.hierarchy LIKE CONCAT('${currentUserHierarchy}', '%')
      AND ml.loan_status_id = 300
      AND (ml.currency_code = '${currencyId}' OR '-1' = '${currencyId}')
  ) d
  GROUP BY d.grp_code, d.pid
) a ON a.grp_code = g.grp_code AND a.pid = b.pid
ORDER BY g.grp_code, b.pid
