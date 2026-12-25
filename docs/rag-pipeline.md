# RAG Pipeline

Answering a question from one index through one LLM, with one template: search for the chunks that match the question → build the prompt from them → generate the answer.

Two entities live in `sententia/rag`: the class `RagPipeline` — configured once with an index, a provider, a prompt template, the no-data text and the default number of chunks, and answers any number of questions — and the function `ask`, which configures a pipeline from its arguments and answers one question.

## Usage

```python
from sententia.index import Index
from sententia.llm.openai import OpenaiProvider
from sententia.rag import RagPipeline, ask
from sententia.storage import Storage

storage = Storage("/data/markdown")
index = Index(storage)
provider = OpenaiProvider("https://api.openai.com", "gpt-4", "sk-...")

# One question in one call
result = ask("how to set up authentication?", index, provider, top=10)

# Or a pipeline configured once
pipeline = RagPipeline(index, provider)
result = pipeline.ask("how to set up authentication?")
# {"answer": "To set up authentication...", "sources": ["docs/auth.md", "docs/setup.md"]}
```

## Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `query` | `str` | — | Text of the question |
| `index` | `Index` | — | The index the chunks come from |
| `llm_provider` | `Provider` | — | The LLM that answers |
| `top` | `int` | `10` | Number of context chunks |
| `prompt_template` | `str` | `DEFAULT_PROMPT_TEMPLATE` | Template of the prompt |
| `no_answer_text` | `str` | `DEFAULT_NO_ANSWER` | Text given instead of an answer when the knowledge base has no data |

`RagPipeline` takes the same parameters, with `default_top` (default `10`) in place of `top`: the number of chunks for a question that sets no number. `RagPipeline.ask(query, top=None)` answers one question; `top=None` means the default number of the pipeline.

## The prompt template

The template carries three placeholders, replaced wherever they occur; any other braces are plain text:

- `{context}` — the texts of the context chunks, joined by a double newline;
- `{query}` — the text of the question;
- `{fallback}` — the no-data text.

The default template (`DEFAULT_PROMPT_TEMPLATE`) has four parts, in this order: a preamble that asks to answer the question from the context, the context inside `<context>` and `</context>` tags, the question inside `<question>` and `</question>` tags, and a directive to answer with the no-data text when the context is insufficient and to answer in the language of the question:

```
Используй следующий контекст, чтобы ответить на вопрос:
<context>
{context}
</context>

Вопрос:
<question>
{query}
</question>

Если предоставленный контекст недостаточен для ответа на вопрос — ответь "{fallback}".
Отвечай на языке вопроса.
```

The same text is the default of the setting `SENTENTIA_RAG_PROMPT`; the default of `SENTENTIA_RAG_NO_ANSWER` is the phrase of today (`DEFAULT_NO_ANSWER`).

A template is checked when the pipeline is created — the function `ask` checks it on every call, because it configures a pipeline: every placeholder must be one of `{context}`, `{query}` and `{fallback}` (a typo is reported first), and `{context}` and `{query}` must be present; otherwise a `ValueError` is raised. A placeholder whose opening brace is preceded by `$` is plain text — `${HOME}` stays as it is. The prompt is rendered in one pass of a regular-expression substitution, so a chunk that itself contains `{query}` or `{fallback}` is not substituted.

## Result

```python
{
    "answer": "Generated answer text",
    "sources": ["docs/auth.md", "docs/setup.md"]
}
```

- `answer` — generated answer text;
- `sources` — the paths of the files the chunks came from: unique, in the order of the chunks.

## Without data

The chunks are not filtered by score, so an empty search result means an empty index: the pipeline answers with the no-data text and an empty list of sources — the LLM is not asked:

```python
{"answer": "Недостаточно данных для ответа на данный вопрос", "sources": []}
```

The text is configurable through `no_answer_text` (the setting `SENTENTIA_RAG_NO_ANSWER` for the standalone service).

## Failures

A failure of the LLM (`LLMProviderError`) is not caught by the pipeline — it reaches the caller, which translates it (a `502` answer in REST, a tool error in MCP).

## Settings

| Setting | Default | Description |
|---------|---------|-------------|
| `SENTENTIA_ASK_TOP` | `10` | Number of context chunks passed to the pipeline when a request does not set one; 1 or greater |
| `SENTENTIA_RAG_PROMPT` | the default template above | Template of the prompt with the placeholders `{context}`, `{query}` and the optional `{fallback}` |
| `SENTENTIA_RAG_NO_ANSWER` | `Недостаточно данных для ответа на данный вопрос` | Text given instead of an answer when the knowledge base has no data |
