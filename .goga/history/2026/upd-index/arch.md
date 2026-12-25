# Architecture Plan — Sententia operational readiness

## Topic

- Short name: `upd-index` — Sententia operational readiness.
- Plan file: `.goga/history/2026/upd-index/arch.md`.
- Sources: `task.md`, `prd.md` (65 requirements) and `adr.md` (D1–D38) of the topic `2026/upd-index`.
- Result: 21 cells — 1 created anew (`sententia/observability`), 20 modified; 27 cell-level usage files — 5 new, 21 rewritten or updated, 1 unchanged.
- Every CODEMANIFEST below is the complete target state of the file, not a changelog. The change summary of a cell explains what differs from the file on disk.

## Implementation Order

Before the first cell comes the platform work of the task — it is not an artifact of this plan, but two cells are built on it: `pyproject.toml` with Python >=3.11 and the bounds of the dependencies (`mcp>=2.4.0,<3`, `pydantic>=2.12`, `uvicorn>=0.31.1`, `pydantic-settings>=2.7`, `python-dotenv>=1.0.1`). Cell 2 reads the env file with python-dotenv and needs pydantic-settings 2.7; cell 11 is built on MCP SDK 2.x.

| # | Cell | Mode | Why here |
|---|---|---|---|
| 1 | `sententia/observability` | created anew | leaf, no Imports |
| 2 | `sententia/config` | modified | leaf, no Imports |
| 3 | `sententia/cli` | modified | leaf, no Imports |
| 4 | `sententia/endpoints` | modified | leaf, no Imports |
| 5 | `sententia/storage` | modified | leaf, no Imports |
| 6 | `sententia/llm/provider` | modified | leaf, no Imports |
| 7 | `sententia/llm/anthropic` | modified | depends on sententia/llm/provider |
| 8 | `sententia/llm/openai` | modified | depends on sententia/llm/provider |
| 9 | `sententia/llm` | modified | facade; depends on sententia/llm/anthropic, sententia/llm/openai |
| 10 | `sententia/index` | modified | depends on sententia/storage |
| 11 | `sententia/app` | modified | depends on sententia/endpoints, sententia/observability |
| 12 | `sententia/rag` | modified | depends on sententia/index, sententia/llm, sententia/llm/provider |
| 13 | `sententia/api/search` | modified | depends on sententia/endpoints, sententia/index, sententia/observability |
| 14 | `sententia/api/files` | modified | depends on sententia/endpoints, sententia/storage, sententia/observability |
| 15 | `sententia/mcp/search` | modified | depends on sententia/endpoints, sententia/index, sententia/observability |
| 16 | `sententia/mcp/files` | modified | depends on sententia/endpoints, sententia/storage, sententia/observability |
| 17 | `sententia/api/ask` | modified | depends on sententia/endpoints, sententia/rag, sententia/llm/provider, sententia/observability |
| 18 | `sententia/mcp/ask` | modified | depends on sententia/endpoints, sententia/rag, sententia/llm/provider, sententia/observability |
| 19 | `sententia/api` | modified | facade; depends on sententia/api/search, sententia/api/ask, sententia/api/files |
| 20 | `sententia/mcp` | modified | facade; depends on sententia/mcp/search, sententia/mcp/ask, sententia/mcp/files |
| 21 | `sententia` | modified | root; depends on config, cli, observability, storage, index, llm, rag, app and on the practices of endpoints, api, mcp |

## Artifacts

### 1. Cell: `sententia/observability` — created anew

#### Location Files

- `logging_config.py`: `build_logging_config(level: str, log_format: str) -> config:dict[str, Any]`, `apply_logging_config(config: dict[str, Any]) -> void:None`
- `records.py`: `JsonFormatter()`, `TextFormatter()`, `log_request(operation: str, params: dict[str, Any], started_at: float, *, results: int = 0, query: str | None = None, best_score: float | None = None, response: Any = None, error: str = '') -> void:None`

#### CODEMANIFEST

Path: `sententia/observability/CODEMANIFEST`

```yaml
Usages:
  conventions: .goga/usages/conventions.md
  logging: .goga/usages/cooks/logging.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell gives the service one shape of log records: the formatters, the logging configuration and the record of one request.
  The cell depends on no other cell of the project.
  Apply `logging` for loggers, contextual metadata, levels and the form of a logging configuration.
  Every message is lowercase and carries a stable event name; a secret never appears in a record.

---

"JsonFormatter()":
  location: records.py
  annotations: |
    JSON formatter of log records — the default form of the logs of the service.

    Apply `logging` for the record and for the base class of a formatter.
  methods:
    "format(record: LogRecord) -> line:str": |
      Render one log record as one JSON object.

      `record`: one log record; the values passed as context become fields of the object.
      `line`: one line of JSON with the fixed fields time, level, logger and message, one field per contextual value, and the text of an exception with its traceback as a field of its own.

      Apply `logging` for the fixed fields of the object and for the values that have no JSON form.

"TextFormatter()":
  location: records.py
  annotations: |
    Text formatter of log records — a readable form for development, with the same information as the JSON one.

    Apply `logging` for the record and for the base class of a formatter.
  methods:
    "format(record: LogRecord) -> line:str": |
      Render one log record as one readable line.

      `record`: one log record; the values passed as context are shown in the line.
      `line`: time, level, logger, message, the contextual values and the text of an exception.

      Apply `logging` for what a line carries.

"build_logging_config(level: str, log_format: str) -> config:dict[str, Any]":
  location: logging_config.py
  annotations: |
    Build the logging configuration of the service for one level and one format.

    `level`: level of the loggers of the service — DEBUG, INFO, WARNING, ERROR or CRITICAL.
    `log_format`: form of the records — "json" or "text".
    `config`: a logging configuration ready to be applied to the whole process.

    Algorithm:
    1. Select `JsonFormatter` when `log_format` is json, `TextFormatter` when it is text
    2. Give every logger of the service one handler to the error stream with this formatter and the level `level`
    3. Give the loggers of third parties the same handler and the level WARNING
    4. Keep the loggers that exist already

    Requirements:
    - The format acts on the whole process; the level acts on the loggers of the service only
    - An unknown level or format is rejected

    Apply `logging` for the form of a logging configuration.

"apply_logging_config(config: dict[str, Any]) -> void:None":
  location: logging_config.py
  annotations: |
    Apply a logging configuration to the whole process — once, before the first record that has to carry it.

    `config`: a logging configuration; the one of the service or the one of a host.

    Algorithm:
    1. Apply the configuration to the root of the loggers of the process
    2. Leave the loggers that exist already in place

    Requirements:
    - The configuration applies to every record of the process, the web server and the MCP SDK included
    - A repeated call replaces the previous configuration completely

    Apply `logging` for how a configuration is applied.

"log_request(operation: str, params: dict[str, Any], started_at: float, *, results: int = 0, query: str | None = None, best_score: float | None = None, response: Any = None, error: str = '') -> void:None":
  location: records.py
  annotations: |
    Write the records of one request at the boundary of a protocol — the same record for every protocol.

    `operation`: name of the operation as the client sees it.
    `params`: parameters of the request by name; they never contain the query text.
    `started_at`: value of the monotonic clock taken when the request started.
    `results`: number of items returned to the client.
    `query`: text of the question or the search; written at DEBUG only.
    `best_score`: score of the best search result; written at DEBUG only.
    `response`: what is returned to the client; written at DEBUG only.
    `error`: name of an expected failure of the request; empty when the request succeeded.

    Algorithm:
    1. Count the duration of the request from `started_at`
    2. Write one record at INFO with the operation, `params`, `results`, the duration and — when set — `error`
    3. Write one record at DEBUG with `query`, `best_score` and `response` that are set

    Requirements:
    - The text of a query never appears in the record at INFO
    - The duration is written in milliseconds
    - The event is "request completed", or "request failed" when `error` is set

    Apply `logging` for the record, its contextual metadata and the naming of the event.

---

Author: Goga
CreatedAt: 24/12/26
Description: |
  Log records of the service: their form, their configuration and the record of a request.
```

#### Usage Files

**`sententia/observability/.usages/logging_setup.md`** — new (create)

````markdown
# Logging Setup

How the logs of the service get one shape. For the code that starts the service — the entry point of the standalone
service or a host that embeds Sententia as a library.

The cell offers two formatters, a builder of the logging configuration and the routine that applies it. Everything is
standard `logging`: no third-party logging package.

## Formatters

| Formatter       | Form                        | Used for    |
|-----------------|-----------------------------|-------------|
| `JsonFormatter` | One JSON object per record  | The default |
| `TextFormatter` | One readable line per record| Development |

Every record carries the fixed fields `time`, `level`, `logger` and `message`, one field per contextual value and —
for a record with an exception — the text of the exception with its traceback.

```json
{"time": "2026-12-24T16:33:14+00:00", "level": "INFO", "logger": "sententia.index.indexer", "message": "index loaded", "files": 12, "chunks": 156}
```

## Configuring the Logs of the Standalone Service

Build the configuration from the log level and the log format, then apply it once — before the first component is
created, so that the records of the start-up already have the service's form.

```python
from sententia.observability import apply_logging_config, build_logging_config

config = build_logging_config(level="INFO", log_format="json")
apply_logging_config(config)
```

| Argument     | Values                                          | Meaning                                  |
|--------------|-------------------------------------------------|------------------------------------------|
| `level`      | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` | Level of the loggers of the service      |
| `log_format` | `json`, `text`                                  | Form of the records in the whole process |

The configuration applies to the whole process: the web server and the MCP SDK write their records in the same form.
The level acts on the loggers of the service (`sententia.*`) only; third-party loggers stay at WARNING.

## Passing a Configuration as a Host

A host that embeds the service keeps control of its own logging. It applies its own configuration — the one built
above or any dictionary for the standard `logging.config.dictConfig` — and passes it to the application container
when the server starts:

```python
app.run(host="127.0.0.1", port=8000, logging_config=config)
```

When nothing is passed, the service leaves the logging of the process untouched.

## Rules

- A configuration is applied once, before the server starts.
- Contextual values travel through `extra`; a key must not collide with the attributes of a log record (`message`,
  `asctime`, `args`, `name`, `levelno`, `created`, `exc_info`).
- A secret never appears in a record: the LLM token is not logged at any level.
````

**`sententia/observability/.usages/request_records.md`** — new (create)

````markdown
# Request Records

How an adapter writes the record of one request. For the code at the boundary of a protocol — REST resources and MCP
tools alike — so that both modes write the same record.

One routine writes the records: `log_request`.

## Writing the Record of a Request

Take the time when the request starts, do the work of the operation, then write the record.

```python
from time import monotonic

from sententia.observability import log_request

started_at = monotonic()
results = index.search(request.query, top=request.top)
response = SearchResponse(results=[...])
log_request(
    "search",
    {"top": request.top},
    started_at,
    results=len(results),
    query=request.query,
    best_score=results[0]["score"] if results else None,
    response=response,
)
```

## Arguments

| Argument      | Level | Meaning                                                             |
|---------------|-------|---------------------------------------------------------------------|
| `operation`   | INFO  | Name of the operation as the client sees it: `search`, `ask`, `files` |
| `params`      | INFO  | Parameters of the request by name — never the query text            |
| `started_at`  | —     | Value of the monotonic clock taken when the request started          |
| `results`     | INFO  | Number of items returned to the client; 0 when none                 |
| `error`       | INFO  | Name of an expected failure; empty when the request succeeded       |
| `query`       | DEBUG | Text of the question or the search                                  |
| `best_score`  | DEBUG | Score of the best search result                                     |
| `response`    | DEBUG | What is returned to the client                                      |

## A Request That Ends With an Expected Failure

Write the record before the failure is returned in the form of the protocol:

```python
try:
    content = storage.read_file(path)
except FileNotFoundError:
    log_request("files", {"path": path}, started_at, error="not_found")
    raise HTTPException(status_code=404, detail="File not found")
```

## Names of Expected Failures

| Name              | Operation | Failure                   |
|-------------------|-----------|---------------------------|
| `not_found`       | `files`   | The file is not found     |
| `access_denied`   | `files`   | The file cannot be read   |
| `llm_unavailable` | `ask`     | The LLM stays unavailable |

## What Is Written

One record at INFO — `request completed`, or `request failed` when an expected failure is named:

```json
{"time": "...", "level": "INFO", "logger": "sententia.observability.records", "message": "request completed", "operation": "search", "top": 10, "results": 3, "duration_ms": 42}
```

At DEBUG the same routine adds the query text, the best score and the response.

## Rules

- Every request gets one record at INFO, in REST mode and in MCP mode alike.
- The query text never appears at INFO.
- A request that ends with an unexpected failure has no record of its own: the server logs the failure at ERROR with a traceback.
````

### 2. Cell: `sententia/config` — modified

#### Change Summary

- **Imports:** unchanged
- **Usages:** added: `dotenv`
- **Types added:** `SententiaConfigError`
- **Types removed:** none
- **Types changed:** `SententiaConfig` — property added `ask_top -> int`; property added `chunk_overlap -> int`; property added `chunk_size -> int`; property added `embedder_model -> str`; property added `exclude_dir_suffixes -> list[str]`; property added `index_code_blocks -> bool`; property added `llm_attempts -> int`; property added `llm_max_tokens -> int | None`; property added `llm_timeout -> float`; property added `log_format -> str`; property added `log_level -> str`; property added `mcp_icons -> list[str] | None`; property added `mcp_instructions -> str`; property added `mcp_json_response -> bool`; property added `mcp_path -> str`; property added `mcp_stateless_http -> bool`; property added `mcp_title -> str`; property added `mcp_website_url -> str`; property added `passage_prefix -> str`; property added `query_prefix -> str`; property added `rag_no_answer -> str`; property added `rag_prompt -> str`; property added `refresh_interval -> int`; property added `unknown_variables -> list[str]`; property annotation changed `data_dir -> str`; property annotation changed `host -> str`; property annotation changed `index_path -> str | None`; property annotation changed `llm_model -> str`; property annotation changed `llm_protocol -> str`; property annotation changed `llm_token -> str | None`; property annotation changed `llm_url -> str`; property annotation changed `mcp -> bool`; property annotation changed `port -> int`; annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** rewritten: `configuration.md`

#### Location Files

- `config.py`: `SententiaConfig(env_file: str | None = None, cli_overrides: dict[str, Any] | None = None)`
- `errors.py`: `SententiaConfigError(message: str)`

#### CODEMANIFEST

Path: `sententia/config/CODEMANIFEST`

```yaml
Usages:
  conventions: .goga/usages/conventions.md
  pydantic: .goga/usages/cooks/pydantic.md
  dotenv: .goga/usages/cooks/dotenv.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell holds every setting of the service — the only place where a value is read from the environment, the env file or the command line.
  A configuration is complete and valid when it is created: an invalid one is never handed to the service.
  Apply `pydantic` for the settings model and for the validation of values.
  Apply `dotenv` for reading and checking the env file.

---

"SententiaConfig(env_file: str | None = None, cli_overrides: dict[str, Any] | None = None)":
  location: config.py
  annotations: |
    Configuration of the service — thirty-two settings resolved from four sources.

    `env_file`: path to the env file. When None, the file ".env" of the working directory is read when it exists.
    `cli_overrides`: values given on the command line by field name. Only a value that is set takes part.

    Resolution priority: `cli_overrides` > environment variables with the prefix SENTENTIA_ > env file > built-in defaults.

    Algorithm:
    1. Check the env file: a file given explicitly must exist and be readable, and every line of it must parse; the default ".env" may be absent
    2. Read the environment variables with the prefix and apply `cli_overrides` over them
    3. Check types, values and requiredness of every setting
    4. Collect the names with the prefix that are not settings
    5. When a check fails, stop with one `SententiaConfigError` that lists every failure; otherwise the configuration is ready

    Requirements:
    - The env file is read as written: no value of the file is substituted into another value
    - Required settings: data_dir, llm_protocol, llm_url and llm_model; llm_token only for the protocol "anthropic"
    - An empty value counts as not set
    - Every setting is checked, whatever the mode of the service
    - chunk_overlap is less than chunk_size; data_dir is an existing directory
    - A secret never appears in the text of an error
    - A configuration created in code passes through the same checks

    Apply `pydantic` for the model, the sources of the values and the validation.
    Apply `dotenv` for the check of the env file.
  properties:
    "data_dir -> str": |
      Directory with the Markdown files of the knowledge base. Required; an empty directory is allowed.
    "index_path -> str | None": |
      File of the persisted index. None — the index lives in memory and is never saved.
    "llm_protocol -> str": |
      Protocol of the LLM API. Required; one of "openai", "anthropic", "ollama".
    "llm_url -> str": |
      Base URL of the LLM API without the version of the path. Required.
    "llm_model -> str": |
      Identifier of the LLM model. Required.
    "llm_token -> str | None": |
      Key of the LLM API. Required for the protocol "anthropic"; not needed for "ollama". A secret — it is never printed.
    "mcp -> bool": |
      Mode of the service: True — MCP server, False — REST API.
    "host -> str": |
      Address the server binds to.
    "port -> int": |
      Port of the server; from 1 to 65535.
    "refresh_interval -> int": |
      Seconds between the checks of the index in the background; 0 or greater. 0 — no check in the background.
    "index_code_blocks -> bool": |
      Whether fenced code blocks stay in the indexed text.
    "chunk_size -> int": |
      Number of characters of a chunk; greater than 0.
    "chunk_overlap -> int": |
      Number of characters two neighbouring chunks share; 0 or greater and less than the chunk size.
    "embedder_model -> str": |
      Name of the embedding model on the Hugging Face Hub, or a local path.
    "passage_prefix -> str": |
      Text put before every indexed chunk. The default ends with a space — the space is part of the value.
    "query_prefix -> str": |
      Text put before every query. The default ends with a space — the space is part of the value.
    "exclude_dir_suffixes -> list[str]": |
      Suffixes of directory names. A directory whose name ends with one of them is left out of the knowledge base with all of its content.
    "mcp_title -> str": |
      Title of the server shown to an MCP client.
    "mcp_instructions -> str": |
      Instructions for the model that uses the MCP server. The default is:
      "Use search first to find relevant passages in the knowledge base. Then use ask to answer the user's question from those passages.
      Use files to read a full source page by its path from the results of search or ask. Answer in the language of the user's question."
    "mcp_website_url -> str": |
      Website of the server; an http or https URL.
    "mcp_icons -> list[str] | None": |
      URLs of the icons of the server for MCP clients; each an http or https URL. None — no icons.
    "mcp_json_response -> bool": |
      Whether the MCP endpoint answers with JSON instead of a stream of events.
    "mcp_stateless_http -> bool": |
      Whether every request to the MCP endpoint stands alone, without a session.
    "mcp_path -> str": |
      Path of the MCP endpoint; it starts with "/".
    "ask_top -> int": |
      Number of context chunks passed to the LLM when a request does not set one; 1 or greater.
    "rag_prompt -> str": |
      Template of the prompt. It must contain the placeholders {context} and {query}; the optional {fallback} stands for the no-data text; any other braces are plain text.
      Another placeholder of the form {word} — {question}, for example — is a failure of the configuration, like a missing placeholder.
      The default is the default template of the RAG pipeline, kept in this cell: the configuration imports no cell of the domain.
    "rag_no_answer -> str": |
      Text given instead of an answer when the knowledge base has no data. The default is "Недостаточно данных для ответа на данный вопрос" — the default of the RAG pipeline, kept in this cell.
    "llm_timeout -> float": |
      Seconds the service waits for the answer of the LLM; greater than 0.
    "llm_max_tokens -> int | None": |
      Maximum number of tokens of the LLM answer; greater than 0. None — the default of the provider in use.
    "llm_attempts -> int": |
      Maximum number of attempts of one LLM request; 1 or greater.
    "log_level -> str": |
      Level of the logs of the service — "DEBUG", "INFO", "WARNING", "ERROR" or "CRITICAL".
    "log_format -> str": |
      Form of the logs — "json" or "text".
    "unknown_variables -> list[str]": |
      Names with the prefix SENTENTIA_ found in the environment or in the env file that are not settings.
      A warning about them is written when the service starts, after the logging configuration is in effect.

