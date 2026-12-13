"""TC-03 — cross-student, cross-staff, cross-institution isolation + Data API lockdown."""
import pytest

from helpers import TABLES, assign, drive, make_second_institution, review, submit


# ---- Students -------------------------------------------------------------------------
def test_student_sees_only_own_complaints(w):
    a, b = submit(w.db, w.stu_a), submit(w.db, w.stu_b)
    assert w.db.visible_complaints(w.stu_a) == {a}
    assert w.db.visible_complaints(w.stu_b) == {b}


def test_student_cannot_read_other_students_history_feedback_users_or_assignments(w):
    db = w.db
    b = submit(db, w.stu_b)
    drive(w, b, "Resolved")
    db.as_user(w.stu_a)
    for q in ("select count(*) from public.status_history where complaint_id = %s",
              "select count(*) from public.feedback where complaint_id = %s",
              "select count(*) from public.assignments where complaint_id = %s"):
        assert db.one(q, (b,)) == 0
    assert db.one("select count(*) from public.users") == 1             # only self
    assert db.one("select count(*) from public.student_profiles") == 1  # only self
    assert db.one("select count(*) from public.v_complaint_student") == 0
    assert db.one("select count(*) from public.v_complaint_assigned_staff") == 0


def test_student_cannot_submit_as_someone_else(w):
    w.db.as_user(w.stu_a)
    w.db.fails("insert into public.complaints (institution_id, student_id, title, description, building, room_detail, "
               "predicted_category, suggested_priority) values (%s, %s, 't', 'd', 'Library', 'r', 'Plumbing', 'Low')",
               (w.inst, w.stu_b))


def test_student_cannot_update_or_delete_complaints(w):
    a = submit(w.db, w.stu_a)
    w.db.as_user(w.stu_a)
    w.db.fails("update public.complaints set status = 'Closed' where id = %s", (a,), match="permission denied")
    assert w.db.sql("update public.complaints set final_priority = 'Low' where id = %s", (a,)).rowcount == 0   # no UPDATE policy for students
    w.db.fails("delete from public.complaints where id = %s", (a,), match="permission denied")


def test_student_cannot_see_assignment_rows_but_sees_staff_name_and_department_only(w):
    a = submit(w.db, w.stu_a)
    drive(w, a, "Assigned")
    w.db.as_user(w.stu_a)
    assert w.db.one("select count(*) from public.assignments") == 0
    assert w.db.one("select count(*) from public.users where id = %s", (w.staff_a,)) == 0
    name, dept = w.db.one("select staff_full_name, department_name from public.v_complaint_assigned_staff where complaint_id = %s", (a,))
    assert dept == "Electrical" and name.startswith("Staff EA")
    cols = [d.name for d in w.db.sql("select * from public.v_complaint_assigned_staff limit 0").description]
    assert cols == ["complaint_id", "staff_full_name", "department_name"]


# ---- Staff ----------------------------------------------------------------------------
def test_staff_sees_only_actively_assigned_complaints(w):
    db = w.db
    t1, t2, t3 = submit(db, w.stu_a), submit(db, w.stu_b), submit(db, w.stu_a)
    drive(w, t1, "Assigned", staff=w.staff_a)
    drive(w, t2, "Assigned", staff=w.staff_b)
    assert db.visible_complaints(w.staff_a) == {t1}
    assert db.visible_complaints(w.staff_b) == {t2}
    assert t3 not in db.visible_complaints(w.staff_a) | db.visible_complaints(w.staff_b)


def test_staff_cannot_touch_another_staffs_ticket(w):
    db = w.db
    t = submit(db, w.stu_a)
    drive(w, t, "Assigned", staff=w.staff_a)
    db.as_user(w.staff_b)
    assert db.one("select count(*) from public.complaints where id = %s", (t,)) == 0
    db.fails("insert into public.status_history (complaint_id, changed_by, old_status, new_status) values (%s, %s, 'Assigned', 'In Progress')",
             (t, w.staff_b), match="row-level security|not allowed")


