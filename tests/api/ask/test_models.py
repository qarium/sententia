from __future__ import annotations

from sententia.api.ask import AskRequest, AskResponse


def test_ask_request_defaults() -> None:
    assert AskRequest().model_dump() == {"query": "", "top": None}


def test_ask_response_defaults() -> None:
    assert AskResponse().model_dump() == {"answer": "", "sources": []}
