"""Owner-scoped study goals and versioned schedules."""

from alembic import op
import sqlalchemy as sa

revision = "a8c21e610917"
down_revision = "f04c70be8012"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "study_goals",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            sa.Integer,
            sa.ForeignKey("conversations.id", ondelete="SET NULL"),
        ),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("deadline", sa.Date, nullable=False),
        sa.Column("minutes", sa.Integer, nullable=False),
        sa.Column("target", sa.Integer),
        sa.Column("score", sa.Integer),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("sessions", sa.JSON, nullable=False),
        sa.Column("events", sa.JSON, nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
        sa.CheckConstraint("minutes BETWEEN 10 AND 720", name="ck_goal_minutes"),
        sa.CheckConstraint(
            "status IN ('active','paused','complete','archived')", name="ck_goal_status"
        ),
    )
    for field in ("user_id", "conversation_id"):
        op.create_index("ix_study_goals_" + field, "study_goals", [field])


def downgrade():
    op.drop_table("study_goals")
