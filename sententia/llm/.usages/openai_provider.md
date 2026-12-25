# OpenaiProvider — Creating a Provider

How to create the provider of OpenAI or of Ollama. For the code that assembles the service and for a host that
embeds Sententia as a library.

Both services speak one API. OpenAI needs a key; Ollama needs none.

```python
from sententia.llm import OpenaiProvider

provider = OpenaiProvider(url="https://api.openai.com", model="gpt-4", token="sk-...")
provider = OpenaiProvider(url="http://localhost:11434", model="llama3")   # Ollama
```

## Parameters

| Parameter      | Type           | Default | Meaning                                              |
|----------------|----------------|---------|------------------------------------------------------|
| `url`          | `str`          | —       | Base URL of the API, without the version of the path |
| `model`        | `str`          | —       | Model identifier                                     |
| `token`        | `str \| None`  | `None`  | API key; `None` — no authentication (Ollama)         |
| `timeout`      | `float`        | `30`    | Seconds to wait for one answer                       |
| `max_attempts` | `int`          | `3`     | Maximum number of attempts of one request            |
| `max_tokens`   | `int \| None`  | `None`  | Token limit of the answer; `None` — no limit is sent |

## Reading the Settings from the Configuration

```python
provider = OpenaiProvider(
    url=config.llm_url,
    model=config.llm_model,
    token=config.llm_token,
    timeout=config.llm_timeout,
    max_attempts=config.llm_attempts,
    max_tokens=config.llm_max_tokens,
)
```

The provider answers through `generate(prompt)` and is closed with `close()`.
