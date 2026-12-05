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
  if coalesce(new.raw_app_meta_data ->> 'campuscare_provisioned', '') = 'true'
     or coalesce(new.raw_user_meta_data ->> 'campuscare_provisioned', '') = 'true' then
    return new;
  end if;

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