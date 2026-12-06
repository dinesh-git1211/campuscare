from pathlib import Path

import httpx
import pytest

from app.core import service_role


class FakeResponse:
    def __init__(self, status=200):
        self.status = status

    def raise_for_status(self):
        if self.status >= 400:
            raise httpx.HTTPStatusError("boom", request=None, response=None)


def _capture(monkeypatch, status=200):
    calls = []
    monkeypatch.setattr(service_role.httpx, "request", lambda method, url, **kw: calls.append((method, url, kw)) or FakeResponse(status))
    return calls


def test_ban_and_unban_call_the_auth_admin_api(monkeypatch):
    calls = _capture(monkeypatch)
    service_role.ban_user("abc")
    service_role.unban_user("abc")
    (m1, u1, k1), (m2, u2, k2) = calls
    assert (m1, m2) == ("PUT", "PUT")
    assert u1 == u2 == "https://test-ref.supabase.co/auth/v1/admin/users/abc"
    assert k1["json"] == {"ban_duration": "876000h"} and k2["json"] == {"ban_duration": "none"}
    assert k1["headers"]["Authorization"] == "Bearer service-test"


def test_failed_ban_raises_so_deactivation_can_be_rolled_back(monkeypatch):
    _capture(monkeypatch, status=500)
    with pytest.raises(httpx.HTTPStatusError):
        service_role.ban_user("abc")


def test_service_role_key_is_only_read_in_the_isolated_module():
    app_dir = Path(__file__).parents[2] / "app"
    allowed = {app_dir / "core" / "service_role.py", app_dir / "core" / "config.py"}
    offenders = [str(p) for p in app_dir.rglob("*.py") if p not in allowed and "service_role_key" in p.read_text()]
    assert offenders == []
