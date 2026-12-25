"""Load and validate application settings.

Settings come from environment variables and an optional `.env` file.
Names use the `DUCKY_` prefix, for example `DUCKY_LOG_LEVEL`.
"""

from pathlib import Path

from pydantic import Field, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.exceptions import ConfigurationError

_LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})


def project_root() -> Path:
    """Return the repository root that contains the `app` package."""
    return Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Validated runtime settings."""

    model_config = SettingsConfigDict(
        env_prefix="DUCKY_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="Ducky", min_length=1, max_length=80)
    log_level: str = "INFO"
    data_dir: Path = Field(default_factory=lambda: project_root() / "data")
    database_path: Path | None = None

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> str:
        level = str(value).strip().upper()
        if level not in _LOG_LEVELS:
            allowed = ", ".join(sorted(_LOG_LEVELS))
            raise ValueError(f"log level must be one of: {allowed}")
        return level

    @field_validator("data_dir", mode="before")
    @classmethod
    def resolve_data_dir(cls, value: object) -> Path:
        if value is None or str(value).strip() == "":
            raise ValueError("data directory is required")
        path = Path(str(value).strip())
        if not path.is_absolute():
            path = project_root() / path
        return path

    @field_validator("database_path", mode="before")
    @classmethod
    def resolve_database_path(cls, value: object) -> Path | None:
        if value is None:
            return None
        if str(value).strip() == "":
            raise ValueError("database path cannot be blank")
        path = Path(str(value).strip())
        if not path.is_absolute():
            path = project_root() / path
        return path

    @property
    def log_dir(self) -> Path:
        """Directory where application log files are written."""
        return self.data_dir / "logs"

    @property
    def sqlite_path(self) -> Path:
        """SQLite file path. Defaults to `ducky.db` inside the data directory."""
        if self.database_path is not None:
            return self.database_path
        return self.data_dir / "ducky.db"

    @property
    def database_url(self) -> str:
        """SQLAlchemy URL for the local SQLite database."""
        return "sqlite:///" + self.sqlite_path.as_posix()


def load_settings() -> Settings:
    """Load settings and raise `ConfigurationError` when validation fails."""
    try:
        return Settings()
    except ValidationError as exc:
        raise ConfigurationError(str(exc)) from exc
