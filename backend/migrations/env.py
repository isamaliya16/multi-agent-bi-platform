from alembic import context
from sqlalchemy import create_engine

from app.core.config import get_settings
from app.database.models import Base


def include(obj, name, type_, reflected, compare_to):
    if type_ == "table" and name.startswith("checkpoint"):
        return False  # owned by LangGraph
    return name != "ix_chunks_fts"  # expression index; Alembic cannot compare it reliably


with create_engine(get_settings().database_url).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, include_object=include)
    with context.begin_transaction():
        context.run_migrations()
