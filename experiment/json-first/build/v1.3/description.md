REPORT: Aging Summary (Arrears in Months)
Version 1.3. Owner: loan-portfolio-team.
Generated from the JSON spec. To change the report, change the spec, not this text.

DATA
- One row of data per loan (table m_loan).
- Always has a matching record in m_client.
- May have a matching record in m_loan_arrears_aging.
- Filter: active loans only (ml.loan_status_id = 300).
- Filter: one currency, or all (ml.currency_code = the currencyId parameter, or everything when it is -1).

DATA CONTRACT
- ml.currency_code must be one of the values in m_organisation_currency.code.
- A value not on that list: the rows are shown in their own section marked (NOT CONFIGURED), and listed in the data-quality warning.

RULES
- Days = days from laa.overdue_since_date_derived until today. A missing record or blank date counts as today (0 days).
- Each row falls in exactly one bucket (Days In Arrears):
  1. On Schedule: 0 days or fewer (includes blank and future dates)
  2. 0 - 30: 1 to 30 days
  3. 30 - 60: 31 to 60 days
  4. 60 - 90: 61 to 90 days
  5. 90 - 120: 91 to 120 days
  6. 120 - 180: 121 to 180 days
  7. 180 - 360: 181 to 360 days
  8. > 360: 361 days or more
- Amounts are added up for whichever bucket the row falls in, including the first one.

LAYOUT
- One section per currency that has at least one row in scope, ordered by its code, showing its name.
- Every section shows all buckets in the order above; an empty bucket shows zeros.
- Columns, in this order: currency, Days In Arrears, No Of Loans, Original Principal, Original Interest, Principal Paid, Interest Paid, Principal Overdue, Interest Overdue, Total Overdue.
  - No Of Loans: number of loans
  - Original Principal: total of ml.principal_disbursed_derived
  - Original Interest: total of ml.interest_charged_derived
  - Principal Paid: total of ml.principal_repaid_derived
  - Interest Paid: total of ml.interest_repaid_derived
  - Principal Overdue: total of laa.principal_overdue_derived
  - Interest Overdue: total of laa.interest_overdue_derived
  - Total Overdue: total of laa.principal_overdue_derived plus laa.interest_overdue_derived (a blank amount counts as 0)

ACCESS
- Covers the office given by officeId and the offices under it,
  limited to offices under the user's own office path (currentUserHierarchy).

ACCEPTANCE EXAMPLES
- a loan exactly 30 days overdue is in 0 - 30, and 31 days is in 30 - 60
- no overdue record, blank date, 0 days and a future date all count as On Schedule, and keep their overdue amounts
- closed loans are left out
- a loan in a currency that is not configured is shown in its own section and flagged
- a loan 120 days overdue is in 90 - 120, and 121 days is in 120 - 180
- Total Overdue is principal overdue plus interest overdue
