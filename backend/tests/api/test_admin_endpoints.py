"""Staff and department endpoints against a real (rolled-back) database. Supabase Auth is faked."""
import uuid

import httpx
import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app.core import service_role
from app.core.config import settings
from app.core.db import get_db
from app.core.security import get_claims
from app.main import app
from helpers import PROV, create_auth_user, tag

from test_security import SECRET, make_token

DOWN = httpx.ConnectError("down")


class DictConn:
    """The test connection returns tuples; the API expects dict rows. rollback() mimics the real connection's."""
    def __init__(self, conn):
        self.conn = conn

    def execute(self, q, p=None):
        return self.conn.cursor(row_factory=dict_row).execute(q, p)

    def rollback(self):
        self.conn.execute("rollback to savepoint api")


@pytest.fixture
def api(db, w, monkeypatch):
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


class FakeAuth:
    """Replaces service_role: no real Supabase call. create() adds an auth.users row so the foreign key works."""
    def __init__(self, db, admin):
        self.db, self.admin = db, admin
        self.created, self.deleted, self.banned, self.unbanned = [], [], [], []
        self.create_error = self.ban_error = None

    def create(self, email, password, full_name):
        if self.create_error:
            raise self.create_error
        uid = create_auth_user(self.db, email, app_meta=PROV)   # switches to the owner role...
        self.db.as_user(self.admin)                              # ...so switch back to the admin
        self.created.append({"id": str(uid), "email": email, "password": password})
        return str(uid)

    def ban(self, user_id):
        if self.ban_error:
            raise self.ban_error
        self.banned.append(str(user_id))


@pytest.fixture
def fake(db, w, monkeypatch):
    f = FakeAuth(db, w.admin)
    monkeypatch.setattr(service_role, "create_auth_user", f.create)
    monkeypatch.setattr(service_role, "delete_auth_user", lambda uid: f.deleted.append(str(uid)))
    monkeypatch.setattr(service_role, "ban_user", f.ban)
    monkeypatch.setattr(service_role, "unban_user", lambda uid: f.unbanned.append(str(uid)))
    return f


def hdr(uid):
    return {"Authorization": f"Bearer {make_token(sub=str(uid))}"}


def dept(db, w, name="Electrical"):
    db.owner()
    return db.one("select id from public.departments where institution_id = %s and name = %s", (w.inst, name))


def new_body(db, w, **over):
    return {"full_name": "New Person", "email": f"new-{tag()}@{w.domain}", "department_id": str(dept(db, w)),
            "staff_code": f"N{tag()}", **over}


def staff_row(db, uid):
    db.owner()
    return db.one("select u.role, u.is_active, u.is_verified, u.must_change_password, sp.staff_code, u.full_name "
                  "from public.users u join public.staff_profiles sp on sp.user_id = u.id where u.id = %s", (uid,))


# ---- access -------------------------------------------------------------------------------
@pytest.mark.parametrize("who", ["stu_a", "staff_a"])
def test_non_admin_gets_403_on_every_endpoint(api, db, w, fake, who):
    h, x = hdr(getattr(w, who)), str(uuid.uuid4())
    assert api.get("/api/staff", headers=h).status_code == 403
    assert api.post("/api/staff", headers=h, json=new_body(db, w)).status_code == 403
    assert api.patch(f"/api/staff/{x}", headers=h, json={"full_name": "X"}).status_code == 403
    assert api.get("/api/departments", headers=h).status_code == 403
    assert api.patch(f"/api/departments/{x}", headers=h, json={"is_active": False}).status_code == 403
    assert fake.created == [] and fake.banned == []


# ---- create staff -------------------------------------------------------------------------
def test_create_staff_happy_path(api, db, w, fake):
    body = new_body(db, w, email=f"  New.Person-{tag()}@{w.domain.upper()}  ")
    r = api.post("/api/staff", headers=hdr(w.admin), json=body)
    assert r.status_code == 201, r.text
    out = r.json()
    assert r.headers["cache-control"] == "no-store"
    assert len(out["temporary_password"]) >= 12 and out["must_change_password"] is True
    assert out["email"] == body["email"].strip().lower() and out["department_name"] == "Electrical"
    assert fake.created == [{"id": out["id"], "email": out["email"], "password": out["temporary_password"]}]
    assert staff_row(db, out["id"]) == ("staff", True, True, True, body["staff_code"], "New Person")
    assert out["temporary_password"] not in api.get("/api/staff", headers=hdr(w.admin)).text   # shown once, never again


