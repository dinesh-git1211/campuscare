import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.deps import current_user
from app.core.config import settings
from app.core.db import get_db
from app.core.security import get_token

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return user


class PasswordChange(BaseModel):
    new_password: str = Field(min_length=8, max_length=72)  # 72 = bcrypt limit


@router.post("/change-password")
def change_password(body: PasswordChange, user: dict = Depends(current_user), token: str = Depends(get_token),
                    db=Depends(get_db)):
    """Changes the password with the user's own token, then clears must_change_password.
    The flag update goes first but only commits if Supabase accepts the change (rollback on error)."""
    db.execute("update public.users set must_change_password = false where id = %s", (user["id"],))
    r = httpx.put(f"{settings.supabase_url.rstrip('/')}/auth/v1/user", timeout=15,
                  headers={"apikey": settings.supabase_anon_key, "Authorization": f"Bearer {token}"},
                  json={"password": body.new_password})
    if r.status_code >= 400:
        raise HTTPException(400, "Password change was rejected; choose a different, stronger password")
    return {"ok": True}
