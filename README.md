# Danny 

**A personal AI desktop companion with a personality, voice interaction, persistent memory, and a floating desktop interface.**

Danny is a locally running desktop AI assistant designed to feel more like a personal companion than a conventional chatbot. It combines conversational AI, voice interaction, and long-term memory in a lightweight Windows desktop application.

## Features

- **Desktop Companion:** Floating animated duck interface with quick access to conversations.
- **Conversational AI:** Local LLM integration through Ollama.
- **Voice Interaction:** Speech recognition and text-to-speech capabilities.
- **Persistent Memory:** Stores preferences, facts, goals, corrections, and experiences across conversations.
- **Memory Management:** Inspect and delete stored memories.
- **Conversation History:** Saves conversations locally.
- **Voice Activity Detection:** Detects when the user starts speaking and can interrupt ongoing speech.
- **Local-first Architecture:** Keeps core application data and conversations on the local machine.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application |
| PySide6 | Desktop interface |
| Ollama | Local language model integration |
| SQLAlchemy | Database and persistence |
| SQLite | Local data storage |
| Alembic | Database migrations |
| Whisper | Speech recognition |
| Piper TTS | Speech synthesis |
| sounddevice | Audio input and output |
| pytest | Automated testing |

## Project Structure

```text
DuckyAssistant/
├── app/
│   ├── ai/
│   │   ├── chat_service.py
│   │   ├── conversation.py
│   │   ├── ollama_provider.py
│   │   ├── provider.py
│   │   ├── voice_activity.py
│   │   ├── voice_controller.py
│   │   ├── voice_engine.py
│   │   └── voice_listener.py
│   ├── core/
│   ├── database/
│   ├── ui/
│   │   ├── chat_window.py
│   │   └── widgets/
│   └── main.py
├── alembic/
├── tests/
├── .env.example
├── alembic.ini
├── pyproject.toml
└── README.md
```

## Getting Started

### Requirements

- Windows 10/11
- Python 3.14.6 (current development environment)
- Ollama
- A compatible local language model
- Microphone and audio output for voice features

### Installation

Clone the repository:

```powershell
git clone https://github.com/dascodingfrvr/Danny-AI-Assistant.git
cd Danny-AI-Assistant
```

Create and activate a virtual environment if you do not already have one:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -e ".[dev]"
```

Configure environment variables using `.env.example` as a reference.

Make sure Ollama is running and the required model is available before starting Danny.

### Run Danny

```powershell
python -m app.main
```

### Run Tests

```powershell
python -m pytest -q
```

## Memory Architecture

Danny's memory system is designed to distinguish between conversation history and information worth retaining.

Memory categories include:

- Preferences
- Facts
- Goals
- Corrections
- Experiences

Stored memories are persisted locally and can be inspected or deleted through the desktop interface.

## Roadmap

- [x] Desktop companion interface
- [x] Local conversational AI integration
- [x] Persistent memory foundation
- [x] Conversation history
- [x] Voice interaction foundation
- [x] Memory inspection and management
- [ ] Improve conversational consistency and reduce repetitive responses
- [ ] Improve voice interruption and audio handling
- [ ] More reliable context-aware memory retrieval
- [ ] Task execution and reminders
- [ ] Windows application packaging
- [ ] Further testing and performance optimization

## Development Philosophy

Danny is being developed with a focus on:

- Local execution and user control.
- Persistent, inspectable memory.
- Modular and maintainable architecture.
- Natural conversations rather than scripted interactions.
- Incremental development without sacrificing existing functionality.

---

**Danny is a work in progress.** Features and architecture are actively evolving.