"SententiaConfigError(message: str)":
  location: errors.py
  annotations: |
    Error of an invalid configuration. It is raised when the configuration is created.

    `message`: every failure of the configuration, one per line, in the order of the settings.

    Requirements:
    - A line has the fixed form — the name of the variable, what is wrong, what is expected:
      SENTENTIA_LLM_PROTOCOL: 'gpt' — expected one of: openai, anthropic, ollama
      SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)
    - A failure of the env file is one line named by the path of the file; a line that does not parse is named by its number
    - A command line prints the text to the error stream and exits with the code 1; used as a library, the error carries the same text
  properties:
    "message -> str": |
      Text of the error. It mirrors the constructor parameter.

---

Author: Goga
CreatedAt: 08/06/26
Description: |
  Settings of the service.
```

#### Usage Files

**`sententia/config/.usages/configuration.md`** — rewritten (replace the file on disk)

````markdown
# Application Configuration

How to create and read the configuration of the service. For the code that starts the service — the entry point of the
standalone service or a host that embeds Sententia as a library.

`SententiaConfig` holds every setting of the service. A configuration is checked when it is created: an invalid one
raises `SententiaConfigError` and is never handed to the service.

## Creating a Configuration

From the environment and the env file:

```python
from sententia.config import SententiaConfig

config = SententiaConfig()
```

With the env file and the overrides of the command line:

```python
config = SententiaConfig(
    env_file=result.env_file,
    cli_overrides={
        "data_dir": result.data_dir,
        "index_path": result.index_path,
        "llm_protocol": result.llm_protocol,
        "llm_url": result.llm_url,
        "llm_model": result.llm_model,
        "llm_token": result.llm_token,
        "mcp": result.mcp,
        "host": result.host,
        "port": result.port,
    },
)
```

| Argument        | Meaning                                                                                    |
|-----------------|--------------------------------------------------------------------------------------------|
| `env_file`      | Path to the env file. `None` — the file `.env` of the working directory, when it exists    |
| `cli_overrides` | Values by field name. Pass only the values that are set — any other value falls back to the next source |

Resolution priority: command-line overrides > environment variables > env file > built-in defaults.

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
| `SENTENTIA_PASSAGE_PREFIX`      | `passage_prefix`        | `"passage: "`                               | The trailing space is part of the value            |
| `SENTENTIA_QUERY_PREFIX`        | `query_prefix`          | `"query: "`                                 | The trailing space is part of the value            |
| `SENTENTIA_EXCLUDE_DIR_SUFFIXES`| `exclude_dir_suffixes`  | empty                                      | Comma-separated                                    |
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

A value that is not set falls back to the next source; an empty value counts as not set.

## Invalid Configuration

Every failure is reported at once — one line per failure, in the order of the settings:

```
SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)
SENTENTIA_LLM_PROTOCOL: 'gpt' — expected one of: openai, anthropic, ollama
SENTENTIA_LLM_TOKEN: required for anthropic — expected an API key
SENTENTIA_CHUNK_OVERLAP: 700 — expected a value less than the chunk size
```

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

- The default file is `.env` in the working directory; it may be absent.
- A file given by `--env-file` must exist and be readable, and every line of it must parse:
  `/data/.env: line 12 cannot be parsed — expected NAME=value lines`.
- The file is read as written: `${NAME}` is not substituted into a value.
- A value of several lines — the prompt template, for example — is written in quotes.

## Unknown Variables

A name with the prefix that is not a setting does not stop the service. The configuration collects them:

```python
if config.unknown_variables:
    logger.warning("unknown settings variables", extra={"variables": config.unknown_variables})
```

The warning is written after the logging configuration is applied, so that it has the form of the service.
````

### 3. Cell: `sententia/cli` — modified

#### Change Summary

- **Imports:** unchanged
- **Usages:** unchanged
- **Types added:** none
- **Types removed:** none
- **Types changed:** `ParseCliResult` — property added `data_dir -> str | None`; property added `llm_model -> str | None`; property added `llm_protocol -> str | None`; property added `llm_url -> str | None`; property removed `data_dir -> str`; property removed `llm_model -> str`; property removed `llm_protocol -> str`; property removed `llm_url -> str`; property annotation changed `env_file -> str | None`; property annotation changed `host -> str | None`; property annotation changed `index_path -> str | None`; property annotation changed `llm_token -> str | None`; property annotation changed `mcp -> bool | None`; property annotation changed `port -> int | None`; annotations rewritten | `parse_cli_args` — annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** rewritten: `cli.md`

#### Location Files

- `cli.py`: `ParseCliResult()`, `parse_cli_args(argv: list[str] | None = None) -> result:ParseCliResult`

#### CODEMANIFEST

Path: `sententia/cli/CODEMANIFEST`

```yaml
Usages:
  conventions: .goga/usages/conventions.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell reads the command line of the service. Every argument is an optional override of a setting — nothing on the command line is mandatory.
  The command line is one source of values; the settings themselves and their checks belong to the configuration.

---

"ParseCliResult()":
  location: cli.py
  annotations: |
    Values given on the command line.

    A value that is None was not given and overrides nothing.
  properties:
    "data_dir -> str | None": |
      Path to the directory with the Markdown files.
    "env_file -> str | None": |
      Path to the env file. When None, the default env file is read.
    "index_path -> str | None": |
      Path to the file of the persisted index. When None, the setting decides between a persisted and an in-memory index.
    "llm_protocol -> str | None": |
      Protocol of the LLM provider: "openai", "anthropic", or "ollama".
    "llm_url -> str | None": |
      Base URL of the LLM API endpoint.
    "llm_model -> str | None": |
      LLM model identifier.
    "llm_token -> str | None": |
      API key. When None, the key comes from the environment or the env file.
    "mcp -> bool | None": |
      MCP Server mode flag. When None, the setting decides the mode.
    "host -> str | None": |
      Server bind address. When None, the setting decides.
    "port -> int | None": |
      Server port. When None, the setting decides.

"parse_cli_args(argv: list[str] | None = None) -> result:ParseCliResult":
  location: cli.py
  annotations: |
    Read the command line into overrides of the settings.

    `argv`: argument list. When None, the routine reads sys.argv.
    `result`: the values that were given; every other value is None.

    Algorithm:
    1. Read the positional directory and the options
    2. Fill `result` with the values that were given
    3. Report the result

    Options:
      data_dir — path to the directory with the Markdown files
      --env-file — path to the env configuration file
      --index-path — path to the file of the persisted index
      --llm-protocol — LLM provider type: openai, anthropic, ollama
      --llm-url — base URL of the LLM API
      --llm-model — model identifier
      --llm-token — API key
      --mcp — run as an MCP server
      --host — server bind address
      --port — server port

    Requirements:
    - Without arguments the result is valid and every value is None
    - A mistake on the command line — an unknown option, a value of a wrong type, a protocol outside the allowed ones — is reported by the parser and ends the program with the code 2
    - No option exists for any other setting

    Apply `conventions` for code and tests.

---

Author: Goga
CreatedAt: 08/06/26
Description: |
  Command line of the service.
```

#### Usage Files

**`sententia/cli/.usages/cli.md`** — rewritten (replace the file on disk)

````markdown
# CLI Arguments

How the command line of the service is read. For the code that starts the standalone service and for anyone who runs
it from a terminal.

Every argument is optional: the service starts without arguments when the required settings come from the environment
or the env file. An argument that is given overrides the other sources. No flag exists for any other setting — those
come from `SENTENTIA_*` variables or the env file.

## Parsing

```python
from sententia.cli import parse_cli_args

result = parse_cli_args()           # reads sys.argv
result = parse_cli_args(["--mcp"])  # reads the provided list
```

## Result — ParseCliResult

| Property       | Type           | Given by        | Meaning when None                       |
|----------------|----------------|-----------------|----------------------------------------|
| `data_dir`     | `str \| None`  | positional      | The setting decides                     |
| `env_file`     | `str \| None`  | `--env-file`    | The default env file `.env` is read     |
| `index_path`   | `str \| None`  | `--index-path`  | The setting decides                     |
| `llm_protocol` | `str \| None`  | `--llm-protocol`| The setting decides                     |
| `llm_url`      | `str \| None`  | `--llm-url`     | The setting decides                     |
| `llm_model`    | `str \| None`  | `--llm-model`   | The setting decides                     |
| `llm_token`    | `str \| None`  | `--llm-token`   | The environment or the env file is read |
| `mcp`          | `bool \| None` | `--mcp`         | The setting decides                     |
| `host`         | `str \| None`  | `--host`        | The setting decides                     |
| `port`         | `int \| None`  | `--port`        | The setting decides                     |

## Arguments

| Argument         | Kind       | Values                          |
|------------------|------------|---------------------------------|
| `data_dir`       | positional | path to the directory with the files |
| `--env-file`     | option     | path to the env file            |
| `--index-path`   | option     | path to the index file          |
| `--llm-protocol` | option     | `openai`, `anthropic`, `ollama` |
| `--llm-url`      | option     | base URL of the LLM API         |
| `--llm-model`    | option     | model identifier                |
| `--llm-token`    | option     | API key                         |
| `--mcp`          | flag       | run as an MCP server            |
| `--host`         | option     | bind address                    |
| `--port`         | option     | port number                     |

## Handing the Values to the Configuration

The result goes to the configuration as overrides. A value that is None is ignored there — it never overrides the
environment or the env file:

```python
from sententia.config import SententiaConfig

config = SententiaConfig(
    env_file=result.env_file,
    cli_overrides={
        "data_dir": result.data_dir,
        "index_path": result.index_path,
        "llm_protocol": result.llm_protocol,
        "llm_url": result.llm_url,
        "llm_model": result.llm_model,
        "llm_token": result.llm_token,
        "mcp": result.mcp,
        "host": result.host,
        "port": result.port,
    },
)
```

## Mistakes on the Command Line

An unknown option, a value of a wrong type or a protocol outside the allowed ones is reported by the parser, and the
program ends with the code 2. A setting that is missing or invalid is reported by the configuration instead — with the
code 1.

## Running

```bash
sententia                        # everything comes from .env
sententia --mcp                  # MCP server instead of the REST API
sententia /data/docs --port 9000 # two overrides
```
````

### 4. Cell: `sententia/endpoints` — modified

#### Change Summary

- **Imports:** unchanged
- **Usages:** added: `mcp`, `pydantic`
- **Types added:** `ToolHints`
- **Types removed:** none
- **Types changed:** `MCPTool` — property added `annotations -> ToolHints`; property added `title -> str`; property annotation changed `description -> str`; property annotation changed `name -> str`; method added `expected_failure(error: Exception) -> text:str | None`; method annotation changed `execute() -> result:Any`; annotations rewritten | `RESTResource` — property annotation changed `url_rule -> str`; method annotation changed `delete() -> response:Any`; method annotation changed `get() -> response:Any`; method annotation changed `post() -> response:Any`; method annotation changed `put() -> response:Any`; annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** rewritten: `tool.md`; unchanged: `resource.md`

#### Location Files

- `mcp.py`: `MCPTool()`, `ToolHints()`
- `rest.py`: `RESTResource()`

#### CODEMANIFEST

Path: `sententia/endpoints/CODEMANIFEST`

```yaml
Usages:
  conventions: .goga/usages/conventions.md
  pydantic: .goga/usages/cooks/pydantic.md
  mcp: .goga/usages/cooks/mcp.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell defines what an endpoint of the service is: the base contract of a REST resource and of an MCP tool, and the hints of a tool.
  An endpoint is the boundary of a protocol: it translates a request into a call of the service, and a failure into the form the protocol has for it.
  Apply `pydantic` for the data model of this cell.
  Apply `mcp` for what an MCP server does with the metadata and the failures of a tool.

---

"RESTResource()":
  location: rest.py
  annotations: |
    Base contract of a REST resource. A concrete resource is its specialization for one route.

    Requirements:
    - The methods default to raising NotImplementedError("Method Not Allowed")
    - The URL route pattern is abstract — the specializing resource defines it
    - The specializing resource overrides only the HTTP methods it supports, with concrete parameters

    Apply `conventions` for code and tests.
  properties:
    "url_rule -> str": |
      Abstract. URL route pattern of the resource.
  methods:
    "get() -> response:Any": |
      Handles HTTP GET requests. The default raises NotImplementedError("Method Not Allowed").
      The specializing resource overrides it with concrete parameters and return type.
    "post() -> response:Any": |
      Handles HTTP POST requests. The default raises NotImplementedError("Method Not Allowed").
      The specializing resource overrides it with concrete parameters and return type.
    "put() -> response:Any": |
      Handles HTTP PUT requests. The default raises NotImplementedError("Method Not Allowed").
      The specializing resource overrides it with concrete parameters and return type.
    "delete() -> response:Any": |
      Handles HTTP DELETE requests. The default raises NotImplementedError("Method Not Allowed").
      The specializing resource overrides it with concrete parameters and return type.

"MCPTool()":
  location: mcp.py
  annotations: |
    Base contract of an MCP tool. A concrete tool is its specialization.

    A tool fails in one of two ways:
    - An expected failure — one of the conditions the tool anticipates — is described by the declaration of expected failures and reaches the model with its text
    - Any other failure stays an ordinary exception: its text stays on the server and goes to the log

    Requirements:
    - The name, the description and the execution of the tool are abstract — the specializing tool defines them
    - A tool contains no business logic: it translates the call and the result

    Apply `mcp` for the two ways a failure of a tool reaches a model.
    Apply `conventions` for code and tests.
  properties:
    "name -> str": |
      Abstract. Name of the tool for the registration on the MCP server.
    "description -> str": |
      Abstract. Description of the tool for MCP clients.
    "title -> str": |
      Title of the tool shown to MCP clients. It equals the name of the tool unless the specializing tool defines another title.
    "annotations -> ToolHints": |
      Hints that tell a client what the tool does to its environment.
      The default is a tool that only reads, can be repeated without effect and knows no world outside the knowledge base; a specializing tool with another behaviour defines its own hints.
  methods:
    "execute() -> result:Any": |
      Executes the tool. The default raises NotImplementedError.
      The specializing tool overrides it with concrete parameters and return type.
    "expected_failure(error: Exception) -> text:str | None": |
      Tells an expected failure of the tool from an unexpected one.

      `error`: the failure raised when the tool is executed.
      `text`: what the model receives when the failure is expected — clear enough to react to; None when the failure is not expected.

      The default is None: a tool that defines no expected failures has none.
      The expected failures of a tool form a closed set.

"ToolHints()":
  location: mcp.py
  annotations: |
    Hints about a tool for an MCP client.

    Apply `pydantic` for the model.
  properties:
    "read_only -> bool": |
      The tool does not modify its environment.
    "idempotent -> bool": |
      A repeated call with the same arguments has no additional effect.
    "open_world -> bool": |
      The tool may interact with entities outside the knowledge base.

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  Base contracts of the endpoints of the service.
```

#### Usage Files

**`sententia/endpoints/.usages/resource.md`** — unchanged (keep as it is)


**`sententia/endpoints/.usages/tool.md`** — rewritten (replace the file on disk)

````markdown
# MCPTool — Abstract Base for MCP Tools

## Purpose

`MCPTool` is the abstract base class of the MCP tools of the service. A concrete tool is its specialization: it names
itself, describes itself and executes one operation. For the code that adds a tool to the MCP server.

## Usage

Subclass `MCPTool` and define the three abstract members:

```python
from sententia.endpoints import MCPTool


class SearchTool(MCPTool):
    @property
    def name(self) -> str:
        return "search"

    @property
    def description(self) -> str:
        return "Search for relevant documents"

    def execute(self, query: str, top: int = 10) -> list[str]:
        return ["result"]
```

## Metadata

| Member        | Default                                                        | Define your own when                               |
|---------------|----------------------------------------------------------------|----------------------------------------------------|
| `title`       | Equal to `name`                                                | The title shown to the client has to differ        |
| `annotations` | `ToolHints(read_only=True, idempotent=True, open_world=False)` | The tool changes something or reaches outside      |

The hints say that a tool only reads, can be repeated without effect and knows no world outside the knowledge base.
Every tool of Sententia is such a tool.

## Expected Failures

A failure the tool anticipates reaches the model with its text; any other failure stays private. Declare the expected
failures by overriding `expected_failure`:

```python
class FilesTool(MCPTool):
    ...

    def execute(self, path: str) -> FilesToolResult:
        return self.storage.read_file(path)  # may raise FileNotFoundError or PermissionError

    def expected_failure(self, error: Exception) -> str | None:
        match error:
            case FileNotFoundError():
                return "File not found"
            case PermissionError():
                return "Access denied"
        return None
