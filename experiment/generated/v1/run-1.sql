SELECT
  IFNULL(periods.currency_name, periods.currency_code) AS `Currency`,
  periods.period_no AS `Days In Arrears`,
  IFNULL(ars.loan_count, 0) AS `No Of Loans`,
  IFNULL(ars.principal, 0) AS `Original Principal`,
  IFNULL(ars.interest, 0) AS `Original Interest`,
  IFNULL(ars.principal_paid, 0) AS `Principal Paid`,
  IFNULL(ars.interest_paid, 0) AS `Interest Paid`,
  IFNULL(ars.principal_overdue, 0) AS `Principal Overdue`,
  IFNULL(ars.interest_overdue, 0) AS `Interest Overdue`
FROM (
  SELECT curs.currency_code, curs.currency_name, pers.period_no, pers.pid
  FROM (
    SELECT 'On Schedule' AS period_no, 1 AS pid
    UNION ALL SELECT '0 - 30', 2
    UNION ALL SELECT '30 - 60', 3
    UNION ALL SELECT '60 - 90', 4
    UNION ALL SELECT '90 - 180', 5
    UNION ALL SELECT '180 - 360', 6
    UNION ALL SELECT '> 360', 7
  ) pers
  CROSS JOIN (
    SELECT ml2.currency_code AS currency_code, MAX(moc.name) AS currency_name
    FROM m_office mo2
    INNER JOIN m_office ounder2
      ON ounder2.hierarchy LIKE CONCAT(mo2.hierarchy, '%')
     AND ounder2.hierarchy LIKE CONCAT('${currentUserHierarchy}', '%')
    INNER JOIN m_client mc2 ON mc2.office_id = ounder2.id
    INNER JOIN m_loan ml2 ON ml2.client_id = mc2.id
    LEFT JOIN m_organisation_currency moc ON moc.code = ml2.currency_code
    WHERE mo2.id = ${officeId}
      AND ml2.loan_status_id = 300
      AND (ml2.currency_code = '${currencyId}' OR '-1' = '${currencyId}')
    GROUP BY ml2.currency_code
  ) curs
) periods
LEFT JOIN (
  SELECT
    x.currency_code,
    x.pid,
    COUNT(*) AS loan_count,
    SUM(x.principal) AS principal,
    SUM(x.interest) AS interest,
    SUM(x.principal_paid) AS principal_paid,
    SUM(x.interest_paid) AS interest_paid,
    SUM(x.principal_overdue) AS principal_overdue,
    SUM(x.interest_overdue) AS interest_overdue
  FROM (
    SELECT
      ml.currency_code,
      CASE
        WHEN laa.overdue_since_date_derived IS NULL THEN 1
        WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) < 0 THEN 1
        WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 30 THEN 2
        WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 60 THEN 3
        WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 90 THEN 4
        WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 180 THEN 5
        WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 360 THEN 6
        ELSE 7
      END AS pid,
      IFNULL(ml.principal_disbursed_derived, 0) AS principal,
      IFNULL(ml.interest_charged_derived, 0) AS interest,
      IFNULL(ml.principal_repaid_derived, 0) AS principal_paid,
      IFNULL(ml.interest_repaid_derived, 0) AS interest_paid,
      IFNULL(laa.principal_overdue_derived, 0) AS principal_overdue,
      IFNULL(laa.interest_overdue_derived, 0) AS interest_overdue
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
  ) x
  GROUP BY x.currency_code, x.pid
) ars
  ON ars.currency_code = periods.currency_code
 AND ars.pid = periods.pid
ORDER BY IFNULL(periods.currency_name, periods.currency_code), periods.currency_code, periods.pid
