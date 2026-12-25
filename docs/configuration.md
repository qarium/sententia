# Configuration

Every setting of the service lives in `SententiaConfig` — the only place where a value is read from
the command line, the environment, an env file or the built-in defaults. A configuration is checked
when it is created: an invalid one raises `SententiaConfigError` and is never handed to the service.

**Priority of sources** (highest to lowest):

1. **CLI arguments** — values passed via command line override everything
2. **Environment variables** — `SENTENTIA_*` variables
3. **Env file** — `.env` of the working directory, or the file given by `--env-file`
4. **Defaults** — built-in default values

A value that is not set falls back to the next source; an empty value counts as not set — except for
the two prefixes (`passage_prefix`, `query_prefix`), where an empty value means that no prefix is used.

## Command Line

Every argument of the `sententia` command is an optional override of a setting — the service can be
started from the env file alone, without arguments.

| Parameter | Meaning |
|-----------|-------------|
| `data_dir` | Path to the directory with the Markdown files |
| `--env-file` | Path to the env file. `None` — the file `.env` of the working directory, when it exists |
| `--index-path` | Path to the file of the persisted index |
| `--llm-protocol` | LLM provider type: `openai`, `anthropic`, `ollama` |
| `--llm-url` | Base URL of the LLM API endpoint |
| `--llm-model` | Model identifier |
| `--llm-token` | API key |
| `--mcp` | When given, starts the MCP server instead of the REST API |
| `--host` | Server bind address |
| `--port` | Server port |

A value that is not given overrides nothing — the environment, the env file and the defaults decide.

## Settings

Every variable carries the prefix `SENTENTIA_`.

