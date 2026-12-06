# CampusCare backend (FastAPI)

Run everything from `backend/`.

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-test.txt
cp .env.example .env                                   # Windows: copy .env.example .env  (then fill it in)
uvicorn app.main:app --reload --port 8000
```

`DATABASE_URL` must use the `app_api` login (enable it once: see `supabase/README.md`, step 1) through the
transaction pooler, port 6543.

## Manual check
```bash
curl http://localhost:8000/health
python -m scripts.get_token admin@paruluniversity.ac.in     # asks for the password, prints an access token
curl http://localhost:8000/api/auth/me -H "Authorization: Bearer <token>"
curl -X POST http://localhost:8000/api/auth/change-password -H "Authorization: Bearer <token>" \
     -H "Content-Type: application/json" -d '{"new_password": "a-new-strong-pass"}'
```
Expected: `/me` shows `role: university_admin` and `must_change_password: true`; after the password change it is `false`.
(PowerShell: use `curl.exe`, and put the JSON body in a file with `-d @body.json`.)

## Tests
```bash
pytest -q tests/api/test_security.py tests/api/test_service_role.py     # no database needed
export CAMPUSCARE_DB_TESTS=1 TEST_DATABASE_URL="postgresql://postgres:<owner password>@db.<ref>.supabase.co:5432/postgres"
pytest -q                                  # everything (DB tests roll back; see tests/README.md)
```
