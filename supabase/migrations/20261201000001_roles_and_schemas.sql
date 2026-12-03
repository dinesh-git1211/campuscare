-- =============================================================================
-- CampusCare M1 / 01 — Schemas, application role, Data API lockdown
-- =============================================================================
-- * `private` schema: helper + trigger functions. NOT exposed by the Supabase
--   Data API (only `public` is exposed), and no direct access for anon/authenticated.
-- * `app_api` role: the ONLY role FastAPI uses for user-facing queries.
--     - NOBYPASSRLS, so every query is subject to RLS.
--     - Owns no tables and has only the explicit grants made in migration 05.
--     - Created NOLOGIN here; enable login ONCE by hand (password is never
--       committed):  ALTER ROLE app_api WITH LOGIN PASSWORD '<from secret store>';
--   Because FastAPI connects AS app_api, forgetting a SET ROLE can never silently
--   bypass RLS (the failure mode is "permission denied", not "saw everything").
-- * Browsers hold the anon key + a user JWT, so anon/authenticated get NO table
--   privileges: the Supabase Data API cannot be used to bypass FastAPI.
-- =============================================================================

create schema if not exists private;
revoke all on schema private from public;

do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'app_api') then
    create role app_api nologin nosuperuser nocreatedb nocreaterole noinherit nobypassrls;
  end if;
end
$$;

-- Lets the migration owner `SET ROLE app_api` (used by the SQL verification scripts).
grant app_api to postgres;

alter role app_api set statement_timeout = '30s';
alter role app_api set idle_in_transaction_session_timeout = '30s';

grant usage on schema public  to app_api;
grant usage on schema private to app_api;

-- ---- Lock down the Data API roles -------------------------------------------
-- Future objects created by the migration owner must not auto-grant to the API roles.
alter default privileges for role postgres in schema public revoke all on tables    from anon, authenticated;
alter default privileges for role postgres in schema public revoke all on sequences from anon, authenticated;
alter default privileges for role postgres in schema public revoke all on functions from anon, authenticated;

-- Anything that already exists (empty on a fresh project, but harmless).
revoke all on all tables    in schema public from anon, authenticated;
revoke all on all sequences in schema public from anon, authenticated;
revoke all on all functions in schema public from anon, authenticated;
