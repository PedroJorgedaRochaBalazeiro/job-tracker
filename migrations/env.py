from alembic import context

from job_tracker import models  # noqa: F401 - regista as tabelas
from job_tracker.config import get_settings
from job_tracker.db import Base, build_engine

target_metadata = Base.metadata


def run_migrations() -> None:
    # Os testes passam a sua ligação; na linha de comandos usa-se a DATABASE_URL.
    connection = context.config.attributes.get("connection")
    if connection is not None:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = build_engine(get_settings().database_url.get_secret_value())
    with engine.connect() as new_connection:
        context.configure(connection=new_connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    raise SystemExit("O modo offline não é suportado.")
run_migrations()
