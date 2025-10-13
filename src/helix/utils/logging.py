"""Enhanced logging helpers for Helix."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Optional


class StructuredFormatter(logging.Formatter):
    """Formatter that outputs structured logs."""

    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        standard_attrs = {
            "name",
            "msg",
            "args",
            "levelname",
            "levelno",
            "pathname",
            "filename",
            "module",
            "exc_info",
            "exc_text",
            "stack_info",
            "lineno",
            "funcName",
            "created",
            "msecs",
            "relativeCreated",
            "thread",
            "threadName",
            "processName",
            "process",
        }

        extra_fields = {
            key: value
            for key, value in record.__dict__.items()
            if key not in standard_attrs and not key.startswith("_")
        }
        if extra_fields:
            log_data["extra"] = extra_fields

        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_data)


def configure_logging(
    level: int = logging.INFO,
    name: Optional[str] = None,
    log_file: Optional[Path] = None,
    log_to_console: bool = True,
    structured: bool = False,
) -> logging.Logger:
    """Configure comprehensive logging for Helix."""

    logger_name = name or "helix"
    logger = logging.getLogger(logger_name)
    logger.handlers = []
    logger.setLevel(level)

    if structured:
        formatter: logging.Formatter = StructuredFormatter()
    else:
        formatter = logging.Formatter(
            fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S',
        )

    if log_to_console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    elif not log_to_console:
        default_log = Path.home() / ".helix" / "logs" / "helix.log"
        default_log.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(default_log)
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    logger.info(
        "Logging configured",
        extra={
            "level": logging.getLevelName(level),
            "log_file": str(log_file) if log_file else None,
            "console": log_to_console,
            "structured": structured,
        },
    )

    return logger


def setup_component_logging() -> None:
    """Setup logging for all Helix components."""

    logging.getLogger('helix.llm').setLevel(logging.DEBUG)
    logging.getLogger('helix.config').setLevel(logging.DEBUG)
    logging.getLogger('helix.data').setLevel(logging.INFO)
    logging.getLogger('helix.controlpane').setLevel(logging.INFO)
    logging.getLogger('helix.agents').setLevel(logging.INFO)

    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('requests').setLevel(logging.WARNING)
    logging.getLogger('matplotlib').setLevel(logging.WARNING)

    logging.info("Component logging configured")


_default_logger = configure_logging()
setup_component_logging()


__all__ = [
    "configure_logging",
    "setup_component_logging",
    "StructuredFormatter",
]
