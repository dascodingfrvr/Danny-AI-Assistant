"""Tests for Danny's persistent memory repository."""

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.exceptions import InvalidDataError, MemoryNotFoundError
from app.database.models import Base
from app.database.repositories import MemoryRepository


@pytest.fixture
def session() -> Iterator[Session]:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db_session:
        yield db_session
    engine.dispose()


def test_create_and_retrieve_memory(session: Session) -> None:
    repo = MemoryRepository(session)
    memory = repo.create("preference", "Prefers concise replies", "user_stated")
    saved = repo.get(memory.id)
    assert saved.content == "Prefers concise replies"
    assert saved.category == "preference"
    assert saved.is_active is True


def test_duplicate_memory_is_updated_not_duplicated(session: Session) -> None:
    repo = MemoryRepository(session)
    first = repo.create("fact", "Uses Windows", "user_stated")
    second = repo.create("fact", "Uses Windows", "user_corrected", 0.9)
    assert first.id == second.id
    assert len(repo.list_all()) == 1
    assert second.source == "user_corrected"


def test_search_memories(session: Session) -> None:
    repo = MemoryRepository(session)
    repo.create("preference", "Likes concise answers", "user_stated")
    repo.create("goal", "Learning robotics", "user_stated")
    results = repo.search("robotics")
    assert len(results) == 1
    assert results[0].category == "goal"


def test_update_memory(session: Session) -> None:
    repo = MemoryRepository(session)
    memory = repo.create("fact", "Uses Windows", "user_stated")
    updated = repo.update(memory.id, content="Uses Windows 11")
    assert updated.content == "Uses Windows 11"


def test_deactivate_memory(session: Session) -> None:
    repo = MemoryRepository(session)
    memory = repo.create("goal", "Learn robotics", "user_stated")
    repo.deactivate(memory.id)
    assert repo.list_all() == []
    assert len(repo.list_all(include_inactive=True)) == 1


def test_delete_memory(session: Session) -> None:
    repo = MemoryRepository(session)
    memory = repo.create("fact", "Temporary fact", "user_stated")
    repo.delete(memory.id)
    with pytest.raises(MemoryNotFoundError):
        repo.get(memory.id)


def test_reject_invalid_memory(session: Session) -> None:
    repo = MemoryRepository(session)
    with pytest.raises(InvalidDataError):
        repo.create("invalid", "Content", "user_stated")
    with pytest.raises(InvalidDataError):
        repo.create("fact", "   ", "user_stated")
    with pytest.raises(InvalidDataError):
        repo.create("fact", "Content", "invalid")
    with pytest.raises(InvalidDataError):
        repo.create("fact", "Content", "user_stated", 2.0)


def test_missing_memory_raises_error(session: Session) -> None:
    with pytest.raises(MemoryNotFoundError):
        MemoryRepository(session).get(999)
