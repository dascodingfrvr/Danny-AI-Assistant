"""Tests for JSON logging setup."""

import json
import logging
from pathlib import Path

import pytest

from app.core.config import load_settings
from app.core.logging import configure_logging


def test_configure_logging_writes_a_json_line(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DUCKY_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DUCKY_LOG_LEVEL", "INFO")
    settings = load_settings()

    configure_logging(settings)
    logging.getLogger("ducky.tests").info("hello from ducky")

    log_file = settings.log_dir / "ducky.log"
    payload = json.loads(log_file.read_text(encoding="utf-8").splitlines()[-1])

    assert payload["level"] == "INFO"
    assert payload["logger"] == "ducky.tests"
    assert payload["message"] == "hello from ducky"
    assert "timestamp" in payload


def test_debug_records_are_dropped_at_info_level(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DUCKY_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DUCKY_LOG_LEVEL", "INFO")
    settings = load_settings()

    configure_logging(settings)
    logging.getLogger("ducky.tests").debug("hidden detail")

    log_file = settings.log_dir / "ducky.log"
    assert log_file.read_text(encoding="utf-8") == ""
