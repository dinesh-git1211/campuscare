"""The ONLY module allowed to read SUPABASE_SERVICE_ROLE_KEY (enforced by tests/api/test_service_role.py).

Allowed uses: Supabase Auth admin API (Staff creation/ban) and, later, Storage upload/signing.
Never for reads or writes of application tables: those go through the RLS-bound `app_api` connection.
"""
import httpx

from app.core.config import settings


def _auth_admin(method: str, path: str, **kwargs) -> None:
    key = settings.supabase_service_role_key
    r = httpx.request(method, f"{settings.supabase_url.rstrip('/')}/auth/v1/admin{path}",
                      headers={"apikey": key, "Authorization": f"Bearer {key}"}, timeout=15, **kwargs)
    r.raise_for_status()


def ban_user(user_id) -> None:
    """Block sign-in and token refresh (about 100 years). Already-issued access tokens live until
    they expire, but our DB checks (is_active) deny them immediately."""
    _auth_admin("PUT", f"/users/{user_id}", json={"ban_duration": "876000h"})


def unban_user(user_id) -> None:
    _auth_admin("PUT", f"/users/{user_id}", json={"ban_duration": "none"})
