from __future__ import annotations

import logging
import threading
from collections.abc import Callable

logger = logging.getLogger(__name__)


class PeriodicJob:
    """A routine that runs in the background while the server runs.

    The runs never overlap: the next run begins only after the previous one has
    ended. A failure of the job is logged at ERROR and stops neither the background
    execution nor the next run.
    """

    def __init__(self, job: Callable[[], None], interval: float) -> None:
        """Initialize the periodic job.

        Args:
            job: The routine to run; its result is ignored.
            interval: Seconds between two runs; greater than zero.

        Raises:
            ValueError: The interval is not greater than zero.
        """
        if interval <= 0:
            raise ValueError("interval must be greater than zero")

        self._job = job
        self._interval = interval
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        """Begin running the job in the background."""
        if self._thread is not None:
            return

        self._thread = threading.Thread(target=self._run, name="sententia-periodic-job", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """End running the job. A run in course ends undisturbed."""
        self._stop.set()

    def _run(self) -> None:
        """Run the job one `interval` after the start and after every run until stopped."""
        while not self._stop.wait(self._interval):
            try:
                self._job()
            except Exception:
                logger.exception("periodic job failed")
