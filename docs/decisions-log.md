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
