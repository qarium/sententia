# Sententia Operational Readiness

## Current State

Sententia is a search and RAG engine over local Markdown files with two access modes — REST (FastAPI) and MCP. On the branch `upd-index` (base `0.0.x`) it cannot be deployed and operated reliably.

| Area           | Behaviour today |
|----------------|-----------------|
| Index          | A persisted index is loaded whenever its two files exist and the number of vectors equals the number of chunks. It is never compared with the files and never updated while the service runs. The two files — `<index_path>` and `<index_path>.meta` — are written directly, not atomically. The embedding model, the chunk size (600), the overlap (60) and the prefixes are fixed; code blocks are removed. A file that cannot be read or decoded aborts the whole build. There are no locks and no threads. |
| MCP            | Built on the API of MCP SDK 1.x. The package allows SDK 2.x, where the old module raises `ModuleNotFoundError` at import, so the MCP mode fails to start. The server and the tools expose only a name and a description. |
| Configuration  | Nine settings; requiredness, values and the data directory are not validated — pydantic checks only the types of `port` and `mcp`, in its own message. The command line requires the data directory and three LLM flags. A missing or broken env file and a wrong value surface at run time. |
| Operations     | No `/health` endpoint and no logging in the package. Every LLM request opens a new connection with a 30 s timeout; there are no retries; the token limit of 4096 is fixed for Anthropic. |
| Storage        | Every `.md` file is listed recursively, service folders of external tools included. |
| RAG            | A fixed Russian prompt; the LLM is called even when the search returns nothing. |
| Platform       | Python >=3.10 is declared and `mcp>=1.27.0` has no upper bound in `pyproject.toml`. |

The project has 20 cells (`goga lint`: 0 errors), 45 Python modules in the package and 44 test files. The facts above were checked against the code of the branch.

Sources of this task: the PRD (`prd.md` in this directory, 65 requirements) and the accepted ADR (`adr.md`, decisions D1–D38). Requirement IDs and decision numbers below refer to them. The original `todo.md` of the topic is covered by the PRD.

## Description

Make Sententia operable — deployable, observable and resilient — in one change, along the seven mandatory goals of the PRD:

1. **Fresh index.** The persisted index is reused only when it still matches the sources: it is compared by content, saved atomically as one file, refreshed safely while requests are served, and kept fresh by a periodic check in the standalone service. Failures follow one direction — fail fast at start, degrade while running.
2. **MCP on the current SDK.** The MCP mode runs on MCP SDK 2.x with the same three tools, a configurable transport, server metadata and tool metadata, and informative expected failures.
3. **Configurable indexing.** Code blocks, chunk size, overlap, the embedding model and the prefixes are settings; a file that cannot be read is skipped.
4. **Configuration from the environment.** The service starts without command-line arguments; every setting is validated before the service starts, and all errors are reported at once in a fixed form.
5. **Observability and resilience.** `GET /health` in both modes, structured logs, and LLM requests that reuse connections, are repeated on transient failures, are bounded in time and limited in number.
6. **Clean knowledge-base boundary.** Directory exclusions by name suffix apply to the index and to file access.
7. **Predictable RAG.** A configurable prompt template, an honest "no data" answer without an LLM call, and a configurable default number of context chunks.

With them comes the platform work the goals require: Python >=3.11, honest minimum versions of the dependencies, two changes in the project conventions, documentation and tests.

The work is complete when every requirement of the PRD is met and its twelve success criteria hold.

## Scope

**In scope:**

- Index actuality (IDX-1…13): comparison of a persisted index with the file contents and the indexing parameters, loading or rebuilding at start, atomic saving in one file, staleness detection, a thread-safe `refresh()`, the periodic refresh in the application container, and the behaviour on failures (D2–D10, D36–D38).
- MCP SDK 2.x (MCP-1…3): migration of the MCP mode and the configurable transport settings (D22, D23, D27).
- MCP metadata (MCP-4…10): server metadata and tool metadata, tests of `initialize` and `tools/list`, documentation of the MCP mode (D26, D27, D34).
- Configurable indexing (IND-1…7): code blocks, chunk size and overlap, embedding model, prefixes; files that cannot be read are skipped (D11, D12, D15, D16, D37).
- Configuration from the environment (CFG-1…9): no mandatory command-line arguments, validation of types and requiredness with clear errors, the check of the env file, the warning about unknown variables, all new settings (D17–D20).
- Operations: `GET /health` in both modes (OPS-1…3, D24, D25); structured logging with the host's logging configuration (LOG-1…4, D28–D31); LLM requests with reused connections, repeats within a request budget, a limit on concurrent requests, a configurable timeout and token limit (LLM-1…7, D32, D35).
- Directory exclusions (STO-1…4).
- RAG (RAG-1…5, D12–D14, D33): the prompt template, the no-data text, no LLM call on an empty search, the default number of context chunks.
- Platform and quality (DOC-1…3): Python >=3.11 in `pyproject.toml`, the classifiers, the ruff configuration, the CI matrix and the conventions; the raised minimum versions of `pydantic`, `uvicorn` and `pydantic-settings`; `python-dotenv` as a direct dependency; documentation; tests of the new behaviour (D21).

