"""Ollama-backed local AI provider."""

import httpx

from app.ai.provider import AIProvider


class OllamaProvider(AIProvider):
    """Generate responses using a locally running Ollama instance."""

    def __init__(
        self,
        model: str = "qwen2.5:3b",
        base_url: str = "http://127.0.0.1:11434",
        timeout: float = 120.0,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def is_available(self) -> bool:
        """Return whether the Ollama server is reachable."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
            return True
        except httpx.HTTPError, OSError:
            return False

    async def generate_chat_response(
        self, messages: list[dict[str, str]]
    ) -> str:
        """Generate a response using Ollama's native chat API."""
        if not messages:
            raise ValueError("Messages cannot be empty.")

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0.7},
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                )
                response.raise_for_status()
                result = response.json()
        except httpx.TimeoutException as exc:
            raise RuntimeError("Ollama response timed out.") from exc
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Could not communicate with Ollama: {exc}") from exc

        content = result.get("message", {}).get("content")
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("Ollama returned an empty or invalid response.")

        return content.strip()

    async def generate_response(self, prompt: str) -> str:
        """Generate a response using the configured local model."""
        if not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/api/generate",
                    json=payload,
                )
                response.raise_for_status()
                result = response.json()

        except httpx.TimeoutException as exc:
            raise RuntimeError("Ollama response timed out.") from exc
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Could not communicate with Ollama: {exc}") from exc

        generated_text = result.get("response")

        if not isinstance(generated_text, str) or not generated_text.strip():
            raise RuntimeError("Ollama returned an empty or invalid response.")

        return generated_text.strip()
