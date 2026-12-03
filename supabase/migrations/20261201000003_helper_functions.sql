-- =============================================================================
-- CampusCare M1 / 03 — Private helper functions (used by RLS policies & triggers)
-- =============================================================================
-- FastAPI verifies the Supabase JWT, then sets the verified claims for the
-- current transaction:
--     SELECT set_config('request.jwt.claims', '{"sub":"<user-uuid>"}', true);
-- private.uid() reads that value (same source auth.uid() uses), so we do not
-- depend on the `auth` schema being visible to app_api.
--
-- Role / institution lookups are SECURITY DEFINER so they can read public.users
-- without triggering RLS on users (prevents policy recursion). They only return
-- data for ACTIVE + VERIFIED users, so deactivated/unverified accounts get nothing.
-- =============================================================================

create or replace function private.uid()
returns uuid
language sql stable
set search_path = ''
as $$
  select coalesce(
    nullif(current_setting('request.jwt.claim.sub', true), ''),
    nullif(current_setting('request.jwt.claims', true), '')::jsonb ->> 'sub'
  )::uuid
$$;

create or replace function private.current_role_name()
returns text
language sql stable security definer
set search_path = ''
as $$
  select u.role::text
  from public.users u
  where u.id = private.uid() and u.is_active and u.is_verified
$$;

create or replace function private.current_institution_id()
returns uuid
language sql stable security definer
set search_path = ''
as $$
  select u.institution_id
  from public.users u
  where u.id = private.uid() and u.is_active and u.is_verified
$$;

create or replace function private.is_admin_of(p_institution_id uuid)
returns boolean
language sql stable security definer
set search_path = ''
as $$
  select coalesce(
    private.current_role_name() = 'university_admin'
    and private.current_institution_id() = p_institution_id,
    false)
$$;

create or replace function private.complaint_institution(p_complaint_id uuid)
returns uuid
language sql stable security definer
set search_path = ''
as $$
  select c.institution_id from public.complaints c where c.id = p_complaint_id
$$;

-- TRUE when the caller is a student who reported this complaint.
create or replace function private.is_owner(p_complaint_id uuid)
returns boolean
language sql stable security definer
set search_path = ''
as $$
  select coalesce(
    private.current_role_name() = 'student'
    and exists (select 1 from public.complaints c
                where c.id = p_complaint_id
                  and c.student_id = private.uid()
                  and c.institution_id = private.current_institution_id()),
    false)
$$;

-- TRUE when the caller is staff with an ACTIVE assignment on this complaint.
create or replace function private.is_active_assignee(p_complaint_id uuid)
returns boolean
language sql stable security definer
set search_path = ''
as $$
  select coalesce(
    private.current_role_name() = 'staff'
    and exists (select 1
                from public.assignments a
                join public.complaints c on c.id = a.complaint_id
                where a.complaint_id = p_complaint_id
                  and a.is_active
                  and a.staff_id = private.uid()
                  and c.institution_id = private.current_institution_id()),
    false)
$$;

-- Lower-cased email of an auth user (lets RLS verify a provisioned users row
-- carries the same email as its auth account, without exposing auth.users).
create or replace function private.auth_email(p_user_id uuid)
returns text
language sql stable security definer
set search_path = ''
as $$
  select lower(au.email) from auth.users au where au.id = p_user_id
$$;

-- Only app_api may call the helpers (schema USAGE is already restricted).
revoke all on function
  private.uid(), private.current_role_name(), private.current_institution_id(),
  private.is_admin_of(uuid), private.complaint_institution(uuid), private.is_owner(uuid),
  private.is_active_assignee(uuid), private.auth_email(uuid)
from public;

grant execute on function
  private.uid(), private.current_role_name(), private.current_institution_id(),
  private.is_admin_of(uuid), private.complaint_institution(uuid), private.is_owner(uuid),
  private.is_active_assignee(uuid), private.auth_email(uuid)
to app_api;
