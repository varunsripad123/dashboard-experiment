#!/bin/bash
# Loads the public SBA 7(a) loan files (see rill-trial/download_data.sh) into the test database as database `sba`.
set -e
cd "$(dirname "$0")/.."
DATA=rill-trial/project/data
M="docker exec -i fineract-exp mariadb -uroot -pexp --local-infile=1"
{ echo "DROP DATABASE IF EXISTS sba; CREATE DATABASE sba; USE sba;"; cat stage1/schemas/sba.sql; } | $M
$M sba -e "INSERT INTO sba_loan_status VALUES ('P I F','Paid in full',1),('CHGOFF','Charged off',1),('EXEMPT','Disbursed, status withheld',1),('COMMIT','Undisbursed',0),('CANCLD','Cancelled',0);"
for f in $DATA/FOIA_7a_*.csv; do
  docker cp "$f" fineract-exp:/tmp/sba.csv
  $M sba -e "LOAD DATA LOCAL INFILE '/tmp/sba.csv' INTO TABLE sba_7a_loans CHARACTER SET utf8mb4
    FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '\"' ESCAPED BY '' LINES TERMINATED BY '\n' IGNORE 1 LINES
    (@AsOfDate,@Program,@LocationID,@BorrName,@BorrStreet,@BorrCity,@BorrState,@BorrZip,@BankName,@BankFDICNumber,@BankNCUANumber,@BankStreet,@BankCity,@BankState,@BankZip,@GrossApproval,@SBAGuaranteedApproval,@ApprovalDate,@ApprovalFY,@FirstDisbursementDate,@ProcessingMethod,@InitialInterestRate,@FixedorVariableInterestInd,@TermInMonths,@NaicsCode,@NaicsDescription,@FranchiseCode,@FranchiseName,@ProjectCounty,@ProjectState,@SBADistrictOffice,@CongressionalDistrict,@BusinessType,@BusinessAge,@LoanStatus,@PaidInFullDate,@ChargeOffDate,@GrossChargeOffAmount,@RevolverStatus,@JobsSupported,@CollateralInd,@SoldSecMrktInd)
    SET approval_date=@ApprovalDate, approval_fy=@ApprovalFY, project_state=@ProjectState, borrower_state=@BorrState, lender=@BankName, processing_method=@ProcessingMethod,
        business_type=@BusinessType, gross_approval=@GrossApproval, sba_guaranteed=@SBAGuaranteedApproval, loan_status=@LoanStatus,
        charge_off_date=NULLIF(@ChargeOffDate,''), charge_off_amount=NULLIF(@GrossChargeOffAmount,'');"
done
docker exec fineract-exp rm -f /tmp/sba.csv
$M sba --batch -e "SELECT COUNT(*) loans, ROUND(SUM(gross_approval),2) approved, ROUND(SUM(charge_off_amount),2) charged_off FROM sba_7a_loans; SELECT loan_status, COUNT(*) FROM sba_7a_loans GROUP BY 1;"
