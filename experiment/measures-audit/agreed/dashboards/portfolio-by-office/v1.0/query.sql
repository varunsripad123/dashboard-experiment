-- Loan portfolio by office. Active loans only. Every number comes from the shared measures file.
SELECT
  o.name AS `Office`,
  l.currency_code AS `Currency`,
  {{active_loans}} AS `Active Loans`,
  {{borrowers}} AS `Borrowers`,
  {{amount_approved}} AS `Amount Approved`,
  {{amount_disbursed}} AS `Amount Disbursed`,
  {{principal_outstanding}} AS `Principal Outstanding`,
  {{loans_in_arrears}} AS `Loans in Arrears`,
  {{principal_overdue}} AS `Principal Overdue`,
  {{overdue_share}} AS `Overdue Share %`,
  {{balance_at_risk_28}} AS `Balance at Risk (28 days)`,
  {{par_28}} AS `Portfolio at Risk % (28 days)`
FROM m_loan l
LEFT JOIN m_client c ON c.id = l.client_id
LEFT JOIN m_group g ON g.id = l.group_id
JOIN m_office o ON o.id = COALESCE(c.office_id, g.office_id)
LEFT JOIN m_loan_arrears_aging a ON a.loan_id = l.id
WHERE l.loan_status_id = 300
GROUP BY o.name, l.currency_code
ORDER BY o.name, l.currency_code
