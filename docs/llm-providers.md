# LLM Providers

All providers implement a unified interface: `generate(prompt: str) -> str`.

## Base Interface

```python
class Provider:
    def __init__(
        self,
        url: str,
        model: str,
        token: str | None = None,
        timeout: float = 30.0,
        max_attempts: int = 3,
        max_tokens: int | None = None,
    ): ...

    url -> str            # Base API endpoint URL, without trailing slashes
    model -> str          # Model identifier
    token -> str | None   # API key (optional, never logged)
    timeout -> float      # Seconds one answer of the API may take
    max_attempts -> int   # Maximum number of attempts of one request
    max_tokens -> int | None  # Limit of the answer, sent only when it is set
    client -> httpx.Client    # Connection pool shared by every request

    def generate(self, prompt: str) -> str: ...
    def close(self) -> None: ...
```

## What a Call Does

- **Shared client** — one `httpx.Client` per provider, opened in the constructor and reused by
  every request; connections are not opened per request. `close()` closes the pool and can be
  repeated without harm.
- **Places** — at most eight LLM requests of the whole process run at the same time, all providers
  together. A call that finds no free place fails at once with `LLMProviderError("LLM unavailable")`.
- **Time budget** — a request gets `max(60, timeout)` seconds on a monotonic clock; every attempt
  receives `min(timeout, time that remains)`, so an attempt never outlives the budget.
- **Attempts** — a call makes at most `max_attempts` attempts. Only a repeatable failure is
  repeated: a status 429, a status of the 5xx family, a failed connection. A timeout, any other
  status and a malformed answer end the request at once.
- **Pauses** — after a repeatable failure the next attempt waits for the wait the API asked for
  (`Retry-After` header, seconds or an HTTP-date), otherwise the pause grows from attempt to
  attempt: 0.5 s, 1 s, 2 s, 4 s … up to 30 s. The pause is cut to the time that remains.
- **Warnings** — every repeated attempt writes one WARNING record (`llm request will be repeated`)
  with the attempt number, the reason and the pause. The token appears in no record.
- **`LLM unavailable`** — when the attempts or the time are used up, or no place was free, the call
  raises `LLMProviderError("LLM unavailable")`; REST `/ask` answers 502 with that text, the MCP
  `ask` tool reports it as its error.

## Settings

| Setting | Meaning | Default |
|---------|---------|---------|
| `SENTENTIA_LLM_TIMEOUT` | Seconds the service waits for one answer of the API; greater than 0 | `30` |
| `SENTENTIA_LLM_MAX_TOKENS` | Maximum number of tokens of the answer; greater than 0 when set | unset |
| `SENTENTIA_LLM_ATTEMPTS` | Maximum number of attempts of one request; 1 or greater | `3` |

## OpenaiProvider

For OpenAI and Ollama (compatible API). One attempt against the chat completions API; the places,
the time budget and the attempts belong to the base class.

```python
from sententia.llm import OpenaiProvider

# OpenAI
provider = OpenaiProvider(
    url="https://api.openai.com",
    model="gpt-4",
    token="sk-..."
)

# Ollama (no token)
provider = OpenaiProvider(
    url="http://localhost:11434",
    model="llama3"
)
```

Calls `POST {url}/v1/chat/completions` through the client of the base. When `token is None`, no
`Authorization` header is sent (Ollama). `max_tokens` is sent only when it is set.

Failures of one attempt leave as `LLMProviderError`: a failed connection (`httpx.NetworkError`,
`httpx.RemoteProtocolError`) and the status 429 or a 5xx are repeatable — the status carries the
wait of the `Retry-After` header; a timeout, another status and an answer of an unexpected shape
are not. The request and the response are logged at DEBUG (`llm request`, `llm response`) — never
a header, so never the token.

## AnthropicProvider

For Anthropic Claude. One attempt against the Messages API; the places, the time budget and the
attempts belong to the base class.

```python
from sententia.llm import AnthropicProvider

provider = AnthropicProvider(
    url="https://api.anthropic.com",
    model="claude-3-sonnet",
    token="sk-ant-..."
)
```

Calls `POST {url}/v1/messages` through the client of the base. The token is required — a provider
created without one fails at once with `LLMProviderError` (the configuration reports a missing key
earlier; the provider keeps the check for a host that creates one in code). The request carries the
headers `x-api-key` (the token) and `anthropic-version: 2023-06-01`; `max_tokens` is always sent —
the limit of the provider or 4096. The answer is read at `content[0].text`.

Failures of one attempt leave as `LLMProviderError` exactly as with `OpenaiProvider`: a failed
connection (`httpx.NetworkError`, `httpx.RemoteProtocolError`) and the status 429 or a 5xx are
repeatable — the status carries the wait of the `Retry-After` header; a timeout, another status and
an answer of an unexpected shape are not. The request and the response are logged at DEBUG
(`llm request`, `llm response`) — never a header, so never the token.

## Usage

```python
answer = provider.generate("Your prompt")
```

## Protocol Matching

| `--llm-protocol`    | Provider            | Token                                                                        |
|---------------------|---------------------|------------------------------------------------------------------------------|
| `openai`            | `OpenaiProvider`    | Optional — `Authorization: Bearer` is sent when `SENTENTIA_LLM_TOKEN` is set |
| `ollama`            | `OpenaiProvider`    | Not required                                                                 |
| `anthropic`         | `AnthropicProvider` | Required                                                                     |