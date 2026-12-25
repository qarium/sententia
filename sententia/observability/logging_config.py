from __future__ import annotations

from typing import Any


def build_logging_config(level: str, log_format: str) -> dict[str, Any]:
    """Build the logging configuration of the service for one level and one format.

    Args:
        level: Level of the loggers of the service — DEBUG, INFO, WARNING, ERROR or CRITICAL.
        log_format: Form of the records — "json" or "text".

    Returns:
        A logging configuration ready to be applied to the whole process.
    """
    raise NotImplementedError


def apply_logging_config(config: dict[str, Any]) -> None:
    """Apply a logging configuration to the whole process.

    Args:
        config: A logging configuration; the one of the service or the one of a host.
    """
    raise NotImplementedError
