"""Preserve existing identities, reserve canonical email keys and bind sessions."""

from unicodedata import normalize
from uuid import uuid4

import sqlalchemy as sa

from alembic import op

revision = "b4e75db193a2"
down_revision = "a8c21e610917"
branch_labels = depends_on = None


def upgrade():
    conn = op.get_bind()
    op.add_column("users", sa.Column("email_key", sa.String(765)))
    op.add_column(
        "users",
        sa.Column("legacy_slot", sa.Integer, nullable=False, server_default="0"),
    )
    # Keep every original email, ID, password hash and foreign key. The oldest
    # row reserves the default slot. Only exact spelling can select a collision.
    rows = conn.execute(sa.text("SELECT id, email FROM users ORDER BY id"))
    seen = set()
    for batch in rows.mappings().partitions(500):
        params = []
        for row in batch:
            key = normalize("NFC", row["email"].strip()).lower()
            params.append(
                {"key": key, "slot": row["id"] if key in seen else 0, "uid": row["id"]}
            )
            seen.add(key)
        conn.execute(
            sa.text("UPDATE users SET email_key=:key, legacy_slot=:slot WHERE id=:uid"),
            params,
        )
    with op.batch_alter_table("users") as users:
        users.alter_column("email_key", existing_type=sa.String(765), nullable=False)
        users.create_unique_constraint(
            "uq_users_email_key_slot", ["email_key", "legacy_slot"]
        )
    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_index("ix_auth_sessions_expires_at", "auth_sessions", ["expires_at"])
    op.create_table(
        "auth_limits",
        sa.Column("bucket", sa.String(64), primary_key=True),
        sa.Column("attempts", sa.Integer, nullable=False),
        sa.Column("expires_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_auth_limits_expires_at", "auth_limits", ["expires_at"])
    workspace = op.create_table(
        "workspace_identity",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("marker", sa.String(32), nullable=False),
    )
    op.bulk_insert(workspace, [dict(id=1, marker=uuid4().hex)])


def downgrade():
    op.drop_table("workspace_identity")
    op.drop_table("auth_limits")
    op.drop_table("auth_sessions")
    with op.batch_alter_table("users") as users:
        users.drop_constraint("uq_users_email_key_slot", type_="unique")
        users.drop_column("legacy_slot")
        users.drop_column("email_key")
