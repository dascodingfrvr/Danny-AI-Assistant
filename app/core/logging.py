"""Configure logging for the Ducky package.

Records are written as one JSON object per line. The `ducky` logger does
not propagate to the root logger, so library noise stays out of the log file.
"""

import json
import logging
from datetime import UTC, datetime
from typing import Any

from app.core.config import Settings


class JsonFormatter(logging.Formatter):
    """Format a log record as a single JSON line."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(settings: Settings) -> None:
    """Attach console and file handlers to the `ducky` logger."""
    settings.log_dir.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("ducky")
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)
    logger.setLevel(settings.log_level)
    logger.propagate = False

    formatter = JsonFormatter()
    file_handler = logging.FileHandler(settings.log_dir / "ducky.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