def test_wrong_email_domain_is_422_and_creates_no_login(api, db, w, fake):
    r = api.post("/api/staff", headers=hdr(w.admin), json=new_body(db, w, email="x@gmail.com"))
    assert r.status_code == 422 and f"@{w.domain}" in r.json()["detail"] and fake.created == []


def test_wrong_or_inactive_department_creates_no_login(api, db, w, fake):
    assert api.post("/api/staff", headers=hdr(w.admin), json=new_body(db, w, department_id=str(uuid.uuid4()))).status_code == 404
    db.owner()
    other = db.one("insert into public.institutions (name, code, email_domain) values ('Other', %s, 'other.test') returning id", (f"O-{tag()}",))
    foreign = db.one("insert into public.departments (institution_id, name) values (%s, 'Electrical') returning id", (other,))
    assert api.post("/api/staff", headers=hdr(w.admin), json=new_body(db, w, department_id=str(foreign))).status_code == 404
    db.as_user(w.admin)
    db.sql("update public.departments set is_active = false where id = %s", (dept(db, w, "Equipment"),))
    r = api.post("/api/staff", headers=hdr(w.admin), json=new_body(db, w, department_id=str(dept(db, w, "Equipment"))))
    assert r.status_code == 422 and fake.created == []


def test_duplicate_staff_code_is_409_and_the_new_login_is_deleted(api, db, w, fake):
    db.owner()
    taken = db.one("select staff_code from public.staff_profiles where user_id = %s", (w.staff_a,))
    body = new_body(db, w, staff_code=taken)
    r = api.post("/api/staff", headers=hdr(w.admin), json=body)
    assert r.status_code == 409 and "violates" not in r.text
    assert fake.deleted == [fake.created[0]["id"]]          # compensation
    db.owner()
    assert db.one("select count(*) from public.users where email = %s", (body["email"],)) == 0


def test_email_that_already_has_a_login_is_409(api, db, w, fake):
    fake.create_error = service_role.AuthUserExists()
    r = api.post("/api/staff", headers=hdr(w.admin), json=new_body(db, w))
    assert r.status_code == 409 and "already has a login" in r.json()["detail"]


def test_auth_failure_leaves_no_rows(api, db, w, fake):
    fake.create_error = DOWN
    body = new_body(db, w)
    assert api.post("/api/staff", headers=hdr(w.admin), json=body).status_code == 502
    db.owner()
    assert db.one("select count(*) from public.staff_profiles where staff_code = %s", (body["staff_code"],)) == 0
    assert db.one("select count(*) from public.users where email = %s", (body["email"],)) == 0


# ---- edit, deactivate, reactivate ---------------------------------------------------------
def test_edit_name_department_and_code(api, db, w, fake):
    code = f"E{tag()}"
    r = api.patch(f"/api/staff/{w.staff_a}", headers=hdr(w.admin),
                  json={"full_name": " Renamed ", "department_id": str(dept(db, w, "Housekeeping")), "staff_code": code})
    assert r.status_code == 200
    assert (r.json()["full_name"], r.json()["department_name"], r.json()["staff_code"]) == ("Renamed", "Housekeeping", code)
    assert fake.banned == fake.unbanned == []                 # no Auth call unless is_active is sent