```

| The tool raises in `execute`               | The model receives                                      | The server log                |
|--------------------------------------------|---------------------------------------------------------|-------------------------------|
| A failure named by `expected_failure`      | The text of the expected failure, as a tool error       | Nothing at ERROR              |
| Any other exception                        | A generic tool error without details                    | The failure with a traceback  |

Keep the set of expected failures closed. `execute` raises ordinary exceptions — the application container turns an
expected failure into a tool error of the protocol when it registers the tool. The tool itself uses no type of the
MCP SDK.

## Registration

The tool is handed to the application container, which registers it with its name, description, title and hints:

```python
app = SententiaApp()
app.add_mcp_tool(FilesTool(storage))
```

## Rules

- The base implementation of `execute` raises `NotImplementedError`
- `name` and `description` are required — the identifier of the tool and its description for MCP clients
- The type annotations of `execute` are kept: the MCP SDK derives the schema of the parameters from them
- A tool contains no business logic — it translates the call and the result
````

### 5. Cell: `sententia/storage` — modified

#### Change Summary

- **Imports:** unchanged
- **Usages:** unchanged
- **Types added:** none
- **Types removed:** none
- **Types changed:** `Storage` — declaration `Storage(directory_path: str)` → `Storage(directory_path: str, exclude_dir_suffixes: list[str] | None = None)`; property added `exclude_dir_suffixes -> list[str]`; method added `list_files() -> files:list[str]`; method added `read_bytes(file_path: str) -> data:bytes`; method added `read_file(file_path: str) -> content:dict[str, str]`; method removed `list_files() -> files:list`; method removed `read_file(file_path: str) -> content:dict`; annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** rewritten: `reading.md`

#### Location Files

- `storage.py`: `Storage(directory_path: str, exclude_dir_suffixes: list[str] | None = None)`

#### CODEMANIFEST

Path: `sententia/storage/CODEMANIFEST`

```yaml
Usages:
  conventions: .goga/usages/conventions.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell is the boundary of the knowledge base: it decides which files belong to the base and gives their content to the rest of the service.
  Every access to a file goes through this cell — for indexing and for reading on request of a client.

---

"Storage(directory_path: str, exclude_dir_suffixes: list[str] | None = None)":
  location: storage.py
  annotations: |
    Access to the Markdown files of one directory.

    `directory_path`: path to the root directory of the knowledge base.
    `exclude_dir_suffixes`: suffixes of directory names. None — no directory is excluded.

    Requirements:
    - A directory at any depth whose name ends with one of the suffixes does not belong to the knowledge base, with all of its content
    - A file is never matched by suffix: a name such as wiki.next.md is a regular file
    - Only files with the extension .md belong to the knowledge base
    - Text is read as UTF-8; the encoding is not detected
    - A directory reached through a symbolic link is not entered; a link to a file inside the root is a regular file, a link to a file outside the root is not found
    - A path never escapes the root directory
  properties:
    "exclude_dir_suffixes -> list[str]": |
      Suffixes of the excluded directory names. It mirrors the constructor parameter; an empty list excludes nothing.
  methods:
    "list_files() -> files:list[str]": |
      List the files of the knowledge base.

      `files`: relative paths of every file of the base, outside the excluded directories.

    "read_file(file_path: str) -> content:dict[str, str]": |
      Read one file as text.

      `file_path`: relative path to the file.
      `content`: the keys "text" and "source" — the text of the file and its relative path.

      Raises FileNotFoundError when the file is not in the knowledge base — missing, outside it or inside an excluded directory — and PermissionError when it cannot be read.
      A file whose bytes are not valid UTF-8 raises the error of the decoding.

    "read_bytes(file_path: str) -> data:bytes": |
      Read the raw bytes of one file — what identifies its content.

      `file_path`: relative path to the file.
      `data`: the bytes of the file.

      Raises the same errors as reading a file as text.

---

Author: Goga
CreatedAt: 07/05/26
Description: |
  Access to the files of the knowledge base.
```

#### Usage Files

**`sententia/storage/.usages/reading.md`** — rewritten (replace the file on disk)

````markdown
# Reading Files

How the service reaches the Markdown files of a knowledge base. For the code that indexes the files and for the code
that reads a file on request of a client.

## Creating a Storage

```python
from sententia.storage import Storage

storage = Storage("/data/markdown")
storage = Storage("/data/markdown", exclude_dir_suffixes=[".git", ".obsidian", ".next", ".prev"])
```

| Argument               | Meaning                                                                  |
|------------------------|--------------------------------------------------------------------------|
| `directory_path`       | Absolute path to the root directory of the knowledge base                |
| `exclude_dir_suffixes` | Suffixes of directory names; `None` or empty — no directory is excluded |

## The Knowledge Base

The knowledge base is every `.md` file under the root directory, outside the excluded directories.

- A directory at any depth whose name ends with one of the suffixes is excluded with all of its content:
  `notes/.obsidian/`, `site/.next/`.
- A file is never matched by suffix: `wiki.next.md` is a regular file.
- A directory reached through a symbolic link is not entered. A link to a `.md` file inside the root is a regular
  file; a link to a file outside the root is not found.
- Text is UTF-8; the encoding is not detected.

```python
storage.exclude_dir_suffixes
# [".git", ".obsidian", ".next", ".prev"]
```

## Listing Files

```python
files = storage.list_files()
# ["docs/auth.md", "docs/setup.md", "guide.md"]
```

Relative paths of every file of the knowledge base.

## Reading a File as Text

```python
content = storage.read_file("docs/auth.md")
# {"text": "# Authentication\n...", "source": "docs/auth.md"}
```

`file_path` is a relative path inside the root directory. The path may not escape the root.

| Situation                                                      | Result                            |
|----------------------------------------------------------------|-----------------------------------|
| The file is in the knowledge base and can be read              | `{"text": ..., "source": ...}`    |
| The file is missing, outside the root or in an excluded directory | `FileNotFoundError`            |
| The file cannot be read                                        | `PermissionError`                 |
| The bytes are not valid UTF-8                                  | `UnicodeDecodeError`              |

## Reading the Bytes of a File

```python
data = storage.read_bytes("docs/auth.md")
# b"# Authentication\n..."
```

The raw bytes identify the content of a file — a fingerprint of the knowledge base is computed from them. The errors
are those of `read_file`.

The cell never skips a file on its own: a caller that can go on without a file catches the error and decides.
````

### 6. Cell: `sententia/llm/provider` — modified

#### Change Summary

- **Imports:** unchanged
- **Usages:** added: `httpx`, `logging`
- **Types added:** `LLMProviderError`, `retry_after_seconds`
- **Types removed:** none
- **Types changed:** `Provider` — declaration `Provider(url: str, model: str, token: str | None = None)` → `Provider(url: str, model: str, token: str | None = None, timeout: float = 30.0, max_attempts: int = 3, max_tokens: int | None = None)`; property added `client -> Client`; property added `max_attempts -> int`; property added `max_tokens -> int | None`; property added `timeout -> float`; property annotation changed `model -> str`; property annotation changed `token -> str | None`; property annotation changed `url -> str`; method added `close() -> void:None`; method added `request(prompt: str, timeout: float) -> answer:str`; method annotation changed `generate(prompt: str) -> answer:str`; annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** new: `implementing.md`

#### Location Files

- `errors.py`: `LLMProviderError(message: str, retryable: bool = False, retry_after: float | None = None)`
- `provider.py`: `Provider(url: str, model: str, token: str | None = None, timeout: float = 30.0, max_attempts: int = 3, max_tokens: int | None = None)`
- `retry.py`: `retry_after_seconds(response: Any) -> seconds:float | None)`

#### CODEMANIFEST

Path: `sententia/llm/provider/CODEMANIFEST`

```yaml
Usages:
  conventions: .goga/usages/conventions.md
  httpx: .goga/usages/cooks/httpx.md
  logging: .goga/usages/cooks/logging.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell defines how the service talks to an LLM API: one operation for the caller and the rules every provider keeps — reused connections, a bounded number of attempts, a limit on parallel requests.
  A concrete provider is a specialization of `Provider`; it contributes one attempt against its API.
  Apply `httpx` for the client the providers share, the timeout of a request and the classes of its failures.
  Apply `logging` for the records of repeated attempts.

---

"Provider(url: str, model: str, token: str | None = None, timeout: float = 30.0, max_attempts: int = 3, max_tokens: int | None = None)":
  location: provider.py
  annotations: |
    Base LLM provider — the contract of every provider and the behaviour they share.

    `url`: base URL of the API of the provider, without the version of the path.
    `model`: identifier of the model.
    `token`: key of the API. None — no authentication.
    `timeout`: seconds the service waits for one answer of the API; greater than 0.
    `max_attempts`: maximum number of attempts of one request; 1 or greater.
    `max_tokens`: maximum number of tokens of the answer. None — the default of the provider.

    Algorithm:
    1. Keep the parameters of the provider
    2. Open one connection pool that serves every request of the provider

    Requirements:
    - Connections are reused between requests; none is opened per request
    - One provider serves several requests at once

    Apply `httpx` for the connection pool.
  properties:
    "url -> str": |
      Base URL of the API. It mirrors the constructor parameter.
    "model -> str": |
      Identifier of the model. It mirrors the constructor parameter.
    "token -> str | None": |
      Key of the API. It mirrors the constructor parameter. A secret — it never appears in a log record.
    "timeout -> float": |
      Seconds the service waits for one answer. It mirrors the constructor parameter.
    "max_attempts -> int": |
      Maximum number of attempts of one request. It mirrors the constructor parameter.
    "max_tokens -> int | None": |
      Maximum number of tokens of the answer. It mirrors the constructor parameter.
    "client -> Client":
      Connection pool of the provider, shared by every request and read-only; a specializing provider sends its request through it.
  methods:
    "generate(prompt: str) -> answer:str": |
      Produce the answer of the LLM to one prompt.

      `prompt`: complete text of the request to the model.
      `answer`: text the model generated.

      Algorithm:
      1. Take one of the places reserved for LLM requests; when none is free, fail at once as after the last attempt
      2. Start the time budget of the request on a monotonic clock — the larger of sixty seconds and the timeout of the provider
      3. While attempts remain and time remains:
         a. Ask for one attempt with the time that is left for it, at most the timeout of the provider
         b. On a failure that can be repeated: write one warning with the number of the attempt, wait the pause, try again — the pause grows from one attempt to the next up to thirty seconds, and a wait asked by the API is honoured inside the time that remains
         c. On any other failure: fail with it at once
      4. Give the place back, whatever the outcome
      5. On success report the answer; when the attempts or the time are used up, fail with `LLMProviderError` and the message "LLM unavailable"

      Requirements:
      - At most eight LLM requests of the process run at the same time, all providers together
      - A request never holds its place longer than its time budget
      - A timeout is not repeated; a status 429, a status of the 5xx family and a failed connection are
      - Every repeated attempt is one warning; the token appears in no record

      Apply `logging` for the warning of a repeated attempt.

    "request(prompt: str, timeout: float) -> answer:str": |
      One attempt against the API of the provider. Abstract — the specializing provider implements it.

      `prompt`: complete text of the request to the model.
      `timeout`: seconds this attempt may take in all.
      `answer`: text the model generated.

      Requirements:
      - A success reports the answer
      - A failure that can be repeated — a status 429, a status of the 5xx family, a failed connection — is reported as a repeatable `LLMProviderError`
      - A timeout and every other failure are reported as an `LLMProviderError` that is not repeatable
      - The token limit of the provider is sent when it is set, in the form the API knows
      - One call is one attempt: the decision to try again is not made here

      Apply `httpx` for the request, the timeout and the classes of the failures.

    "close() -> void:None": |
      Close the connection pool of the provider.

      Requirements:
      - After the call the provider holds no open connection
      - The call can be repeated without harm

"LLMProviderError(message: str, retryable: bool = False, retry_after: float | None = None)":
  location: errors.py
  annotations: |
    Failure of a request to an LLM.

    `message`: what failed, in a text for the operator — never the token.
    `retryable`: True when the same request can succeed on another attempt — the API answered 429 or 5xx, or the connection failed.
    `retry_after`: seconds the API asked to wait, when it did; None when it did not.

    Requirements:
    - A failure that leaves the provider after the last attempt, or a request that got no place, carries the message "LLM unavailable" and is not repeatable
  properties:
    "message -> str": |
      Text of the failure. It mirrors the constructor parameter.
    "retryable -> bool": |
      Whether the request can be repeated. It mirrors the constructor parameter.
    "retry_after -> float | None": |
      Seconds to wait, when the API asked for a pause. It mirrors the constructor parameter.

"retry_after_seconds(response: Any) -> seconds:float | None":
  location: retry.py
  annotations: |
    Seconds the API asks to wait before the next attempt.

    `response`: the answer of the API to one attempt.
    `seconds`: a number of seconds; None when the API asks for no wait.

    Algorithm:
    1. Read the header Retry-After of `response`
    2. A number is taken as seconds; an HTTP-date is taken as the seconds until that date
    3. Without the header, or with a value of neither form, report None

    Apply `httpx` for the header and its two forms.

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  Conversation with an LLM API.
```

#### Usage Files

**`sententia/llm/provider/.usages/implementing.md`** — new (create)

````markdown
# Implementing a Provider

How the base `Provider` becomes the provider of one LLM API. For the code of a concrete provider — a cell that
specializes `Provider`.

The base owns everything the providers share: the connection pool, the places for parallel requests, the time budget,
the attempts and the pauses. A concrete provider contributes one thing — `request`, a single attempt against its API.

## What the Base Does

`generate` is written once, in the base. For every call it:

1. Takes one of eight places. A call that gets none fails at once with `LLMProviderError("LLM unavailable")`.
2. Starts a time budget on a monotonic clock — the larger of sixty seconds and `timeout`.
3. Calls `request` at most `max_attempts` times, and only while time remains.
4. After a repeatable failure writes one warning and waits — half a second, then a second, and so on up to thirty
   seconds, or the wait the API asks for inside the time that remains.
5. Gives the place back, whatever the outcome.

A timeout is not repeated. A status 429, a status 5xx and a failed connection are.

## What to Implement

Override `request`. Send the request through the connection pool of the base — `self.client` — with the `timeout` you
received:

```python
from httpx import NetworkError, RemoteProtocolError, TimeoutException

from sententia.llm.provider import LLMProviderError, Provider


class MyProvider(Provider):
    def request(self, prompt: str, timeout: float) -> str:
        try:
            response = self.client.post("/v1/chat/completions", json=self.payload(prompt), timeout=timeout)
        except TimeoutException as error:  # a timeout is not repeated
            raise LLMProviderError("the API did not answer in time") from error
        except (NetworkError, RemoteProtocolError) as error:  # a connection failure is repeated
            raise LLMProviderError("the API cannot be reached", retryable=True) from error

        if response.status_code == 429 or response.is_server_error:  # repeated
            raise LLMProviderError(f"status {response.status_code}", retryable=True, retry_after=retry_after_seconds(response))
        if not response.is_success:  # any other status ends the request
            raise LLMProviderError(f"status {response.status_code}")

        return response.json()["choices"][0]["message"]["content"]
```

`retry_after_seconds` of the base cell reads the `Retry-After` header of the response — a number of seconds or an HTTP-date — and
gives `None` when the header is absent.

## Rules

- Do not repeat inside `request`: one call is one attempt; the base decides whether to try again.
- Use the `timeout` you receive, never the configured one — an attempt never outlives the budget of its request.
- Send `max_tokens` only when it is set.
- Never log the token. Request and response details are logged at DEBUG, without the headers that carry the key.
- Call `close()` when a provider is no longer needed — it closes the pool shared by every request of the provider.

## Calling a Provider

A caller sees one operation:

```python
answer = provider.generate("Your prompt")
```

It returns the text of the model or raises `LLMProviderError` — with the message `LLM unavailable` when the API stayed
unreachable or the request got no place.
````

### 7. Cell: `sententia/llm/anthropic` — modified

#### Change Summary

- **Imports:** `sententia/llm/provider` — Types added: `LLMProviderError`, `retry_after_seconds`; Usages added: `implementing`
- **Usages:** added: `httpx`, `logging`
- **Types added:** none
- **Types removed:** none
- **Types changed:** `AnthropicProvider` — declaration `Provider::AnthropicProvider(url: str, model: str, token: str | None = None)` → `Provider::AnthropicProvider(url: str, model: str, token: str | None = None, timeout: float = 30.0, max_attempts: int = 3, max_tokens: int | None = None)`; method added `request(prompt: str, timeout: float) -> answer:str`; method removed `generate(prompt: str) -> answer:str`; annotations rewritten
- **Global annotations:** rewritten
- **Footer:** unchanged
- **Usage files:** none in this cell

#### Location Files

- `provider.py`: `Provider::AnthropicProvider(url: str, model: str, token: str | None = None, timeout: float = 30.0, max_attempts: int = 3, max_tokens: int | None = None)`

#### CODEMANIFEST

Path: `sententia/llm/anthropic/CODEMANIFEST`

```yaml
Imports:
  - Types:
      - Provider
      - LLMProviderError
      - retry_after_seconds
    Usages:
      - implementing
    From: sententia/llm/provider

Usages:
  conventions: .goga/usages/conventions.md
  anthropic_api: .goga/usages/cooks/anthropic_api.md
  httpx: .goga/usages/cooks/httpx.md
  logging: .goga/usages/cooks/logging.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell is the LLM provider for Anthropic Claude.
  The behaviour every provider shares belongs to `Provider`; this cell adds one attempt against the Messages API.
  Apply `implementing` for the part a provider contributes to `Provider`.
  Apply `anthropic_api` for the Messages API and the form of its answer.
  Apply `httpx` for the request and the classes of its failures.
  Apply `logging` for the records of the request.

---

