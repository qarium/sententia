from __future__ import annotations

import threading
from typing import Any

import httpx
import pytest
from sententia.llm.provider import LLMProviderError, Provider


class Clock:
    """A monotonic clock for a test: sleeping moves the clock and records the pause."""

    def __init__(self, monkeypatch) -> None:
        self.pauses: list[float] = []
        self.now = 0.0
        monkeypatch.setattr("sententia.llm.provider.provider.monotonic", lambda: self.now)
        monkeypatch.setattr("sententia.llm.provider.provider.sleep", self._sleep)

    def _sleep(self, seconds: float) -> None:
        self.pauses.append(seconds)
        self.now += seconds


class Scripted(Provider):
    """A provider whose single attempt answers from a list of outcomes — no HTTP involved."""

    def __init__(self, outcomes: list[Any], **kwargs: Any) -> None:
        super().__init__("http://api.example.com", "model", **kwargs)
        self.outcomes = list(outcomes)
        self.timeouts: list[float] = []

    def request(self, prompt: str, timeout: float) -> str:
        self.timeouts.append(timeout)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class Blocking(Provider):
    """A provider whose single attempt waits until the test releases it."""

    entered = 0
    full = threading.Event()
    release = threading.Event()

    def request(self, prompt: str, timeout: float) -> str:
        with places_lock:
            Blocking.entered += 1
            if Blocking.entered == 8:
                Blocking.full.set()
        Blocking.release.wait(5)
        return "late"


places_lock = threading.Lock()


def ok(text: str = "the answer") -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


def transport_error(error: type[httpx.HTTPError]) -> httpx.HTTPError:
    return error("failure", request=httpx.Request("POST", "http://api.example.com/v1/x"))


def repeatable(retry_after: float | None = None) -> LLMProviderError:
    return LLMProviderError("status 503", retryable=True, retry_after=retry_after)


@pytest.fixture(autouse=True)
def own_places(monkeypatch) -> None:
    monkeypatch.setattr(Provider, "_places", threading.BoundedSemaphore(8))


@pytest.fixture
def blocking_gate(monkeypatch) -> tuple[type[Blocking], threading.Event]:
    monkeypatch.setattr(Blocking, "entered", 0)
    monkeypatch.setattr(Blocking, "full", threading.Event())
    monkeypatch.setattr(Blocking, "release", threading.Event())
    return Blocking, Blocking.release


def warnings(caplog) -> list[tuple[int, str, float]]:
    return [(record.attempt, record.reason, record.pause) for record in caplog.records if record.levelname == "WARNING"]


class TestProviderContract:
    """Tests of the module under test."""

    def test_provider_importable_from_facade(self) -> None:
        import sententia.llm.provider as facade  # noqa: PLC0415

        assert set(facade.__all__) == {"LLMProviderError", "Provider", "retry_after_seconds"}

    def test_provider_keeps_its_parameters(self) -> None:
        provider = Provider("http://api.example.com/", "gpt-4", "tok", 12.5, 5, 200)

        assert provider.url == "http://api.example.com"
        assert provider.model == "gpt-4"
        assert provider.token == "tok"
        assert provider.timeout == 12.5
        assert provider.max_attempts == 5
        assert provider.max_tokens == 200
        assert isinstance(provider.client, httpx.Client)
        provider.close()

    def test_provider_defaults(self) -> None:
        provider = Provider("http://api.example.com", "gpt-4")

        assert provider.token is None
        assert provider.timeout == 30.0
        assert provider.max_attempts == 3
        assert provider.max_tokens is None
        provider.close()

    def test_provider_request_is_abstract(self) -> None:
        provider = Provider("http://api.example.com", "gpt-4")

        with pytest.raises(NotImplementedError):
            provider.request("prompt", 1.0)
        provider.close()


