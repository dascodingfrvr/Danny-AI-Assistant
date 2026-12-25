"""Tests for persistent AI chat orchestration."""

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.ai.chat_service import ChatService
from app.ai.provider import AIProvider
from app.database.models import Base
from app.database.repositories import ConversationRepository


class FakeProvider(AIProvider):
    """Predictable provider that records prompts."""

    def __init__(self, should_fail: bool = False) -> None:
        self.prompts: list[str] = []
        self.should_fail = should_fail

    async def generate_response(self, prompt: str) -> str:
        self.prompts.append(prompt)

        if self.should_fail:
            raise RuntimeError("Simulated provider failure.")

        return "Hello! I'm Ducky."

    async def is_available(self) -> bool:
        return True


@pytest.fixture
def session_factory() -> Iterator[sessionmaker[Session]]:
    """Provide an isolated in-memory database."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    yield factory

    engine.dispose()


def test_load_or_create_creates_first_conversation(
    session_factory: sessionmaker[Session],
) -> None:
    service = ChatService(session_factory, FakeProvider())

    state = service.load_or_create()

    assert state.conversation_id > 0
    assert state.messages == []


def test_load_or_create_restores_latest_conversation(
    session_factory: sessionmaker[Session],
) -> None:
    with Session(session_factory.kw["bind"]) as session:
        repository = ConversationRepository(session)
        first = repository.create("First")
        conversation_id = first.id

        repository.add_message(conversation_id, "user", "Earlier message")
        session.commit()

    service = ChatService(session_factory, FakeProvider())
    state = service.load_or_create()

    assert state.conversation_id == conversation_id
    assert len(state.messages) == 1
    assert state.messages[0].content == "Earlier message"


async def test_send_message_persists_user_and_assistant_messages(
    session_factory: sessionmaker[Session],
) -> None:
    provider = FakeProvider()
    service = ChatService(session_factory, provider)
    state = service.load_or_create()

    response = await service.send_message(state.conversation_id, "Hello Ducky!")

    with Session(session_factory.kw["bind"]) as session:
        saved = ConversationRepository(session).get(state.conversation_id)

    assert response == "Hello! I'm Ducky."
    assert [message.role for message in saved.messages] == ["user", "assistant"]
    assert saved.messages[0].content == "Hello Ducky!"
    assert saved.messages[1].content == response


@pytest.mark.asyncio
async def test_send_message_includes_previous_history(
    session_factory: sessionmaker[Session],
) -> None:
    provider = FakeProvider()
    service = ChatService(session_factory, provider)
    state = service.load_or_create()

    await service.send_message(state.conversation_id, "First message")
    await service.send_message(state.conversation_id, "Second message")

    assert "First message" in provider.prompts[1]
    assert "Hello! I'm Ducky." in provider.prompts[1]
    assert "Second message" in provider.prompts[1]


@pytest.mark.asyncio
async def test_user_message_survives_provider_failure(
    session_factory: sessionmaker[Session],
) -> None:
    provider = FakeProvider(should_fail=True)
    service = ChatService(session_factory, provider)
    state = service.load_or_create()

    with pytest.raises(RuntimeError, match="Simulated provider failure"):
        await service.send_message(state.conversation_id, "Save this message")

    with Session(session_factory.kw["bind"]) as session:
        saved = ConversationRepository(session).get(state.conversation_id)

    assert len(saved.messages) == 1
    assert saved.messages[0].role == "user"
    assert saved.messages[0].content == "Save this message"
