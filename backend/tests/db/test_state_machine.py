"""Status state machine, mandatory notes, assignments, immutability, feedback, users guard."""
import pytest

from helpers import MOVE_SQL, assign, drive, move, review, status_of, submit

# (current status, actor, target)
ALLOWED = [
    ("Submitted",   "admin", "Under Review"),
    ("Submitted",   "admin", "Rejected"),
    ("Under Review", "admin", "Rejected"),
    ("Assigned",    "admin", "Rejected"),
    ("Assigned",    "staff", "In Progress"),
    ("In Progress", "staff", "Resolved"),
    ("Resolved",    "admin", "Closed"),
]
FORBIDDEN = [
    ("Submitted",   "admin",   "In Progress"), ("Submitted", "admin", "Resolved"), ("Submitted", "admin", "Closed"),
    ("Submitted",   "staff",   "In Progress"), ("Submitted", "student", "Closed"), ("Submitted", "student", "Rejected"),
    ("Under Review", "admin",  "Closed"),      ("Under Review", "admin", "Resolved"),
    ("Assigned",    "admin",   "In Progress"), ("Assigned", "admin", "Resolved"), ("Assigned", "admin", "Closed"),
    ("Assigned",    "staff",   "Resolved"),    ("Assigned", "staff", "Closed"),   ("Assigned", "staff", "Rejected"),
    ("In Progress", "admin",   "Resolved"),    ("In Progress", "admin", "Rejected"), ("In Progress", "admin", "Closed"),
    ("In Progress", "staff",   "Closed"),      ("In Progress", "staff", "Assigned"),
    ("Resolved",    "admin",   "Assigned"),    ("Resolved", "admin", "In Progress"), ("Resolved", "admin", "Rejected"),
    ("Resolved",    "staff",   "Closed"),      ("Resolved", "student", "Closed"),
    ("Closed",      "admin",   "Assigned"),    ("Closed", "admin", "Rejected"), ("Closed", "admin", "Under Review"),
    ("Rejected",    "admin",   "Submitted"),   ("Rejected", "admin", "Under Review"), ("Rejected", "admin", "Assigned"),
]


def actor(w, who):
    return {"admin": w.admin, "staff": w.staff_a, "student": w.stu_a}[who]


@pytest.mark.parametrize("state,who,target", ALLOWED)
def test_allowed_transition(w, state, who, target):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, state)
    move(w.db, actor(w, who), cid, target, remarks="note")
    assert status_of(w.db, cid) == target


@pytest.mark.parametrize("state,who,target", FORBIDDEN)
def test_forbidden_transition(w, state, who, target):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, state)
    current = status_of(w.db, cid)
    w.db.as_user(actor(w, who))
    w.db.fails(MOVE_SQL, (cid, actor(w, who), current, target, "note"))
    assert status_of(w.db, cid) == state


def test_full_lifecycle_leaves_a_complete_immutable_trail(w):
    db = w.db
    cid = submit(db, w.stu_a)
    drive(w, cid, "Closed")
    db.owner()
    trail = [r[0] for r in db.rows("select new_status from public.status_history where complaint_id = %s order by created_at, id", (cid,))]
    assert sorted(trail) == sorted(["Submitted", "Under Review", "Assigned", "In Progress", "Resolved", "Closed"])
    assert db.one("select count(*) from public.assignments where complaint_id = %s and is_active", (cid,)) == 1


# ---- mandatory notes / spoofing / staleness ------------------------------------------------
@pytest.mark.parametrize("remarks", [None, "", "   "])
def test_resolution_note_is_mandatory(w, remarks):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, "In Progress")
    w.db.as_user(w.staff_a)
    w.db.fails(MOVE_SQL, (cid, w.staff_a, "In Progress", "Resolved", remarks))