"Provider::AnthropicProvider(url: str, model: str, token: str | None = None, timeout: float = 30.0, max_attempts: int = 3, max_tokens: int | None = None)":
  location: provider.py
  annotations: |
    LLM provider for Anthropic Claude.

    `url`: base URL of the API, without the version of the path.
    `model`: identifier of the model.
    `token`: key of the API. It is required for authentication — a missing key is reported when the configuration is created.
    `timeout`: seconds the service waits for one answer of the API.
    `max_attempts`: maximum number of attempts of one request.
    `max_tokens`: maximum number of tokens of the answer. None — 4096.

    Requirements:
    - The token is a secret: it appears in no log record
    - The operation that answers, the places, the time budget and the attempts come from `Provider` unchanged

    Apply `implementing` for what this provider adds to `Provider`.
  methods:
    "request(prompt: str, timeout: float) -> answer:str": |
      One attempt against the Messages API.

      `prompt`: complete text of the request to the model.
      `timeout`: seconds this attempt may take in all.
      `answer`: text the model generated.

      Algorithm:
      1. Ask the model for one message with `prompt`, the model of the provider and the token limit
      2. Read the text of the answer from the response

      Requirements:
      - Every failure is reported as `LLMProviderError`; the kind of the failure decides whether it can be repeated
      - A wait the API asks for is read from the response with `retry_after_seconds` and carried by the failure
      - The token limit sent to the API is the limit of the provider, or 4096 when it is not set

      Apply `anthropic_api` for the endpoint, the headers, the body and the reading of the answer.
      Apply `httpx` for the request and the classes of the failures.
      Apply `logging` for the details of the request and the response at DEBUG — without the headers that carry the key.

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  LLM provider for Anthropic Claude.
```

#### Usage Files

No usage files in this cell.
### 8. Cell: `sententia/llm/openai` — modified

#### Change Summary

- **Imports:** `sententia/llm/provider` — Types added: `LLMProviderError`, `retry_after_seconds`; Usages added: `implementing`
- **Usages:** added: `httpx`, `logging`
- **Types added:** none
- **Types removed:** none
- **Types changed:** `OpenaiProvider` — declaration `Provider::OpenaiProvider(url: str, model: str, token: str | None = None)` → `Provider::OpenaiProvider(url: str, model: str, token: str | None = None, timeout: float = 30.0, max_attempts: int = 3, max_tokens: int | None = None)`; method added `request(prompt: str, timeout: float) -> answer:str`; method removed `generate(prompt: str) -> answer:str`; annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** none in this cell

#### Location Files

- `provider.py`: `Provider::OpenaiProvider(url: str, model: str, token: str | None = None, timeout: float = 30.0, max_attempts: int = 3, max_tokens: int | None = None)`

#### CODEMANIFEST

Path: `sententia/llm/openai/CODEMANIFEST`

```yaml
Imports:
  - Types:
      - Provider
      - LLMProviderError
      - retry_after_seconds
    Usages:
      - implementing
    From: sententia/llm/provider

Usages:
  conventions: .goga/usages/conventions.md
  openai_api: .goga/usages/cooks/openai_api.md
  ollama_api: .goga/usages/cooks/ollama_api.md
  httpx: .goga/usages/cooks/httpx.md
  logging: .goga/usages/cooks/logging.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell is the LLM provider for OpenAI and for Ollama — one API, with and without authentication.
  The behaviour every provider shares belongs to `Provider`; this cell adds one attempt against the chat completions API.
  Apply `implementing` for the part a provider contributes to `Provider`.
  Apply `openai_api` for the chat completions API with authentication.
  Apply `ollama_api` for the same API without authentication.
  Apply `httpx` for the request and the classes of its failures.
  Apply `logging` for the records of the request.

---

"Provider::OpenaiProvider(url: str, model: str, token: str | None = None, timeout: float = 30.0, max_attempts: int = 3, max_tokens: int | None = None)":
  location: provider.py
  annotations: |
    LLM provider for OpenAI and Ollama.

    `url`: base URL of the API, without the version of the path.
    `model`: identifier of the model.
    `token`: key of the API. None — no authentication: the provider talks to Ollama.
    `timeout`: seconds the service waits for one answer of the API.
    `max_attempts`: maximum number of attempts of one request.
    `max_tokens`: maximum number of tokens of the answer. None — no limit is sent.

    Requirements:
    - The token is a secret: it appears in no log record
    - The operation that answers, the places, the time budget and the attempts come from `Provider` unchanged

    Apply `implementing` for what this provider adds to `Provider`.
  methods:
    "request(prompt: str, timeout: float) -> answer:str": |
      One attempt against the chat completions API.

      `prompt`: complete text of the request to the model.
      `timeout`: seconds this attempt may take in all.
      `answer`: text the model generated.

      Algorithm:
      1. Ask the model for one chat completion with `prompt` and the model of the provider, and with the token limit when it is set
      2. Authenticate with the key of the provider when it is given
      3. Read the text of the answer from the response

      Requirements:
      - Every failure is reported as `LLMProviderError`; the kind of the failure decides whether it can be repeated
      - A wait the API asks for is read from the response with `retry_after_seconds` and carried by the failure
      - Without a token no authentication is sent

      Apply `openai_api` for the endpoint, the body and the reading of the answer.
      Apply `ollama_api` for the call without authentication.
      Apply `httpx` for the request and the classes of the failures.
      Apply `logging` for the details of the request and the response at DEBUG — without the header that carries the key.

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  LLM provider for OpenAI and Ollama.
```

#### Usage Files

No usage files in this cell.
### 9. Cell: `sententia/llm` — modified

#### Change Summary

- **Imports:** unchanged
- **Usages:** unchanged
- **Types added:** none
- **Types removed:** none
- **Types changed:** none
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** rewritten: `anthropic_provider.md`, `llm_generating.md`, `openai_provider.md`

#### Location Files

- `None`: `->OpenaiProvider`, `->AnthropicProvider`

#### CODEMANIFEST

Path: `sententia/llm/CODEMANIFEST`

```yaml
Imports:
  - Types:
      - OpenaiProvider
    From: sententia/llm/openai
  - Types:
      - AnthropicProvider
    From: sententia/llm/anthropic

Usages:
  conventions: .goga/usages/conventions.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell is the facade of the LLM providers: it gives the consumer the two providers of the service.
  The provider for the protocols openai and ollama is `OpenaiProvider`; the provider for the protocol anthropic is `AnthropicProvider`.

---

->OpenaiProvider: {}
->AnthropicProvider: {}

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  Access to the LLM providers of the service.
```

#### Usage Files

**`sententia/llm/.usages/anthropic_provider.md`** — rewritten (replace the file on disk)

````markdown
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
````

**`sententia/llm/.usages/llm_generating.md`** — rewritten (replace the file on disk)

````markdown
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
````

**`sententia/llm/.usages/openai_provider.md`** — rewritten (replace the file on disk)

````markdown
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
````

### 10. Cell: `sententia/index` — modified

#### Change Summary

- **Imports:** unchanged
- **Usages:** added: `logging`, `pydantic`
- **Types added:** `IndexBuildError`, `IndexSettings`
- **Types removed:** none
- **Types changed:** `Index` — declaration `Index(storage: Storage, index_path: str | None = None, default_top: int = 10)` → `Index(storage: Storage, index_path: str | None = None, default_top: int = 10, settings: IndexSettings | None = None)`; method added `health() -> report:dict[str, Any]`; method added `index_directory() -> index_info:dict[str, int]`; method added `is_stale() -> stale:bool`; method added `refresh() -> rebuilt:bool`; method added `save() -> void:None`; method added `search(query: str, top: int | None = None) -> results:list[dict[str, Any]]`; method removed `index_directory() -> index_info:dict`; method removed `save() -> void:none`; method removed `search(query: str, top: int | None = None) -> results:list`; method annotation changed `load() -> loaded:bool`; annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** new: `index_file.md`; rewritten: `indexing.md`, `searching.md`

#### Location Files

- `errors.py`: `IndexBuildError(message: str)`
- `indexer.py`: `Index(storage: Storage, index_path: str | None = None, default_top: int = 10, settings: IndexSettings | None = None)`
- `settings.py`: `IndexSettings()`

#### CODEMANIFEST

Path: `sententia/index/CODEMANIFEST`

```yaml
Imports:
  - Types:
      - Storage
    Usages:
      - reading
    From: sententia/storage

Usages:
  conventions: .goga/usages/conventions.md
  faiss: .goga/usages/cooks/faiss.md
  sentence_transformers: .goga/usages/cooks/sentence_transformers.md
  text_splitting: .goga/usages/cooks/text_splitting.md
  pydantic: .goga/usages/cooks/pydantic.md
  logging: .goga/usages/cooks/logging.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell keeps the index in use actual: it builds the index from the files of the knowledge base, decides whether a persisted one may be used, replaces it while requests are served, and saves it in one file.
  The index in use is never modified. A rebuild makes a new index, and the new one replaces the old in a single step — a request works with either the previous or the new index, never with a mixture.
  The identity of an index is the content of the files it was built from, the settings it was built with, and the version of the format and of the cleaning of the text. An index is stale when its identity no longer matches the knowledge base.
  The service fails fast at the start and keeps running afterwards: a failure at the start stops the service with a clear error; a failure while the service runs is logged, and the index in use stays available.

  Indexing pipeline:
  1. Take the files of the knowledge base and the bytes of each one
  2. Clean the text of the Markdown markup — the fence lines of code blocks go, and their content stays when the setting asks for it
  3. Split the cleaned text into overlapping chunks
  4. Put the passage prefix before every chunk
  5. Embed the chunks and normalize the vectors
  6. Collect the vectors in one vector index

  Rules of a build:
  - A file that cannot be read or decoded is skipped; one warning names the file and the reason
  - The embedding model serves one request at a time: a build embeds the chunks batch by batch and gives the model free between the batches
  - A build that replaces a non-empty index with an empty one is reported as a warning

  Apply `reading` for the files of the knowledge base.
  Apply `faiss` for the vector index and the single file it lives in.
  Apply `sentence_transformers` for the embedding model and the prefixes.
  Apply `text_splitting` for the chunks.
  Apply `pydantic` for the settings model.
  Apply `logging` for the records of the cell.

---

"IndexSettings()":
  location: settings.py
  annotations: |
    Parameters of indexing. Together with the content of the files they form the identity of an index — a changed parameter means a new index.

    Requirements:
    - The chunk size is greater than zero; the overlap is not negative and less than the chunk size
    - Settings that break these rules are rejected when they are created
    - The defaults are the parameters of the service: the model intfloat/multilingual-e5-base, chunks of 600 characters with an overlap of 60, the prefixes passage: and query:, code blocks indexed

    Apply `pydantic` for the model.
  properties:
    "embedder_model -> str": |
      Name of the embedding model on the Hugging Face Hub, or a local path.
    "chunk_size -> int": |
      Number of characters of a chunk.
    "chunk_overlap -> int": |
      Number of characters two neighbouring chunks share.
    "passage_prefix -> str": |
      Text put before every indexed chunk.
    "query_prefix -> str": |
      Text put before every query.
    "index_code_blocks -> bool": |
      Whether the content of fenced code blocks stays in the indexed text.

"Index(storage: Storage, index_path: str | None = None, default_top: int = 10, settings: IndexSettings | None = None)":
  location: indexer.py
  annotations: |
    Index of the knowledge base with semantic search — kept actual while the service runs.

    `storage`: access to the files of the knowledge base.
    `index_path`: file of the persisted index. None — the index lives in memory and is never saved. An empty value is rejected with ValueError.
    `default_top`: number of results of a search that does not set one.
    `settings`: parameters of indexing. None — the default settings.

    Two modes:
    - Persistent — `index_path` is set: the index is saved to and loaded from one file
    - In memory — `index_path` is None: the index is built on creation and never saved

    Algorithm:
    1. Load the embedding model; when it cannot be loaded, fail with `IndexBuildError` that names the model
    2. Take the persisted index when its file exists, is complete and has the current format; otherwise there is nothing to keep
    3. Compare what is taken with the knowledge base and the settings, and record the result as the first check
    4. When nothing usable is taken, or what is taken does not match: build a new index
    5. Decide over the new index by what the knowledge base did meanwhile:
       - unchanged — publish it and, in persistent mode, save it
       - changed — publish it as stale when there was nothing to keep; otherwise keep what was taken and stay stale
    6. Record the outcome — built, loaded or rebuilt — with the number of files and chunks and the duration

    Failure at the start:
    - No usable index and the first build fails: stop with `IndexBuildError`
    - A usable but stale index is taken and the build fails: start on it, stale, and log the failure at ERROR
    - A save that fails does not stop the start: the index in use stays, the failure is logged at ERROR and the health report of the index shows it

    Requirements:
    - A file of an earlier format is not read; the index is built anew
    - A metadata file of an earlier version found next to the index file is ignored and reported at INFO

    Apply `sentence_transformers` for loading the model.
    Apply `faiss` for taking a persisted index.
  methods:
    "index_directory() -> index_info:dict[str, int]": |
      Build the index anew from the files of the knowledge base and publish it — without saving.

      `index_info`: the keys "files", "chunks" and "dimensions" — how many files were indexed, how many chunks the index holds and how many dimensions a vector has.

      Algorithm:
      1. Take the files of the knowledge base and the bytes of each one
      2. Go through the indexing pipeline
      3. Compare the knowledge base with what was taken in step 1
      4. Publish the new index; when the knowledge base changed meanwhile, publish it as stale

      Requirements:
      - An empty knowledge base gives an empty index whose dimensions come from one probe embedding
      - The index is not saved; in persistent mode the next check or the host saves it
      - Like a refresh, it waits for a rebuild in course to end: rebuilds never run in parallel

    "search(query: str, top: int | None = None) -> results:list[dict[str, Any]]": |
      Find the chunks of the index in use that match a query.

      `query`: text of the search as the caller gives it; the index puts the query prefix before it.
      `top`: number of results. None — the default number of results of the index.
      `results`: the nearest chunks whatever their score, sorted by score from the highest; each with the keys "text", "source" and "score".

      Algorithm:
      1. Embed the query and normalize its vector
      2. Take the nearest chunks of the index in use
      3. Report the best score at DEBUG

      Requirements:
      - A search during a rebuild is served from the index in use and never fails
      - Results are not filtered by score: an empty result means an empty index

      Apply `sentence_transformers` for the query prefix and the embedding of the query.
      Apply `faiss` for the search.

    "save() -> void:None": |
      Save the index in use to its file.

      Algorithm:
      1. Write the complete index to a temporary file in the same directory
      2. Move it into place in one step, so that the file on disk is always the previous complete index or the new one
      3. Record that the index is saved

      Requirements:
      - Raises ValueError in the in-memory mode
      - One ZIP archive file holds everything, with three entries: manifest.json — the version of the format, the identity, the number of dimensions —, chunks.json and vectors.bin
      - A save that fails raises the error, is logged at ERROR and leaves the index in use untouched; the health report of the index shows the failure until a save succeeds
      - The file belongs to one process

      Apply `faiss` for the vectors in the file.

    "load() -> loaded:bool": |
      Take the persisted index from its file as the index in use.

      `loaded`: True when the file was taken; False when the file is missing, incomplete, damaged or of another format — then the index in use does not change.

      Requirements:
      - Raises ValueError in the in-memory mode
      - Afterwards the index reports its staleness truthfully

      Apply `faiss` for taking a persisted index.

    "is_stale() -> stale:bool": |
      Tell whether the index in use still matches the knowledge base.

      `stale`: True when the content of the files or the settings differ from what the index was built from.

      Algorithm:
      1. Read the files of the knowledge base and compute what identifies their content
      2. Compare it, and the settings, with the identity of the index in use
      3. Record the result and the time of the check

      Requirements:
      - Every call compares afresh and records its result, whoever makes it
      - The recorded result is what the health report of the index shows
      - The check never waits for a rebuild
      - A file that cannot be read during the check is left out of the comparison and does not stop the check; the check writes no record for it — the warning belongs to the build that follows

    "refresh() -> rebuilt:bool": |
      Bring the index in use up to date with the knowledge base.

      `rebuilt`: True when the index was rebuilt, published and — in persistent mode — saved; False when there was nothing to do or a rebuild was discarded.

      Algorithm:
      1. Wait for another refresh in course to finish
      2. Check whether the index in use is stale; record the result for the health report and at INFO
      3. When it is not stale: in persistent mode save it when it is not saved yet, and report False
      4. Otherwise build a new index
      5. When the knowledge base changed during the build: discard the new index, keep the one in use, stay stale and report False
      6. Publish the new index
      7. In persistent mode save it
      8. Report True

      Requirements:
      - Rebuilds never run in parallel
      - A failure of the build is logged at ERROR and raised; the index in use stays untouched
      - A failure of the save is logged at ERROR and raised after the new index is published
      - A discarded rebuild is a normal outcome, reported as a warning
      - A request is served from the index in use during the whole refresh

    "health() -> report:dict[str, Any]": |
      Facts of the index for a health report.

      `report`: the keys "status", "last_save_error", "chunks", "stale" and "checked_at" — whether the index is OK or degraded, the text of the last failed save or None, the number of chunks of the index in use, whether it is stale, and the time of the last check in UTC in the ISO 8601 form.

      Requirements:
      - Never waits for a rebuild
      - The state is degraded from a failed save until a save succeeds

"IndexBuildError(message: str)":
  location: errors.py
  annotations: |
    Error of the start of the index: the embedding model cannot be loaded, or the first index cannot be built.

    `message`: what failed, in a text for the operator; when the model is concerned, the text names the model.
  properties:
    "message -> str": |
      Text of the error. It mirrors the constructor parameter.

---

Author: Goga
CreatedAt: 07/05/26
Description: |
  Index of the knowledge base.
```

#### Usage Files

**`sententia/index/.usages/indexing.md`** — rewritten (replace the file on disk)

````markdown
# Indexing the Knowledge Base

How to create an index and keep it actual. For the code that assembles the service and for a host that embeds Sententia
as a library.

`Index` holds one index of the knowledge base and keeps it actual: at the start it loads a persisted index or builds a
new one, and while the service runs it can be refreshed from a background thread.

## Creating an Index

```python
from sententia.index import Index, IndexSettings
from sententia.storage import Storage

storage = Storage("/data/markdown")

# in memory — built on creation, never saved
index = Index(storage)

