# Sententia Operational Readiness

## Problem

Sententia is a search and RAG engine over local Markdown files with two access modes — a REST API and an MCP server for AI assistants. In its current state it cannot be reliably deployed and operated:

- **Stale answers.** The persisted index is loaded whenever its file exists, without a check against the current files, and it cannot be updated while the service is running. Search results and answers silently stop matching the documentation.
- **Broken and opaque MCP mode.** The MCP mode does not work on the current MCP SDK (2.x), and the server gives an AI assistant no guidance on what it is for and how to use its tools.
- **Rigid indexing and RAG.** What is indexed and how cannot be adapted to a knowledge base: code samples are excluded, chunking and the embedding model are fixed, and one file with a broken encoding aborts the whole indexing. The answering instruction is fixed as well.
- **Configuration that fights the operator.** The service cannot be fully configured from the environment — the command line demands flags even when everything is set in `.env` — and invalid or missing settings surface as runtime failures instead of clear errors.
- **Not observable, not resilient.** There is no health check and no logging, and a transient LLM API failure (429, 5xx) fails the user's question immediately.
- **Leaky knowledge-base boundary.** Service folders created by external tools get indexed and are readable through file access.

**Who is affected and how.** A developer who deploys Sententia — as a standalone service or as a library — for an AI assistant or a REST client does not get a predictable and monitorable service. Downstream, the assistant's end users receive outdated or invented answers, and the operator has no way to notice or diagnose it.

### Current State

| Area | Behaviour today |
|------|-----------------|
| Index | A persisted index is loaded when its file exists and is internally consistent; there is no check against the files and no update while running. The save is not atomic. Code blocks are removed. Chunk size 600, overlap 60 and the embedding model `intfloat/multilingual-e5-base` are fixed. An undecodable file aborts the whole indexing. |
| MCP | Built on the MCP SDK 1.x API. On Python ≥ 3.11 the dependency resolves to SDK 2.x, where that API no longer exists, so the MCP mode fails at startup. The server and the tools expose only a name and a description. |
| Configuration | Environment variables and `.env` are read, but the command line requires the data directory and three LLM flags. Types and requiredness are not validated. |
| Operations | No `/health` and no logs. A new HTTP connection per LLM request, a fixed 30 s timeout, no retries, `max_tokens` 4096 fixed for Anthropic. |
| Storage | Every `.md` file is listed recursively, including service folders. |
| RAG | A fixed Russian prompt. The LLM is called even when the search returns nothing. |

## Users

**Primary user — the developer who deploys Sententia.** Runs it as a standalone service (the `sententia` command) or embeds it as a library. Wants to describe the whole setup once through the environment and get a predictable, observable service: an index that is always up to date, clear error messages, a health check and logs, and no failures on transient LLM errors. In library use the developer decides themself when the index is refreshed.

**AI assistant (MCP client).** Calls `search`, `ask` and `files` on behalf of an end user. Needs to understand from the first connection what the server is for and in which order the tools are meant to be used, and to get predictable results and errors it can react to.

**REST API consumer.** An application or an agent using the REST endpoints, with the same needs as the assistant.

**End user.** Asks a question through the assistant or the REST API; expects an answer based on the current documentation, with references to sources, and an honest "no data" when the knowledge base is empty or the model finds the context insufficient.

Two usage contexts differ and are served by defaults: the standalone service keeps its index fresh by itself, while a library host controls refreshing itself and keeps control of its own logging.

## Goals

1. **Freshness without manual intervention.** Search and answers reflect the current state of the files both after restarts and while the service is running. The index cannot be broken by a parallel update or an interrupted save.
2. **Dependable MCP integration.** An assistant uses Sententia over MCP on the current SDK and immediately understands what the server is for and in which order to apply the tools. It gets predictable results and errors.
3. **Search tuned to the knowledge base.** The operator decides what and how is indexed: code samples included by default, chunk size and overlap, embedding model. One defective file does not prevent the rest from being indexed.
4. **Environment-only configuration with clear errors.** The service is fully configurable through `SENTENTIA_*` / `.env` without mandatory flags. An invalid or missing setting is clearly reported before the service starts serving requests.
5. **Observability and resilience.** The operator sees whether the service is alive and what is happening (health, structured logs). A transient LLM API failure does not fail the user's question.
6. **Clean knowledge-base boundary.** Only meaningful documents are indexed and served: service folders of external tools are excluded from the index and from file access.
7. **Predictable and economical RAG.** The instruction for the model can be adapted to the base and the language. When the search returns nothing — which happens only with an empty knowledge base — the LLM is not called and the user gets an honest "no data". Otherwise the model is instructed to say so when the context is insufficient; there is no relevance threshold.