def test_rejection_reason_is_mandatory(w):
    cid = submit(w.db, w.stu_a)
    w.db.as_user(w.admin)
    w.db.fails(MOVE_SQL, (cid, w.admin, "Submitted", "Rejected", "  "), match="remarks")


def test_changed_by_must_be_the_caller(w):
    cid = submit(w.db, w.stu_a)
    w.db.as_user(w.admin)
    w.db.fails(MOVE_SQL, (cid, w.staff_a, "Submitted", "Under Review", None), match="changed_by|row-level security")


def test_stale_old_status_is_rejected(w):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, "Under Review")
    w.db.as_user(w.admin)
    w.db.fails(MOVE_SQL, (cid, w.admin, "Submitted", "Rejected", "late"), match="does not match current status")


def test_student_cannot_write_status_history_at_all(w):
    cid = submit(w.db, w.stu_a)
    w.db.as_user(w.stu_a)
    w.db.fails(MOVE_SQL, (cid, w.stu_a, None, "Submitted", None))
    w.db.fails(MOVE_SQL, (cid, w.stu_a, "Submitted", "Rejected", "x"))


def test_status_cannot_be_updated_directly_by_anyone(w):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, "Assigned")
    for who in (w.admin, w.staff_a, w.stu_a):
        w.db.as_user(who)
        w.db.fails("update public.complaints set status = 'Closed' where id = %s", (cid,), match="permission denied")
    w.db.owner()
    w.db.fails("update public.complaints set status = 'Closed' where id = %s", (cid,), match="only change by inserting a status_history")


# ---- assignments -----------------------------------------------------------------------------
def test_cannot_assign_before_admin_review(w):
    cid = submit(w.db, w.stu_a)
    w.db.as_user(w.admin)
    w.db.fails("insert into public.assignments (complaint_id, staff_id, assigned_by) values (%s, %s, %s)",
               (cid, w.staff_a, w.admin), match="confirm the final category")


def test_cannot_assign_staff_from_the_wrong_department(w):
    cid = submit(w.db, w.stu_a)
    review(w.db, w.admin, cid, "Electrical", "Medium")
    w.db.as_user(w.admin)
    w.db.fails("insert into public.assignments (complaint_id, staff_id, assigned_by) values (%s, %s, %s)",
               (cid, w.plumber, w.admin), match="not in the complaint's department")


def test_cannot_assign_an_inactive_staff_member(w):
    cid = submit(w.db, w.stu_a)
    review(w.db, w.admin, cid, "Electrical", "Medium")
    w.db.as_user(w.admin)
    w.db.sql("update public.users set is_active = false where id = %s", (w.staff_a,))
    w.db.fails("insert into public.assignments (complaint_id, staff_id, assigned_by) values (%s, %s, %s)",
               (cid, w.staff_a, w.admin), match="active staff")


def test_only_admin_can_assign(w):
    cid = submit(w.db, w.stu_a)
    review(w.db, w.admin, cid, "Electrical", "Medium")
    for who in (w.staff_a, w.stu_a):
        w.db.as_user(who)
        w.db.fails("insert into public.assignments (complaint_id, staff_id, assigned_by) values (%s, %s, %s)",
                   (cid, w.staff_a, who))


def test_at_most_one_active_assignment_per_complaint(w):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, "Assigned", staff=w.staff_a)
    w.db.as_user(w.admin)
    w.db.fails("insert into public.assignments (complaint_id, staff_id, assigned_by) values (%s, %s, %s)",
               (cid, w.staff_b, w.admin), match="uq_assignments_one_active")


def test_assigned_status_requires_an_assignment_made_in_the_same_transaction(w):
    cid = submit(w.db, w.stu_a)
    review(w.db, w.admin, cid, "Electrical", "Medium")
    w.db.as_user(w.admin)
    w.db.fails(MOVE_SQL, (cid, w.admin, "Submitted", "Assigned", "no assignment"), match="new active assignment")


