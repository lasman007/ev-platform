from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context
from dotenv import load_dotenv
import os
import sys
from os.path import abspath, dirname

# 1. Load .env file
env_path = dirname(dirname(abspath(__file__))) + '/.env'
load_dotenv(env_path)

# 2. Add parent directory to path
sys.path.insert(0, dirname(dirname(abspath(__file__))))

# 3. Import Base
from app.core.database import Base

# 🔑 4. CRITICAL: Import ALL model files so Alembic detects tables
# Adjust these imports based on what files exist in your app/models/ folder
from app.models import user  # Example: if user.py exists
from app.models import vehicle  # Example: if vehicle.py exists
from app.models import driver  # Example: if driver.py exists
from app.models.bank_institution import BankInstitution 
from app.models.bank_user import BankUser  
from app.models.bank_customer import BankCustomer  

# If you have an __init__.py that imports all models, you can use:
# from app.models import *

config = context.config

# 5. Set target_metadata (now includes all imported models)
target_metadata = Base.metadata

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = os.getenv("DATABASE_URL") or config.get_main_option("sqlalchemy.url")
    
    if url and url.startswith("postgresql+asyncpg"):
        url = url.replace("postgresql+asyncpg", "postgresql+psycopg2")
    
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    config_url = os.getenv("DATABASE_URL") or config.get_main_option("sqlalchemy.url")
    
    if config_url and config_url.startswith("postgresql+asyncpg"):
        config_url = config_url.replace("postgresql+asyncpg", "postgresql+psycopg2")
    
    connectable = engine_from_config(
        {"sqlalchemy.url": config_url},
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()