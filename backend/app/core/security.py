import uuid

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings

_bearer = HTTPBearer(auto_error=False)
_jwks = jwt.PyJWKClient(settings.jwks_url, cache_keys=True)  # keys are fetched lazily and cached


def _unauthorized(msg: str) -> HTTPException:
    return HTTPException(401, msg, headers={"WWW-Authenticate": "Bearer"})


def verify_token(token: str) -> dict:
    """Check signature, expiry, issuer and audience. Only the verified `sub` is trusted afterwards."""
    try:
        if jwt.get_unverified_header(token).get("alg") == "HS256" and settings.supabase_jwt_secret:
            key, algs = settings.supabase_jwt_secret, ["HS256"]  # legacy projects
        else:  # never HS256 with a public key: the algorithm list is fixed server-side
            key, algs = _jwks.get_signing_key_from_jwt(token).key, ["ES256", "RS256"]
        return jwt.decode(token, key, algorithms=algs, audience="authenticated", issuer=settings.issuer,
                          options={"require": ["exp", "sub", "iss", "aud"]})
    except jwt.PyJWTError:
        raise _unauthorized("Invalid or expired token") from None


def get_token(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    if creds is None:
        raise _unauthorized("Missing bearer token")
    return creds.credentials


def get_claims(token: str = Depends(get_token)) -> dict:
    claims = verify_token(token)
    try:
        uuid.UUID(claims["sub"])
    except ValueError:
        raise _unauthorized("Invalid token subject") from None
    return claims
