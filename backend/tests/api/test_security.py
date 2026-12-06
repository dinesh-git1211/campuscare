"""JWT verification (no database needed)."""
import time
import types

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core import security
from app.core.config import settings
from app.main import app

SECRET = "test-secret-test-secret-test-secret-123456"
SUB = "11111111-1111-1111-1111-111111111111"


def make_token(*, key=SECRET, alg="HS256", sub=SUB, iss=None, aud="authenticated", exp=3600, **extra):
    payload = {"sub": sub, "iss": iss or settings.issuer, "aud": aud, **extra}
    if exp is not None:
        payload["exp"] = int(time.time()) + exp
    return jwt.encode(payload, key, algorithm=alg)


def _jwks_returning(key):
    def get(_token):
        if key is None:
            raise jwt.PyJWKClientError("no key")
        return types.SimpleNamespace(key=key)
    return types.SimpleNamespace(get_signing_key_from_jwt=get)


@pytest.fixture
def hs256(monkeypatch):
    monkeypatch.setattr(settings, "supabase_jwt_secret", SECRET)


def test_valid_hs256_token(hs256):
    assert security.verify_token(make_token())["sub"] == SUB


@pytest.mark.parametrize("kw", [
    dict(exp=-10), dict(iss="https://evil.example/auth/v1"), dict(aud="anon"), dict(key="x" * 40), dict(exp=None),
], ids=["expired", "wrong-issuer", "wrong-audience", "bad-signature", "no-exp"])
def test_bad_tokens_are_rejected(hs256, kw):
    with pytest.raises(HTTPException) as e:
        security.verify_token(make_token(**kw))
    assert e.value.status_code == 401


def test_hs256_and_alg_none_are_not_accepted_without_a_configured_secret(monkeypatch):
    monkeypatch.setattr(security, "_jwks", _jwks_returning(None))   # JWKS has no usable key
    for token in (make_token(), jwt.encode({"sub": SUB, "aud": "authenticated", "iss": settings.issuer,
                                            "exp": int(time.time()) + 60}, None, algorithm="none")):
        with pytest.raises(HTTPException):
            security.verify_token(token)


def test_es256_token_verified_through_jwks(monkeypatch):
    good, other = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(security, "_jwks", _jwks_returning(good.public_key()))
    assert security.verify_token(make_token(key=good, alg="ES256"))["sub"] == SUB
    with pytest.raises(HTTPException):
        security.verify_token(make_token(key=other, alg="ES256"))


def test_endpoints_reject_missing_garbage_and_non_uuid_subject(hs256):
    client = TestClient(app)
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401
    bad_sub = make_token(sub="not-a-uuid")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {bad_sub}"}).status_code == 401


def test_health_needs_no_auth():
    r = TestClient(app).get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}
