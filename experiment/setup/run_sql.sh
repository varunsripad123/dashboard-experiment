#!/bin/bash
# Runs a report query with the date fixed at 2026-12-01, so results do not change from day to day.
# Usage: run_sql.sh <sql file> <officeId> <currencyId> <userHierarchy>
#   currencyId: a code such as USD, or -1 for all.   userHierarchy: '.' for head office, '.2.' for Branch North.
set -e
SQL=$(sed -e "s/\${officeId}/$2/g" -e "s/\${currencyId}/$3/g" -e "s/\${currentUserHierarchy}/$4/g" "$1")
printf "SET timestamp = UNIX_TIMESTAMP('2026-12-01 12:00:00');\n%s;\n" "$SQL" |
  docker exec -i fineract-exp mariadb -uroot -pexp --batch "${DB:-fineract_exp}"
