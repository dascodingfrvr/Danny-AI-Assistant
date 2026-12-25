"""Common interface for AI providers."""

from abc import ABC, abstractmethod


class AIProvider(ABC):
    """Contract that every Ducky AI provider must implement."""

    @abstractmethod
    async def generate_response(self, prompt: str) -> str:
        """Generate a response from a user prompt."""
        raise NotImplementedError

    @abstractmethod
    async def is_available(self) -> bool:
        """Check whether the AI provider is reachable."""
        raise NotImplementedError