class TestProvider:
    """Tests of the module under test."""

    @pytest.mark.parametrize("kwargs", [{"timeout": 0}, {"timeout": -1}, {"max_attempts": 0}, {"max_tokens": 0}])
    def test_provider_rejects_values_that_break_the_rules(self, kwargs) -> None:
        with pytest.raises(ValueError, match="must be"):
            Provider("http://api.example.com", "gpt-4", **kwargs)

    def test_close_closes_the_client_and_can_be_repeated(self, scripted_http) -> None:
        scripted_http()
        provider = Provider("http://api.example.com", "gpt-4")
        client = provider.client

        provider.close()
        provider.close()

        assert client.is_closed

    def test_generate_without_place_fails_at_once(self, monkeypatch, blocking_gate) -> None:
        monkeypatch.setattr(Provider, "_places", threading.BoundedSemaphore(1))
        blocking, release = blocking_gate
        holder = blocking("http://a", "m")
        results: list[str] = []
        thread = threading.Thread(target=lambda: results.append(holder.generate("first")))
        thread.start()
        other = Scripted(["never requested"])

        with pytest.raises(LLMProviderError, match=r"^LLM unavailable$") as info:
            other.generate("second")
        release.set()
        thread.join(5)

        assert info.value.retryable is False
        assert other.outcomes == ["never requested"]
        assert results == ["late"]

    def test_generate_raises_a_failure_that_is_not_repeatable_as_it_is(self) -> None:
        failure = LLMProviderError("the answer of the API has an unexpected format")
        provider = Scripted([failure, "never reached"])

        with pytest.raises(LLMProviderError) as info:
            provider.generate("hello")

        assert info.value is failure
        assert provider.outcomes == ["never reached"]

    def test_generate_raises_a_late_failure_that_is_not_repeatable_as_it_is(self, no_sleep) -> None:
        failure = LLMProviderError("the answer of the API has an unexpected format")
        provider = Scripted([repeatable(), failure], max_attempts=3)

        with pytest.raises(LLMProviderError) as info:
            provider.generate("hello")

        assert info.value is failure
        assert provider.outcomes == []
        assert no_sleep == [0.5]

    def test_generate_gives_an_attempt_the_time_that_remains(self, monkeypatch) -> None:
        clock = Clock(monkeypatch)
        provider = Scripted([repeatable(retry_after=56.0), "the answer"], timeout=5)

        assert provider.generate("hello") == "the answer"

        assert clock.pauses == [56.0]
        assert provider.timeouts == [5.0, 4.0]

    def test_generate_with_one_attempt(self) -> None:
        provider = Scripted([repeatable(), "never reached"], max_attempts=1)

        with pytest.raises(LLMProviderError, match=r"^LLM unavailable$"):
            provider.generate("hello")

        assert provider.outcomes == ["never reached"]
        assert provider.timeouts == [30.0]

    def test_generate_retry_after_beyond_the_budget_ends_the_request(self, monkeypatch) -> None:
        clock = Clock(monkeypatch)
        provider = Scripted([repeatable(retry_after=120.0), "never reached"], timeout=30)

        with pytest.raises(LLMProviderError, match=r"^LLM unavailable$"):
            provider.generate("hello")

        assert clock.pauses == [60.0]
        assert provider.timeouts == [30.0]
        assert provider.outcomes == ["never reached"]

    def test_generate_budget_is_the_larger_of_sixty_seconds_and_the_timeout(self, monkeypatch) -> None:
        clock = Clock(monkeypatch)
        provider = Scripted([repeatable(retry_after=150.0), "never reached"], timeout=100)

        with pytest.raises(LLMProviderError, match=r"^LLM unavailable$"):
            provider.generate("hello")

        assert clock.pauses == [100.0]
        assert provider.timeouts == [100.0]

    def test_generate_eight_places_for_the_whole_process(self, blocking_gate) -> None:
        blocking, release = blocking_gate
        threads = [
            threading.Thread(target=blocking("http://a", "m").generate, args=(f"prompt {number}",))
            for number in range(8)
        ]
        for thread in threads:
            thread.start()
        try:
            assert blocking.full.wait(5)

            with pytest.raises(LLMProviderError, match=r"^LLM unavailable$"):
                Scripted(["never requested"]).generate("ninth")
        finally:
            release.set()
            for thread in threads:
                thread.join(5)

    def test_generate_place_is_given_back_after_a_failure(self) -> None:
        provider = Scripted([repeatable(), repeatable(), repeatable()], max_attempts=3)
        with pytest.raises(LLMProviderError):
            provider.generate("first")

        assert all(Provider._places.acquire(blocking=False) for _ in range(8))
        for _ in range(8):
            Provider._places.release()
