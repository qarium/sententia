# HTTPX — HTTP Client of the LLM Providers

## Purpose

`httpx` is the HTTP client the LLM providers use to call the API of OpenAI, Ollama and Anthropic.
This practice covers the patterns the providers need: one reused client, a timeout per request,
telling a timeout from a connection failure, and reading `Retry-After`.

**Package:** `httpx>=0.24` (checked against 0.29.0)

The `mcp` package brings a second HTTP client, `httpx2`. It is a separate package with its own
module name; the providers do not use it.

## One Client per Provider

A `Client` keeps connections open and reuses them between requests. It can be shared between
threads, so one client serves all requests of a provider.

```python
import httpx

with httpx.Client(base_url="https://api.openai.com") as client:
    response = client.post(
        "/v1/chat/completions",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
        timeout=30.0,
    )
```

Rules:

- Create the client once, when the provider is created. Do not open a connection per request.
- `base_url` is joined with a relative URL; an absolute URL in the request is used as it is.
- The default timeout of a `Client` is **5 seconds**. Set the timeout explicitly.

## Timeout

The timeout is given per request — as a number of seconds or as a `Timeout`:

```python
response = client.post(url, json=payload, timeout=30.0)

response = client.post(url, json=payload, timeout=httpx.Timeout(30.0, connect=5.0))
```

A number applies to the connect, read, write and pool waits alike. When less time remains for the
request than the configured timeout, pass the time that remains: an attempt then never outlives the
request.

## Status Without raise_for_status()

A retry needs the response, not an exception. Inspect the status instead of calling
`raise_for_status()`:

| Property                   | True for |
|----------------------------|----------|
| `response.is_success`      | 2xx      |
| `response.is_client_error` | 4xx      |
| `response.is_server_error` | 5xx      |

`response.status_code` gives the code itself. `429` is a client error and is still a reason to
repeat the request.

## Timeouts and Connection Failures

A timeout and a connection failure both raise an `httpx.HTTPError`. The classes below it tell them
apart:

| Class                                                          | Meaning                                                                                                  | Repeated |
|----------------------------------------------------------------|----------------------------------------------------------------------------------------------------------|----------|
| `ConnectTimeout`, `ReadTimeout`, `WriteTimeout`, `PoolTimeout` | The server did not answer in time — all `TimeoutException`                                               | No       |
| `ConnectError`                                                 | The connection could not be established: refused, unknown host                                           | Yes      |
| `ReadError`, `WriteError`, `CloseError`                        | The connection dropped or was reset — with `ConnectError` all `NetworkError`                             | Yes      |
| `RemoteProtocolError`                                          | The server broke the protocol: malformed HTTP, or the connection closed before the response was complete | Yes      |
| `ProxyError`, `UnsupportedProtocol`, `LocalProtocolError`      | A problem of the client itself: a proxy connection, an unsupported scheme, a malformed request           | No       |

All of them are `TransportError` subclasses, so a clause that catches `TransportError` repeats all
of them. The classes that are repeated are caught by name. `httpx.HTTPStatusError` is raised only
by `raise_for_status()` and plays no part in retries.

```python
try:
    response = client.post(url, json=payload, timeout=remaining_seconds)
except httpx.TimeoutException:
    ...  # a timeout is not repeated
except (httpx.NetworkError, httpx.RemoteProtocolError):
    ...  # a connection failure is repeated
except httpx.TransportError:
    ...  # any other failure of the transport is not repeated
```

The order of the `except` clauses matters: a timeout and a network error are transport errors too.

## Retry-After

`httpx` has no built-in handling of the `Retry-After` header. Read it from the response:

```python
retry_after = response.headers.get("Retry-After")
```

The value is either a number of seconds or an HTTP-date. The standard library parses the date form
with `email.utils.parsedate_to_datetime`. Honour the value only within the time that remains for
the request.

## Logging

- The token is never logged, at any level.
- Every repeated attempt is logged at WARNING with the status or the failure class and the number
  of the attempt.
- Request and response details are logged at DEBUG — without the `Authorization` and `x-api-key`
  headers.
