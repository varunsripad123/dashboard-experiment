WITH buckets AS (
    SELECT 1 AS bucket_id, 'On Schedule' AS bucket_label
    UNION ALL SELECT 2, '0 - 30'
    UNION ALL SELECT 3, '30 - 60'
    UNION ALL SELECT 4, '60 - 90'
    UNION ALL SELECT 5, '90 - 180'
    UNION ALL SELECT 6, '180 - 360'
    UNION ALL SELECT 7, '> 360'
),
scoped_loans AS (
    SELECT
        l.id AS loan_id,
        l.currency_code AS currency_code,
        COALESCE(l.principal_disbursed_derived, 0) AS original_principal,
        COALESCE(l.interest_charged_derived, 0) AS original_interest,
        COALESCE(l.principal_repaid_derived, 0) AS principal_paid,
        COALESCE(l.interest_repaid_derived, 0) AS interest_paid,
        COALESCE(laa.principal_overdue_derived, 0) AS principal_overdue,
        COALESCE(laa.interest_overdue_derived, 0) AS interest_overdue,
        CASE
            WHEN laa.overdue_since_date_derived IS NULL THEN 1
            WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 0 THEN 1
            WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 30 THEN 2
            WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 60 THEN 3
            WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 90 THEN 4
            WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 180 THEN 5
            WHEN DATEDIFF(CURDATE(), laa.overdue_since_date_derived) <= 360 THEN 6
            ELSE 7
        END AS bucket_id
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
      AND (l.currency_code = '${currencyId}' OR '-1' = '${currencyId}')
),
currencies AS (
    SELECT cur.code AS code, cur.name AS name
    FROM m_organisation_currency cur
    WHERE EXISTS (SELECT 1 FROM scoped_loans sl WHERE sl.currency_code = cur.code)
)
SELECT
    cu.name AS `currency`,
    b.bucket_label AS `Days In Arrears`,
    COUNT(sl.loan_id) AS `No Of Loans`,
    COALESCE(SUM(sl.original_principal), 0) AS `Original Principal`,
    COALESCE(SUM(sl.original_interest), 0) AS `Original Interest`,
    COALESCE(SUM(sl.principal_paid), 0) AS `Principal Paid`,
    COALESCE(SUM(sl.interest_paid), 0) AS `Interest Paid`,
    COALESCE(SUM(sl.principal_overdue), 0) AS `Principal Overdue`,
    COALESCE(SUM(sl.interest_overdue), 0) AS `Interest Overdue`
FROM currencies cu
CROSS JOIN buckets b
LEFT JOIN scoped_loans sl
    ON sl.currency_code = cu.code
   AND sl.bucket_id = b.bucket_id
GROUP BY cu.code, cu.name, b.bucket_id, b.bucket_label
ORDER BY cu.code, b.bucket_id
