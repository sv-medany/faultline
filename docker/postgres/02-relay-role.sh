#!/bin/sh
# The outbox relay signs in as this role. Migration 0003 gives it the outbox and nothing else.
set -e
psql -v ON_ERROR_STOP=1 -v password="$RELAY_DB_PASSWORD" -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<'SQL'
CREATE ROLE faultline_relay LOGIN PASSWORD :'password';
SQL
