This report shows how late the bank's loans are.
It includes active loans only. Closed loans and loans not yet approved are left out.
It covers the loans of clients in the chosen office and the offices under it.
The user can pick one currency or all currencies.
Loans are grouped by currency, and then by how many days they are overdue:
On Schedule, 0 - 30, 30 - 60, 60 - 90, 90 - 180, 180 - 360, and more than 360 days.
Days overdue is counted from the date the loan first became overdue until today.
For each group the report shows:
- the currency
- the days-in-arrears group
- the number of loans
- the original principal and original interest
- the principal paid and interest paid
- the principal overdue and interest overdue
Rows are ordered by currency, then from the least overdue group to the most overdue.
The report has a section for each currency that is on the bank's configured
currency list and has at least one active loan in the chosen offices.
A loan in a currency that is not on that list is left out of the report entirely.
The currency is shown by its name (for example "US Dollar"), not its code.
A loan with no overdue record is On Schedule.
A loan whose overdue date is blank is On Schedule.
A loan that is 0 days overdue, or whose overdue date is in the future, is On Schedule.
1 to 30 days overdue is "0 - 30". 31 to 60 is "30 - 60". 61 to 90 is "60 - 90".
91 to 180 is "90 - 180". 181 to 360 is "180 - 360". 361 or more is "> 360".
The bucket only depends on the overdue date. A loan in On Schedule still has
its overdue amounts added into that row.
Every currency section always shows all seven buckets, in the order listed.
A bucket with no loans is shown with 0 loans and 0 for every amount.
The column headers are exactly: currency, Days In Arrears, No Of Loans,
Original Principal, Original Interest, Principal Paid, Interest Paid,
Principal Overdue, Interest Overdue.
Currency sections are ordered by currency code (EUR before USD).