SELECT
  t.currency AS `Currency`,
  t.arrears_group AS `Days In Arrears`,
  COUNT(*) AS `No Of Loans`,
  SUM(t.principal_disbursed) AS `Original Principal`,
  SUM(t.interest_charged) AS `Original Interest`,
  SUM(t.principal_repaid) AS `Principal Paid`,
  SUM(t.interest_repaid) AS `Interest Paid`,
  SUM(t.principal_overdue) AS `Principal Overdue`,
  SUM(t.interest_overdue) AS `Interest Overdue`
FROM (
  SELECT
    l.currency_code AS currency_code,
    COALESCE(cur.name, l.currency_code) AS currency,
    CASE
      WHEN laa.overdue_since_date_derived IS NULL THEN 0
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 30 THEN 1
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 60 THEN 2
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 90 THEN 3
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 180 THEN 4
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 360 THEN 5
      ELSE 6
    END AS group_no,
    CASE
      WHEN laa.overdue_since_date_derived IS NULL THEN 'On Schedule'
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 30 THEN '0 - 30'
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 60 THEN '30 - 60'
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 90 THEN '60 - 90'
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 180 THEN '90 - 180'
      WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 360 THEN '180 - 360'
      ELSE '> 360'
    END AS arrears_group,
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
  JOIN m_loan l ON l.client_id = c.id
  LEFT JOIN m_organisation_currency cur ON cur.code = l.currency_code
  LEFT JOIN m_loan_arrears_aging laa ON laa.loan_id = l.id
  WHERE o.id = ${officeId}
    AND l.loan_status_id = 300
    AND (l.currency_code = '${currencyId}' OR '-1' = '${currencyId}')
) t
GROUP BY t.currency_code, t.currency, t.group_no, t.arrears_group
ORDER BY t.currency, t.currency_code, t.group_no