def test_reassignment_from_in_progress_resets_to_assigned_and_keeps_history(w):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, "In Progress", staff=w.staff_a)
    assign(w.db, w.admin, cid, w.staff_b, remarks="Reassigned")
    assert status_of(w.db, cid) == "Assigned"
    w.db.owner()
    assert w.db.one("select count(*) from public.assignments where complaint_id = %s", (cid,)) == 2
    assert w.db.one("select staff_id from public.assignments where complaint_id = %s and is_active", (cid,)) == w.staff_b
    move(w.db, w.staff_b, cid, "In Progress")             # the new person must acknowledge it
    assert status_of(w.db, cid) == "In Progress"


def test_old_assignee_cannot_continue_after_reassignment(w):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, "In Progress", staff=w.staff_a)
    assign(w.db, w.admin, cid, w.staff_b)
    w.db.as_user(w.staff_a)
    w.db.fails(MOVE_SQL, (cid, w.staff_a, "Assigned", "In Progress", None))


def test_assigned_ticket_cannot_be_left_without_an_active_assignment(w):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, "Assigned")
    w.db.as_user(w.admin)
    w.db.sql("update public.assignments set is_active = false where complaint_id = %s", (cid,))
    w.db.fails("set constraints all immediate", match="no active assignment")


def test_assignments_and_history_are_append_only(w):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, "Resolved")
    w.db.as_user(w.admin)
    w.db.fails("update public.assignments set staff_id = %s where complaint_id = %s", (w.staff_b, cid), match="permission denied")
    w.db.fails("update public.status_history set remarks = 'edited' where complaint_id = %s", (cid,), match="permission denied")
    w.db.owner()
    w.db.fails("update public.status_history set remarks = 'edited' where complaint_id = %s", (cid,), match="append-only")
    w.db.fails("delete from public.status_history where complaint_id = %s", (cid,), match="append-only")
    w.db.fails("delete from public.assignments where complaint_id = %s", (cid,), match="append-only")
    w.db.fails("truncate public.status_history", match="append-only")


# ---- review windows / immutability -----------------------------------------------------
def test_submitted_content_is_immutable(w):
    cid = submit(w.db, w.stu_a)
    w.db.owner()
    for col, val in (("title", "'new'"), ("description", "'new'"), ("building", "'Library'"), ("room_detail", "'new'"),
                     ("image_url", "'x/y.png'"), ("student_id", f"'{w.stu_b}'")):
        w.db.fails(f"update public.complaints set {col} = {val} where id = %s", (cid,), match="immutable")


def test_final_category_locked_after_assignment_but_priority_can_change_until_resolved(w):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, "In Progress")
    w.db.as_user(w.admin)
    w.db.fails("update public.complaints set final_category = 'Plumbing' where id = %s", (cid,), match="before assignment")
    w.db.sql("update public.complaints set final_priority = 'Critical' where id = %s", (cid,))
    w.db.owner()
    move(w.db, w.staff_a, cid, "Resolved", "Fixed")
    w.db.as_user(w.admin)
    w.db.fails("update public.complaints set final_priority = 'Low' where id = %s", (cid,), match="cannot change once")


def test_only_admin_can_set_review_decisions(w):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, "Assigned")
    for who in (w.staff_a, w.stu_a):
        w.db.as_user(who)
        # RLS gives them no UPDATE policy on complaints, so the row is simply invisible to the UPDATE
        assert w.db.sql("update public.complaints set final_priority = 'Low' where id = %s", (cid,)).rowcount == 0
    w.db.owner()
    assert w.db.one("select final_priority from public.complaints where id = %s", (cid,)) == "Medium"


# ---- feedback ------------------------------------------------------------------------------
FB = "insert into public.feedback (complaint_id, student_id, rating, comment) values (%s, %s, %s, 'ok')"


