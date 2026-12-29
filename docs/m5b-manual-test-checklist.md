# CampusCare M5b: Student complaint submission and tracking manual test checklist

Save as `docs/m5b-manual-test-checklist.md`. Tick each box as you go.

## Before you start
- [ ] Supabase Storage has a bucket `complaint-photos` with **Public off** (limit 5 MB; types `image/jpeg, image/png, image/webp`; no policies)
- [ ] `backend/.env` has the real `SUPABASE_SERVICE_ROLE_KEY`
- [ ] `pip install -r requirements.txt` done; `git ls-files backend/ml_artifacts` lists `category_classifier.joblib`
- [ ] `pytest -q` (with the DB env vars), `pytest tests/ml -q`, `npm test`, `npx tsc --noEmit`, `npm run lint` pass
- [ ] Backend and frontend running. The backend log shows no "ML model artifact not found" warning
- [ ] Two student accounts, one admin, one active Electrical staff member

## (a) Submit
- [ ] Sign in as student 1. The dashboard and navigation link to "New complaint" and "My complaints"
- [ ] Submit without a photo. You land on the detail page: status Submitted, one "Submitted" timeline entry
- [ ] Submit with a JPG, then a PNG and a WEBP. Each photo shows on the detail page
- [ ] "Ceiling fan not working" shows category "Electrical (AI Suggested)"
- [ ] Title "Sparking socket" shows Priority Critical
- [ ] Database: `image_url` holds a path like `<institution id>/<random>.jpg`, not a link

## (b) Rejected input
- [ ] A GIF or HEIC photo is refused with a friendly message
- [ ] A text file renamed to `.png` is refused ("must be a JPG, PNG or WEBP image") and no complaint appears
- [ ] A photo over 5 MB is refused
- [ ] Empty or space-only title, description or room is blocked
- [ ] Press Submit quickly twice: only one complaint is created

## (c) ML fallback
- [ ] Stop the backend, rename `backend/ml_artifacts/category_classifier.joblib`, start it again, submit. It saves and shows "Awaiting review"
- [ ] Rename the file back and restart

## (d) Privacy and roles
- [ ] Student 2's "My complaints" does not show student 1's reports
- [ ] Student 2 opening student 1's complaint URL sees the 404 page
- [ ] Staff and admin opening `/student/complaints` get `/unauthorized`
- [ ] A staff or admin token on `GET /api/complaints` gets 403
- [ ] In the bucket, a file's public URL does not open; the detail page link does, and stops working after 5 minutes (reload gives a new one)

## (e) Reach Resolved (until M5c exists)
Submit a new complaint as student 1. Copy its id from the URL. In the Supabase SQL Editor (dev project only), paste the id into this block and run it. Change the admin email if yours differs.

```sql
do $$
declare
  v_id    uuid := 'PASTE-COMPLAINT-ID-HERE';
  v_admin uuid;
  v_staff uuid;
begin
  select id into v_admin from public.users where email = 'admin@paruluniversity.ac.in';
  select u.id into v_staff
    from public.users u
    join public.staff_profiles sp on sp.user_id = u.id
    join public.departments d on d.id = sp.department_id
   where u.is_active and u.is_verified and d.is_active and d.name = 'Electrical'
   limit 1;
  if v_staff is null then raise exception 'Create an active Electrical staff member first (/admin/staff)'; end if;

  perform set_config('request.jwt.claims', json_build_object('sub', v_admin)::text, true);
  update public.complaints set final_category = 'Electrical', final_priority = 'Medium' where id = v_id;
  insert into public.assignments (complaint_id, staff_id, assigned_by) values (v_id, v_staff, v_admin);
  insert into public.status_history (complaint_id, changed_by, old_status, new_status, remarks)
  values (v_id, v_admin, 'Submitted', 'Assigned', 'Assigned (test data)');

  perform set_config('request.jwt.claims', json_build_object('sub', v_staff)::text, true);
  insert into public.status_history (complaint_id, changed_by, old_status, new_status)
  values (v_id, v_staff, 'Assigned', 'In Progress');
  insert into public.status_history (complaint_id, changed_by, old_status, new_status, remarks)
  values (v_id, v_staff, 'In Progress', 'Resolved', 'Replaced the capacitor (test data)');
end $$;
```
- [ ] The query succeeds. If it fails, nothing changes (the block is one transaction)
- [ ] Reload the detail page: status Resolved, timeline shows Assigned, In Progress and Resolved with remarks, and "Assigned to" shows the staff name and Electrical

## (f) Feedback
- [ ] Before Resolved there is no rating form (a direct `POST .../feedback` answers 409)
- [ ] Open the Resolved complaint in two tabs. In tab 1 choose a rating, add a comment, send. The form is replaced by your rating
- [ ] In tab 2 send again: "You have already rated this complaint."

## (g) Layout and accessibility
- [ ] At 375px: form, list and detail have no sideways scrolling
- [ ] Keyboard only: every field, rating button and list card is reachable with a visible focus ring
- [ ] With the backend stopped, a student page shows "Something went wrong"