def test_staff_gets_only_reporting_students_name(w):
    db = w.db
    t = submit(db, w.stu_a)
    drive(w, t, "Assigned")
    db.as_user(w.staff_a)
    assert db.one("select count(*) from public.users where id = %s", (w.stu_a,)) == 0
    assert db.one("select count(*) from public.student_profiles") == 0
    cols = [d.name for d in db.sql("select * from public.v_complaint_student limit 0").description]
    assert cols == ["complaint_id", "student_full_name"]
    assert db.one("select student_full_name from public.v_complaint_student where complaint_id = %s", (t,)) == "Test Student"


def test_reassigned_staff_loses_access_new_staff_gains_it(w):
    db = w.db
    t = submit(db, w.stu_a)
    drive(w, t, "In Progress", staff=w.staff_a)
    assign(db, w.admin, t, w.staff_b)
    assert db.visible_complaints(w.staff_a) == set()
    assert db.visible_complaints(w.staff_b) == {t}


def test_deactivated_staff_loses_all_access(w):
    db = w.db
    t = submit(db, w.stu_a)
    drive(w, t, "Assigned", staff=w.staff_a)
    db.as_user(w.admin)
    db.sql("update public.users set is_active = false where id = %s", (w.staff_a,))
    assert db.visible_complaints(w.staff_a) == set()
    assert db.one("select private.current_role_name()") is None


# ---- Admin / institution isolation -------------------------------------------------------
def test_admin_sees_whole_own_institution_and_nothing_of_another(w):
    db = w.db
    mine = {submit(db, w.stu_a), submit(db, w.stu_b)}
    other = make_second_institution(db)
    assert db.visible_complaints(w.admin) >= mine
    assert other.complaint not in db.visible_complaints(w.admin)
    assert db.visible_complaints(other.admin) == {other.complaint}
    db.as_user(w.admin)
    assert db.one("select count(*) from public.institutions") == 1
    assert db.one("select count(*) from public.users where institution_id = %s", (other.inst,)) == 0


def test_admin_cannot_modify_or_assign_across_institutions(w):
    db = w.db
    other = make_second_institution(db)
    mine = submit(db, w.stu_a)
    db.as_user(w.admin)
    cur = db.sql("update public.complaints set final_priority = 'Low' where id = %s", (other.complaint,))
    assert cur.rowcount == 0                                      # RLS hides the foreign row
    review(db, w.admin, mine, "Electrical", "Medium")
    db.as_user(w.admin)
    db.fails("insert into public.assignments (complaint_id, staff_id, assigned_by) values (%s, %s, %s)",
             (mine, other.staff, w.admin), match="another institution")


def test_student_cannot_submit_into_another_institution(w):
    db = w.db
    other = make_second_institution(db)
    db.as_user(w.stu_a)
    db.fails("insert into public.complaints (institution_id, student_id, title, description, building, room_detail, "
             "predicted_category, suggested_priority) values (%s, %s, 't', 'd', 'Library', 'r', 'Plumbing', 'Low')",
             (other.inst, w.stu_a))


# ---- Data API lockdown -----------------------------------------------------------------
@pytest.mark.parametrize("role", ["anon", "authenticated"])
@pytest.mark.parametrize("table", TABLES + ["v_complaint_student", "v_complaint_assigned_staff"])
def test_data_api_roles_have_no_table_access(db, role, table):
    db.as_role(role)
    db.fails(f"select * from public.{table}", match="permission denied")


def test_app_api_without_verified_claims_sees_nothing(w):
    submit(w.db, w.stu_a)
    w.db.as_app_api_without_claims()
    for t in ("complaints", "users", "status_history", "assignments", "feedback", "institutions", "departments"):
        assert w.db.one(f"select count(*) from public.{t}") == 0, t


@pytest.mark.parametrize("table", TABLES)
def test_app_api_can_never_delete_or_truncate(w, table):
    w.db.as_user(w.admin)
    w.db.fails(f"delete from public.{table}", match="permission denied")
    w.db.fails(f"truncate public.{table}", match="permission denied")
