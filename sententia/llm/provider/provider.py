from __future__ import annotations

import logging
import threading
from time import monotonic, sleep

import httpx

from .errors import LLMProviderError

logger = logging.getLogger(__name__)


class Provider:
    """Base LLM provider — the contract of every provider and the behaviour they share.

    One provider owns one connection pool that serves every request. The class
    holds eight places for LLM requests of the whole process; a request takes
    one without waiting, starts a time budget and repeats a repeatable failure
    until the attempts or the time are used up.
    """

    _places = threading.BoundedSemaphore(8)

    def __init__(  # noqa: PLR0913, PLR0917
        self,
        url: str,
        model: str,
        token: str | None = None,
        timeout: float = 30.0,
        max_attempts: int = 3,
        max_tokens: int | None = None,
    ) -> None:
        """Keep the parameters of the provider and open one connection pool.

        Args:
            url: Base URL of the API of the provider, without the version of the path.
            model: Identifier of the model.
            token: Key of the API. None — no authentication.
            timeout: Seconds the service waits for one answer of the API; greater than 0.
            max_attempts: Maximum number of attempts of one request; 1 or greater.
            max_tokens: Maximum number of tokens of the answer. None — the default of the provider.

        Raises:
            ValueError: A parameter breaks a rule of the contract.
        """
        if timeout <= 0:
            raise ValueError("timeout must be greater than 0")

        if max_attempts < 1:
            raise ValueError("max_attempts must be 1 or greater")

        if max_tokens is not None and max_tokens < 1:
            raise ValueError("max_tokens must be 1 or greater when it is set")

        self._url = url.rstrip("/")
        self._model = model
        self._token = token
        self._timeout = timeout
        self._max_attempts = max_attempts
        self._max_tokens = max_tokens
        self._client = httpx.Client(base_url=url)

    @property
    def url(self) -> str:
        """Base URL of the API. It mirrors the constructor parameter."""
        return self._url

    @property
    def model(self) -> str:
        """Identifier of the model. It mirrors the constructor parameter."""
        return self._model

    @property
    def token(self) -> str | None:
        """Key of the API. It mirrors the constructor parameter. A secret — it never appears in a log record."""
        return self._token

    @property
    def timeout(self) -> float:
        """Seconds the service waits for one answer. It mirrors the constructor parameter."""
        return self._timeout

    @property
    def max_attempts(self) -> int:
        """Maximum number of attempts of one request. It mirrors the constructor parameter."""
        return self._max_attempts

    @property
    def max_tokens(self) -> int | None:
        """Maximum number of tokens of the answer. It mirrors the constructor parameter."""
        return self._max_tokens

    @property
    def client(self) -> httpx.Client:
        """Connection pool of the provider, shared by every request and read-only."""
        return self._client

    def generate(self, prompt: str) -> str:
        """Produce the answer of the LLM to one prompt.

        Takes one of the eight places of the process without waiting, starts
        the time budget of the request and repeats a repeatable failure up to
        `max_attempts` after a growing pause, inside the budget.

        Args:
            prompt: Complete text of the request to the model.

        Returns:
            Text the model generated.

        Raises:
            LLMProviderError: No place was free, the attempts or the time are
                used up, or one attempt failed in a way the provider reports.
        """
        if not Provider._places.acquire(blocking=False):
            raise LLMProviderError("LLM unavailable")

        try:
            deadline = monotonic() + max(60.0, self._timeout)
            attempt = 1
            failure: LLMProviderError | None = None

            while True:
                remaining = deadline - monotonic()

                if remaining <= 0:
                    raise LLMProviderError("LLM unavailable") from failure

                try:
                    return self.request(prompt, min(self._timeout, remaining))
                except LLMProviderError as error:
                    failure = error

                    if not error.retryable:
                        raise

                    if attempt >= self._max_attempts:
                        raise LLMProviderError("LLM unavailable") from error

                    pause = error.retry_after

                    if pause is None:
                        pause = min(0.5 * 2 ** (attempt - 1), 30.0)

                    logger.warning(
                        "llm request will be repeated",
                        extra={
                            "provider": type(self).__name__,
                            "attempt": attempt,
                            "reason": error.message,
                            "pause": pause,
                        },
                    )

                    remaining = deadline - monotonic()

                    if remaining <= 0:
                        raise LLMProviderError("LLM unavailable") from error

                    sleep(min(max(pause, 0.0), remaining))
                    attempt += 1
        finally:
            Provider._places.release()

    def request(self, prompt: str, timeout: float) -> str:
        """One attempt against the API of the provider. Abstract — a specialization implements it.

        Args:
            prompt: Complete text of the request to the model.
            timeout: Seconds this attempt may take in all.

        Returns:
            Text the model generated.

        Raises:
            NotImplementedError: The base class does not talk to an API.
        """
        raise NotImplementedError

    def close(self) -> None:
        """Close the connection pool of the provider. The call can be repeated without harm."""
        self._client.close()
