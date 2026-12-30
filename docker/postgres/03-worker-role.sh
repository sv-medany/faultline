#!/bin/sh
# The workers sign in as this role. Migration 0004 lets it move documents along and nothing else.
set -e
psql -v ON_ERROR_STOP=1 -v password="$WORKER_DB_PASSWORD" -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<'SQL'
CREATE ROLE faultline_worker LOGIN PASSWORD :'password';
SQL
