-- Extra columns and tables that the Portfolio at Risk report reads, added on top of schema.sql.
-- Column and table names match Fineract. Values are made up, derived from each loan's id so they repeat exactly.
-- Run on a database that already has schema.sql and its loans loaded (see add_par.sh).
ALTER TABLE m_loan
  ADD COLUMN principal_outstanding_derived DECIMAL(19,6), ADD COLUMN interest_outstanding_derived DECIMAL(19,6),
  ADD COLUMN fee_charges_outstanding_derived DECIMAL(19,6), ADD COLUMN penalty_charges_outstanding_derived DECIMAL(19,6),
  ADD COLUMN product_id BIGINT, ADD COLUMN loan_officer_id BIGINT, ADD COLUMN fund_id BIGINT, ADD COLUMN loanpurpose_cv_id INT;
ALTER TABLE m_loan_arrears_aging
  ADD COLUMN fee_charges_overdue_derived DECIMAL(19,6), ADD COLUMN penalty_charges_overdue_derived DECIMAL(19,6);
CREATE TABLE m_currency (code VARCHAR(3) PRIMARY KEY, display_symbol VARCHAR(10));
CREATE TABLE m_staff (id BIGINT PRIMARY KEY);
CREATE TABLE m_fund (id BIGINT PRIMARY KEY);
CREATE TABLE m_code_value (id INT PRIMARY KEY);
CREATE TABLE m_product_loan (id BIGINT PRIMARY KEY);
-- PAR-DATA (everything above this line is structure only; the test harness uses it for empty databases)
INSERT INTO m_currency VALUES ('USD','$'), ('EUR',NULL), ('KES','KSh');   -- EUR has no symbol; GBP and CHF are not listed
INSERT INTO m_staff VALUES (1),(2),(3);
INSERT INTO m_fund VALUES (1),(2);
INSERT INTO m_code_value VALUES (10),(11);
INSERT INTO m_product_loan VALUES (1),(2),(3);
UPDATE m_loan SET
  principal_outstanding_derived = GREATEST(principal_disbursed_derived - IFNULL(principal_repaid_derived, 0), 0),
  interest_outstanding_derived = GREATEST(interest_charged_derived - IFNULL(interest_repaid_derived, 0), 0),
  fee_charges_outstanding_derived = IF(id MOD 11 = 0, NULL, (id MOD 7) * 25),
  penalty_charges_outstanding_derived = (id MOD 5) * 10,
  product_id = 1 + id MOD 3,
  loan_officer_id = IF(id MOD 4 = 0, NULL, 1 + id MOD 3),
  fund_id = IF(id MOD 5 = 0, NULL, 1 + id MOD 2),
  loanpurpose_cv_id = IF(id MOD 3 = 0, NULL, 10 + id MOD 2);
UPDATE m_loan_arrears_aging SET
  fee_charges_overdue_derived = (loan_id MOD 4) * 15,
  penalty_charges_overdue_derived = IF(loan_id MOD 13 = 0, NULL, (loan_id MOD 3) * 20);
