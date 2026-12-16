
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    Index,
    CheckConstraint,
    UniqueConstraint,
)

from app.database.base import Base

from app.memory.constants import ConsolidationStatus


class MemoryConsolidation(Base):

    __tablename__ = "memory_consolidations"

    id = Column(
        Integer,
        primary_key=True,
    )

    user_id = Column(
        Integer,
        ForeignKey(
            "users.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    source_count = Column(
        Integer,
        nullable=False,
    )

    generation_method = Column(
        String(50),
        nullable=False,
    )

    # =============================================
    # CONSOLIDATED KNOWLEDGE
    # =============================================

    content = Column(
        Text,
        nullable=False,
    )

    memory_type = Column(
        String(50),
        nullable=False,
    )

    status = Column(
        String(20),
        nullable=False,
        default=ConsolidationStatus.PENDING.value,
        server_default=ConsolidationStatus.PENDING.value,
    )

    # =============================================
    # VALIDATION AND INVALIDATION
    # =============================================

    validated_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    invalidated_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    invalidation_reason = Column(
        Text,
        nullable=True,
    )

    validation_details = Column(
        Text,
        nullable=True,
    )

    # =============================================
    # TIMESTAMPS
    # =============================================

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

    # =============================================
    # INDEXES AND CONSTRAINTS
    # =============================================

    __table_args__ = (

        UniqueConstraint(
            "id",
            "user_id",
            name="uq_consolidations_id_user_id",
        ),

        Index(
            "idx_consolidations_user_status",
            "user_id",
            "status",
        ),

        Index(
            "idx_consolidations_user_type_status",
            "user_id",
            "memory_type",
            "status",
        ),

        CheckConstraint(
            "status IN "
            "('PENDING', 'ACTIVE', "
            "'INVALIDATED', 'REJECTED')",
            name="ck_consolidations_valid_status",
        ),
        CheckConstraint(
            "source_count >= 2",
            name="ck_consolidations_min_source_count",
        ),

        CheckConstraint(
            "length(trim(generation_method)) > 0",
            name="ck_consolidations_generation_method",
        ),
        CheckConstraint(
            "length(trim(content)) > 0",
            name="ck_consolidations_nonempty_content",
        ),

        CheckConstraint(
            "status != 'ACTIVE' "
            "OR validated_at IS NOT NULL",
            name="ck_consolidations_active_validated",
        ),

        CheckConstraint(
            "status != 'INVALIDATED' "
            "OR invalidated_at IS NOT NULL",
            name="ck_consolidations_invalidated_at",
        ),
    )
