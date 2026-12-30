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
- A new column is written twice: in a migration, and in `models/tables.py`. That file documents the tables and is never used for queries. `alembic check` fails when a column or an index is missing from either, but it does not compare index conditions, security rules or permissions.

Alembic brings SQLAlchemy with it. Only `migrations/` and `models/tables.py` use it.
