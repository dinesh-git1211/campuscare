"""Student self-registration: the auth.users trigger is the ONLY way a student profile is created."""
import json
import uuid

from helpers import PROV, create_auth_user, create_student, student_meta, tag


def test_signup_creates_student_and_ignores_forged_role_and_institution(db):
    db.owner()
    inst, domain = db.one("select id, email_domain from public.institutions where is_active order by created_at limit 1")
    forged = student_meta(enrollment="bca777", role="university_admin", institution_id=str(uuid.uuid4()))
    uid = create_auth_user(db, f"Mixed.Case-{tag()}@{domain.upper()}", forged)
    db.owner()
    role, institution, email, verified = db.one(
        "select role, institution_id, email, is_verified from public.users where id = %s", (uid,))
    assert role == "student"
    assert institution == inst
    assert email == email.lower()
    assert verified is True
    assert db.one("select enrollment_number from public.student_profiles where user_id = %s", (uid,)) == "BCA777"


def test_wrong_email_domain_is_rejected(db):
    db.owner()
    db.fails("insert into auth.users (id, email, raw_user_meta_data) values (gen_random_uuid(), %s, %s)",
             (f"x{tag()}@gmail.com", '{"full_name":"X","enrollment_number":"1","programme":"BCA"}'),
             match="registration requires")


def test_missing_required_metadata_is_rejected(db):
    db.owner()
    domain = db.one("select email_domain from public.institutions where is_active order by created_at limit 1")
    for missing, expected in (("full_name", "full name"), ("enrollment_number", "enrollment"), ("programme", "programme")):
        meta = student_meta()
        meta.pop(missing)
        db.fails("insert into auth.users (id, email, raw_user_meta_data) values (gen_random_uuid(), %s, %s)",
                 (f"m{tag()}@{domain}", json.dumps(meta)), match=expected)


def test_duplicate_enrollment_number_is_rejected_case_insensitively(db):
    db.owner()
    domain = db.one("select email_domain from public.institutions where is_active order by created_at limit 1")
    create_student(db, domain, enrollment="BCA9001")
    db.owner()
    db.fails("insert into auth.users (id, email, raw_user_meta_data) values (gen_random_uuid(), %s, %s)",
             (f"dup{tag()}@{domain}", json.dumps(student_meta(enrollment="bca9001"))),
             match="student_profiles_enrollment_key|duplicate key")


def test_account_is_unverified_until_email_is_confirmed(db):
    db.owner()
    domain = db.one("select email_domain from public.institutions where is_active order by created_at limit 1")
    uid = create_student(db, domain, confirmed=False)
    db.owner()
    assert db.one("select is_verified from public.users where id = %s", (uid,)) is False
    db.sql("update auth.users set email_confirmed_at = now() where id = %s", (uid,))
    assert db.one("select is_verified from public.users where id = %s", (uid,)) is True


def test_provisioned_accounts_are_skipped_by_the_signup_trigger(db):
    db.owner()
    domain = db.one("select email_domain from public.institutions where is_active order by created_at limit 1")
    uid = create_auth_user(db, f"prov{tag()}@{domain}", app_meta=PROV)
    db.owner()
    assert db.one("select count(*) from public.users where id = %s", (uid,)) == 0


def test_unverified_student_gets_no_access(db):
    db.owner()
    domain = db.one("select email_domain from public.institutions where is_active order by created_at limit 1")
    uid = create_student(db, domain, confirmed=False)
    db.as_user(uid)
    assert db.one("select private.current_role_name()") is None
    assert db.one("select count(*) from public.users where id = %s", (uid,)) == 1   # may read own row (/me)
    db.fails("insert into public.complaints (institution_id, student_id, title, description, building, room_detail, "
             "predicted_category, suggested_priority) select institution_id, id, 't', 'd', 'Library', 'r', 'Plumbing', 'Low' "
             "from public.users where id = %s", (uid,))
