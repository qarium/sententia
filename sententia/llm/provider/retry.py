from __future__ import annotations

from typing import Any


def retry_after_seconds(response: Any) -> float | None:
    """Seconds the API asks to wait before the next attempt.

    Args:
        response: The answer of the API to one attempt.

    Returns:
        A number of seconds; None when the API asks for no wait.
    """
    raise NotImplementedError
