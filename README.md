# Sententia

FastAPI-based search and RAG engine for local Markdown files, powered by FAISS and multilingual E5 embeddings.

**Documentation:** [qarium.github.io/sententia](https://qarium.github.io/sententia/)

## Quick Start

Install:

```bash
pip install sententia
```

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
| `--index-path`   | Path to FAISS index file (persisted)                  | in-memory    |
| `--llm-protocol` | LLM provider: `openai`, `anthropic`, `ollama`         | —            |
| `--llm-url`      | LLM API base URL (without `/v1` version path)         | —            |
| `--llm-model`    | LLM model identifier                                  | —            |
| `--llm-token`    | API key (falls back to `SENTENTIA_LLM_TOKEN` env var or env-file) | —            |
| `--host`         | Server bind address                                   | `0.0.0.0`    |
| `--port`         | Server port                                           | `8000`       |
| `--mcp`          | Run as MCP server instead of REST API                 | `false`      |

### Configuration

All settings can also be provided via environment variables with the `SENTENTIA_` prefix:

| Variable                 | Maps to        | Default      |
|--------------------------|----------------|--------------|
| `SENTENTIA_DATA_DIR`     | `data_dir`     | —            |
| `SENTENTIA_INDEX_PATH`   | `index_path`   | in-memory    |
| `SENTENTIA_LLM_PROTOCOL` | `llm_protocol` | *(required)* |
| `SENTENTIA_LLM_URL`      | `llm_url`      | *(required)* |
| `SENTENTIA_LLM_MODEL`    | `llm_model`    | *(required)* |
| `SENTENTIA_LLM_TOKEN`    | `llm_token`    | —            |
| `SENTENTIA_MCP`          | `mcp`          | `false`      |
| `SENTENTIA_HOST`         | `host`         | `0.0.0.0`    |
| `SENTENTIA_PORT`         | `port`         | `8000`       |

Settings can also be loaded from a `.env` file (default) or a custom file via `--env-file`.

**Priority:** CLI arguments > ENV variables > env-file > defaults.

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

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `query` | `string` | `""` | Search query |
| `top` | `integer` | `10` | Number of results (1–100) |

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

**Read file**

```
GET /files/{path}
```

Response:

```json
{ "text": "file contents...", "source": "docs/guide.md" }
```

### MCP Tools

Launch with `--mcp` flag to expose tools via Model Context Protocol.

**`search`** — Search for relevant documents in the knowledge base.

| Parameter | Type      | Default | Description       |
|-----------|-----------|---------|-------------------|
| `query`   | `string`  | —       | Search query      |
| `top`     | `integer` | `10`    | Number of results |

Returns list of `{ text, source, score }`.

**`ask`** — Ask a question and get an answer based on indexed documents.

| Parameter | Type     | Default | Description        |
|-----------|----------|---------|--------------------|
| `query`   | `string` | —       | Question to answer |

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