from alembic import context
from app.enterprise.db import connect
from app.enterprise.schema import metadata

engine = connect()
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
