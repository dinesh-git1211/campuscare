import httpx
import pytest

from app.core import service_role


def _respond(monkeypatch, status, body):
    calls = []

    def fake(method, url, **kw):
        calls.append((method, url, kw))
        return httpx.Response(status, json=body, request=httpx.Request(method, url))

    monkeypatch.setattr(service_role.httpx, "request", fake)
    return calls


def test_create_auth_user_sends_the_provisioning_flag_in_both_metadata_blocks(monkeypatch):
    calls = _respond(monkeypatch, 200, {"id": "u-1"})
    assert service_role.create_auth_user("a@uni.edu", "pw-123456789012", "Ann Lee") == "u-1"
    (method, url, kw), = calls
    assert (method, url) == ("POST", "https://test-ref.supabase.co/auth/v1/admin/users")
    assert kw["json"] == {
        "email": "a@uni.edu", "password": "pw-123456789012", "email_confirm": True,
        "app_metadata": {"campuscare_provisioned": True},
        "user_metadata": {"full_name": "Ann Lee", "campuscare_provisioned": True},
    }


@pytest.mark.parametrize("code", ["email_exists", "user_already_exists"])
def test_existing_email_raises_auth_user_exists(monkeypatch, code):
    _respond(monkeypatch, 422, {"error_code": code})
    with pytest.raises(service_role.AuthUserExists):
        service_role.create_auth_user("a@uni.edu", "pw", "Ann")


def test_delete_auth_user_calls_delete(monkeypatch):
    calls = _respond(monkeypatch, 200, {})
    service_role.delete_auth_user("u-1")
    assert calls[0][:2] == ("DELETE", "https://test-ref.supabase.co/auth/v1/admin/users/u-1")
