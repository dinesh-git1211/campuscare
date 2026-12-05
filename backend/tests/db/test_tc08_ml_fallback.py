"""
TC-08 (database side): a complaint must ALWAYS be savable, even when the ML service is down
(predicted_category = 'Unclassified', ai_confidence = NULL), and AI output is never overwritten.

The API-level half of TC-08 (FastAPI catching an ML timeout and still returning 201) is tested in
backend/tests/api/ once the /api/complaints endpoint exists.
"""
from decimal import Decimal

from helpers import review, submit

MANUAL_REVIEW_SQL = """select count(*) from public.complaints
                       where final_category is null
                         and (predicted_category = 'Unclassified' or ai_confidence < 0.50)"""


def test_complaint_saves_when_ml_is_unavailable(w):
    cid = submit(w.db, w.stu_a, predicted="Unclassified", conf=None, priority="High")
    w.db.owner()
    pred, conf, status, prio = w.db.one(
        "select predicted_category, ai_confidence, status, suggested_priority from public.complaints where id = %s", (cid,))
    assert (pred, conf, status, prio) == ("Unclassified", None, "Submitted", "High")
    assert w.db.rows("select old_status, new_status from public.status_history where complaint_id = %s", (cid,)) == [(None, "Submitted")]


def test_unclassified_cannot_carry_a_confidence_score(w):
    w.db.as_user(w.stu_a)
    w.db.fails("insert into public.complaints (institution_id, student_id, title, description, building, room_detail, "
               "predicted_category, ai_confidence, suggested_priority) values (%s, %s, 't', 'd', 'Library', 'r', 'Unclassified', 0.9, 'Low')",
               (w.inst, w.stu_a), match="complaints_unclassified_conf_chk")


def test_predicted_category_must_be_one_of_six_or_unclassified(w):
    w.db.as_user(w.stu_a)
    w.db.fails("insert into public.complaints (institution_id, student_id, title, description, building, room_detail, "
               "predicted_category, suggested_priority) values (%s, %s, 't', 'd', 'Library', 'r', 'Garbage', 'Low')",
               (w.inst, w.stu_a), match="complaints_predicted_category_chk")


def test_confidence_must_be_between_zero_and_one(w):
    w.db.as_user(w.stu_a)
    w.db.fails("insert into public.complaints (institution_id, student_id, title, description, building, room_detail, "
               "predicted_category, ai_confidence, suggested_priority) values (%s, %s, 't', 'd', 'Library', 'r', 'Plumbing', 1.5, 'Low')",
               (w.inst, w.stu_a), match="numeric field overflow|complaints_ai_confidence_chk")


def test_low_confidence_and_unclassified_count_for_manual_review_until_admin_decides(w):
    db = w.db
    db.owner()
    before = db.one(MANUAL_REVIEW_SQL)
    low = submit(db, w.stu_a, predicted="Plumbing", conf=0.31)
    unc = submit(db, w.stu_b, predicted="Unclassified", conf=None)
    confident = submit(db, w.stu_a, predicted="Electrical", conf=0.93)
    db.owner()
    assert db.one(MANUAL_REVIEW_SQL) == before + 2
    review(db, w.admin, low, "Plumbing", "Medium")
    db.owner()
    assert db.one(MANUAL_REVIEW_SQL) == before + 1


def test_admin_can_classify_an_unclassified_complaint_without_touching_the_ai_field(w):
    cid = submit(w.db, w.stu_a, predicted="Unclassified", conf=None)
    review(w.db, w.admin, cid, "Plumbing", "Medium")
    w.db.owner()
    pred, final, dept = w.db.one(
        "select c.predicted_category, c.final_category, d.name from public.complaints c "
        "join public.departments d on d.id = c.department_id where c.id = %s", (cid,))
    assert (pred, final, dept) == ("Unclassified", "Plumbing", "Plumbing")


def test_final_category_can_never_be_unclassified(w):
    cid = submit(w.db, w.stu_a, predicted="Unclassified", conf=None)
    w.db.as_user(w.admin)
    w.db.fails("update public.complaints set final_category = 'Unclassified', final_priority = 'Low' where id = %s",
               (cid,), match="complaints_final_category_chk|no active department")


def test_admin_override_keeps_original_ai_suggestions(w):
    cid = submit(w.db, w.stu_a, predicted="Electrical", conf=0.88, priority="Critical", title="Classroom fan sparking")
    review(w.db, w.admin, cid, "IT / Networking", "Low")
    w.db.owner()
    assert w.db.one("select predicted_category, ai_confidence, suggested_priority, final_category, final_priority "
                    "from public.complaints where id = %s", (cid,)) == ("Electrical", Decimal("0.880"), "Critical", "IT / Networking", "Low")
    w.db.as_user(w.admin)
    w.db.fails("update public.complaints set predicted_category = 'Plumbing' where id = %s", (cid,), match="permission denied")
    w.db.fails("update public.complaints set suggested_priority = 'Low' where id = %s", (cid,), match="permission denied")
    w.db.owner()
    w.db.fails("update public.complaints set predicted_category = 'Plumbing' where id = %s", (cid,), match="immutable")
