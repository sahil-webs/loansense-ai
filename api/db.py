"""The database tables, and how the app talks to them.

DATABASE_URL chooses the database: PostgreSQL in Docker, or a SQLite file when it is not set.
Tables are created and changed only by the files in migrations/.
"""
import os
from contextlib import contextmanager
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import (
    BigInteger, Boolean, Column, DateTime, Engine, Float, ForeignKey, Integer, MetaData, String,
    Table, Text, create_engine, event, true,
)

metadata = MetaData(naming_convention={
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
})


def now() -> datetime:
    return datetime.now(UTC)


def key(name: str, target: str, **options) -> Column:
    """A link to another table, with an index so that lookups stay fast."""
    return Column(name, ForeignKey(target), **{"index": True, "nullable": False} | options)


def time_column() -> Column:
    return Column("time", DateTime(timezone=True), nullable=False, default=now)


users = Table(
    "users", metadata,
    Column("id", Integer, primary_key=True),
    Column("username", String(50), nullable=False, unique=True),
    Column("password_hash", Text, nullable=False),
    Column("role", String(10), nullable=False),  # officer or admin
    Column("active", Boolean, nullable=False, server_default=true()),
    Column("failed_logins", Integer, nullable=False, server_default="0"),
    Column("locked_until", DateTime(timezone=True)),
)
sessions = Table(
    "sessions", metadata,
    Column("token_hash", String(64), primary_key=True),  # never the token itself
    key("user_id", "users.id"),
    Column("expires_at", DateTime(timezone=True), nullable=False),
)
applications = Table(
    "applications", metadata,
    Column("id", Integer, primary_key=True),
    Column("applicant_name", Text, nullable=False),
    # Whole numbers are exact in every database: 100 paise = 1 rupee, 100 points = 1%.
    Column("amount_paise", BigInteger, nullable=False),
    Column("rate_points", Integer, nullable=False),
    Column("months", Integer, nullable=False),
    Column("status", String(10), nullable=False),  # new, extracted, reviewed, approved, rejected
    key("created_by", "users.id"),
)
documents = Table(
    "documents", metadata,
    Column("id", Integer, primary_key=True),
    key("application_id", "applications.id"),
    Column("type", String(20), nullable=False),
    Column("file_name", Text, nullable=False),
)
fields = Table(
    "fields", metadata,
    Column("id", Integer, primary_key=True),
    key("document_id", "documents.id"),
    Column("name", String(20), nullable=False),
    Column("original_value", Text),  # what the system read; never overwritten
    Column("corrected_value", Text),
    key("corrected_by", "users.id", nullable=True, index=False),
    Column("confidence", Float),  # 0 to 1; empty when nothing was read
)
report_loans = Table(  # the loans listed in a credit report
    "report_loans", metadata,
    Column("id", Integer, primary_key=True),
    key("document_id", "documents.id"),
    Column("lender", Text, nullable=False),
    Column("kind", Text, nullable=False),
    Column("active", Boolean, nullable=False),
    Column("emi_paise", BigInteger, nullable=False),
    Column("overdue_paise", BigInteger, nullable=False),
)
rule_results = Table(
    "rule_results", metadata,
    Column("id", Integer, primary_key=True),
    key("application_id", "applications.id"),
    Column("rule", Text, nullable=False),
    Column("input_value", Text, nullable=False),
    Column("passed", Boolean),  # empty when there is nothing to judge
    Column("clause", String(10), nullable=False),
)
memos = Table(
    "memos", metadata,
    Column("id", Integer, primary_key=True),
    key("application_id", "applications.id"),
    Column("text", Text, nullable=False),
    Column("version", Integer, nullable=False),
)
decisions = Table(
    "decisions", metadata,
    Column("id", Integer, primary_key=True),
    # unique: the database itself refuses a second decision
    key("application_id", "applications.id", index=False, unique=True),
    key("officer_id", "users.id", index=False),
    Column("decision", String(10), nullable=False),
    Column("reason", Text, nullable=False),
    time_column(),
)
audit_log = Table(
    "audit_log", metadata,
    Column("id", Integer, primary_key=True),
    key("user_id", "users.id"),
    Column("action", Text, nullable=False),
    key("application_id", "applications.id", nullable=True),  # empty for user management
    time_column(),
)


def storage_dir() -> Path:
    path = Path(os.environ.get("LOANSENSE_STORAGE", "storage"))
    (path / "uploads").mkdir(parents=True, exist_ok=True)
    return path


def database_url() -> str:
    return os.environ.get("DATABASE_URL") or f"sqlite:///{storage_dir() / 'loansense_v2.db'}"


@lru_cache
def engine_for(url: str) -> Engine:
    engine = create_engine(url, pool_pre_ping=True)
    if engine.dialect.name == "sqlite":
        @event.listens_for(engine, "connect")
        def connect(connection, _):
            connection.isolation_level = None  # we start transactions ourselves, below
            connection.execute("PRAGMA foreign_keys = ON")

        @event.listens_for(engine, "begin")
        def begin(connection):
            connection.exec_driver_sql("BEGIN IMMEDIATE")  # one change at a time
    return engine


@contextmanager
def transaction():
    """Save every change made inside the block, or none of them if something fails."""
    with engine_for(database_url()).begin() as conn:
        yield conn


def upgrade() -> None:
    """Bring the database up to the newest version, keeping its data."""
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent.parent / "migrations"))
    command.upgrade(config, "head")


def log(conn, user_id: int, action: str, application_id: int | None = None) -> None:
    conn.execute(audit_log.insert().values(
        user_id=user_id, action=action, application_id=application_id))