def test_feedback_only_after_resolved_or_closed(w):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, "In Progress")
    w.db.as_user(w.stu_a)
    w.db.fails(FB, (cid, w.stu_a, 5), match="Resolved or Closed")
    w.db.owner()
    move(w.db, w.staff_a, cid, "Resolved", "Fixed")
    w.db.as_user(w.stu_a)
    w.db.sql(FB, (cid, w.stu_a, 5))


def test_feedback_allowed_after_closed_too(w):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, "Closed")
    w.db.as_user(w.stu_a)
    w.db.sql(FB, (cid, w.stu_a, 4))


def test_feedback_is_one_per_complaint_and_rating_is_1_to_5(w):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, "Resolved")
    w.db.as_user(w.stu_a)
    for bad in (0, 6):
        w.db.fails(FB, (cid, w.stu_a, bad), match="feedback_rating_chk")
    w.db.sql(FB, (cid, w.stu_a, 5))
    w.db.fails(FB, (cid, w.stu_a, 3), match="feedback_complaint_key|duplicate key")


def test_only_the_reporting_student_can_rate_and_feedback_is_immutable(w):
    cid = submit(w.db, w.stu_a)
    drive(w, cid, "Resolved")
    w.db.as_user(w.stu_b)
    w.db.fails(FB, (cid, w.stu_b, 1))
    w.db.fails(FB, (cid, w.stu_a, 1))
    w.db.as_user(w.staff_a)
    w.db.fails(FB, (cid, w.staff_a, 5))
    w.db.as_user(w.stu_a)
    w.db.sql(FB, (cid, w.stu_a, 5))
    w.db.fails("update public.feedback set rating = 1 where complaint_id = %s", (cid,), match="permission denied")
    w.db.fails("delete from public.feedback where complaint_id = %s", (cid,), match="permission denied")


# ---- users guard ------------------------------------------------------------------------
def test_staff_can_only_clear_their_own_must_change_password_flag(w):
    w.db.as_user(w.staff_a)
    w.db.sql("update public.users set must_change_password = false where id = %s", (w.staff_a,))
    w.db.fails("update public.users set must_change_password = true where id = %s", (w.staff_a,), match="can only be cleared")
    w.db.fails("update public.users set role = 'university_admin' where id = %s", (w.staff_a,), match="permission denied")
    w.db.fails("update public.users set full_name = 'Hacker' where id = %s", (w.staff_a,), match="only must_change_password")
    w.db.fails("update public.users set is_active = false where id = %s", (w.staff_a,), match="only must_change_password")
    cur = w.db.sql("update public.users set must_change_password = false where id = %s", (w.staff_b,))
    assert cur.rowcount == 0


def test_admin_cannot_deactivate_self_but_can_deactivate_staff(w):
    w.db.as_user(w.admin)
    w.db.fails("update public.users set is_active = false where id = %s", (w.admin,), match="cannot deactivate their own")
    assert w.db.sql("update public.users set is_active = false where id = %s", (w.staff_a,)).rowcount == 1


def test_admin_can_only_provision_staff_not_other_roles(w):
    from helpers import PROV, create_auth_user, tag
    email = f"x{tag()}@{w.domain}"
    uid = create_auth_user(w.db, email, app_meta=PROV)
    w.db.as_user(w.admin)
    w.db.fails("insert into public.users (id, institution_id, full_name, email, role, is_verified) "
               "select %s, institution_id, 'X', %s, 'university_admin', true from public.users where id = %s",
               (uid, email, w.admin), match="row-level security")


def test_provisioned_staff_email_must_match_auth_account(w):
    from helpers import PROV, create_auth_user, tag
    uid = create_auth_user(w.db, f"real{tag()}@{w.domain}", app_meta=PROV)
    w.db.as_user(w.admin)
    w.db.fails("insert into public.users (id, institution_id, full_name, email, role, is_verified) "
               "select %s, institution_id, 'X', 'someone-else@example.com', 'staff', true from public.users where id = %s",
               (uid, w.admin), match="row-level security")