**Out of scope:**

- Support for Python 3.10 and compatibility with MCP SDK 1.x.
- New command-line flags for new settings.
- Incremental indexing, file-system watching, and migration of persisted indexes of earlier versions (they are rebuilt).
- Other MCP transports (stdio, SSE), MCP authorization, MCP resources and prompts.
- Authorization of the REST API and `/health`; metrics and tracing.
- Changes to what the existing REST endpoints and MCP tools exchange with their clients — paths, methods, parameters, result structure and error codes (D27 names what the SDK changes by itself). The CODEMANIFEST contracts of their cells change as described under Existing Architecture. New endpoints and tools other than `GET /health`.
- New LLM providers; streaming generation; per-provider settings for timeout, token limit and attempts; a configurable schedule of pauses between attempts.
- Markdown cleaning options other than the code-block setting; file types other than `.md`.
- A relevance threshold (D12 — rejected deliberately).
- Automatic refresh in library use by default.
- The `idx` branch: it is neither merged nor a base (D1), and its deletion is not part of the task.
- The version of the package and the base branch.

## Acceptance Criteria

- Every requirement of the PRD is implemented — IDX-1…13, IND-1…7, STO-1…4, CFG-1…9, MCP-1…10, OPS-1…3, LOG-1…4, LLM-1…7, RAG-1…5, DOC-1…3 — and its twelve success criteria hold.
- New and changed behaviour is covered by tests written after the project conventions (DOC-3). The server metadata is covered by a test of `initialize`, the tool metadata by a test of `tools/list` (MCP-10).
- In a virtualenv, on Python 3.11, 3.12, 3.13 and 3.14: `pytest tests/ -x` passes.
- `ruff check sententia/` and `ruff format --check sententia/ tests/` pass.
- `goga lint` reports 0 errors for the CODEMANIFEST files.
- The public names of the library still import from where they are exported today: the twenty names in `sententia.__all__` — `Index`, `Storage`, `ask`, `OpenaiProvider`, `AnthropicProvider`, `SententiaApp`, `RESTResource`, `MCPTool`, the three REST resources with their request and response models, the three MCP tools — from `sententia`, `SententiaConfig` from `sententia.config` and `parse_cli_args` from `sententia.cli`. The last two are not exported by the top-level package today and need not become.
- README and the documentation pages — `index`, `configuration`, `getting-started`, `indexing-and-search`, `mcp-tools`, `rag-pipeline`, `llm-providers`, `storage`, `rest-api` — describe all new settings and behaviour; the directory exclusions come with the example list (DOC-1).
- The project usages describe the libraries as they are used after the change: the three created and nine updated practice files listed under External Dependencies are verified at acceptance, and the cell-level usages were updated together with the contracts.
- Three scenarios hold end to end, as in the success criteria of the PRD: `sententia` starts without arguments from `.env` (criterion 6); `/health` answers 200 with the agreed fields in both modes (criterion 9); an MCP client sees three tools with titles and annotations and receives informative expected failures (criterion 5).

## Stack

Versions were checked against the package index on 2026-12-24. The behaviour of the libraries was read from their sources, not run.

- **Frameworks:**
    - FastAPI `>=0.100` — the bound is unchanged; REST mode and the health route.
    - MCP Python SDK `mcp>=2.4.0,<3` — replaces `mcp>=1.27.0` (D22). It requires Python >=3.11 and brings `httpx2`, `mcp-types`, Starlette and uvicorn as its own dependencies.
    - uvicorn `>=0.31.1` — raised from `>=0.20` (D21).
    - Starlette and anyio — not declared by the project; they arrive through FastAPI and the MCP SDK.

- **Libraries:**