def test_edit_rejects_empty_body_duplicate_code_and_unknown_staff(api, db, w):
    h = hdr(w.admin)
    assert api.patch(f"/api/staff/{w.staff_a}", headers=h, json={}).status_code == 422
    assert api.patch(f"/api/staff/{w.staff_a}", headers=h, json={"email": "a@b.co"}).status_code == 422
    assert api.patch(f"/api/staff/{uuid.uuid4()}", headers=h, json={"full_name": "X"}).status_code == 404
    assert api.patch(f"/api/staff/{w.stu_a}", headers=h, json={"full_name": "X"}).status_code == 404   # students are not staff
    db.owner()
    other = db.one("select staff_code from public.staff_profiles where user_id = %s", (w.staff_b,))
    assert api.patch(f"/api/staff/{w.staff_a}", headers=h, json={"staff_code": other}).status_code == 409


def test_deactivate_bans_and_reactivate_unbans(api, db, w, fake):
    r = api.patch(f"/api/staff/{w.staff_a}", headers=hdr(w.admin), json={"is_active": False})
    assert r.status_code == 200 and fake.banned == [str(w.staff_a)] and staff_row(db, w.staff_a)[1] is False
    assert api.get("/api/auth/me", headers=hdr(w.staff_a)).status_code == 403          # database blocks them at once
    r = api.patch(f"/api/staff/{w.staff_a}", headers=hdr(w.admin), json={"is_active": True})
    assert r.status_code == 200 and fake.unbanned == [str(w.staff_a)] and staff_row(db, w.staff_a)[1] is True


def test_failed_ban_rolls_the_change_back(api, db, w, fake):
    fake.ban_error = httpx.HTTPStatusError("boom", request=None, response=None)
    r = api.patch(f"/api/staff/{w.staff_a}", headers=hdr(w.admin), json={"is_active": False, "full_name": "Half Saved"})
    assert r.status_code == 502
    assert staff_row(db, w.staff_a)[1] is True and staff_row(db, w.staff_a)[5] != "Half Saved"


def test_admin_cannot_deactivate_self(api, w, fake):
    r = api.patch(f"/api/staff/{w.admin}", headers=hdr(w.admin), json={"is_active": False})
    assert r.status_code == 400 and "own account" in r.json()["detail"] and fake.banned == []


# ---- departments --------------------------------------------------------------------------
def test_list_departments_counts_active_staff_only(api, db, w):
    h = hdr(w.admin)
    before = {d["name"]: d["staff_count"] for d in api.get("/api/departments", headers=h).json()}
    assert len(before) == 6
    db.as_user(w.admin)
    db.sql("update public.users set is_active = false where id = %s", (w.plumber,))
    after = {d["name"]: d["staff_count"] for d in api.get("/api/departments", headers=h).json()}
    assert after["Plumbing"] == before["Plumbing"] - 1


def test_patch_department_description_and_active_flag(api, db, w):
    h, did = hdr(w.admin), dept(db, w)
    r = api.patch(f"/api/departments/{did}", headers=h, json={"description": "  Fans and lights  ", "is_active": False})
    assert r.status_code == 200 and (r.json()["description"], r.json()["is_active"]) == ("Fans and lights", False)
    r = api.patch(f"/api/departments/{did}", headers=h, json={"is_active": True})
    assert (r.json()["description"], r.json()["is_active"]) == ("Fans and lights", True)   # unsent fields stay
    assert api.patch(f"/api/departments/{did}", headers=h, json={"description": ""}).json()["description"] == ""


def test_patch_department_rejects_bad_bodies_and_hidden_rows(api, db, w):
    h, did = hdr(w.admin), dept(db, w)
    assert api.patch(f"/api/departments/{did}", headers=h, json={}).status_code == 422
    assert api.patch(f"/api/departments/{did}", headers=h, json={"name": "Hacked"}).status_code == 422
    assert api.patch(f"/api/departments/{uuid.uuid4()}", headers=h, json={"is_active": False}).status_code == 404
    db.owner()
    other = db.one("insert into public.institutions (name, code, email_domain) values ('Other', %s, 'other.test') returning id", (f"O-{tag()}",))
    foreign = db.one("insert into public.departments (institution_id, name) values (%s, 'Electrical') returning id", (other,))
    assert api.patch(f"/api/departments/{foreign}", headers=h, json={"is_active": False}).status_code == 404   # RLS: 0 rows -> 404
    db.owner()
    assert db.one("select is_active from public.departments where id = %s", (foreign,)) is True
