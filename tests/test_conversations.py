"""Tests for Ducky's conversation manager."""

import pytest

from app.ai.conversation import Conversation
from app.ai.provider import AIProvider


class FakeProvider(AIProvider):
    """Predictable provider for unit testing."""

    async def generate_response(self, prompt: str) -> str:
        return "Hello! I'm Ducky."

    async def is_available(self) -> bool:
        return True


@pytest.mark.asyncio
async def test_conversation_stores_messages() -> None:
    conversation = Conversation(provider=FakeProvider())

    response = await conversation.send("Hello Ducky!")

    assert response == "Hello! I'm Ducky."
    assert len(conversation.history) == 2
    assert conversation.history[0].role == "user"
    assert conversation.history[1].role == "assistant"


@pytest.mark.asyncio
async def test_conversation_rejects_empty_messages() -> None:
    conversation = Conversation(provider=FakeProvider())

    with pytest.raises(ValueError, match="Message cannot be empty"):
        await conversation.send("   ")


@pytest.mark.asyncio
async def test_clear_history() -> None:
    conversation = Conversation(provider=FakeProvider())

    await conversation.send("Hello")
    conversation.clear_history()

    assert conversation.history == []
