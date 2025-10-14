"""Enhanced logging utilities for Helix.

This module provides a thin wrapper around :mod:`logging` that ensures
structured ``extra`` values are always handled gracefully.  The
``HelixLoggerAdapter`` enriches log messages with formatted key/value
pairs while avoiding the dreaded "'LogRecord' object has no attribute"
errors when custom attributes are missing.

Running the module directly will execute a small demonstration to verify
that logging is configured as expected::

    python -m helix.utils.proper_logging
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, Mapping, MutableMapping, Optional

DEFAULT_FORMAT = (
    "%(asctime)s - %(name)s - %(levelname)s - %(message)s%(structured_extra)s"
)
DEFAULT_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
STRUCTURED_EXTRA_KEY = "structured_extra"


class StructuredExtraFilter(logging.Filter):
    """Ensure every log record has the structured extra attribute."""

    def filter(self, record: logging.LogRecord) -> bool:  # noqa: D401 - short description
        if not hasattr(record, STRUCTURED_EXTRA_KEY):
            setattr(record, STRUCTURED_EXTRA_KEY, "")
        return True


class HelixLoggerAdapter(logging.LoggerAdapter):
    """Logger adapter that renders ``extra`` dictionaries consistently."""

    def __init__(self, logger: logging.Logger, extra: Optional[Mapping[str, Any]] = None):
        super().__init__(logger, dict(extra or {}))

    @staticmethod
    def _stringify_items(extra_items: Mapping[str, Any]) -> str:
        parts: list[str] = []
        for key in sorted(extra_items):
            value = extra_items[key]
            parts.append(f"{key}={HelixLoggerAdapter._format_value(value)}")
        if not parts:
            return ""
        return " [" + ", ".join(parts) + "]"

    @staticmethod
    def _format_value(value: Any) -> str:
        if isinstance(value, (str, int, float, bool, type(None))):
            return str(value)
        if isinstance(value, (list, tuple, set)):
            preview = ", ".join(map(str, list(value)[:5]))
            if len(value) > 5:
                preview += ", …"
            return f"[{preview}]"
        if isinstance(value, dict):
            preview_items = list(value.items())[:5]
            preview = ", ".join(f"{k}:{v}" for k, v in preview_items)
            if len(value) > 5:
                preview += ", …"
            return "{" + preview + "}"
        return repr(value)

    def process(self, msg: str, kwargs: MutableMapping[str, Any]):  # type: ignore[override]
        extra_kw = kwargs.pop("extra", None)
        combined: Dict[str, Any] = dict(self.extra)
        if isinstance(extra_kw, Mapping):
            combined.update(extra_kw)
        structured = self._stringify_items(combined)
        wrapper_extra = kwargs.setdefault("extra", {})
        if not isinstance(wrapper_extra, dict):
            # Logging expects a mutable mapping for ``extra``; fall back if misused.
            wrapper_extra = {}
            kwargs["extra"] = wrapper_extra
        wrapper_extra[STRUCTURED_EXTRA_KEY] = structured
        return msg, kwargs

    def bind(self, **extra: Any) -> "HelixLoggerAdapter":
        """Return a new adapter with additional contextual information."""

        merged = dict(self.extra)
        merged.update(extra)
        return HelixLoggerAdapter(self.logger, merged)


def _ensure_directory(path: Path) -> None:
    if not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)


def setup_logging(
    level: str | int = "INFO",
    log_file: Optional[Path] = None,
    console: bool = True,
    fmt: str = DEFAULT_FORMAT,
    datefmt: str = DEFAULT_DATE_FORMAT,
) -> None:
    """Configure application wide logging.

    Parameters
    ----------
    level:
        Logging level as understood by :func:`logging.getLevelName`.
    log_file:
        Optional path to a log file.  Parent directories will be created
        automatically.
    console:
        Whether to emit log lines to stderr.
    fmt:
        Log message format string.
    datefmt:
        Date format used by the formatter.
    """

    resolved_level = logging.getLevelName(level) if isinstance(level, str) else level
    if isinstance(resolved_level, str):
        resolved_level = logging.INFO

    root_logger = logging.getLogger()
    root_logger.setLevel(resolved_level)
    root_logger.handlers.clear()

    formatter = logging.Formatter(fmt=fmt, datefmt=datefmt)

    def _attach_handler(handler: logging.Handler) -> None:
        handler.setFormatter(formatter)
        handler.addFilter(StructuredExtraFilter())
        root_logger.addHandler(handler)

    if log_file is not None:
        _ensure_directory(log_file)
        file_handler = logging.FileHandler(log_file)
        _attach_handler(file_handler)

    if console:
        console_handler = logging.StreamHandler()
        _attach_handler(console_handler)

    if not root_logger.handlers:
        # Provide a null handler so that logging calls succeed even if the
        # caller opts out of console and file output.
        root_logger.addHandler(logging.NullHandler())


def get_logger(name: Optional[str] = None, **context: Any) -> HelixLoggerAdapter:
    """Return a :class:`HelixLoggerAdapter` with optional contextual data."""

    logger = logging.getLogger(name)
    adapter = HelixLoggerAdapter(logger, context)
    return adapter


def _demo() -> None:
    log_dir = Path.home() / ".helix" / "logs"
    setup_logging(level="DEBUG", log_file=log_dir / "demo.log", console=True)

    logger = get_logger("helix.utils.proper_logging", component="demo")
    logger.info("Logger initialized")
    logger.debug("Debugging values", extra={"numbers": [1, 2, 3, 4, 5, 6]})
    try:
        raise ValueError("demonstration error")
    except ValueError:
        logger.exception("Handled exception", extra={"handled": True})

    print(f"Demo log written to {log_dir / 'demo.log'}")


if __name__ == "__main__":
    _demo()
