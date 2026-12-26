"""Common interface for AI providers."""

from abc import ABC, abstractmethod


class AIProvider(ABC):
    """Contract that every Ducky AI provider must implement."""

    @abstractmethod
    async def generate_response(self, prompt: str) -> str:
        """Generate a response from a user prompt."""
        raise NotImplementedError

    async def generate_chat_response(
        self, messages: list[dict[str, str]]
    ) -> str:
        """Backward-compatible chat interface for providers."""
        prompt = "\n\n".join(
            f"{item['role'].capitalize()}: {item['content']}"
            for item in messages
        )
        return await self.generate_response(prompt)

    @abstractmethod
    async def is_available(self) -> bool:
        """Check whether the AI provider is reachable."""
        raise NotImplementedError
