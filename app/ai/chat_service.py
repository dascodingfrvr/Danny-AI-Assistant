"""Coordinate AI conversations with persistent database storage."""

from dataclasses import dataclass
import re

from sqlalchemy.orm import Session, sessionmaker

from app.ai.conversation import Conversation, Message
from app.ai.provider import AIProvider
from app.database.database import session_scope
from app.database.repositories import ConversationRepository, MemoryRepository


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

        with session_scope(self._session_factory) as session:
            memories = MemoryRepository(session).list_all()
        memory_context = self._select_relevant_memories(user_message, memories)
        with session_scope(self._session_factory) as session:
            self._learn_from_feedback(session, user_message, history)

        conversation = Conversation(
            provider=self._provider,
            history=history,
            memory_context=memory_context,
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


    @staticmethod
    def _select_relevant_memories(user_message: str, memories: list) -> str:
        """Select a small set of useful memories."""
        stop = {"about", "after", "again", "also", "and", "are", "can",
                "could", "for", "from", "have", "help", "how", "into",
                "like", "make", "need", "that", "the", "this", "want",
                "what", "when", "where", "with", "would", "you", "your"}
        terms = {w for w in re.findall(r"[a-z0-9]+", user_message.lower())
                 if len(w) > 2 and w not in stop}

        selected = [m for m in memories if m.category == "preference"][:3]
        ranked = []
        for memory in memories:
            words = set(re.findall(r"[a-z0-9]+", memory.content.lower()))
            score = len(terms & words)
            if score:
                ranked.append((score, memory))

        ranked.sort(key=lambda x: x[0], reverse=True)
        for _, memory in ranked:
            if memory not in selected:
                selected.append(memory)
            if len(selected) >= 6:
                break

        return "\n".join(
            f"- [{m.category}; {m.source}] {m.content}"
            for m in selected[:6]
        )


    @staticmethod
    def _learn_from_feedback(session: Session, message: str,
                             history: list[Message]) -> None:
        """Save clear preferences and feedback expressed in ordinary language."""
        from app.database.repositories import MemoryRepository

        text = message.strip()
        repo = MemoryRepository(session)
        previous = next(
            (item.content for item in reversed(history)
             if item.role == "assistant"),
            "",
        )

        patterns = (
            (r"\b(?:i don't like|i do not like|i dislike|i hate|i'm not a fan of)\s+(.+)",
             "dislike"),
            (r"\b(?:i prefer|i'd rather have|i would rather have)\s+(.+)",
             "prefer"),
            (r"\b(?:i like|i love|i enjoy)\s+(.+)", "like"),
        )

        for pattern, kind in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if not match:
                continue

            subject = match.group(1).strip(" .!?")
            if subject.lower() in {"it", "that", "this", "them", "those"}:
                if not previous:
                    return
                subject = f"the previous assistant response: {previous[:180]}"

            if len(subject) < 2:
                return

            descriptions = {
                "dislike": f"Dislikes: {subject}",
                "prefer": f"Prefers: {subject}",
                "like": f"Likes: {subject}",
            }
            repo.create("preference", descriptions[kind], "user_stated")
            return

        if re.search(r"\b(that didn't work|that did not work|this failed|that failed)\b",
                     text, re.IGNORECASE):
            if previous:
                repo.create(
                    "experience",
                    f"Previous approach did not work: {previous[:180]}",
                    "observed_outcome",
                    0.9,
                )


    def get_memories(self, include_inactive: bool = False) -> list[dict]:
        """Return memory data safe to display in the UI."""
        from app.database.repositories import MemoryRepository

        with session_scope(self._session_factory) as session:
            memories = MemoryRepository(session).list_all(include_inactive)
            return [
                {"id": m.id, "category": m.category, "content": m.content,
                 "source": m.source, "active": m.is_active}
                for m in memories
            ]

    def delete_memory(self, memory_id: int) -> None:
        """Permanently delete a saved memory."""
        from app.database.repositories import MemoryRepository

        with session_scope(self._session_factory) as session:
            MemoryRepository(session).delete(memory_id)
