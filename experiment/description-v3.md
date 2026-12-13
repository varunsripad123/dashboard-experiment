REPORT: Aging Summary

DATA
- Loans: active loans only. Closed loans and loans not yet approved are left out.
- Currencies: only currencies on the bank's configured currency list. A loan in a currency not on that list is left out entirely.
- Overdue information: each loan may have one overdue record holding the date it first became overdue, the principal overdue and the interest overdue.

RULES
- Days overdue = days from the date the loan first became overdue until today.
- Each loan falls in exactly one bucket, decided only by its overdue date:
  1. On Schedule : no overdue record, or blank overdue date, or 0 days overdue, or overdue date in the future
  2. 0 - 30      : 1 to 30 days
  3. 30 - 60     : 31 to 60 days
  4. 60 - 90     : 61 to 90 days
  5. 90 - 180    : 91 to 180 days
  6. 180 - 360   : 181 to 360 days
  7. > 360       : 361 days or more
- A loan in On Schedule still has its overdue amounts added into that row.
- For each currency and bucket: count the loans, and total the original principal, original interest, principal paid, interest paid, principal overdue and interest overdue.

LAYOUT
- One section per configured currency that has at least one active loan in the chosen offices.
- Every section shows all seven buckets, in the order above. A bucket with no loans shows 0 loans and 0 for every amount.
- Columns, with exactly these headers, in this order: currency, Days In Arrears, No Of Loans, Original Principal, Original Interest, Principal Paid, Interest Paid, Principal Overdue, Interest Overdue.
- The currency column shows the currency name (for example "US Dollar"), not its code.
- Order: by currency code (EUR before USD), then by bucket in the order above.

ACCESS
- The report covers loans of clients in the chosen office and the offices under it.
- The user can pick one currency or all currencies.
