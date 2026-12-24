"""Short, atomic attempt windows shared by API processes and login methods."""

import hmac
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import case, delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.core.config import settings
from app.database.base import utc_now_naive
from app.models.auth import AuthLimit


def reserve(db, request, key, action="login"):
    address = request.client.host if request.client else "unknown"
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    now = utc_now_naive()
    expires = now + timedelta(minutes=5)
    db.execute(delete(AuthLimit).where(AuthLimit.expires_at <= now))
    for group, subject, limit in (("ip", address, 60), ("account", key, 10)):
        bucket = hmac.digest(
            settings.JWT_SECRET_KEY.encode(),
            f"{action}:{group}:{subject}".encode(),
            "sha256",
        ).hex()
        statement = insert(AuthLimit).values(
            bucket=bucket, attempts=1, expires_at=expires
        )
        expired = AuthLimit.expires_at <= now
        query = statement.on_conflict_do_update(
            index_elements=[AuthLimit.bucket],
            set_={
                "attempts": case((expired, 1), else_=AuthLimit.attempts + 1),
                "expires_at": case((expired, expires), else_=AuthLimit.expires_at),
            },
            where=expired | (AuthLimit.attempts < limit),
        ).returning(AuthLimit.attempts)
        if db.scalar(query) is None:
            deadline = db.scalar(
                select(AuthLimit.expires_at).where(AuthLimit.bucket == bucket)
            )
            db.commit()
            delay = max(1, int(((deadline or expires) - now).total_seconds()) + 1)
            raise HTTPException(
                429,
                "Too many attempts. Please wait before trying again.",
                headers={"Retry-After": str(delay)},
            )
    db.commit()
    return bucket
