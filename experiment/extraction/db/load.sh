#!/bin/bash
# Loads the legacy tables and made-up data into the test database container as database `citibuy`.
# Usage: ./load.sh [YYYY-MM-DD]    the date is "today" for the data (default 2026-12-01)
set -e
cd "$(dirname "$0")"
python3 make_data.py "${1:-2026-12-01}" | docker exec -i fineract-exp mariadb -uroot -pexp
docker exec -i fineract-exp mariadb -uroot -pexp --batch -e "SELECT 'invoices' t, COUNT(*) n FROM citibuy.INVOICE_HDR UNION ALL SELECT 'purchase orders', COUNT(*) FROM citibuy.PO_HEADER UNION ALL SELECT 'contracts', COUNT(*) FROM citibuy.BLANKET_CONTROL UNION ALL SELECT 'receipts', COUNT(*) FROM citibuy.RECEIPT_HEADER UNION ALL SELECT 'approval steps', COUNT(*) FROM citibuy.RECEIPT_ROUTING"
