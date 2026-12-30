# 1. Raw SQL instead of an ORM

**Status:** accepted, December 2026

## Decision

Repositories send plain SQL through `asyncpg`. There is no ORM, and no SQL outside `repositories/`.

## Why

- The queries that matter most here are easier to write, read and tune in SQL: taking turns between tenants, `SKIP LOCKED`, row-level security.
- A query can be tried in `psql` exactly as it runs in the code.
- SQLAlchemy was only doing simple inserts and selects, on top of the same driver.

Security was not the reason. SQLAlchemy also sends values separately from the query.

## Rules

- Values are always parameters: `$1`, `$2`. Never build a query with an f-string. Ruff's rule S608 checks this.
- Services only know the interfaces, so they did not change.

## What this costs

- A typo in a column name shows up when the tests run, not in the editor. Every query needs a test.
- The tables are no longer described in Python. `docs/schema.sql` shows them instead: it is generated from the database, and a test fails when it is out of date.
- Alembic can no longer compare the tables with the code. Migrations were already plain SQL, and every build runs them up, down and up again.

Alembic still brings SQLAlchemy with it. Only `migrations/` uses it.
