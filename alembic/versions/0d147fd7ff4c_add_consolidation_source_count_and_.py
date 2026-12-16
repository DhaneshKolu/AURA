
"""add consolidation source count and generation method

Revision ID: 0d147fd7ff4c
Revises: 2174845e8118
Create Date: 2026-12-15 18:50:36.095952

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0d147fd7ff4c"

down_revision: Union[str, Sequence[str], None] = (
    "2174845e8118"
)

branch_labels: Union[str, Sequence[str], None] = None

depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    op.add_column(
        "memory_consolidations",
        sa.Column(
            "source_count",
            sa.Integer(),
            nullable=False,
        ),
    )

    op.add_column(
        "memory_consolidations",
        sa.Column(
            "generation_method",
            sa.String(length=50),
            nullable=False,
        ),
    )

    op.create_check_constraint(
        "ck_consolidations_min_source_count",
        "memory_consolidations",
        "source_count >= 2",
    )

    op.create_check_constraint(
        "ck_consolidations_generation_method",
        "memory_consolidations",
        "length(trim(generation_method)) > 0",
    )


def downgrade() -> None:

    op.drop_constraint(
        "ck_consolidations_generation_method",
        "memory_consolidations",
        type_="check",
    )

    op.drop_constraint(
        "ck_consolidations_min_source_count",
        "memory_consolidations",
        type_="check",
    )

    op.drop_column(
        "memory_consolidations",
        "generation_method",
    )

    op.drop_column(
        "memory_consolidations",
        "source_count",
    )
