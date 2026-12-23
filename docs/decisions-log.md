# CampusCare — Decisions & Doc-Change Log

PDFs (SRS / Use-Case / ER / Architecture, all v1.1) are **not** being edited now. Everything below is
applied in code and will be folded into the docs **once, before final submission** (as v1.2).

## A. Team-confirmed decisions (Milestone 1)

| # | Decision | Affects |
|---|---|---|
| 1 | Role name is `university_admin` everywhere (ER figure said `admin`) | ER |
| 2 | Feedback allowed when status is `Resolved` **or** `Closed` (max 1 per complaint) | SRS FR-15, ER |
| 3 | Student signup via `auth.users` trigger: validates email domain, hardcodes `role='student'` and the seeded institution, creates `users` + `student_profiles` | SRS 6.1, Architecture (replaces `POST /api/auth/register`) |
| 4 | `institutions.email_domain` added (placeholder `university.edu.in`) | ER |
| 5 | `institution_id` added to `student_profiles` and `staff_profiles`; `UNIQUE (institution_id, enrollment_number)` and `(institution_id, staff_code)` | ER, SRS |
| 6 | `users.must_change_password` and `users.is_verified` added | ER, SRS 6.2 |
| 7 | `department_id` and `final_category` nullable until Admin review; department derived from `final_category`; students see `predicted_category` as "AI Suggested" until finalized | ER, UC-06 |
| 8 | Building list (Pydantic enum + DB CHECK): Academic Block A, Academic Block B, Lab Block, Library, Admin Block, Hostel, Cafeteria, Sports Complex, Campus Grounds | SRS 16 |
| 9 | Transition matrix (see below) | SRS 8.3 |
| 10 | Profile/reference RLS: own rows; admin manages own institution; staff see only the reporting student's `full_name`; students see only assigned staff `full_name` + department name | ER 5 |
| 11 | Connection strategy: `app_api` role, Data API grants revoked, transaction-mode pooler + `request.jwt.claims`, DB triggers, isolated `service_role` module | SRS 14, Architecture, ER 5 |
| 12 | Image uploads only through FastAPI (byte validation) | Architecture |
| 13 | Dev setup: migrations via merged PRs to one shared dev project; tests = pytest + runnable SQL (no pgTAP/Docker) | Process |

### Transition matrix (enforced by trigger)

| From | To | Actor |
|---|---|---|
| Submitted | Under Review / Assigned / Rejected | Admin |
| Under Review | Assigned / Rejected | Admin |
| Assigned | In Progress | Staff (active assignee) |
| Assigned | Rejected | Admin |
| Assigned | Assigned (reassign) | Admin |
| In Progress | Resolved (mandatory note) | Staff (active assignee) |
| In Progress | Assigned (reassign, new staff must acknowledge) | Admin |
| Resolved | Closed | Admin |
| Closed, Rejected | — terminal — | — |

## B. Implementation refinements added while writing the SQL (please confirm or object)

1. **`app_api` is a LOGIN role** the backend connects as (instead of `SET LOCAL ROLE` from a privileged login). Forgetting a role switch can therefore never silently bypass RLS.
2. **Staff have no direct UPDATE on `complaints`** (ER 5 says they do). Status changes happen by inserting `status_history`, validated by trigger, which then updates `complaints.status`. Column-level grants limit Admin edits to `final_category`/`final_priority`.
3. **Admin provisions Staff under the Admin's own RLS context.** `service_role` is limited to (a) Auth admin API user creation and (b) Storage upload/signed URLs. Staff/Admin auth users carry `app_metadata.campuscare_provisioned = true` so the signup trigger skips them.
4. **Review edit windows:** `final_category` editable only in Submitted / Under Review; `final_priority` editable until Resolved. Submitted content and AI fields are immutable.
5. **Required fields:** `room_detail` is mandatory; enrollment numbers are stored upper-case; `departments.name` is restricted to the six categories (Admin edits description / `is_active` only).
6. **Unverified or deactivated users get no access** at the RLS layer (`is_active` AND `is_verified`).
7. **Admin cannot deactivate their own account.**
8. **Deferred check:** an `Assigned`/`In Progress` ticket must always have an active assignment at commit time.
9. **Resolved (team):** deactivating a Staff account also bans their Supabase Auth login (`banned_until`) through the isolated `service_role` module, in addition to the DB-level denial. To be built with the Admin staff-management endpoint (PATCH /api/staff).
10. **Bug found by tests, fixed in migration 07:** the student SELECT policy used a sub-query, so `INSERT … RETURNING` of a new complaint was rejected. Policy now checks the row's own columns.
11. **First-admin seeding** is a one-off owner-connection script (`backend/scripts/seed_admin.py`), idempotent, refusing to promote existing accounts.
12. **Test approach:** pytest DB suite (rolled-back transactions, opt-in via env) plus a paste-into-SQL-editor script; no Docker or pgTAP. RLS denials on UPDATE show up as 0 rows affected (row hidden), not as an error; this is expected and the API must treat "0 rows" as 404/403.
13. **Migration 08 (found on real Supabase):** Auth's `POST /auth/v1/admin/users` fires the `AFTER INSERT` signup trigger before `raw_app_meta_data` is attached, so the trigger also checks `raw_user_meta_data ->> 'campuscare_provisioned'`. `seed_admin.py` (and the later staff-provisioning code) therefore sends `campuscare_provisioned: true` in BOTH `app_metadata` and `user_metadata`. The flag only marks accounts the backend itself provisioned; the `users` row is still inserted separately, under the Admin's RLS context (or the owner connection for the first admin).

## C. Team-confirmed decisions (Milestone 3: FastAPI skeleton)

