# Catalog

Everything you may pick is on this page. Today is 2026-09-30 (the date of the data).

## Datasets and their measures

All four datasets are the same loans, counted by a different date. Pick the dataset by which date the request is about.

### approvals
Loans counted by the date SBA approved them. One row per approved loan. Use it for anything about lending done in a period, and for how the loans approved in a period turned out later.

- `approvals.loans`: Number of loans approved
- `approvals.gross_approved`: Total loan amount approved, in dollars
- `approvals.sba_guaranteed`: Part of the approved amount that SBA guarantees, in dollars
- `approvals.disbursed_loans`: Loans whose status is marked as disbursed in the status table: paid in full, charged off, or still open
- `approvals.charged_off_loans`: Of the loans approved, how many have since been charged off
- `approvals.charge_off_amount`: Of the loans approved, the total balance since charged off, in dollars
- `approvals.charge_off_rate`: Loans charged off as a percentage of loans disbursed; blank when none were disbursed
- `approvals.avg_loan_size`: Average approved amount per loan, in dollars
- `approvals.guaranteed_share`: SBA-guaranteed amount as a percentage of the approved amount
- `approvals.loss_rate_dollars`: Amount charged off as a percentage of the amount approved (a dollar rate, not a count rate)
- `approvals.paid_in_full_loans`: Of the loans approved, how many are now paid in full
- `approvals.cancelled_loans`: Of the loans approved, how many were cancelled
- `approvals.jobs_supported`: Total jobs supported, as reported on the loans
- `approvals.avg_interest_rate`: Average initial interest rate, in percent
- `approvals.avg_term_months`: Average loan term, in months
- `approvals.lenders`: Number of different lenders

### disbursements
Loans counted by the date of their first disbursement. Only loans that have a first disbursement date.

- `disbursements.loans_first_disbursed`: Number of loans first disbursed
- `disbursements.first_disbursed_loan_amount`: Approved amount of the loans first disbursed, in dollars (the data has no disbursed-dollar figure)
- `disbursements.avg_days_to_disburse`: Average days from approval to first disbursement

### payoffs
Loans counted by the date they were paid in full. Only loans that have a paid-in-full date.

- `payoffs.loans_paid_off`: Number of loans paid in full
- `payoffs.paid_off_loan_amount`: Approved amount of the loans paid in full, in dollars
- `payoffs.avg_months_to_payoff`: Average months from approval to being paid in full

### charge_offs
Loans counted by the date they were charged off. Only loans that have a charge-off date. Use it for losses that happened in a period, whenever the loans were approved.

- `charge_offs.loans_charged_off`: Number of loans charged off
- `charge_offs.amount_charged_off`: Total balance charged off, in dollars
- `charge_offs.avg_charge_off`: Average balance charged off per charged-off loan, in dollars
- `charge_offs.avg_months_to_charge_off`: Average months from approval to charge-off
- `charge_offs.share_of_original_lost`: Amount charged off as a percentage of what those loans were approved for

## Fields

Every field works with every dataset. A field marked "group only" can go in group_by but not in filters.

- `project_state`: State where the business is located. This is what "state" means when nothing else is said. Values: the state codes listed below.
- `borrower_state`: State in the borrower's mailing address. Values: the state codes listed below.
- `lender_state`: State where the lender is based. Values: the state codes listed below.
- `district_office`: SBA district office for the loan. Values: see the list below.
- `project_county`: County where the business is located. Group only.
- `lender`: Name of the lender. Can be filtered only to the 30 largest lenders listed. Values: see the list below.
- `industry_sector`: Broad industry group (NAICS sector). Values: see the list below.
- `industry`: Detailed industry (NAICS description), over 1,000 values. Group only.
- `is_franchise`: Whether the business is a franchise. Values: `Y` (yes), `N` (no)
- `franchise_name`: Franchise brand. Group only.
- `business_type`: Legal form of the business. Values: `CORPORATION`, `INDIVIDUAL`, `PARTNERSHIP`
- `business_age`: Age of the business as recorded on the loan. The categories overlap because the form changed over the years. Values: see the list below.
- `processing_method`: SBA programme or delivery method the loan went through. Values: see the list below.
- `loan_status`: Current status of the loan. Values: `P I F` (paid in full), `CHGOFF` (charged off), `CANCLD` (cancelled), `COMMIT` (approved, not yet disbursed), `EXEMPT` (disbursed and still open)
- `rate_type`: Fixed or variable interest rate. Values: `F` (fixed), `V` (variable)
- `revolver`: Whether the loan is a revolving line of credit (no = term loan). Values: `Y` (yes), `N` (no)
- `collateral`: Whether the loan has collateral. Values: `Y` (yes), `N` (no)
- `sold_secondary`: Whether the loan was sold on the secondary market. Only "yes" is recorded reliably. Values: `Y` (yes)
- `loan_size_band`: Approved amount, in bands. Values: `1. up to $50k`, `2. $50k to $150k`, `3. $150k to $350k`, `4. $350k to $1M`, `5. $1M to $2M`, `6. over $2M`
- `term_band`: Loan term, in bands. Values: `1. up to 5 years`, `2. 5 to 10 years`, `3. 10 to 20 years`, `4. over 20 years`
- `fiscal_year`: SBA fiscal year of the dataset's date (FY2021 is 1 Oct 2020 to 30 Sep 2021). Group only.
- `calendar_year`: Calendar year of the dataset's date. Group only.
- `quarter`: Calendar quarter of the dataset's date, like 2024-Q1. Group only.
- `month`: Month of the dataset's date, like 2024-03. Group only.

