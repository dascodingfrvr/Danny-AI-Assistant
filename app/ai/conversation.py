"""Conversation management for Ducky."""

from dataclasses import dataclass, field

from app.ai.provider import AIProvider


@dataclass
class Message:
    """A single conversation message."""

    role: str
    content: str


@dataclass
class Conversation:
    """Manage conversation history and AI responses."""

    provider: AIProvider
    system_prompt: str = (
        "You are Ducky, a friendly, warm, playful and helpful "
        "desktop AI assistant. You speak naturally, stay concise "
        "when appropriate, and help the user with everyday tasks. "
        "You never pretend to perform actions you have not performed."
    )
    history: list[Message] = field(default_factory=list)

    async def send(self, user_message: str) -> str:
        """Send a message and store the conversation history."""
        if not user_message.strip():
            raise ValueError("Message cannot be empty.")

        messages = [
            f"System: {self.system_prompt}",
            *[f"{message.role.capitalize()}: {message.content}" for message in self.history],
            f"User: {user_message.strip()}",
            "Ducky:",
        ]

        prompt = "\n\n".join(messages)
        response = await self.provider.generate_response(prompt)

        self.history.append(Message("user", user_message.strip()))
        self.history.append(Message("assistant", response))

        return response

    def clear_history(self) -> None:
        """Clear the current conversation history."""
        self.history.clear()
