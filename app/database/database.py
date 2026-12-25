"""Create SQLite engines and sessions.

Each call to `open_database` owns one engine. Call `engine.dispose()` when
the caller is finished so SQLite can release the file.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import Settings


def create_db_engine(settings: Settings) -> Engine:
    """Open a SQLite engine with foreign keys enabled and WAL journaling."""
    settings.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        settings.database_url,
        connect_args={"check_same_thread": False},
        poolclass=NullPool,
    )

    @event.listens_for(engine, "connect")
    def _configure_sqlite(dbapi_connection: Any, connection_record: object) -> None:
        del connection_record
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    return engine


def open_database(settings: Settings) -> tuple[Engine, sessionmaker[Session]]:
    """Return an engine and a session factory bound to it."""
    engine = create_db_engine(settings)
    factory = sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)
    return engine, factory


@contextmanager
def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    """Commit the session on success and roll it back when an exception escapes."""
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
