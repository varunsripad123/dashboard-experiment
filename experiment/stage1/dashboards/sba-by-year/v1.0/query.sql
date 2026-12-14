-- SBA 7(a) loans by approval fiscal year. Every measure below is a shared definition from measures.json.
SELECT
  l.approval_fy AS `Fiscal Year`,
  {{loans}}             AS `Loans Approved`,
  {{gross_approved}}    AS `Amount Approved`,
  {{sba_guaranteed}}    AS `Amount Guaranteed`,
  {{disbursed_loans}}   AS `Loans Disbursed`,
  {{charged_off_loans}} AS `Loans Charged Off`,
  {{charge_off_amount}} AS `Amount Charged Off`,
  {{charge_off_rate}}   AS `Charge-off Rate %`
FROM sba_7a_loans l
LEFT JOIN sba_loan_status s ON s.code = l.loan_status   -- a status code not in the table still counts as a loan, but not as disbursed
WHERE l.approval_fy BETWEEN ${fromFiscalYear} AND ${toFiscalYear}
GROUP BY l.approval_fy
ORDER BY l.approval_fy
