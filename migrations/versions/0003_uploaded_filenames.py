"""Persist original upload filenames for the chat document list."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "uploaded_documents",
        sa.Column("filename", sa.String(255), nullable=False, server_default="upload.pdf"),
    )
    op.alter_column("uploaded_documents", "filename", server_default=None)


def downgrade():
    op.drop_column("uploaded_documents", "filename")