# persistent — one file, loaded when it still matches the files
index = Index(storage, "/data/index.bin", settings=IndexSettings(chunk_size=400))
```

| Parameter     | Type                    | Default | Meaning                                        |
|---------------|-------------------------|---------|------------------------------------------------|
| `storage`     | `Storage`               | —       | Access to the files of the knowledge base      |
| `index_path`  | `str \| None`           | `None`  | File of the persisted index; `None` — in memory |
| `default_top` | `int`                   | `10`    | Results of a search that sets no number        |
| `settings`    | `IndexSettings \| None` | `None`  | Parameters of indexing; `None` — the defaults  |

## What Happens at Creation

| Persisted file                     | Files and settings | Result                      |
|------------------------------------|--------------------|-----------------------------|
| Missing, incomplete, damaged, old  | any                | The index is built and saved |
| Usable                             | Unchanged          | The index is loaded          |
| Usable                             | Changed            | The index is rebuilt and saved |

A persisted index is reused only when it still matches the knowledge base: the content of every file and the
parameters of indexing are compared with what the index was built from. A persisted index of an earlier version of the
service is rebuilt once, at its first start.

The creation ends with one record at INFO — `index built`, `index loaded` or `index rebuilt` — with the number of files
and chunks and the duration.

## Failures at the Start

| Situation                                                 | Result                                                        |
|-----------------------------------------------------------|----------------------------------------------------------------|
| The embedding model cannot be loaded                      | `IndexBuildError` naming the model — the service does not start |
| No usable index and the first build fails                 | `IndexBuildError`                                              |
| A usable but stale index is loaded and the build fails    | The service starts on the stale index; the failure is logged at ERROR |
| A save fails                                              | The service starts on the index in memory; `health()` reports `degraded` |

## Index Settings

```python
settings = IndexSettings(chunk_size=400, chunk_overlap=40, index_code_blocks=False)
```

| Property            | Default                           | Meaning                                          |
|---------------------|-----------------------------------|--------------------------------------------------|
| `embedder_model`    | `"intfloat/multilingual-e5-base"` | Model on the Hugging Face Hub, or a local path   |
| `chunk_size`        | `600`                             | Characters per chunk                             |
| `chunk_overlap`     | `60`                              | Characters shared by neighbouring chunks         |
| `passage_prefix`    | `"passage: "`                     | Put before every indexed chunk                   |
| `query_prefix`      | `"query: "`                       | Put before every query                           |
| `index_code_blocks` | `True`                            | Content of code blocks stays in the indexed text |

Every parameter is part of the identity of the index — a changed parameter causes exactly one rebuild.

## Keeping the Index Actual

```python
if index.is_stale():      # compares the files with the index; never waits for a rebuild
    index.refresh()        # rebuilds only when stale

rebuilt = index.refresh()  # True — rebuilt and saved; False — nothing to do or rebuild discarded
```

| Call         | Behaviour                                                                                      |
|--------------|------------------------------------------------------------------------------------------------|
| `is_stale()` | Compares the content of the files and the settings with the identity of the index in use       |
| `refresh()`  | Rebuilds, publishes and — in persistent mode — saves when the index is stale; raises on a failure |

- `refresh()` is safe from a background thread while requests are served. Concurrent calls are serialized.
- When the files change during a rebuild, the result is discarded: `refresh()` returns `False`, the index stays stale
  and the next call rebuilds.
- After a failed save the index in memory stays in use and `refresh()` raises; the next call repeats only the save.

A host that embeds the service decides itself when to refresh. The standalone service hands `refresh` to the
application container as a periodic job.

## Health

```python
index.health()
# {"status": "ok", "last_save_error": None, "chunks": 156, "stale": False,
#  "checked_at": "2026-12-24T16:33:14+00:00"}
```

| Key               | Meaning                                                       |
|-------------------|---------------------------------------------------------------|
| `status`          | `ok`, or `degraded` while the last save attempt failed        |
| `last_save_error` | `None`, or the text of the last save error                    |
| `chunks`          | Number of chunks of the index in use — `0` means it is empty  |
| `stale`           | Whether the index in use is considered stale                  |
| `checked_at`      | Time of the last staleness check — UTC, ISO 8601              |

The report never waits for a rebuild; `stale` and `checked_at` come from the most recent check.

## Forced Operations

```python
info = index.index_directory()   # {"files": 12, "chunks": 156, "dimensions": 768}
index.save()
loaded = index.load()            # True / False
```

| Call                | Behaviour                                                                         |
|---------------------|-----------------------------------------------------------------------------------|
| `index_directory()` | Rebuilds and publishes without saving                                              |
| `save()`            | Writes the index in use to its file atomically                                    |
| `load()`            | Takes the persisted index as the index in use; `False` when the file is unusable  |

`save()` and `load()` raise `ValueError` in the in-memory mode.

## Rules

- One index file belongs to one process.
- A file that cannot be read or decoded is skipped; a warning names the file.
- An empty directory is a valid knowledge base — it gives an empty index.
````

**`sententia/index/.usages/searching.md`** — rewritten (replace the file on disk)

````markdown
# Semantic Search

How to find chunks of the knowledge base. For the code that answers a search request — the REST and MCP adapters — and
for a host that embeds Sententia as a library.

```python
from sententia.index import Index

index = Index(storage, "/data/index.bin")
results = index.search("how to set up authorization", top=5)
# [{"text": "...", "source": "docs/auth.md", "score": 0.95}, ...]
```

| Parameter | Type          | Default       | Meaning            |
|-----------|---------------|---------------|--------------------|
| `query`   | `str`         | —             | Text of the search |
| `top`     | `int \| None` | `default_top` | Number of results  |

## Result

A list of dictionaries sorted by `score` — the cosine similarity — from the highest:

| Key      | Type    | Meaning                       |
|----------|---------|-------------------------------|
| `text`   | `str`   | Text of the chunk             |
| `source` | `str`   | Path of the file of the chunk |
| `score`  | `float` | Cosine similarity, from 0 to 1 |

## Rules

- The query prefix of the index settings is put before the query.
- Results are not filtered by score: the `top` nearest chunks come back whatever their score. An empty list means an
  empty index.
- A search is safe during a rebuild of the index: it is served from the index in use and never mixes two indexes.
- A search does not wait for a rebuild; it waits for the embedding model at most one batch of a build.
````

**`sententia/index/.usages/index_file.md`** — new (create)

````markdown
# The Index File

How the persisted index is stored. For anyone who moves, backs up or inspects the file of an index, and for the code
that keeps the format.

The persisted index is one file — the file at `index_path`. At any moment it holds either the previous complete index
or the new one.

## Layout

The file is a ZIP archive with three entries:

| Entry           | Content                                                                                    |
|-----------------|--------------------------------------------------------------------------------------------|
| `manifest.json` | Version of the format, identity of the index, number of chunks and number of dimensions   |
| `chunks.json`   | The chunks — the text of every chunk and the path of its file, in the order of the vectors |
| `vectors.bin`   | The vectors, in the form the vector library serializes them                                |

The identity in the manifest has three parts:

| Part     | Content                                                                   |
|----------|---------------------------------------------------------------------------|
| Sources  | For every indexed file: its relative path and the SHA-256 of its bytes    |
| Settings | The parameters of indexing the index was built with                       |
| Versions | The version of the format and the version of the cleaning of the text     |

## When a File Is Read

| File                                      | Result                                                                            |
|-------------------------------------------|-----------------------------------------------------------------------------------|
| Complete, current format, matches         | Loaded                                                                            |
| Complete, current format, does not match  | Loaded, and rebuilt; the service starts on it when the rebuild fails             |
| Missing, incomplete, damaged, old format  | Not read — the index is built and the file is replaced                            |

A file of an earlier layout — an index file with a `*.meta` file next to it — is not read. The `*.meta` file is left on
disk and reported once at INFO.

## Writing

The file is written to a temporary file in the same directory and moved into place in one step. An interrupted or failed
save leaves the previous file complete.

## Rules

- One index file belongs to one process. Two processes on one file stay complete, but the last save wins.
- The file does not open with the tools of the vector library directly.
````

### 11. Cell: `sententia/app` — modified

#### Change Summary

- **Imports:** `sententia/endpoints` — Types added: `ToolHints`; added `sententia/observability` (Types: `apply_logging_config`; Usages: `logging_setup`)
- **Usages:** added: `logging`, `pydantic`
- **Types added:** `McpServerInfo`, `PeriodicJob`
- **Types removed:** none
- **Types changed:** `SententiaApp` — declaration `SententiaApp()` → `SententiaApp(mcp_path: str = '/mcp', mcp_json_response: bool = True, mcp_stateless_http: bool = True, server_info: McpServerInfo | None = None, periodic_job: Callable[[], None] | None = None, job_interval: float = 0, health_source: Callable[[], dict[str, Any]] | None = None)`; method added `build_mcp_server() -> server:MCPServer`; method added `health(request: Request) -> response: JSONResponse`; method added `run(host: str = '0.0.0.0', port: int = 8000, logging_config: dict[str, Any] | None = None) -> void:None`; method removed `run(host: str = '0.0.0.0', port: int = 8000) -> void:None`; method annotation changed `add_mcp_tool(tool: MCPTool) -> void:None`; method annotation changed `add_rest_resource(resource: RESTResource) -> void:None`; annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** new: `health.md`; rewritten: `app.md`, `running.md`

#### Location Files

- `app.py`: `SententiaApp(mcp_path: str = '/mcp', mcp_json_response: bool = True, mcp_stateless_http: bool = True, server_info: McpServerInfo | None = None, periodic_job: Callable[[], None] | None = None, job_interval: float = 0, health_source: Callable[[], dict[str, Any]] | None = None)`
- `models.py`: `McpServerInfo()`
- `periodic.py`: `PeriodicJob(job: Callable[[], None], interval: float)`

#### CODEMANIFEST

Path: `sententia/app/CODEMANIFEST`

```yaml
Imports:
  - Types:
      - RESTResource
      - MCPTool
      - ToolHints
    From: sententia/endpoints
  - Types:
      - apply_logging_config
    Usages:
      - logging_setup
    From: sententia/observability

Usages:
  conventions: .goga/usages/conventions.md
  fastapi: .goga/usages/cooks/fastapi.md
  mcp: .goga/usages/cooks/mcp.md
  logging: .goga/usages/cooks/logging.md
  pydantic: .goga/usages/cooks/pydantic.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell is the HTTP container of the service: it takes endpoints, a health report and a periodic job, and serves them in one of two modes — REST or MCP.
  The cell knows no domain: what the endpoints do, what the job is and what the report contains is decided by the code that assembles the service.
  The two modes exclude each other — tools start the MCP server, resources start the REST server.
  Health is part of the container in both modes: one route, the same report.
  Health answers even while other requests occupy the server.
  Apply `fastapi` for the REST server, its routes and the health route.
  Apply `mcp` for the MCP server, the registration of the tools and the route of the SDK outside the protocol.
  Apply `logging` for the records of the container.
  Apply `pydantic` for the data model of this cell.

---

"SententiaApp(mcp_path: str = '/mcp', mcp_json_response: bool = True, mcp_stateless_http: bool = True, server_info: McpServerInfo | None = None, periodic_job: Callable[[], None] | None = None, job_interval: float = 0, health_source: Callable[[], dict[str, Any]] | None = None)":
  location: app.py
  annotations: |
    HTTP container of the service.

    `mcp_path`: path of the MCP endpoint.
    `mcp_json_response`: whether the MCP endpoint answers with JSON instead of a stream of events.
    `mcp_stateless_http`: whether every request to the MCP endpoint stands alone, without a session.
    `server_info`: what an MCP client learns about the server beside its name. None — only the name.
    `periodic_job`: a routine the container runs in the background while the server runs. None — no job.
    `job_interval`: seconds between two runs of the job. 0 — the job is not started.
    `health_source`: a routine that gives the report of GET /health. None — the report holds the status only.

    Requirements:
    - The container imports nothing of the domain of the service
  methods:
    "add_rest_resource(resource: RESTResource) -> void:None": |
      Register a REST resource. It answers at the route the resource names.

      `resource`: an instance of the specialized `RESTResource` type.

      Apply `fastapi` for the route.
    "add_mcp_tool(tool: MCPTool) -> void:None": |
      Register an MCP tool under its name, with its description, title and hints.

      `tool`: an instance of the specialized `MCPTool` type, with its hints as `ToolHints`.

      Algorithm:
      1. Keep the tool with its name, description, title and hints

      The failures of the tool are translated when the MCP server is built.
    "build_mcp_server() -> server:MCPServer": |
      Build the MCP server from what is registered — without starting it.

      `server`: the server with the registered tools, the health route and the server metadata.

      Algorithm:
      1. Create the server with the name Sententia and the server metadata that is set
      2. Register every tool under its name, with its description, title and hints, through a handler that calls the tool and translates its failures
      3. Register the health route next to the endpoint of the protocol

      Requirements:
      - An expected failure of a tool — one its declaration of expected failures names — reaches the model with its text as a tool error
      - Any other failure stays an ordinary exception: its text does not reach the model
      - The transport settings, the host and the port are not part of the server — they are passed when it starts
      - The server applies no logging configuration of its own
      - The server built here is the one the container starts

      Apply `mcp` for creating the server, registering a tool, the tool error of the SDK and a route outside the protocol.

    "run(host: str = '0.0.0.0', port: int = 8000, logging_config: dict[str, Any] | None = None) -> void:None": |
      Start the server and serve until it stops.

      `host`: address the server binds to.
      `port`: port of the server.
      `logging_config`: a logging configuration of a host. None — the logging of the process stays as it is.

      Algorithm:
      1. When `logging_config` is given, apply it to the whole process with `apply_logging_config`
      2. Register the health route
      3. Start a `PeriodicJob` built from the job and the interval the container was given, when a job is given with an interval greater than zero
      4. Write one record that the server starts — with the mode, `host` and `port`
      5. Start the server: the MCP server built from what is registered when tools are registered, the REST server when resources are
      6. After the server stops, write one record that the server stopped and stop the `PeriodicJob`

      Requirements:
      - The servers apply no logging configuration of their own, and the REST server writes no access line of its own
      - The transport settings of the MCP endpoint, the server metadata, `host` and `port` are passed to the MCP server when it starts
      - GET /health is served in both modes on the same `host` and `port`, without authentication

      Apply `fastapi` for starting the REST server.
      Apply `mcp` for starting the MCP server and for the route of the SDK.
      Apply `logging_setup` for applying the configuration of a host.
      Apply `logging` for the records of the start and the stop.
    "health(request: Request) -> response: JSONResponse": |
      Answer GET /health with the report of the health source.

      `request`: the HTTP request.
      `response`: the report as JSON with the status 200, whatever the report says.

      Algorithm:
      1. Ask the health source for its report; without a source take the status OK alone
      2. Answer with the report

      Requirements:
      - Never waits for a rebuild or for another request
      - Without a health source the body is the status OK and nothing else

      Apply `fastapi` and `mcp` for the request and the response of a route outside the business routes.

"McpServerInfo()":
  location: models.py
  annotations: |
    What an MCP client learns about the server on connection, beside its name.

    An empty value is not passed to the client: the server tells only what is set.

    Apply `pydantic` for the model.
  properties:
    "title -> str": |
      Title of the server for the client to display.
    "instructions -> str": |
      Guidance for the model on how to use the server.
    "website_url -> str": |
      URL of the website of the server.
    "version -> str": |
      Version of the server. An empty version reaches the client as 0.0.0.
    "icons -> list[str] | None": |
      URLs of the icons of the server. None — no icons.

"PeriodicJob(job: Callable[[], None], interval: float)":
  location: periodic.py
  annotations: |
    A routine that runs in the background while the server runs.

    `job`: the routine to run; its result is ignored.
    `interval`: seconds between two runs; greater than zero.

    Algorithm:
    1. Start: wait one `interval`, then run the job
    2. After a run wait one `interval` again and run the job once more — the next run begins only after the previous one has ended, so two runs never overlap
    3. Stop: end the waiting at once; a run in course ends undisturbed and no further run starts

    Requirements:
    - The first run is one `interval` after the start
    - A failure of the job is logged at ERROR and stops neither the background execution nor the next run
    - The result of the job is ignored

    Apply `logging` for the record of a failed run.
  methods:
    "start() -> void:None": |
      Begin running the job in the background.
    "stop() -> void:None": |
      End running the job. A run in course ends undisturbed.

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  HTTP container of the service.
```

#### Usage Files

**`sententia/app/.usages/app.md`** — rewritten (replace the file on disk)

````markdown
# Container Parameters

What the application container takes when it is created. For the code that assembles the service — the entry point of
the standalone service or a host that embeds Sententia as a library.

`SententiaApp` is the HTTP container, and it knows nothing of the domain. The assembling code decides which endpoints,
which periodic job and which health report it gets.

```python
from sententia.app import McpServerInfo, SententiaApp

app = SententiaApp(
    mcp_path="/mcp",
    mcp_json_response=True,
    mcp_stateless_http=True,
    server_info=McpServerInfo(
        title="Sententia",
        instructions="Use search first, then ask.",
        website_url="https://qarium.github.io/sententia/",
        version="1.2.3",
    ),
    periodic_job=index.refresh,
    job_interval=60,
    health_source=index.health,
)
```

## Parameters

| Parameter            | Type                                   | Default  | Meaning                                                  |
|----------------------|----------------------------------------|----------|----------------------------------------------------------|
| `mcp_path`           | `str`                                  | `"/mcp"` | Path of the MCP endpoint                                 |
| `mcp_json_response`  | `bool`                                 | `True`   | JSON answers instead of a stream of events               |
| `mcp_stateless_http` | `bool`                                 | `True`   | Every request to the MCP endpoint stands alone           |
| `server_info`        | `McpServerInfo \| None`                | `None`   | Server metadata; `None` — the server tells its name only |
| `periodic_job`       | `Callable[[], None] \| None`           | `None`   | Routine run in the background while the server runs      |
| `job_interval`       | `float`                                | `0`      | Seconds between two runs; `0` — the job is not started   |
| `health_source`      | `Callable[[], dict[str, Any]] \| None` | `None`   | Gives the report of `GET /health`                        |

The transport parameters matter in MCP mode only; the health route works in both modes.

## Server Metadata

`McpServerInfo` is what an MCP client learns on connection:

| Property       | Type                | Meaning                                         |
|----------------|---------------------|-------------------------------------------------|
| `title`        | `str`               | Title for the client to display                 |
| `instructions` | `str`               | Guidance for the model on how to use the server |
| `website_url`  | `str`               | URL of the website of the server                |
| `version`      | `str`               | Version of the server; empty — `0.0.0`          |
| `icons`        | `list[str] \| None` | URLs of the icons; `None` — none                |

An empty value is not passed to the client.

## Reading the Settings from the Configuration

```python
app = SententiaApp(
    mcp_path=config.mcp_path,
    mcp_json_response=config.mcp_json_response,
    mcp_stateless_http=config.mcp_stateless_http,
    server_info=McpServerInfo(
        title=config.mcp_title,
        instructions=config.mcp_instructions,
        website_url=config.mcp_website_url,
        version=version,
        icons=config.mcp_icons,
    ),
    periodic_job=index.refresh,
    job_interval=config.refresh_interval,
    health_source=index.health,
)
```
````

**`sententia/app/.usages/running.md`** — rewritten (replace the file on disk)

````markdown
# Running the Application

How to register endpoints, start the server and keep something running in the background. For the code that assembles
the service.

`SententiaApp` is a container without domain knowledge. The operating modes exclude each other: tools start the MCP
server, resources start the REST server.

## Registering REST Resources

```python
app = SententiaApp()
app.add_rest_resource(resource)   # answers at resource.url_rule
```

## Registering MCP Tools

```python
app.add_mcp_tool(tool)
```

The container registers the tool with its `name`, `description`, `title` and `annotations`, and wraps its `execute`: a
failure the tool declares as expected reaches the model with its text; any other failure stays private and goes to the
server log.

The MCP server is built from what is registered — without being started:

```python
server = app.build_mcp_server()
```

The container starts this server in `run()`. A test or a host can take it as it is — to read the server metadata or
the list of tools through an in-process client, for example.

## Periodic Job

A job and an interval keep something actual while the server runs:

```python
app = SententiaApp(periodic_job=index.refresh, job_interval=60)
app.run(host="0.0.0.0", port=8000)
```

- The job runs in a background thread from the start of the server to its stop.
- The first run is one interval after the start.
- The next run begins one interval after the previous one has ended — two runs never overlap.
- A failure of the job is logged at ERROR and changes nothing: the job runs again at the next interval.
- `job_interval=0` — no job runs; the host decides itself when to call.

## Starting the Server

```python
app.run(host="0.0.0.0", port=8000)
app.run(host="127.0.0.1", port=8000, logging_config=config)
```

| Parameter        | Type                     | Default     | Meaning                                        |
|------------------|--------------------------|-------------|------------------------------------------------|
| `host`           | `str`                    | `"0.0.0.0"` | Address the server binds to                    |
| `port`           | `int`                    | `8000`      | Port of the server                             |
| `logging_config` | `dict[str, Any] \| None` | `None`      | Logging configuration of a host; `None` — none |

`run()` blocks until the server stops.

## Logging Configuration

A host that embeds the service passes its own logging configuration to `run()`. It is applied once to the whole process
before the server starts — the web server and the MCP SDK write their records in the same form. When nothing is passed,
the service leaves the logging of the process untouched: the servers apply no configuration of their own, and the REST
server writes no access line per request.

## Records of the Container

| Level | Event                                  |
|-------|----------------------------------------|
| INFO  | `server started` — mode, host and port |
| INFO  | `server stopped`                       |
| ERROR | A run of the periodic job failed       |

## Stopping

The server stops as its underlying server does. Afterwards the periodic job is stopped: a run in course ends, and no
further run starts.
````

**`sententia/app/.usages/health.md`** — new (create)

````markdown
# Health Endpoint

How `GET /health` gets its report. For the code that assembles the service and for anyone who monitors it.

`GET /health` is part of the application container. It answers in both modes — REST and MCP — on the same host and
port, without authentication.

## Handing Over the Report

The container defines no fields of the report: the assembling code hands over one routine that returns it.

```python
from sententia.app import SententiaApp

