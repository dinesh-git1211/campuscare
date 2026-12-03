-- =============================================================================
-- CampusCare M1 — Schema smoke checks. Run in the Supabase SQL editor AFTER
-- applying migrations. Every row should show ok = true.
-- =============================================================================

select 'nine core tables exist' as check,
       (select count(*) from information_schema.tables
        where table_schema = 'public'
          and table_name in ('institutions','users','departments','student_profiles',
                             'staff_profiles','complaints','assignments','status_history','feedback')) = 9 as ok
union all
select 'RLS enabled on all nine tables',
       (select count(*) from pg_class c join pg_namespace n on n.oid = c.relnamespace
        where n.nspname = 'public' and c.relkind = 'r' and c.relrowsecurity) = 9
union all
select 'one seeded institution',
       (select count(*) from public.institutions) = 1
union all
select 'six seeded departments',
       (select count(*) from public.departments) = 6
union all
select 'partial unique index uq_assignments_one_active exists',
       exists (select 1 from pg_indexes where schemaname = 'public' and indexname = 'uq_assignments_one_active')
union all
select 'anon/authenticated have NO table privileges in public',
       not exists (select 1 from information_schema.role_table_grants
                   where table_schema = 'public' and grantee in ('anon', 'authenticated'))
union all
select 'app_api exists, cannot bypass RLS, not superuser',
       exists (select 1 from pg_roles where rolname = 'app_api' and not rolbypassrls and not rolsuper)
union all
select 'app_api has no DELETE on any table',
       not exists (select 1 from information_schema.role_table_grants
                   where table_schema = 'public' and grantee = 'app_api' and privilege_type = 'DELETE')
union all
select 'signup trigger installed on auth.users',
       exists (select 1 from pg_trigger where tgname = 'on_auth_user_created' and not tgisinternal)
union all
select 'email-confirmed trigger installed on auth.users',
       exists (select 1 from pg_trigger where tgname = 'on_auth_user_confirmed' and not tgisinternal);
