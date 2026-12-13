-- =============================================================================
-- CampusCare M1 — RLS / state-machine verification (plain SQL, no tools needed)
-- =============================================================================
-- HOW TO RUN: paste the whole file into the Supabase SQL Editor (runs as `postgres`) and Run.
--   * Success: a NOTICE "ALL N CHECKS PASSED" (open the editor's Messages/Notices output).
--   * Failure: an error naming the first check that failed.
-- SAFE: everything runs inside a sub-transaction that is rolled back at the end, so no
-- rows are left behind (the append-only tables are never touched permanently).
-- This is the quick team-wide check; the full suite lives in backend/tests/db (pytest).
-- =============================================================================

-- Run one statement AS a user ('app_api' + JWT claims) / as anon / as the owner; returns 'OK' or the error text.
create or replace function pg_temp.try_as(p_uid uuid, p_sql text, p_role text default 'app_api')
returns text language plpgsql as $f$
declare v_msg text;
begin
  perform set_config('request.jwt.claims',
                     case when p_uid is null then '' else json_build_object('sub', p_uid)::text end, true);
  if p_role <> 'owner' then execute format('set local role %I', p_role); end if;
  begin
    execute p_sql;
    v_msg := 'OK';
  exception when others then
    v_msg := sqlerrm;
  end;
  reset role;
  perform set_config('request.jwt.claims', '', true);
  return v_msg;
end $f$;

-- Run a query AS a user and return its first column (as text).
create or replace function pg_temp.val_as(p_uid uuid, p_sql text, p_role text default 'app_api')
returns text language plpgsql as $f$
declare v text;
begin
  perform set_config('request.jwt.claims',
                     case when p_uid is null then '' else json_build_object('sub', p_uid)::text end, true);
  execute format('set local role %I', p_role);
  execute p_sql into v;
  reset role;
  perform set_config('request.jwt.claims', '', true);
  return v;
end $f$;

create or replace function pg_temp.check(p_name text, p_ok boolean)
returns void language plpgsql as $f$
begin
  if p_ok is not true then raise exception 'CHECK FAILED: %', p_name; end if;
end $f$;

do $verify$
declare
  n int := 0;
  v_inst uuid; v_domain text; v_other_inst uuid;
  admin uuid := gen_random_uuid();   stu_a uuid := gen_random_uuid();   stu_b uuid := gen_random_uuid();
  el_a uuid := gen_random_uuid();    el_b uuid := gen_random_uuid();    plumber uuid := gen_random_uuid();
  o_admin uuid := gen_random_uuid(); o_staff uuid := gen_random_uuid();
  c1 uuid; c2 uuid; c3 uuid;
  t text := substr(md5(random()::text), 1, 6);
  r text;
  prov jsonb := '{"campuscare_provisioned": true}';
  ins_c text := 'insert into public.complaints (institution_id, student_id, title, description, building, room_detail, '
             || 'predicted_category, ai_confidence, suggested_priority) select institution_id, id, ''T'', ''D'', ''Library'', ''R'', ';
begin
  select id, email_domain into v_inst, v_domain from public.institutions where is_active order by created_at limit 1;

  -- ---------- fixtures (as owner) ----------
  insert into auth.users (id, email, raw_user_meta_data, email_confirmed_at) values
    (stu_a, 'a'||t||'@'||v_domain, ('{"full_name":"Stu A","enrollment_number":"va'||t||'","programme":"BCA","role":"university_admin"}')::jsonb, now()),
    (stu_b, 'b'||t||'@'||v_domain, ('{"full_name":"Stu B","enrollment_number":"vb'||t||'","programme":"BCA"}')::jsonb, now());
  insert into auth.users (id, email, raw_app_meta_data, email_confirmed_at)
    select u, e||t||'@'||v_domain, prov, now() from (values (admin,'adm'),(el_a,'ela'),(el_b,'elb'),(plumber,'plu')) as x(u, e);
  insert into public.users (id, institution_id, full_name, email, role, is_verified)
    select admin, v_inst, 'Admin', 'adm'||t||'@'||v_domain, 'university_admin', true;
  insert into public.users (id, institution_id, full_name, email, role, is_verified)
    select u, v_inst, 'Staff '||e, e||t||'@'||v_domain, 'staff', true from (values (el_a,'ela'),(el_b,'elb'),(plumber,'plu')) as x(u, e);
  insert into public.staff_profiles (user_id, institution_id, department_id, staff_code)
    select x.u, v_inst, d.id, x.code||t from (values (el_a,'Electrical','EA'),(el_b,'Electrical','EB'),(plumber,'Plumbing','PL')) as x(u, dep, code)
    join public.departments d on d.institution_id = v_inst and d.name = x.dep;

  -- ---------- signup trigger ----------
  perform pg_temp.check('signup forces role=student even if browser sends role=university_admin',
    (select role from public.users where id = stu_a) = 'student'); n := n + 1;
  r := pg_temp.try_as(null, format('insert into auth.users (id, email, raw_user_meta_data) values (gen_random_uuid(), %L, %L)',
        'x'||t||'@gmail.com', '{"full_name":"X","enrollment_number":"1","programme":"BCA"}'), 'owner');
  perform pg_temp.check('signup rejects emails outside the university domain', r like '%registration requires%'); n := n + 1;

  -- ---------- submit as students ----------
  c1 := pg_temp.val_as(stu_a, ins_c || '''Electrical'', 0.9, ''Critical'' from public.users where id = '||quote_literal(stu_a)||' returning id')::uuid;
  c2 := pg_temp.val_as(stu_b, ins_c || '''Unclassified'', null, ''Medium'' from public.users where id = '||quote_literal(stu_b)||' returning id')::uuid;
  perform pg_temp.check('ML-outage fallback: Unclassified complaint saved with NULL confidence',
    (select predicted_category = 'Unclassified' and ai_confidence is null and status = 'Submitted' from public.complaints where id = c2)); n := n + 1;
  perform pg_temp.check('initial status_history row written automatically',
    (select count(*) from public.status_history where complaint_id = c1 and old_status is null and new_status = 'Submitted') = 1); n := n + 1;
  r := pg_temp.try_as(stu_a, format('insert into public.complaints (institution_id, student_id, title, description, building, room_detail, '
        || 'predicted_category, suggested_priority) values (%L, %L, ''T'', ''D'', ''Library'', ''R'', ''Plumbing'', ''Low'')', v_inst, stu_b));
  perform pg_temp.check('student cannot submit on behalf of another student', r <> 'OK'); n := n + 1;
  r := pg_temp.try_as(stu_a, ins_c || '''Unclassified'', 0.9, ''Low'' from public.users where id = '||quote_literal(stu_a)||'');
  perform pg_temp.check('Unclassified cannot carry a confidence score', r like '%complaints_unclassified_conf_chk%'); n := n + 1;

  -- ---------- TC-03 isolation ----------
  perform pg_temp.check('student A sees only own complaints', pg_temp.val_as(stu_a, 'select count(*) from public.complaints') = '1'); n := n + 1;
  perform pg_temp.check('student B cannot see student A complaint',
    pg_temp.val_as(stu_b, format('select count(*) from public.complaints where id = %L', c1)) = '0'); n := n + 1;
  perform pg_temp.check('student cannot read other users', pg_temp.val_as(stu_a, 'select count(*) from public.users') = '1'); n := n + 1;
  r := pg_temp.try_as(stu_a, format('update public.complaints set status = ''Closed'' where id = %L', c1));
  perform pg_temp.check('student cannot change status directly', r like '%permission denied%'); n := n + 1;
  perform pg_temp.check('anon has no table access', pg_temp.try_as(null, 'select * from public.complaints', 'anon') like '%permission denied%'); n := n + 1;
  perform pg_temp.check('authenticated (Data API) has no table access', pg_temp.try_as(null, 'select * from public.users', 'authenticated') like '%permission denied%'); n := n + 1;
  perform pg_temp.check('app_api without claims sees nothing', pg_temp.val_as(null, 'select count(*) from public.complaints') = '0'); n := n + 1;
  perform pg_temp.check('app_api cannot delete', pg_temp.try_as(admin, 'delete from public.complaints') like '%permission denied%'); n := n + 1;

  -- ---------- admin review + assignment ----------
  r := pg_temp.try_as(admin, format('insert into public.assignments (complaint_id, staff_id, assigned_by) values (%L, %L, %L)', c1, el_a, admin));
  perform pg_temp.check('cannot assign before Admin confirms the category', r like '%confirm the final category%'); n := n + 1;
  r := pg_temp.try_as(admin, format('update public.complaints set final_category = ''Electrical'', final_priority = ''Critical'' where id = %L', c1));
  perform pg_temp.check('admin can confirm category and priority', r = 'OK'); n := n + 1;
  perform pg_temp.check('department derived from final_category',
    (select d.name from public.complaints c join public.departments d on d.id = c.department_id where c.id = c1) = 'Electrical'); n := n + 1;
  r := pg_temp.try_as(admin, format('update public.complaints set predicted_category = ''Plumbing'' where id = %L', c1));
  perform pg_temp.check('AI prediction cannot be overwritten by admin', r like '%permission denied%'); n := n + 1;
  r := pg_temp.try_as(admin, format('insert into public.assignments (complaint_id, staff_id, assigned_by) values (%L, %L, %L)', c1, plumber, admin));
  perform pg_temp.check('wrong-department staff cannot be assigned', r like '%not in the complaint%department%'); n := n + 1;
  r := pg_temp.try_as(admin, format($q$insert into public.status_history (complaint_id, changed_by, old_status, new_status, remarks)
                                       values (%L, %L, 'Submitted', 'Assigned', 'x')$q$, c1, admin));
  perform pg_temp.check('Assigned status needs an assignment made in the same transaction', r like '%new active assignment%'); n := n + 1;
  r := pg_temp.try_as(admin, format($q$
        insert into public.assignments (complaint_id, staff_id, assigned_by) values (%L, %L, %L);
        insert into public.status_history (complaint_id, changed_by, old_status, new_status, remarks) values (%L, %L, 'Submitted', 'Assigned', 'To Staff A')$q$,
        c1, el_a, admin, c1, admin));
  perform pg_temp.check('admin can assign (assignment + history in one transaction)', r = 'OK'); n := n + 1;
  perform pg_temp.check('status is now Assigned', (select status from public.complaints where id = c1) = 'Assigned'); n := n + 1;

  -- ---------- staff isolation + work ----------
  perform pg_temp.check('assigned staff sees exactly their ticket', pg_temp.val_as(el_a, 'select count(*) from public.complaints') = '1'); n := n + 1;
  perform pg_temp.check('other staff sees nothing', pg_temp.val_as(el_b, 'select count(*) from public.complaints') = '0'); n := n + 1;
  perform pg_temp.check('staff cannot read the student row (only name via view)',
    pg_temp.val_as(el_a, format('select count(*) from public.users where id = %L', stu_a)) = '0'
    and pg_temp.val_as(el_a, format('select student_full_name from public.v_complaint_student where complaint_id = %L', c1)) = 'Stu A'); n := n + 1;
  r := pg_temp.try_as(el_b, format($q$insert into public.status_history (complaint_id, changed_by, old_status, new_status)
                                        values (%L, %L, 'Assigned', 'In Progress')$q$, c1, el_b));
  perform pg_temp.check('another staff member cannot progress the ticket', r <> 'OK'); n := n + 1;
  r := pg_temp.try_as(el_a, format($q$insert into public.status_history (complaint_id, changed_by, old_status, new_status, remarks)
                                        values (%L, %L, 'Assigned', 'Resolved', 'skipped')$q$, c1, el_a));
  perform pg_temp.check('staff cannot skip In Progress', r like '%not allowed%'); n := n + 1;
  r := pg_temp.try_as(el_a, format($q$insert into public.status_history (complaint_id, changed_by, old_status, new_status)
                                        values (%L, %L, 'Assigned', 'In Progress')$q$, c1, el_a));
  perform pg_temp.check('staff can move to In Progress', r = 'OK'); n := n + 1;
  r := pg_temp.try_as(el_a, format($q$insert into public.status_history (complaint_id, changed_by, old_status, new_status, remarks)
                                        values (%L, %L, 'In Progress', 'Resolved', '  ')$q$, c1, el_a));
  perform pg_temp.check('resolution note is mandatory', r <> 'OK'); n := n + 1;
  r := pg_temp.try_as(stu_a, format('insert into public.feedback (complaint_id, student_id, rating) values (%L, %L, 5)', c1, stu_a));
  perform pg_temp.check('feedback blocked before Resolved', r like '%Resolved or Closed%'); n := n + 1;
  r := pg_temp.try_as(el_a, format($q$insert into public.status_history (complaint_id, changed_by, old_status, new_status, remarks)
                                        values (%L, %L, 'In Progress', 'Resolved', 'Replaced capacitor')$q$, c1, el_a));
  perform pg_temp.check('staff can resolve with a note', r = 'OK'); n := n + 1;

  -- ---------- feedback + close ----------
  r := pg_temp.try_as(stu_b, format('insert into public.feedback (complaint_id, student_id, rating) values (%L, %L, 5)', c1, stu_b));
  perform pg_temp.check('another student cannot rate this complaint', r <> 'OK'); n := n + 1;
  r := pg_temp.try_as(stu_a, format('insert into public.feedback (complaint_id, student_id, rating, comment) values (%L, %L, 5, ''great'')', c1, stu_a));
  perform pg_temp.check('reporting student can rate once Resolved', r = 'OK'); n := n + 1;
  r := pg_temp.try_as(stu_a, format('insert into public.feedback (complaint_id, student_id, rating) values (%L, %L, 4)', c1, stu_a));
  perform pg_temp.check('duplicate feedback blocked', r like '%feedback_complaint_key%'); n := n + 1;
  r := pg_temp.try_as(admin, format($q$insert into public.status_history (complaint_id, changed_by, old_status, new_status)
                                        values (%L, %L, 'Resolved', 'Closed')$q$, c1, admin));
  perform pg_temp.check('admin can close a resolved ticket', r = 'OK'); n := n + 1;
  r := pg_temp.try_as(admin, format($q$insert into public.status_history (complaint_id, changed_by, old_status, new_status, remarks)
                                        values (%L, %L, 'Closed', 'Assigned', 'reopen')$q$, c1, admin));
  perform pg_temp.check('closed is terminal', r like '%not allowed%'); n := n + 1;
  r := pg_temp.try_as(admin, format('update public.status_history set remarks = ''edited'' where complaint_id = %L', c1));
  perform pg_temp.check('status_history cannot be edited', r like '%permission denied%'); n := n + 1;
  r := pg_temp.try_as(null, format('delete from public.status_history where complaint_id = %L', c1), 'owner');
  perform pg_temp.check('status_history is append-only even for the owner', r like '%append-only%'); n := n + 1;

  -- ---------- ML classification by admin ----------
  r := pg_temp.try_as(admin, format('update public.complaints set final_category = ''Unclassified'', final_priority = ''Low'' where id = %L', c2));
  perform pg_temp.check('final_category can never be Unclassified', r <> 'OK'); n := n + 1;
  r := pg_temp.try_as(admin, format('update public.complaints set final_category = ''Plumbing'', final_priority = ''Medium'' where id = %L', c2));
  perform pg_temp.check('admin can classify an Unclassified complaint', r = 'OK'
    and (select predicted_category from public.complaints where id = c2) = 'Unclassified'); n := n + 1;

  -- ---------- cross-institution ----------
  insert into public.institutions (name, code, email_domain) values ('Other '||t, 'OTH-'||t, 'other-'||t||'.test') returning id into v_other_inst;
  insert into public.departments (institution_id, name) values (v_other_inst, 'Electrical');
  insert into auth.users (id, email, raw_app_meta_data, email_confirmed_at)
    values (o_admin, 'oa'||t||'@other-'||t||'.test', prov, now()), (o_staff, 'os'||t||'@other-'||t||'.test', prov, now());
  insert into public.users (id, institution_id, full_name, email, role, is_verified)
    values (o_admin, v_other_inst, 'O Admin', 'oa'||t||'@other-'||t||'.test', 'university_admin', true),
           (o_staff, v_other_inst, 'O Staff', 'os'||t||'@other-'||t||'.test', 'staff', true);
  insert into public.staff_profiles (user_id, institution_id, department_id, staff_code)
    select o_staff, v_other_inst, id, 'X'||t from public.departments where institution_id = v_other_inst;
  perform pg_temp.check('other institution admin sees none of our complaints',
    pg_temp.val_as(o_admin, 'select count(*) from public.complaints') = '0'); n := n + 1;
  perform pg_temp.check('our admin sees only our institution',
    pg_temp.val_as(admin, format('select count(*) from public.users where institution_id = %L', v_other_inst)) = '0'); n := n + 1;
  c3 := pg_temp.val_as(stu_a, ins_c || '''Electrical'', 0.8, ''Low'' from public.users where id = '||quote_literal(stu_a)||' returning id')::uuid;
  perform pg_temp.try_as(admin, format('update public.complaints set final_category = ''Electrical'', final_priority = ''Low'' where id = %L', c3));
  r := pg_temp.try_as(admin, format('insert into public.assignments (complaint_id, staff_id, assigned_by) values (%L, %L, %L)', c3, o_staff, admin));
  perform pg_temp.check('cannot assign staff from another institution', r like '%another institution%'); n := n + 1;

  -- Roll everything back (sub-transaction) so the database is left untouched.
  raise exception using errcode = 'P0001', message = '__rollback__';
exception when others then
  if sqlerrm = '__rollback__' then
    raise notice 'ALL % CHECKS PASSED (all test data rolled back)', n;
  else
    raise;
  end if;
end
$verify$;
