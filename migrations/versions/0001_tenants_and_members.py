"""Companies, their engineers and the lookup of an access key"""

from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE tenants (
            id uuid PRIMARY KEY,
            name varchar NOT NULL,
            api_key_hash varchar UNIQUE
        )
    """)
    op.execute("""
        CREATE TABLE members (
            id uuid PRIMARY KEY,
            tenant_id uuid NOT NULL REFERENCES tenants (id),
            email varchar NOT NULL,
            access_key_hash varchar NOT NULL UNIQUE,
            created_at timestamptz NOT NULL DEFAULT now(),
            revoked_at timestamptz
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX ix_members_active_email ON members (tenant_id, email)
        WHERE revoked_at IS NULL
    """)
    op.execute("ALTER TABLE members ENABLE ROW LEVEL SECURITY")
    # With no tenant set, this compares with NULL and matches no rows.
    op.execute("""
        CREATE POLICY tenant_only ON members
        USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    """)
    # The API can write a key hash but never read one, and can change nothing but revoked_at.
    op.execute("""
        GRANT SELECT (id, tenant_id, email, created_at, revoked_at), INSERT, UPDATE (revoked_at)
        ON members TO faultline_app
    """)

    # Runs as the owner, because the tenant is only known after the key is found.
    op.execute("""
        CREATE FUNCTION find_caller(wanted_hash text)
        RETURNS TABLE (tenant_id uuid, tenant_name varchar, role text, email varchar)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp
        AS $$
            SELECT tenants.id, tenants.name, 'admin', NULL::varchar
            FROM tenants
            WHERE tenants.api_key_hash = wanted_hash
            UNION ALL
            SELECT tenants.id, tenants.name, 'engineer', members.email
            FROM members
            JOIN tenants ON tenants.id = members.tenant_id
            WHERE members.access_key_hash = wanted_hash AND members.revoked_at IS NULL
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION find_caller FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION find_caller TO faultline_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION find_caller")
    op.execute("DROP TABLE members, tenants")
