# Ducky

Ducky is a local-first desktop AI assistant with a floating duck companion. Phase 1 currently covers configuration, logging, and a SQLite database. The desktop window, local model, voice, tasks, and reminders are not built yet.

## Features in this slice

- Validated settings from environment variables and an optional `.env` file.
- JSON log lines written under the configured data directory.
- A SQLite database with versioned migrations and one `user_profiles` table.
- Unit tests that run without a language model or audio hardware.

## Technology choices

| Choice | Why |
|---|---|
| Existing `.venv` (Python 3.14.6) | It already matches the project interpreter. It is not recreated. |
| Pydantic Settings | Settings are validated before the rest of the app starts. |
| Standard-library logging | JSON logs need no extra package. |
| pytest and Ruff | Tests and lint run on the same Python as the app. |
| Pip cache on `D:\DuckyAssistant\.cache\pip` | `C:` has very little free space. |

PySide6, SQLAlchemy, Ollama, and speech libraries are compatible with Python 3.14 and will be added in the phase that uses them.

## Layout

| Path | Responsibility |
|---|---|
| `app/core/config.py` | Load and validate settings. Resolve data paths onto this drive. |
| `app/core/logging.py` | Attach JSON console and file logging to the `ducky` logger. |
| `app/core/exceptions.py` | Shared error types, including `ConfigurationError`. |
| `tests/` | Unit tests for settings and logging. |
| `.env.example` | Documented environment variables. Copy to `.env` for local overrides. |

Runtime files such as logs go in `data/`, which Git ignores.

## Setup

Run these commands from `D:\DuckyAssistant`:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check app tests
```

The virtual environment's pip cache is `D:\DuckyAssistant\.cache\pip`, set in `.venv\pip.ini`.

Copy `.env.example` to `.env` when you want local overrides. A missing `.env` is fine; defaults are used.

| Variable | Default | Purpose |
|---|---|---|
| `DUCKY_APP_NAME` | `Ducky` | Display name stored in settings. |
| `DUCKY_LOG_LEVEL` | `INFO` | One of `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`. |
| `DUCKY_DATA_DIR` | `D:\DuckyAssistant\data` | Database, logs, and other runtime files. Relative values are resolved from the project root. |

## Roadmap

1. Foundation: settings, logging, tests, Git. This slice.
2. Desktop window and floating duck.
3. Local model through an interchangeable provider.
4. Offline speech recognition and speech synthesis.
5. Tasks, reminders, and checked natural-language actions.
6. Explicit long-term memory, separate from conversation history.
7. Broader tests and resource limits.
8. Windows packaging.

## Known limitations

- There is no window, tray icon, model, microphone, or database yet.
- Logging is configured only when `configure_logging()` is called. Nothing calls it at startup until the desktop app exists.
- Reminders, memory, and permissions are not implemented, so they cannot be demonstrated yet.
