-- The database after all migrations, for reading only. Nothing runs this file.
-- After a new migration, update it with: uv run python scripts/schema_document.py

CREATE TABLE tenants (
    id uuid NOT NULL,
    name character varying NOT NULL,
    api_key_hash character varying,
    PRIMARY KEY (id),
    UNIQUE (api_key_hash)
);

CREATE TABLE members (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    email character varying NOT NULL,
    access_key_hash character varying NOT NULL,
    created_at timestamp with time zone NOT NULL DEFAULT now(),
    revoked_at timestamp with time zone,
    PRIMARY KEY (id),
    UNIQUE (access_key_hash),
    FOREIGN KEY (tenant_id) REFERENCES tenants(id)
);
CREATE UNIQUE INDEX ix_members_active_email ON members USING btree (tenant_id, email) WHERE (revoked_at IS NULL);
ALTER TABLE members ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_only ON members TO public USING ((tenant_id = (NULLIF(current_setting('app.tenant_id'::text, true), ''::text))::uuid));
GRANT INSERT, SELECT (id, tenant_id, email, created_at, revoked_at), UPDATE (revoked_at) ON members TO faultline_app;

CREATE TABLE documents (
    id uuid NOT NULL,
    tenant_id uuid NOT NULL,
    filename character varying NOT NULL,
    content_type character varying NOT NULL,
    object_key character varying NOT NULL,
    status character varying NOT NULL DEFAULT 'pending'::character varying,
    created_at timestamp with time zone NOT NULL DEFAULT now(),
    PRIMARY KEY (id),
    UNIQUE (object_key),
    FOREIGN KEY (tenant_id) REFERENCES tenants(id)
);
CREATE INDEX ix_documents_tenant_id_created_at ON documents USING btree (tenant_id, created_at);
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_only ON documents TO public USING ((tenant_id = (NULLIF(current_setting('app.tenant_id'::text, true), ''::text))::uuid));
GRANT INSERT, SELECT, UPDATE ON documents TO faultline_app;

CREATE TABLE outbox_events (
    id bigint NOT NULL GENERATED ALWAYS AS IDENTITY,
    tenant_id uuid NOT NULL,
    event_type character varying NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamp with time zone NOT NULL DEFAULT now(),
    published_at timestamp with time zone,
    PRIMARY KEY (id),
    FOREIGN KEY (tenant_id) REFERENCES tenants(id)
);
CREATE INDEX ix_outbox_events_unsent ON outbox_events USING btree (tenant_id, id) WHERE (published_at IS NULL);
ALTER TABLE outbox_events ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_only ON outbox_events TO public USING ((tenant_id = (NULLIF(current_setting('app.tenant_id'::text, true), ''::text))::uuid));
GRANT INSERT, SELECT ON outbox_events TO faultline_app;

CREATE OR REPLACE FUNCTION find_caller(wanted_hash text)
 RETURNS TABLE(tenant_id uuid, tenant_name character varying, role text, email character varying)
 LANGUAGE sql
 STABLE SECURITY DEFINER
 SET search_path TO 'pg_catalog', 'public', 'pg_temp'
AS $function$
            SELECT tenants.id, tenants.name, 'admin', NULL::varchar
            FROM tenants
            WHERE tenants.api_key_hash = wanted_hash
            UNION ALL
            SELECT tenants.id, tenants.name, 'engineer', members.email
            FROM members
            JOIN tenants ON tenants.id = members.tenant_id
            WHERE members.access_key_hash = wanted_hash AND members.revoked_at IS NULL
        $function$;
