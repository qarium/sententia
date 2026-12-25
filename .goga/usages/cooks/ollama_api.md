# Ollama — Local LLM Server

The protocol is compatible with the OpenAI API. Authorization is not required.

## Invocation via a Shared Client

The provider holds one `httpx.Client` and reuses its connections. The timeout is given per request.

```python
headers = {
    "Content-Type": "application/json",
}
payload = {
    "model": model,
    "messages": [{"role": "user", "content": prompt}],
}

response = client.post(f"{url}/v1/chat/completions", json=payload, headers=headers, timeout=30.0)

if response.is_server_error or response.status_code == 429:
    ...  # the request is repeated
elif not response.is_success:
    ...  # an error of the provider

answer = response.json()["choices"][0]["message"]["content"]
```

## Parameters

- Endpoint: `POST {url}/v1/chat/completions` — `{url}` is the base URL without the version path,
  for example `http://localhost:11434`
- Headers: `Content-Type: application/json` only — no `Authorization` header
- Body: `model` (string — model identifier from `ollama list`), `messages` (array of `{role,
  content}` objects), optional `temperature`, optional `max_tokens` — sent only when a token limit
  is configured
- Response: `choices[0].message.content` — identical to the OpenAI response schema
- Authentication: not required — no token or API key needed
- Dependency: the Ollama service must be running. If it is unreachable, `httpx` raises a
  `ConnectError`

## Failures

- The status is inspected; `raise_for_status()` is not used, because a retry needs the response.
- A 429 or a 5xx status and a connection failure are repeated, up to the configured number of
  attempts; a timeout and other client errors are not.
- Timeouts and connection failures raise the exception classes of `httpx`; the provider reports
  every failure through its own error type.
