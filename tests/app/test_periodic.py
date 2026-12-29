"""Logic tests of the periodic job of the container cell."""

from __future__ import annotations

import logging
import threading
import time

import pytest
from sententia.app.periodic import PeriodicJob


@pytest.fixture
def tick():
    """A job that records the time of every run on a monotonic clock and can be told to fail."""

    class Tick:
        def __init__(self) -> None:
            self.times: list[float] = []
            self.fail_at: set[int] = set()
            self.lock = threading.Lock()

        def __call__(self) -> None:
            with self.lock:
                self.times.append(time.monotonic())
                number = len(self.times)
            if number in self.fail_at:
                raise RuntimeError(f"run {number} failed")

    return Tick()


class TestPeriodicJob:
    """Tests of the module under test."""

    def test_periodic_job_first_run_is_one_interval_after_the_start(self, tick) -> None:
        job = PeriodicJob(tick, 0.05)
        started = time.monotonic()

        job.start()
        time.sleep(0.13)
        job.stop()

        assert len(tick.times) == 2
        assert tick.times[0] - started >= 0.05
        assert tick.times[1] - tick.times[0] >= 0.05

    def test_periodic_job_failure_does_not_stop_the_next_run(self, tick, caplog) -> None:
        caplog.set_level(logging.ERROR)
        tick.fail_at = {1, 3}
        job = PeriodicJob(tick, 0.02)

        job.start()
        time.sleep(0.15)
        job.stop()

        assert len(tick.times) >= 3
        assert [record.message for record in caplog.records if record.levelname == "ERROR"] == [
            "periodic job failed"
        ] * 2

    def test_periodic_job_rejects_an_interval_that_is_not_positive(self, tick) -> None:
        for interval in (0, -1):
            with pytest.raises(ValueError, match="greater than zero"):
                PeriodicJob(tick, interval)

    def test_periodic_job_stop_ends_the_waiting(self, tick) -> None:
        job = PeriodicJob(tick, 0.02)
        job.start()
        time.sleep(0.07)
        job.stop()
        time.sleep(0.05)  # a run that was in course at the stop ends undisturbed
        count = len(tick.times)
        time.sleep(0.1)

        assert len(tick.times) == count
        assert not any(
            thread.name == "sententia-periodic-job" and thread.is_alive() for thread in threading.enumerate()
        )

    def test_periodic_job_start_twice_runs_one_thread(self, tick) -> None:
        job = PeriodicJob(tick, 0.02)
        job.start()

        job.start()
        time.sleep(0.07)
        job.stop()

        assert len([thread for thread in threading.enumerate() if thread.name == "sententia-periodic-job"]) == 1
