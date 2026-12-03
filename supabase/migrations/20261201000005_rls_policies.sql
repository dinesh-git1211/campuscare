-- =============================================================================
-- CampusCare M1 / 05 — Row-Level Security, grants, limited-column views
-- =============================================================================
-- Every policy is `TO app_api`. anon/authenticated have no table privileges at all.
-- Grants are minimal and column-level where possible; triggers (migration 04)
-- enforce what RLS cannot (columns, transitions, immutability).
--
-- NOTE vs. ER guide v1.1: Staff have NO direct UPDATE on complaints. Their status
-- changes are made by inserting a status_history row (validated by trigger, which
-- then updates complaints.status). This is strictly tighter than the guide.
-- =============================================================================

alter table public.institutions      enable row level security;
alter table public.users             enable row level security;
alter table public.departments       enable row level security;
alter table public.student_profiles  enable row level security;
alter table public.staff_profiles    enable row level security;
alter table public.complaints        enable row level security;
alter table public.assignments       enable row level security;
alter table public.status_history    enable row level security;
alter table public.feedback          enable row level security;

-- ---- institutions ----------------------------------------------------------
grant select on public.institutions to app_api;
grant update (name, email_domain) on public.institutions to app_api;

create policy institutions_select on public.institutions
  for select to app_api
  using (id = (select private.current_institution_id()));

create policy institutions_update_admin on public.institutions
  for update to app_api
  using (private.is_admin_of(id))
  with check (private.is_admin_of(id));

-- ---- departments -----------------------------------------------------------
grant select, insert on public.departments to app_api;
grant update (description, is_active) on public.departments to app_api;

create policy departments_select on public.departments
  for select to app_api
  using (institution_id = (select private.current_institution_id()));

create policy departments_insert_admin on public.departments
  for insert to app_api
  with check (private.is_admin_of(institution_id));

create policy departments_update_admin on public.departments
  for update to app_api
  using (private.is_admin_of(institution_id))
  with check (private.is_admin_of(institution_id));

-- ---- users -----------------------------------------------------------------
-- Students/staff see only their own row. Staff/students get the OTHER party's
-- full_name through the limited views at the bottom, never through this table.
grant select, insert on public.users to app_api;
grant update (full_name, is_active, is_verified, must_change_password) on public.users to app_api;

create policy users_select on public.users
  for select to app_api
  using (id = (select private.uid()) or private.is_admin_of(institution_id));

-- Admin provisioning of STAFF only; the email must match the Auth account.
create policy users_insert_admin_staff on public.users
  for insert to app_api
  with check (private.is_admin_of(institution_id)
              and role = 'staff'
              and email = private.auth_email(id));

create policy users_update on public.users
  for update to app_api
  using (id = (select private.uid()) or private.is_admin_of(institution_id))
  with check (id = (select private.uid()) or private.is_admin_of(institution_id));

-- ---- student_profiles (rows are created by the signup trigger only) --------
grant select on public.student_profiles to app_api;

create policy student_profiles_select on public.student_profiles
  for select to app_api
  using (user_id = (select private.uid()) or private.is_admin_of(institution_id));

-- ---- staff_profiles --------------------------------------------------------
grant select, insert on public.staff_profiles to app_api;
grant update (department_id, staff_code) on public.staff_profiles to app_api;

create policy staff_profiles_select on public.staff_profiles
  for select to app_api
  using (user_id = (select private.uid()) or private.is_admin_of(institution_id));

create policy staff_profiles_insert_admin on public.staff_profiles
  for insert to app_api
  with check (private.is_admin_of(institution_id));

create policy staff_profiles_update_admin on public.staff_profiles
  for update to app_api
  using (private.is_admin_of(institution_id))
  with check (private.is_admin_of(institution_id));

-- ---- complaints ------------------------------------------------------------
grant select, insert on public.complaints to app_api;
grant update (final_category, final_priority) on public.complaints to app_api;

create policy complaints_select_student on public.complaints
  for select to app_api
  using (private.is_owner(id));

create policy complaints_select_staff on public.complaints
  for select to app_api
  using (private.is_active_assignee(id));

