from fastapi import Depends, HTTPException

from app.core.db import get_db
from app.core.security import get_claims

_USER_SQL = ("select id, institution_id, full_name, email, role, is_active, is_verified, must_change_password "
             "from public.users where id = %s")


def current_user(claims: dict = Depends(get_claims), db=Depends(get_db)) -> dict:
    """Role and institution come from public.users, never from the token."""
    user = db.execute(_USER_SQL, (claims["sub"],)).fetchone()
    if not user or not user["is_active"] or not user["is_verified"]:
        raise HTTPException(403, "Account is inactive, unverified or has no profile")
    return user


def require_admin(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "university_admin":
        raise HTTPException(403, "Only the university admin can do this")
    return user


def require_student(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "student":
        raise HTTPException(403, "Only students can do this")
    return user
