# CampusCare M5a: Staff & Department management manual test checklist

Save as `docs/m5a-manual-test-checklist.md`. Tick each box as you go.

## Before you start
- [ ] `backend/.env` has the real `SUPABASE_SERVICE_ROLE_KEY` (the staff endpoints need it; nothing else new)
- [ ] Backend running: from `backend/`, `uvicorn app.main:app --reload --port 8000`
- [ ] Frontend running: from `frontend/`, `npm run dev`
- [ ] Automated checks pass: `pytest -q` (backend, with the DB env vars from `backend/tests/README.md`), `npm test`, `npx tsc --noEmit`, `npm run lint`
- [ ] Admin account: `admin@paruluniversity.ac.in` (already changed its first password in M4)
- [ ] Staff emails must end with the institution's `email_domain` (`select email_domain from public.institutions;`). Examples below use `@paruluniversity.ac.in`
- [ ] A second browser (or a private window) for the staff member's sign-in, so the admin session stays open
- [ ] Use a real inbox only if you want to; staff accounts are created confirmed, so no email is sent

## (a) Admin creates a staff member and copies the temporary password
- [ ] Sign in as the admin and open `/admin/staff`. The admin sub-nav shows Dashboard, Staff, Departments, with Staff marked as the current page
- [ ] Click "Add staff". Fill in name `Test Electrician`, email `test.electrician@paruluniversity.ac.in`, department Electrical, code `EL-T1`
- [ ] Click "Create staff account". The form closes and a marked box shows the email and a temporary password (16 characters)
- [ ] Click "Copy password". You see "Copied." Paste it into a notes window to confirm
- [ ] The box says the password cannot be shown again
- [ ] Reload the page. The password is gone and cannot be found anywhere on the page
- [ ] DevTools, Application tab: Local Storage and Session Storage hold no password
- [ ] The new person is in the list with status Active and "Password change pending"
- [ ] Database check (Supabase SQL Editor): `select u.email, u.role, u.is_active, u.is_verified, u.must_change_password, sp.staff_code from public.users u join public.staff_profiles sp on sp.user_id = u.id where u.email = 'test.electrician@paruluniversity.ac.in';` shows role `staff`, active, verified, `must_change_password = true`

## (b) The staff member signs in and is forced to change the password
In the second browser:
- [ ] Sign in at `/login` with the new email and the temporary password. You land on `/change-password` titled "Set a new password"
- [ ] Type `http://localhost:3000/staff/dashboard` in the address bar. You are sent back to `/change-password`
- [ ] Save a new password (8 to 72 characters). You land on `/staff/dashboard`
- [ ] Back in the admin browser, reload `/admin/staff`. "Password change pending" is gone for this person

## (c) Friendly errors
In the admin browser, "Add staff":
- [ ] Wrong domain: email `x@gmail.com`. You see "Staff email must end with @paruluniversity.ac.in." and no account is created
- [ ] Duplicate staff code: reuse `EL-T1` with a new email. You see "That staff code is already in use." and the form stays open with your values
- [ ] Duplicate email: reuse `test.electrician@paruluniversity.ac.in` with a new code. You see a friendly "already has a login account" or "already in use" message, not a technical error
- [ ] The Supabase dashboard (Authentication, Users) shows no leftover user for the failed attempts. The duplicate-code attempt creates and then removes a login: it must come back within a second or two, not after about 15 seconds
- [ ] Blank name or code (spaces only): the browser blocks the submit

## (d) Deactivate and reactivate
- [ ] On the test person, click "Deactivate". A confirmation appears first; "Cancel" closes it and changes nothing
- [ ] Confirm "Yes, deactivate". The status becomes Inactive and the page says "Test Electrician deactivated."
- [ ] Staff browser: the open session is denied. Reload `/staff/dashboard`: you land on `/login` with the "inactive" notice
- [ ] Staff browser: signing in again is blocked ("This account is inactive. Contact your university admin.")
- [ ] Supabase dashboard (Authentication, Users): the user shows as banned
- [ ] Admin browser: "Reactivate", then "Yes, reactivate". Status becomes Active
- [ ] Staff browser: signing in works again with the new password, straight to `/staff/dashboard`

## (e) The admin cannot deactivate their own account
- [ ] The admin is not in the staff list, so there is no button to try
- [ ] PowerShell, using the admin token (`python -m scripts.get_token admin@paruluniversity.ac.in`): `Invoke-RestMethod -Method Patch "http://localhost:8000/api/staff/<admin id>" -Headers @{Authorization="Bearer $t"} -ContentType 'application/json' -Body '{"is_active":false}'`. You get a 400 "You cannot deactivate your own account."
- [ ] `/api/auth/me` still works for the admin afterwards

## (f) Wrong roles are sent away
- [ ] Signed in as a student: open `/admin/staff` and `/admin/departments`. Both show "Access denied" at `/unauthorized`
- [ ] Signed in as the staff member: same result
- [ ] Signed out: both go to `/login`
- [ ] A student or staff token calling `GET /api/staff` or `GET /api/departments` directly gets 403

## (g) Departments
- [ ] Open `/admin/departments`. Six departments show, each with status, active-staff count and description
- [ ] The Electrical count includes the test staff member while Active, and drops by one while deactivated
- [ ] "Edit description": change the text, Save. You see "Description saved." Reload: the new text is still there
- [ ] Clear the description (empty), Save. Reload: it shows "No description yet."
- [ ] "Deactivate" on Equipment: the warning appears first. Confirm. Status becomes Inactive. Reload: still Inactive
- [ ] While Equipment is inactive: in "Add staff" the Equipment option is shown as inactive and cannot be chosen
- [ ] "Activate" Equipment again. Reload: Active

## Extra checks
- [ ] Edit a staff member: change only the name; Save. Only the name changes. Changing the staff code to another person's code shows "That staff code is already in use."
- [ ] Move a staff member to another department. The count of both departments updates after a reload
- [ ] Stop the backend and reload `/admin/staff`. You see "Something went wrong", not a raw crash. Restart and click "Try again"
- [ ] Phone width (DevTools, 375px): both pages show cards with no sideways scrolling. At about 800px and wider the staff list is a table
- [ ] Keyboard only: Tab reaches every button and field in a sensible order with a visible focus ring. After closing an edit or confirmation, focus returns to the button that opened it
- [ ] Screen reader or DevTools accessibility tree: results such as "Description saved." and "Ann Lee deactivated." are announced
- [ ] Browser DevTools, Network tab: the response of the create request has `Cache-Control: no-store`. No request URL contains a password
- [ ] The backend terminal shows no password and no request body
