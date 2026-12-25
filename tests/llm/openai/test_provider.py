from __future__ import annotations

import json
import logging

import httpx
import pytest
from sententia.llm import OpenaiProvider
from sententia.llm.provider import LLMProviderError, Provider

URL = "http://api.example.com/v1/chat/completions"


def ok(text: str = "the answer") -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


def transport_error(error: type[httpx.HTTPError]) -> httpx.HTTPError:
    return error("failure", request=httpx.Request("POST", URL))


def provider(**kwargs) -> OpenaiProvider:
    return OpenaiProvider("http://api.example.com", "gpt-4", "tok", **kwargs)


class TestOpenaiProviderContract:
    """Tests of the module under test."""

    def test_openai_provider_importable_from_facade(self) -> None:
        import sententia.llm as facade  # noqa: PLC0415

        assert set(facade.__all__) == {"AnthropicProvider", "OpenaiProvider"}

    def test_openai_provider_specializes_provider(self) -> None:
        assert issubclass(OpenaiProvider, Provider)
        assert "request" in OpenaiProvider.__dict__
        assert "generate" not in OpenaiProvider.__dict__


class TestOpenaiProvider:
    """Tests of the module under test."""

    def test_request_sends_body_headers_and_limit(self, scripted_http) -> None:
        script = scripted_http(ok())
        instance = provider(max_tokens=50)

        assert instance.request("hello", 10.0) == "the answer"

        (request,) = script.requests
        assert request.method == "POST"
        assert str(request.url) == URL
        assert request.headers["authorization"] == "Bearer tok"
        assert request.headers["content-type"] == "application/json"
        assert json.loads(request.content) == {
            "model": "gpt-4",
            "messages": [{"role": "user", "content": "hello"}],
            "max_tokens": 50,
        }
        assert request.extensions["timeout"]["read"] == 10.0
        instance.close()

    def test_request_without_token_sends_no_authorization(self, scripted_http) -> None:
        script = scripted_http(ok())
        instance = OpenaiProvider("http://localhost:11434", "llama3")

        instance.request("hello", 5.0)

        (request,) = script.requests
        assert "authorization" not in request.headers
        assert "max_tokens" not in json.loads(request.content)
        instance.close()

    def test_request_does_not_send_the_limit_when_it_is_not_set(self, scripted_http) -> None:
        script = scripted_http(ok())
        instance = provider()

        instance.request("hello", 5.0)

        assert set(json.loads(script.requests[0].content)) == {"model", "messages"}
        instance.close()

    def test_request_logs_details_without_the_key(self, scripted_http, caplog) -> None:
        caplog.set_level(logging.DEBUG)
        scripted_http(ok())
        instance = OpenaiProvider("http://api.example.com", "gpt-4", "tok-secret", max_tokens=20)

        instance.request("hello", 7.0)

        records = [record for record in caplog.records if record.name.startswith("sententia.llm")]
        assert [record.message for record in records] == ["llm request", "llm response"]
        assert records[0].body == {
            "model": "gpt-4",
            "messages": [{"role": "user", "content": "hello"}],
            "max_tokens": 20,
        }
        assert records[0].timeout == 7.0
        assert records[1].status == 200
        assert "tok-secret" not in " ".join(repr(record.__dict__) for record in caplog.records)
        instance.close()

    def test_generate_repeats_through_the_specialized_request(self, scripted_http, no_sleep) -> None:
        script = scripted_http(httpx.Response(503), ok("second attempt"))
        instance = OpenaiProvider("http://api.example.com", "gpt-4", None)

        assert instance.generate("hello") == "second attempt"

        assert len(script.requests) == 2
        assert no_sleep == [0.5]
        instance.close()

    @pytest.mark.parametrize("status", [429, 500, 502, 503])
    def test_request_reports_status_to_repeat(self, scripted_http, status) -> None:
        scripted_http(httpx.Response(status, headers={"Retry-After": "3"}, text="try later"))
        instance = provider()

        with pytest.raises(LLMProviderError) as info:
            instance.request("hello", 5.0)

        assert (info.value.message, info.value.retryable, info.value.retry_after) == (
            f"the API answered with status {status}",
            True,
            3.0,
        )
        instance.close()

    @pytest.mark.parametrize("status", [400, 401, 403, 404])
    def test_request_reports_client_error_without_repetition(self, scripted_http, status) -> None:
        scripted_http(httpx.Response(status, text="bad key"))
        instance = provider()

        with pytest.raises(LLMProviderError) as info:
            instance.request("hello", 5.0)

        assert (info.value.message, info.value.retryable, info.value.retry_after) == (
            f"the API answered with status {status}: bad key",
            False,
            None,
        )
        instance.close()

    @pytest.mark.parametrize(
        "error", [httpx.ConnectError, httpx.ReadError, httpx.WriteError, httpx.RemoteProtocolError]
    )
    def test_request_reports_connection_failure_to_repeat(self, scripted_http, error) -> None:
        failure = transport_error(error)
        scripted_http(failure)
        instance = provider()

        with pytest.raises(LLMProviderError) as info:
            instance.request("hello", 5.0)

        assert (info.value.message, info.value.retryable, info.value.__cause__) == (
            "the API cannot be reached",
            True,
            failure,
        )
        instance.close()

    @pytest.mark.parametrize("error", [httpx.ConnectTimeout, httpx.ReadTimeout, httpx.WriteTimeout, httpx.PoolTimeout])
    def test_request_reports_timeout_without_repetition(self, scripted_http, error) -> None:
        failure = transport_error(error)
        scripted_http(failure)
        instance = provider()

        with pytest.raises(LLMProviderError) as info:
            instance.request("hello", 5.0)

        assert (info.value.message, info.value.retryable, info.value.__cause__) == (
            "the API did not answer in time",
            False,
            failure,
        )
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
        [{}, {"choices": []}, {"choices": [{"message": {}}]}, {"choices": [{"message": {"content": 42}}]}],
    )
    def test_request_reports_malformed_answer(self, scripted_http, body) -> None:
        scripted_http(httpx.Response(200, json=body))
        instance = provider()

        with pytest.raises(LLMProviderError, match="unexpected format") as info:
            instance.request("hello", 5.0)

        assert info.value.retryable is False
        instance.close()

    def test_request_reports_body_that_is_not_json(self, scripted_http) -> None:
        scripted_http(httpx.Response(200, text="<html>gateway</html>"))
        instance = provider()

        with pytest.raises(LLMProviderError, match="unexpected format"):
            instance.request("hello", 5.0)

        instance.close()

    def test_request_joins_the_url_with_the_base(self, scripted_http) -> None:
        script = scripted_http(ok())
        instance = OpenaiProvider("http://api.example.com/", "gpt-4", "tok")

        instance.request("hello", 5.0)

        assert str(script.requests[0].url) == URL
        instance.close()