All seven goals are mandatory for this change, without a priority order.

## User Experience

### Index actuality

**Entry points.** The start of the service — standalone or embedded — and, while it is running, the periodic refresh or a host's call to `refresh()`.

**Start with a persisted index.**

| Situation | What happens |
|-----------|--------------|
| Files and indexing parameters are unchanged | The persisted index is loaded; nothing is rebuilt |
| Files changed, or an indexing setting or the exclusion list changed | The index is rebuilt and saved; the changed setting takes effect |
| Persisted data is missing, incomplete, damaged or from an earlier version | The index is rebuilt and saved |

Saving never leaves a half-written index: when the process is interrupted during a save, the previously saved index stays complete and usable.

**Refresh while requests are being served.** Requests continue to be served from the current index. The rebuilt index becomes visible in one step when it is ready and is then saved in persistent mode. `refresh()` reports whether it rebuilt the index.

If the files change during a rebuild, the result is dropped: nothing changes for requests, the index stays known as stale (`is_stale()`), and the next refresh rebuilds. Dropping is a normal outcome, not an error.

**Periodic refresh.** The application container (`SententiaApp`) can keep the index fresh by itself. With a refresh interval greater than zero, a background check runs every interval seconds while the server is running and refreshes the index when it is stale. The first check happens one interval after the start, because at startup the index is built or loaded anyway. With a zero interval there is no background refresh, and the host decides when to call `refresh()`. The standalone service uses 60 seconds by default.

A failure in a background check or rebuild is logged and stops neither the service nor the background refresh; the next check repeats the attempt.

**Failure — the index cannot be saved.** The service keeps answering from the index held in memory. The operator sees an error in the logs and a degraded state with the error text in `/health`.

### Indexing and file access

**Indexing settings.** The operator decides whether code blocks are indexed (yes by default), the chunk size and overlap, the embedding model, and the text prefixes added to indexed chunks and to queries. The defaults for chunking, the model and the prefixes keep today's values.

**An undecodable file.** A file whose content cannot be decoded is skipped; every other file is indexed, and a warning naming the file is logged. Through `files` the undecodable file stays unavailable ("not found"), as today.

**Excluded directories.** The operator lists directory-name suffixes to exclude. The list is empty by default, so nothing changes until it is configured; the documentation gives an example (`.git`, `.obsidian`, `.next`, `.prev`). A directory at any depth whose name ends with one of the suffixes is excluded together with all of its content: its files are not indexed, changes inside them do not make the index stale, and reading them through file access answers "not found". A file is never matched by suffix: `wiki.next.md` is not affected.

### Configuration

**One source.** Everything is configured through `SENTENTIA_*` variables and `.env`. The command line is optional: the service starts without arguments when the required settings come from the environment or the env-file, and every existing argument only overrides. No flags are added for new settings.

**Validated before the service starts.** Types and requiredness are checked when the configuration is created — before the embedding model is loaded, before indexing starts and before the server accepts requests. An error names the setting, states what is wrong and what is expected, for example:

- `SENTENTIA_LLM_PROTOCOL: 'gpt' — expected one of: openai, anthropic, ollama`
- `SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)`

Started from the command line, the service prints the message to stderr and exits with a non-zero code, without a traceback. Used as a library, configuration creation raises an error carrying the same message. Secret values are never printed.

**Data directory.** It must exist; an empty directory is allowed, for a first run before the files arrive.

**Unknown variables.** Unknown `SENTENTIA_*` names in the environment or in the env-file produce a startup warning listing them; the service starts.

**Embedding model cannot be loaded.** The service does not start and reports a clear error naming the model, in the same way as other startup errors.

### MCP server

**Same tools on the current SDK.** For a client, nothing changes in the tools: `search`, `ask` and `files` keep their parameters and result format, served over Streamable HTTP. Three transport aspects become configurable — JSON responses instead of SSE (on by default), stateless HTTP (on by default) and the endpoint path (`/mcp` by default).

**Server metadata.** On connection (`initialize`) the client receives the server name `Sententia`, a title, instructions for the model, a website URL, the server version and, when configured, icons.

**Default instructions.** The default text is in English and tells the model to use `search` first, then `ask`, to use `files` to read the full source page by a path from the results, and to answer in the language of the user's question. A configured value replaces the default completely.

**Tool metadata.** In `tools/list` every tool carries a title and annotations stating that it is read-only, idempotent and closed-world: all three tools read the local knowledge base and change nothing.

