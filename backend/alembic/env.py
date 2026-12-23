"""Connects Alembic to the app's models and settings."""

from alembic import context
from app.core.database import get_engine
from app.models import Base
from sqlalchemy import Connection


def run(connection: Connection) -> None:
    context.configure(
        connection=connection, target_metadata=Base.metadata, compare_server_default=True
    )
    with context.begin_transaction():
        context.run_migrations()


# Tests pass their own connection, so they never touch the development database.
supplied = context.config.attributes.get("connection")
if supplied is not None:
    run(supplied)
else:
    with get_engine().connect() as connection:
        run(connection)
