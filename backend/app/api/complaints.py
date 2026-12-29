import logging
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Annotated
from uuid import UUID

import httpx
import psycopg
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.api.deps import require_student
from app.api.errors import mapped_db_errors
from app.core import service_role
from app.core.config import settings
from app.core.db import get_db
from app.ml import classifier
from app.schemas import Building, Description, FeedbackCreate, Room, Title
from app.services.priority import suggest_priority

router = APIRouter(prefix="/api/complaints", tags=["complaints"])
log = logging.getLogger("campuscare")

MAX_PHOTO_BYTES = 5 * 1024 * 1024
# shortcut: two workers; a model that hangs twice makes later requests time out to 'Unclassified' until restart
_ml_pool = ThreadPoolExecutor(max_workers=2)

_COLUMNS = ("id, title, building, room_detail, status, predicted_category, final_category, "
            "coalesce(final_priority, suggested_priority) as priority, created_at")


def _photo_type(data: bytes) -> tuple[str, str]:
    """Decide from the file's first bytes; the file name and browser MIME type are not trusted."""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg", "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", "image/webp"
    raise HTTPException(422, "The photo must be a JPG, PNG or WEBP image.")


def _classify(title: str, description: str) -> tuple[str, float | None]:
    try:
        r = _ml_pool.submit(classifier.predict_category, title, description).result(timeout=settings.ml_timeout_seconds)
        confidence = r["ai_confidence"]
        return r["predicted_category"], None if confidence is None else round(confidence, 3)
    except Exception as e:  # missing model, crash or timeout: a report is never blocked by ML
        log.warning("classification failed (%s); saving as Unclassified", type(e).__name__)
        return "Unclassified", None


def _own_complaint(db, complaint_id):
    row = db.execute(f"select {_COLUMNS}, description, image_url from public.complaints where id = %s",
                     (complaint_id,)).fetchone()
    if not row:  # RLS hides other students' rows, so theirs looks like a missing one
        raise HTTPException(404, "Complaint not found.")
    return row


@router.post("", status_code=201)
def create_complaint(title: Annotated[Title, Form()], description: Annotated[Description, Form()],
                     building: Annotated[Building, Form()], room_detail: Annotated[Room, Form()],
                     image: Annotated[UploadFile | None, File()] = None,
                     student: dict = Depends(require_student), db=Depends(get_db)):
    path = None
    if image is not None:
        data = image.file.read(MAX_PHOTO_BYTES + 1)
        if len(data) > MAX_PHOTO_BYTES:
            raise HTTPException(413, "The photo must be 5 MB or smaller.")
        extension, content_type = _photo_type(data)
        path = f"{student['institution_id']}/{uuid.uuid4().hex}.{extension}"

    category, confidence = _classify(title, description)
    priority = suggest_priority(title, description)["suggested_priority"]

    if path:  # before the insert, because image_url can never be changed afterwards
        try:
            service_role.upload_photo(path, data, content_type)
        except httpx.HTTPError:
            raise HTTPException(502, "Could not upload the photo. Try again, or send the report without it.") from None
    try:
        with mapped_db_errors():
            new_id = db.execute(
                "insert into public.complaints (institution_id, student_id, title, description, building, room_detail, "
                "image_url, predicted_category, ai_confidence, suggested_priority) "
                "values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id",
                (student["institution_id"], student["id"], title, description, building, room_detail,
                 path, category, confidence, priority)).fetchone()["id"]
            db.commit()  # commit here so a failed commit also removes the photo
    except Exception:
        if path:
            try:
                service_role.delete_photo(path)
            except Exception:
                log.error("orphan photo %s could not be deleted; remove it in the Supabase dashboard", path)
        raise
    return {"id": new_id}


@router.get("")
def list_complaints(_: dict = Depends(require_student), db=Depends(get_db)):
    return db.execute(f"select {_COLUMNS} from public.complaints order by created_at desc, id").fetchall()


@router.get("/{complaint_id}")
def get_complaint(complaint_id: UUID, _: dict = Depends(require_student), db=Depends(get_db)):
    complaint = _own_complaint(db, complaint_id)
    path = complaint.pop("image_url")
    photo_url = None
    if path:
        try:
            photo_url = service_role.signed_photo_url(path)
        except (httpx.HTTPError, KeyError, ValueError):
            log.warning("could not sign the photo link for complaint %s", complaint_id)
    return {
        **complaint,
        "has_photo": path is not None,
        "photo_url": photo_url,
        "history": db.execute("select old_status, new_status, remarks, created_at from public.status_history "
                              "where complaint_id = %s order by created_at, id", (complaint_id,)).fetchall(),
        "assignee": db.execute("select staff_full_name, department_name from public.v_complaint_assigned_staff "
                               "where complaint_id = %s", (complaint_id,)).fetchone(),
        "feedback": db.execute("select rating, comment, created_at from public.feedback where complaint_id = %s",
                               (complaint_id,)).fetchone(),
    }


@router.post("/{complaint_id}/feedback", status_code=201)
def give_feedback(complaint_id: UUID, body: FeedbackCreate, student: dict = Depends(require_student), db=Depends(get_db)):
    _own_complaint(db, complaint_id)
    try:  # the database decides eligibility; we only word its refusals
        return db.execute("insert into public.feedback (complaint_id, student_id, rating, comment) "
                          "values (%s, %s, %s, %s) returning rating, comment, created_at",
                          (complaint_id, student["id"], body.rating, body.comment or None)).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "You have already rated this complaint.") from None
    except psycopg.errors.RaiseException:
        raise HTTPException(409, "You can rate a complaint once it is Resolved or Closed.") from None