**Failure — a tool cannot do its job.**

| Situation | What the model receives |
|-----------|-------------------------|
| File not found or access denied (`files`); LLM unavailable (`ask`) | A tool error with a clear text it can react to, for example by finding the right path through `search` |
| Unexpected internal failure | A generic tool error without details; the details go to the server log |

### Health

`GET /health` is available in both modes on the same host and port — in MCP mode next to the MCP endpoint — without authentication. It always answers with HTTP 200 and a machine-readable report that a probe and an operator read alike:

| Field | Meaning |
|-------|---------|
| `status` | `ok`, or `degraded` while the last save attempt failed |
| `last_save_error` | `null`, or the text of the last save error |
| `chunks` | Number of chunks in the index currently in use — shows "index is empty" |
| `stale` | Whether the index is considered stale |
| `checked_at` | Time of the last staleness check — shows how fresh that judgement is |

The report never waits for a running rebuild. `stale` and `checked_at` come from the most recent staleness check — at startup and by the periodic refresh — and are not recomputed on request; with a zero refresh interval only the startup check is available.

### Logging

**Structured by default.** Logs are machine-readable JSON lines carrying contextual metadata, so they can be filtered and aggregated. For development, a text format can be selected.

**What is logged.**

| Level | Events |
|-------|--------|
| INFO | Start (mode, host and port, main settings without secrets) and stop; index built, loaded or rebuilt (number of files and chunks, duration); an obsolete metadata file found next to the index, ignored; results of background staleness checks; every `search`, `ask` and `files` request — through REST and through MCP tools alike: operation, parameters without the query text, number of results, duration |
| WARNING | Skipped file that cannot be read or decoded; repeated LLM request; unknown `SENTENTIA_*` variables; discarded rebuild; a non-empty index replaced by an empty one |
| ERROR | Failed index save; unhandled request error |
| DEBUG | Query text; the score of the best search result; request and response details |

The LLM token is never logged at any level.

**Whose configuration applies.** A host can pass its own logging configuration when starting the server (`run()`); it then applies to the whole process, including the logs of the web server and the MCP SDK, so everything has one format. When nothing is passed, the service leaves the host's logging untouched. The standalone service takes its log level and format from the environment.

### LLM requests

**Resilient requests.** Connections to the LLM API are reused between requests. When the LLM API answers with 429 or a 5xx status, or the connection fails (refused, dropped, reset), the request is repeated up to the configured number of attempts (3 by default). The pause between attempts grows; when the API sends `Retry-After`, that value is honoured within the time that remains for the request. Attempts and pauses together take at most sixty seconds, or the configured timeout when that is larger. Every repeated attempt is logged as a warning.

A timeout is not repeated: waiting another full timeout is pointless.

**Failure — the LLM stays unavailable.** After the last attempt the request fails as today: REST `/ask` answers 502, and the MCP `ask` tool returns an error stating that the LLM is unavailable. An `ask` request that gets no place among the concurrent LLM requests fails the same way at once: only a fixed number of them runs at a time, so that search and file access keep free worker threads.

**Timeout and token limit.** The maximum waiting time for the answer (30 seconds by default) and the maximum number of tokens of the answer are configurable.

### RAG

**Adaptable instruction.** The prompt is a configurable text template with placeholders for the context and the question. The default is the current prompt with an added instruction to answer in the language of the question.

**Question with no relevant documents.** When the search returns nothing, the LLM is not called. `ask` returns a regular result — not an error — with an empty list of sources and a configurable "no data" text as the answer, both through REST and through MCP.

## Requirements

### Index actuality (Goal 1)

