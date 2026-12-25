"""Coordinate AI conversations with persistent database storage."""

from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from app.ai.conversation import Conversation, Message
from app.ai.provider import AIProvider
from app.database.database import session_scope
from app.database.repositories import ConversationRepository


@dataclass
class ChatState:
    """A conversation and its saved message history."""

    conversation_id: int
    messages: list[Message]


class ChatService:
    """Manage persistent conversations while keeping AI logic separate."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        provider: AIProvider,
    ) -> None:
        self._session_factory = session_factory
        self._provider = provider

    def load_or_create(self) -> ChatState:
        """Load the latest conversation or create the first one."""
        with session_scope(self._session_factory) as session:
            repository = ConversationRepository(session)
            conversations = repository.list_all()

            if conversations:
                saved = repository.get(conversations[0].id)
            else:
                saved = repository.create("New conversation")

            messages = [
                Message(role=message.role, content=message.content) for message in saved.messages
            ]

            return ChatState(
                conversation_id=saved.id,
                messages=messages,
            )

    async def send_message(
        self,
        conversation_id: int,
        user_message: str,
    ) -> str:
        """Persist a user message, request a response, and save it."""
        with session_scope(self._session_factory) as session:
            repository = ConversationRepository(session)
            saved = repository.get(conversation_id)

            history = [
                Message(role=message.role, content=message.content) for message in saved.messages
            ]

            repository.add_message(
                conversation_id,
                "user",
                user_message,
            )

        conversation = Conversation(
            provider=self._provider,
            history=history,
        )
        response = await conversation.send(user_message)

        with session_scope(self._session_factory) as session:
            repository = ConversationRepository(session)
            repository.add_message(
                conversation_id,
                "assistant",
                response,
            )

        return response