| Library                 | Declared today | Declared after the change | Reason                                                                                           |
|-------------------------|----------------|---------------------------|--------------------------------------------------------------------------------------------------|
| `mcp`                   | `>=1.27.0`     | `>=2.4.0,<3`              | D22                                                                                              |
| `pydantic`              | `>=2.0`        | `>=2.12`                  | required by `mcp` 2.4.x on Python below 3.15 (D21)                                               |
| `uvicorn`               | `>=0.20`       | `>=0.31.1`                | required by `mcp` 2.4.x (D21)                                                                    |
| `pydantic-settings`     | `>=2.0`        | `>=2.7`                   | `NoDecode` for comma-separated lists exists from 2.7.0                                           |
| `python-dotenv`         | transitive     | direct, `>=1.0.1`         | the env file is checked with its parser, to report the file and the line (D17)                   |
| `fastapi`               | `>=0.100`      | unchanged                 |                                                                                                  |
| `httpx`                 | `>=0.24`       | unchanged                 | the LLM providers stay on `httpx` (D23)                                                          |
| `faiss-cpu`             | `>=1.7`        | unchanged                 | the oldest release with wheels for Python >=3.10 is 1.7.2, which has the in-memory serialization |
| `sentence-transformers` | `>=2.0`        | unchanged                 |                                                                                                  |
| `numpy`                 | `>=1.24`       | unchanged                 |                                                                                                  |

    - Logging: the standard library only — `logging` with a JSON formatter and a text formatter of the project. No `structlog`, no `python-json-logger` (D28).

- **Standard library — the stack of the new behaviour; no dependency is added:**
    - `logging` and `logging.config` — the formatters, and the configuration as a dictionary for `dictConfig` (D28, D31).
    - `threading` — serialized refreshes (IDX-9) and the periodic job from the start of the server to its stop (D24).
    - `time.monotonic` — the budget of an LLM request (D32).
    - `hashlib` — SHA-256 of the file bytes (D2); `os.replace` and `tempfile` — the atomic save (D4); `zipfile` — a candidate container of the single index file; the format is chosen by the design.
    - `importlib.metadata` — the server version (D26); `json`, `pathlib`, `datetime` — the health report and its time in UTC, in ISO 8601.
    - `email.utils` — the HTTP-date form of `Retry-After` (LLM-3).
    - `asyncio` — tests of asynchronous handlers.

- **Facts the work relies on:**
    - Synchronous handlers — REST endpoints and MCP tools alike — run in the common anyio pool of 40 threads per event loop; an `async` handler does not wait for it (D25, D32, D35).
    - SDK 2.x: `FastMCP` became `MCPServer`; the transport settings, `host` and `port` are passed when the server runs, not when it is created (MCP-3); `log_level=None` is the only way to keep the SDK from configuring logging; a custom route carries an `async` handler and needs no authorization; only the text of a tool error of the SDK reaches the model (D34); the SDK generates no tool title (D27).
    - uvicorn applies its own logging configuration unless `log_config=None` is passed; its access log has a switch of its own in REST mode only — in MCP mode the SDK starts uvicorn without it; it logs an unhandled exception of a handler at ERROR with a traceback.
    - httpx: a `Client` is shared between threads; the timeout is given per request; a timeout and a connection failure are different exception classes; `Retry-After` is not handled by the library (LLM-2, LLM-3).
    - pydantic-settings skips a missing env file silently and reads its values with variable interpolation on; python-dotenv substitutes `${NAME}` in any value (D17).
    - FAISS serializes an index to a byte array in memory, so the vectors can be embedded into one container file (D4).

- **Infrastructure:** nothing new — no database, no message broker, no queue; the index is a local file that belongs to one process (D38). CI stays on GitHub Actions; the reusable test workflow receives the matrix without 3.10. The container image `qarium/goga-python-3.14` satisfies 3.11+.

- **Test tooling:** pytest `>=8.0`, pytest-cov `>=5.0`, ruff `>=0.15.0` — unchanged. The MCP mode is tested without a network: the in-process client of the SDK (`Client(server)`) connects to the server directly, and the public `list_tools` and `call_tool` of the server need no client at all. In its default mode the in-process client sends no `initialize`: a test of the server metadata (MCP-10) needs `Client(server, mode="legacy")`, which forces the `initialize` handshake. If the tests use anyio directly, it is declared in the `test` extra, as the conventions require.

