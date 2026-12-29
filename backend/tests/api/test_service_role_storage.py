import httpx

from app.core import service_role

BASE = "https://test-ref.supabase.co/storage/v1"


def test_storage_calls_use_the_private_bucket_and_the_service_key(monkeypatch):
    calls = []

    def fake(method, url, **kw):
        calls.append((method, url, kw))
        return httpx.Response(200, json={"signedURL": "/object/sign/complaint-photos/i/a.png?token=t"},
                              request=httpx.Request(method, url))

    monkeypatch.setattr(service_role.httpx, "request", fake)
    service_role.upload_photo("i/a.png", b"data", "image/png")
    service_role.delete_photo("i/a.png")
    link = service_role.signed_photo_url("i/a.png")
    assert [(m, u) for m, u, _ in calls] == [
        ("POST", f"{BASE}/object/complaint-photos/i/a.png"),
        ("DELETE", f"{BASE}/object/complaint-photos/i/a.png"),
        ("POST", f"{BASE}/object/sign/complaint-photos/i/a.png"),
    ]
    assert calls[0][2]["headers"] == {"apikey": "service-test", "Authorization": "Bearer service-test", "Content-Type": "image/png"}
    assert calls[0][2]["content"] == b"data" and calls[2][2]["json"] == {"expiresIn": 300}
    assert link == f"{BASE}/object/sign/complaint-photos/i/a.png?token=t"
