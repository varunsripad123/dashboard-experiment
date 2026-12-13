#!/bin/bash
# Adds what the Portfolio at Risk report needs to both test databases. Run once, after start_db.sh and data2.sql.
set -e
cd "$(dirname "$0")"
for db in fineract_exp fineract_exp2; do
  docker exec -i fineract-exp mariadb -uroot -pexp "$db" < par_extension.sql
  echo "added to $db"
done
