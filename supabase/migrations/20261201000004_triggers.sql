-- =============================================================================
-- CampusCare M1 / 04 — Triggers: signup, state machine, immutability, integrity
-- =============================================================================
-- Design: FastAPI is the primary logic layer; these triggers are the last line of
-- defence so the rules hold even if an API bug slips through.
--
--  * complaints.status is changed ONLY by inserting a status_history row. The
--    status_history BEFORE INSERT trigger validates actor + transition + remarks and
--    then updates complaints.status in the same transaction.
--  * Assign / reassign order inside ONE transaction:
--      1) UPDATE complaints SET final_category, final_priority   (Admin review)
--      2) UPDATE assignments SET is_active = false (previous active row, if any)
--      3) INSERT assignments (... is_active = true)
--      4) INSERT status_history (old -> 'Assigned', remarks)
-- =============================================================================

-- ---------------------------------------------------------------------------
-- A. Student signup (auth.users trigger)
-- ---------------------------------------------------------------------------
-- Browsers can only influence raw_user_meta_data. Role and institution are
-- hardcoded here. Staff/Admin accounts are created through the Auth admin API with
-- app_metadata {"campuscare_provisioned": true} (app_metadata cannot be set from
-- the browser); for those, this trigger does nothing and the backend inserts the
-- profile rows under the Admin's RLS context.
create or replace function private.handle_new_user()
returns trigger
language plpgsql security definer
set search_path = ''
as $$
declare
  v_inst   public.institutions%rowtype;
  v_meta   jsonb := coalesce(new.raw_user_meta_data, '{}'::jsonb);
  v_email  text  := lower(btrim(coalesce(new.email, '')));
  v_name   text  := btrim(coalesce(v_meta ->> 'full_name', ''));
  v_enroll text  := upper(btrim(coalesce(v_meta ->> 'enrollment_number', '')));
  v_prog   text  := btrim(coalesce(v_meta ->> 'programme', ''));
  v_sem    int;
begin
  if coalesce(new.raw_app_meta_data ->> 'campuscare_provisioned', '') = 'true' then
    return new;
  end if;

  -- V1: exactly one active institution (seeded). Multi-tenant V2 will resolve this differently.
  select * into v_inst from public.institutions where is_active order by created_at limit 1;
  if not found then
    raise exception 'campuscare: no active institution is configured';
  end if;

  if v_email = '' or split_part(v_email, '@', 2) <> v_inst.email_domain then
    raise exception 'campuscare: registration requires a @% email address', v_inst.email_domain;
  end if;
  if v_name = ''   then raise exception 'campuscare: full name is required';         end if;
  if v_enroll = '' then raise exception 'campuscare: enrollment number is required'; end if;
  if v_prog = ''   then raise exception 'campuscare: programme is required';         end if;

  v_sem := nullif(btrim(coalesce(v_meta ->> 'semester', '')), '')::int;

  insert into public.users (id, institution_id, full_name, email, role, is_active, is_verified, must_change_password)
  values (new.id, v_inst.id, v_name, v_email, 'student', true, new.email_confirmed_at is not null, false);

  insert into public.student_profiles (user_id, institution_id, enrollment_number, programme, semester)
  values (new.id, v_inst.id, v_enroll, v_prog, v_sem);

  return new;
end
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function private.handle_new_user();

-- Mark the profile verified when Supabase Auth confirms the email.
create or replace function private.handle_user_confirmed()
returns trigger
language plpgsql security definer
set search_path = ''
as $$
begin
  if old.email_confirmed_at is null and new.email_confirmed_at is not null then
    update public.users set is_verified = true where id = new.id;
  end if;
  return null;
end
$$;

drop trigger if exists on_auth_user_confirmed on auth.users;
create trigger on_auth_user_confirmed
  after update of email_confirmed_at on auth.users
  for each row execute function private.handle_user_confirmed();

-- The auth service role fires these triggers.
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'supabase_auth_admin') then
    grant usage on schema private to supabase_auth_admin;
    grant execute on function private.handle_new_user(), private.handle_user_confirmed() to supabase_auth_admin;
  end if;
end
$$;

-- ---------------------------------------------------------------------------
-- B. users: immutable columns + who may change what
-- ---------------------------------------------------------------------------
-- Applies to app_api sessions only; internal definer functions (auth triggers) pass.
create or replace function private.users_before_update()
returns trigger
language plpgsql
set search_path = ''
as $$
declare
  v_actor uuid := private.uid();
