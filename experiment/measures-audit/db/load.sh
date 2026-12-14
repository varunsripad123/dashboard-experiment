#!/bin/bash
# Loads the two made-up loan books into the local test database container (the one setup/start_db.sh starts).
# Usage: db/load.sh
set -e
cd "$(dirname "$0")/.."
for book in a b; do
  B=$(echo $book | tr a-z A-Z)
  { echo "DROP DATABASE IF EXISTS fin_audit_$book; CREATE DATABASE fin_audit_$book; USE fin_audit_$book;"; cat db/schema.sql; python3 db/make_data.py $B; } \
    | docker exec -i fineract-exp mariadb -uroot -pexp
  docker exec fineract-exp mariadb -uroot -pexp -N -B fin_audit_$book -e "SELECT 'book $B', (SELECT COUNT(*) FROM m_loan) loans, (SELECT COUNT(*) FROM m_loan WHERE loan_status_id=300) active, (SELECT COUNT(*) FROM m_loan_arrears_aging) arrears_rows, (SELECT COUNT(*) FROM m_loan_repayment_schedule) instalments, (SELECT COUNT(*) FROM m_loan_transaction) transactions"
done
