-- GENERATED from spec aging-summary-arrears-in-months version 1.3 by compile.py. Do not edit by hand.
SELECT 'ml.currency_code' AS field, ml.currency_code AS unknown_value, COUNT(*) AS rows_affected, 'show_and_flag' AS handling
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
      AND lk.code IS NULL
    GROUP BY ml.currency_code
    ORDER BY ml.currency_code