begin
  if current_user <> 'app_api' then
    return new;
  end if;

  if new.id is distinct from old.id
     or new.institution_id is distinct from old.institution_id
     or new.email is distinct from old.email
     or new.role is distinct from old.role
     or new.created_at is distinct from old.created_at then
    raise exception 'users: id, institution_id, email, role and created_at are immutable' using errcode = '42501';
  end if;

  if private.is_admin_of(old.institution_id) then
    if old.id = v_actor and new.is_active = false then
      raise exception 'users: an admin cannot deactivate their own account' using errcode = '42501';
    end if;
    return new;
  end if;

  -- Non-admin: may only clear their own must_change_password flag.
  if v_actor is null or old.id <> v_actor then
    raise exception 'users: you may only update your own profile' using errcode = '42501';
  end if;
  if new.full_name is distinct from old.full_name
     or new.is_active is distinct from old.is_active
     or new.is_verified is distinct from old.is_verified then
    raise exception 'users: only must_change_password may be changed by the user' using errcode = '42501';
  end if;
  if new.must_change_password is distinct from old.must_change_password and new.must_change_password then
    raise exception 'users: must_change_password can only be cleared' using errcode = '42501';
  end if;
  return new;
end
$$;

create trigger users_before_update
  before update on public.users
  for each row execute function private.users_before_update();

-- ---------------------------------------------------------------------------
-- C. complaints
-- ---------------------------------------------------------------------------
create or replace function private.complaints_before_insert()
returns trigger
language plpgsql security definer
set search_path = ''
as $$
declare
  v_actor uuid := private.uid();
begin
  if v_actor is null or new.student_id <> v_actor or private.current_role_name() is distinct from 'student' then
    raise exception 'complaints: only an active, verified student can submit, as themselves' using errcode = '42501';
  end if;
  if new.status <> 'Submitted'
     or new.final_category is not null
     or new.final_priority is not null
     or new.department_id is not null then
    raise exception 'complaints: a new complaint must start as Submitted with no Admin decisions' using errcode = '42501';
  end if;
  new.created_at := now();
  new.updated_at := now();
  return new;
end
$$;

create trigger complaints_before_insert
  before insert on public.complaints
  for each row execute function private.complaints_before_insert();

-- Initial audit row, written by the system on the student's behalf.
create or replace function private.complaints_after_insert()
returns trigger
language plpgsql security definer
set search_path = ''
as $$
begin
  insert into public.status_history (complaint_id, changed_by, old_status, new_status, remarks)
  values (new.id, new.student_id, null, 'Submitted', null);
  return null;
end
$$;

create trigger complaints_after_insert
  after insert on public.complaints
  for each row execute function private.complaints_after_insert();

create or replace function private.complaints_before_update()
returns trigger
language plpgsql security definer
set search_path = ''
as $$
begin
  -- Submitted content and AI output are immutable.
  if new.id is distinct from old.id
     or new.institution_id is distinct from old.institution_id
     or new.student_id is distinct from old.student_id
     or new.title is distinct from old.title
     or new.description is distinct from old.description
     or new.building is distinct from old.building
     or new.room_detail is distinct from old.room_detail
     or new.image_url is distinct from old.image_url
     or new.predicted_category is distinct from old.predicted_category
     or new.ai_confidence is distinct from old.ai_confidence
     or new.suggested_priority is distinct from old.suggested_priority
     or new.created_at is distinct from old.created_at then
    raise exception 'complaints: submitted content and AI suggestions are immutable' using errcode = '42501';
  end if;

  -- Status only changes through a validated status_history insert.
  if new.status is distinct from old.status
     and coalesce(current_setting('campuscare.status_write', true), 'off') <> 'on' then
    raise exception 'complaints: status can only change by inserting a status_history row' using errcode = '42501';
  end if;

  -- Admin review decisions.
  if new.final_category is distinct from old.final_category
     or new.final_priority is distinct from old.final_priority then
    if not private.is_admin_of(old.institution_id) then
      raise exception 'complaints: only the University Admin can set final category/priority' using errcode = '42501';
    end if;
    if new.final_category is distinct from old.final_category
       and old.status not in ('Submitted', 'Under Review') then
      raise exception 'complaints: final_category can only change before assignment' using errcode = '42501';
    end if;
    if new.final_priority is distinct from old.final_priority
       and old.status not in ('Submitted', 'Under Review', 'Assigned', 'In Progress') then
      raise exception 'complaints: final_priority cannot change once resolved, closed or rejected' using errcode = '42501';
    end if;
  end if;

  -- Department always follows the confirmed category.
  if new.final_category is distinct from old.final_category then
    if new.final_category is null then
      new.department_id := null;
    else
      select d.id into new.department_id
      from public.departments d
      where d.institution_id = new.institution_id and d.name = new.final_category and d.is_active;
      if new.department_id is null then
        raise exception 'complaints: no active department for category %', new.final_category;
      end if;
    end if;
  end if;

  new.updated_at := now();
  return new;
end
$$;

create trigger complaints_before_update
  before update on public.complaints
  for each row execute function private.complaints_before_update();

