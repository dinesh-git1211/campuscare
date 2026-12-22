from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import require_admin
from app.core.db import get_db
from app.schemas import DepartmentPatch

router = APIRouter(prefix="/api/departments", tags=["departments"])

# RLS already limits departments and staff to the admin's own institution.
_SELECT = ("select d.id, d.name, d.description, d.is_active, "
           "(select count(*) from public.staff_profiles sp join public.users u on u.id = sp.user_id "
           " where sp.department_id = d.id and u.is_active) as staff_count "  # active staff only
           "from public.departments d")


@router.get("")
def list_departments(_: dict = Depends(require_admin), db=Depends(get_db)):
    return db.execute(_SELECT + " order by d.name").fetchall()


@router.patch("/{department_id}")
def patch_department(department_id: UUID, body: DepartmentPatch, _: dict = Depends(require_admin), db=Depends(get_db)):
    if body.description is None and body.is_active is None:
        raise HTTPException(422, "Send description and/or is_active.")
    changed = db.execute("update public.departments set description = coalesce(%s, description), "
                         "is_active = coalesce(%s, is_active) where id = %s",
                         (body.description, body.is_active, department_id)).rowcount
    if changed == 0:  # RLS hides other institutions' rows, so 0 rows means "not found" (decision B12)
        raise HTTPException(404, "Department not found.")
    return db.execute(_SELECT + " where d.id = %s", (department_id,)).fetchone()
