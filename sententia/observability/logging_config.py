from __future__ import annotations

import logging.config
from typing import Any

from .records import JsonFormatter, TextFormatter

LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
FORMATS = ("json", "text")

THIRD_PARTY_LOGGERS = (
    "dotenv",
    "httpx",
    "httpx2",
    "mcp",
    "sentence_transformers",
    "transformers",
    "uvicorn",
)

_ERROR_STREAM = "ext://sys.stderr"


def build_logging_config(level: str, log_format: str) -> dict[str, Any]:
    """Build the logging configuration of the service for one level and one format.

    Args:
        level: Level of the loggers of the service — DEBUG, INFO, WARNING, ERROR or CRITICAL.
        log_format: Form of the records — "json" or "text".

    Returns:
        A logging configuration ready to be applied to the whole process.

    Raises:
        ValueError: The level or the format is unknown.
    """
    if level not in LEVELS:
        raise ValueError(f"unknown log level '{level}'")
    if log_format not in FORMATS:
        raise ValueError(f"unknown log format '{log_format}'")

    formatter = JsonFormatter if log_format == "json" else TextFormatter
    stderr = {"class": "logging.StreamHandler", "formatter": "service", "stream": _ERROR_STREAM}
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {"service": {"()": f"{formatter.__module__}.{formatter.__qualname__}"}},
        "handlers": {"stderr": stderr},
        "loggers": {
            "sententia": {"handlers": ["stderr"], "level": level, "propagate": False},
            **{name: {"handlers": ["stderr"], "level": "WARNING", "propagate": False} for name in THIRD_PARTY_LOGGERS},
        },
        "root": {"handlers": ["stderr"], "level": "WARNING"},
    }


def apply_logging_config(config: dict[str, Any]) -> None:
    """Apply a logging configuration to the whole process.

    Args:
        config: A logging configuration; the one of the service or the one of a host.
    """
    for logger in _existing_loggers():
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
        logger.filters.clear()
        logger.setLevel(logging.NOTSET)
        logger.propagate = True
        logger.disabled = False

    logging.config.dictConfig({**config, "disable_existing_loggers": False})


def _existing_loggers() -> list[logging.Logger]:
    """Every logger that exists — the root and each logger created so far."""
    return [
        logging.root,
        *(item for item in logging.root.manager.loggerDict.values() if isinstance(item, logging.Logger)),
    ]
