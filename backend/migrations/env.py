from alembic import context

from app.models import Base


def include_object(obj, name, kind, reflected, compare_to):
    # This MySQL-only index uses an explicit migration to install the ngram parser.
    return kind != "index" or name != "ix_items_search_ngram"


connection = context.config.attributes["connection"]
context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True, include_object=include_object)
with context.begin_transaction():
    context.run_migrations()