### State codes (for project_state, borrower_state, lender_state)

AK, AL, AR, AS, AZ, CA, CO, CT, DC, DE, FL, FM, GA, GU, HI, IA, ID, IL, IN, Istanbul, KS, KY, LA, MA, MD, ME, MH, MI, MN, MO, MP, MS, MT, NC, ND, NE, NH, NJ, NM, NV, NY, OH, OK, ON, OR, PA, PR, RI, SC, SD, TN, TX, UT, VA, VI, VT, WA, WI, WV, WY

### Values of district_office

- `ALABAMA DISTRICT OFFICE`
- `ALASKA DISTRICT OFFICE`
- `ARIZONA DISTRICT OFFICE`
- `ARKANSAS DISTRICT OFFICE`
- `BALTIMORE DISTRICT OFFICE`
- `BOISE DISTRICT OFFICE`
- `BUFFALO DISTRICT OFFICE`
- `COLORADO DISTRICT OFFICE`
- `COLUMBUS DISTRICT OFFICE`
- `CONNECTICUT DISTRICT OFFICE`
- `DALLAS / FT WORTH DISTRICT OFFICE`
- `DELAWARE DISTRICT OFFICE`
- `DES MOINES DISTRICT OFFICE`
- `EL PASO DISTRICT OFFICE`
- `FRESNO DISTRICT OFFICE`
- `GEORGIA DISTRICT OFFICE`
- `HAWAII DISTRICT OFFICE`
- `HOUSTON DISTRICT OFFICE`
- `ILLINOIS DISTRICT OFFICE`
- `INDIANA DISTRICT OFFICE`
- `KANSAS CITY DISTRICT OFFICE`
- `KENTUCKY DISTRICT OFFICE`
- `LOS ANGELES DISTRICT OFFICE`
- `LOUISIANA DISTRICT OFFICE`
- `LOWER RIO GRANDE VALLEY DISTRICT OFFICE`
- `LUBBOCK DISTRICT OFFICE`
- `MAINE DISTRICT OFFICE`
- `MASSACHUSETTS DISTRICT OFFICE`
- `MICHIGAN DISTRICT OFFICE`
- `MINNESOTA DISTRICT OFFICE`
- `MISSISSIPPI DISTRICT OFFICE`
- `MONTANA DISTRICT OFFICE`
- `NEBRASKA DISTRICT OFFICE`
- `NEVADA DISTRICT OFFICE`
- `NEW HAMPSHIRE DISTRICT OFFICE`
- `NEW JERSEY DISTRICT OFFICE`
- `NEW MEXICO DISTRICT OFFICE`
- `NEW YORK DISTRICT OFFICE`
- `NORTH CAROLINA DISTRICT OFFICE`
- `NORTH DAKOTA DISTRICT OFFICE`
- `NORTH FLORIDA DISTRICT OFFICE`
- `OKLAHOMA DISTRICT OFFICE`
- `PHILADELPHIA DISTRICT OFFICE`
- `PITTSBURGH DISTRICT OFFICE`
- `PORTLAND DISTRICT OFFICE`
- `PUERTO RICO AND USVI DISTRICT OFFICE`
- `RHODE ISLAND DISTRICT OFFICE`
- `RICHMOND DISTRICT OFFICE`
- `SACRAMENTO DISTRICT OFFICE`
- `SAN ANTONIO DISTRICT OFFICE`
- `SAN DIEGO DISTRICT OFFICE`
- `SAN FRANCISCO DISTRICT OFFICE`
- `SANTA ANA DISTRICT OFFICE`
- `SEATTLE DISTRICT OFFICE`
- `SOUTH CAROLINA DISTRICT OFFICE`
- `SOUTH DAKOTA DISTRICT OFFICE`
- `SOUTH FLORIDA DISTRICT OFFICE`
- `ST. LOUIS DISTRICT OFFICE`
- `SYRACUSE DISTRICT OFFICE`
- `TENNESSEE DISTRICT OFFICE`
- `UTAH DISTRICT OFFICE`
- `VERMONT DISTRICT OFFICE`
- `WASHINGTON DISTRICT OFFICE`
- `WEST VIRGINIA DISTRICT OFFICE`
- `WICHITA DISTRICT OFFICE`
- `WISCONSIN DISTRICT OFFICE`
- `WYOMING DISTRICT OFFICE`

