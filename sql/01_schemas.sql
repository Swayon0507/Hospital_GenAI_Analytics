-- Schemas and parsing helpers.
--   staging : raw CSVs, all TEXT (written by hpa.load_staging)
--   dw      : cleaned star schema
--   bi      : flattened views for Power BI and the assistant
--   audit   : load log and data-quality results

CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS dw;
CREATE SCHEMA IF NOT EXISTS bi;
CREATE SCHEMA IF NOT EXISTS audit;

-- CMS uses text codes ("Not Available", "Too Few to Report", "N/A") inside
-- numeric columns. These helpers turn anything that is not a clean number into NULL.
CREATE OR REPLACE FUNCTION dw.to_num(t text) RETURNS numeric
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN btrim(t) ~ '^-?[0-9]+(\.[0-9]+)?$' THEN btrim(t)::numeric END
$$;

CREATE OR REPLACE FUNCTION dw.to_int(t text) RETURNS integer
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN replace(btrim(t), ',', '') ~ '^-?[0-9]+$' THEN replace(btrim(t), ',', '')::integer END
$$;

CREATE OR REPLACE FUNCTION dw.to_date_us(t text) RETURNS date
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN btrim(t) ~ '^[0-9]{1,2}/[0-9]{1,2}/[0-9]{4}$' THEN to_date(btrim(t), 'MM/DD/YYYY') END
$$;

-- CCNs are 6-character IDs with leading zeros that spreadsheet tools often strip.
CREATE OR REPLACE FUNCTION dw.norm_ccn(t text) RETURNS text
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN t IS NULL OR btrim(t) = '' THEN NULL ELSE lpad(upper(btrim(t)), 6, '0') END
$$;

CREATE TABLE IF NOT EXISTS audit.dq_results (
    run_id      text        NOT NULL,
    check_id    text        NOT NULL,
    category    text        NOT NULL,
    description text        NOT NULL,
    severity    text        NOT NULL,   -- error | warning
    expected    text        NOT NULL,
    observed    text        NOT NULL,
    passed      boolean     NOT NULL,
    checked_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, check_id)
);
