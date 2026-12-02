from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Float,
    DateTime,
    ForeignKey,
    Index,
)

from sqlalchemy.orm import relationship

from app.database.base import Base


class Memory(Base):
    __tablename__ = "memories"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    content = Column(Text, nullable=False)

    memory_type = Column(
        String(50),
        nullable=False,
        default="FACT",
    )

    importance_score = Column(
        Float,
        nullable=False,
        default=0.5,
    )

    access_count = Column(
        Integer,
        nullable=False,
        default=0,
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    last_accessed_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    user = relationship(
        "User",
        back_populates="memories",
    )

    __table_args__ = (
        Index(
            "idx_memories_user_id_created_at",
            "user_id",
            "created_at",
        ),
        Index(
            "idx_memories_user_id_type",
            "user_id",
            "memory_type",
        ),
    )