# Answering Questions (RAG)

How to answer a question from the knowledge base. For the code that serves an ask request — the REST and MCP adapters —
and for a host that embeds Sententia as a library.

A pipeline retrieves the chunks that match the question, builds one prompt from them and asks the LLM. When the
knowledge base has no data, the LLM is not asked: the answer is the no-data text.

## One Call

```python
from sententia.rag import ask

result = ask("how to configure authorization?", index, provider, top=5)
# {"answer": "To configure authorization...", "sources": ["docs/auth.md", "docs/setup.md"]}
```

| Parameter         | Type       | Default                                                  | Meaning                            |
|-------------------|------------|----------------------------------------------------------|------------------------------------|
| `query`           | `str`      | —                                                        | Text of the question               |
| `index`           | `Index`    | —                                                        | Index the chunks come from         |
| `llm_provider`    | `Provider` | —                                                        | LLM that answers                   |
| `top`             | `int`      | `10`                                                     | Number of context chunks           |
| `prompt_template` | `str`      | Default template                                         | Template of the prompt             |
| `no_answer_text`  | `str`      | `"Недостаточно данных для ответа на данный вопрос"`      | Text when there is no data         |

## A Configured Pipeline

Configure once and answer any number of questions — the way the adapters of the service do it:

```python
from sententia.rag import RagPipeline

pipeline = RagPipeline(
    index=index,
    llm_provider=provider,
    prompt_template=config.rag_prompt,
    no_answer_text=config.rag_no_answer,
    default_top=config.ask_top,
)
result = pipeline.ask("how to configure authorization?")          # default_top chunks
result = pipeline.ask("how to configure authorization?", top=5)
```

| Parameter         | Type       | Default          | Meaning                                                      |
|-------------------|------------|------------------|--------------------------------------------------------------|
| `index`           | `Index`    | —                | Index the chunks come from                                   |
| `llm_provider`    | `Provider` | —                | LLM that answers — any provider                              |
| `prompt_template` | `str`      | Default template | Template of the prompt                                       |
| `no_answer_text`  | `str`      | Default phrase   | Text given instead of an answer when there is no data        |
| `default_top`     | `int`      | `10`             | Context chunks for a question that sets no number            |

## Result

```python
{"answer": "To configure authorization...", "sources": ["docs/auth.md", "docs/setup.md"]}
```

| Key       | Type        | Meaning                                                           |
|-----------|-------------|-------------------------------------------------------------------|
| `answer`  | `str`       | Text of the answer, or the no-data text when nothing was found    |
| `sources` | `list[str]` | Paths of the files the chunks came from — unique, in the order of the chunks |

## The Prompt Template

A template holds three placeholders; each is replaced wherever it occurs:

| Placeholder  | Replaced with                                             |
|--------------|-----------------------------------------------------------|
| `{context}`  | Texts of the context chunks, joined by a double newline   |
| `{query}`    | The question                                              |
| `{fallback}` | The no-data text — optional                               |

Any other braces are plain text and need no escaping. A template without `{context}` or `{query}`, or with another
placeholder such as `{question}`, is rejected: by the configuration when the service starts, with `ValueError` when a
pipeline is created in code.

```python
pipeline = RagPipeline(
    index,
    provider,
    prompt_template="Answer from:\n<context>\n{context}\n</context>\n\n<question>\n{query}\n</question>",
)
```

The default template is the prompt of the service, written in Russian: a preamble, the context in `<context>` tags, the
question in `<question>` tags, and a directive to give the no-data text when the context is insufficient and to answer
in the language of the question.

## When Nothing Is Found

The search is not filtered by score, so nothing is found only when the index is empty. Then the LLM is not called, and
the result is a regular one:

```python
pipeline.ask("any question")
# {"answer": "Недостаточно данных для ответа на данный вопрос", "sources": []}
```

## Failures

A failure of the LLM leaves the pipeline as `LLMProviderError` from `sententia.llm.provider` — the caller decides how to
report it. The token never appears in a log record.
