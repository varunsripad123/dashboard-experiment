-- SBA 7(a) loans, the columns the dashboards use. Loaded from the public files by setup/load_sba.sh.
CREATE TABLE sba_7a_loans (
  approval_date DATE, approval_fy INT, project_state VARCHAR(10), borrower_state VARCHAR(10), lender VARCHAR(200), processing_method VARCHAR(100),
  business_type VARCHAR(50), gross_approval DOUBLE, sba_guaranteed DOUBLE, loan_status VARCHAR(20) COLLATE utf8mb4_bin,
  charge_off_date DATE, charge_off_amount DOUBLE, KEY (approval_fy), KEY (project_state));
-- Status codes are compared exactly: 'chgoff' is not 'CHGOFF'.
-- The five status codes in SBA's data dictionary.
CREATE TABLE sba_loan_status (code VARCHAR(20) COLLATE utf8mb4_bin PRIMARY KEY, label VARCHAR(60), is_disbursed TINYINT);
