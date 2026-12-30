"""Writes docs/schema.sql: every table as it is after all migrations."""

import asyncio
from pathlib import Path

import asyncpg

from faultline.core.settings import Settings

SCHEMA_FILE = Path(__file__).parent.parent / "docs" / "schema.sql"
HEADER = """\
-- The database after all migrations, for reading only. Nothing runs this file.
-- After a new migration, update it with: uv run python scripts/schema_document.py
"""

TABLES = """
    SELECT oid, relname AS name, relrowsecurity AS row_security
    FROM pg_class
    WHERE relnamespace = 'public'::regnamespace AND relkind = 'r' AND relname <> 'alembic_version'
    ORDER BY oid
"""
COLUMNS = """
    SELECT a.attname || ' ' || format_type(a.atttypid, a.atttypmod)
        || CASE WHEN a.attnotnull THEN ' NOT NULL' ELSE '' END
        || CASE WHEN a.attidentity = 'a' THEN ' GENERATED ALWAYS AS IDENTITY' ELSE '' END
        || COALESCE(' DEFAULT ' || pg_get_expr(d.adbin, d.adrelid), '') AS line
    FROM pg_attribute a
    LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
    WHERE a.attrelid = $1 AND a.attnum > 0 AND NOT a.attisdropped
    ORDER BY a.attnum
"""
CONSTRAINTS = """
    SELECT pg_get_constraintdef(oid) AS line
    FROM pg_constraint
    WHERE conrelid = $1 AND contype IN ('p', 'u', 'f', 'c')
    ORDER BY array_position(ARRAY['p', 'u', 'f', 'c'], contype::text), conname
"""
INDEXES = """
    SELECT pg_get_indexdef(indexrelid) || ';' AS line
    FROM pg_index
    WHERE indrelid = $1
        AND NOT EXISTS (SELECT FROM pg_constraint WHERE conindid = indexrelid AND conrelid = $1)
    ORDER BY indexrelid::regclass::text
"""
POLICIES = """
    SELECT 'CREATE POLICY ' || policyname || ' ON ' || tablename
        || ' TO ' || array_to_string(roles, ', ') || ' USING (' || qual || ');' AS line
    FROM pg_policies
    WHERE schemaname = 'public' AND tablename = $1
    ORDER BY policyname
"""
PERMISSIONS = """
    WITH granted AS (
        SELECT acl.grantee, acl.privilege_type AS privilege, NULL AS columns
        FROM pg_class c, aclexplode(c.relacl) acl
        WHERE c.oid = $1 AND acl.grantee <> c.relowner
        UNION ALL
        SELECT acl.grantee, acl.privilege_type, string_agg(a.attname, ', ' ORDER BY a.attnum)
        FROM pg_attribute a, aclexplode(a.attacl) acl
        WHERE a.attrelid = $1
        GROUP BY acl.grantee, acl.privilege_type
    )
    SELECT 'GRANT ' || string_agg(
            privilege || COALESCE(' (' || columns || ')', ''), ', ' ORDER BY privilege
        ) || ' ON ' || $1::oid::regclass || ' TO ' || grantee::regrole || ';' AS line
    FROM granted
    GROUP BY grantee
    ORDER BY grantee::regrole::text
"""
FUNCTIONS = """
    SELECT rtrim(pg_get_functiondef(oid), E' \n') || ';' AS line
    FROM pg_proc
    WHERE pronamespace = 'public'::regnamespace
    ORDER BY proname
"""


async def describe_table(connection: asyncpg.Connection, table: asyncpg.Record) -> str:
    async def lines(query: str, argument: int | str) -> list[str]:
        return [row["line"] for row in await connection.fetch(query, argument)]

    body = await lines(COLUMNS, table["oid"]) + await lines(CONSTRAINTS, table["oid"])
    create = f"CREATE TABLE {table['name']} (\n    " + ",\n    ".join(body) + "\n);"
    security = [f"ALTER TABLE {table['name']} ENABLE ROW LEVEL SECURITY;"]
    return "\n".join(
        [
            create,
            *await lines(INDEXES, table["oid"]),
            *(security if table["row_security"] else []),
            *await lines(POLICIES, table["name"]),
            *await lines(PERMISSIONS, table["oid"]),
        ]
    )


async def describe_schema(url: str) -> str:
    connection = await asyncpg.connect(url)
    try:
        tables = [
            await describe_table(connection, table) for table in await connection.fetch(TABLES)
        ]
        functions = [row["line"] for row in await connection.fetch(FUNCTIONS)]
    finally:
        await connection.close()
    text = "\n\n".join([HEADER.strip(), *tables, *functions]) + "\n"
    return text.replace("public.", "")


if __name__ == "__main__":
    schema = asyncio.run(describe_schema(Settings().owner_database_url))
    SCHEMA_FILE.write_text(schema, encoding="utf-8", newline="\n")
    print(f"Updated {SCHEMA_FILE.name}")