| Variable                        | Field                   | Default                                     | Notes                                              |
|---------------------------------|-------------------------|---------------------------------------------|----------------------------------------------------|
| `SENTENTIA_DATA_DIR`            | `data_dir`              | —                                           | Required; an existing directory, empty allowed     |
| `SENTENTIA_INDEX_PATH`          | `index_path`            | `None`                                      | `None` — the index lives in memory                 |
| `SENTENTIA_LLM_PROTOCOL`        | `llm_protocol`          | —                                           | Required; `openai`, `anthropic`, `ollama`          |
| `SENTENTIA_LLM_URL`             | `llm_url`               | —                                           | Required                                           |
| `SENTENTIA_LLM_MODEL`           | `llm_model`             | —                                           | Required                                           |
| `SENTENTIA_LLM_TOKEN`           | `llm_token`             | `None`                                      | Required for `anthropic`                           |
| `SENTENTIA_MCP`                 | `mcp`                   | `False`                                     | `True` — MCP server instead of the REST API        |
| `SENTENTIA_HOST`                | `host`                  | `"0.0.0.0"`                                 |                                                    |
| `SENTENTIA_PORT`                | `port`                  | `8000`                                      | 1–65535                                            |
| `SENTENTIA_REFRESH_INTERVAL`    | `refresh_interval`      | `60`                                        | Seconds; `0` — no refresh in the background        |
| `SENTENTIA_INDEX_CODE_BLOCKS`   | `index_code_blocks`    | `True`                                      |                                                    |
| `SENTENTIA_CHUNK_SIZE`          | `chunk_size`            | `600`                                       | Greater than 0                                     |
| `SENTENTIA_CHUNK_OVERLAP`       | `chunk_overlap`         | `60`                                        | 0 or greater, less than the chunk size             |
| `SENTENTIA_EMBEDDER_MODEL`      | `embedder_model`        | `"intfloat/multilingual-e5-base"`           |                                                    |
| `SENTENTIA_PASSAGE_PREFIX`      | `passage_prefix`        | `"passage: "`                               | May be empty; trailing space is part of the value  |
| `SENTENTIA_QUERY_PREFIX`        | `query_prefix`          | `"query: "`                                 | May be empty; trailing space is part of the value  |
| `SENTENTIA_EXCLUDE_DIR_SUFFIXES`| `exclude_dir_suffixes`  | empty                                       | Comma-separated                                    |
| `SENTENTIA_MCP_TITLE`           | `mcp_title`             | `"Sententia"`                               |                                                    |
| `SENTENTIA_MCP_INSTRUCTIONS`    | `mcp_instructions`      | English default text                        | Replaces the default completely                    |
| `SENTENTIA_MCP_WEBSITE_URL`     | `mcp_website_url`       | `"https://qarium.github.io/sententia/"`     | http or https                                      |
| `SENTENTIA_MCP_ICONS`           | `mcp_icons`             | `None`                                      | Comma-separated URLs                               |
| `SENTENTIA_MCP_JSON_RESPONSE`   | `mcp_json_response`     | `True`                                      |                                                    |
| `SENTENTIA_MCP_STATELESS_HTTP`  | `mcp_stateless_http`    | `True`                                      |                                                    |
| `SENTENTIA_MCP_PATH`            | `mcp_path`              | `"/mcp"`                                    | Starts with `/`                                    |
| `SENTENTIA_ASK_TOP`             | `ask_top`               | `10`                                        | 1 or greater                                       |
| `SENTENTIA_RAG_PROMPT`          | `rag_prompt`            | Default prompt template                     | Placeholders `{context}`, `{query}`, `{fallback}`  |
| `SENTENTIA_RAG_NO_ANSWER`       | `rag_no_answer`         | `"Недостаточно данных для ответа на данный вопрос"` |                                      |
| `SENTENTIA_LLM_TIMEOUT`         | `llm_timeout`           | `30`                                        | Seconds; greater than 0                            |
| `SENTENTIA_LLM_MAX_TOKENS`      | `llm_max_tokens`        | `None`                                      | Greater than 0 when set                            |
| `SENTENTIA_LLM_ATTEMPTS`        | `llm_attempts`          | `3`                                         | 1 or greater                                       |
| `SENTENTIA_LOG_LEVEL`           | `log_level`             | `"INFO"`                                    | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`    |
| `SENTENTIA_LOG_FORMAT`          | `log_format`            | `"json"`                                    | `json` or `text`                                   |

The two comma-separated lists are written as their items separated by commas: surrounding spaces and
empty items are left out (`SENTENTIA_EXCLUDE_DIR_SUFFIXES=.git, .obsidian`).

## Invalid Configuration

Every failure is reported at once — one line per failure, in the order of the settings:

```
SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)
SENTENTIA_LLM_PROTOCOL: 'gpt' — expected one of: openai, anthropic, ollama
SENTENTIA_LLM_TOKEN: required for anthropic — expected an API key
SENTENTIA_CHUNK_OVERLAP: 700 — expected a value less than the chunk size
```

A line has the fixed form — the name of the variable, what is wrong, what is expected. The command
line prints the text to the error stream and exits with the code 1; used as a library, the error
carries the same text in `SententiaConfigError.message`.

| Check                                   | Example of what is expected                                    |
|-----------------------------------------|----------------------------------------------------------------|
| Required setting is empty               | `SENTENTIA_LLM_URL: required (not set by CLI, environment or .env)` |
| Value outside the allowed ones          | `expected one of: openai, anthropic, ollama`                    |
| Number outside its range                | `SENTENTIA_PORT: 70000 — expected a number from 1 to 65535`      |
| Relation between two settings           | `SENTENTIA_CHUNK_OVERLAP: 700 — expected a value less than the chunk size` |
| Directory does not exist                | `SENTENTIA_DATA_DIR: /data/missing — expected an existing directory` |
| URL or path of a wrong form             | `SENTENTIA_MCP_PATH: mcp — expected a path that starts with /`   |
| Prompt without its placeholders         | `SENTENTIA_RAG_PROMPT: {question} is not a placeholder — expected {context} and {query}` |

The value of `SENTENTIA_LLM_TOKEN` never appears in a message.

## Env File

The default file is `.env` in the working directory; it may be absent. A file given by `--env-file`
must exist, must be readable as UTF-8, and every line of it must parse:

- `/data/.env: cannot be read (No such file or directory) — expected an existing, readable env file`
- `/data/.env: cannot be read as UTF-8 — expected a UTF-8 env file`
- `/data/.env: line 12 cannot be parsed — expected NAME=value lines`

The file is read as written: `${NAME}` is not substituted into a value. A value of several lines —
the prompt template, for example — is written in quotes. A name may be written in lower case
(`sententia_port`) — it names the same setting.

## Unknown Variables

A name with the prefix that is not a setting does not stop the service. The configuration collects
the names found in the environment and in the env file:

```python
if config.unknown_variables:
    logger.warning("unknown settings variables", extra={"variables": config.unknown_variables})
```

The warning is written after the logging configuration is applied, so that it has the form of the
service.

## Protocol Matching

| `llm_protocol` | Provider | API |
|-------------------|----------|-----|
| `openai` | OpenaiProvider | `POST {url}/v1/chat/completions` |
| `ollama` | OpenaiProvider | `POST {url}/v1/chat/completions` (no auth) |
| `anthropic` | AnthropicProvider | `POST {url}/v1/messages` |

## Examples

### The service from the env file

Create a `.env` file in the working directory:

```bash
SENTENTIA_DATA_DIR=/data/docs
SENTENTIA_LLM_PROTOCOL=openai
SENTENTIA_LLM_URL=https://api.openai.com
SENTENTIA_LLM_MODEL=gpt-4
SENTENTIA_LLM_TOKEN=sk-...
```

Run without arguments:

```bash
sententia
```

### Overrides on the command line

```bash
sententia /data/docs \
  --index-path /data/index.bin \
  --llm-protocol ollama \
  --llm-url http://localhost:11434 \
  --llm-model llama3 \
  --port 9000
```

### MCP server

```bash
sententia /data/docs \
  --llm-protocol anthropic \
  --llm-url https://api.anthropic.com \
  --llm-model claude-3-sonnet \
  --llm-token "$ANTHROPIC_API_KEY" \
  --mcp
```

### Custom env-file path

```bash
sententia --env-file /path/to/config.env
```
