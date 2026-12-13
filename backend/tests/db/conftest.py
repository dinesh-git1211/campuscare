"""
Fixtures for the database-level tests.

Safety design
-------------
* Opt-in: tests only run when CAMPUSCARE_DB_TESTS=1 and TEST_DATABASE_URL is set.
* Every test runs inside ONE transaction that is ROLLED BACK at the end, so nothing
  is ever written to the shared dev project (even the append-only tables).
* The connection is the project OWNER (postgres) because fixtures must create
  auth.users rows. Each test then does `SET LOCAL ROLE app_api` + sets the JWT claims
  to act as a specific user, exactly like the FastAPI backend will.
"""
import os

import psycopg
import pytest

from helpers import DB, World, build_world


@pytest.fixture
def db():
    dsn = os.environ.get("TEST_DATABASE_URL")
    if os.environ.get("CAMPUSCARE_DB_TESTS") != "1" or not dsn:
        pytest.skip("Set CAMPUSCARE_DB_TESTS=1 and TEST_DATABASE_URL to run DB tests (see tests/README.md)")
    conn = psycopg.connect(dsn, autocommit=False, prepare_threshold=None)
    try:
        yield DB(conn)
    finally:
        conn.rollback()
        conn.close()


@pytest.fixture
def w(db) -> World:
    return build_world(db)