app = SententiaApp(health_source=index.health)
```

`health_source` takes no arguments and returns a dictionary with values that have a JSON form. When there is more than
one source, the assembling code combines them into the one report it hands over — the container has no rule for
merging.

## Calling the Endpoint

```bash
curl http://localhost:8000/health
```

The answer is HTTP 200 whatever the report says:

```json
{"status": "ok", "last_save_error": null, "chunks": 156, "stale": false, "checked_at": "2026-12-24T16:33:14+00:00"}
```

The fields above are the report of the index of Sententia; another source gives its own fields.

## Rules

- The endpoint always answers with the status 200 — a probe reads the body to learn the state.
- The answer never waits for a rebuild or for another request: it describes the state as it was at the last check.
- Without a health source the body is `{"status": "ok"}` and nothing else.
- In MCP mode the route lives next to the MCP endpoint; it is not part of the MCP protocol.
````

### 12. Cell: `sententia/rag` — modified

#### Change Summary

- **Imports:** unchanged
- **Usages:** unchanged
- **Types added:** `RagPipeline`
- **Types removed:** none
- **Types changed:** `ask` — declaration `ask(query: str, index: Index, llm_provider: Provider, top: int = 10) -> answer:dict` → `ask(query: str, index: Index, llm_provider: Provider, top: int = 10, prompt_template: str = DEFAULT_PROMPT_TEMPLATE, no_answer_text: str = DEFAULT_NO_ANSWER) -> answer:dict[str, Any]`; annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** rewritten: `asking.md`

#### Location Files

- `rag.py`: `RagPipeline(index: Index, llm_provider: Provider, prompt_template: str = DEFAULT_PROMPT_TEMPLATE, no_answer_text: str = DEFAULT_NO_ANSWER, default_top: int = 10)`, `ask(query: str, index: Index, llm_provider: Provider, top: int = 10, prompt_template: str = DEFAULT_PROMPT_TEMPLATE, no_answer_text: str = DEFAULT_NO_ANSWER) -> answer:dict[str, Any]`

#### CODEMANIFEST

Path: `sententia/rag/CODEMANIFEST`

```yaml
Imports:
  - Types:
      - Index
    Usages:
      - searching
    From: sententia/index
  - Types:
      - Provider
    From: sententia/llm/provider
  - Usages:
      - llm_generating
    From: sententia/llm

Usages:
  conventions: .goga/usages/conventions.md
  rag_prompt: |
    Rules of the prompt template:
    1. The placeholders {context}, {query} and {fallback} are replaced wherever they occur; any other braces are plain text
    2. {context} — the texts of the context chunks, joined by a double newline
    3. {query} — the text of the question; {fallback} — the no-data text
    4. The default template is written in Russian and has four parts, in this order:
       - a preamble that asks to answer the question from the context
       - the context inside <context> and </context> tags
       - the question inside <question> and </question> tags
       - a directive to answer with the no-data text when the context is insufficient, and to answer in the language of the question

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell answers a question from the knowledge base: it retrieves the chunks that match the question, builds one prompt from them, and asks the LLM.
  A pipeline is configured once — with the index, the provider, the template of the prompt and the texts of the service — and answers any number of questions.
  Apply `searching` for retrieving the chunks.
  Apply `llm_generating` for the call of the LLM.
  Apply `rag_prompt` for the template of the prompt.

---

"RagPipeline(index: Index, llm_provider: Provider, prompt_template: str = DEFAULT_PROMPT_TEMPLATE, no_answer_text: str = DEFAULT_NO_ANSWER, default_top: int = 10)":
  location: rag.py
  annotations: |
    RAG pipeline configured for one index and one LLM.

    `index`: the index the chunks come from.
    `llm_provider`: the LLM that answers.
    `prompt_template`: template of the prompt. Defaults to the template of the service.
    `no_answer_text`: text given instead of an answer when the knowledge base has no data. Defaults to the phrase of the service.
    `default_top`: number of context chunks for a question that sets no number; 1 or greater.

    Algorithm:
    1. Check the template — it holds the placeholders {context} and {query}, and no other placeholder of this form; otherwise fail with ValueError
    2. Keep the index, the provider, the template, the text and the number

    Requirements:
    - A template that breaks the rule is rejected when the pipeline is created
    - A pipeline works with any `Provider`

    Apply `rag_prompt` for the rule of the template.
  methods:
    "ask(query: str, top: int | None = None) -> answer:dict[str, Any]": |
      Answer one question from the knowledge base.

      `query`: text of the question.
      `top`: number of context chunks. None — the default number of the pipeline.
      `answer`: the keys "answer" and "sources" — the text of the answer, and the paths of the files the chunks came from: unique, in the order of the chunks.

      Algorithm:
      1. Retrieve the chunks that match the question
      2. When no chunk is found, answer with the no-data text of the pipeline and no source — the LLM is not asked
      3. Otherwise build the prompt from the chunks, the question and the template
      4. Ask the LLM and report its answer with the sources

      Requirements:
      - Chunks are not filtered by score: the LLM is not asked only when the index is empty
      - A failure of the LLM is not caught here

      Apply `searching` for the retrieval.
      Apply `rag_prompt` for building the prompt.
      Apply `llm_generating` for the call of the LLM.

"ask(query: str, index: Index, llm_provider: Provider, top: int = 10, prompt_template: str = DEFAULT_PROMPT_TEMPLATE, no_answer_text: str = DEFAULT_NO_ANSWER) -> answer:dict[str, Any]":
  location: rag.py
  annotations: |
    Answer one question from the knowledge base in one call.

    `query`: text of the question.
    `index`: the index the chunks come from.
    `llm_provider`: the LLM that answers.
    `top`: number of context chunks.
    `prompt_template`: template of the prompt. Defaults to the template of the service.
    `no_answer_text`: text given instead of an answer when the knowledge base has no data. Defaults to the phrase of the service.
    `answer`: the same result `RagPipeline` gives for the question.

    Algorithm:
    1. Configure a pipeline from the arguments
    2. Answer the question through it

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  Answers to questions from the knowledge base.
```

#### Usage Files

**`sententia/rag/.usages/asking.md`** — rewritten (replace the file on disk)

````markdown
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
````

### 13. Cell: `sententia/api/search` — modified

#### Change Summary

- **Imports:** added `sententia/observability` (Types: `log_request`; Usages: `request_records`)
- **Usages:** unchanged
- **Types added:** none
- **Types removed:** none
- **Types changed:** `SearchRequest` — property annotation changed `query -> str`; property annotation changed `top -> int`; annotations rewritten | `SearchResource` — method annotation changed `post(request: SearchRequest) -> response:SearchResponse`; annotations rewritten | `SearchResponse` — property added `results -> list[SearchResultItem]`; property removed `results -> list`; annotations rewritten | `SearchResultItem` — property annotation changed `score -> float`; property annotation changed `source -> str`; property annotation changed `text -> str`; annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** none in this cell

#### Location Files

- `models.py`: `SearchRequest()`, `SearchResultItem()`, `SearchResponse()`
- `search.py`: `RESTResource::SearchResource(index: Index)`

#### CODEMANIFEST

Path: `sententia/api/search/CODEMANIFEST`

```yaml
Imports:
  - Types:
      - RESTResource
    From: sententia/endpoints
  - Types:
      - Index
    Usages:
      - searching
    From: sententia/index
  - Types:
      - log_request
    Usages:
      - request_records
    From: sententia/observability

Usages:
  conventions: .goga/usages/conventions.md
  pydantic: .goga/usages/cooks/pydantic.md
  hexagonal: .goga/usages/cooks/hexagonal.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell is the REST adapter of the search: it translates POST /search into a search of the index and the result into the response of the protocol.
  The cell holds no business logic — it routes, converts data and writes the record of the request.
  Apply `pydantic` for the request and response models and for the conversion of the data.
  Apply `hexagonal` for the role of an adapter at the boundary of the protocol.
  Apply `searching` for the search and the form of its results.
  Apply `request_records` for the record of a request.

---

"SearchRequest()":
  location: models.py
  annotations: |
    Request model of POST /search.

    Apply `pydantic` for the model.
  properties:
    "query -> str": |
      Text of the search.
    "top -> int": |
      Maximum number of results; from 1 to 100.

"SearchResultItem()":
  location: models.py
  annotations: |
    One result of a search.

    Apply `pydantic` for the model.
  properties:
    "text -> str": |
      Text of the chunk.
    "source -> str": |
      Path of the file the chunk comes from.
    "score -> float": |
      Relevance score — the cosine similarity.

"SearchResponse()":
  location: models.py
  annotations: |
    Response model of POST /search.

    Apply `pydantic` for the model.
  properties:
    "results -> list[SearchResultItem]": |
      The results of the search, sorted by score from the highest.

"RESTResource::SearchResource(index: Index)":
  location: search.py
  annotations: |
    REST resource of the search — POST /search.

    `index`: the index the search runs on.

    Apply `hexagonal` for the role of the resource.
    Apply `searching` for the search.
  properties:
    "url_rule -> str": |
      "/search"
  methods:
    "post(request: SearchRequest) -> response:SearchResponse": |
      Handle a search request.

      `request`: the query and the number of results.
      `response`: the results of the search.

      Algorithm:
      1. Note the start of the request
      2. Search the index with the query and the number of the request
      3. Convert the results into the response model
      4. Write the record of the request with `log_request`

      Requirements:
      - The query text is passed to the index as it is
      - The record carries the number of results asked for, the number found and the best score

      Apply `searching` for the search.
      Apply `pydantic` for the conversion.
      Apply `request_records` for the record.

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  REST adapter of the search.
```

#### Usage Files

No usage files in this cell.
### 14. Cell: `sententia/api/files` — modified

#### Change Summary

- **Imports:** added `sententia/observability` (Types: `log_request`; Usages: `request_records`)
- **Usages:** added: `fastapi`
- **Types added:** none
- **Types removed:** none
- **Types changed:** `FileResponse` — property annotation changed `source -> str`; property annotation changed `text -> str`; annotations rewritten | `FilesResource` — method annotation changed `get(path: str) -> response:FileResponse`; annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** none in this cell

#### Location Files

- `files.py`: `RESTResource::FilesResource(storage: Storage)`
- `models.py`: `FileResponse()`

#### CODEMANIFEST

Path: `sententia/api/files/CODEMANIFEST`

```yaml
Imports:
  - Types:
      - RESTResource
    From: sententia/endpoints
  - Types:
      - Storage
    Usages:
      - reading
    From: sententia/storage
  - Types:
      - log_request
    Usages:
      - request_records
    From: sententia/observability

Usages:
  conventions: .goga/usages/conventions.md
  pydantic: .goga/usages/cooks/pydantic.md
  hexagonal: .goga/usages/cooks/hexagonal.md
  fastapi: .goga/usages/cooks/fastapi.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell is the REST adapter of the files: it translates GET /files/<path> into a read of one file of the knowledge base and the content into the response of the protocol.
  The cell holds no business logic — it routes, converts data, writes the record of the request and translates the failures the protocol has a status for.
  Apply `pydantic` for the response model and for the conversion of the data.
  Apply `hexagonal` for the role of an adapter at the boundary of the protocol.
  Apply `fastapi` for the HTTP error of a request that cannot be served.
  Apply `reading` for reading a file.
  Apply `request_records` for the record of a request.

---

"FileResponse()":
  location: models.py
  annotations: |
    Response model of GET /files/<path>.

    Apply `pydantic` for the model.
  properties:
    "text -> str": |
      Text of the file.
    "source -> str": |
      Path of the file.

"RESTResource::FilesResource(storage: Storage)":
  location: files.py
  annotations: |
    REST resource of the files — GET /files/<path>.

    `storage`: access to the files of the knowledge base.

    Apply `hexagonal` for the role of the resource.
    Apply `reading` for reading a file.
  properties:
    "url_rule -> str": |
      "/files/{path:path}"
  methods:
    "get(path: str) -> response:FileResponse": |
      Handle a request for one file.

      `path`: relative path of the file, as given in the URL.
      `response`: the text of the file and its path.

      Algorithm:
      1. Note the start of the request
      2. Read the file through the storage
      3. Convert the content into the response model
      4. Write the record of the request with `log_request`

      Requirements:
      - A file that is not found answers 404; a file that cannot be read answers 403; a file that cannot be decoded answers 404
      - Each of these failures is written to the record of the request before the status is returned

      Apply `reading` for the read.
      Apply `fastapi` for the status of a failure.
      Apply `pydantic` for the conversion.
      Apply `request_records` for the record.

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  REST adapter of the files.
```

#### Usage Files

No usage files in this cell.
### 15. Cell: `sententia/mcp/search` — modified

#### Change Summary

- **Imports:** `sententia/endpoints` — Usages added: `tool`; added `sententia/observability` (Types: `log_request`; Usages: `request_records`)
- **Usages:** unchanged
- **Types added:** none
- **Types removed:** none
- **Types changed:** `SearchTool` — method annotation changed `execute(query: str, top: int = 10) -> results:list[SearchToolResult]`; annotations rewritten | `SearchToolResult` — property annotation changed `score -> float`; property annotation changed `source -> str`; property annotation changed `text -> str`; annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** none in this cell

#### Location Files

- `models.py`: `SearchToolResult()`
- `search.py`: `MCPTool::SearchTool(index: Index)`

#### CODEMANIFEST

Path: `sententia/mcp/search/CODEMANIFEST`

```yaml
Imports:
  - Types:
      - MCPTool
    Usages:
      - tool
    From: sententia/endpoints
  - Types:
      - Index
    Usages:
      - searching
    From: sententia/index
  - Types:
      - log_request
    Usages:
      - request_records
    From: sententia/observability

Usages:
  conventions: .goga/usages/conventions.md
  pydantic: .goga/usages/cooks/pydantic.md
  hexagonal: .goga/usages/cooks/hexagonal.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell is the MCP tool of the search: it translates a call of search into a search of the index and the result into the result of the tool.
  The cell holds no business logic — it converts data and writes the record of the request.
  Apply `pydantic` for the result model and for the conversion of the data.
  Apply `hexagonal` for the role of an adapter at the boundary of the protocol.
  Apply `tool` for the contract of a tool.
  Apply `searching` for the search and the form of its results.
  Apply `request_records` for the record of a request.

---

"SearchToolResult()":
  location: models.py
  annotations: |
    One result of the search tool.

    Apply `pydantic` for the model.
  properties:
    "text -> str": |
      Text of the chunk.
    "source -> str": |
      Path of the file the chunk comes from.
    "score -> float": |
      Relevance score — the cosine similarity.

"MCPTool::SearchTool(index: Index)":
  location: search.py
  annotations: |
    MCP tool search — semantic search over the knowledge base.

    `index`: the index the search runs on.

    Apply `tool` for the metadata a tool brings.
    Apply `hexagonal` for the role of the tool.
    Apply `searching` for the search.
  properties:
    "name -> str": |
      "search"
    "description -> str": |
      "Search for relevant documents in the knowledge base"
  methods:
    "execute(query: str, top: int = 10) -> results:list[SearchToolResult]": |
      Search the knowledge base.

      `query`: text of the search.
      `top`: maximum number of results.
      `results`: the results of the search, sorted by score from the highest.

      Algorithm:
      1. Note the start of the request
      2. Search the index with the query and the number of the call
      3. Convert the results into the result models
      4. Write the record of the request with `log_request`

      Requirements:
      - The type annotations of the parameters and of the result are part of the contract — the MCP server derives the schema of the tool from them
      - The record carries the number of results asked for, the number found and the best score

      Apply `searching` for the search.
      Apply `pydantic` for the conversion.
      Apply `request_records` for the record.

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  MCP tool of the search.
```

#### Usage Files

No usage files in this cell.
### 16. Cell: `sententia/mcp/files` — modified

#### Change Summary

- **Imports:** `sententia/endpoints` — Usages added: `tool`; added `sententia/observability` (Types: `log_request`; Usages: `request_records`)
- **Usages:** unchanged
- **Types added:** none
- **Types removed:** none
- **Types changed:** `FilesTool` — method added `expected_failure(error: Exception) -> text:str | None`; method annotation changed `execute(path: str) -> result:FilesToolResult`; annotations rewritten | `FilesToolResult` — property annotation changed `source -> str`; property annotation changed `text -> str`; annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** none in this cell

#### Location Files

- `files.py`: `MCPTool::FilesTool(storage: Storage)`
- `models.py`: `FilesToolResult()`

#### CODEMANIFEST

Path: `sententia/mcp/files/CODEMANIFEST`

```yaml
Imports:
  - Types:
      - MCPTool
    Usages:
      - tool
    From: sententia/endpoints
  - Types:
      - Storage
    Usages:
      - reading
    From: sententia/storage
  - Types:
      - log_request
    Usages:
      - request_records
    From: sententia/observability