- **Documentation tooling:** mkdocs and mkdocs-material — unchanged.

## External Dependencies

| Component                   | Usage file                                                   | Status                                                                       |
|-----------------------------|--------------------------------------------------------------|------------------------------------------------------------------------------|
| MCP Python SDK (`mcp`)      | `.goga/usages/cooks/mcp.md`                                  | updated — rewritten for SDK 2.x                                              |
| FastAPI                     | `.goga/usages/cooks/fastapi.md`                              | updated                                                                      |
| uvicorn                     | `.goga/usages/cooks/fastapi.md`, `.goga/usages/cooks/mcp.md` | updated — no file of its own; covered by the sections on running the servers |
| Starlette, anyio            | `.goga/usages/cooks/fastapi.md`, `.goga/usages/cooks/mcp.md` | updated — facts only; no file of their own                                   |
| Pydantic, pydantic-settings | `.goga/usages/cooks/pydantic.md`                             | updated                                                                      |
| python-dotenv               | `.goga/usages/cooks/dotenv.md`                               | created                                                                      |
| HTTPX                       | `.goga/usages/cooks/httpx.md`                                | created                                                                      |
| OpenAI API                  | `.goga/usages/cooks/openai_api.md`                           | updated                                                                      |
| Ollama API                  | `.goga/usages/cooks/ollama_api.md`                           | updated                                                                      |
| Anthropic API               | `.goga/usages/cooks/anthropic_api.md`                        | updated                                                                      |
| FAISS                       | `.goga/usages/cooks/faiss.md`                                | updated                                                                      |
| Sentence-Transformers       | `.goga/usages/cooks/sentence_transformers.md`                | updated                                                                      |
| Text chunking               | `.goga/usages/cooks/text_splitting.md`                       | existing — no change                                                         |
| Hexagonal architecture      | `.goga/usages/cooks/hexagonal.md`                            | updated                                                                      |
| Logging (standard library)  | `.goga/usages/cooks/logging.md`                              | created                                                                      |

The practice files were created and updated at the task formulation stage and are to be verified at acceptance.

The base practice `.goga/usages/conventions.md` is not a dependency, and it changed together with them, as the PRD requires: the Python version line says 3.11 in three places, and the logging rule names standard `logging` with the project's JSON formatter instead of `structlog`.

Synced usage files are managed by `goga usages sync` — reference them read-only, never create or update them in the task. The project has none.

## Risks and Constraints

**Risks**

- **One common thread pool.** Every handler is synchronous and runs in the common pool of 40 threads, and a handler does not notice that its client has gone away. A request that waits for the LLM holds a thread, and dozens of them stop search and file access. The request budget (D32), the limit on concurrent LLM requests (D35) and a health report that never waits for a thread (D25) are mandatory, not optional.
- **The price of freshness.** Every staleness check reads the whole knowledge base, and every change re-embeds the whole base — in the process that also embeds queries, with memory for two indexes at once. The build time is logged; on a large base it has to be compared with the refresh interval. Build time and memory were not measured: there is no environment with the embedding model.
- **One embedding model for two kinds of work.** A rebuild in a background thread embeds the whole base while request threads embed their queries through the same model object. The sources of Sentence-Transformers do not state that `encode()` may be called from several threads at once, and the tests mock the embedder, so only a run with the real model can show it. The design decides between serializing the calls behind a lock — a search then waits for a whole rebuild — and showing with the real model that they are safe, which is the likelier way.
- **A model is downloaded before it is loaded.** The first start with a new or changed embedding model downloads it from the Hugging Face Hub: the start waits, and it needs outgoing network access and a writable cache. Without them the service does not start and names the model (CFG-9). In an environment without outgoing network access the model is placed in the cache in advance — or given as a local path — and the service runs with `HF_HUB_OFFLINE=1`.
- **A base that changes during every build** keeps the index stale, with a warning at every check and no back-off.
- **A lost data directory looks like an empty knowledge base** (D36): a non-empty index is replaced by an empty one, and the service answers "no data" until the files return. A warning is logged; a probe has to watch `chunks`, not only `status`.
- **No authentication by design.** The service listens on all interfaces, and `/health` returns the text of the last save error, which may contain a path. It is meant for a trusted network.
- **A young SDK.** MCP SDK 2.4.1 was released on 2026-12-23. Its behaviour was read from the sources, not run; the tests of the migration are the first real check. For a local host the SDK switches on protection against DNS rebinding. Two HTTP clients, `httpx` and `httpx2`, live in one process.
- **The library changes for hosts.** Constructors gain parameters, `refresh()` raises on a failure (D7), a configuration created in code is validated as well (D20), and python-dotenv substitutes `${NAME}` in values of the env file unless interpolation is switched off — while D13 promises that other braces are plain text. This is an open point for the design.
- **The test environment.** The tests need Python 3.11+ and, for real indexing, the embedding model; the existing tests mock the embedder.

