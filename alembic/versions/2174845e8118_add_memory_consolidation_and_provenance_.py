
"""add memory consolidation and provenance tables

Revision ID: 2174845e8118
Revises: 6cd8693e61b2
Create Date: 2026-12-15 18:26:47.937491
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "2174845e8118"

down_revision: Union[str, Sequence[str], None] = (
    "6cd8693e61b2"
)

branch_labels: Union[str, Sequence[str], None] = None

depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    # =============================================
    # 1. CREATE REFERENCED UNIQUE CONSTRAINT
    # =============================================

    op.create_unique_constraint(
        "uq_memories_id_user_id",
        "memories",
        ["id", "user_id"],
    )

    # =============================================
    # 2. CREATE CONSOLIDATION TABLE
    # =============================================

    op.create_table(
        "memory_consolidations",

        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "user_id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "content",
            sa.Text(),
            nullable=False,
        ),

        sa.Column(
            "memory_type",
            sa.String(length=50),
            nullable=False,
        ),

        sa.Column(
            "status",
            sa.String(length=20),
            server_default="PENDING",
            nullable=False,
        ),

        sa.Column(
            "validated_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "invalidated_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "invalidation_reason",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "validation_details",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.CheckConstraint(
            "status != 'ACTIVE' "
            "OR validated_at IS NOT NULL",
            name="ck_consolidations_active_validated",
        ),

        sa.CheckConstraint(
            "status != 'INVALIDATED' "
            "OR invalidated_at IS NOT NULL",
            name="ck_consolidations_invalidated_at",
        ),

        sa.CheckConstraint(
            "status IN "
            "('PENDING', 'ACTIVE', "
            "'INVALIDATED', 'REJECTED')",
            name="ck_consolidations_valid_status",
        ),

        sa.CheckConstraint(
            "length(trim(content)) > 0",
            name="ck_consolidations_nonempty_content",
        ),

        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),

        sa.PrimaryKeyConstraint("id"),

        sa.UniqueConstraint(
            "id",
            "user_id",
            name="uq_consolidations_id_user_id",
        ),
    )

    # =============================================
    # 3. CREATE SOURCE PROVENANCE TABLE
    # =============================================

    op.create_table(
        "memory_consolidation_sources",

        sa.Column(
            "consolidation_id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "source_memory_id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "user_id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "source_content_hash",
            sa.String(length=64),
            nullable=False,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.CheckConstraint(
            "length(source_content_hash) = 64",
            name="ck_consolidation_sources_hash_length",
        ),

        sa.ForeignKeyConstraint(
            ["consolidation_id", "user_id"],
            [
                "memory_consolidations.id",
                "memory_consolidations.user_id",
            ],
            name="fk_consolidation_sources_owner",
            ondelete="CASCADE",
        ),

        sa.ForeignKeyConstraint(
            ["source_memory_id", "user_id"],
            [
                "memories.id",
                "memories.user_id",
            ],
            name="fk_consolidation_sources_memory",
            ondelete="CASCADE",
        ),

        sa.PrimaryKeyConstraint(
            "consolidation_id",
            "source_memory_id",
        ),
    )

    # =============================================
    # 4. CREATE INDEXES
    # =============================================

    op.create_index(
        "idx_consolidations_user_status",
        "memory_consolidations",
        ["user_id", "status"],
        unique=False,
    )

    op.create_index(
        "idx_consolidations_user_type_status",
        "memory_consolidations",
        ["user_id", "memory_type", "status"],
        unique=False,
    )

    op.create_index(
        "idx_consolidation_sources_memory",
        "memory_consolidation_sources",
        ["source_memory_id"],
        unique=False,
    )

    op.create_index(
        "idx_consolidation_sources_user",
        "memory_consolidation_sources",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:

    # =============================================
    # 1. REMOVE SOURCE INDEXES
    # =============================================

    op.drop_index(
        "idx_consolidation_sources_user",
        table_name="memory_consolidation_sources",
    )

    op.drop_index(
        "idx_consolidation_sources_memory",
        table_name="memory_consolidation_sources",
    )

    # =============================================
    # 2. REMOVE DEPENDENT SOURCE TABLE
    # =============================================

    op.drop_table(
        "memory_consolidation_sources"
    )

    # =============================================
    # 3. REMOVE CONSOLIDATION INDEXES
    # =============================================

    op.drop_index(
        "idx_consolidations_user_type_status",
        table_name="memory_consolidations",
    )

    op.drop_index(
        "idx_consolidations_user_status",
        table_name="memory_consolidations",
    )

    # =============================================
    # 4. REMOVE CONSOLIDATION TABLE
    # =============================================

    op.drop_table(
        "memory_consolidations"
    )

    # =============================================
    # 5. REMOVE REFERENCED UNIQUE CONSTRAINT
    # =============================================

    op.drop_constraint(
        "uq_memories_id_user_id",
        "memories",
        type_="unique",
    )