Usages:
  conventions: .goga/usages/conventions.md
  pydantic: .goga/usages/cooks/pydantic.md
  hexagonal: .goga/usages/cooks/hexagonal.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell is the MCP tool files: it translates a call of files into a read of one file of the knowledge base and the content into the result of the tool.
  The cell holds no business logic — it converts data, writes the record of the request and describes the failures the tool expects.
  Apply `pydantic` for the result model and for the conversion of the data.
  Apply `hexagonal` for the role of an adapter at the boundary of the protocol.
  Apply `tool` for the contract of a tool and its expected failures.
  Apply `reading` for reading a file.
  Apply `request_records` for the record of a request.

---

"FilesToolResult()":
  location: models.py
  annotations: |
    Result of the files tool — the content of one file.

    Apply `pydantic` for the model.
  properties:
    "text -> str": |
      Text of the file.
    "source -> str": |
      Path of the file.

"MCPTool::FilesTool(storage: Storage)":
  location: files.py
  annotations: |
    MCP tool files — reads one file of the knowledge base.

    `storage`: access to the files of the knowledge base.

    The expected failures of the tool form a closed set: a file that is not available and a file that cannot be read.

    Apply `tool` for the metadata of a tool and for its expected failures.
    Apply `hexagonal` for the role of the tool.
    Apply `reading` for reading a file.
  properties:
    "name -> str": |
      "files"
    "description -> str": |
      "Read file content by path"
  methods:
    "execute(path: str) -> result:FilesToolResult": |
      Read one file.

      `path`: relative path of the file.
      `result`: the text of the file and its path.

      Algorithm:
      1. Note the start of the request
      2. Read the file through the storage
      3. Convert the content into the result model
      4. Write the record of the request with `log_request`

      Requirements:
      - A file that is not found or cannot be decoded raises the error of the storage; a file that cannot be read raises PermissionError
      - Each expected failure is written to the record of the request before it is raised

      Apply `reading` for the read.
      Apply `pydantic` for the conversion.
      Apply `request_records` for the record.

    "expected_failure(error: Exception) -> text:str | None": |
      Name the failures the tool expects.

      `error`: the failure raised when the tool is executed.
      `text`: "File not found: <path>" when `error` is FileNotFoundError or the error of the decoding — UnicodeDecodeError; "Access denied: <path>" when `error` is PermissionError; None for any other failure.

      Requirements:
      - The text is written for the model and lets it react — for example by finding the right path through a search

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  MCP tool of the files.
```

#### Usage Files

No usage files in this cell.
### 17. Cell: `sententia/api/ask` — modified

#### Change Summary

- **Imports:** added `sententia/llm/provider` (Types: `LLMProviderError`; Usages: none); added `sententia/observability` (Types: `log_request`; Usages: `request_records`); `sententia/rag` — Types added: `RagPipeline`; removed `sententia/index`; removed `sententia/llm`
- **Usages:** added: `fastapi`
- **Types added:** none
- **Types removed:** none
- **Types changed:** `AskRequest` — property annotation changed `query -> str`; property annotation changed `top -> int | None`; annotations rewritten | `AskResource` — declaration `RESTResource::AskResource(index: Index, llm_provider: OpenaiProvider | AnthropicProvider, top: int = 10)` → `RESTResource::AskResource(rag: RagPipeline)`; method annotation changed `post(request: AskRequest) -> response:AskResponse`; annotations rewritten | `AskResponse` — property added `sources -> list[str]`; property removed `sources -> list`; property annotation changed `answer -> str`; annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** none in this cell

#### Location Files

- `ask.py`: `RESTResource::AskResource(rag: RagPipeline)`
- `models.py`: `AskRequest()`, `AskResponse()`

#### CODEMANIFEST

Path: `sententia/api/ask/CODEMANIFEST`

```yaml
Imports:
  - Types:
      - RESTResource
    From: sententia/endpoints
  - Types:
      - RagPipeline
    Usages:
      - asking
    From: sententia/rag
  - Types:
      - LLMProviderError
    From: sententia/llm/provider
  - Types:
      - log_request
    Usages:
      - request_records
    From: sententia/observability

Usages:
  conventions: .goga/usages/conventions.md
  pydantic: .goga/usages/cooks/pydantic.md
  hexagonal: .goga/usages/cooks/hexagonal.md
  fastapi: .goga/usages/cooks/fastapi.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell is the REST adapter of the question answering: it translates POST /ask into a question to the RAG pipeline and the answer into the response of the protocol.
  The cell holds no business logic — it routes, converts data, writes the record of the request and translates the failures the protocol has a status for.
  Apply `pydantic` for the request and response models and for the conversion of the data.
  Apply `hexagonal` for the role of an adapter at the boundary of the protocol.
  Apply `fastapi` for the HTTP error of a request that cannot be served.
  Apply `asking` for the question to the RAG pipeline.
  Apply `request_records` for the record of a request.

---

"AskRequest()":
  location: models.py
  annotations: |
    Request model of POST /ask.

    Apply `pydantic` for the model.
  properties:
    "query -> str": |
      The question of the user.
    "top -> int | None": |
      Number of context chunks. None — the number the pipeline is configured with.

"AskResponse()":
  location: models.py
  annotations: |
    Response model of POST /ask.

    Apply `pydantic` for the model.
  properties:
    "answer -> str": |
      Text of the answer, or the no-data text when the knowledge base has no data.
    "sources -> list[str]": |
      Paths of the files the answer is based on; empty when there is no data.

"RESTResource::AskResource(rag: RagPipeline)":
  location: ask.py
  annotations: |
    REST resource of the question answering — POST /ask.

    `rag`: the RAG pipeline that answers.

    Apply `hexagonal` for the role of the resource.
    Apply `asking` for the call of the pipeline.
  properties:
    "url_rule -> str": |
      "/ask"
  methods:
    "post(request: AskRequest) -> response:AskResponse": |
      Handle a question.

      `request`: the question and, when set, the number of context chunks.
      `response`: the answer and its sources.

      Algorithm:
      1. Note the start of the request
      2. Ask the RAG pipeline — with the number of context chunks of the request when it is set
      3. Convert the answer into the response model
      4. Write the record of the request with `log_request`

      Requirements:
      - A question with no data is a regular answer — the no-data text and no source
      - An unavailable LLM — `LLMProviderError` — answers 502; the failure is written to the record of the request before the status is returned
      - The record carries the number of context chunks asked for and the number of sources

      Apply `asking` for the call of the pipeline.
      Apply `fastapi` for the status of a failure.
      Apply `pydantic` for the conversion.
      Apply `request_records` for the record.

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  REST adapter of the question answering.
```

#### Usage Files

No usage files in this cell.
### 18. Cell: `sententia/mcp/ask` — modified

#### Change Summary

- **Imports:** `sententia/endpoints` — Usages added: `tool`; added `sententia/llm/provider` (Types: `LLMProviderError`; Usages: none); added `sententia/observability` (Types: `log_request`; Usages: `request_records`); `sententia/rag` — Types added: `RagPipeline`; removed `sententia/index`; removed `sententia/llm`
- **Usages:** unchanged
- **Types added:** none
- **Types removed:** none
- **Types changed:** `AskTool` — declaration `MCPTool::AskTool(index: Index, llm_provider: OpenaiProvider | AnthropicProvider, top: int = 10)` → `MCPTool::AskTool(rag: RagPipeline)`; method added `expected_failure(error: Exception) -> text:str | None`; method annotation changed `execute(query: str, top: int | None = None) -> result:AskToolResult`; annotations rewritten | `AskToolResult` — property added `sources -> list[str]`; property removed `sources -> list`; property annotation changed `answer -> str`; annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** none in this cell

#### Location Files

- `ask.py`: `MCPTool::AskTool(rag: RagPipeline)`
- `models.py`: `AskToolResult()`

#### CODEMANIFEST

Path: `sententia/mcp/ask/CODEMANIFEST`

```yaml
Imports:
  - Types:
      - MCPTool
    Usages:
      - tool
    From: sententia/endpoints
  - Types:
      - RagPipeline
    Usages:
      - asking
    From: sententia/rag
  - Types:
      - LLMProviderError
    From: sententia/llm/provider
  - Types:
      - log_request
    Usages:
      - request_records
    From: sententia/observability

Usages:
  conventions: .goga/usages/conventions.md
  pydantic: .goga/usages/cooks/pydantic.md
  hexagonal: .goga/usages/cooks/hexagonal.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell is the MCP tool ask: it translates a call of ask into a question to the RAG pipeline and the answer into the result of the tool.
  The cell holds no business logic — it converts data, writes the record of the request and describes the failure the tool expects.
  Apply `pydantic` for the result model and for the conversion of the data.
  Apply `hexagonal` for the role of an adapter at the boundary of the protocol.
  Apply `tool` for the contract of a tool and its expected failures.
  Apply `asking` for the question to the RAG pipeline.
  Apply `request_records` for the record of a request.

---

"AskToolResult()":
  location: models.py
  annotations: |
    Result of the ask tool — the answer to one question.

    Apply `pydantic` for the model.
  properties:
    "answer -> str": |
      Text of the answer, or the no-data text when the knowledge base has no data.
    "sources -> list[str]": |
      Paths of the files the answer is based on; empty when there is no data.

"MCPTool::AskTool(rag: RagPipeline)":
  location: ask.py
  annotations: |
    MCP tool ask — answers a question from the knowledge base.

    `rag`: the RAG pipeline that answers.

    The tool expects one failure: an unavailable LLM.

    Apply `tool` for the metadata of a tool and for its expected failures.
    Apply `hexagonal` for the role of the tool.
    Apply `asking` for the call of the pipeline.
  properties:
    "name -> str": |
      "ask"
    "description -> str": |
      "Ask a question and get an answer based on indexed documents"
  methods:
    "execute(query: str, top: int | None = None) -> result:AskToolResult": |
      Answer a question.

      `query`: the question.
      `top`: number of context chunks. None — the number the pipeline is configured with.
      `result`: the answer and its sources.

      Algorithm:
      1. Note the start of the request
      2. Ask the RAG pipeline — with the number of context chunks of the call when it is set
      3. Convert the answer into the result model
      4. Write the record of the request with `log_request`

      Requirements:
      - A question with no data is a regular result — the no-data text and no source
      - An unavailable LLM — `LLMProviderError` — leaves the tool as it is, after the failure is written to the record of the request
      - The type annotations of the parameters and of the result are part of the contract — the MCP server derives the schema of the tool from them

      Apply `asking` for the call of the pipeline.
      Apply `pydantic` for the conversion.
      Apply `request_records` for the record.

    "expected_failure(error: Exception) -> text:str | None": |
      Name the failure the tool expects.

      `error`: the failure raised when the tool is executed.
      `text`: "LLM unavailable" for `LLMProviderError`; None for any other failure.

      Requirements:
      - The text is written for the model and says that the question cannot be answered now

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  MCP tool of the question answering.
```

#### Usage Files

No usage files in this cell.
### 19. Cell: `sententia/api` — modified

#### Change Summary

- **Imports:** unchanged
- **Usages:** unchanged
- **Types added:** none
- **Types removed:** none
- **Types changed:** none
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** rewritten: `ask_resource.md`, `files_resource.md`, `search_resource.md`

#### Location Files

- `None`: `->SearchResource`, `->AskResource`, `->FilesResource`

#### CODEMANIFEST

Path: `sententia/api/CODEMANIFEST`

```yaml
Imports:
  - Types:
      - SearchResource
    From: sententia/api/search
  - Types:
      - AskResource
    From: sententia/api/ask
  - Types:
      - FilesResource
    From: sententia/api/files

Usages:
  conventions: .goga/usages/conventions.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell is the facade of the REST adapters: it gives the consumer the three resources of the service.

---

->SearchResource: {}
->AskResource: {}
->FilesResource: {}

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  Access to the REST resources of the service.
```

#### Usage Files

**`sententia/api/.usages/ask_resource.md`** — rewritten (replace the file on disk)

````markdown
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
````

**`sententia/api/.usages/files_resource.md`** — rewritten (replace the file on disk)

````markdown
# FilesResource — REST File Resource

## Purpose

`FilesResource` is the REST adapter of the file access (GET /files/{path:path}). It reads one file of the knowledge
base and returns a `FileResponse`.

## Usage

```python
from sententia.api.files import FilesResource
from sententia.storage import Storage

resource = FilesResource(storage=Storage(directory_path="/data/docs"))
result = resource.get(path="docs/auth.md")
# result.text — the file contents
# result.source — the file path
```

## Error Handling

| Failure                                     | Status |
|---------------------------------------------|--------|
| The file is not found or cannot be decoded  | 404    |
| The file cannot be read                     | 403    |
| The path leaves the root directory          | 404    |
| The file is inside an excluded directory    | 404    |

Every request writes one record at INFO with the operation `files`, the path and the duration; a failed request adds
the name of the failure.

## Rules

- The resource holds no business logic: it reads the file through the storage and converts the content.
- Only `.md` files inside the knowledge base are served.
````

**`sententia/api/.usages/search_resource.md`** — rewritten (replace the file on disk)

````markdown
# SearchResource — REST Search Resource

## Purpose

`SearchResource` is the REST adapter of the search (POST /search). It takes a `SearchRequest`, delegates the search to
the index and returns a `SearchResponse`.

## Usage

```python
from sententia.api.search import SearchRequest, SearchResource, SearchResponse

resource = SearchResource(index=index)
response = resource.post(SearchRequest(query="как настроить авторизацию?", top=10))
for item in response.results:
    print(item.source, item.score, item.text[:80])
```

## Constructor Parameters

- `index: Index` — the index the search runs on

## Request Model

`SearchRequest`:

- `query: str` — search query string (defaults to `""`)
- `top: int` — number of results, range 1–100 (defaults to `10`)

## Response Model

`SearchResponse`:

- `results: list[SearchResultItem]` — the results, sorted by score from the highest

`SearchResultItem`:

- `text: str` — text of the chunk
- `source: str` — path of the file the chunk comes from
- `score: float` — relevance score

## Record of a Request

Every request writes one record at INFO with the operation `search`, the number of results asked for and found, and the
duration. The query text and the best score appear at DEBUG only.

## Rules

- The resource holds no business logic: it converts the request, calls the index and converts the result.
- The status is always 200 — a search does not fail on an empty knowledge base, it returns no results.
````

### 20. Cell: `sententia/mcp` — modified

#### Change Summary

- **Imports:** unchanged
- **Usages:** removed: `mcp`
- **Types added:** none
- **Types removed:** none
- **Types changed:** none
- **Global annotations:** rewritten
- **Footer:** Author, Description changed
- **Usage files:** rewritten: `ask_tool.md`, `files_tool.md`, `search_tool.md`

#### Location Files

- `None`: `->SearchTool`, `->AskTool`, `->FilesTool`

#### CODEMANIFEST

Path: `sententia/mcp/CODEMANIFEST`

```yaml
Imports:
  - Types:
      - SearchTool
    From: sententia/mcp/search
  - Types:
      - AskTool
    From: sententia/mcp/ask
  - Types:
      - FilesTool
    From: sententia/mcp/files

Usages:
  conventions: .goga/usages/conventions.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This cell is the facade of the MCP tools: it gives the consumer the three tools of the service.

---

->SearchTool: {}
->AskTool: {}
->FilesTool: {}

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  Access to the MCP tools of the service.
```

#### Usage Files

**`sententia/mcp/.usages/ask_tool.md`** — rewritten (replace the file on disk)

````markdown
# AskTool — MCP Question-Answer Tool

## Purpose

`AskTool` is the MCP tool that answers a question from the knowledge base through a RAG pipeline.

## Usage

```python
from sententia.mcp.ask import AskTool

tool = AskTool(rag=RagPipeline(index=index, llm_provider=provider))
result = tool.execute(query="how to configure authorization?")
# → AskToolResult(answer="To configure...", sources=["docs/auth.md", "docs/setup.md"])

# Override the number of context chunks
result = tool.execute(query="how to configure authorization?", top=5)
```

## What an MCP Client Sees

| Element    | Value                                          |
|------------|------------------------------------------------|
| Name       | `ask`                                          |
| Title      | `ask`                                          |
| Hints      | Read-only, idempotent, closed-world            |
| Parameters | `query: str`, `top: int \| None = None`        |
| Result     | `AskToolResult` — `answer` and `sources`       |

## Error Handling

| Situation                      | What the model received                                        |
|--------------------------------|----------------------------------------------------------------|
| The knowledge base has no data | A regular result: the no-data text and an empty list of sources |
| The LLM is unavailable         | A tool error with the text `LLM unavailable`                    |
| Any other failure              | A generic tool error; the details go to the server log          |

When the tool is called directly, `execute` raises `LLMProviderError` from `sententia.llm.provider` when the LLM is
unavailable. The application container turns it into the tool error at registration — `expected_failure` names the
failure.

Every call writes one record at INFO with the operation `ask`, the number of context chunks asked for, the number of
sources and the duration. The question text appears at DEBUG only.

## Rules

- The tool holds no business logic: it converts the call, asks the pipeline and converts the result.
````

**`sententia/mcp/.usages/files_tool.md`** — rewritten (replace the file on disk)

````markdown
# FilesTool — MCP File Reader Tool

## Purpose

`FilesTool` is the MCP tool that reads one file of the knowledge base by path.

## Usage

```python
from sententia.mcp.files import FilesTool