| ID | Requirement |
|----|-------------|
| IDX-1 | **Reuse only a matching index.** In persistent mode an existing persisted index is reused only when it still corresponds to its sources: the content of the indexed files and the indexing parameters — embedding model, passage prefix, query prefix, chunk size, chunk overlap, code-block setting, directory exclusions — are the same as when it was built. |
| IDX-2 | **Rebuild otherwise.** When files or parameters changed, or the persisted data is missing, incomplete, damaged or of an earlier format, the index is rebuilt from the files and the new state is saved. |
| IDX-3 | **Atomic saving.** At any moment the persisted data is either the previous complete index or the new complete index. An interrupted or failed save leaves the previously saved index complete and usable. |
| IDX-4 | **The service survives a failed save.** When the index cannot be saved — at startup or after a refresh — the service keeps answering from the index held in memory, logs the failure at ERROR level and reports it through the health endpoint. After a later successful save the health endpoint reports a healthy state again. |
| IDX-5 | **Staleness detection.** The index can report whether the sources changed since the current state was built (`is_stale()`), by the same comparison of content and parameters. |
| IDX-6 | **Refresh.** `refresh()` rebuilds the index only when it is stale. It returns `True` when the index was rebuilt and published — and, in persistent mode, saved — and `False` when there was nothing to do or the rebuild was discarded. A discarded rebuild is a normal outcome, not an error. |
| IDX-7 | **Atomic publication.** While a rebuild is running, search and `ask` are served from the current state. When the rebuild completes, the new state becomes visible in a single step: a request works with either the previous or the new state, never with a mixture. A failed rebuild leaves the current state untouched. |
| IDX-8 | **Sources changed during a rebuild.** If the files change while a rebuild is running, the rebuilt state is neither published nor saved. The previous state remains, the index reports itself as stale, and the next `refresh()` rebuilds. |
| IDX-9 | **Safe from a background thread.** `refresh()` can be called while requests are being processed. Concurrent `refresh()` calls are serialized — rebuilds never run in parallel — and never leave the index in an inconsistent state. |
| IDX-10 | **In-memory mode.** Refreshing works the same way without saving. |
| IDX-11 | **Periodic refresh.** The application container (`SententiaApp`) accepts a refresh interval in seconds. With `0` there is no background refresh and the host decides when to call `refresh()`. With a value greater than `0`, a background check runs every interval seconds while the server is running and refreshes the index when it is stale; the first check happens one interval after the start. The background refresh stops when the server stops. |
| IDX-12 | **Background failures are not fatal.** A failure in a background check or refresh is logged and stops neither the service nor the background refresh; the next check repeats the attempt. |
| IDX-13 | **Existing operations remain.** Forced full rebuild (`index_directory()`), saving, loading and the in-memory mode remain available to library users. |

### Indexing (Goal 3)

| ID | Requirement |
|----|-------------|
| IND-1 | **Code blocks.** A setting controls whether fenced code blocks are indexed. It is enabled by default: code blocks stay in the indexed text and become searchable. When disabled, they are removed as today. |
| IND-2 | **Unchanged cleaning rules.** The other cleaning rules do not change: images are removed, links are reduced to their text, heading markup is removed, whitespace is normalized. |
| IND-3 | **Chunking.** Chunk size and chunk overlap are configurable. The splitting algorithm does not change. |
| IND-4 | **Embedding model.** The embedding model is configurable. |
| IND-5 | **Prefixes.** The passage prefix (added to every indexed chunk) and the query prefix (added to every query) are configurable and may be empty. They are applied regardless of the selected model. |
| IND-6 | **Parameters are part of index identity.** All indexing settings and the directory exclusions take part in deciding whether a persisted index may be reused (IDX-1). A changed setting causes exactly one rebuild. |
| IND-7 | **A file that cannot be read is skipped.** A file whose content cannot be read or decoded — a broken encoding, permission denied, a broken symbolic link — is not indexed; every other file is. A warning naming the file is logged. Such a file never prevents startup, staleness detection, a rebuild or search, and remains inaccessible through file access ("not found"), as today. |

### Storage (Goal 6)

| ID | Requirement |
|----|-------------|
| STO-1 | **Directory exclusions.** A setting holds a list of directory-name suffixes. It is empty by default, so behaviour does not change until it is configured. |
| STO-2 | **Matching rule.** A directory at any depth whose name ends with one of the suffixes is excluded together with all of its content. Files are never matched by suffix. |
| STO-3 | **Effect.** Files of an excluded directory are not indexed, do not take part in the staleness comparison — changes inside them never cause a rebuild — and cannot be read through file access: the `files` tool and `GET /files/{path}` answer "not found". |
| STO-4 | **Existing protection remains.** Path traversal protection and the restriction to `.md` files remain in force. |

### Configuration (Goal 4)

