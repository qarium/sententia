# AnthropicProvider — Creating a Provider

How to create the provider of Anthropic Claude. For the code that assembles the service and for a host that embeds
Sententia as a library.

```python
from sententia.llm import AnthropicProvider

provider = AnthropicProvider(
    url="https://api.anthropic.com",
    model="claude-3-sonnet",
    token="sk-ant-...",
)
```

## Parameters

| Parameter      | Type           | Default | Meaning                                              |
|----------------|----------------|---------|------------------------------------------------------|
| `url`          | `str`          | —       | Base URL of the API, without the version of the path |
| `model`        | `str`          | —       | Model identifier                                     |
| `token`        | `str \| None`  | `None`  | API key — required by the API                        |
| `timeout`      | `float`        | `30`    | Seconds to wait for one answer                       |
| `max_attempts` | `int`          | `3`     | Maximum number of attempts of one request            |
| `max_tokens`   | `int \| None`  | `None`  | Token limit of the answer; `None` — 4096             |

A missing token is reported when the configuration is created, not at the first request.

## Reading the Settings from the Configuration

```python
provider = AnthropicProvider(
    url=config.llm_url,
    model=config.llm_model,
    token=config.llm_token,
    timeout=config.llm_timeout,
    max_attempts=config.llm_attempts,
    max_tokens=config.llm_max_tokens,
)
```

The provider answers through `generate(prompt)` and is closed with `close()`.
