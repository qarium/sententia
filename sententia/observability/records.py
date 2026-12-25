from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from time import monotonic
from typing import Any

from pydantic import BaseModel

logger = logging.getLogger(__name__)

STANDARD_ATTRIBUTES = frozenset(logging.makeLogRecord({}).__dict__) | {"message", "asctime"}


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
        payload = {
            "time": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        payload.update({key: value for key, value in record.__dict__.items() if key not in STANDARD_ATTRIBUTES})

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False, default=str)


class TextFormatter(logging.Formatter):
    """Text formatter of log records — a readable form for development, with the same information as the JSON one."""

    def format(self, record: logging.LogRecord) -> str:
        """Render one log record as one readable line.

        Args:
            record: One log record; the values passed as context are shown in the line.

        Returns:
            One line with time, level, logger, message, the contextual values and the text of an
            exception.
        """
        time = datetime.fromtimestamp(record.created, tz=UTC).isoformat()
        line = f"{time} {record.levelname} {record.name}: {record.getMessage()}"
        for key, value in record.__dict__.items():
            if key not in STANDARD_ATTRIBUTES:
                line += f" {key}={value!r}"

        if record.exc_info:
            line += "\n" + self.formatException(record.exc_info)

        return line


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
    duration_ms = round((monotonic() - started_at) * 1000)
    context: dict[str, Any] = {"operation": operation, **params, "results": results, "duration_ms": duration_ms}
    if error:
        context["error"] = error

    logger.info("request failed" if error else "request completed", extra=context)

    if query is None and best_score is None and response is None:
        return

    details: dict[str, Any] = {"operation": operation}
    if query is not None:
        details["query"] = query

    if best_score is not None:
        details["best_score"] = best_score

    if response is not None:
        details["response"] = _convert_response(response)

    logger.debug("request details", extra=details)


def _convert_response(response: Any) -> Any:
    """Convert a response into a form the JSON formatter renders in full.

    Args:
        response: What is returned to the client; a pydantic model, a list of models or any value.

    Returns:
        A pydantic model as its JSON dump, a list or tuple item by item, anything else unchanged.
    """
    if isinstance(response, BaseModel):
        return response.model_dump(mode="json")

    if isinstance(response, (list, tuple)):
        return [_convert_response(item) for item in response]

    return response