| ID | Requirement |
|----|-------------|
| CFG-1 | **Sources and priority.** All settings come from `SENTENTIA_*` environment variables, the env-file (`.env` or the file given by `--env-file`) and command-line overrides. Priority stays: command line > environment variables > env-file > defaults. |
| CFG-2 | **No mandatory command-line arguments.** The service starts without command-line arguments when the required settings come from the environment or the env-file. Existing arguments remain available as optional overrides, including the positional data directory. No command-line flags are added for new settings. |
| CFG-3 | **Required settings.** `data_dir`, `llm_protocol`, `llm_url` and `llm_model` are always required. `llm_token` is required for `anthropic` only; it is optional for `openai` and not needed for `ollama`. |
| CFG-4 | **Data directory exists.** `data_dir` must point to an existing directory. An empty directory is allowed. |
| CFG-5 | **Types and values are validated.** Every setting is checked against its type and valid values when the configuration is created — before the embedding model is loaded, before indexing starts and before the server accepts requests. |
| CFG-6 | **Clear errors.** An invalid or missing setting is reported with its variable name, what is wrong and what is expected. Secret values are never printed. |
| CFG-7 | **How errors surface.** Started from the command line, the service prints the message to stderr and exits with a non-zero code without a traceback. Used as a library, configuration creation raises an error carrying the same message. |
| CFG-8 | **Unknown variables.** Unknown `SENTENTIA_*` names found in the environment or in the env-file produce a startup warning listing them; the service starts. |
| CFG-9 | **Embedding model cannot be loaded.** When the configured embedding model cannot be loaded, the service does not start and reports a clear error naming the model, in the same way as other startup errors. |

### MCP server (Goal 2)

| ID | Requirement |
|----|-------------|
| MCP-1 | **Current MCP SDK.** MCP mode runs on MCP SDK 2.x and serves the Streamable HTTP transport. |
| MCP-2 | **Same tools.** `search`, `ask` and `files` keep their names, parameters and result format. |
| MCP-3 | **Transport settings.** Three transport settings are configurable and are also parameters of the application container: JSON responses instead of SSE (default on), stateless HTTP (default on), and the endpoint path (default `/mcp`). Host and port are supplied when the server is started. |
| MCP-4 | **Server metadata.** On connection (`initialize`) the client receives the server name `Sententia`, a title (default `Sententia`), instructions for the model, a website URL (default the documentation site), the server version taken from the package metadata, and icons when configured. |
| MCP-5 | **Default instructions.** The default instructions are written in English and tell the model to use `search` first, then `ask`, to use `files` for reading the full source page by a path from the results, and to answer in the language of the user's question. A configured value replaces the default completely. |
| MCP-6 | **Icons.** Icons are optional and given as a list of URLs. Only the URL of each icon is used. |
| MCP-7 | **Tool metadata.** In `tools/list` every tool carries a title — by default equal to its name — and annotations stating that it is read-only, idempotent and closed-world, because all three tools read the local knowledge base and change nothing. |
| MCP-8 | **Expected failures stay informative.** A file that is not found or cannot be accessed (`files`) and an unavailable LLM (`ask`) are returned to the model as tool errors with a clear text it can react to. |
| MCP-9 | **Unexpected failures stay private.** An unexpected internal failure reaches the model as a generic tool error without details; the details go to the server log. |
| MCP-10 | **Covered by tests and documentation.** The server metadata visible in `initialize` and the tool metadata visible in `tools/list` are covered by tests. README, `docs/mcp-tools.md` and `.goga/usages/cooks/mcp.md` describe the migrated MCP mode. |

### Health (Goal 5)

| ID | Requirement |
|----|-------------|
| OPS-1 | **Health endpoint.** `GET /health` is available in both modes on the same host and port — in MCP mode next to the MCP endpoint — without authentication. It always answers with HTTP 200. |
| OPS-2 | **Health report.** The machine-readable body contains `status` (`ok` or `degraded`), `last_save_error` (`null` or the text of the error), `chunks` (the number of chunks in the index currently in use), `stale` (whether the index is considered stale) and `checked_at` (the time of the last staleness check). The state is `degraded` while the last save attempt failed, and returns to `ok` after a successful save. |
| OPS-3 | **Never blocks.** The health report never waits for a running rebuild and describes the index currently in use. `stale` and `checked_at` come from the most recent staleness check — at startup and by the periodic refresh — and are not recomputed on request. With a zero refresh interval only the startup check is available. |

### Logging (Goal 5)

| ID | Requirement |
|----|-------------|
| LOG-1 | **Structured by default.** Logs are structured and machine-readable, in JSON by default, and carry contextual metadata. |
| LOG-2 | **Events and levels.** The service logs the events listed in the table below at the stated levels. Every `search`, `ask` and `files` request is logged the same way for REST and for MCP tools. The LLM token is never logged at any level. |
| LOG-3 | **Host configuration.** `run()` accepts a logging configuration from the host. When provided, it applies to the whole process, including the logs of the web server and the MCP SDK, so everything has one format. When not provided, the service leaves the host's logging untouched. |
| LOG-4 | **Command-line settings.** For the standalone service the log level and the log format are configurable through the environment. |

