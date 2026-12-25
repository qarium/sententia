from __future__ import annotations

from collections.abc import Callable


class PeriodicJob:
    """A routine that runs in the background while the server runs."""

    def __init__(self, job: Callable[[], None], interval: float) -> None:
        """Initialize the periodic job.

        Args:
            job: The routine to run; its result is ignored.
            interval: Seconds between two runs; greater than zero.
        """
        raise NotImplementedError

    def start(self) -> None:
        """Begin running the job in the background."""
        raise NotImplementedError

    def stop(self) -> None:
        """End running the job. A run in course ends undisturbed."""
        raise NotImplementedError
