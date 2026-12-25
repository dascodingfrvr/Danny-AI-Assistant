"""Tests for the saved conversation repository."""

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConversationNotFoundError, InvalidDataError
from app.database.models import Base, ChatMessage
from app.database.repositories import ConversationRepository


@pytest.fixture
def session() -> Iterator[Session]:
    """Provide an isolated in-memory database session."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as db_session:
        yield db_session

    engine.dispose()


def test_create_and_retrieve_conversation(session: Session) -> None:
    repository = ConversationRepository(session)

    conversation = repository.create("First conversation")

    retrieved = repository.get(conversation.id)

    assert retrieved.id == conversation.id
    assert retrieved.title == "First conversation"
    assert retrieved.messages == []


def test_add_message_and_retrieve_history(session: Session) -> None:
    repository = ConversationRepository(session)
    conversation = repository.create("Test conversation")

    repository.add_message(conversation.id, "user", "Hello Ducky!")
    repository.add_message(conversation.id, "assistant", "Hello! I'm Ducky.")

    retrieved = repository.get(conversation.id)

    assert len(retrieved.messages) == 2
    assert retrieved.messages[0].role == "user"
    assert retrieved.messages[0].content == "Hello Ducky!"
    assert retrieved.messages[1].role == "assistant"


def test_rename_conversation(session: Session) -> None:
    repository = ConversationRepository(session)
    conversation = repository.create("Old title")

    repository.rename(conversation.id, "New title")

    assert repository.get(conversation.id).title == "New title"


def test_list_conversations(session: Session) -> None:
    repository = ConversationRepository(session)

    first = repository.create("First")
    second = repository.create("Second")

    conversations = repository.list_all()

    assert len(conversations) == 2
    assert conversations[0].id == second.id
    assert conversations[1].id == first.id


def test_reject_invalid_conversation_data(session: Session) -> None:
    repository = ConversationRepository(session)
    conversation = repository.create("Valid title")

    with pytest.raises(InvalidDataError):
        repository.create("   ")

    with pytest.raises(InvalidDataError):
        repository.add_message(conversation.id, "system", "Invalid role")

    with pytest.raises(InvalidDataError):
        repository.add_message(conversation.id, "user", "   ")


def test_missing_conversation_raises_error(session: Session) -> None:
    repository = ConversationRepository(session)

    with pytest.raises(ConversationNotFoundError):
        repository.get(999)


def test_delete_conversation_removes_messages(session: Session) -> None:
    repository = ConversationRepository(session)
    conversation = repository.create("To delete")

    repository.add_message(conversation.id, "user", "Hello")

    repository.delete(conversation.id)

    message_count = session.scalar(select(func.count()).select_from(ChatMessage))

    assert message_count == 0

    with pytest.raises(ConversationNotFoundError):
        repository.get(conversation.id)