| Level | Events |
|-------|--------|
| INFO | Start (mode, host and port, main settings without secrets) and stop; index built, loaded or rebuilt (number of files and chunks, duration); an obsolete metadata file found next to the index, ignored; results of background staleness checks; every `search`, `ask` and `files` request: operation, parameters without the query text, number of results, duration |
| WARNING | Skipped file that cannot be read or decoded; repeated LLM request; unknown `SENTENTIA_*` variables; discarded rebuild; a non-empty index replaced by an empty one |
| ERROR | Failed index save; unhandled request error |
| DEBUG | Query text; the score of the best search result; request and response details |

### LLM requests (Goal 5)

| ID | Requirement |
|----|-------------|
| LLM-1 | **Reused connections.** Connections to the LLM API are reused between requests instead of being opened for every request. Both providers behave the same. |
| LLM-2 | **What is repeated.** A request is repeated when the LLM API answers with 429 or a 5xx status, and when the connection fails (refused, dropped, reset). A timeout is not repeated, nor are other client errors. |
| LLM-3 | **Attempts and pauses.** A request is tried at most a configurable number of times (default 3). The pause between attempts grows (half a second, then a second, and so on) up to thirty seconds; when the API sends `Retry-After`, that value is honoured within the time that remains for the request. Attempts and pauses together take at most sixty seconds, or the configured timeout when that is larger. |
| LLM-4 | **Visibility and outcome.** Every repeated attempt is logged as a warning. When the last attempt fails, the request fails as today: REST `/ask` answers 502 and the MCP `ask` tool returns an error stating that the LLM is unavailable. |
| LLM-5 | **Timeout.** The maximum waiting time for the LLM response is configurable and defaults to 30 seconds. |
| LLM-6 | **Token limit.** The maximum number of tokens of the answer is configurable. By default it is not sent to `openai` and `ollama`; for `anthropic` the default is 4096, as today. A configured value is sent to the provider in use. |
| LLM-7 | **Limited concurrent LLM requests.** At most a fixed number of LLM requests run at the same time — fewer than the server has worker threads. An `ask` request that gets no place fails at once with the same error as after the last attempt, instead of waiting, so that search, file access and `/health` keep free worker threads during an LLM failure. |

### RAG (Goal 7)

| ID | Requirement |
|----|-------------|
| RAG-1 | **Prompt template.** The prompt is a configurable text template. It must contain the placeholders `{context}` and `{query}`; the optional placeholder `{fallback}` is replaced with the no-data text (RAG-4). A template without a required placeholder is a configuration error. |
| RAG-2 | **Default template.** The default template is the current prompt, with the context and the question wrapped in `<context>` and `<question>` tags instead of backtick fences, and with an added instruction to answer in the language of the question. |
| RAG-3 | **No LLM call without context.** When the search returns no chunks — which happens only with an empty index; results are not filtered by a relevance score — the LLM is not called. `ask` returns a regular result — through REST and MCP alike — with an empty list of sources and the no-data text as the answer. |
| RAG-4 | **No-data text.** The text returned instead of an answer is configurable; the default is the phrase used today. |
| RAG-5 | **Default number of context chunks.** The number of chunks passed to the LLM when the request does not set `top` is configurable. The request's `top` still takes precedence. |

### Settings

Names of existing settings do not change.

| Variable | Change |
|----------|--------|
| `SENTENTIA_DATA_DIR` | Required; must be an existing directory |
| `SENTENTIA_INDEX_PATH` | Unchanged |
| `SENTENTIA_LLM_PROTOCOL` | Required; one of `openai`, `anthropic`, `ollama` |
| `SENTENTIA_LLM_URL`, `SENTENTIA_LLM_MODEL` | Required |
| `SENTENTIA_LLM_TOKEN` | Required for `anthropic` only |
| `SENTENTIA_MCP`, `SENTENTIA_HOST`, `SENTENTIA_PORT` | Unchanged |

New settings — available only through `SENTENTIA_*` and `.env`:

