from __future__ import annotations

import threading

import pytest
from sententia.storage import Storage


class Gate:
    """Blocks a build at a chosen read of a file and counts the reads made."""

    def __init__(self) -> None:
        self.reads = 0
        self.armed_at: int | None = None
        self.reached = threading.Event()
        self.release = threading.Event()
        self.lock = threading.Lock()
        self.active = 0
        self.max_active = 0

    def arm(self, read_number: int) -> None:
        """The read number `read_number` counted from now blocks until the gate is opened."""
        with self.lock:
            self.reads = 0
        self.armed_at = read_number
        self.reached.clear()
        self.release.clear()

    def before_read(self) -> None:
        with self.lock:
            self.reads += 1
            number = self.reads
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            if self.armed_at == number:
                self.reached.set()
                assert self.release.wait(5)
        finally:
            with self.lock:
                self.active -= 1


@pytest.fixture
def gated(tmp_path):
    """A storage whose file reads pass a gate; returns the storage and the gate."""

    def _make() -> tuple[Storage, Gate]:
        gate = Gate()

        class Gated(Storage):
            def read_bytes(self, file_path: str) -> bytes:
                gate.before_read()
                return super().read_bytes(file_path)

        return Gated(str(tmp_path)), gate

    return _make
