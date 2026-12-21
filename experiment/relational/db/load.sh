#!/bin/bash
# Loads the made-up loan book into the local test database container (the one setup/start_db.sh starts).
# Table definitions are the ones measures-audit generated from Apache Fineract's schema (Apache License 2.0).
# Usage: db/load.sh [scale]      scale 25 (the default) gives about 10,000 loans
set -e
cd "$(dirname "$0")/.."
SCALE=${1:-25}
M="docker exec -i fineract-exp mariadb -uroot -pexp"
{ echo "DROP DATABASE IF EXISTS fin_rel; CREATE DATABASE fin_rel; USE fin_rel;"; cat ../measures-audit/db/schema.sql; python3 db/make_book.py "$SCALE"; cat db/indexes.sql; } | $M
$M -N -B fin_rel -e "SELECT CONCAT_WS(', ', CONCAT((SELECT COUNT(*) FROM m_office), ' offices'), CONCAT((SELECT COUNT(*) FROM m_staff), ' officers'), CONCAT((SELECT COUNT(*) FROM m_client), ' clients'), CONCAT((SELECT COUNT(*) FROM m_group), ' groups'), CONCAT((SELECT COUNT(*) FROM m_loan), ' loans'), CONCAT((SELECT COUNT(*) FROM m_loan_repayment_schedule), ' instalments'), CONCAT((SELECT COUNT(*) FROM m_loan_transaction), ' transactions'), CONCAT((SELECT COUNT(*) FROM m_loan_arrears_aging), ' loans in arrears'))"
