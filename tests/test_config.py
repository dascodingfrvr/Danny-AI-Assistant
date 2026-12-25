"""Tests for application settings."""

import pytest

from app.core.config import load_settings, project_root
from app.core.exceptions import ConfigurationError


def test_default_paths_stay_inside_the_project(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DUCKY_DATA_DIR", raising=False)
    monkeypatch.delenv("DUCKY_LOG_LEVEL", raising=False)
    monkeypatch.delenv("DUCKY_APP_NAME", raising=False)
    monkeypatch.delenv("DUCKY_DATABASE_PATH", raising=False)

    settings = load_settings()

    assert settings.app_name == "Ducky"
    assert settings.log_level == "INFO"
    assert settings.data_dir == project_root() / "data"
    assert settings.log_dir == project_root() / "data" / "logs"
    assert settings.database_path is None
    assert settings.sqlite_path == project_root() / "data" / "ducky.db"
    assert settings.database_url == "sqlite:///" + (project_root() / "data" / "ducky.db").as_posix()


def test_relative_data_dir_resolves_from_the_project_root(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DUCKY_DATA_DIR", "custom-data")

    settings = load_settings()

    assert settings.data_dir == project_root() / "custom-data"


def test_environment_overrides_name_and_log_level(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DUCKY_APP_NAME", "Test Ducky")
    monkeypatch.setenv("DUCKY_LOG_LEVEL", "debug")

    settings = load_settings()

    assert settings.app_name == "Test Ducky"
    assert settings.log_level == "DEBUG"


def test_invalid_log_level_raises_configuration_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DUCKY_LOG_LEVEL", "verbose")

    with pytest.raises(ConfigurationError):
        load_settings()


def test_relative_database_path_resolves_from_the_project_root(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DUCKY_DATABASE_PATH", "custom-data/ducky.db")

    settings = load_settings()

    assert settings.sqlite_path == project_root() / "custom-data" / "ducky.db"


def test_blank_database_path_raises_configuration_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DUCKY_DATABASE_PATH", "   ")

    with pytest.raises(ConfigurationError):
        load_settings()


def test_blank_data_dir_raises_configuration_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DUCKY_DATA_DIR", "   ")

    with pytest.raises(ConfigurationError):
        load_settings()
