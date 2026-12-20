"""Add chat ownership and associate uploaded documents with chats."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "chats",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False, server_default="New chat"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index("ix_chats_owner_id", "chats", ["owner_id"])
    op.add_column("uploaded_documents", sa.Column("chat_id", sa.String(36), nullable=True))
    op.create_foreign_key(
        "fk_uploaded_documents_chat_id_chats",
        "uploaded_documents",
        "chats",
        ["chat_id"],
        ["id"],
    )
    op.create_index("ix_uploaded_documents_chat_id", "uploaded_documents", ["chat_id"])


def downgrade():
    op.drop_index("ix_uploaded_documents_chat_id", table_name="uploaded_documents")
    op.drop_constraint(
        "fk_uploaded_documents_chat_id_chats", "uploaded_documents", type_="foreignkey"
    )
    op.drop_column("uploaded_documents", "chat_id")
    op.drop_index("ix_chats_owner_id", table_name="chats")
    op.drop_table("chats")
