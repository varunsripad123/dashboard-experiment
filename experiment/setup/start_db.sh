#!/bin/bash
# Starts a local MariaDB in Docker and loads the schema and synthetic data.
set -e
cd "$(dirname "$0")"
docker rm -f fineract-exp >/dev/null 2>&1 || true
docker run -d --name fineract-exp -e MARIADB_ROOT_PASSWORD=exp mariadb:11 >/dev/null
echo "Waiting for the database..."
until docker exec fineract-exp mariadb -uroot -pexp -e "select 1" >/dev/null 2>&1; do sleep 2; done
docker exec -i fineract-exp mariadb -uroot -pexp < schema.sql
docker exec -i fineract-exp mariadb -uroot -pexp < data.sql
echo "Ready."
