#!/bin/bash
# Starts Deephaven next to the test database and publishes the stage-1 dashboards in it.
# Needs the database container (../../setup/start_db.sh). Then open http://localhost:10000/ide/?psk=exp
set -e
cd "$(dirname "$0")"
docker build -q -t dh-viewer . >/dev/null
docker network create dash-net >/dev/null 2>&1 || true
docker network connect dash-net fineract-exp >/dev/null 2>&1 || true
# A read-only database user for the viewer, and a fixed "today" (2026-12-01) so results match the saved ones.
docker exec -i fineract-exp mariadb -uroot -pexp <<'SQL'
CREATE USER IF NOT EXISTS 'viewer'@'%' IDENTIFIED BY 'viewer';
GRANT SELECT ON fineract_exp.* TO 'viewer'@'%';
GRANT SELECT ON fineract_exp2.* TO 'viewer'@'%';
GRANT SELECT ON sba.* TO 'viewer'@'%';
SET GLOBAL init_connect = "SET timestamp = UNIX_TIMESTAMP('2026-12-01 12:00:00')";
SQL
docker rm -f dh-viewer >/dev/null 2>&1 || true
docker run -d --name dh-viewer --network dash-net -p 127.0.0.1:10000:10000 \
  -v "$(pwd)/..":/stage1:ro \
  -e DASHBOARDS_DIR=/stage1/dashboards \
  -e DASH_DB_URL="mysql://viewer:viewer@fineract-exp:3306/${DB:-fineract_exp}" \
  -e START_OPTS="-Dauthentication.psk=exp -Ddeephaven.application.dir=/stage1/viewer/app.d" \
  dh-viewer >/dev/null
echo "Waiting for Deephaven..."
until curl -s -o /dev/null http://localhost:10000/ide/; do sleep 2; done
echo "Ready: http://localhost:10000/ide/?psk=exp"