create policy complaints_select_admin on public.complaints
  for select to app_api
  using (private.is_admin_of(institution_id));

create policy complaints_insert_student on public.complaints
  for insert to app_api
  with check (student_id = (select private.uid())
              and institution_id = (select private.current_institution_id())
              and private.current_role_name() = 'student');

create policy complaints_update_admin on public.complaints
  for update to app_api
  using (private.is_admin_of(institution_id))
  with check (private.is_admin_of(institution_id));

-- ---- assignments -----------------------------------------------------------
grant select, insert on public.assignments to app_api;
grant update (is_active) on public.assignments to app_api;

create policy assignments_select_admin on public.assignments
  for select to app_api
  using (private.is_admin_of(private.complaint_institution(complaint_id)));

create policy assignments_select_staff on public.assignments
  for select to app_api
  using (staff_id = (select private.uid()) and private.current_role_name() = 'staff');

create policy assignments_insert_admin on public.assignments
  for insert to app_api
  with check (private.is_admin_of(private.complaint_institution(complaint_id))
              and assigned_by = (select private.uid()));

create policy assignments_update_admin on public.assignments
  for update to app_api
  using (private.is_admin_of(private.complaint_institution(complaint_id)))
  with check (private.is_admin_of(private.complaint_institution(complaint_id)));

-- ---- status_history (append-only) -----------------------------------------
-- No student INSERT policy: the initial 'Submitted' row is written by the
-- complaints AFTER INSERT trigger.
grant select, insert on public.status_history to app_api;

create policy status_history_select_student on public.status_history
  for select to app_api
  using (private.is_owner(complaint_id));

create policy status_history_select_staff on public.status_history
  for select to app_api
  using (private.is_active_assignee(complaint_id));

create policy status_history_select_admin on public.status_history
  for select to app_api
  using (private.is_admin_of(private.complaint_institution(complaint_id)));

create policy status_history_insert_admin on public.status_history
  for insert to app_api
  with check (private.is_admin_of(private.complaint_institution(complaint_id))
              and changed_by = (select private.uid()));

create policy status_history_insert_staff on public.status_history
  for insert to app_api
  with check (private.is_active_assignee(complaint_id)
              and changed_by = (select private.uid()));

-- ---- feedback --------------------------------------------------------------
grant select, insert on public.feedback to app_api;

create policy feedback_select_student on public.feedback
  for select to app_api
  using (student_id = (select private.uid()));

create policy feedback_select_admin on public.feedback
  for select to app_api
  using (private.is_admin_of(private.complaint_institution(complaint_id)));

create policy feedback_insert_student on public.feedback
  for insert to app_api
  with check (student_id = (select private.uid()) and private.is_owner(complaint_id));

-- ---- Limited-column views (deliberately run with the view OWNER's rights) --
-- These expose ONLY the agreed fields and apply their own row filter.
-- security_barrier stops callers' predicates from leaking rows past the filter.

create or replace view public.v_complaint_student
with (security_barrier = true) as
select c.id as complaint_id,
       u.full_name as student_full_name
from public.complaints c
join public.users u on u.id = c.student_id
where private.is_admin_of(c.institution_id)
   or private.is_active_assignee(c.id);

create or replace view public.v_complaint_assigned_staff
with (security_barrier = true) as
select a.complaint_id,
       u.full_name as staff_full_name,
       d.name      as department_name
from public.assignments a
join public.complaints c      on c.id = a.complaint_id
join public.users u           on u.id = a.staff_id
join public.staff_profiles sp on sp.user_id = a.staff_id
join public.departments d     on d.id = sp.department_id
where a.is_active
  and (private.is_admin_of(c.institution_id) or private.is_owner(c.id));

grant select on public.v_complaint_student, public.v_complaint_assigned_staff to app_api;

-- ---- Final lockdown re-assertion (tables created after migration 01) -------
revoke all on all tables    in schema public from anon, authenticated;
revoke all on all sequences in schema public from anon, authenticated;
revoke all on all functions in schema public from anon, authenticated;
