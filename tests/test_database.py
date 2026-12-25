"""Tests for migrations and the local user profile."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import inspect, text

from app.core.config import Settings, load_settings
from app.core.exceptions import InvalidDataError, ProfileNotFoundError
from app.database.database import open_database, session_scope
from app.database.migrate import downgrade_database, upgrade_database
from app.database.repositories import UserProfileRepository


@pytest.fixture
def database_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("DUCKY_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DUCKY_DATABASE_PATH", str(tmp_path / "ducky.db"))
    return load_settings()


def test_upgrade_creates_the_profile_table_and_downgrade_removes_it(
    database_settings: Settings,
) -> None:
    upgrade_database(database_settings)
    assert "user_profiles" in _table_names(database_settings)

    downgrade_database(database_settings)
    assert "user_profiles" not in _table_names(database_settings)


def test_upgrade_is_safe_to_run_twice(database_settings: Settings) -> None:
    upgrade_database(database_settings)
    upgrade_database(database_settings)

    assert "user_profiles" in _table_names(database_settings)


def test_sqlite_connection_enables_foreign_keys_and_wal(database_settings: Settings) -> None:
    upgrade_database(database_settings)
    engine, _factory = open_database(database_settings)
    try:
        with engine.connect() as connection:
            foreign_keys = connection.execute(text("PRAGMA foreign_keys")).scalar()
            journal_mode = connection.execute(text("PRAGMA journal_mode")).scalar()
    finally:
        engine.dispose()

    assert foreign_keys == 1
    assert str(journal_mode).lower() == "wal"


def test_profile_is_created_once_and_can_be_renamed(database_settings: Settings) -> None:
    upgrade_database(database_settings)
    created_at = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)
    renamed_at = datetime(2026, 12, 24, 15, 30, tzinfo=UTC)
    times = iter((created_at, renamed_at))
    engine, factory = open_database(database_settings)
    try:
        with factory() as session:
            repository = UserProfileRepository(session, clock=lambda: next(times))
            created = repository.get_or_create("  Ada  ")
            session.commit()
            created_id = created.id

        with factory() as session:
            repository = UserProfileRepository(session, clock=lambda: next(times))
            again = repository.get_or_create("Grace")
            renamed = repository.update_display_name(" Grace ")
            session.commit()
    finally:
        engine.dispose()

    assert again.id == created_id
    assert renamed.id == created_id
    assert renamed.display_name == "Grace"
    assert renamed.created_at == created_at
    assert renamed.updated_at == renamed_at


def test_blank_display_name_is_rejected(database_settings: Settings) -> None:
    upgrade_database(database_settings)
    engine, factory = open_database(database_settings)
    try:
        with factory() as session:
            repository = UserProfileRepository(session)
            with pytest.raises(InvalidDataError, match="1 to 80 characters"):
                repository.get_or_create("   ")
            session.rollback()
    finally:
        engine.dispose()


def test_rename_before_create_raises_profile_not_found(database_settings: Settings) -> None:
    upgrade_database(database_settings)
    engine, factory = open_database(database_settings)
    try:
        with factory() as session:
            repository = UserProfileRepository(session)
            with pytest.raises(ProfileNotFoundError):
                repository.update_display_name("Ada")
            session.rollback()
    finally:
        engine.dispose()


def test_session_scope_rolls_back_when_the_block_fails(database_settings: Settings) -> None:
    upgrade_database(database_settings)
    engine, factory = open_database(database_settings)
    try:
        with factory() as session:
            UserProfileRepository(session).get_or_create("Ada")
            session.commit()

        with pytest.raises(RuntimeError, match="fail before commit"):
            with session_scope(factory) as session:
                UserProfileRepository(session).update_display_name("Grace")
                raise RuntimeError("fail before commit")

        with factory() as session:
            profile = UserProfileRepository(session).get()
            assert profile is not None
            assert profile.display_name == "Ada"
    finally:
        engine.dispose()


def _table_names(settings: Settings) -> set[str]:
    engine, _factory = open_database(settings)
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()
