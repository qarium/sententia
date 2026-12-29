# AskResource — REST Question Resource

## Purpose

`AskResource` is the REST adapter of the question answering (POST /ask). It takes an `AskRequest`, delegates the
question to a RAG pipeline and returns an `AskResponse`.

## Usage

```python
from sententia.api.ask import AskRequest, AskResource, AskResponse
from sententia.rag import RagPipeline

resource = AskResource(rag=RagPipeline(index=index, llm_provider=provider))
response = resource.post(AskRequest(query="как настроить авторизацию?"))
print(response.answer)
print(response.sources)

# Override the number of context chunks
response = resource.post(AskRequest(query="как настроить авторизацию?", top=5))
```

## Constructor Parameters

- `rag: RagPipeline` — the pipeline that answers. It holds the index, the LLM, the prompt template, the no-data text
  and the default number of context chunks.

## AskRequest Parameters

- `query: str` — the question (defaults to an empty string)
- `top: int | None` — number of context chunks; `None` — the number the pipeline is configured with

## AskResponse Parameters

- `answer: str` — the answer, or the no-data text when the knowledge base has no data
- `sources: list[str]` — paths of the files the answer is based on; empty when there is no data

## Error Handling

| Situation                  | Result                                                                |
|----------------------------|-----------------------------------------------------------------------|
| The knowledge base has no data | 200 — the no-data text and an empty list of sources; the LLM is not called |
| The LLM is unavailable     | 502 — the `LLMProviderError` of the pipeline                          |

Every request writes one record at INFO with the operation `ask`, the number of context chunks asked for, the number of
sources, the duration and — for a failed request — the name of the failure. The question text appears at DEBUG only.

## Rules

- The resource holds no business logic: it converts the request, calls the pipeline and converts the result.
