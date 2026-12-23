"""GET /api/auth/me and POST /api/auth/change-password against a real (rolled-back) database."""
import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app.api import auth as auth_module
from app.core.config import settings
from app.core.db import get_db
from app.core.security import get_claims
from app.main import app
from helpers import create_student

from test_security import SECRET, make_token


class DictConn:
    """The test connection returns tuples; the API expects dict rows."""
    def __init__(self, conn):
        self.conn = conn

    def execute(self, q, p=None):
        return self.conn.cursor(row_factory=dict_row).execute(q, p)


@pytest.fixture
def client(db, w, monkeypatch):
    monkeypatch.setattr(settings, "supabase_jwt_secret", SECRET)

    def test_get_db(claims: dict = Depends(get_claims)):   # same behaviour as app.core.db.get_db, inside the test transaction
        db.as_user(claims["sub"])
        db.conn.execute("savepoint api")
        try:
            yield DictConn(db.conn)
        except Exception:
            db.conn.execute("rollback to savepoint api")   # what the real dependency's rollback does
            raise

    app.dependency_overrides[get_db] = test_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def auth(uid, **claims):
    return {"Authorization": f"Bearer {make_token(sub=str(uid), **claims)}"}


def test_me_returns_the_database_role_not_the_token_role(client, w):
    forged = dict(role="university_admin", app_metadata={"role": "university_admin"})
    r = client.get("/api/auth/me", headers=auth(w.stu_a, **forged))
    body = r.json()
    assert r.status_code == 200 and body["role"] == "student" and body["institution_id"] == str(w.inst)
    assert "password" not in body


@pytest.mark.parametrize("who,role", [("admin", "university_admin"), ("staff_a", "staff")])
def test_me_for_admin_and_staff(client, w, who, role):
    r = client.get("/api/auth/me", headers=auth(getattr(w, who)))
    assert r.status_code == 200 and r.json()["role"] == role


def test_unknown_deactivated_and_unverified_users_get_403(client, db, w):
    assert client.get("/api/auth/me", headers=auth("22222222-2222-2222-2222-222222222222")).status_code == 403
    unverified = create_student(db, w.domain, confirmed=False)
    assert client.get("/api/auth/me", headers=auth(unverified)).status_code == 403
    db.as_user(w.admin)
    db.sql("update public.users set is_active = false where id = %s", (w.staff_a,))
    assert client.get("/api/auth/me", headers=auth(w.staff_a)).status_code == 403


class FakeSupabase:
    def __init__(self, status):
        self.status, self.calls = status, []

    def put(self, url, **kw):
        self.calls.append((url, kw))
        return type("R", (), {"status_code": self.status})()


def _flag(db, uid):
    db.owner()
    return db.one("select must_change_password from public.users where id = %s", (uid,))


def test_change_password_clears_the_flag_after_supabase_accepts(client, db, w, monkeypatch):
    fake = FakeSupabase(200)
    monkeypatch.setattr(auth_module.httpx, "put", fake.put)
    assert _flag(db, w.staff_a) is True                       # provisioned staff start flagged
    headers = auth(w.staff_a)
    r = client.post("/api/auth/change-password", headers=headers, json={"new_password": "a-new-strong-pass"})
    assert r.status_code == 200
    url, kw = fake.calls[0]
    assert url == "https://test-ref.supabase.co/auth/v1/user"
    assert kw["headers"]["Authorization"] == headers["Authorization"]   # the user's own token, not service_role
    assert kw["json"] == {"password": "a-new-strong-pass"}
    assert _flag(db, w.staff_a) is False


def test_flag_stays_set_when_supabase_rejects_the_new_password(client, db, w, monkeypatch):
    monkeypatch.setattr(auth_module.httpx, "put", FakeSupabase(422).put)
    r = client.post("/api/auth/change-password", headers=auth(w.staff_a), json={"new_password": "a-new-strong-pass"})
    assert r.status_code == 400
    assert _flag(db, w.staff_a) is True


def test_short_passwords_never_reach_supabase(client, w, monkeypatch):
    fake = FakeSupabase(200)
    monkeypatch.setattr(auth_module.httpx, "put", fake.put)
    r = client.post("/api/auth/change-password", headers=auth(w.staff_a), json={"new_password": "short"})
    assert r.status_code == 422 and fake.calls == []
