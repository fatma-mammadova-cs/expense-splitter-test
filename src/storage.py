"""Shared database storage (Singleton design pattern)."""
import os
import threading

from sqlalchemy import (Column, ForeignKey, Integer, JSON, MetaData, String,
                        Table, UniqueConstraint, create_engine)

metadata = MetaData()
users = Table(
    "users", metadata,
    Column("id", Integer, primary_key=True),
    Column("username", String(50), nullable=False, unique=True),
    Column("password_hash", String(255), nullable=False),
)
# A separate table, so databases created before Google sign-in need no migration.
google_accounts = Table(
    "google_accounts", metadata,
    Column("sub", String(255), primary_key=True),  # Google's permanent user id
    Column("user_id", ForeignKey("users.id"), nullable=False, unique=True),
    Column("email", String(320), nullable=False),
)
groups = Table(
    "expense_groups", metadata,
    Column("id", Integer, primary_key=True),
    Column("owner_id", ForeignKey("users.id"), nullable=False),
    Column("name", String, nullable=False),
)
members = Table(
    "members", metadata,
    Column("id", Integer, primary_key=True),
    Column("group_id", ForeignKey("expense_groups.id"), nullable=False),
    Column("name", String, nullable=False),
    Column("name_key", String, nullable=False),  # lower case, for uniqueness
    UniqueConstraint("group_id", "name_key"),
)
expenses = Table(
    "expenses", metadata,
    Column("id", Integer, primary_key=True),
    Column("group_id", ForeignKey("expense_groups.id"), nullable=False),
    Column("paid_by", String, nullable=False),
    Column("amount", String, nullable=False),  # text keeps Decimal exact
    Column("description", String, nullable=False),
    Column("split_type", String, nullable=False),
    Column("shares", JSON, nullable=False),
)


def _database_url():
    url = os.environ.get("DATABASE_URL", "sqlite:///expenses.db")
    # Hosts such as Render give postgres:// URLs; tell SQLAlchemy the driver.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


class Storage:
    """Owns the database engine. Every call to Storage() returns the same object."""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:  # two requests must not create two instances
            if cls._instance is None:
                instance = super().__new__(cls)
                instance.engine = create_engine(_database_url(), pool_pre_ping=True)
                metadata.create_all(instance.engine)
                cls._instance = instance
        return cls._instance

    def clear(self):
        """Delete all data (used by the tests)."""
        metadata.drop_all(self.engine)
        metadata.create_all(self.engine)
