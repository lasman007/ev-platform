"""Test configuration — sets up in-memory SQLite before any app modules are loaded."""

import os

# Override DB and settings BEFORE any app module imports trigger engine creation
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-do-not-use-in-production")
os.environ.setdefault("DEBUG", "true")
