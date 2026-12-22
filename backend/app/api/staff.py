import logging
import secrets
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Response

from app.api.deps import require_admin
from app.api.errors import mapped_db_errors
from app.core import service_role
from app.core.db import get_db
from app.schemas import StaffCreate, StaffPatch

router = APIRouter(prefix="/api/staff", tags=["staff"])
log = logging.getLogger("campuscare")

# RLS already limits these rows to the admin's own institution.
_SELECT = ("select u.id, u.full_name, u.email, u.is_active, u.must_change_password, sp.staff_code, "
           "sp.department_id, d.name as department_name "
           "from public.users u join public.staff_profiles sp on sp.user_id = u.id "
           "join public.departments d on d.id = sp.department_id where u.role = 'staff'")


def _get_staff(db, staff_id):
    row = db.execute(_SELECT + " and u.id = %s", (staff_id,)).fetchone()
    if not row:  # also what an RLS-hidden row looks like (decision B12)
        raise HTTPException(404, "Staff member not found.")
    return row


def _usable_department(db, department_id):
    d = db.execute("select is_active from public.departments where id = %s", (department_id,)).fetchone()
    if not d:
        raise HTTPException(404, "Department not found.")
    if not d["is_active"]:
        raise HTTPException(422, "That department is inactive. Reactivate it first.")


@router.get("")
def list_staff(_: dict = Depends(require_admin), db=Depends(get_db)):
    return db.execute(_SELECT + " order by lower(u.full_name), u.id").fetchall()


@router.post("", status_code=201)
def create_staff(body: StaffCreate, response: Response, admin: dict = Depends(require_admin), db=Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"  # the response carries the temporary password
    domain = db.execute("select email_domain from public.institutions where id = %s", (admin["institution_id"],)).fetchone()["email_domain"]
    if body.email.rsplit("@", 1)[1] != domain:
        raise HTTPException(422, f"Staff email must end with @{domain}.")
    _usable_department(db, body.department_id)

    password = secrets.token_urlsafe(12)  # 16 characters; returned once, never stored or logged
    try:
        new_id = service_role.create_auth_user(body.email, password, body.full_name)
    except service_role.AuthUserExists:
        raise HTTPException(409, "That email already has a login account.") from None
    except httpx.HTTPError:
        raise HTTPException(502, "Could not create the login account. Please try again.") from None

    try:  # database rows are written under the admin's own RLS context, never with service_role
        with mapped_db_errors():
            db.execute("insert into public.users (id, institution_id, full_name, email, role, is_active, is_verified, "
                       "must_change_password) values (%s, %s, %s, %s, 'staff', true, true, true)",
                       (new_id, admin["institution_id"], body.full_name, body.email))
            db.execute("insert into public.staff_profiles (user_id, institution_id, department_id, staff_code) "
                       "values (%s, %s, %s, %s)", (new_id, admin["institution_id"], body.department_id, body.staff_code))
        return {**_get_staff(db, new_id), "temporary_password": password}
    except Exception:
        db.rollback()  # release our lock on the Auth row first, or the delete below waits for this transaction
        try:
            service_role.delete_auth_user(new_id)
        except Exception:
            log.error("orphan Auth user %s could not be deleted; remove it in the Supabase dashboard", new_id)
        raise


@router.patch("/{staff_id}")
def patch_staff(staff_id: UUID, body: StaffPatch, admin: dict = Depends(require_admin), db=Depends(get_db)):
    if all(v is None for v in body.model_dump().values()):
        raise HTTPException(422, "Send at least one field to change.")
    if body.is_active is False and staff_id == admin["id"]:  # without this the admin (no staff row) would get a 404
        raise HTTPException(400, "You cannot deactivate your own account.")
    current = _get_staff(db, staff_id)
    if body.department_id not in (None, current["department_id"]):
        _usable_department(db, body.department_id)

    with mapped_db_errors():  # None means "not sent", so coalesce keeps the old value
        db.execute("update public.users set full_name = coalesce(%s, full_name), is_active = coalesce(%s, is_active) "
                   "where id = %s", (body.full_name, body.is_active, staff_id))
        db.execute("update public.staff_profiles set department_id = coalesce(%s, department_id), "
                   "staff_code = coalesce(%s, staff_code) where user_id = %s", (body.department_id, body.staff_code, staff_id))

    if body.is_active is not None:  # database first; if Auth fails the exception rolls the database change back
        try:
            (service_role.unban_user if body.is_active else service_role.ban_user)(staff_id)
        except httpx.HTTPError:
            raise HTTPException(502, "Could not update the login account. No changes were saved.") from None
    return _get_staff(db, staff_id)
