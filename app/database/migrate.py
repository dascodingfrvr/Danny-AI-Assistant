"""Apply Alembic migrations to the database selected by settings.

`env.py` reads the database URL from `load_settings()`, so these helpers
publish the given settings through environment variables for the duration
of the Alembic command.
"""

import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from alembic.config import Config

from alembic import command
from app.core.config import Settings, project_root


def upgrade_database(settings: Settings) -> None:
    """Create or upgrade the SQLite schema to the latest revision."""
    _run(settings, command.upgrade, "head")


def downgrade_database(settings: Settings, revision: str = "base") -> None:
    """Revert the schema to `revision`. `base` removes every migration."""
    _run(settings, command.downgrade, revision)


def _run(settings: Settings, action: Callable[[Config, str], None], revision: str) -> None:
    settings.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    config = Config(_alembic_ini())
    with _settings_env(settings):
        action(config, revision)


def _alembic_ini() -> str:
    path = project_root() / "alembic.ini"
    if not path.is_file():
        raise FileNotFoundError(path)
    return str(path)


@contextmanager
def _settings_env(settings: Settings) -> Iterator[None]:
    updates = {
        "DUCKY_DATA_DIR": str(settings.data_dir),
        "DUCKY_DATABASE_PATH": str(settings.sqlite_path),
    }
    previous = {key: os.environ.get(key) for key in updates}
    os.environ.update(updates)
    try:
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
