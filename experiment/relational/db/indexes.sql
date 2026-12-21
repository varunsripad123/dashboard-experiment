-- Keys and indexes, as a real Fineract database has them. The generated table definitions carry none.
ALTER TABLE m_office ADD PRIMARY KEY (id);
ALTER TABLE m_staff ADD PRIMARY KEY (id), ADD INDEX (office_id);
ALTER TABLE m_client ADD PRIMARY KEY (id), ADD INDEX (office_id);
ALTER TABLE m_group ADD PRIMARY KEY (id), ADD INDEX (office_id);
ALTER TABLE m_group_client ADD INDEX (group_id), ADD INDEX (client_id);
ALTER TABLE m_product_loan ADD PRIMARY KEY (id);
ALTER TABLE m_loan ADD PRIMARY KEY (id), ADD INDEX (client_id), ADD INDEX (group_id), ADD INDEX (loan_officer_id), ADD INDEX (product_id);
ALTER TABLE m_loan_arrears_aging ADD PRIMARY KEY (loan_id);
ALTER TABLE m_loan_paid_in_advance ADD PRIMARY KEY (loan_id);
ALTER TABLE m_loan_repayment_schedule ADD PRIMARY KEY (id), ADD INDEX (loan_id), ADD INDEX (duedate);
ALTER TABLE m_loan_transaction ADD PRIMARY KEY (id), ADD INDEX (loan_id), ADD INDEX (office_id), ADD INDEX (transaction_date);
