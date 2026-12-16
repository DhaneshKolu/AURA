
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
    CheckConstraint,
    UniqueConstraint,
)

from sqlalchemy.orm import relationship

from app.database.base import Base

from app.memory.constants import MemoryStatus


class Memory(Base):

    __tablename__ = "memories"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    user_id = Column(
        Integer,
        ForeignKey(
            "users.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    content = Column(
        Text,
        nullable=False,
    )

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

    # =================================================
    # TEMPORAL MEMORY MANAGEMENT
    # =================================================

    status = Column(
        String(20),
        nullable=False,
        default=MemoryStatus.ACTIVE.value,
        server_default=MemoryStatus.ACTIVE.value,
    )

    superseded_by_id = Column(
        Integer,
        ForeignKey(
            "memories.id",
            name="fk_memories_superseded_by_id",
            ondelete="SET NULL",
        ),
        nullable=True,
    )

    superseded_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_confirmed_at = Column(
        DateTime(timezone=True),
        nullable=True,
        default=lambda: datetime.now(timezone.utc),
    )

    confirmation_count = Column(
        Integer,
        nullable=False,
        default=1,
        server_default="1",
    )

    # =================================================
    # TIMESTAMPS
    # =================================================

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

    # =================================================
    # RELATIONSHIPS
    # =================================================

    user = relationship(
        "User",
        back_populates="memories",
    )

    superseded_by = relationship(
        "Memory",
        remote_side=[id],
        foreign_keys=[superseded_by_id],
    )

    # =================================================
    # INDEXES AND CONSTRAINTS
    # =================================================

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

        Index(
            "idx_memories_user_status",
            "user_id",
            "status",
        ),

        Index(
            "idx_memories_user_type_status",
            "user_id",
            "memory_type",
            "status",
        ),

        CheckConstraint(
            "status IN "
            "('ACTIVE', 'SUPERSEDED', "
            "'CONFLICTED', 'ARCHIVED')",
            name="ck_memories_valid_status",
        ),

        CheckConstraint(
            "confirmation_count >= 1",
            name="ck_memories_confirmation_count",
        ),

        CheckConstraint(
            "superseded_by_id IS NULL "
            "OR superseded_by_id != id",
            name="ck_memories_no_self_supersession",
        ),
        UniqueConstraint(
            "id",
            "user_id",
            name="uq_memories_id_user_id",
        ),
    )
