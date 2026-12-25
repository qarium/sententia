# Sententia

FastAPI-based search and RAG engine for local Markdown files, powered by FAISS and multilingual E5 embeddings.

**Documentation:** [qarium.github.io/sententia](https://qarium.github.io/sententia/)

## Quick Start

Install:

```bash
pip install sententia
```

Put the settings into a `.env` file in the working directory:

```bash
# .env
SENTENTIA_DATA_DIR=/path/to/markdown/docs
SENTENTIA_LLM_PROTOCOL=openai
SENTENTIA_LLM_URL=https://api.openai.com
SENTENTIA_LLM_MODEL=gpt-4o
SENTENTIA_LLM_TOKEN=sk-...
```

Run without arguments — every setting comes from the env file:

```bash
sententia
```

Arguments on the command line remain available as overrides: a value given on the command line
takes precedence over the env file. The examples below pass four arguments; the same values can
live in `.env`, and the command line then gives way to them.

Run with OpenAI-compatible LLM:

```bash
sententia /path/to/markdown/docs \
  --llm-protocol openai \
  --llm-url https://api.openai.com \
  --llm-model gpt-4o \
  --llm-token sk-...
```

Run with Anthropic:

```bash
sententia /path/to/markdown/docs \
  --llm-protocol anthropic \
  --llm-url https://api.anthropic.com \
  --llm-model claude-sonnet-4-6 \
  --llm-token sk-ant-...
```

Run with Ollama (no API key needed):

```bash
sententia /path/to/markdown/docs \
  --llm-protocol ollama \
  --llm-url http://localhost:11434 \
  --llm-model llama3
```

## Features

- **Semantic search** — FAISS index with `intfloat/multilingual-e5-base` embeddings
- **RAG Q&A** — retrieve relevant chunks and generate answers via LLM
- **Multiple LLM providers** — OpenAI, Anthropic, Ollama
- **Dual interface** — REST API server or MCP server (Model Context Protocol)
- **File access** — read original Markdown files by relative path

## Usage

```
sententia [DATA_DIR] [OPTIONS]
```

Every argument is an optional override of a setting — nothing on the command line is mandatory:
the service starts without arguments when the required settings come from the environment or the
env file. Which settings are required is decided by the configuration (see Settings below).

| Option           | Description                                           | Default      |
|------------------|-------------------------------------------------------|--------------|
| `DATA_DIR`       | Path to Markdown files directory                      | —            |
| `--env-file`     | Path to env configuration file                        | `.env`       |
| `--index-path`   | Path to the index file — one ZIP archive (persisted)  | in-memory    |
| `--llm-protocol` | LLM provider: `openai`, `anthropic`, `ollama`         | —            |
| `--llm-url`      | LLM API base URL (without `/v1` version path)         | —            |
| `--llm-model`    | LLM model identifier                                  | —            |
| `--llm-token`    | API key (falls back to `SENTENTIA_LLM_TOKEN` env var or env-file) | —            |
| `--host`         | Server bind address                                   | `0.0.0.0`    |
| `--port`         | Server port                                           | `8000`       |
| `--mcp`          | Run as MCP server instead of REST API                 | `false`      |

### Configuration

The service starts from the `.env` file of the working directory without arguments: it is enough to
put the required settings into the file and run `sententia`. Every setting can also be provided via
environment variables with the `SENTENTIA_` prefix or as a command-line override.

| Variable                         | Field                   | Default                                     | Notes                                              |
|----------------------------------|-------------------------|---------------------------------------------|----------------------------------------------------|
| `SENTENTIA_DATA_DIR`             | `data_dir`              | —                                           | Required; an existing directory, empty allowed     |
| `SENTENTIA_INDEX_PATH`           | `index_path`            | `None`                                      | `None` — the index lives in memory                 |
| `SENTENTIA_LLM_PROTOCOL`         | `llm_protocol`          | —                                           | Required; `openai`, `anthropic`, `ollama`          |
| `SENTENTIA_LLM_URL`              | `llm_url`               | —                                           | Required                                           |
| `SENTENTIA_LLM_MODEL`            | `llm_model`             | —                                           | Required                                           |
| `SENTENTIA_LLM_TOKEN`            | `llm_token`             | `None`                                      | Required for `anthropic`                           |
| `SENTENTIA_MCP`                  | `mcp`                   | `False`                                     | `True` — MCP server instead of the REST API        |
| `SENTENTIA_HOST`                 | `host`                  | `"0.0.0.0"`                                 |                                                    |
| `SENTENTIA_PORT`                 | `port`                  | `8000`                                      | 1–65535                                            |
| `SENTENTIA_REFRESH_INTERVAL`     | `refresh_interval`      | `60`                                        | Seconds; `0` — no refresh in the background        |
| `SENTENTIA_INDEX_CODE_BLOCKS`    | `index_code_blocks`     | `True`                                      |                                                    |
| `SENTENTIA_CHUNK_SIZE`           | `chunk_size`            | `600`                                       | Greater than 0                                     |
| `SENTENTIA_CHUNK_OVERLAP`        | `chunk_overlap`         | `60`                                        | 0 or greater, less than the chunk size             |
| `SENTENTIA_EMBEDDER_MODEL`       | `embedder_model`        | `"intfloat/multilingual-e5-base"`           |                                                    |
| `SENTENTIA_PASSAGE_PREFIX`       | `passage_prefix`        | `"passage: "`                               | May be empty; trailing space is part of the value  |
| `SENTENTIA_QUERY_PREFIX`         | `query_prefix`          | `"query: "`                                 | May be empty; trailing space is part of the value  |
| `SENTENTIA_EXCLUDE_DIR_SUFFIXES` | `exclude_dir_suffixes`  | empty                                       | Comma-separated                                    |
| `SENTENTIA_MCP_TITLE`            | `mcp_title`             | `"Sententia"`                               |                                                    |
| `SENTENTIA_MCP_INSTRUCTIONS`     | `mcp_instructions`      | English default text                        | Replaces the default completely                    |
| `SENTENTIA_MCP_WEBSITE_URL`      | `mcp_website_url`       | `"https://qarium.github.io/sententia/"`     | http or https                                      |
| `SENTENTIA_MCP_ICONS`            | `mcp_icons`             | `None`                                      | Comma-separated URLs                               |
| `SENTENTIA_MCP_JSON_RESPONSE`    | `mcp_json_response`     | `True`                                      |                                                    |
| `SENTENTIA_MCP_STATELESS_HTTP`   | `mcp_stateless_http`    | `True`                                      |                                                    |
| `SENTENTIA_MCP_PATH`             | `mcp_path`              | `"/mcp"`                                    | Starts with `/`                                    |
| `SENTENTIA_ASK_TOP`              | `ask_top`               | `10`                                        | 1 or greater                                       |
| `SENTENTIA_RAG_PROMPT`           | `rag_prompt`            | Default prompt template                     | Placeholders `{context}`, `{query}`, `{fallback}`  |
| `SENTENTIA_RAG_NO_ANSWER`        | `rag_no_answer`         | `"Недостаточно данных для ответа на данный вопрос"` |                                      |
| `SENTENTIA_LLM_TIMEOUT`          | `llm_timeout`           | `30`                                        | Seconds; greater than 0                            |
| `SENTENTIA_LLM_MAX_TOKENS`       | `llm_max_tokens`        | `None`                                      | Greater than 0 when set                            |
| `SENTENTIA_LLM_ATTEMPTS`         | `llm_attempts`          | `3`                                         | 1 or greater                                       |
| `SENTENTIA_LOG_LEVEL`            | `log_level`             | `"INFO"`                                    | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`    |
| `SENTENTIA_LOG_FORMAT`           | `log_format`            | `"json"`                                    | `json` or `text`                                   |

A value that is not set falls back to the next source; an empty value counts as not set — except for
the two prefixes, where an empty value means that no prefix is used. The rules of the env file and
the form of an error message are described in the [configuration guide](docs/configuration.md).

**Priority:** CLI arguments > ENV variables > env-file > defaults.

### Directory Exclusions

`SENTENTIA_EXCLUDE_DIR_SUFFIXES` (comma-separated) keeps service directories out of the
knowledge base: a directory at any depth whose name ends with one of the suffixes is excluded
with all of its content, while a file is never matched by a suffix (`wiki.next.md` is a
regular file). The common list is `.git`, `.obsidian`, `.next`, `.prev`. The rules of
membership and the errors of file access are described in the
[storage guide](docs/storage.md).

### Logs

The service writes structured logs: one JSON object per record on the error stream. Every record
carries the fixed fields `time`, `level`, `logger` and `message`, plus one field per contextual
value:

```json
{"time": "2026-12-24T16:33:14+00:00", "level": "INFO", "logger": "sententia.observability.records", "message": "request completed", "operation": "search", "top": 10, "results": 3, "duration_ms": 42}
```

Every request gets one record at INFO — `request completed`, or `request failed` when the request
ends with an expected failure. The text of a query is written at DEBUG only.

The records come in two forms: `json` (the default) and `text`. In the text form every record is
one readable line that carries the same information:

```text
2026-12-24T16:33:14+00:00 INFO sententia.observability.records: request completed operation='search' top=10 results=3 duration_ms=42
```

The format acts on the whole process — the records of the web server, of the MCP SDK and of every
library get the same form. The level acts on the loggers of the service only; every other logger
stays at WARNING.

## Reference

### REST API

**Search documents**

```
POST /search
```

```json
{ "query": "how to configure logging", "top": 10 }
```

Response:

```json
{
  "results": [
    { "text": "...", "source": "docs/guide.md", "score": 0.87 }
  ]
}
```

The results are ordered by score, from the highest; a search that finds nothing gives an empty list.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `query` | `string` | `""` | Search query |
| `top` | `integer` | `10` | Number of results (from 1 to 100) |

**Ask a question (RAG)**

```
POST /ask
```

```json
{ "query": "how to configure logging" }
```

Response:

```json
{
  "answer": "To configure logging...",
  "sources": ["docs/guide.md", "docs/reference.md"]
}
```

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `query` | `string` | `""` | Question to answer |
| `top` | `integer \| null` | `null` | Number of context chunks; `null` — the number the pipeline is configured with |

A question the knowledge base has no data for is a regular answer: the no-data text `"Недостаточно данных для ответа на данный вопрос"` and no source. An unavailable LLM answers 502 with the text of the error (`LLM unavailable` after the attempts).

**Read file**

```
GET /files/{path}
```

Response:

```json
{ "text": "file contents...", "source": "docs/guide.md" }
```

A file that is not found — missing, outside the knowledge base, in an excluded directory, with another extension or not valid UTF-8 — answers 404 with the text of the error; a file that cannot be read answers 403 (`Access denied: <path>`).

### Health

```
GET /health
```

The health endpoint answers with the status 200 whatever the report says — in both modes, REST and MCP, on the same host and port, without authentication:

```json
{"status": "ok", "last_save_error": null, "chunks": 156, "stale": false, "checked_at": "2026-12-24T16:33:14+00:00"}
```

| Field | Meaning |
|-------|---------|
| `status` | `ok`, or `degraded` since a failed save of the index until a save succeeds |
| `last_save_error` | The text of the last failed save of the index; `null` — none |
| `chunks` | The number of chunks of the index in use |
| `stale` | Whether the knowledge base changed since the index was built |
| `checked_at` | The time of the last staleness check in UTC, ISO 8601 |

The answer describes the state as it was at the last check — it never waits for a rebuild of the index or for another request.

### MCP Tools

Launch with `--mcp` flag to expose tools via Model Context Protocol. Transport: Streamable HTTP at
the `/mcp` endpoint — the endpoint answers with JSON instead of a stream of events, and every
request stands alone without a session (`SENTENTIA_MCP_PATH`, `SENTENTIA_MCP_JSON_RESPONSE`,
`SENTENTIA_MCP_STATELESS_HTTP`). `GET /health` lives next to the endpoint on the same port.

On connection a client learns the server metadata beside the name — title, instructions, website
URL, version and icons (the `SENTENTIA_MCP_*` settings). An empty value is not passed to the
client: the server tells only what is set; a version left empty reaches the client as `0.0.0`.

Every tool carries its title and its hints — read-only, idempotent, closed world: the tools only
read. An expected failure reaches the model with its text as a tool error (`LLM unavailable`,
`File not found: <path>`, `Access denied: <path>`); any other failure stays private — the model
receives only `Error executing tool <name>`.

**`search`** — Search for relevant documents in the knowledge base.

| Parameter | Type      | Default | Description       |
|-----------|-----------|---------|-------------------|
| `query`   | `string`  | —       | Search query      |
| `top`     | `integer` | `10`    | Number of results |

Returns list of `{ text, source, score }`.

**`ask`** — Ask a question and get an answer based on indexed documents.

| Parameter   | Type                | Default   | Description                                                                   |
|-------------|---------------------|-----------|-------------------------------------------------------------------------------|
| `query`     | `string`            | —         | Question to answer                                                            |
| `top`       | `integer \| null`   | `null`    | Number of context chunks; `null` — the number the pipeline is configured with |

Returns `{ answer, sources }`.

**`files`** — Read file content by path.

| Parameter | Type     | Default | Description        |
|-----------|----------|---------|--------------------|
| `path`    | `string` | —       | Relative file path |

Returns `{ text, source }`.

## Development

The project needs Python 3.11 or newer.

Clone and install with dev dependencies:

```bash
git clone https://github.com/qarium/sententia.git
cd sententia
pip install -e ".[test]"
```

Run tests:

```bash
pytest
```

Lint:

```bash
ruff check sententia tests
```