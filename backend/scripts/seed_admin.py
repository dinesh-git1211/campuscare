#!/usr/bin/env python3
"""
Seed the FIRST University Admin for CampusCare. Safe to re-run (idempotent).

What it does
------------
1. Creates the Supabase Auth user through the Auth admin API (service_role key) with
   app_metadata {"campuscare_provisioned": true}, so the student-signup trigger skips it.
2. Inserts the matching public.users row (role = university_admin, verified,
   must_change_password = true) using an OWNER database connection. This is a one-off
   deployment/setup task, which is why it is the only place that writes users rows without an
   Admin's RLS context.

Safety rules
------------
* Re-running with the same email changes nothing ("already seeded", exit 0).
* It never promotes an existing account: if the email already belongs to a student/staff
  user, or to an Auth account that was not created by this provisioning flow, it aborts.
* The password is never accepted on the command line (shell history). Provide it via the
  SEED_ADMIN_PASSWORD env var, or let the script generate one and print it ONCE.
* Secrets come from the environment only; nothing is written to disk.

Usage (from the repo's backend/ folder)
---------------------------------------
    pip install "psycopg[binary]"
    export SUPABASE_URL="https://<project-ref>.supabase.co"
    export SUPABASE_SERVICE_ROLE_KEY="<service role key>"
    export SEED_DATABASE_URL="postgresql://postgres:<owner password>@db.<project-ref>.supabase.co:5432/postgres"
    python scripts/seed_admin.py --email admin@youruni.edu.in --name "Campus Admin" --dry-run
    python scripts/seed_admin.py --email admin@youruni.edu.in --name "Campus Admin"

SEED_DATABASE_URL must be the project OWNER (postgres) connection, NOT the app_api role.
Use the direct (5432) or session-pooler connection string from the Supabase dashboard.
Rotate the printed password on first login (the account is flagged must_change_password).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import sys
import urllib.error
import urllib.request
from urllib.parse import urlparse

try:
    import psycopg
except ImportError:  # pragma: no cover
    sys.exit('Missing dependency. Run: pip install "psycopg[binary]"')

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PROVISIONED_FLAG = "campuscare_provisioned"


def die(msg: str, code: int = 2):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        die(f"environment variable {name} is not set (see the usage notes at the top of this file)")
    return value


def create_auth_user(base_url: str, service_key: str, email: str, password: str, full_name: str) -> str:
    body = json.dumps({
        "email": email,
        "password": password,
        "email_confirm": True,
        "app_metadata": {PROVISIONED_FLAG: True},
        "user_metadata": {"full_name": full_name, PROVISIONED_FLAG: True},
    }).encode()
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/auth/v1/admin/users", data=body, method="POST",
        headers={"apikey": service_key, "Authorization": f"Bearer {service_key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:300]
        die(f"Supabase Auth admin API returned HTTP {e.code}: {detail}")
    except urllib.error.URLError as e:
        die(f"could not reach {base_url}: {e.reason}")
    if not data.get("id"):
        die("Auth admin API response did not contain a user id")
    return data["id"]


def main() -> int:
    ap = argparse.ArgumentParser(description="Seed the first CampusCare University Admin (idempotent).")
    ap.add_argument("--email", required=True, help="Admin login email")
    ap.add_argument("--name", required=True, help="Admin full name")
    ap.add_argument("--institution-code", default="DEMO-UNI", help="institutions.code to attach to (default: DEMO-UNI)")
    ap.add_argument("--dry-run", action="store_true", help="Check everything, change nothing")
    args = ap.parse_args()

    email = args.email.strip().lower()
    name = args.name.strip()
    if not EMAIL_RE.match(email):
        die("--email is not a valid email address")
    if not name:
        die("--name must not be empty")

    supabase_url = require_env("SUPABASE_URL")
    service_key = require_env("SUPABASE_SERVICE_ROLE_KEY")
    db_url = require_env("SEED_DATABASE_URL")
    host = urlparse(supabase_url).hostname or ""
    if urlparse(supabase_url).scheme != "https" and host not in ("localhost", "127.0.0.1"):
        die("SUPABASE_URL must use https")

    with psycopg.connect(db_url, autocommit=False, prepare_threshold=None) as conn:
        inst = conn.execute("select id, name from public.institutions where code = %s", (args.institution_code,)).fetchone()
        if not inst:
            die(f"no institution with code {args.institution_code!r}; did migration 06 run?")
        inst_id, inst_name = inst

        existing = conn.execute("select id, role, institution_id from public.users where lower(email) = %s", (email,)).fetchone()
        if existing:
            uid, role, existing_inst = existing
            if role == "university_admin" and existing_inst == inst_id:
                print(f"Already seeded: {email} is a university_admin of {inst_name!r} (id {uid}). Nothing to do.")
                return 0
            die(f"{email} already exists as role {role!r} (institution {existing_inst}). Refusing to change it.")

        auth_row = conn.execute(
            "select id, raw_app_meta_data ->> %s from auth.users where lower(email) = %s", (PROVISIONED_FLAG, email)).fetchone()
        password = None
        if auth_row:
            auth_id, flag = auth_row
            if flag != "true":
                die(f"an Auth account for {email} exists but was NOT created by this provisioning flow "
                    "(for example a self-registered account). Refusing to promote it; choose another email.")
            print(f"Found an Auth user for {email} left by an earlier incomplete run (id {auth_id}); reusing it.")
            plan = "insert the missing public.users row"
        else:
            auth_id = None
            plan = "create the Auth user and the public.users row"

        if args.dry_run:
            print(f"[dry-run] institution: {inst_name!r} ({args.institution_code})")
            print(f"[dry-run] would {plan} for {email} as university_admin. No changes made.")
            return 0

        if auth_id is None:
            password = os.environ.get("SEED_ADMIN_PASSWORD", "").strip()
            generated = not password
            if generated:
                password = secrets.token_urlsafe(18)
            elif len(password) < 12:
                die("SEED_ADMIN_PASSWORD must be at least 12 characters")
            auth_id = create_auth_user(supabase_url, service_key, email, password, name)
            print(f"Created Auth user {email} (id {auth_id}).")
            if not generated:
                password = None  # user already knows it; never echo it back

        conn.execute(
            "insert into public.users (id, institution_id, full_name, email, role, is_active, is_verified, must_change_password) "
            "values (%s, %s, %s, %s, 'university_admin', true, true, true) on conflict (id) do nothing",
            (auth_id, inst_id, name, email),
        )
        conn.commit()

    print(f"Seeded university_admin {email} for {inst_name!r}.")
    if password:
        print("\n  Temporary password (shown ONCE, copy it now):\n  " + password +
              "\n  Sign in and change it immediately; the account is flagged must_change_password.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
