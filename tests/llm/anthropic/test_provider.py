from __future__ import annotations

import json
import logging

import httpx
import pytest
from sententia.llm import AnthropicProvider
from sententia.llm.provider import LLMProviderError, Provider

URL = "http://api.example.com/v1/messages"


def ok(text: str = "the answer") -> httpx.Response:
    return httpx.Response(200, json={"content": [{"type": "text", "text": text}]})


def transport_error(error: type[httpx.HTTPError]) -> httpx.HTTPError:
    return error("failure", request=httpx.Request("POST", URL))


def provider(**kwargs) -> AnthropicProvider:
    return AnthropicProvider("http://api.example.com", "claude-3", "key", **kwargs)


class TestAnthropicProviderContract:
    """Tests of the module under test."""

    def test_anthropic_provider_specializes_provider(self) -> None:
        assert issubclass(AnthropicProvider, Provider)
        assert "request" in AnthropicProvider.__dict__
        assert "generate" not in AnthropicProvider.__dict__


class TestAnthropicProvider:
    """Tests of the module under test."""

    def test_request_sends_headers_body_and_default_limit(self, scripted_http) -> None:
        script = scripted_http(ok())
        instance = AnthropicProvider("http://api.example.com", "claude-3", "sk-ant-secret")

        assert instance.request("hello", 10.0) == "the answer"

        (request,) = script.requests
        assert str(request.url) == URL
        assert request.headers["x-api-key"] == "sk-ant-secret"
        assert request.headers["anthropic-version"] == "2023-06-01"
        assert request.headers["content-type"] == "application/json"
        assert json.loads(request.content) == {
            "model": "claude-3",
            "messages": [{"role": "user", "content": "hello"}],
            "max_tokens": 4096,
        }
        assert request.extensions["timeout"]["read"] == 10.0
        instance.close()

    def test_request_sends_the_limit_of_the_provider(self, scripted_http) -> None:
        script = scripted_http(ok())
        instance = provider(max_tokens=100)

        instance.request("hello", 5.0)

        assert json.loads(script.requests[0].content)["max_tokens"] == 100
        instance.close()

    def test_request_logs_details_without_the_key(self, scripted_http, caplog) -> None:
        caplog.set_level(logging.DEBUG)
        scripted_http(ok())
        instance = AnthropicProvider("http://api.example.com", "claude-3", "sk-ant-secret")

        instance.request("hello", 7.0)

        records = [record for record in caplog.records if record.name.startswith("sententia.llm")]
        assert [(record.message, record.provider) for record in records] == [
            ("llm request", "anthropic"),
            ("llm response", "anthropic"),
        ]
        assert "sk-ant-secret" not in " ".join(repr(record.__dict__) for record in caplog.records)
        instance.close()

    def test_generate_repeats_through_the_specialized_request(self, scripted_http, no_sleep) -> None:
        script = scripted_http(httpx.Response(500), ok("second attempt"))
        instance = provider()

        assert instance.generate("hello") == "second attempt"

        assert len(script.requests) == 2
        assert no_sleep == [0.5]
        instance.close()

    def test_request_without_a_token_fails(self) -> None:
        instance = AnthropicProvider("http://api.example.com", "claude-3", None)

        with pytest.raises(LLMProviderError, match="requires an API key") as info:
            instance.request("hello", 5.0)

        assert info.value.retryable is False
        instance.close()

    @pytest.mark.parametrize("status", [429, 500, 503])
    def test_request_reports_status_to_repeat(self, scripted_http, status) -> None:
        scripted_http(httpx.Response(status, headers={"Retry-After": "3"}))
        instance = provider()

        with pytest.raises(LLMProviderError) as info:
            instance.request("hello", 5.0)

        assert (info.value.message, info.value.retryable, info.value.retry_after) == (
            f"the API answered with status {status}",
            True,
            3.0,
        )
        instance.close()

    @pytest.mark.parametrize("status", [400, 401, 404])
    def test_request_reports_client_error_without_repetition(self, scripted_http, status) -> None:
        scripted_http(httpx.Response(status, text="invalid request"))
        instance = provider()

        with pytest.raises(LLMProviderError) as info:
            instance.request("hello", 5.0)

        assert (info.value.message, info.value.retryable) == (
            f"the API answered with status {status}: invalid request",
            False,
        )
        instance.close()

    @pytest.mark.parametrize("error", [httpx.ConnectError, httpx.ReadError, httpx.RemoteProtocolError])
    def test_request_reports_connection_failure_to_repeat(self, scripted_http, error) -> None:
        scripted_http(transport_error(error))
        instance = provider()

        with pytest.raises(LLMProviderError) as info:
            instance.request("hello", 5.0)

        assert (info.value.message, info.value.retryable) == ("the API cannot be reached", True)
        instance.close()

    @pytest.mark.parametrize("error", [httpx.ConnectTimeout, httpx.ReadTimeout])
    def test_request_reports_timeout_without_repetition(self, scripted_http, error) -> None:
        scripted_http(transport_error(error))
        instance = provider()

        with pytest.raises(LLMProviderError) as info:
            instance.request("hello", 5.0)

        assert (info.value.message, info.value.retryable) == ("the API did not answer in time", False)
        instance.close()

    @pytest.mark.parametrize("error", [httpx.ProxyError, httpx.UnsupportedProtocol, httpx.LocalProtocolError])
    def test_request_reports_other_transport_failure_without_repetition(self, scripted_http, error) -> None:
        scripted_http(transport_error(error))
        instance = provider()

        with pytest.raises(LLMProviderError, match="the request failed") as info:
            instance.request("hello", 5.0)

        assert info.value.retryable is False
        instance.close()

    @pytest.mark.parametrize(
        "body",
        [
            {},
            {"content": []},
            {"content": [{"type": "text"}]},
            {"content": [42]},
            {"content": [{"type": "text", "text": 42}]},
        ],
    )
    def test_request_reports_malformed_answer(self, scripted_http, body) -> None:
        scripted_http(httpx.Response(200, json=body))
        instance = provider()

        with pytest.raises(LLMProviderError, match="unexpected format"):
            instance.request("hello", 5.0)

        instance.close()

    def test_request_reports_body_that_is_not_json(self, scripted_http) -> None:
        scripted_http(httpx.Response(200, text="<html>gateway</html>"))
        instance = provider()

        with pytest.raises(LLMProviderError, match="unexpected format"):
            instance.request("hello", 5.0)

        instance.close()
