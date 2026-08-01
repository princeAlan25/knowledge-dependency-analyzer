from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from kda.features.concept_bank import models as concept_bank_models  # noqa: F401

# Autogenerate only sees tables whose modules have been imported. Each feature slice
# registers its own below, which makes this file the composition root for the schema in the
# same way api/ is for routers. A slice whose models are missing produces a silently empty
# migration, so anything with tables belongs here.
from kda.features.knowledge_graph import models as knowledge_graph_models  # noqa: F401
from kda.features.mastery import models as mastery_models  # noqa: F401
from kda.platform.config import get_settings
from kda.platform.database import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# The URL comes from Settings rather than alembic.ini so migrations, the API and the
# evaluation scripts can never disagree about which database they are talking to.
config.set_main_option("sqlalchemy.url", str(get_settings().database_url))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
