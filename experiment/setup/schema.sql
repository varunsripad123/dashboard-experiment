-- Minimal copy of the five Fineract tables the Aging Summary report reads.
-- Column names match Fineract; only the columns the report uses are included.
DROP DATABASE IF EXISTS fineract_exp;
CREATE DATABASE fineract_exp;
USE fineract_exp;

CREATE TABLE m_office (id BIGINT PRIMARY KEY, name VARCHAR(50), hierarchy VARCHAR(100));
CREATE TABLE m_client (id BIGINT PRIMARY KEY, office_id BIGINT NOT NULL);
CREATE TABLE m_organisation_currency (code VARCHAR(3) PRIMARY KEY, name VARCHAR(50));
CREATE TABLE m_loan (
  id BIGINT PRIMARY KEY, client_id BIGINT NOT NULL, currency_code VARCHAR(3) NOT NULL,
  loan_status_id SMALLINT NOT NULL,           -- 100 submitted, 300 active, 600 closed
  principal_disbursed_derived DECIMAL(19,6), interest_charged_derived DECIMAL(19,6),
  principal_repaid_derived DECIMAL(19,6), interest_repaid_derived DECIMAL(19,6));
CREATE TABLE m_loan_arrears_aging (
  loan_id BIGINT PRIMARY KEY, principal_overdue_derived DECIMAL(19,6),
  interest_overdue_derived DECIMAL(19,6), overdue_since_date_derived DATE);
