# Anthropic API — Text Generation via Claude Models

## Invoking the API via a Shared Client

The provider holds one `httpx.Client` and reuses its connections. The timeout is given per request.

```python
headers = {
    "x-api-key": token,
    "anthropic-version": "2023-06-01",
    "Content-Type": "application/json",
}
payload = {
    "model": model,
    "messages": [{"role": "user", "content": prompt}],
    "max_tokens": 4096,
}

response = client.post(f"{url}/v1/messages", json=payload, headers=headers, timeout=30.0)

if response.is_server_error or response.status_code == 429:
    ...  # the request is repeated
elif not response.is_success:
    ...  # an error of the provider

answer = response.json()["content"][0]["text"]
```

## Parameters

- **Endpoint:** `POST {url}/v1/messages` — the Messages API endpoint; `{url}` is the base URL
  without the version path
- **Headers:** `x-api-key: {token}`, `anthropic-version: 2023-06-01`, `Content-Type: application/json`
- **Body:** `model`, `messages`, `max_tokens` — required by the API, 4096 by default and
  configurable — and `system`, passed as a top-level field
- **Response:** `content[0].text` — `content` is an array of content blocks
- `token` is required for authentication: a missing token is reported when the configuration is
  created, not at the first request

## Failures

- The status is inspected; `raise_for_status()` is not used, because a retry needs the response.
- A 429 or a 5xx status and a connection failure are repeated, up to the configured number of
  attempts; a timeout and other client errors are not.
- Timeouts and connection failures raise the exception classes of `httpx`; the provider reports
  every failure through its own error type.
- The token is never logged.
