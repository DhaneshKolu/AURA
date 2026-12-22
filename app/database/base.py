from datetime import UTC, datetime

from sqlalchemy.orm import DeclarativeBase


def utc_now_naive() -> datetime:
    """UTC for existing chat columns declared without a time zone."""
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass