-- Portfolio at Risk
-- Parameters: ${officeId}, ${currentUserHierarchy}, ${parType} (1 to 4), and five filters where -1 means all:
-- ${currencyId}, ${loanProductId}, ${loanOfficerId}, ${fundId}, ${loanPurposeId}
WITH
loans AS (  -- active loans in the chosen office and the offices under it, as far as the user may see
  SELECT
    l.currency_code,
    l.principal_outstanding_derived AS principal_outstanding,
    laa.principal_overdue_derived AS principal_overdue,
    l.interest_outstanding_derived AS interest_outstanding,
    laa.interest_overdue_derived AS interest_overdue,
    l.fee_charges_outstanding_derived AS fees_outstanding,
    laa.fee_charges_overdue_derived AS fees_overdue,
    l.penalty_charges_outstanding_derived AS penalties_outstanding,
    laa.penalty_charges_overdue_derived AS penalties_overdue
  FROM m_office chosen
  JOIN m_office o ON o.hierarchy LIKE CONCAT(chosen.hierarchy, '%')
                 AND o.hierarchy LIKE CONCAT('${currentUserHierarchy}', '%')
  JOIN m_client c ON c.office_id = o.id
  JOIN m_loan l ON l.client_id = c.id
  LEFT JOIN m_loan_arrears_aging laa ON laa.loan_id = l.id
  WHERE chosen.id = ${officeId}
    AND l.loan_status_id = 300
    AND (l.currency_code = '${currencyId}' OR '-1' = '${currencyId}')
    AND (l.product_id = '${loanProductId}' OR '-1' = '${loanProductId}')
    -- a loan with no officer, fund or purpose is matched by asking for -10
    AND (IFNULL(l.loan_officer_id, -10) = '${loanOfficerId}' OR '-1' = '${loanOfficerId}')
    AND (IFNULL(l.fund_id, -10) = ${fundId} OR -1 = ${fundId})
    AND (IFNULL(l.loanpurpose_cv_id, -10) = ${loanPurposeId} OR -1 = ${loanPurposeId})
),
totals AS (
  SELECT
    currency_code,
    SUM(principal_outstanding) AS principal_outstanding,
    SUM(principal_overdue) AS principal_overdue,
    SUM(interest_outstanding) AS interest_outstanding,
    SUM(interest_overdue) AS interest_overdue,
    SUM(fees_outstanding) AS fees_outstanding,
    SUM(fees_overdue) AS fees_overdue,
    SUM(penalties_outstanding) AS penalties_outstanding,
    SUM(penalties_overdue) AS penalties_overdue
  FROM loans
  GROUP BY currency_code
),
ratio AS (  -- what counts as "at risk" and as "outstanding" for each PAR type
  SELECT
    currency_code,
    CASE ${parType}
      WHEN 1 THEN principal_overdue
      WHEN 2 THEN principal_overdue + interest_overdue
      WHEN 3 THEN principal_overdue + interest_overdue + fees_overdue
      WHEN 4 THEN principal_overdue + interest_overdue + fees_overdue + penalties_overdue
    END AS at_risk,
    CASE ${parType}
      WHEN 1 THEN principal_outstanding
      WHEN 2 THEN principal_outstanding + interest_outstanding
      WHEN 3 THEN principal_outstanding + interest_outstanding + fees_outstanding
      -- as in the old report: type 4 adds penalties OVERDUE here, not penalties outstanding
      WHEN 4 THEN principal_outstanding + interest_outstanding + fees_outstanding + penalties_overdue
    END AS outstanding
  FROM totals
)
SELECT
  IFNULL(cur.display_symbol, t.currency_code) AS `Currency`,
  t.principal_outstanding AS `Principal Outstanding`,
  t.principal_overdue AS `Principal Overdue`,
  t.interest_outstanding AS `Interest Outstanding`,
  t.interest_overdue AS `Interest Overdue`,
  t.fees_outstanding AS `Fees Outstanding`,
  t.fees_overdue AS `Fees Overdue`,
  t.penalties_outstanding AS `Penalties Outstanding`,
  t.penalties_overdue AS `Penalties Overdue`,
  IF(${parType} IN (1, 2, 3, 4), CAST(ROUND((r.at_risk * 100) / r.outstanding, 2) AS CHAR), 'invalid PAR Type') AS `Portfolio at Risk %`
FROM totals t
JOIN ratio r ON r.currency_code = t.currency_code
LEFT JOIN m_currency cur ON cur.code = t.currency_code
ORDER BY t.currency_code
