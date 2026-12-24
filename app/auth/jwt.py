"""Every token requires a live server-side session in the same database."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from jose import jwt
from sqlalchemy import delete

from app.core.config import settings
from app.database.base import utc_now_naive
from app.models.auth import AuthSession

COOKIE = "aura_session"


def create_access_token(db, user_id: int, *, browser=False, remember=False) -> str:
    now = datetime.now(UTC)
    duration = (
        (timedelta(days=7) if remember else timedelta(hours=12))
        if browser
        else timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    expires = now + duration
    session_id = uuid4().hex
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= utc_now_naive()))
    db.add(
        AuthSession(
            id=session_id, user_id=user_id, expires_at=expires.replace(tzinfo=None)
        )
    )
    payload = {
        "sub": str(user_id),
        "jti": session_id,
        "iat": now,
        "exp": expires,
        "aud": "aura-browser" if browser else "aura-api",
        "iss": "aura",
    }
    return jwt.encode(
        payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM
    )


def decode_access_token(token: str, *, browser=False) -> dict:
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        issuer="aura",
        audience="aura-browser" if browser else "aura-api",
        options={
            f"require_{key}": True for key in ("sub", "jti", "exp", "iat", "aud", "iss")
        },
    )
