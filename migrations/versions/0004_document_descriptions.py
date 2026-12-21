"""Store short generated topic descriptions for uploaded documents."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "uploaded_documents",
        sa.Column("topic_description", sa.String(500), nullable=True),
    )
    op.add_column(
        "uploaded_documents",
        sa.Column(
            "description_status",
            sa.String(20),
            nullable=False,
            server_default="pending",
        ),
    )


def downgrade():
    op.drop_column("uploaded_documents", "description_status")
    op.drop_column("uploaded_documents", "topic_description")