| Area | Variable | Default | Notes |
|------|----------|---------|-------|
| Index | `SENTENTIA_REFRESH_INTERVAL` | `60` for the standalone service, `0` for library use | Seconds; integer ≥ 0; `0` disables the background refresh |
| | `SENTENTIA_INDEX_CODE_BLOCKS` | `true` | |
| | `SENTENTIA_CHUNK_SIZE` | `600` | Integer > 0 |
| | `SENTENTIA_CHUNK_OVERLAP` | `60` | Integer ≥ 0, less than the chunk size |
| | `SENTENTIA_EMBEDDER_MODEL` | `intfloat/multilingual-e5-base` | |
| | `SENTENTIA_PASSAGE_PREFIX` | `passage:` followed by a space | The trailing space is part of the value |
| | `SENTENTIA_QUERY_PREFIX` | `query:` followed by a space | The trailing space is part of the value |
| | `SENTENTIA_EXCLUDE_DIR_SUFFIXES` | empty | Comma-separated; matched against the end of a directory name at any depth |
| MCP | `SENTENTIA_MCP_TITLE` | `Sententia` | |
| | `SENTENTIA_MCP_INSTRUCTIONS` | English default text (MCP-5) | Replaces the default completely |
| | `SENTENTIA_MCP_WEBSITE_URL` | `https://qarium.github.io/sententia/` | |
| | `SENTENTIA_MCP_ICONS` | not set | Comma-separated URLs |
| | `SENTENTIA_MCP_JSON_RESPONSE` | `true` | |
| | `SENTENTIA_MCP_STATELESS_HTTP` | `true` | |
| | `SENTENTIA_MCP_PATH` | `/mcp` | Must start with `/` |
| RAG | `SENTENTIA_ASK_TOP` | `10` | Integer ≥ 1 |
| | `SENTENTIA_RAG_PROMPT` | Current prompt, with the context and the question wrapped in `<context>` and `<question>` tags, plus the language instruction | Multi-line; written in quotes in `.env`; placeholders `{context}`, `{query}`, `{fallback}` |
| | `SENTENTIA_RAG_NO_ANSWER` | "Недостаточно данных для ответа на данный вопрос" | |
| LLM | `SENTENTIA_LLM_TIMEOUT` | `30` | Seconds; number > 0 |
| | `SENTENTIA_LLM_MAX_TOKENS` | not set (`4096` for `anthropic`) | Integer > 0 when set |
| | `SENTENTIA_LLM_ATTEMPTS` | `3` | Integer ≥ 1 |
| Logging | `SENTENTIA_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL` |
| | `SENTENTIA_LOG_FORMAT` | `json` | `json` or `text` |

### Documentation and tests

| ID | Requirement |
|----|-------------|
| DOC-1 | **Documentation.** README, the documentation site pages (`index`, `configuration`, `getting-started`, `indexing-and-search`, `mcp-tools`, `rag-pipeline`, `llm-providers`, `storage`, `rest-api`) and the project usages describe all new settings and behaviour. The directory exclusions come with an example list (`.git`, `.obsidian`, `.next`, `.prev`). |
| DOC-2 | **Python version.** The package requires Python 3.11 or newer: `requires-python` and the classifiers no longer mention 3.10, and the project conventions say 3.11 or newer. |
| DOC-3 | **Tests.** New behaviour is covered by tests following the project conventions. |

## Constraints

### Imposed by the request

- MCP mode is built on MCP SDK 2.x; the package depends on `mcp>=2.4.0,<3`.
- The package requires Python ≥ 3.11.
- Configuration is done through `SENTENTIA_*` variables and `.env`; command-line arguments only override.
- The server version sent to MCP clients is taken from the package metadata and is not configurable.
- Host and port are passed when the server is started (`run()`); the application container does not hold them.
- Logging follows the project conventions: structured, with contextual metadata, machine-readable, without secrets; log levels reflect operational importance.

### Existing behaviour to preserve

- REST endpoints `POST /search`, `POST /ask` and `GET /files/{path}` keep their request and response formats and error codes (502 on LLM failure, 404 and 403 on file access).
- MCP tools keep their names, parameters and result format.
- The two modes remain mutually exclusive and expose the same behaviour over the same knowledge base.
- Configuration priority (command line > environment > env-file > defaults) and `--env-file` remain.
- The library stays usable directly: `Index`, `Storage`, `ask`, the LLM providers and `SententiaApp` remain public.
- File access keeps the path traversal protection and the `.md` restriction.
- REST and MCP adapters only translate requests and results; they contain no business logic.
- Project conventions for code and tests remain in force, with two changes: the Python version line says 3.11 or newer, and the logging rule names standard `logging` with the project's JSON formatter instead of `structlog`.

### Accepted changes

Decided together with this change:

- Search results change by default: code blocks become indexed.
- A persisted index created by an earlier version is rebuilt once, on its first start.
- The default RAG prompt gains the instruction to answer in the language of the question.
- The standalone service refreshes its index every 60 seconds by default.
- A missing Anthropic token is reported at startup instead of at the first question.

### Explicitly given up

- Support for Python 3.10.
- Compatibility with MCP SDK 1.x.
- Search results identical to today's.

## Scope

### In Scope

