# CampusCare M4: Frontend Auth manual test checklist

Save as `docs/m4-manual-test-checklist.md`. Tick each box as you go.

## Before you start
- [ ] Backend running: from `backend/`, `uvicorn app.main:app --reload --port 8000` (`http://localhost:8000/health` shows `{"status":"ok"}`)
- [ ] Frontend running: from `frontend/`, `npm run dev` (`http://localhost:3000`)
- [ ] Supabase: Site URL `http://localhost:3000`; Redirect URLs include `http://localhost:3000/auth/callback` and `http://localhost:3000/**`; Confirm email ON; signups ON
- [ ] `frontend/.env.local` filled in; `NEXT_PUBLIC_EMAIL_DOMAIN` equals `institutions.email_domain`
- [ ] Automated checks pass: `npm test`, `npx tsc --noEmit`, `npm run lint`
- [ ] Use a normal browser window for each test. Do not open email links in a different browser or device
- [ ] The built-in Supabase mailer is rate-limited (a few emails per hour). Do not repeat email tests rapidly

## (a) Seeded admin: forced password change
Account: `admin@paruluniversity.ac.in` (starts with `must_change_password = true`)
- [ ] Sign in at `/login`. You land on `/change-password` titled "Set a new password"
- [ ] There is a Sign out button on this page
- [ ] Type `http://localhost:3000/admin/dashboard` in the address bar. You are sent back to `/change-password`
- [ ] Type `http://localhost:3000/profile`. You are sent back to `/change-password`
- [ ] Submit two different passwords. You see "Passwords do not match."
- [ ] Submit fewer than 8 characters. The browser blocks the submit
- [ ] Submit your current password again. You see "That password was not accepted..." and stay on the page
- [ ] Submit a new strong password (8 to 72 characters). You land on `/admin/dashboard` showing "Welcome, ..." and "Signed in as University Admin"
- [ ] Sign out, then sign in with the new password. You go straight to `/admin/dashboard` with no password prompt
- [ ] Database check (Supabase SQL Editor): `select must_change_password from public.users where email = 'admin@paruluniversity.ac.in';` returns `false`

## (b) Student registration and first sign-in
Use a real inbox on the university email domain.
- [ ] Open `/register`. Submit with a non-university email. You see the friendly "We could not create your account..." message
- [ ] Submit with mismatched passwords. You see "Passwords do not match." under Confirm password
- [ ] Submit valid details. You see "Check your email" with the address shown, and no session exists
- [ ] Register again with the same enrollment number but another university email. You see the friendly error (duplicate enrollment)
- [ ] Before confirming, sign in with the new account. You see "Please confirm your email first..."
- [ ] Open the confirmation email and click the link **in the same browser**. You land on `/student/dashboard` ("Signed in as Student")
- [ ] Sign out, then sign in again. You land on `/student/dashboard`
- [ ] Optional: confirm in a different browser. You land on `/login` with the "could not be completed in this browser" notice, and signing in with the password works

## (c) Wrong role
Signed in as the student:
- [ ] Open `/admin/dashboard`. You see "Access denied" at `/unauthorized`
- [ ] Open `/staff/dashboard`. You see "Access denied"
- [ ] Click "Go to my dashboard". You land on `/student/dashboard`

## (d) Deactivated or unverified user
Run in the Supabase SQL Editor (you act as the owner, which is allowed). Use the student's email.

Deactivated:
- [ ] While signed in as the student, run `update public.users set is_active = false where email = '<student email>';`
- [ ] Reload `/student/dashboard`. You land on `/login` with "Your account is inactive or not verified..."
- [ ] Sign in again. You land on `/login` with the same notice
- [ ] Restore: `update public.users set is_active = true where email = '<student email>';`

Unverified:
- [ ] Run `update public.users set is_verified = false where email = '<student email>';`
- [ ] Sign in. You end on `/login` with the inactive/unverified notice
- [ ] Restore: `update public.users set is_verified = true where email = '<student email>';`

## (e) Forgot password
- [ ] Open `/reset-password`. Submit the student's email. You see "Check your email"
- [ ] Repeat with an email that does not exist. You see the same screen (nothing is revealed)
- [ ] Open the reset email link in the same browser. You land on `/change-password` titled "Change your password" (not the forced title)
- [ ] Save a new password. You land on `/student/dashboard`
- [ ] Sign out. The old password no longer works; the new one does

## (f) Signed-out visits
Sign out first.
- [ ] `/student/dashboard` goes to `/login`
- [ ] `/staff/dashboard` goes to `/login`
- [ ] `/admin/dashboard` goes to `/login`
- [ ] `/profile` goes to `/login`
- [ ] `/change-password` goes to `/login`
- [ ] `/` goes to `/login`
- [ ] `/unauthorized`, `/register` and `/reset-password` stay reachable

## Extra checks
- [ ] Sign-in with a wrong password shows "Incorrect email or password." (the same for an unknown email)
- [ ] `/auth/callback` opened with no code goes to `/login` with the callback notice
- [ ] `/profile` shows name, email and role, and "Change password" opens `/change-password`
- [ ] Stop the backend and reload a dashboard. You see "Something went wrong", not a raw crash. Restart the backend and click "Try again"
- [ ] Phone width (browser DevTools, 375px): no sideways scrolling on any page
- [ ] Keyboard only: Tab reaches every field and button in order with a visible focus ring, and Enter submits the form
- [ ] Browser DevTools, Application tab: no `sb-...` token is in Local Storage (only cookies)
