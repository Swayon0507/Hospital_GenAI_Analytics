-- Read-only login for the GenAI assistant.
-- Run once as an admin, then set ASSISTANT_DATABASE_URL to use this role:
--   psql "$ADMIN_URL" -v reader_password="'choose-a-password'" -f sql/40_readonly_role.sql
-- The assistant can only SELECT from dw and bi. It cannot see staging or
-- audit, and every session is forced read-only with a 15 second timeout.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'hpa_reader') THEN
        CREATE ROLE hpa_reader LOGIN;
    END IF;
END $$;

ALTER ROLE hpa_reader PASSWORD :reader_password;
ALTER ROLE hpa_reader SET default_transaction_read_only = on;
ALTER ROLE hpa_reader SET statement_timeout = '15s';

REVOKE ALL ON SCHEMA staging, audit FROM hpa_reader;
GRANT USAGE ON SCHEMA dw, bi TO hpa_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA dw, bi TO hpa_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA dw GRANT SELECT ON TABLES TO hpa_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA bi GRANT SELECT ON TABLES TO hpa_reader;