-- ---------------------------------------------------------------------------
-- D. status_history: the state machine
-- ---------------------------------------------------------------------------
create or replace function private.status_history_before_insert()
returns trigger
language plpgsql security definer
set search_path = ''
as $$
declare
  v_actor      uuid := private.uid();
  v_role       text;
  v_actor_inst uuid;
  v_c          public.complaints%rowtype;
  v_allowed    boolean := false;
begin
  if v_actor is null then
    raise exception 'status_history: no authenticated actor' using errcode = '28000';
  end if;
  if new.changed_by is distinct from v_actor then
    raise exception 'status_history: changed_by must be the authenticated user' using errcode = '42501';
  end if;

  select * into v_c from public.complaints where id = new.complaint_id for update;
  if not found then
    raise exception 'status_history: complaint % not found', new.complaint_id;
  end if;

  select u.role, u.institution_id into v_role, v_actor_inst
  from public.users u where u.id = v_actor and u.is_active and u.is_verified;
  if v_role is null or v_actor_inst <> v_c.institution_id then
    raise exception 'status_history: actor is not an active user of this institution' using errcode = '42501';
  end if;

  -- Initial row: exactly one, written when the complaint is created.
  if new.old_status is null then
    if new.new_status <> 'Submitted' or v_c.status <> 'Submitted'
       or v_role <> 'student' or v_c.student_id <> v_actor
       or exists (select 1 from public.status_history h where h.complaint_id = new.complaint_id) then
      raise exception 'status_history: only one initial Submitted row is allowed' using errcode = '42501';
    end if;
    return new;
  end if;

  if new.old_status is distinct from v_c.status then
    raise exception 'status_history: old_status (%) does not match current status (%)', new.old_status, v_c.status;
  end if;

  if v_role = 'university_admin' then
    v_allowed := (new.old_status, new.new_status) in (
      ('Submitted',    'Under Review'),
      ('Submitted',    'Assigned'),
      ('Submitted',    'Rejected'),
      ('Under Review', 'Assigned'),
      ('Under Review', 'Rejected'),
      ('Assigned',     'Rejected'),
      ('Assigned',     'Assigned'),      -- reassignment
      ('In Progress',  'Assigned'),      -- reassignment resets to Assigned
      ('Resolved',     'Closed'));
  elsif v_role = 'staff' then
    v_allowed := (new.old_status, new.new_status) in (
      ('Assigned',    'In Progress'),
      ('In Progress', 'Resolved'))
      and exists (select 1 from public.assignments a
                  where a.complaint_id = v_c.id and a.is_active and a.staff_id = v_actor);
  end if;

  if not v_allowed then
    raise exception 'status_history: transition % -> % is not allowed for role %',
      new.old_status, new.new_status, v_role using errcode = '42501';
  end if;

  if new.new_status in ('Resolved', 'Rejected')
     and (new.remarks is null or length(btrim(new.remarks)) = 0) then
    raise exception 'status_history: remarks are mandatory when moving to %', new.new_status;
  end if;

  if new.new_status = 'Assigned' then
    if v_c.final_category is null or v_c.final_priority is null or v_c.department_id is null then
      raise exception 'status_history: confirm final category and priority before assigning';
    end if;
    if not exists (select 1 from public.assignments a
                   where a.complaint_id = v_c.id and a.is_active
                     and a.assigned_at = transaction_timestamp()) then
      raise exception 'status_history: Assigned requires a new active assignment created in the same transaction';
    end if;
  end if;

  perform set_config('campuscare.status_write', 'on', true);
  update public.complaints set status = new.new_status where id = new.complaint_id;
  perform set_config('campuscare.status_write', 'off', true);

  return new;
end
$$;

create trigger status_history_before_insert
  before insert on public.status_history
  for each row execute function private.status_history_before_insert();

-- ---------------------------------------------------------------------------
-- E. assignments
-- ---------------------------------------------------------------------------
create or replace function private.assignments_before_insert()
returns trigger
language plpgsql security definer
set search_path = ''
as $$
declare
  v_actor       uuid := private.uid();
  v_c           public.complaints%rowtype;
  v_role        text;
  v_inst        uuid;
  v_active      boolean;
  v_verified    boolean;
  v_dept        uuid;
