
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKeyConstraint,
    Index,
    CheckConstraint,
)

from app.database.base import Base


class MemoryConsolidationSource(Base):

    __tablename__ = "memory_consolidation_sources"

    # =============================================
    # COMPOSITE PRIMARY KEY
    # =============================================

    consolidation_id = Column(
        Integer,
        primary_key=True,
    )

    source_memory_id = Column(
        Integer,
        primary_key=True,
    )

    user_id = Column(
        Integer,
        nullable=False,
    )

    # =============================================
    # SOURCE VERSION VERIFICATION
    # =============================================

    source_content_hash = Column(
        String(64),
        nullable=False,
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    # =============================================
    # FOREIGN KEYS AND CONSTRAINTS
    # =============================================

    __table_args__ = (

        ForeignKeyConstraint(
            ["consolidation_id", "user_id"],
            [
                "memory_consolidations.id",
                "memory_consolidations.user_id",
            ],
            name="fk_consolidation_sources_owner",
            ondelete="CASCADE",
        ),

        ForeignKeyConstraint(
            ["source_memory_id", "user_id"],
            [
                "memories.id",
                "memories.user_id",
            ],
            name="fk_consolidation_sources_memory",
            ondelete="CASCADE",
        ),

        Index(
            "idx_consolidation_sources_memory",
            "source_memory_id",
        ),

        Index(
            "idx_consolidation_sources_user",
            "user_id",
        ),

        CheckConstraint(
            "length(source_content_hash) = 64",
            name="ck_consolidation_sources_hash_length",
        ),
    )
