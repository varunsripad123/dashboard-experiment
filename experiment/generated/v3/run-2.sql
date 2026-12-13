WITH buckets AS (
    SELECT 1 AS bucket_id, 'On Schedule' AS bucket_name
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
        cur.code AS currency_code,
        cur.name AS currency_name,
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
    JOIN m_organisation_currency cur ON cur.code = l.currency_code
    LEFT JOIN m_loan_arrears_aging laa ON laa.loan_id = l.id
    WHERE o.id = ${officeId}
      AND (cur.code = '${currencyId}' OR '-1' = '${currencyId}')
),
currencies AS (
    SELECT DISTINCT currency_code, currency_name
    FROM scoped_loans
),
agg AS (
    SELECT
        currency_code,
        bucket_id,
        COUNT(*) AS loan_count,
        SUM(principal_disbursed) AS principal_disbursed,
        SUM(interest_charged) AS interest_charged,
        SUM(principal_repaid) AS principal_repaid,
        SUM(interest_repaid) AS interest_repaid,
        SUM(principal_overdue) AS principal_overdue,
        SUM(interest_overdue) AS interest_overdue
    FROM scoped_loans
    GROUP BY currency_code, bucket_id
)
SELECT
    cu.currency_name AS `currency`,
    b.bucket_name AS `Days In Arrears`,
    COALESCE(a.loan_count, 0) AS `No Of Loans`,
    COALESCE(a.principal_disbursed, 0) AS `Original Principal`,
    COALESCE(a.interest_charged, 0) AS `Original Interest`,
    COALESCE(a.principal_repaid, 0) AS `Principal Paid`,
    COALESCE(a.interest_repaid, 0) AS `Interest Paid`,
    COALESCE(a.principal_overdue, 0) AS `Principal Overdue`,
    COALESCE(a.interest_overdue, 0) AS `Interest Overdue`
FROM currencies cu
CROSS JOIN buckets b
LEFT JOIN agg a
    ON a.currency_code = cu.currency_code
   AND a.bucket_id = b.bucket_id
ORDER BY cu.currency_code, b.bucket_id
