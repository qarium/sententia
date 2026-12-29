# Generating an Answer

How to get an answer from an LLM through a provider. For the code that calls a provider — the RAG pipeline of the
service or a host that embeds Sententia as a library.

Every provider has one operation. A caller does not deal with connections, attempts or timeouts: the provider keeps
them.

## Generating

```python
answer = llm_provider.generate("Your prompt")
```

| Argument  | Type  | Meaning                                    |
|-----------|-------|--------------------------------------------|
| `prompt`  | `str` | Complete text of the request to the model  |

Returns the text the model generated.

## What the Provider Does for the Caller

| Rule              | Behaviour                                                                    |
|-------------------|------------------------------------------------------------------------------|
| Connections       | Reused between requests                                                      |
| Parallel requests | At most eight LLM requests of the process run at the same time               |
| Attempts          | Up to the configured number — three by default                               |
| What is repeated  | A status 429, a status 5xx, a failed connection                              |
| What is not       | A timeout, any other client error                                            |
| Pauses            | Growing from half a second up to thirty seconds; a `Retry-After` is honoured |
| Time budget       | The larger of sixty seconds and the timeout; attempts and pauses fit in it   |

Every repeated attempt is one warning in the log.

## Failures

One error type reports every failure — `LLMProviderError`, exported from `sententia.llm.provider`.

| Situation                                             | `message`         |
|-------------------------------------------------------|-------------------|
| The API stayed unavailable after the last attempt     | `LLM unavailable` |
| The request got no place among the parallel requests  | `LLM unavailable` |
| A timeout, or a status that ends the request          | What failed       |

```python
from sententia.llm.provider import LLMProviderError

try:
    answer = llm_provider.generate(prompt)
except LLMProviderError:
    ...  # the caller decides: report it, answer without the LLM, try later
```

## Closing a Provider

A provider holds a connection pool. Close it when the provider is no longer needed:

```python
llm_provider.close()
```