**Constraints**

- Imposed by the request: MCP mode on MCP SDK 2.x; Python >=3.11; configuration through `SENTENTIA_*` and `.env`, with the command line only overriding; the server version comes from the package metadata and is not configurable; `host` and `port` are passed when the server is started; logging follows the conventions.
- Existing behaviour to preserve: the formats and error codes of the REST endpoints (502, 404, 403); the names, parameters and result structure of the MCP tools — their text becomes compact JSON instead of indented (D27); two mutually exclusive modes with the same behaviour; the configuration priority and `--env-file`; the library stays public; the path traversal protection and the `.md` restriction; adapters only translate requests and results; the conventions in force, with their two changes.
- Accepted changes: code blocks are indexed by default; a persisted index of an earlier version is rebuilt once, at its first start; the default prompt gains the language instruction; the standalone service refreshes the index every 60 seconds by default; a missing Anthropic token is reported at start.
- Given up: Python 3.10, MCP SDK 1.x, search results identical to today's.
- Of this task: it contains no code examples and builds no architecture. Signatures, the placement of new types and the format of the index file are designed on the next stages.

## Scope Estimate

Single task. No decomposition: the whole change is designed and built in the topic `2026/upd-index` (branch `upd-index`, base `0.0.x`).

Scale: 65 requirements in ten groups; 38 decisions of the ADR; 23 new settings next to the 9 existing; 17 of the 20 cells affected; most of the 45 modules of package code; 44 test files to update and extend; README, nine documentation pages, the CI matrix, the conventions and the practice files.

Why one task and not several:

- The seven goals are mandatory and have no priority order, and the success criteria of the PRD cut across all areas.
- All areas read one configuration and meet in the same cells — the configuration, the application container and the entry point. Separate branches would conflict in these files and in the documentation.
- The shared things — the health report, the helper that writes request records, the periodic job, the failure "LLM unavailable" — have to be the same for REST and MCP; one architecture pass guarantees it.
- The PRD and the ADR exist only in this topic.

What has to be there before what — an order for the planning stage, not a plan:

1. The platform — Python 3.11, the dependency bounds, ruff, the CI matrix. It comes first: `mcp` 2.4.0 requires 3.11. From the moment the dependency changes, the MCP mode stays broken until the migration to SDK 2.x is done.
2. The migration to MCP SDK 2.x — before every test of the new behaviour of the MCP mode.
3. The settings of the configuration — before the areas that read them.
4. The state of the index — before the health report and the periodic job.
5. The logging configuration and the shared helper — in effect before the first start-up record, and before request records in the adapters.
6. The assembly in the entry point — last; the documentation with each area.

## Existing Architecture

The project has 20 cells (`goga schema`). Seventeen are affected; the three facades `sententia/llm`, `sententia/api` and `sententia/mcp` only re-export types and do not change.

