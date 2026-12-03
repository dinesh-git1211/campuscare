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

## Applying to the dev project (no Docker needed)

```bash
npx supabase login
npx supabase link --project-ref <dev-project-ref>
npx supabase db push
```

Alternative: paste each file, in order, into the Supabase **SQL Editor**.
Then run `supabase/verification/00_schema_smoke.sql`; every row must show `ok = true`.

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
4. **Seed the first University Admin** (Auth admin API, with `app_metadata.campuscare_provisioned = true`,
   then insert its `users` row with role `university_admin`, `is_verified = true`). A script for this
   comes in the next step. Rotate the credentials immediately after first login.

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
