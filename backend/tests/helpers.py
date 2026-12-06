"""Shared helpers: acting as a user, building a small world, driving a complaint."""
from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from types import SimpleNamespace

import psycopg
from psycopg.types.json import Jsonb

PROV = {"campuscare_provisioned": True}   # app_metadata flag: signup trigger skips these users

TABLES = ["institutions", "users", "departments", "student_profiles", "staff_profiles",
          "complaints", "assignments", "status_history", "feedback"]

MOVE_SQL = ("insert into public.status_history (complaint_id, changed_by, old_status, new_status, remarks) "
            "values (%s, %s, %s, %s, %s)")


def tag() -> str:
    return uuid.uuid4().hex[:8]


class DB:
    def __init__(self, conn):
        self.conn = conn

    # ---- plain execution ----------------------------------------------------
    def sql(self, q, p=None):
        return self.conn.execute(q, p)

    def one(self, q, p=None):
        row = self.conn.execute(q, p).fetchone()
        if row is None:
            return None
        return row[0] if len(row) == 1 else row

    def rows(self, q, p=None):
        return self.conn.execute(q, p).fetchall()

    # ---- who am I? ------------------------------------------------------------
    def owner(self):
        self.conn.execute("reset role")
        self.conn.execute("select set_config('request.jwt.claims', '', true)")

    def as_user(self, uid):
        """Act exactly like the backend: app_api role + verified JWT claims."""
        self.owner()
        claims = json.dumps({"sub": str(uid), "role": "authenticated"})
        self.conn.execute("select set_config('request.jwt.claims', %s, true)", (claims,))
        self.conn.execute("set local role app_api")

    def as_app_api_without_claims(self):
        self.owner()
        self.conn.execute("set local role app_api")

    def as_role(self, role: str):
        assert role in ("anon", "authenticated")
        self.owner()
        self.conn.execute(f"set local role {role}")

    # ---- expected failures ----------------------------------------------------
    def fails(self, q, p=None, match=None):
        """Run a statement that MUST fail; the transaction stays usable afterwards."""
        self.conn.execute("savepoint _expect_fail")
        try:
            self.conn.execute(q, p)
        except psycopg.Error as e:
            self.conn.execute("rollback to savepoint _expect_fail")
            msg = str(e)
            if match and not re.search(match, msg, re.I | re.S):
                raise AssertionError(f"failed, but with an unexpected error.\n  wanted: {match}\n  got:    {msg}") from None
            return msg
        self.conn.execute("rollback to savepoint _expect_fail")
        raise AssertionError(f"expected an error but the statement succeeded: {q[:150]}")

    # ---- convenience --------------------------------------------------------------
    def visible_complaints(self, uid) -> set:
        self.as_user(uid)
        return {r[0] for r in self.rows("select id from public.complaints")}


@dataclass
class World:
    db: DB
    inst: uuid.UUID
    domain: str
    admin: uuid.UUID
    staff_a: uuid.UUID    # Electrical
    staff_b: uuid.UUID    # Electrical (second person)
    plumber: uuid.UUID    # Plumbing
    stu_a: uuid.UUID
    stu_b: uuid.UUID


# ---- account builders -----------------------------------------------------------
def create_auth_user(db, email, meta=None, app_meta=None, confirmed=True) -> uuid.UUID:
    uid = uuid.uuid4()
    db.owner()
    db.sql("insert into auth.users (id, email, raw_user_meta_data, raw_app_meta_data, email_confirmed_at) "
           "values (%s, %s, %s, %s, case when %s then now() else null end)",
           (uid, email, Jsonb(meta or {}), Jsonb(app_meta or {}), confirmed))
    return uid


def student_meta(enrollment=None, name="Test Student", programme="BCA", semester="6", **extra):
    return {"full_name": name, "enrollment_number": enrollment or f"BCA{tag()}",
            "programme": programme, "semester": semester, **extra}


def create_student(db, domain, *, confirmed=True, enrollment=None, meta=None) -> uuid.UUID:
    t = tag()
    return create_auth_user(db, f"student-{t}@{domain}", meta or student_meta(enrollment),
                            confirmed=confirmed)


def create_admin(db, inst, domain) -> uuid.UUID:
    t = tag()
    email = f"admin-{t}@{domain}"
    uid = create_auth_user(db, email, app_meta=PROV)
    db.sql("insert into public.users (id, institution_id, full_name, email, role, is_verified) "
           "values (%s, %s, 'Test Admin', %s, 'university_admin', true)", (uid, inst, email))
    return uid