1. **Index actuality.** Comparison of a persisted index with file contents and indexing parameters; loading or rebuilding at startup; atomic saving; staleness detection; thread-safe `refresh()`; periodic refresh in `SententiaApp`.
2. **MCP SDK 2.x.** Migration of the MCP mode and configurable transport settings.
3. **MCP metadata.** Server metadata and tool metadata; tests of `initialize` and `tools/list`; README, `docs/mcp-tools.md`, `.goga/usages/cooks/mcp.md`.
4. **Configurable indexing.** Code blocks, chunk size and overlap, embedding model, prefixes; skipping of undecodable files.
5. **Configuration from the environment.** No mandatory command-line arguments; validation of types and requiredness with clear errors; a check that the data directory exists; warning about unknown variables; all new settings.
6. **Operations.** `GET /health` in both modes; structured logging with the host's logging configuration in `run()`; LLM requests with reused connections, retries, configurable timeout and token limit.
7. **Directory exclusions.** Exclusions by directory-name suffix.
8. **RAG.** Configurable prompt template; no LLM call on an empty search; no-data text.
9. **Platform and quality.** Python ≥ 3.11 in `pyproject.toml` and the conventions; the declared minimum versions of `pydantic` and `uvicorn` raised to what `mcp` 2.4.0 requires; `pydantic-settings` is declared from 2.7 and `python-dotenv` becomes a direct dependency, both needed for the configuration; documentation for all of the above; tests of the new behaviour.

### Out of Scope

- Support for Python 3.10 and compatibility with MCP SDK 1.x.
- New command-line flags for new settings.
- Incremental indexing (re-indexing only changed files), file-system watching, and migration of persisted indexes of earlier versions (they are rebuilt).
- Other MCP transports (stdio, SSE), MCP authorization, MCP resources and prompts.
- Authorization of the REST API and `/health`; metrics and tracing.
- Changes to the contracts of the existing REST endpoints and MCP tools. New endpoints and tools other than `GET /health`.
- New LLM providers; streaming generation; per-provider settings for timeout, token limit and attempts; a configurable schedule of pauses between attempts.
- Markdown cleaning options other than the code-block setting; file types other than `.md`.
- Automatic refresh in library use by default (it is enabled by a refresh interval greater than zero).

## Success Criteria

1. **Fresh at startup.** With a persisted index: after files changed, the next start rebuilds the index and search returns the new content; with unchanged files the index is loaded without a rebuild; after an indexing setting changed it is rebuilt exactly once. After an interrupted save the previously saved index is complete and the service starts.
2. **Safe refresh.** While `refresh()` runs in a background thread, concurrent searches return a consistent result from either the previous or the new state and never fail. When files change during a rebuild, the previous state remains, `refresh()` returns `False`, `is_stale()` is true and the next `refresh()` publishes the new state.
3. **Periodic refresh.** The standalone service checks for changed files every configured interval without a restart; changes become visible after the next check plus the build time. With interval `0` no background refresh runs. A failed background refresh is logged and the next check retries.
4. **Failed save.** When saving fails, the service keeps answering, an error is logged, `/health` reports `degraded` with the error text, and the state returns to `ok` after a successful save.
5. **MCP on SDK 2.x.** The service starts in MCP mode. A client sees three tools with titles and annotations in `tools/list` and the server metadata in `initialize`. Expected failures come with a clear error text; unexpected failures with a generic one.
6. **Configuration.** `sententia` started without arguments runs from `.env`. An invalid or missing setting, a non-existing data directory or an embedding model that cannot be loaded stops the start with a clear message and a non-zero exit code before indexing begins. An unknown `SENTENTIA_*` variable produces a warning and the service starts. Every new setting takes effect from the environment.
7. **Indexing.** With default settings code blocks are found by search. The chunk, prefix and model settings change the built index. A file with a broken encoding is skipped, the other files are indexed and a warning is logged.
8. **Exclusions.** Files in excluded directories are neither indexed nor readable through `files`; changes inside them do not trigger a rebuild.
9. **Operations.** `/health` answers 200 with the agreed fields in both modes. Logs are JSON and contain start, index and request events for REST and MCP. A logging configuration passed to `run()` applies to the whole process.
10. **LLM resilience.** 429, 5xx and connection errors are retried up to the configured number of attempts with a warning per retry; a timeout is not retried. After the last attempt `/ask` answers 502 and the MCP `ask` tool returns an error. Timeout and token limit are applied as configured.
11. **RAG.** A configured prompt template is used; a template without the required placeholders is rejected. With an empty search result the LLM is not called and `ask` returns the no-data text with an empty list of sources.
12. **Documentation and tests.** README and the documentation site describe all new settings and behaviour. The full test suite passes.
