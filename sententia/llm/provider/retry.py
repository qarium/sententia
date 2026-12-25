from __future__ import annotations

import email.utils
from datetime import UTC, datetime
from typing import Any


def retry_after_seconds(response: Any) -> float | None:
    """Seconds the API asks to wait before the next attempt.

    A number is taken as seconds; an HTTP-date is taken as the seconds until
    that date. Without the header, or with a value of neither form, None is
    reported.

    Args:
        response: The answer of the API to one attempt.

    Returns:
        A number of seconds; None when the API asks for no wait.
    """
    value = response.headers.get("Retry-After")
    if value is None:
        return None

    value = value.strip()
    if value.isdigit():
        return float(value)

    try:
        moment = email.utils.parsedate_to_datetime(value)
    except ValueError:
        return None

    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)

    return max(0.0, (moment - datetime.now(UTC)).total_seconds())
