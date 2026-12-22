"""Store interactive study results and enforce one answer per request."""

import sqlalchemy as sa

from alembic import op

revision = "f04c70be8012"
down_revision = "0d147fd7ff4c"
branch_labels = depends_on = None


def upgrade():
    op.add_column("messages", sa.Column("request_key", sa.String(64)))
    op.add_column("messages", sa.Column("study_data", sa.JSON()))
    op.create_index("ix_messages_request_key", "messages", ["request_key"], unique=True)


def downgrade():
    op.drop_index("ix_messages_request_key", table_name="messages")
    op.drop_column("messages", "study_data")
    op.drop_column("messages", "request_key")
