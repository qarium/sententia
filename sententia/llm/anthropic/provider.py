from __future__ import annotations

import logging

import httpx

from ..provider import Provider
from ..provider.errors import LLMProviderError
from ..provider.retry import retry_after_seconds

logger = logging.getLogger(__name__)

TOO_MANY_REQUESTS = 429
DEFAULT_MAX_TOKENS = 4096
API_VERSION = "2023-06-01"


class AnthropicProvider(Provider):
    """LLM provider for Anthropic Claude — one attempt against the Messages API.

    The places, the time budget and the attempts belong to the base class;
    this provider adds a single attempt: one `POST /v1/messages` through the
    shared client of the base, with the key of the API in the headers and a
    token limit always present.
    """

    def request(self, prompt: str, timeout: float) -> str:
        """One attempt against the Messages API.

        Args:
            prompt: Complete text of the request to the model.
            timeout: Seconds this attempt may take in all.

        Returns:
            Text the model generated.

        Raises:
            LLMProviderError: The attempt failed — no key of the API, a
                timeout, a connection failure, a status of the API or an
                answer of an unexpected format; only a connection failure,
                the status 429 and a status of the 5xx family are marked
                repeatable, and the status carries the wait the API asked
                for.
        """
        if self.token is None:
            raise LLMProviderError("Anthropic provider requires an API key")

        headers: dict[str, str] = {
            "Content-Type": "application/json",
            "x-api-key": self.token,
            "anthropic-version": API_VERSION,
        }

        body: dict[str, object] = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": self.max_tokens or DEFAULT_MAX_TOKENS,
        }

        logger.debug(
            "llm request", extra={"provider": "anthropic", "url": "/v1/messages", "body": body, "timeout": timeout}
        )

        try:
            response = self.client.post("/v1/messages", json=body, headers=headers, timeout=timeout)
        except httpx.TimeoutException as error:
            raise LLMProviderError("the API did not answer in time") from error
        except (httpx.NetworkError, httpx.RemoteProtocolError) as error:
            raise LLMProviderError("the API cannot be reached", retryable=True) from error
        except httpx.HTTPError as error:
            raise LLMProviderError(f"the request failed: {error}") from error

        logger.debug(
            "llm response", extra={"provider": "anthropic", "status": response.status_code, "body": response.text}
        )

        if response.status_code == TOO_MANY_REQUESTS or response.is_server_error:
            raise LLMProviderError(
                f"the API answered with status {response.status_code}",
                retryable=True,
                retry_after=retry_after_seconds(response),
            )

        if not response.is_success:
            raise LLMProviderError(f"the API answered with status {response.status_code}: {response.text}")

        try:
            answer = response.json()["content"][0]["text"]
        except (ValueError, KeyError, IndexError, TypeError) as error:
            raise LLMProviderError("the answer of the API has an unexpected format") from error

        if not isinstance(answer, str):
            raise LLMProviderError("the answer of the API has an unexpected format")

        return answer
