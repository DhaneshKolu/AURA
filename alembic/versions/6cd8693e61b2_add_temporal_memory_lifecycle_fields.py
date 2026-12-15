
"""Add temporal memory lifecycle fields

Revision ID: 6cd8693e61b2
Revises: ed32421627bd
Create Date: 2026-12-11 13:29:07.080533

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "6cd8693e61b2"

down_revision: Union[str, Sequence[str], None] = (
    "ed32421627bd"
)

branch_labels: Union[str, Sequence[str], None] = None

depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    # =================================================
    # TEMPORAL MEMORY COLUMNS
    # =================================================

    op.add_column(
        "memories",
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="ACTIVE",
            nullable=False,
        ),
    )

    op.add_column(
        "memories",
        sa.Column(
            "superseded_by_id",
            sa.Integer(),
            nullable=True,
        ),
    )

    op.add_column(
        "memories",
        sa.Column(
            "superseded_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.add_column(
        "memories",
        sa.Column(
            "last_confirmed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.add_column(
        "memories",
        sa.Column(
            "confirmation_count",
            sa.Integer(),
            server_default="1",
            nullable=False,
        ),
    )

    # =================================================
    # INDEXES
    # =================================================

    op.create_index(
        "idx_memories_user_status",
        "memories",
        ["user_id", "status"],
        unique=False,
    )

    op.create_index(
        "idx_memories_user_type_status",
        "memories",
        ["user_id", "memory_type", "status"],
        unique=False,
    )

    # =================================================
    # FOREIGN KEY
    # =================================================

    op.create_foreign_key(
        "fk_memories_superseded_by_id",
        "memories",
        "memories",
        ["superseded_by_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # =================================================
    # CHECK CONSTRAINTS
    # =================================================

    op.create_check_constraint(
        "ck_memories_valid_status",
        "memories",
        "status IN "
        "('ACTIVE', 'SUPERSEDED', "
        "'CONFLICTED', 'ARCHIVED')",
    )

    op.create_check_constraint(
        "ck_memories_confirmation_count",
        "memories",
        "confirmation_count >= 1",
    )

    op.create_check_constraint(
        "ck_memories_no_self_supersession",
        "memories",
        "superseded_by_id IS NULL "
        "OR superseded_by_id != id",
    )


def downgrade() -> None:

    # =================================================
    # REMOVE CHECK CONSTRAINTS
    # =================================================

    op.drop_constraint(
        "ck_memories_no_self_supersession",
        "memories",
        type_="check",
    )

    op.drop_constraint(
        "ck_memories_confirmation_count",
        "memories",
        type_="check",
    )

    op.drop_constraint(
        "ck_memories_valid_status",
        "memories",
        type_="check",
    )

    # =================================================
    # REMOVE FOREIGN KEY
    # =================================================

    op.drop_constraint(
        "fk_memories_superseded_by_id",
        "memories",
        type_="foreignkey",
    )

    # =================================================
    # REMOVE INDEXES
    # =================================================

    op.drop_index(
        "idx_memories_user_type_status",
        table_name="memories",
    )

    op.drop_index(
        "idx_memories_user_status",
        table_name="memories",
    )

    # =================================================
    # REMOVE COLUMNS
    # =================================================

    op.drop_column(
        "memories",
        "confirmation_count",
    )

    op.drop_column(
        "memories",
        "last_confirmed_at",
    )

    op.drop_column(
        "memories",
        "superseded_at",
    )

    op.drop_column(
        "memories",
        "superseded_by_id",
    )

    op.drop_column(
        "memories",
        "status",
    )