| Cell | Contract today | What the change brings |
|------|----------------|------------------------|
| `sententia` — root | `main`, the assembly routine | Overrides from an optional command line; all configuration errors at once, printed to stderr, exit code 1 without a traceback (CFG-7, D18) — a start-up error of another kind, an embedding model that cannot be loaded, surfaces the same way (CFG-9); the warning about unknown variables (CFG-8); the periodic job with its interval and the one source of the health report, handed to the container (D24, IDX-11); the server version from the package metadata (D26); the logging configuration built from the log settings (D31, LOG-4) |
| `sententia/config` | `SententiaConfig` — nine settings | 32 settings, 23 of them new; validation of types, values and requiredness; all errors at once in a fixed form — the type errors raised by pydantic itself included; the env file checked (CFG-1…9, D17–D20) |
| `sententia/cli` | `parse_cli_args`, `ParseCliResult` | Every argument optional — an override only; errors of the parser keep exit code 2 (CFG-2, D18) |
| `sententia/app` | `SententiaApp` — the HTTP container without domain dependencies | Health in both modes (OPS-1…3, D25); the periodic job from the start of the server to its stop (D24); the logging configuration from the host (LOG-3, D31); the transport settings as parameters of the container, which passes them with `host` and `port` to the SDK when the server runs, and the server metadata handed over by the entry point (MCP-3, MCP-4); the title and the annotations of a tool passed to the SDK (MCP-7, D27) |
| `sententia/endpoints` | `RESTResource`, `MCPTool` | The title and the annotations of a tool (MCP-7); expected failures told from unexpected ones (MCP-8, MCP-9, D34) |
| `sententia/storage` | `Storage` — listing and reading of `.md` files | Directory exclusions by name suffix (STO-1…4); the file bytes for the fingerprint (D2); reading a file that cannot be read still raises, and symbolic links stay as they are (D15, D16, IND-7) |
| `sententia/index` | `Index` — build, search, save, load | The identity of an index and persistence in one file (IDX-1…3, D3, D4); staleness, refresh, publication and the behaviour on failures (IDX-4…13, D5–D10, D36–D38); the indexing settings (IND-1…7, D11); a file that cannot be read is skipped with a warning at every build (D15, D37); an obsolete metadata file next to the index is reported at INFO (LOG-2); the embedding model is loaded here, and a model that cannot be loaded is reported as a start-up error that names it (CFG-9); the facts of the health report (OPS-2, OPS-3); the best score at DEBUG (D12) |
| `sententia/llm/provider` | `Provider` — the base interface and `generate` | Reused connections and repeats within a request budget (LLM-1…6, D32); the failure "LLM unavailable" (LLM-4, D34); the limit on concurrent LLM requests (LLM-7, D35) — its mechanism and its place are open |
| `sententia/llm/anthropic`, `sententia/llm/openai` | The two providers | A shared client, the timeout, the token limit (LLM-1, LLM-5, LLM-6); a warning per repeated attempt (LLM-4) |
| `sententia/rag` | `ask` — the RAG pipeline | The prompt template and the no-data text (RAG-1…4, D13, D14, D33); no LLM call on an empty search; the default number of context chunks from the settings (RAG-5) |
| `sententia/api/search`, `sententia/api/ask`, `sententia/api/files` | The REST adapters | Request records (LOG-2, D30); excluded directories answer "not found" (STO-3); the ask adapter follows the changes of the RAG pipeline; the status codes do not change |
| `sententia/mcp/search`, `sententia/mcp/ask`, `sententia/mcp/files` | The MCP tool adapters | Request records (LOG-2, D30); the title and the annotations (MCP-7); expected failures as tool errors with their text (MCP-8, D34); unexpected ones private (MCP-9) |
| `sententia/llm`, `sententia/api`, `sententia/mcp` | Facades — re-exports | No change |

**Links between the cells — what has to pass along each one**

1. **Settings to the cells.** Today the entry point passes `data_dir` to storage and `index_path` to the index, chooses the provider by the LLM protocol and passes `llm_url`, `llm_model` and `llm_token` to it, passes a fixed default of 10 context chunks to the ask adapters, uses `mcp` to choose the adapters to register, and passes `host` and `port` to the container. The change adds: the exclusions — to storage; the embedding model, both prefixes, the chunk size, the overlap and the code-block setting — to the index; the prompt template, the no-data text and the default number of context chunks — to the ask adapters and through them to the RAG pipeline (the entry point does not import `sententia/rag` today); the timeout, the number of attempts and the token limit — to the providers; the transport settings, the server metadata and the refresh interval — to the container; the log level and the log format — to the logging configuration.
2. **Storage to index.** The list of files, the bytes of every file for the fingerprint (D2), and a file that cannot be read: storage raises, the index skips the file with a warning at every build (D15, D37).
3. **Index to the entry point.** A model that cannot be loaded is reported as a start-up error that names the model, like the configuration errors (CFG-9).
4. **Index to the health report.** `status`, `last_save_error`, `chunks`, `stale` and `checked_at` (OPS-2) reach the container through the one report source that the entry point hands over (D24). The report never waits for a rebuild or for a thread of the pool (OPS-3, D25).
5. **The periodic job.** The entry point hands the container a job and its interval; the first run is one interval after the start, and it lives from the start of the server to its stop (D24, IDX-11). A failure of the job is logged and stops neither the service nor the job (IDX-12).
6. **The failure "LLM unavailable".** It is the same after the last attempt and when a request gets no place among the concurrent LLM requests (LLM-4, LLM-7). REST answers 502; MCP returns a tool error.
7. **Adapters to the protocol.** Request records go through one helper shared by REST and MCP (D30); the domain logs only its own events.
8. **Tool metadata.** The title and the annotations declared for a tool travel through the registration in the container to the SDK (MCP-7, D27).
9. **Logging configuration.** `run()` takes it from a host and applies it once, to the whole process, before the server starts (LOG-3, D31). The standalone service needs it earlier: its start-up records — the index built, loaded or rebuilt, a skipped file, a failed save, the warning about unknown variables — are written before the server runs and have the service's format only when the configuration is already in effect (LOG-2). There the entry point applies it before it creates the first component; what it hands to `run()` then is decided by the design. Without a configuration the service leaves logging untouched and keeps uvicorn and the SDK from configuring it.
10. **Version, host, port and transport settings.** The version comes from the package metadata (D26); `host` and `port` are passed when the server is started; the transport settings are parameters of the container (MCP-3).
11. **The start and stop records.** The start record carries the mode, host and port and the main settings without secrets (LOG-2). The entry point knows the settings; the container knows the mode, host and port.