begin
  select * into v_c from public.complaints where id = new.complaint_id;
  if not found then
    raise exception 'assignments: complaint % not found', new.complaint_id;
  end if;
  if not private.is_admin_of(v_c.institution_id) then
    raise exception 'assignments: only the University Admin of this institution can assign' using errcode = '42501';
  end if;
  if new.assigned_by is distinct from v_actor then
    raise exception 'assignments: assigned_by must be the authenticated admin' using errcode = '42501';
  end if;
  if new.is_active is not true then
    raise exception 'assignments: new rows must be active';
  end if;
  if v_c.status not in ('Submitted', 'Under Review', 'Assigned', 'In Progress') then
    raise exception 'assignments: complaints in status % cannot be assigned', v_c.status;
  end if;
  if v_c.department_id is null then
    raise exception 'assignments: confirm the final category (department) before assigning';
  end if;

  select u.role, u.institution_id, u.is_active, u.is_verified, sp.department_id
    into v_role, v_inst, v_active, v_verified, v_dept
  from public.users u
  join public.staff_profiles sp on sp.user_id = u.id
  where u.id = new.staff_id;

  if v_role is distinct from 'staff' or not v_active or not v_verified then
    raise exception 'assignments: assignee must be an active staff member';
  end if;
  if v_inst <> v_c.institution_id then
    raise exception 'assignments: staff member belongs to another institution' using errcode = '42501';
  end if;
  if v_dept <> v_c.department_id then
    raise exception 'assignments: staff member is not in the complaint''s department';
  end if;

  new.assigned_at := transaction_timestamp();
  return new;
end
$$;

create trigger assignments_before_insert
  before insert on public.assignments
  for each row execute function private.assignments_before_insert();

create or replace function private.assignments_before_update()
returns trigger
language plpgsql security definer
set search_path = ''
as $$
begin
  if new.id is distinct from old.id
     or new.complaint_id is distinct from old.complaint_id
     or new.staff_id is distinct from old.staff_id
     or new.assigned_by is distinct from old.assigned_by
     or new.assigned_at is distinct from old.assigned_at then
    raise exception 'assignments: only is_active may change' using errcode = '42501';
  end if;
  if not (old.is_active and not new.is_active) then
    raise exception 'assignments: rows can only be deactivated (true -> false)' using errcode = '42501';
  end if;
  if not private.is_admin_of(private.complaint_institution(old.complaint_id)) then
    raise exception 'assignments: only the University Admin can deactivate assignments' using errcode = '42501';
  end if;
  return new;
end
$$;

create trigger assignments_before_update
  before update on public.assignments
  for each row execute function private.assignments_before_update();

-- Assigned / In Progress tickets must always have an active owner (checked at COMMIT,
-- so the deactivate-then-insert reassignment sequence is allowed).
create or replace function private.assignments_require_active_owner()
returns trigger
language plpgsql security definer
set search_path = ''
as $$
declare
  v_status text;
begin
  select c.status into v_status from public.complaints c where c.id = new.complaint_id;
  if v_status in ('Assigned', 'In Progress')
     and not exists (select 1 from public.assignments a where a.complaint_id = new.complaint_id and a.is_active) then
    raise exception 'assignments: complaint % is % but has no active assignment', new.complaint_id, v_status;
  end if;
  return null;
end
$$;

create constraint trigger assignments_active_owner_chk
  after insert or update on public.assignments
  deferrable initially deferred
  for each row execute function private.assignments_require_active_owner();

-- ---------------------------------------------------------------------------
-- F. Append-only tables
-- ---------------------------------------------------------------------------
create or replace function private.block_mutation()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  raise exception '% on % is not allowed (append-only table)', tg_op, tg_table_name using errcode = '42501';
end
$$;

create trigger status_history_no_update_delete
  before update or delete on public.status_history
  for each row execute function private.block_mutation();
create trigger status_history_no_truncate
  before truncate on public.status_history
  for each statement execute function private.block_mutation();

create trigger assignments_no_delete
  before delete on public.assignments
  for each row execute function private.block_mutation();
create trigger assignments_no_truncate
  before truncate on public.assignments
  for each statement execute function private.block_mutation();

-- ---------------------------------------------------------------------------
-- G. feedback
-- ---------------------------------------------------------------------------
create or replace function private.feedback_before_insert()
returns trigger
language plpgsql security definer
set search_path = ''
as $$
declare
  v_actor uuid := private.uid();
  v_c     public.complaints%rowtype;
begin
  select * into v_c from public.complaints where id = new.complaint_id;
  if not found then
    raise exception 'feedback: complaint % not found', new.complaint_id;
  end if;
  if v_actor is null or new.student_id <> v_actor or v_c.student_id <> v_actor then
    raise exception 'feedback: only the reporting student can rate their complaint' using errcode = '42501';
  end if;
  if v_c.status not in ('Resolved', 'Closed') then
    raise exception 'feedback: allowed only after the complaint is Resolved or Closed (current: %)', v_c.status;
  end if;
  return new;
end
$$;

create trigger feedback_before_insert
  before insert on public.feedback
  for each row execute function private.feedback_before_insert();

create trigger feedback_no_update_delete
  before update or delete on public.feedback
  for each row execute function private.block_mutation();
