"""Manual integration test for Ducky's local AI."""

import asyncio

from app.ai.conversation import Conversation
from app.ai.ollama_provider import OllamaProvider


async def main() -> None:
    provider = OllamaProvider()

    print("Checking Ollama connection...")

    if not await provider.is_available():
        print("Ollama is unavailable. Start Ollama and try again.")
        return

    print("Ollama connected successfully!")

    ducky = Conversation(provider=provider)

    print("\nYou: Hello Ducky!")
    response = await ducky.send("Hello Ducky! Introduce yourself briefly.")
    print(f"\nDucky: {response}")

    print("\nYou: What is your name?")
    response = await ducky.send("What is your name?")
    print(f"\nDucky: {response}")


if __name__ == "__main__":
    asyncio.run(main())