tool = FilesTool(storage=storage)
content = tool.execute(path="docs/auth.md")
# → FilesToolResult(text="# Authorization\n...", source="docs/auth.md")
```

## What an MCP Client Sees

| Element    | Value                                   |
|------------|-----------------------------------------|
| Name       | `files`                                 |
| Title      | `files`                                 |
| Hints      | Read-only, idempotent, closed-world     |
| Parameters | `path: str`                             |
| Result     | `FilesToolResult` — `text` and `source` |

## Error Handling

| Situation                                  | What the model receives                              |
|--------------------------------------------|------------------------------------------------------|
| The file is not found or cannot be decoded | A tool error: `File not found: <path>`               |
| The file cannot be read                    | A tool error: `Access denied: <path>`                |
| Any other failure                          | A generic tool error; the details go to the server log |

When the tool is called directly, `execute` raises the error of the storage — `FileNotFoundError` or `PermissionError`.
The application container turns it into the tool error at registration; `expected_failure` names the failures.

Every call writes one record at INFO with the operation `files`, the path and the duration; a failed call adds the name
of the failure.

## Rules

- The tool holds no business logic: it reads the file through the storage and converts the content.
- Only `.md` files inside the knowledge base are served; a file of an excluded directory is not found.
````

**`sententia/mcp/.usages/search_tool.md`** — rewritten (replace the file on disk)

````markdown
# SearchTool — MCP Search Tool

## Purpose

`SearchTool` is the MCP tool that searches the knowledge base. It retrieves the chunks that match a query and returns
them with text, source and relevance score.

## Usage

```python
from sententia.mcp.search import SearchTool

tool = SearchTool(index=index)
results = tool.execute(query="how to configure authorization", top=10)
# → [SearchToolResult(text="...", source="docs/auth.md", score=0.95), ...]
```

## What an MCP Client Sees

| Element    | Value                                                                            |
|------------|----------------------------------------------------------------------------------|
| Name       | `search`                                                                         |
| Title      | `search`                                                                         |
| Hints      | Read-only, idempotent, closed-world                                              |
| Parameters | `query: str`, `top: int = 10`                                                    |
| Result     | One text block per result, each one compact JSON with `text`, `source` and `score` |

## Record of a Request

Every call writes one record at INFO with the operation `search`, the number of results asked for and found, and the
duration. The query text and the best score appear at DEBUG only.

## Rules

- The tool holds no business logic: it converts the call, searches the index and converts the result.
- The type annotations of `execute` are part of the contract: the MCP server derives the schema of the tool from them.
````

### 21. Cell: `sententia` — modified

#### Change Summary

- **Imports:** `sententia/app` — Types added: `McpServerInfo`; Usages added: `health`; `sententia/config` — Types added: `SententiaConfigError`; `sententia/index` — Types added: `Index`, `IndexBuildError`, `IndexSettings`; Usages added: `index_file`; `sententia/llm` — Types added: `AnthropicProvider`, `OpenaiProvider`; added `sententia/observability` (Types: `apply_logging_config`, `build_logging_config`; Usages: `logging_setup`); added `sententia/rag` (Types: `RagPipeline`; Usages: `asking`); `sententia/storage` — Types added: `Storage`
- **Usages:** added: `logging`
- **Types added:** none
- **Types removed:** none
- **Types changed:** `main` — annotations rewritten
- **Global annotations:** rewritten
- **Footer:** Description changed
- **Usage files:** rewritten: `api_reference.md`, `getting_started.md`, `mcp_reference.md`

#### Location Files

- `__main__.py`: `main(argv: list[str] | None = None) -> void:None`

#### CODEMANIFEST

Path: `sententia/CODEMANIFEST`

```yaml
Imports:
  - Types:
      - SententiaConfig
      - SententiaConfigError
    Usages:
      - configuration
    From: sententia/config
  - Types:
      - ParseCliResult
      - parse_cli_args
    Usages:
      - cli
    From: sententia/cli
  - Types:
      - build_logging_config
      - apply_logging_config
    Usages:
      - logging_setup
    From: sententia/observability
  - Types:
      - Storage
    Usages:
      - reading
    From: sententia/storage
  - Types:
      - Index
      - IndexSettings
      - IndexBuildError
    Usages:
      - indexing
      - index_file
    From: sententia/index
  - Types:
      - OpenaiProvider
      - AnthropicProvider
    Usages:
      - openai_provider
      - anthropic_provider
    From: sententia/llm
  - Types:
      - RagPipeline
    Usages:
      - asking
    From: sententia/rag
  - Types:
      - SententiaApp
      - McpServerInfo
    Usages:
      - app
      - running
      - health
    From: sententia/app
  - Usages:
      - tool
      - resource
    From: sententia/endpoints
  - Usages:
      - search_resource
      - ask_resource
      - files_resource
    From: sententia/api
  - Usages:
      - search_tool
      - ask_tool
      - files_tool
    From: sententia/mcp

Usages:
  conventions: .goga/usages/conventions.md
  logging: .goga/usages/cooks/logging.md

Annotations: |
  Use `conventions` for code writing rules and testing.

  This is the root cell of the Sententia service. It owns the entry point — the routine that assembles the service from its cells and starts it.
  The cell creates every component from one configuration and hands each component what it needs; it holds no logic of the domain itself.
  A failure at the start reaches the operator as one clear message and a non-zero exit code — never as a traceback.
  Apply `configuration` for the settings.
  Apply `logging_setup` for the logs of the standalone service.
  Apply `logging` for the records of the start.
  Apply `indexing`, `asking`, `openai_provider` and `anthropic_provider` for creating the components of the domain.
  Apply `app`, `running` and `health` for the container.
  Apply `resource` and `tool` for the registration of the endpoints.

---

"main(argv: list[str] | None = None) -> void:None":
  location: __main__.py
  annotations: |
    Entry point of the standalone service: it assembles the service and runs it until it stops.

    `argv`: command-line arguments. When None, the routine reads sys.argv.

    Algorithm:
    1. Read the command line with `parse_cli_args` and keep the `ParseCliResult`
    2. Create the `SententiaConfig` from the env file and the overrides of the command line
    3. Build the logging configuration from the log settings with `build_logging_config`, and apply it to the process with `apply_logging_config`
    4. Warn about unknown variables of the settings, and write the record "service starting" with the mode and the main settings — without secrets
    5. Read the version of the server from the metadata of the package; when it is unknown, take 0.0.0 and warn
    6. Create the `Storage` with the excluded directories, the `IndexSettings` and the `Index`
    7. Create the LLM provider for the protocol of the configuration — `OpenaiProvider` for openai and ollama, `AnthropicProvider` for anthropic
    8. Create the `RagPipeline` with the prompt template, the no-data text and the default number of context chunks
    9. Create the `SententiaApp` with the transport settings, the server metadata as `McpServerInfo`, the refresh of the index as the periodic job with its interval, and the health report of the index
    10. Register the endpoints of the mode — REST resources, or MCP tools
    11. Run the server with the host and the port of the configuration
    12. After the server stops, close the LLM provider

    Failure at the start:
    - An invalid configuration — `SententiaConfigError` — or an index that cannot be created — `IndexBuildError` — is reported: the message goes to the error stream, and the program ends with the code 1

    Requirements:
    - The service starts without command-line arguments when the required settings come from the environment or the env file
    - The logging configuration is in effect before the first component is created, so that the records of the start have the form of the service
    - The LLM token appears in no record
    - A mistake on the command line ends the program with the code 2, as the parser does; any other failure at the start with the code 1

    Apply `cli` for the overrides of the command line.
    Apply `configuration` for the configuration.
    Apply `logging_setup` for the logging configuration, and `logging` for the records of the start.
    Apply `reading` for the storage, `indexing` and `index_file` for the index and its file, `asking` for the RAG pipeline, `openai_provider` and `anthropic_provider` for the LLM.
    Apply `app`, `running` and `health` for the container.
    Apply `resource`, `search_resource`, `ask_resource` and `files_resource` for the REST mode.
    Apply `tool`, `search_tool`, `ask_tool` and `files_tool` for the MCP mode.

---

Author: Goga
CreatedAt: 16/05/26
Description: |
  Entry point of the service.
```

#### Usage Files

**`sententia/.usages/api_reference.md`** — rewritten (replace the file on disk)

````markdown
# API Reference

What the REST API exchanges with its clients. Base URL: `http://<host>:<port>`. For the author of a REST client.

## POST /search

Search for relevant documents.

Request (`SearchRequest`):

```json
{"query": "text", "top": 10}
```

Response (`SearchResponse`):

```json
{"results": [{"text": "...", "source": "file.md", "score": 0.95}]}
```

Always 200; an empty knowledge base gives an empty list.

## POST /ask

Answer generation (RAG).

Request (`AskRequest`):

```json
{"query": "question text", "top": 5}
```

`top` is optional — the default of the server applies when it is not set.

Response (`AskResponse`):

```json
{"answer": "...", "sources": ["file1.md", "file2.md"]}
```

| Situation                      | Result                                                   |
|--------------------------------|----------------------------------------------------------|
| The knowledge base has no data | 200 — the no-data text as `answer`, `sources` is `[]`     |
| The LLM is unavailable         | 502                                                      |

## GET /files/<path>

File contents.

Response (`FileResponse`):

```json
{"text": "contents", "source": "path/to/file.md"}
```

| Failure                                    | Status |
|--------------------------------------------|--------|
| The file is not found or cannot be decoded | 404    |
| The file cannot be read                    | 403    |
| The path leaves the root directory         | 404    |
| The file is inside an excluded directory   | 404    |

## GET /health

The state of the service, without authentication.

```json
{"status": "ok", "last_save_error": null, "chunks": 156, "stale": false, "checked_at": "2026-12-24T16:33:14+00:00"}
```

Always 200, whatever the report says:

| Field             | Meaning                                                |
|-------------------|--------------------------------------------------------|
| `status`          | `ok`, or `degraded` while the last save attempt failed |
| `last_save_error` | `null`, or the text of the last save error             |
| `chunks`          | Number of chunks in the index in use                   |
| `stale`           | Whether the index is considered stale                  |
| `checked_at`      | Time of the last staleness check — UTC, ISO 8601       |
````

**`sententia/.usages/getting_started.md`** — rewritten (replace the file on disk)

````markdown
# Quick Start

How the standalone service is started. For the operator who runs it.

Everything is configured through `SENTENTIA_*` variables and the env file. The command line is optional — every argument
only overrides the environment.

## From an Env File

Create `.env` in the working directory:

```bash
SENTENTIA_DATA_DIR=/path/to/markdown/docs
SENTENTIA_LLM_PROTOCOL=openai
SENTENTIA_LLM_URL=https://api.openai.com
SENTENTIA_LLM_MODEL=gpt-4
SENTENTIA_LLM_TOKEN=sk-...
```

Start without arguments:

```bash
sententia
```

The REST API is available at http://localhost:8000.

## With Ollama — No Token

```bash
SENTENTIA_DATA_DIR=/path/to/markdown/docs \
SENTENTIA_LLM_PROTOCOL=ollama \
SENTENTIA_LLM_URL=http://localhost:11434 \
SENTENTIA_LLM_MODEL=llama3 sententia
```

## Overrides on the Command Line

```bash
sententia /path/to/markdown/docs --llm-protocol openai --llm-url https://api.openai.com --llm-model gpt-4
sententia --mcp --port 9000
sententia --env-file /path/to/prod.env
```

Priority: command line > environment variables > env file > defaults.

## MCP Mode

```bash
sententia --mcp
```

The MCP server listens on `http://<host>:<port>/mcp`; `GET /health` answers on the same port.

## What You See

- Logs go to the error stream as JSON lines by default: the start record, `index loaded`, `index built` or `index rebuilt`,
  and one record per request.
- `GET /health` reports the state of the index — `status`, `last_save_error`, `chunks`, `stale`, `checked_at`.

## When the Start Fails

The message goes to the error stream, the exit code is 1, and there is no traceback:

```
SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)
SENTENTIA_LLM_PROTOCOL: 'gpt' — expected one of: openai, anthropic, ollama
```

A model that cannot be loaded stops the start the same way and names the model:

```
embedding model 'intfloat/multilingual-e5-small' cannot be loaded — check the name, the network access or the local path
```

A mistake on the command line ends with the code 2.

## Good to Know

- The index is checked every `SENTENTIA_REFRESH_INTERVAL` seconds — 60 by default — and rebuilt when the files changed.
- An unknown `SENTENTIA_*` variable produces a warning; the service starts.
- A file that cannot be read or decoded is skipped with a warning.
````

**`sententia/.usages/mcp_reference.md`** — rewritten (replace the file on disk)

````markdown
# MCP Reference

What the MCP server exchanges with its clients. For the author of an MCP client and for the assistant that uses the
server.

The server speaks Streamable HTTP. The endpoint is `http://<host>:<port>/mcp`; it answers with JSON by default, and
every request stands alone.

## The Server

On connection the client learns:

| Element      | Value                                                                                          |
|--------------|------------------------------------------------------------------------------------------------|
| Name         | `Sententia`                                                                                    |
| Title        | `Sententia`                                                                                    |
| Instructions | Search first, then ask; read full pages with files; answer in the language of the question      |
| Website      | `https://qarium.github.io/sententia/`                                                          |
| Version      | The version of the package                                                                     |

## The Tools

Every tool is read-only, idempotent and closed-world: the tools read the local knowledge base and change nothing. A
result is compact JSON; a list of results gives one text block per item.

### search

Retrieve relevant documents.

Parameters: `query: str`, `top: int = 10`

Result: `[{"text": "...", "source": "file.md", "score": 0.95}, ...]`

### ask

Answer questions using RAG.

Parameters: `query: str`, `top: int | None = None`

Result: `{"answer": "...", "sources": ["file1.md", "file2.md"]}` — or the no-data text with no sources when the
knowledge base is empty.

### files

Read file contents.

Parameters: `path: str`

Result: `{"text": "contents", "source": "path/to/file.md"}`

## Failures

| Situation                                 | What the model received                       |
|-------------------------------------------|-----------------------------------------------|
| A file is not found or cannot be decoded  | A tool error: `File not found: <path>`        |
| A file cannot be read                     | A tool error: `Access denied: <path>`         |
| The LLM is unavailable                    | A tool error: `LLM unavailable`               |
| Any other failure                         | A generic tool error; the details go to the server log |

## Health

`GET /health` answers on the same port, next to the MCP endpoint — with the same report as in REST mode.
````

## Dependency Map

```
Level 0  observability · config · cli · endpoints · storage · llm/provider        (leaves)
Level 1  index (→ storage) · llm/anthropic, llm/openai (→ llm/provider) · app (→ endpoints, observability)
Level 2  llm (→ llm/anthropic, llm/openai) · rag (→ index, llm, llm/provider)
Level 3  api/search (→ endpoints, index, observability) · api/files, mcp/files (→ endpoints, storage, observability)
         mcp/search (→ endpoints, index, observability) · api/ask, mcp/ask (→ endpoints, rag, llm/provider, observability)
Level 4  api (→ api/search, api/ask, api/files) · mcp (→ mcp/search, mcp/ask, mcp/files)   (facades)
Level 5  sententia (→ config, cli, observability, storage, index, llm, rag, app; practices of endpoints, api, mcp)

What flows along the connections:
observability ── log_request, request_records ─────────► api/*, mcp/*
observability ── build_logging_config, apply_logging_config, logging_setup ──► sententia
observability ── apply_logging_config, logging_setup ──► app
storage ── Storage, reading ──────────────────────────► index, api/files, mcp/files, sententia
llm/provider ── Provider, LLMProviderError, retry_after_seconds, implementing ──► llm/anthropic, llm/openai
llm/provider ── Provider ──────────────────────────────► rag
llm/provider ── LLMProviderError ──────────────────────► api/ask, mcp/ask
llm/anthropic, llm/openai ── OpenaiProvider, AnthropicProvider ──► llm (embedded)
llm ── llm_generating ─────────────────────────────────► rag
llm ── OpenaiProvider, AnthropicProvider, openai_provider, anthropic_provider ──► sententia
index ── Index, searching ─────────────────────────────► rag, api/search, mcp/search
index ── Index, IndexSettings, IndexBuildError, indexing, index_file ──► sententia
endpoints ── RESTResource, MCPTool, ToolHints ─────────► app
endpoints ── RESTResource ─────────────────────────────► api/search, api/ask, api/files
endpoints ── MCPTool, tool ────────────────────────────► mcp/search, mcp/ask, mcp/files
rag ── RagPipeline, asking ────────────────────────────► api/ask, mcp/ask, sententia
app ── SententiaApp, McpServerInfo, app, running, health ──► sententia
config ── SententiaConfig, SententiaConfigError, configuration ──► sententia
cli ── ParseCliResult, parse_cli_args, cli ────────────► sententia
api ── search_resource, ask_resource, files_resource ──► sententia
mcp ── search_tool, ask_tool, files_tool ──────────────► sententia
```

## Verification Checklist

After each cell is materialized:

1. `goga lint` reports 0 errors for the cell.
2. The `Imports` of the cell resolve: every `From` names a cell that exists, every imported type is declared or embedded there, every imported practice is a file in its `.usages/`.
3. Every practice of the header `Usages` and of `Imports.Usages` is referenced in at least one annotation of the cell.
4. Every backtick reference in an annotation resolves inside its own node — to an import, a practice, a type of the file, or a parameter of the same signature.
5. Every `location` is a file name with an extension at the level of the CODEMANIFEST.
6. The usage files of the cell exist with the content of this plan; the key of an imported practice equals the file name without the extension.

After the last cell:

7. `goga lint` reports 21 cells and 0 errors; `goga schema` shows `sententia/observability` with 5 types.
8. No cell imports from a cell that imports it.
9. The 27 cell-level usage files are on disk: 5 new (`logging_setup.md`, `request_records.md`, `implementing.md`, `index_file.md`, `health.md`); `sententia/endpoints/.usages/resource.md` is unchanged.
10. The three usage files of the root cell (`getting_started.md`, `api_reference.md`, `mcp_reference.md`) are documentation of the service — no cell imports the root, as before.

For the stages that implement the contracts:

11. The public names of the library stay importable from where they are exported today: the twenty names of `sententia.__all__`, `SententiaConfig` from `sententia.config`, `parse_cli_args` from `sententia.cli`. The file `sententia/__init__.py` is not declared by the root CODEMANIFEST and is not changed by this plan.
12. The wording of the default prompt template and of the default no-data text is the wording already present in `sententia/rag`; the contract fixes their structure (RAG-2, D13, D14), not a new wording. The configuration keeps the same two texts as its defaults — a test checks that they are equal.
13. Work outside the cells is listed in the task (`task.md`): the platform and dependency bounds in `pyproject.toml`, the CI matrix, README and the nine documentation pages. The bounds of `pyproject.toml` are in place before cell 2 and cell 11.
