from collections.abc import Callable
from datetime import UTC, datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import (
    ConversationNotFoundError,
    InvalidDataError,
    ProfileNotFoundError,
)
from app.database.models import (
    LOCAL_PROFILE_KEY,
    ChatConversation,
    ChatMessage,
    UserProfile,
)


class _DisplayName(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    value: str = Field(min_length=1, max_length=80)


def validate_display_name(value: str) -> str:
    """Return a stripped display name or raise `InvalidDataError`."""
    try:
        return _DisplayName(value=value).value
    except ValidationError as exc:
        raise InvalidDataError("Display name must be 1 to 80 characters.") from exc


class UserProfileRepository:
    """Read and update the single local user profile."""

    def __init__(
        self,
        session: Session,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._session = session
        self._clock = clock or (lambda: datetime.now(UTC))

    def get(self) -> UserProfile | None:
        """Return the local profile, if it has been created."""
        return self._session.scalar(
            select(UserProfile).where(UserProfile.singleton_key == LOCAL_PROFILE_KEY)
        )

    def get_or_create(self, display_name: str = "Friend") -> UserProfile:
        """Return the local profile, creating it once.

        A later call does not change an existing display name. Use
        `update_display_name` for that.
        """
        name = validate_display_name(display_name)
        existing = self.get()
        if existing is not None:
            return existing

        now = self._clock()
        profile = UserProfile(
            singleton_key=LOCAL_PROFILE_KEY,
            display_name=name,
            created_at=now,
            updated_at=now,
        )
        try:
            with self._session.begin_nested():
                self._session.add(profile)
                self._session.flush()
        except IntegrityError:
            self._session.expunge(profile)
            winner = self.get()
            if winner is None:
                raise
            return winner
        return profile

    def update_display_name(self, display_name: str) -> UserProfile:
        """Change the stored display name."""
        name = validate_display_name(display_name)
        profile = self.get()
        if profile is None:
            raise ProfileNotFoundError("Create the local profile before renaming it.")
        profile.display_name = name
        profile.updated_at = self._clock()
        self._session.flush()
        return profile


class _ConversationTitle(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    value: str = Field(min_length=1, max_length=120)


class _MessageContent(BaseModel):
    value: str = Field(min_length=1)

    @field_validator("value")
    @classmethod
    def reject_blank_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message cannot be blank.")
        return value


class _MessageRole(BaseModel):
    value: Literal["user", "assistant"]


def validate_conversation_title(value: str) -> str:
    """Return a valid conversation title."""
    try:
        return _ConversationTitle(value=value).value
    except ValidationError as exc:
        raise InvalidDataError("Conversation title must be 1 to 120 characters.") from exc


def validate_message(role: str, content: str) -> tuple[str, str]:
    """Validate and return a message role and its content."""
    try:
        valid_role = _MessageRole(value=role).value
        valid_content = _MessageContent(value=content).value
        return valid_role, valid_content
    except ValidationError as exc:
        raise InvalidDataError("Message must have a valid role and non-empty content.") from exc


class ConversationRepository:
    """Create, retrieve, update, and delete saved conversations."""

    def __init__(
        self,
        session: Session,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._session = session
        self._clock = clock or (lambda: datetime.now(UTC))

    def create(self, title: str) -> ChatConversation:
        """Create a new conversation."""
        valid_title = validate_conversation_title(title)
        now = self._clock()

        conversation = ChatConversation(
            title=valid_title,
            created_at=now,
            updated_at=now,
        )
        self._session.add(conversation)
        self._session.flush()

        return conversation

    def get(self, conversation_id: int) -> ChatConversation:
        """Retrieve a conversation with its messages."""
        statement = (
            select(ChatConversation)
            .options(selectinload(ChatConversation.messages))
            .where(ChatConversation.id == conversation_id)
        )
        conversation = self._session.scalar(statement)

        if conversation is None:
            raise ConversationNotFoundError(f"Conversation {conversation_id} was not found.")

        return conversation

    def list_all(self) -> list[ChatConversation]:
        """Return conversations, newest activity first."""
        statement = select(ChatConversation).order_by(
            ChatConversation.updated_at.desc(),
            ChatConversation.id.desc(),
        )
        return list(self._session.scalars(statement).all())

    def add_message(
        self,
        conversation_id: int,
        role: str,
        content: str,
    ) -> ChatMessage:
        """Save a message and update the conversation timestamp."""
        valid_role, valid_content = validate_message(role, content)
        conversation = self.get(conversation_id)

        message = ChatMessage(
            role=valid_role,
            content=valid_content,
            created_at=self._clock(),
        )

        conversation.messages.append(message)
        conversation.updated_at = message.created_at

        self._session.flush()

        return message

    def rename(
        self,
        conversation_id: int,
        title: str,
    ) -> ChatConversation:
        """Rename an existing conversation."""
        valid_title = validate_conversation_title(title)
        conversation = self.get(conversation_id)

        conversation.title = valid_title
        conversation.updated_at = self._clock()

        self._session.flush()
        return conversation

    def delete(self, conversation_id: int) -> None:
        """Delete a conversation and its associated messages."""
        conversation = self.get(conversation_id)

        self._session.delete(conversation)
        self._session.flush()
