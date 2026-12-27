"""Persist validated source citations with assistant chat messages."""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("messages", sa.Column("citations", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("messages", "citations")
