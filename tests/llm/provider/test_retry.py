from __future__ import annotations

import email.utils
import time

import httpx
import pytest
from sententia.llm.provider import retry_after_seconds


def response(value: str | None) -> httpx.Response:
    """An answer of the API with the given `Retry-After` value, or without the header."""
    headers = {} if value is None else {"Retry-After": value}
    return httpx.Response(200, headers=headers)


def test_retry_after_seconds_reads_a_number() -> None:
    assert retry_after_seconds(response("7")) == 7.0


def test_retry_after_seconds_reads_an_http_date() -> None:
    moment = email.utils.formatdate(time.time() + 30, usegmt=True)

    assert 28 <= retry_after_seconds(response(moment)) <= 30


@pytest.mark.parametrize("value", [None, "soon", "1.5", "-1", ""])
def test_retry_after_seconds_without_a_usable_header_is_none(value) -> None:
    assert retry_after_seconds(response(value)) is None


def test_retry_after_seconds_date_in_the_past_is_zero() -> None:
    moment = email.utils.formatdate(time.time() - 30, usegmt=True)

    assert retry_after_seconds(response(moment)) == 0.0