### Values of lender

- `The Huntington National Bank`
- `Wells Fargo Bank National Association`
- `U.S. Bank, National Association`
- `JPMorgan Chase Bank, National Association`
- `TD Bank, National Association`
- `Manufacturers and Traders Trust Company`
- `PNC Bank, National Association`
- `Live Oak Banking Company`
- `Northeast Bank`
- `Newtek Bank, National Association`
- `Celtic Bank Corporation`
- `BayFirst National Bank`
- `KeyBank National Association`
- `Readycap Lending, LLC`
- `Columbia Bank`
- `Zions Bancorporation, National Association`
- `Eastern Bank`
- `Truist Bank`
- `Bank of Hope`
- `Newtek Small Business Finance, LLC`
- `Fifth Third Bank`
- `United Midwest Savings Bank National Association`
- `Bank of America, National Association`
- `Byline Bank`
- `Santander Bank, National Association`
- `VelocitySBA, LLC`
- `Citizens Bank, National Association`
- `Beacon Bank and Trust`
- `First Financial Bank`
- `Enterprise Bank & Trust`

### Values of industry_sector

- `Accommodation and Food Services`
- `Administrative and Support and Waste Management Services`
- `Agriculture, Forestry, Fishing and Hunting`
- `Arts, Entertainment, and Recreation`
- `Construction`
- `Educational Services`
- `Finance and Insurance`
- `Health Care and Social Assistance`
- `Information`
- `Management of Companies and Enterprises`
- `Manufacturing`
- `Mining, Quarrying, and Oil and Gas Extraction`
- `Other Services (except Public Administration)`
- `Professional, Scientific, and Technical Services`
- `Public Administration`
- `Real Estate and Rental and Leasing`
- `Retail Trade`
- `Transportation and Warehousing`
- `Utilities`
- `Wholesale Trade`

### Values of business_age

- `Change of Ownership`
- `Existing or more than 2 years old`
- `Existing, 5 or more years`
- `Less than 3 years old but at least 2`
- `Less than 4 years old but at least 3`
- `Less than 5 years old but at least 4`
- `New Business or 2 years or less`
- `New, Less than 1 Year old`
- `Startup, Loan Funds will Open Business`
- `Unanswered`

### Values of processing_method

- `SBA Express Program`
- `Preferred Lenders Program`
- `7a General`
- `Small Loan Advantage Initiative`
- `Community Advantage Initiative`
- `Patriot Express Loans`
- `Community Express`
- `Working Capital CAPLine`
- `Rural Loan Initiative`
- `International Trade Loans`
- `Certified Lenders Program`
- `Gulf Opportunity Pilot Loan Program`
- `Export Express`
- `7a with EWCP`
- `Preferred Lenders with EWCP`
- `Contract CAPLine`
- `Seasonal CAPLine`
- `Builders CAPLine`
- `7(a) WCP`
- `Dealer Floor Plan Loans`
- `Community Advantage Recovery Loan`
- `Preferred Lenders with WCP`
- `Small Asset Base Line of Credit (CAPLine)`
- `PLP MARC`
- `Community Advantage International Trade`
- `MARC 7a General`
- `Export Import Harmonization  (EXIM)`
- `Community Advantage RLOC`
- `Certified Lenders Program with EWCP`
- `SBA Express Bridge Loan`