**Gaps of the contracts — for the design stage**

- `LLMProviderError` lives in `sententia/llm/provider` and is used by four cells — the two providers and the two ask adapters — but is not declared in the CODEMANIFEST of its cell, and the adapters import it without an `Imports` entry.
- The ask adapters declare the two concrete providers from `sententia/llm` in the contract and hint at the base `Provider` from `sententia/llm/provider` in the code; the RAG pipeline imports `Provider`.

**Decisions left to the design stage**

- Where an expected failure of an MCP tool becomes a tool error of the SDK — in the tool adapters or in the registration (D34).
- The mechanism and the value of the limit on concurrent LLM requests (D35).
- The format of the single index file (D4); a `zipfile` archive is one of the options.
- In which cells the helper for request records (D30), the periodic job and the health report (D24) live.
- Which cell builds the logging configuration and applies it before the first component is created, and what the entry point passes to `run()` afterwards (D31, LOG-3).
- Whether the env file is read without variable interpolation (D13).
- Whether the entry point hands the prompt template, the no-data text and the default number of context chunks to the ask adapters, as today's link runs, or imports the RAG pipeline directly.
- The signatures of the changed constructors and methods.

**Cell-level usages**

The 22 practice files in `sententia/**/.usages/` describe today's contracts. About a dozen of them become wrong with the change — among them `configuration.md` (nine variables instead of 32), `cli.md` and `getting_started.md` (flags shown as required), `indexing.md` (an index loaded because its file exists), `tool.md` (registration without title and annotations) and `mcp_reference.md` (SSE). They are updated together with the CODEMANIFEST files on the architecture stage, where the contract and the practices of a cell are designed together. "Project usages" in DOC-1 covers both levels: these files and `.goga/usages/`.

## Notes

- **Done at the task formulation stage, to be verified at acceptance:** three practice files created (`httpx.md`, `dotenv.md`, `logging.md`), nine updated, and `conventions.md` changed in four lines — the Python version in three places and the logging rule. Two lines of the PRD and two places of the ADR were aligned with the decisions taken here: the bounds of `pydantic-settings` and the direct dependency on `python-dotenv` (PRD, In scope, item 9; ADR, D21), the home page among the documented pages (PRD, DOC-1), and variable interpolation as an open point (ADR).
- **Done at the review stage:** the order of the logging configuration is fixed (link 9) and D31 of the ADR says the same; a test of `initialize` needs the legacy mode of the in-process client (Test tooling here and the testing section of `mcp.md`); the risk of concurrent `encode()` calls is named (Risks here and the model section of `sentence_transformers.md`).
- **The `idx` branch** is a prototype, not a base (D1). It is local, has one commit on an older commit of `0.0.x`, pins `mcp<2` and stores the index in three files. Its tests of the fingerprint and of `refresh()` may serve as a starting point. Its behaviour contradicts the PRD where a rebuild is published and marked stale, where rebuilds run from one thread only, and in the three files.
- **Nothing is committed.** The history directory of the topic is not tracked by git; `todo.md` stays as it is.
- **How to read the task.** Together with the PRD, which is the acceptance document, and the ADR, which holds the decisions. Where this task and the PRD differ, the PRD wins.
- **Language of texts** (D33): English for the model and for the operator; the default prompt and the default no-data text are Russian, and both are configurable.
