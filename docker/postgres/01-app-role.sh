#!/bin/sh
# The API signs in as this role. The owner role would skip row-level security.
set -e
psql -v ON_ERROR_STOP=1 -v password="$APP_DB_PASSWORD" -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<'SQL'
CREATE ROLE faultline_app LOGIN PASSWORD :'password';
SQL
