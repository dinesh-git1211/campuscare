# CampusCare — database tests (pytest)

These tests prove the database rules from the SRS: TC-03 isolation, TC-08 fallback (DB side), the
status state machine, mandatory notes, append-only history, and the Data API lockdown.

## Safety first
* Every test runs inside **one transaction that is rolled back**. Nothing is ever saved to the shared dev
  project (not even the append-only tables).
* Tests only run when you opt in, so a normal `pytest` never touches a database by accident.
* Point them at the **dev** project only. Never production.

## One-time setup
```bash
cd backend
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-test.txt
```

## Run
Use the project's **owner (postgres)** connection string, direct (port 5432) or session pooler, not the
`app_api` string and not the transaction pooler. The tests create fake `auth.users` rows and then switch to
`app_api` themselves, exactly like the backend does.

```bash
export CAMPUSCARE_DB_TESTS=1
export TEST_DATABASE_URL="postgresql://postgres.<project-ref>:<owner-password>@db.rrrghikimhjcssuowlgn.supabase.co:5432/postgres"
pytest -q                       # everything
pytest -q tests/db/test_tc03_isolation.py     # one file
pytest -q -k "reassign"                       # by name
```
Windows PowerShell: `$env:CAMPUSCARE_DB_TESTS=1; $env:TEST_DATABASE_URL="..."`.

## What is covered
| File | Covers |
|---|---|
| `test_signup_trigger.py` | domain check, forged role/institution ignored, duplicates, verification flag |
| `test_tc03_isolation.py` | student/staff/admin/cross-institution isolation, limited-column views, `anon`/`authenticated` lockout, no DELETE/TRUNCATE |
| `test_tc08_ml_fallback.py` | `Unclassified` + NULL confidence saves, AI fields immutable, manual-review count, `final_category` never `Unclassified` |
| `test_state_machine.py` | 7 allowed + 30 forbidden transitions, mandatory notes, assignments, reassignment, append-only, feedback, users guard |

The API half of TC-08 (FastAPI catching an ML timeout and still returning success) is added in
`tests/api/` once `POST /api/complaints` exists.

## No Python? Use the SQL version
`supabase/verification/01_rls_and_state_machine_checks.sql` (paste into the Supabase SQL Editor) runs 43
of the most important checks and rolls everything back.
