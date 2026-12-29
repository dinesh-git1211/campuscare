"""Student complaint endpoints against a real (rolled-back) database. Storage and ML are faked."""
import time
import uuid

import httpx
import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.core import service_role
from app.core.config import settings
from app.core.db import get_db
from app.core.security import get_claims
from app.main import app
from app.ml import classifier
from helpers import drive, submit

from test_admin_endpoints import DictConn, hdr
from test_security import SECRET

URL = "/api/complaints"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20
FIELDS = {"title": "Fan not working", "description": "The middle fan stopped.", "building": "Library", "room_detail": "Room 2"}


class Conn(DictConn):
    def commit(self):
        pass  # the test transaction is rolled back at the end; a real commit would save rows


@pytest.fixture
def api(db, w, monkeypatch):
    monkeypatch.setattr(settings, "supabase_jwt_secret", SECRET)

    def test_get_db(claims: dict = Depends(get_claims)):
        db.as_user(claims["sub"])
        db.conn.execute("savepoint api")
        try:
            yield Conn(db.conn)
        except Exception:
            db.conn.execute("rollback to savepoint api")
            raise

    app.dependency_overrides[get_db] = test_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


class Fakes:
    def __init__(self):
        self.uploaded, self.deleted, self.upload_error = {}, [], None
        self.prediction = {"predicted_category": "Electrical", "ai_confidence": 0.87654}
        self.ml = lambda title, description: self.prediction

    def upload(self, path, data, content_type):
        if self.upload_error:
            raise self.upload_error
        self.uploaded[path] = (data, content_type)


@pytest.fixture(autouse=True)
def fakes(monkeypatch):
    f = Fakes()
    monkeypatch.setattr(service_role, "upload_photo", f.upload)
    monkeypatch.setattr(service_role, "delete_photo", f.deleted.append)
    monkeypatch.setattr(service_role, "signed_photo_url", lambda path: f"https://signed.example/{path}?t=1")
    monkeypatch.setattr(classifier, "predict_category", lambda t, d: f.ml(t, d))
    return f


def post(api, uid, image=None, **over):
    files = {"image": image} if image else None
    return api.post(URL, headers=hdr(uid), data={**FIELDS, **over}, files=files)


def saved(db, complaint_id):
    db.owner()
    return db.one("select student_id, institution_id, image_url, predicted_category, ai_confidence::float, suggested_priority, status "
                  "from public.complaints where id = %s", (complaint_id,))


def count(db, uid):
    db.owner()
    return db.one("select count(*) from public.complaints where student_id = %s", (uid,))


def test_submit_without_photo_takes_identity_from_the_database_user(api, db, w, fakes):
    r = post(api, w.stu_a, student_id=str(w.stu_b), institution_id=str(uuid.uuid4()))  # ignored
    assert r.status_code == 201, r.text
    assert saved(db, r.json()["id"]) == (w.stu_a, w.inst, None, "Electrical", 0.877, "Medium", "Submitted")
    assert fakes.uploaded == {}


def test_submit_with_photo_stores_a_server_made_path(api, db, w, fakes):
    r = post(api, w.stu_a, image=("../../evil.exe", PNG, "text/plain"))
    assert r.status_code == 201, r.text
    path = saved(db, r.json()["id"])[2]
    assert path.startswith(f"{w.inst}/") and path.endswith(".png") and "evil" not in path
    assert fakes.uploaded == {path: (PNG, "image/png")}
    out = api.get(f"{URL}/{r.json()['id']}", headers=hdr(w.stu_a)).json()
    assert out["has_photo"] is True and out["photo_url"].startswith("https://signed.example/") and "image_url" not in out


@pytest.mark.parametrize("data,ext", [(b"\xff\xd8\xff\xe0rest", ".jpg"), (b"RIFF\x00\x00\x00\x00WEBPrest", ".webp")])
def test_jpg_and_webp_are_accepted(api, db, w, data, ext):
    r = post(api, w.stu_a, image=("x", data, "application/octet-stream"))
    assert r.status_code == 201 and saved(db, r.json()["id"])[2].endswith(ext)


@pytest.mark.parametrize("data,status", [(b"not an image at all", 422), (b"GIF89a....", 422), (b"", 422),
                                         (PNG + b"0" * (5 * 1024 * 1024), 413)])
def test_fake_or_oversized_photo_is_rejected_and_nothing_is_saved(api, db, w, fakes, data, status):
    r = post(api, w.stu_a, image=("photo.png", data, "image/png"))
    assert r.status_code == status, r.text
    assert fakes.uploaded == {} and count(db, w.stu_a) == 0


@pytest.mark.parametrize("over", [{"title": "  "}, {"title": "x" * 151}, {"building": "Moon"}, {"room_detail": "x" * 101},
                                  {"description": ""}])
