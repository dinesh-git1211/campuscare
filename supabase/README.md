# CampusCare — Supabase (Milestone 1: Database Foundation)

All schema changes live in `supabase/migrations/` as numbered SQL files and reach the shared
**dev** Supabase project only through merged PRs. Never edit tables by hand in the dashboard.

## Migration order

| File | What it does |
|---|---|
| `…01_roles_and_schemas.sql` | `private` schema, `app_api` role, revokes all Data API access for `anon`/`authenticated` |
| `…02_core_tables.sql` | 9 tables, constraints, composite tenant FKs, indexes, partial unique index |
| `…03_helper_functions.sql` | `private.uid()`, role/institution/ownership helpers used by policies |
| `…04_triggers.sql` | Signup trigger, status state machine, immutability, assignment integrity |
| `…05_rls_policies.sql` | RLS policies, minimal grants, limited-column views |
| `…06_seed_reference_data.sql` | 1 placeholder university + 6 departments |
| `…07_fix_student_select_policy.sql` | Fix found by the tests: students could not `INSERT … RETURNING` their own complaint |

## Applying to the dev project (no Docker needed)

```bash
npx supabase login
npx supabase link --project-ref <dev-project-ref>
npx supabase db push
```

Alternative: paste each file, in order, into the Supabase **SQL Editor**.
Then run `supabase/verification/00_schema_smoke.sql` (every row must show `ok = true`) and
`supabase/verification/01_rls_and_state_machine_checks.sql` (expects the notice `ALL 43 CHECKS PASSED`).
The full pytest suite is described in `backend/tests/README.md`.

## One-time manual steps (never committed)

1. **Enable the app role login** (SQL Editor, choose a strong password, store it in the backend secret store):
   ```sql
   ALTER ROLE app_api WITH LOGIN PASSWORD '<strong password>';
   ```
   FastAPI then connects as `app_api.<project-ref>` via the transaction pooler (port 6543).
2. **Swap the placeholder university** (name + student email domain):
   ```sql
   UPDATE public.institutions
      SET name = 'Your University', email_domain = 'youruni.edu.in'
    WHERE code = 'DEMO-UNI';
   ```
3. **Auth settings**: keep "Confirm email" ON and public signups ON (the `auth.users` trigger enforces
   the domain and hardcodes the student role). Configure custom SMTP before demos; the built-in
   mailer is heavily rate-limited.
4. **Seed the first University Admin** with the idempotent script (safe to re-run):
   ```bash
   cd backend && pip install "psycopg[binary]"
   export SUPABASE_URL="https://<project-ref>.supabase.co"
   export SUPABASE_SERVICE_ROLE_KEY="<service role key>"
   export SEED_DATABASE_URL="postgresql://postgres:<owner password>@db.<project-ref>.supabase.co:5432/postgres"
   python scripts/seed_admin.py --email admin@youruni.edu.in --name "Campus Admin" --dry-run   # check first
   python scripts/seed_admin.py --email admin@youruni.edu.in --name "Campus Admin"
   ```
   It prints a one-time temporary password (or set `SEED_ADMIN_PASSWORD`, 12+ characters). The account is
   flagged `must_change_password`; sign in and change it immediately. It refuses to touch an existing
   student/staff account or an Auth account it did not create.

## How requests must reach the database

FastAPI verifies the JWT, then in **one transaction per request** runs:

```sql
SELECT set_config('request.jwt.claims', '{"sub":"<verified user uuid>"}', true);
-- ... queries as app_api, subject to RLS ...
```

Because the connection itself is `app_api` (NOBYPASSRLS, no extra privileges), forgetting the
`set_config` returns no rows, and nothing can bypass RLS.

## Assign / reassign / status change (single transaction, this exact order)

1. `UPDATE complaints SET final_category, final_priority …` (Admin review; department is derived by trigger)
2. `UPDATE assignments SET is_active = false …` (only when reassigning)
3. `INSERT INTO assignments …` (active)
4. `INSERT INTO status_history (complaint_id, changed_by, old_status, new_status, remarks)`

`complaints.status` is changed **only** by step 4 (the trigger validates actor, transition and remarks,
then updates the status). Direct status updates are rejected.
