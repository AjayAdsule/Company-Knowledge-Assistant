"""Use the same private connection settings as the API."""

from alembic import context
from sqlalchemy import create_engine

from company_rag.core.config import AuthSettings
from company_rag.models.database import Base

engine = create_engine(AuthSettings().database_url.get_secret_value())
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