def test_bad_fields_are_422(api, db, w, over):
    assert post(api, w.stu_a, **over).status_code == 422 and count(db, w.stu_a) == 0


def test_ml_error_or_timeout_saves_unclassified(api, db, w, fakes, monkeypatch):
    def broken(t, d):
        raise RuntimeError("no model")

    fakes.ml = broken
    r = post(api, w.stu_a, title="Sparking socket")
    assert r.status_code == 201
    assert saved(db, r.json()["id"])[3:6] == ("Unclassified", None, "Critical")
    monkeypatch.setattr(settings, "ml_timeout_seconds", 0.05)
    fakes.ml = lambda t, d: time.sleep(0.4) or fakes.prediction
    r = post(api, w.stu_a)
    assert r.status_code == 201 and saved(db, r.json()["id"])[3:5] == ("Unclassified", None)


def test_failed_upload_is_502_and_saves_nothing(api, db, w, fakes):
    fakes.upload_error = httpx.ConnectError("down")
    assert post(api, w.stu_a, image=("a.png", PNG, "image/png")).status_code == 502
    assert count(db, w.stu_a) == 0


def test_failed_insert_deletes_the_uploaded_photo(api, db, w, fakes):
    fakes.prediction = {"predicted_category": "Bogus", "ai_confidence": 0.9}  # the database CHECK refuses this
    r = post(api, w.stu_a, image=("a.png", PNG, "image/png"))
    assert r.status_code == 500 and "Bogus" not in r.text and "violates" not in r.text
    assert fakes.deleted == list(fakes.uploaded) and len(fakes.deleted) == 1
    assert count(db, w.stu_a) == 0


@pytest.mark.parametrize("who", ["admin", "staff_a"])
def test_non_students_get_403(api, db, w, fakes, who):
    uid, x = getattr(w, who), uuid.uuid4()
    assert post(api, uid, image=("a.png", PNG, "image/png")).status_code == 403
    assert api.get(URL, headers=hdr(uid)).status_code == 403
    assert api.get(f"{URL}/{x}", headers=hdr(uid)).status_code == 403
    assert api.post(f"{URL}/{x}/feedback", headers=hdr(uid), json={"rating": 5}).status_code == 403
    assert fakes.uploaded == {}


def test_students_see_only_their_own(api, db, w):
    mine = {str(submit(db, w.stu_a)), str(submit(db, w.stu_a))}
    other = submit(db, w.stu_b)
    assert {c["id"] for c in api.get(URL, headers=hdr(w.stu_a)).json()} == mine
    assert api.get(f"{URL}/{other}", headers=hdr(w.stu_a)).status_code == 404
    assert api.post(f"{URL}/{other}/feedback", headers=hdr(w.stu_a), json={"rating": 5}).status_code == 404
    assert api.get(f"{URL}/{uuid.uuid4()}", headers=hdr(w.stu_a)).status_code == 404


def test_detail_has_timeline_remarks_and_assignee(api, db, w):
    cid = submit(db, w.stu_a)
    drive(w, cid, "Resolved")
    out = api.get(f"{URL}/{cid}", headers=hdr(w.stu_a)).json()
    assert {h["new_status"] for h in out["history"]} == {"Submitted", "Under Review", "Assigned", "In Progress", "Resolved"}
    assert "Replaced faulty capacitor" in [h["remarks"] for h in out["history"]]
    assert set(out["assignee"]) == {"staff_full_name", "department_name"} and out["assignee"]["department_name"] == "Electrical"
    assert out["status"] == "Resolved" and out["final_category"] == "Electrical" and out["feedback"] is None
    assert out["has_photo"] is False and out["photo_url"] is None


def test_feedback_only_once_and_only_after_resolved(api, db, w):
    cid = submit(db, w.stu_a)
    url, h = f"{URL}/{cid}/feedback", hdr(w.stu_a)
    r = api.post(url, headers=h, json={"rating": 4})
    assert r.status_code == 409 and "Resolved or Closed" in r.json()["detail"]
    drive(w, cid, "Resolved")
    for bad in ({"rating": 0}, {"rating": 6}, {"rating": "5"}, {}):
        assert api.post(url, headers=h, json=bad).status_code == 422
    r = api.post(url, headers=h, json={"rating": 4, "comment": "  Quick fix  "})
    assert r.status_code == 201 and (r.json()["rating"], r.json()["comment"]) == (4, "Quick fix")
    r = api.post(url, headers=h, json={"rating": 1})
    assert r.status_code == 409 and "already rated" in r.json()["detail"]
    assert api.get(f"{URL}/{cid}", headers=h).json()["feedback"]["rating"] == 4
