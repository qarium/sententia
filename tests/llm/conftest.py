from __future__ import annotations

from typing import Any

import httpx
import pytest


class Script:
    """Answers the requests of one test from a script and records every request made."""

    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture
def scripted_http(monkeypatch):
    """Gives the providers of a test an HTTP client with a scripted transport; returns the script."""
    original = httpx.Client

    def install(*answers: Any) -> Script:
        script = Script(*answers)
        transport = httpx.MockTransport(script)
        monkeypatch.setattr(
            "sententia.llm.provider.provider.httpx.Client", lambda **kwargs: original(transport=transport, **kwargs)
        )
        return script

    return install


@pytest.fixture
def no_sleep(monkeypatch) -> list[float]:
    """The pauses of the provider are recorded instead of slept."""
    pauses: list[float] = []
    monkeypatch.setattr("sententia.llm.provider.provider.sleep", pauses.append)
    return pauses
