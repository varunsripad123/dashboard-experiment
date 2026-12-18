#!/bin/bash
# Loads the public SBA 7(a) loan files (see rill-trial/download_data.sh) into database `sba_wide`,
# with more columns than the `sba` database the stage 1 dashboards use. The `sba` database is not touched.
set -e
cd "$(dirname "$0")/../.."
DATA=rill-trial/project/data
M="docker exec -i fineract-exp mariadb -uroot -pexp --local-infile=1"
$M <<'SQL'
DROP DATABASE IF EXISTS sba_wide; CREATE DATABASE sba_wide; USE sba_wide;
CREATE TABLE loans (
  approval_date DATE, approval_fy INT, first_disbursement_date DATE, paid_in_full_date DATE, charge_off_date DATE,
  project_state VARCHAR(10), borrower_state VARCHAR(10), lender_state VARCHAR(10), project_county VARCHAR(80),
  district_office VARCHAR(80), lender VARCHAR(200), processing_method VARCHAR(100),
  naics_code VARCHAR(10), industry VARCHAR(200), industry_sector VARCHAR(80),
  franchise_name VARCHAR(200), is_franchise CHAR(1),
  business_type VARCHAR(50), business_age VARCHAR(80),
  loan_status VARCHAR(20) COLLATE utf8mb4_bin, rate_type CHAR(1), revolver CHAR(1), collateral CHAR(1), sold_secondary CHAR(1),
  interest_rate DOUBLE, term_months INT, jobs_supported INT,
  gross_approval DOUBLE, sba_guaranteed DOUBLE, charge_off_amount DOUBLE,
  loan_size_band VARCHAR(30), term_band VARCHAR(30),
  KEY (approval_date), KEY (charge_off_date), KEY (paid_in_full_date), KEY (first_disbursement_date));
-- Same five status codes as stage1/schemas/sba.sql.
CREATE TABLE loan_status (code VARCHAR(20) COLLATE utf8mb4_bin PRIMARY KEY, label VARCHAR(60), is_disbursed TINYINT);
INSERT INTO loan_status VALUES ('P I F','Paid in full',1),('CHGOFF','Charged off',1),('EXEMPT','Disbursed, status withheld',1),('COMMIT','Undisbursed',0),('CANCLD','Cancelled',0);
-- NAICS sectors (first two digits of the industry code), U.S. Census Bureau names.
CREATE TABLE naics_sector (prefix CHAR(2) PRIMARY KEY, sector VARCHAR(80));
INSERT INTO naics_sector VALUES ('11','Agriculture, Forestry, Fishing and Hunting'),('21','Mining, Quarrying, and Oil and Gas Extraction'),('22','Utilities'),('23','Construction'),
 ('31','Manufacturing'),('32','Manufacturing'),('33','Manufacturing'),('42','Wholesale Trade'),('44','Retail Trade'),('45','Retail Trade'),
 ('48','Transportation and Warehousing'),('49','Transportation and Warehousing'),('51','Information'),('52','Finance and Insurance'),
 ('53','Real Estate and Rental and Leasing'),('54','Professional, Scientific, and Technical Services'),('55','Management of Companies and Enterprises'),
 ('56','Administrative and Support and Waste Management Services'),('61','Educational Services'),('62','Health Care and Social Assistance'),
 ('71','Arts, Entertainment, and Recreation'),('72','Accommodation and Food Services'),('81','Other Services (except Public Administration)'),('92','Public Administration');
SQL
for f in $DATA/FOIA_7a_*.csv; do
  docker cp "$f" fineract-exp:/tmp/sba.csv
  $M sba_wide -e "LOAD DATA LOCAL INFILE '/tmp/sba.csv' INTO TABLE loans CHARACTER SET utf8mb4
    FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '\"' ESCAPED BY '' LINES TERMINATED BY '\n' IGNORE 1 LINES
    (@AsOfDate,@Program,@LocationID,@BorrName,@BorrStreet,@BorrCity,@BorrState,@BorrZip,@BankName,@BankFDICNumber,@BankNCUANumber,@BankStreet,@BankCity,@BankState,@BankZip,@GrossApproval,@SBAGuaranteedApproval,@ApprovalDate,@ApprovalFY,@FirstDisbursementDate,@ProcessingMethod,@InitialInterestRate,@FixedorVariableInterestInd,@TermInMonths,@NaicsCode,@NaicsDescription,@FranchiseCode,@FranchiseName,@ProjectCounty,@ProjectState,@SBADistrictOffice,@CongressionalDistrict,@BusinessType,@BusinessAge,@LoanStatus,@PaidInFullDate,@ChargeOffDate,@GrossChargeOffAmount,@RevolverStatus,@JobsSupported,@CollateralInd,@SoldSecMrktInd)
    SET approval_date=@ApprovalDate, approval_fy=@ApprovalFY, first_disbursement_date=NULLIF(@FirstDisbursementDate,''),
        paid_in_full_date=NULLIF(@PaidInFullDate,''), charge_off_date=NULLIF(@ChargeOffDate,''),
        project_state=@ProjectState, borrower_state=@BorrState, lender_state=@BankState, project_county=@ProjectCounty,
        district_office=@SBADistrictOffice, lender=@BankName, processing_method=@ProcessingMethod,
        naics_code=@NaicsCode, industry=@NaicsDescription, franchise_name=@FranchiseName, is_franchise=IF(@FranchiseName='','N','Y'),
        business_type=@BusinessType, business_age=@BusinessAge, loan_status=@LoanStatus,
        rate_type=@FixedorVariableInterestInd, revolver=@RevolverStatus, collateral=@CollateralInd, sold_secondary=TRIM(TRAILING '\r' FROM @SoldSecMrktInd),
        interest_rate=NULLIF(@InitialInterestRate,''), term_months=NULLIF(@TermInMonths,''), jobs_supported=NULLIF(@JobsSupported,''),
        gross_approval=@GrossApproval, sba_guaranteed=@SBAGuaranteedApproval, charge_off_amount=NULLIF(@GrossChargeOffAmount,'');"
done
docker exec fineract-exp rm -f /tmp/sba.csv
$M sba_wide <<'SQL'
UPDATE loans l LEFT JOIN naics_sector n ON n.prefix = LEFT(l.naics_code, 2)
SET l.industry_sector = COALESCE(n.sector, 'Not recorded'),
    l.loan_size_band = CASE WHEN gross_approval <= 50000 THEN '1. up to $50k' WHEN gross_approval <= 150000 THEN '2. $50k to $150k'
                            WHEN gross_approval <= 350000 THEN '3. $150k to $350k' WHEN gross_approval <= 1000000 THEN '4. $350k to $1M'
                            WHEN gross_approval <= 2000000 THEN '5. $1M to $2M' ELSE '6. over $2M' END,
    l.term_band = CASE WHEN term_months IS NULL THEN 'Not recorded' WHEN term_months <= 60 THEN '1. up to 5 years' WHEN term_months <= 120 THEN '2. 5 to 10 years'
                       WHEN term_months <= 240 THEN '3. 10 to 20 years' ELSE '4. over 20 years' END;
SQL
$M sba_wide --batch -e "SELECT COUNT(*) loans, ROUND(SUM(gross_approval),2) approved, ROUND(SUM(charge_off_amount),2) charged_off FROM loans;"
