# Implementing a Provider

How the base `Provider` becomes the provider of one LLM API. For the code of a concrete provider — a cell that
specializes `Provider`.

The base owns everything the providers share: the connection pool, the places for parallel requests, the time budget,
the attempts and the pauses. A concrete provider contributes one thing — `request`, a single attempt against its API.

## What the Base Does

`generate` is written once, in the base. For every call it:

1. Takes one of eight places. A call that gets none fails at once with `LLMProviderError("LLM unavailable")`.
2. Starts a time budget on a monotonic clock — the larger of sixty seconds and `timeout`.
3. Calls `request` at most `max_attempts` times, and only while time remains.
4. After a repeatable failure writes one warning and waits — half a second, then a second, and so on up to thirty
   seconds, or the wait the API asks for inside the time that remains.
5. Gives the place back, whatever the outcome.

A timeout is not repeated. A status 429, a status 5xx and a failed connection are.

## What to Implement

Override `request`. Send the request through the connection pool of the base — `self.client` — with the `timeout` you
received:

```python
from httpx import NetworkError, RemoteProtocolError, TimeoutException

from sententia.llm.provider import LLMProviderError, Provider


class MyProvider(Provider):
    def request(self, prompt: str, timeout: float) -> str:
        try:
            response = self.client.post("/v1/chat/completions", json=self.payload(prompt), timeout=timeout)
        except TimeoutException as error:  # a timeout is not repeated
            raise LLMProviderError("the API did not answer in time") from error
        except (NetworkError, RemoteProtocolError) as error:  # a connection failure is repeated
            raise LLMProviderError("the API cannot be reached", retryable=True) from error

        if response.status_code == 429 or response.is_server_error:  # repeated
            raise LLMProviderError(
                f"status {response.status_code}", retryable=True, retry_after=retry_after_seconds(response)
            )
        if not response.is_success:  # any other status ends the request
            raise LLMProviderError(f"status {response.status_code}")

        return response.json()["choices"][0]["message"]["content"]
```

`retry_after_seconds` of the base cell reads the `Retry-After` header of the response — a number of seconds or an HTTP-date — and
gives `None` when the header is absent.

## Rules

- Do not repeat inside `request`: one call is one attempt; the base decides whether to try again.
- Use the `timeout` you receive, never the configured one — an attempt never outlives the budget of its request.
- Send `max_tokens` only when it is set.
- Never log the token. Request and response details are logged at DEBUG, without the headers that carry the key.
- Call `close()` when a provider is no longer needed — it closes the pool shared by every request of the provider.

## Calling a Provider

A caller sees one operation:

```python
answer = provider.generate("Your prompt")
```

It returns the text of the model or raises `LLMProviderError` — with the message `LLM unavailable` when the API stayed
unreachable or the request got no place.
