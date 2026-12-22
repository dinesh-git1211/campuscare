"""The ONLY module allowed to read SUPABASE_SERVICE_ROLE_KEY (enforced by tests/api/test_service_role.py).

Allowed uses: Supabase Auth admin API (Staff creation/deletion/ban) and, later, Storage upload/signing.
Never for reads or writes of application tables: those go through the RLS-bound `app_api` connection.
"""
import httpx

from app.core.config import settings


class AuthUserExists(Exception):
    """An Auth account with this email already exists."""


def _auth_admin(method: str, path: str, **kwargs) -> httpx.Response:
    key = settings.supabase_service_role_key
    r = httpx.request(method, f"{settings.supabase_url.rstrip('/')}/auth/v1/admin{path}",
                      headers={"apikey": key, "Authorization": f"Bearer {key}"}, timeout=15, **kwargs)
    r.raise_for_status()
    return r


def ban_user(user_id) -> None:
    """Block sign-in and token refresh (about 100 years). Already-issued access tokens live until
    they expire, but our DB checks (is_active) deny them immediately."""
    _auth_admin("PUT", f"/users/{user_id}", json={"ban_duration": "876000h"})


def unban_user(user_id) -> None:
    _auth_admin("PUT", f"/users/{user_id}", json={"ban_duration": "none"})


def create_auth_user(email: str, password: str, full_name: str) -> str:
    """Create a confirmed Staff login, return its id. The flag goes in BOTH metadata blocks because
    Auth fires the signup trigger before app_metadata is attached (decision 13, migration 08)."""
    try:
        return _auth_admin("POST", "/users", json={
            "email": email, "password": password, "email_confirm": True,
            "app_metadata": {"campuscare_provisioned": True},
            "user_metadata": {"full_name": full_name, "campuscare_provisioned": True}}).json()["id"]
    except httpx.HTTPStatusError as e:
        # shortcut: matches Supabase's email_exists / user_already_exists codes by text; tighten if Supabase renames them
        if e.response.status_code == 422 and "exists" in e.response.text:
            raise AuthUserExists from None
        raise


def delete_auth_user(user_id) -> None:
    """Compensation only: remove a login whose database rows could not be saved."""
    _auth_admin("DELETE", f"/users/{user_id}")
