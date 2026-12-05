-- =============================================================================
-- CampusCare M1 / 07 — Fix: students could not INSERT ... RETURNING their own complaint
-- =============================================================================
-- Found by the automated tests. complaints_select_student (migration 05) called
-- private.is_owner(id), which looks the complaint up with a sub-query. For
-- `INSERT ... RETURNING`, Postgres re-checks the SELECT policy on the NEW row, but a
-- STABLE function cannot see the row being inserted by the same statement, so the
-- insert was rejected. The policy now checks the row's own columns directly.
-- (Other policies are unaffected: they only read rows that already exist.)
-- =============================================================================

drop policy if exists complaints_select_student on public.complaints;

create policy complaints_select_student on public.complaints
  for select to app_api
  using (student_id = (select private.uid())
         and institution_id = (select private.current_institution_id())
         and (select private.current_role_name()) = 'student');
