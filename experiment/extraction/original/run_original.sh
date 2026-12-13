#!/bin/bash
# Builds the container for the original program and runs it against the `citibuy` test database.
# Output: original/output/<dashboard>.<window>.csv
set -e
cd "$(dirname "$0")"
docker build -q -t dgs-original . >/dev/null 2>build.log || { tail -30 build.log; exit 1; }
docker network inspect dash-net >/dev/null 2>&1 || docker network create dash-net >/dev/null
docker network connect dash-net fineract-exp 2>/dev/null || true
docker exec -i fineract-exp mariadb -uroot -pexp -e "CREATE USER IF NOT EXISTS 'viewer'@'%' IDENTIFIED BY 'viewer'; GRANT SELECT ON citibuy.* TO 'viewer'@'%';"
mkdir -p output
docker run --rm --network dash-net -v "$PWD":/work -e CITIBUY_URL="mysql+pymysql://viewer:viewer@fineract-exp:3306/citibuy" \
  dgs-original faketime '2026-12-01 12:00:00' python /work/run_original.py /work/output