def create_staff(db, admin, dept_name, code, domain) -> uuid.UUID:
    """Provision staff the way the backend will: Auth user first, profile rows under the Admin's RLS."""
    t = tag()
    email = f"staff-{t}@{domain}"
    uid = create_auth_user(db, email, app_meta=PROV)
    db.as_user(admin)
    db.sql("insert into public.users (id, institution_id, full_name, email, role, is_verified, must_change_password) "
           "select %s, institution_id, %s, %s, 'staff', true, true from public.users where id = %s",
           (uid, f"Staff {code}", email, admin))
    db.sql("insert into public.staff_profiles (user_id, institution_id, department_id, staff_code) "
           "select %s, u.institution_id, d.id, %s from public.users u "
           "join public.departments d on d.institution_id = u.institution_id and d.name = %s "
           "where u.id = %s", (uid, code, dept_name, admin))
    db.owner()
    return uid


def build_world(db) -> World:
    db.owner()
    inst, domain = db.one("select id, email_domain from public.institutions where is_active order by created_at limit 1")
    t = tag()
    admin = create_admin(db, inst, domain)
    return World(
        db=db, inst=inst, domain=domain, admin=admin,
        staff_a=create_staff(db, admin, "Electrical", f"EA{t}", domain),
        staff_b=create_staff(db, admin, "Electrical", f"EB{t}", domain),
        plumber=create_staff(db, admin, "Plumbing", f"PL{t}", domain),
        stu_a=create_student(db, domain),
        stu_b=create_student(db, domain),
    )


def make_second_institution(db) -> SimpleNamespace:
    """A different university with its own admin, staff, student and one complaint."""
    t = tag()
    domain = f"other-{t}.test"
    db.owner()
    inst = db.one("insert into public.institutions (name, code, email_domain) values (%s, %s, %s) returning id",
                  (f"Other Uni {t}", f"OTH-{t}", domain))
    for name in ("Electrical", "Plumbing"):
        db.sql("insert into public.departments (institution_id, name) values (%s, %s)", (inst, name))
    admin = create_admin(db, inst, domain)
    staff = create_staff(db, admin, "Electrical", f"X{t}", domain)
    email = f"student-{t}@{domain}"
    student = create_auth_user(db, email, app_meta=PROV)
    db.sql("insert into public.users (id, institution_id, full_name, email, role, is_verified) "
           "values (%s, %s, 'Other Student', %s, 'student', true)", (student, inst, email))
    db.sql("insert into public.student_profiles (user_id, institution_id, enrollment_number, programme) "
           "values (%s, %s, %s, 'BCA')", (student, inst, f"OTH{t}".upper()))
    complaint = submit(db, student)
    return SimpleNamespace(inst=inst, domain=domain, admin=admin, staff=staff, student=student, complaint=complaint)


# ---- complaint workflow helpers ------------------------------------------------------
def submit(db, student, *, title="Ceiling fan not working", predicted="Electrical", conf=0.9,
           priority="Medium", building="Academic Block B"):
    db.as_user(student)
    return db.one(
        "insert into public.complaints (institution_id, student_id, title, description, building, room_detail, "
        "predicted_category, ai_confidence, suggested_priority) "
        "select institution_id, id, %s, 'Details here', %s, 'Room 204', %s, %s, %s from public.users where id = %s "
        "returning id", (title, building, predicted, conf, priority, student))


def status_of(db, cid) -> str:
    db.owner()
    return db.one("select status from public.complaints where id = %s", (cid,))


def move(db, actor, cid, new, remarks=None, old=None):
    old = old or status_of(db, cid)
    db.as_user(actor)
    db.sql(MOVE_SQL, (cid, actor, old, new, remarks))


def review(db, admin, cid, category, priority):
    db.as_user(admin)
    db.sql("update public.complaints set final_category = %s, final_priority = %s where id = %s",
           (category, priority, cid))


def assign(db, admin, cid, staff, *, category=None, priority="Medium", remarks="Assigned"):
    """Review (optional) + deactivate previous + insert new + history, in this exact order."""
    old = status_of(db, cid)
    db.as_user(admin)
    if category:
        db.sql("update public.complaints set final_category = %s, final_priority = %s where id = %s",
               (category, priority, cid))
    db.sql("update public.assignments set is_active = false where complaint_id = %s and is_active", (cid,))
    db.sql("insert into public.assignments (complaint_id, staff_id, assigned_by) values (%s, %s, %s)",
           (cid, staff, admin))
    db.sql(MOVE_SQL, (cid, admin, old, "Assigned", remarks))


ORDER = ["Submitted", "Under Review", "Assigned", "In Progress", "Resolved", "Closed"]


def drive(w: World, cid, to, *, staff=None, category="Electrical"):
    """Walk a fresh complaint through the happy path until it reaches `to`."""
    db, staff = w.db, staff or w.staff_a
    if to == "Rejected":
        move(db, w.admin, cid, "Rejected", "Duplicate ticket")
        return
    i = ORDER.index(to)
    if i >= 1: move(db, w.admin, cid, "Under Review")
    if i >= 2: assign(db, w.admin, cid, staff, category=category)
    if i >= 3: move(db, staff, cid, "In Progress")
    if i >= 4: move(db, staff, cid, "Resolved", "Replaced faulty capacitor")
    if i >= 5: move(db, w.admin, cid, "Closed")