| # | Decision | Affects |
|---|---|---|
| 14 | JWT verification: signature, expiry, issuer (derived from `SUPABASE_URL`) and audience `authenticated`. Asymmetric keys via JWKS (ES256/RS256); HS256 accepted only if the legacy `SUPABASE_JWT_SECRET` is configured. Only the verified `sub` is trusted | Architecture |
| 15 | Role, `institution_id`, `is_active`, `is_verified` always come from `public.users` (`GET /api/auth/me`); 403 for inactive, unverified or profile-less accounts. Roles in the token or browser are never trusted | SRS 14, Architecture |
| 16 | One transaction per request as `app_api` through the transaction pooler (port 6543) with `request.jwt.claims` set per request; rollback on any error. No app-side pool for now (add `psycopg_pool` if benchmarks show connect latency) | Architecture |
| 17 | `service_role` is read only by `backend/app/core/service_role.py` (a test enforces this). Built so far: Auth ban/unban for deactivated Staff. Banning blocks sign-in and refresh; already-issued tokens live until expiry but the DB `is_active` check denies them immediately | SRS 14, Architecture |
| 18 | `POST /api/auth/change-password {new_password 8-72 chars}` changes the password through Supabase using the user's own token and clears `must_change_password` only if Supabase accepts it (flag update first, rolled back on rejection). Replaces "update the password directly with Supabase from `/profile`" | Architecture (`/profile`) |
| 19 | Seeded first admin: `admin@paruluniversity.ac.in` (starts with `must_change_password = true`) | Process |

## D. Team-confirmed decisions (Milestone 4: frontend auth)

| # | Decision | Affects |
|---|---|---|
| 20 | `@supabase/ssr` cookie sessions; no tokens in localStorage; browser uses Supabase for Auth only, all application data goes through FastAPI with a Bearer token | Architecture |
| 21 | Route guards: middleware only refreshes the session and sends signed-out visitors to `/login`; server-side layouts call `GET /api/auth/me` to resolve the trusted role and redirect (wrong role to `/unauthorized`) | Architecture (page map) |
| 22 | Tailwind CSS + minimal shadcn/ui primitives (auth forms, cards, alerts) | Process |
| 23 | Site/redirect URLs are env-driven (`NEXT_PUBLIC_SITE_URL`, default `http://localhost:3000`; backend on `http://localhost:8000`); Vercel URL added later | Process |
| 24 | Standard Supabase email confirmation and recovery with "check your email" screens; custom SMTP to be configured before the demo | SRS 6.1 |
| 25 | Any user with `must_change_password = true` is redirected to `/change-password` before any dashboard; the page calls `POST /api/auth/change-password`. The password-recovery link also lands on `/change-password` | SRS 6.2 |

## E. Frontend implementation decisions (Milestone 4 build; please confirm or object)

| # | Decision | Affects |
|---|---|---|
| 26 | Next.js is pinned to v15 (`create-next-app@15`), so the guard file is `frontend/src/middleware.ts`. Newer Next versions rename it to `proxy.ts`; do not upgrade without renaming | Architecture, Process |
| 27 | `/` is a redirect hub with no page of its own: no session goes to `/login`, otherwise the user goes to the dashboard for their database role. There is no public landing page in M4 | Architecture (page map: Landing) |
| 28 | Server pages cannot clear cookies, so a 401 or 403 from `GET /api/auth/me` redirects to `GET /auth/signout?reason=expired\|inactive`, a route handler that signs out and sends the user to `/login?error=...` with a notice. A GET sign-out allows logout CSRF; accepted for V1 | Architecture |
| 29 | Login never reveals whether an email exists: wrong password and unknown email show the same message, and the reset form always says "if an account exists". The only specific messages are "confirm your email first" and "account inactive", which Supabase returns only after a correct password | SRS 6.1, 14 |
| 30 | Registration sends `user_metadata {full_name, enrollment_number, programme, semester?}` to `supabase.auth.signUp`. "Database error saving new user" is shown as a friendly message about the email domain and duplicate enrollment number. `NEXT_PUBLIC_EMAIL_DOMAIN` is a UI hint only; the trigger is authoritative | SRS 6.1 |
| 31 | Email links use the PKCE flow and only finish signing in when opened in the same browser that requested them. A failed exchange goes to `/login?error=callback` with guidance (the email may already be confirmed). Supabase Redirect URLs for dev: `http://localhost:3000/auth/callback` and `http://localhost:3000/**`; the wildcard must be replaced by exact production URLs before the Vercel deploy | SRS 6.1, Process |
| 32 | Route structure: the `(app)` layout enforces session, active/verified and `must_change_password` through a cached `requireMe()`; each portal layout (`student`, `staff`, `admin`) enforces its role; `/change-password` sits outside `(app)` because it is the one page a flagged user may open. `/auth/callback` only redirects to internal paths (`safeNext`) | Architecture |
| 33 | `apiFetch(path, token)` adds the Bearer token; a 401 in the browser signs the user out. Server code validates with `supabase.auth.getUser()` and only then reads the access token. Tokens are never stored outside the `@supabase/ssr` cookies and never logged | Architecture, SRS 14 |
| 34 | Pure logic is unit-tested with Vitest: role to landing path, safe `next` validation, and the redirect decision rules (`guardDecision`) | Process, SRS 15 |
| 35 | UI: Tailwind plus minimal shadcn/ui (button, input, label, card, alert); labelled fields with native HTML validation, 44px touch targets, visible loading and disabled states; password length 8 to 72 characters on both register and change-password | SRS NFR01, NFR02 |
| 36 | A page-level `error.tsx` shows "Something went wrong" instead of a raw crash when the API is unreachable | Architecture |