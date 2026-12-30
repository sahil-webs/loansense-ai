from alembic import context

from api import db

with db.engine_for(db.database_url()).begin() as connection:
    context.configure(connection=connection, target_metadata=db.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()
