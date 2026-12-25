from __future__ import annotations

import logging
from typing import Any


class JsonFormatter(logging.Formatter):
    """JSON formatter of log records — the default form of the logs of the service."""

    def format(self, record: logging.LogRecord) -> str:
        """Render one log record as one JSON object.

        Args:
            record: One log record; the values passed as context become fields of the object.

        Returns:
            One line of JSON with the fixed fields time, level, logger and message, one field per
            contextual value, and the text of an exception with its traceback as a field of its own.
        """
        raise NotImplementedError


class TextFormatter(logging.Formatter):
    """Text formatter of log records — a readable form for development."""

    def format(self, record: logging.LogRecord) -> str:
        """Render one log record as one readable line.

        Args:
            record: One log record; the values passed as context are shown in the line.

        Returns:
            One line with time, level, logger, message, the contextual values and the text of an
            exception.
        """
        raise NotImplementedError


def log_request(  # noqa: PLR0913
    operation: str,
    params: dict[str, Any],
    started_at: float,
    *,
    results: int = 0,
    query: str | None = None,
    best_score: float | None = None,
    response: Any = None,
    error: str = "",
) -> None:
    """Write the records of one request at the boundary of a protocol — the same record for every protocol.

    Args:
        operation: Name of the operation as the client sees it.
        params: Parameters of the request by name; they never contain the query text.
        started_at: Value of the monotonic clock taken when the request started.
        results: Number of items returned to the client.
        query: Text of the question or the search; written at DEBUG only.
        best_score: Score of the best search result; written at DEBUG only.
        response: What is returned to the client; written at DEBUG only.
        error: Name of an expected failure of the request; empty when the request succeeded.
    """
    raise NotImplementedError
