# Design Document: `upd-index`

Sententia operational readiness — the architectural specification that turns the contracts of the topic `2026/upd-index` (21 cells, materialized from `arch.md`) into instructions for the implementation agent. The design fixes **what** to implement and **how**; the order of implementation belongs to the planning stage.

Sources of this document:

- Contracts: the 21 `CODEMANIFEST` files of `/workspace/sententia` (`goga lint`: 21 cells, 0 errors) and the 27 cell-level practice files.
- Acceptance documents of the topic: `prd.md` (65 requirements), `adr.md` (decisions D1–D38), `task.md`.
- Project practices: `.goga/usages/conventions.md` and the 13 files under `.goga/usages/cooks/`.
- The code of the branch `upd-index`, read file by file: 45 Python modules of the package and the 44 Python files under `tests/` (22 of them test modules).

Every statement about a third-party library below was checked against the installed sources, not assumed. The versions used for the checks: MCP SDK 2.4.1 (`mcp-types` 2.4.1), FastAPI 0.168.4, Starlette 1.11.2, uvicorn 0.58.0, httpx 0.29.0, pydantic 2.14.4, pydantic-settings 2.16.4 (the sources hook of the configuration was also exercised on 2.7.0, the declared minimum), python-dotenv 1.2.4, FAISS 1.16.1; the interpreters were Python 3.12.16 and Python 3.11.2 — the whole prototype suite passed on both. The embedding model was never loaded: a stand-in took its place, so no check of this stage involved the real model. Where a trace depends on such a fact, the fact is named in the checkpoint. The algorithms and every test of the prototype were exercised end to end on a throw-away prototype outside the project tree; the two tests added at the design review are verified by tracing only. The prototype is not a deliverable, and no file of `/workspace/sententia` or `/workspace/tests` was changed by this stage apart from the approved edit of the configuration contract and its practice file.

---

## Contract Changes

The base of the comparison is the branch `0.0.x` (merge-base `f289651`). Nothing of the change is committed yet: the working tree holds the materialized contracts. The entity-level diff was computed by script from the YAML of every `CODEMANIFEST` (new cell: 1; new entities: 14; entities changed by signature or members: 16; entities whose signature is unchanged but whose contract text changed: 12; deleted entities: 0).

### Changed CODEMANIFEST Files

| # | Cell | Kind | Entities | Header changes |
|---|------|------|----------|----------------|
| 1 | `sententia/observability` | new cell | `JsonFormatter`, `TextFormatter`, `build_logging_config`, `apply_logging_config`, `log_request` | Usages `conventions`, `logging`; no Imports |
| 2 | `sententia/config` | changed | `SententiaConfig` (+23 properties), `SententiaConfigError` (new) | + Usages `dotenv`; Usages `pydantic` already present |
| 3 | `sententia/cli` | changed | `ParseCliResult` (4 properties became optional), `parse_cli_args` (text) | — |
| 4 | `sententia/endpoints` | changed | `MCPTool` (+`title`, +`annotations`, +`expected_failure`), `ToolHints` (new), `RESTResource` (text) | + Usages `pydantic`, `mcp` |
| 5 | `sententia/storage` | changed | `Storage` (constructor +`exclude_dir_suffixes`; +`exclude_dir_suffixes`, +`read_bytes`) | — |
| 6 | `sententia/llm/provider` | changed | `Provider` (constructor +`timeout`, `max_attempts`, `max_tokens`; +properties; +`request`, `close`), `LLMProviderError` (new), `retry_after_seconds` (new) | + Usages `httpx`, `logging` |
| 7 | `sententia/llm/anthropic` | changed | `Provider::AnthropicProvider` (constructor; `generate` → `request`) | + Usages `httpx`, `logging`; Imports from `sententia/llm/provider`: +`LLMProviderError`, `retry_after_seconds`, +usage `implementing` |
| 8 | `sententia/llm/openai` | changed | `Provider::OpenaiProvider` (constructor; `generate` → `request`) | same as 7 |
| 9 | `sententia/llm` | facade | re-exports `OpenaiProvider`, `AnthropicProvider` — unchanged | annotations and footer reworded |
| 10 | `sententia/index` | changed | `Index` (constructor +`settings`; +`is_stale`, `refresh`, `health`), `IndexSettings` (new), `IndexBuildError` (new) | + Usages `pydantic`, `logging` |
| 11 | `sententia/app` | changed | `SententiaApp` (constructor; +`build_mcp_server`, `health`), `McpServerInfo` (new), `PeriodicJob` (new) | + Usages `logging`, `pydantic`; + Imports `apply_logging_config`, `logging_setup` from `sententia/observability`; Imports from `sententia/endpoints` +`ToolHints` |
| 12 | `sententia/rag` | changed | `ask` (signature +`prompt_template`, `no_answer_text`), `RagPipeline` (new) | inline practice `rag_prompt` rewritten; Imports +`Provider` from `sententia/llm/provider`, +usage `llm_generating` from `sententia/llm` |
| 13 | `sententia/api/search` | changed | `SearchResource` (text), `SearchRequest`, `SearchResultItem`, `SearchResponse` (text) | + Imports `log_request`, `request_records` from `sententia/observability` |
| 14 | `sententia/api/files` | changed | `FilesResource` (text), `FileResponse` (text) | + Usages `fastapi`; + Imports `log_request`, `request_records` |
| 15 | `sententia/mcp/search` | changed | `SearchTool` (text), `SearchToolResult` (text) | + Imports `log_request`, `request_records`; +usage `tool` from `sententia/endpoints` |
| 16 | `sententia/mcp/files` | changed | `FilesTool` (+`expected_failure`), `FilesToolResult` (text) | same as 15 |
| 17 | `sententia/api/ask` | changed | `AskResource` (constructor `(index, llm_provider, top)` → `(rag)`), `AskRequest`, `AskResponse` (text) | + Usages `fastapi`; + Imports `LLMProviderError` from `sententia/llm/provider`, `log_request` from `sententia/observability`; Imports from `sententia/rag` +`RagPipeline`; − Imports `sententia/index`, `sententia/llm` |
| 18 | `sententia/mcp/ask` | changed | `AskTool` (constructor `(index, llm_provider, top)` → `(rag)`; +`expected_failure`), `AskToolResult` (text) | same as 17 plus +usage `tool` from `sententia/endpoints` |
| 19 | `sententia/api` | facade | re-exports `SearchResource`, `AskResource`, `FilesResource` — unchanged | annotations and footer reworded |
| 20 | `sententia/mcp` | facade | re-exports `SearchTool`, `AskTool`, `FilesTool` — unchanged | − Usages `mcp`; annotations and footer reworded |
| 21 | `sententia` | root | `main` (signature unchanged, algorithm rewritten) | + Usages `logging`; + Imports `sententia/observability` (`build_logging_config`, `apply_logging_config`; usage `logging_setup`), `sententia/rag` (`RagPipeline`; usage `asking`); Imports extended with types `SententiaConfigError`, `Storage`, `IndexSettings`, `IndexBuildError`, `McpServerInfo`, `OpenaiProvider`, `AnthropicProvider` and usages `index_file`, `health` |

### New Entities

- `JsonFormatter` — JSON formatter of log records; `sententia/observability/records.py`.
- `TextFormatter` — text formatter for development; `sententia/observability/records.py`.
- `build_logging_config(level, log_format) -> config: dict[str, Any]` — the logging configuration of the service; `sententia/observability/logging_config.py`.
- `apply_logging_config(config: dict[str, Any]) -> void:None` — applies a logging configuration to the whole process; `sententia/observability/logging_config.py`.
- `log_request(...) -> void:None` — the record of one request at the boundary of a protocol; `sententia/observability/records.py`.
- `SententiaConfigError(message)` — the error of an invalid configuration; `sententia/config/errors.py`.
- `ToolHints` — hints of a tool for an MCP client (`read_only`, `idempotent`, `open_world`); `sententia/endpoints/mcp.py`.
- `LLMProviderError(message, retryable=False, retry_after=None)` — the failure of a request to an LLM; `sententia/llm/provider/errors.py` (the class exists in the code today without a contract and without `message`, `retryable`, `retry_after`).
- `retry_after_seconds(response) -> seconds: float | None` — the wait the API asks for; `sententia/llm/provider/retry.py`.
- `IndexSettings` — parameters of indexing and part of the identity of an index; `sententia/index/settings.py`.
- `IndexBuildError(message)` — the error of the start of the index; `sententia/index/errors.py`.
- `McpServerInfo` — what an MCP client learns about the server; `sententia/app/models.py`.
- `PeriodicJob(job, interval)` — a routine that runs in the background while the server runs; `sententia/app/periodic.py`.
- `RagPipeline` — the RAG pipeline configured once; `sententia/rag/rag.py`.

### Changed Entities

- `SententiaConfig` — 9 settings → 32 settings plus the computed property `unknown_variables`; every setting is validated at creation; the env file is checked and read as written; failures are collected into one `SententiaConfigError`.
- `ParseCliResult` — `data_dir`, `llm_protocol`, `llm_url`, `llm_model` became `str | None`; nothing on the command line is mandatory.
- `MCPTool` — `title` (equals the name by default), `annotations` (`ToolHints`), `expected_failure(error)` (default `None`).
- `Storage` — constructor takes `exclude_dir_suffixes`; `read_bytes` added; a file outside the knowledge base raises `FileNotFoundError` where the code today raises `ValueError` for a traversal.
- `Provider` — `timeout`, `max_attempts`, `max_tokens` and the shared `client`; `generate` implements the places, the time budget, the attempts and the pauses; `request` is the abstract single attempt; `close` closes the pool.
- `AnthropicProvider`, `OpenaiProvider` — `generate` replaced by `request`; they contribute one attempt against their API.
- `Index` — takes `IndexSettings`; the index in use is replaced atomically; `is_stale`, `refresh`, `health`; persistence in one ZIP file.
- `SententiaApp` — transport settings, server metadata, periodic job and health source as parameters; `build_mcp_server`, `health`; `run` takes `logging_config`.
- `ask` — the function keeps its first four parameters and gains `prompt_template`, `no_answer_text`; it configures a `RagPipeline`.
- `SearchResponse`, `AskResponse`, `AskToolResult` — signatures unchanged; annotations state the order of results and the empty list without data.
- `FilesTool`, `AskTool` — constructor of `AskTool` changed to `(rag)`; both declare `expected_failure`.

Entities whose signature is unchanged and whose contract text changed: `RESTResource`, `parse_cli_args`, `SearchRequest`, `SearchResultItem`, `SearchResource`, `FileResponse`, `FilesResource`, `SearchTool`, `SearchToolResult`, `FilesToolResult`, `AskRequest`, `main`.

### Deleted Entities

None.

### Usages and Annotations Changes

- Project-level practices connected by the contracts: `conventions` (every cell), `logging` (observability, `llm/provider`, `llm/anthropic`, `llm/openai`, `index`, `app`, root), `pydantic` (`config`, `endpoints`, `index`, `app`), `dotenv` (`config`), `mcp` (`endpoints`, `app`), `httpx` (`llm/provider`, `llm/anthropic`, `llm/openai`), `anthropic_api`, `openai_api`, `ollama_api`, `faiss`, `sentence_transformers`, `text_splitting`, `fastapi` (`app`, `api/files`, `api/ask`), `hexagonal` (the six adapters).
- Cell-level practices imported through `Imports` (41 imported names in 32 imports, in 12 of the cells): `logging_setup` (app, root), `request_records` (six adapters), `implementing` (two providers), `reading` (the index, the two file adapters, the root), `searching` (the RAG pipeline, the two search adapters), `asking` (the two ask adapters, the root), `llm_generating` (rag), `tool` (three MCP tools, root), `resource` (root), `configuration`, `cli` (root), `indexing`, `index_file` (root), `app`, `running`, `health` (root), the three `*_resource` and three `*_tool` practices (root).
- Inline practice: `rag_prompt` of `sententia/rag` — the rules of the template and the four parts of the default template.
- Removed: the facade `sententia/mcp` no longer connects the `mcp` practice (it only re-exports).
- Global annotations of all 21 cells were rewritten to name the responsibility of the cell and the practices it applies.

### Gap Report — contract against the current implementation

| Cell | Contract requires | Code today | Gap |
|------|-------------------|------------|-----|
| `sententia/observability` | 5 entities in 3 files | no such directory | whole cell missing |
| `sententia/config` | 32 validated settings, env-file check, one error with every failure | 9 settings; a pydantic `ValidationError` at the first problem; no check of the env file; `errors.py` missing | rewrite `config.py`, create `errors.py`, export both |
| `sententia/cli` | every argument optional | `data_dir`, `--llm-protocol`, `--llm-url`, `--llm-model` required; `ParseCliResult` fields `str` | make the four arguments optional and the four fields `str \| None` |
| `sententia/endpoints` | `title`, `annotations`, `expected_failure`, `ToolHints` | `MCPTool` has `name`, `description`, `execute` only | extend `mcp.py`; export `ToolHints` |
| `sententia/storage` | exclusions, `read_bytes`, `FileNotFoundError` for every file outside the base | `rglob` without exclusions; no `read_bytes`; traversal raises `ValueError`; `read_file` accepts an upper-case `.MD` while the listing does not | rewrite `storage.py` |
| `sententia/llm/provider` | shared client, budget, attempts, places, `request`, `close`, rich error, `retry_after_seconds` | `Provider(url, model, token)`; abstract `generate`; error without fields | rewrite `provider.py`, `errors.py`; create `retry.py`; export `retry_after_seconds` |
| `sententia/llm/anthropic`, `sententia/llm/openai` | one attempt in `request` | `generate` opens `httpx.post` per request with a fixed timeout | rewrite both |
| `sententia/index` | identity, staleness, atomic refresh, one ZIP file, settings, skipped files, health | loads any two existing files; saves two files non-atomically; fixed model and chunking; one unreadable file aborts the build | rewrite `indexer.py`; create `settings.py`, `errors.py`; export the three types |
| `sententia/app` | SDK 2.x, metadata, tool hints, health, periodic job, logging of the host | `FastMCP` of SDK 1.x (`ModuleNotFoundError` on 2.x); no parameters | rewrite `app.py`; create `models.py`, `periodic.py`; export `McpServerInfo` |
| `sententia/rag` | `RagPipeline`, template, no LLM call without data | a function with a fixed prompt that always calls the LLM | rewrite `rag.py` |
| six adapters | request records, failure translation, `(rag)` constructors | no records; ask adapters take `(index, llm_provider, top)`; MCP tools translate failures themselves; `LLMProviderError` imported without an `Imports` entry | rewrite all six |
| `sententia` (root) | start without arguments, logging, health, periodic job, exit codes | requires arguments; no logging, no health; fixed `top=10` | rewrite `__main__.py` |
| platform | Python ≥ 3.11, `mcp>=2.4.0,<3`, ruff `py311` | `requires-python >= 3.10`; `mcp>=1.27.0`; ruff `py310` with the `UP045` exception; CI matrix with 3.10 | edit `pyproject.toml`, `.github/workflows/tests.yml` |

Existing code to reuse as it is or nearly: `RESTResource` (`sententia/endpoints/rest.py`), the nine request and result models of the adapters, `SearchResource.post`, `FilesResource.get` (failure translation part), `SententiaApp.add_rest_resource` (route discovery over the MRO), `_split_text` and the cleaning regexes of `indexer.py`, the `model_validator(mode="before")` approach of `SententiaConfig`, `ParseCliResult`.

Test coverage gaps: the suite of today asserts the old behaviour (required arguments, `ValidationError`, two index files, `FastMCP` attributes, `httpx.post`) and mock `faiss` with a module that has no `serialize_index`; they contain no test of staleness, refresh, the index file, exclusions, validation messages, request records, health, the periodic job, SDK 2.x metadata or tool errors. `tests/conftest.py` fakes `sentence_transformers` with random vectors, so no test can assert which chunk is found.

---

## Applied Fixes

### Fixed CODEMANIFEST Defects

- `sententia/config/CODEMANIFEST` and `sententia/config/.usages/configuration.md` — an empty value of the two prefixes is the setting itself (reason: contradiction between two requirements; approved by the user at this stage, option A).
  - Before: Requirements said «An empty value counts as not set» for every setting, while PRD IND-5 says the prefixes «are configurable and may be empty». With the rule as it stood, `SENTENTIA_PASSAGE_PREFIX=` fell back to `passage: `, so an operator switching to a model without prefixes could not configure them out of the standalone service at all.
  - After (Requirements): «An empty value counts as not set — for the two prefixes it is the setting itself: no prefix is put before the text»; the annotations of `passage_prefix` and `query_prefix` add «It may be empty — then no prefix is put before a chunk.» / «… before a query.»; the practice file says the same in its table and under the settings.
  - Validation: the edit was applied first to a copy of the project and linted there (`goga lint`: 21 cells, 0 errors), then to the project with the same result; `goga schema --depends-on sententia/config` lists one dependent (`sententia`) whose interface does not change. No signature, type or `Imports` entry changed.

No other contract defect was found. Two places where the contract leaves an implementation detail open are decided in this document and need no edit: the path in the text of `FilesTool.expected_failure` (see the trace of `FilesTool.expected_failure`) and the resolution of the type annotations of a tool for the SDK (see the trace of `build_mcp_server`).

---

## Entity Interaction and Data Flow

### Interaction Diagram

```
 operator (CLI, env, .env)          REST client / MCP client / probe
        │                                        │ http://<host>:<port>
        ▼                                        ▼
┌─────────────────────────────┐   ┌──────────────────────────────────────────────┐
│ sententia (root)            │   │ sententia/app — SententiaApp                 │
│ main(argv)                  │   │  REST: FastAPI ─ /search /ask /files /health │
│  1 cli.parse_cli_args       │   │  MCP:  MCPServer ─ tools + custom /health    │
│  2 config.SententiaConfig   │   │  PeriodicJob ── every interval ──┐           │
│  3 observability: logging   │   └───────▲──────────────▲────────────┼───────────┘
│  6 storage.Storage          │           │ registers    │ serves     │ calls
│    index.Index ─────────────┼── index.health / index.refresh ───────┘           │
│  7 llm.OpenaiProvider |     │   ┌───────┴──────┐  ┌────┴─────┐  ┌───┴──────┐     │
│    llm.AnthropicProvider    │   │ api/search   │  │ api/ask  │  │ api/files│     │
│  8 rag.RagPipeline          │   │ mcp/search   │  │ mcp/ask  │  │ mcp/files│     │
│  9 app.SententiaApp ────────┼──►│ (adapters)   │  │(adapters)│  │(adapters)│     │
│ 10 endpoints registered     │   └──────┬───────┘  └────┬─────┘  └───┬──────┘     │
│ 11 app.run(host, port)      │          │ search        │ ask       │ read_file │
│ 12 provider.close()         │          ▼              ▼          ▼            │
└─────────────────────────────┘   index.Index ──► rag.RagPipeline ──► storage.Storage
                                    ▲      embed      │
                                    └──── search ──────┘ llm.Provider ── HTTP ──► LLM API
                                                 observability.log_request ◄── every adapter
```

The arrows follow `Imports` of the CODEMANIFEST files exactly (47 links, `goga schema`): the container knows no cell of the domain; the root cell is the only one that imports every other cell.

### Data Flows

**1. Start of the standalone service (`main`).**
Participants: cli → config → observability → storage → index → llm → rag → app → adapters.
1. `parse_cli_args(argv)` → `ParseCliResult`; a mistake of the parser ends the process with code 2 before anything else happens.
2. `SententiaConfig(env_file, cli_overrides)` → the values of the command line that are set over the environment, the env file and the defaults; every check runs; on failure one `SententiaConfigError` goes to stderr and the exit code is 1.
3. The cells of the domain are imported; `apply_logging_config(build_logging_config(log_level, log_format))` puts the logging configuration of the service in effect over the whole process.
4. Warning about `config.unknown_variables`; INFO `service starting` with the mode and the main settings; the version from the package metadata (`0.0.0` and a warning when unknown).
5. `Storage(data_dir, exclude_dir_suffixes)`; `Index(storage, index_path, IndexSettings(embedder_model, chunk_size, chunk_overlap, passage_prefix, query_prefix, index_code_blocks))` — the index is loaded or built here; a model that cannot be loaded or a first build that fails ends the start with code 1.
6. The provider by `llm_protocol` (`OpenaiProvider` for `openai` and `ollama`, `AnthropicProvider` otherwise); `RagPipeline(index, provider, rag_prompt, rag_no_answer, ask_top)`.
7. `SententiaApp(mcp_path, mcp_json_response, mcp_stateless_http, server_info=McpServerInfo(mcp_title, mcp_instructions, mcp_website_url, version, mcp_icons), periodic_job=index.refresh, job_interval=refresh_interval, health_source=index.health)`.
8. REST mode registers `SearchResource(index)`, `AskResource(rag)`, `FilesResource(storage)`; MCP mode registers `SearchTool(index)`, `AskTool(rag)`, `FilesTool(storage)`.
9. `app.run(host, port)` blocks until the server stops; `provider.close()` runs afterwards, whatever the outcome.

**2. Search through REST.** `POST /search` → `SearchResource.post(SearchRequest)` → `index.search(query, top)` (query prefix, embedding, FAISS over the index in use) → `list[SearchResultItem]` → `log_request("search", {"top": top}, …)` → `SearchResponse` with status 200.

**3. Question through REST.** `POST /ask` → `AskResource.post(AskRequest)` → `rag.ask(query, top)` → `index.search` → no chunk: the no-data text without an LLM call; chunks: the prompt from the template → `provider.generate(prompt)` → `AskResponse(answer, sources)`. `LLMProviderError` → record with `error="llm_unavailable"` → `HTTPException(502)`.

**4. File through REST.** `GET /files/{path}` → `FilesResource.get(path)` → `storage.read_file(path)` → `FileResponse`; `FileNotFoundError`/`UnicodeDecodeError` → 404, `PermissionError` → 403, each after a record with the name of the failure.

**5. MCP connection.** The client sends `initialize`: it receives `Sententia`, the title, the instructions, the website URL, the version and the icons from `McpServerInfo`. `tools/list` returns the three tools with `title` equal to the name and the hints read-only, idempotent, closed-world.

**6. MCP tool call.** The SDK validates the arguments, runs the handler on a worker thread: the handler calls `tool.execute(**arguments)` and translates an expected failure into a `ToolError` with its text; an unexpected failure is re-raised and the SDK returns the generic text and logs the traceback at ERROR.

**7. Periodic refresh and health.** `SententiaApp.run` starts `PeriodicJob(index.refresh, refresh_interval)`; every run: `refresh()` → `is_stale` comparison → rebuild and publish when stale. `GET /health` → `SententiaApp.health(request)` → `index.health()` → the report as JSON with status 200; the handler is `async`, so it never waits for a worker thread or a rebuild.

**8. LLM request.** `Provider.generate(prompt)`: one of eight places → budget of `max(60, timeout)` seconds → `request(prompt, min(timeout, remaining))` → on 429 / 5xx / connection failure: a warning and a pause → up to `max_attempts` → answer, or `LLMProviderError("LLM unavailable")`.

**9. Persisted index.** At creation: read the ZIP file → take it as the index in use when complete → compare with the files and the settings → loaded when equal; otherwise built and saved (rebuilt). `refresh()` repeats the comparison; a save is atomic (temporary file, `os.replace`).

**10. Failed save.** The new index is published, the failure is logged at ERROR, `health()` reports `degraded` with the text; the next refresh that finds nothing to rebuild saves the index and the state returns to `ok`.

**11. A host that embeds the library.** `Storage`, `Index`, a provider, `RagPipeline`, endpoints, `SententiaApp(...)`; the host decides when to call `refresh()` (`job_interval=0` by default) and passes its own `logging_config` to `run()` or none.

### Entity Dependencies

Initialization order at run time (each step consumes only cells created before it):

1. `SententiaConfig` (reads cli values, the environment, the env file) — nothing else exists yet.
2. Logging configuration (`build_logging_config`, `apply_logging_config`) — independent of every cell.
3. `Storage` → `Index` (takes `Storage`; reads `storage.exclude_dir_suffixes` for the identity of the index).
4. `Provider` (a connection pool; nothing else) → `AnthropicProvider` / `OpenaiProvider`.
5. `RagPipeline` (takes `Index` and a `Provider`).
6. `SententiaApp` (takes endpoints, a job, a health source) ← adapters (each takes `Index`, `RagPipeline` or `Storage`) ← `log_request` (observability).
7. `run()`; `PeriodicJob` lives from here to the stop of the server; `Provider.close()` last.

Compile-time dependencies (who imports whose types) equal the arrows of the diagram; the cells without imports, in the order a provider is ready before its consumer: `sententia/observability`, `sententia/cli`, `sententia/config`, `sententia/endpoints`, `sententia/storage` → `sententia/llm/provider` → `sententia/llm/anthropic`, `sententia/llm/openai` → `sententia/llm` → `sententia/index` → `sententia/app`, `sententia/rag` → the six adapters → `sententia/api`, `sententia/mcp` → `sententia`. No cell imports from a cell that imports it.

Shared state across cells:

- One `Storage` object is shared by `Index` and the two `files` adapters; it is immutable after creation (safe for several threads).
- One `Index` object is shared by `RagPipeline`, the two search adapters and the periodic job; its thread safety is specified in the trace of `Index`.
- One provider is shared by the two ask adapters through the `RagPipeline`; the limit of eight LLM requests is a property of the process (all providers together).
- The places of the LLM requests are the only state shared by several `Provider` objects.

---

## Code Stack Trace

One trace per contract entry point, in the order the cells depend on each other. «Checkpoint passed» means the type or the library fact was verified against the sources named in the header; a failed checkpoint that needed a contract edit is listed under Applied Fixes.

### Trace: `JsonFormatter.format`

#### Chain
1. **Input**: a `logging.LogRecord`; the values passed as `extra` are attributes of the record.
2. **Step**: the fixed fields — `time` = `datetime.fromtimestamp(record.created, tz=UTC).isoformat()` (ISO 8601, UTC), `level` = `record.levelname`, `logger` = `record.name`, `message` = `record.getMessage()` → checkpoint: `getMessage()` applies the `%` formatting of `record.args` — standard library, passed.
3. **Step**: every key of `record.__dict__` that is not in `STANDARD_ATTRIBUTES` becomes a field with its value → checkpoint: `STANDARD_ATTRIBUTES = frozenset(logging.makeLogRecord({}).__dict__) | {"message", "asctime"}` is computed at import on the running interpreter, so `taskName` (an attribute from Python 3.12) is excluded there and is a context key nowhere — passed.
4. **Step**: with `record.exc_info`, the field `exception` = `self.formatException(record.exc_info)` — the text of the exception with its traceback.
5. **Output**: `json.dumps(payload, ensure_ascii=False, default=str)` — one line; newlines of a traceback are escaped by `json.dumps`. → checkpoint: a value without a JSON form (a `set`, a `Path`, an exception object) is written with `str` (verified: `{"value": "{'set'}", "path": "/a b/c.md"}`) — passed.

#### Checkpoint Summary
- Fixed fields and their order: passed (verified line `{"time": "2026-12-24T19:28:26.954749+00:00", "level": "INFO", "logger": "sententia.observability.records", "message": "request completed", "operation": "search", "top": 5, "results": 2, "duration_ms": 0}`).
- Context values: passed.
- Exception with traceback as a field of its own: passed.

### Trace: `TextFormatter.format`

#### Chain
1. **Input**: a `logging.LogRecord`.
2. **Step**: the line `{time} {level} {logger}: {message}` with the same `time` as the JSON formatter.
3. **Step**: every contextual key is appended as ` key=value` with `repr(value)` → checkpoint: verified `… INFO sententia.observability.records: text line operation='search' top=10 results=3 duration_ms=42` — passed.
4. **Step**: with `record.exc_info`, the traceback follows after a newline.
5. **Output**: one readable line (plus the traceback when there is one).

#### Checkpoint Summary
- Same information as the JSON formatter: passed.
- Values are readable (`repr` of strings keeps spaces visible — the prefixes end with a space): passed.

### Trace: `build_logging_config`

#### Chain
1. **Input**: `level` — one of `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`; `log_format` — `json` or `text`.
2. **Step**: an unknown level or format → `ValueError` (`unknown log level 'info'`, `unknown log format 'xml'`); the configuration of the service never passes one — it rejects the same values first.
3. **Step**: the dictionary —
   - `version: 1`, `disable_existing_loggers: False`;
   - `formatters.service = {"()": "sententia.observability.records.JsonFormatter"}` or `…TextFormatter` → checkpoint: `()` names the callable that `logging.config.dictConfig` instantiates — standard library, passed;
   - `handlers.stderr = {"class": "logging.StreamHandler", "formatter": "service", "stream": "ext://sys.stderr"}` → checkpoint: `ext://` resolves `sys.stderr` when the handler is created — standard library, passed;
   - `loggers`: `sententia` with `handlers ["stderr"]`, the level `level`, `propagate False`; each of `dotenv`, `httpx`, `httpx2`, `mcp`, `sentence_transformers`, `transformers`, `uvicorn` with `handlers ["stderr"]`, level `WARNING`, `propagate False` → checkpoint: `propagate False` prevents a second emission through the root logger, which carries the same handler — passed; the seven names are the loggers the process meets (`transformers` installs a handler of its own at import — read in `transformers/utils/logging.py` 5.27.1 — and a named entry is what replaces it);
   - `root`: `handlers ["stderr"]`, level `WARNING` — every third-party logger not named above ends here.
4. **Output**: the dictionary.

#### Checkpoint Summary
- The format acts on the whole process (root and named loggers share one handler): passed.
- The level acts on the loggers of the service only (`sententia`), third parties stay at WARNING: passed.
- Unknown values are rejected: passed.

### Trace: `apply_logging_config`

#### Chain
1. **Input**: `config` — a dictionary for `logging.config.dictConfig`; the one of the service or the one of a host.
2. **Step**: every logger that exists — the root and each `Logger` in `logging.root.manager.loggerDict` — is restored to its initial state: handlers removed (not closed), filters cleared, level `NOTSET`, `propagate` True, not disabled.
3. **Step**: `logging.config.dictConfig({**config, "disable_existing_loggers": False})` — formatters, handlers, loggers and the root are built; a logger named in the configuration gets its handlers replaced → checkpoint: `disable_existing_loggers` is forced to `False` because the key defaults to `True` in `dictConfig`, which would silence every logger created at import (`logger = logging.getLogger(__name__)` in each module) — passed.
4. **Output**: nothing; the configuration is in effect for every record of the process.

#### Checkpoint Summary
- Existing loggers keep working: passed.
- A repeated call replaces the previous configuration completely (step 2 removes what a previous configuration left on loggers the new one does not name): passed (verified: after two calls the `sententia` logger has exactly one handler).
- The handlers are removed without being closed, so handlers of a test framework or a host that owns its streams stay usable: passed.
- `uvicorn` (`log_config=None` in REST mode) and the MCP SDK (`log_level=None`) add no configuration of their own afterwards: passed (read in uvicorn 0.58.0 `Config.__init__` and `MCPServer._run_uvicorn`).

### Trace: `log_request`

#### Chain
1. **Input**: `operation`, `params`, `started_at` (monotonic clock), and the keyword arguments `results`, `query`, `best_score`, `response`, `error`.
2. **Step**: `duration_ms = round((monotonic() - started_at) * 1000)` — an integer.
3. **Step**: the INFO record — `logger.info("request completed" or "request failed", extra={"operation": operation, **params, "results": results, "duration_ms": …, "error": error})`, `error` only when set → checkpoint: the query text is not part of `params` by construction of the adapters (they pass `{"top": …}` or `{"path": …}`) — passed; a key of `params` that is an attribute of a log record (`message`, `name`, `args`, …) makes `logging` raise `KeyError` (verified on Python 3.11 and 3.12) — the adapters own their keys, passed.
4. **Step**: when at least one of `query`, `best_score`, `response` is set — the DEBUG record `logger.debug("request details", extra={"operation": operation, "query": …, "best_score": …, "response": …})` with the keys that are set; `response` is converted first: a pydantic model → `model_dump(mode="json")`, a list or tuple → a list of converted items, anything else unchanged → checkpoint: without the conversion the JSON formatter would write the `repr` of a model (multi-line) — passed.
5. **Output**: one record at INFO and, when enabled, one record at DEBUG; nothing is returned.

#### Checkpoint Summary
- Verified INFO line: `{"time": "…", "level": "INFO", "logger": "sententia.observability.records", "message": "request failed", "operation": "files", "path": "x.md", "results": 0, "duration_ms": 250, "error": "not_found"}` — passed.
- Verified DEBUG line: `{"time": "…", "level": "DEBUG", "logger": "sententia.observability.records", "message": "request details", "operation": "search", "query": "what", "best_score": 0.9, "response": {"results": [{"text": "a", "source": "a.md", "score": 0.9}, {"text": "b", "source": "b.md", "score": 0.5}]}}` — passed.
- The logger is `sententia.observability.records`, so the level of the service applies to it: passed.

### Trace: `parse_cli_args` and `ParseCliResult`

#### Chain
1. **Input**: `argv` — a list of arguments; `None` means `sys.argv[1:]`.
2. **Step**: `argparse.ArgumentParser(prog="sententia")` with the positional `data_dir` (`nargs="?"`, default `None`) and the nine options of the contract, every one with `default=None`; `--llm-protocol` keeps `choices=["openai", "anthropic", "ollama"]`, `--port` has `type=int`, `--mcp` is `action="store_true", default=None` → checkpoint: argparse prints the mistake to stderr and raises `SystemExit(2)` — standard library, passed.
3. **Step**: `ParseCliResult(**vars(args))` — an argument that was not given stays `None`.
4. **Output**: the `ParseCliResult`.

#### Checkpoint Summary
- Without arguments the result is valid and every value is `None`: passed (verified on the prototype).
- A mistake ends the program with code 2: passed.
- No option exists for any other setting: passed (the parser declares exactly the ten arguments).

### Trace: `SententiaConfig` (constructor)

#### Chain
1. **Input**: `env_file` (path or `None`), `cli_overrides` (values by field name or `None`), keyword arguments with values given in code.
2. **Step**: `read_env_file(env_file)` → `(values, failures)`:
   - no path or an empty one → the file `.env` of the working directory; absent → `({}, [])`;
   - the file is opened as UTF-8 and read with `parse_stream` of python-dotenv; `OSError` → the failure `<path>: cannot be read (<strerror>) — expected an existing, readable env file`;
   - `values` — for every binding with a key, without an error and with a value that is not empty: the key without the prefix in lower case (the field name) → the value as written; an empty value is kept for `passage_prefix` and `query_prefix` only;
   - `failures` — `<path>: line N cannot be parsed — expected NAME=value lines` for every binding with an error, in the order of the lines.
   → checkpoints: `parse_stream` is the parser without interpolation, so `${NAME}` stays in the value as written (verified with python-dotenv 1.2.4: `interpolate=False` and the parser keep `a-${SENTENTIA_PORT}-b`) — passed; a comment line or a blank line is a binding with `key=None`, `error=False` (verified) — passed; the continuation line of an unquoted value of several lines is an error binding that names that line (verified: line 8) — passed; the keys must be normalized to field names here because pydantic-settings normalizes only its own sources (found by experiment: with the names as written the values of the file never reached the model) — passed.
3. **Step**: `super().__init__(**kwargs, _env_file_values=values, _env_file_failures=failures, cli_overrides=cli_overrides)` — pydantic-settings calls `settings_customise_sources(settings_cls, init_settings=…, env_settings=…, dotenv_settings=…, file_secret_settings=…)` and merges the returned sources from the lowest to the highest priority → checkpoint: the hook is called with keyword arguments in 2.7.0 and in 2.16.4 and the sources are called without arguments (read in both versions, verified on both) — passed. The sources returned: `init_settings` (values given in code), `env_settings` (variables with the prefix `SENTENTIA_`, `extra="ignore"`), a no-argument function that returns `init_settings.init_kwargs["_env_file_values"]` → priority: values in code > environment > env file > defaults, as the contract says.
4. **Step**: the wrap validator receives the merged dictionary:
   a. `_env_file_values` and `_env_file_failures` are taken out; every `cli_overrides` value that is not `None` overwrites the merged value;
   b. `exclude_dir_suffixes` and `mcp_icons`: `split_by_comma` — a string becomes the list of its items without surrounding spaces and without empty items; `None` or `""` → `None`;
   c. for every field a value that is missing, `None` or `""` is replaced by the default — except the two prefixes, where `""` stays (the fix approved at this stage);
   d. `CHECKS` — one check per field, in the order of the settings — returns the typed value and a failure line or `None`; the failure lines are collected after the lines of the env file;
   e. one failure or more → `SententiaConfigError("\n".join(failures))` → checkpoint: an exception that is not a `ValueError` raised inside a pydantic validator reaches the caller unchanged (verified) — passed;
   f. `handler(resolved)` — pydantic validates the typed values and builds the model;
   g. the unknown variables: every name in `os.environ` and in the env file that starts with the prefix (compared in upper case) and whose remainder is not the upper-case name of a field, sorted.
5. **Output**: a `SententiaConfig` with 32 typed settings and `unknown_variables`.

#### Checkpoint Summary
- Priority command line > environment > env file > defaults: passed (verified: port 1 from the overrides over 9000 from the environment and 7000 from the file; the host from the overrides over the file; the token from the file).
- Every failure at once, in the order of the settings, after the lines of the env file: passed (verified: four missing settings give four lines; a protocol, a port, a chunk size and an overlap give four lines in the order of the settings; a missing env file gives its line and then the four settings that only it could supply).
- Relation rules are reported next to field rules in one run (the wrap validator sees the raw values of every field): passed (verified: `SENTENTIA_CHUNK_SIZE` and `SENTENTIA_CHUNK_OVERLAP` in one message).
- A secret never appears in a message: the check of `llm_token` reports types and absence, never the value — passed.
- Works on pydantic-settings 2.16.4 and on 2.7.0, the declared minimum: passed (the 49 test cases of the configuration pass on both).

### Trace: `SententiaConfigError`

#### Chain
1. **Input**: `message` — every failure, one per line.
2. **Step**: `Exception.__init__(message)`; `self.message = message`; `property message` returns it.
3. **Output**: `str(error) == error.message`.

#### Checkpoint Summary
- The command line prints `error.message` to stderr and exits with code 1; a library caller reads the same text: passed.

### Trace: `RESTResource` (`get`, `post`, `put`, `delete`, `url_rule`)

#### Chain
1. **Input**: a call of a method on the base class or on a resource that does not override it.
2. **Step**: `url_rule` raises `NotImplementedError`; each HTTP method raises `NotImplementedError("Method Not Allowed")`.
3. **Output**: the exception; the code is the one of today.

#### Checkpoint Summary
- Unchanged behaviour of the base class: passed (the existing tests of these defaults stay valid).

### Trace: `MCPTool.title`, `MCPTool.annotations`, `MCPTool.execute`, `MCPTool.expected_failure`

#### Chain
1. **Input**: an instance of a specializing tool or of the base class.
2. **Step**: `title` returns `self.name` (a tool that wants another title overrides the property); `annotations` returns `ToolHints(read_only=True, idempotent=True, open_world=False)`; `execute` raises `NotImplementedError`; `expected_failure(error)` returns `None`.
3. **Output**: the title, the hints, the exception, `None`.

#### Checkpoint Summary
- A tool of the service defines `name` and `description` as class attributes (as today); `title` follows `name`: passed.
- The tool uses no type of the MCP SDK: passed.

### Trace: `ToolHints`

#### Chain
1. **Input**: keyword arguments `read_only`, `idempotent`, `open_world`.
2. **Step**: a pydantic model with `kw_only=True`; defaults `True`, `True`, `False` — the meaning of the default is part of the contract.
3. **Output**: the model.

#### Checkpoint Summary
- The three fields mirror the three hints of `ToolAnnotations` of the SDK (`read_only_hint`, `idempotent_hint`, `open_world_hint` — read in `mcp.types`): passed.

### Trace: `Storage` (constructor) and `Storage.exclude_dir_suffixes`

#### Chain
1. **Input**: `directory_path`; `exclude_dir_suffixes` — a list or `None`.
2. **Step**: `self._base = Path(directory_path).resolve()`; empty suffixes are dropped; `None` → an empty list.
3. **Output**: the property returns a copy of the list.

#### Checkpoint Summary
- The property mirrors the constructor parameter; an empty list excludes nothing: passed.

### Trace: `Storage.list_files`

#### Chain
1. **Input**: none.
2. **Step**: `os.walk(self._base, followlinks=False)` — at every level the directories whose name ends with an excluded suffix are removed from the walk → checkpoint: `os.walk` does not follow a symbolic link to a directory (verified: a linked directory outside the root and a linked excluded directory produced no entries) — passed.
3. **Step**: for every name ending in `.md` (compared exactly): `_inside(Path(root, name))` → the path as reached when it is a location inside the root and outside excluded directories, else `None` → the relative path is appended.
4. **Step**: the paths are sorted → checkpoint: `os.walk` visits the files of the root before those of the subdirectories, while the listing of today (`rglob` and `sorted`) is one sorted list — the sort at the end keeps that order (found by a test of the prototype: `guide.md` came before `docs/auth.md`) — passed.
5. **Output**: the sorted relative paths of the files of the knowledge base.

#### Checkpoint Summary
- A file is never matched by suffix (`wiki.next.md` is listed): passed.
- A link to a `.md` file inside the root is a regular file (`link_in.md` is listed with the path as reached): passed.
- A link to a file outside the root is not listed: passed.
- A missing root gives an empty list: passed.
- The extension is compared exactly, so listing and reading agree on what belongs to the base: passed.

### Trace: `Storage._inside` (the rule of membership)

#### Chain
1. **Input**: a candidate path under the root.
2. **Step**: `candidate.resolve()` must be inside `self._base` (`resolve().relative_to(self._base)`); otherwise `None` → covers a traversal (`..`) and a link that leaves the root.
3. **Step**: no directory of the resolved target except its file name may end with an excluded suffix; otherwise `None` → covers a path given through a link into an excluded directory.
4. **Output**: `candidate.relative_to(self._base)` — the path as reached.

#### Checkpoint Summary
- One rule for listing and for reading: the index and the `files` adapters see the same knowledge base: passed.

### Trace: `Storage.read_file`

#### Chain
1. **Input**: `file_path` — relative to the root.
2. **Step**: `_locate(file_path)`: `Path(os.path.normpath(self._base / file_path))` → `_inside` → `None` or a name not ending in `.md` → `FileNotFoundError(f"File not found: {file_path}")`; the target is not a file (missing, a directory named `*.md`) → the same error.
3. **Step**: `target.read_bytes()` → `PermissionError` is re-raised as `PermissionError(f"Access denied: {file_path}")` chained from the original; another `OSError` (the file disappeared) as `FileNotFoundError`.
4. **Step**: `data.decode("utf-8")` — a `UnicodeDecodeError` propagates as it is.
5. **Output**: `{"text": text, "source": <the relative path as reached>}`.

#### Checkpoint Summary
- Missing, outside the root, inside an excluded directory → `FileNotFoundError` with the requested path in the message: passed (verified for eight paths).
- Cannot be read → `PermissionError("Access denied: locked.md")`: passed.
- Not valid UTF-8 → `UnicodeDecodeError`, and the bytes are still readable through `read_bytes`: passed.
- A link inside the root is read through its own path (`source == "link_in.md"`): passed.

### Trace: `Storage.read_bytes`

#### Chain
1. **Input**: `file_path`.
2. **Step**: `_locate` (the errors of step 2 above) → `target.read_bytes()` with the same translation of errors.
3. **Output**: the bytes of the file.

#### Checkpoint Summary
- Same errors as `read_file`; no decoding: passed.

### Trace: `Provider` (constructor)

#### Chain
1. **Input**: `url`, `model`, `token=None`, `timeout=30.0`, `max_attempts=3`, `max_tokens=None`.
2. **Step**: values that break the rules of the contract are rejected — `timeout` not greater than 0, `max_attempts` below 1, `max_tokens` below 1 → `ValueError` (the configuration reports the same rules for the service; the provider keeps them for a host that creates one in code).
3. **Step**: the URL without trailing slashes, the other parameters as given; `self._client = httpx.Client(base_url=url)` → one connection pool for the provider → checkpoint: a `Client` is shared between threads and keeps connections open (httpx.md; the request of 0.29.0 was read) — passed.
4. **Output**: the provider; the properties `url`, `model`, `token`, `timeout`, `max_attempts`, `max_tokens` and `client` return what was kept.

#### Checkpoint Summary
- Connections are reused between requests; none is opened per request: passed (verified: three requests through one client).
- One provider serves several requests at once: passed.
- The default timeout of a `Client` (5 seconds in httpx) never applies: every request passes its own timeout (verified: `request.extensions["timeout"]` carries the value given per request).

### Trace: `Provider.generate`

#### Chain
1. **Input**: `prompt` — the complete text of the request.
2. **Step**: take one of the places — `Provider._places.acquire(blocking=False)`, a `threading.BoundedSemaphore(8)` that belongs to the class and therefore to every provider of the process → no place: `LLMProviderError("LLM unavailable")`, not repeatable, and the method ends here (nothing was taken).
3. **Step**: `deadline = monotonic() + max(60.0, self._timeout)` → checkpoint: the larger of sixty seconds and the timeout of the provider — passed.
4. **Step**: loop — `remaining = deadline - monotonic()`; `remaining <= 0` → `LLMProviderError("LLM unavailable")` chained from the last failure; otherwise `self.request(prompt, min(self._timeout, remaining))` → an attempt never outlives the budget.
5. **Step**: on `LLMProviderError`:
   - not repeatable → the error is raised as it is («fail with it at once»);
   - repeatable and `attempt >= max_attempts` → `LLMProviderError("LLM unavailable")` chained from it;
   - repeatable with attempts left → `logger.warning("llm request will be repeated", extra={"provider": <class name>, "attempt": attempt, "reason": error.message, "pause": …})`; the pause: `error.retry_after` when the API asked for one, else `min(0.5 * 2 ** (attempt - 1), 30.0)` (0.5, 1, 2, 4 … up to 30); `remaining <= 0` → `LLMProviderError("LLM unavailable")`; else `sleep(min(max(pause, 0.0), remaining))` — the pause is cut to the time that remains; `attempt += 1`.
6. **Step**: `finally` — the place is given back, whatever the outcome.
7. **Output**: the answer of `request`, or the failure.

#### Checkpoint Summary
- At most eight LLM requests run at the same time, all providers together: passed (verified: a second provider that holds the last place makes another request fail at once).
- A request never holds its place longer than its budget: passed (verified: `Retry-After: 120` with a budget of 60 → one sleep of 60.0 seconds, then `LLM unavailable`, no second attempt).
- A timeout is not repeated; 429, 5xx and a failed connection are: passed (verified: a read timeout and a 401 produced one request each; a 429 produced two; a 503 and a 500 produced three; two connection failures produced three).
- Every repeated attempt is one warning with the number of the attempt and the pause: passed (verified: a 429 with `Retry-After: 0` gives attempt 1 with pause 0.0; two connection failures give attempt 1 with pause 0.5 and attempt 2 with pause 1.0).
- The time of an attempt is `min(timeout, remaining)`: passed (verified: 10.0 on every request with `timeout=10`).
- The token appears in no record: the warning carries the reason (a status or a failure class) and no header — passed.

### Trace: `Provider.request`

#### Chain
1. **Input**: `prompt`, `timeout` — the seconds this attempt may take in all.
2. **Step**: the base class raises `NotImplementedError`; a specializing provider implements it (the traces below).
3. **Output**: the answer, or a `LLMProviderError` marked repeatable or not.

#### Checkpoint Summary
- One call is one attempt; the decision to try again is made by `generate`: passed.

### Trace: `Provider.close`

#### Chain
1. **Input**: none.
2. **Step**: `self._client.close()` → checkpoint: `httpx.Client.close()` can be repeated without harm — passed.
3. **Output**: nothing; the provider holds no open connection.

#### Checkpoint Summary
- After the call the pool is closed: passed.

### Trace: `LLMProviderError`

#### Chain
1. **Input**: `message`, `retryable=False`, `retry_after=None`.
2. **Step**: `Exception.__init__(message)`; the three values are kept and returned by the properties `message`, `retryable`, `retry_after`.
3. **Output**: `str(error) == error.message`.

#### Checkpoint Summary
- A failure that leaves `generate` after the last attempt, or a request without a place, carries `LLM unavailable` and `retryable=False`: passed.
- The signature stays compatible with the code of today (`LLMProviderError("text")`): passed.

### Trace: `retry_after_seconds`

#### Chain
1. **Input**: `response` — the answer of the API to one attempt.
2. **Step**: `response.headers.get("Retry-After")`; absent → `None`.
3. **Step**: the value stripped; digits only → `float(value)` (seconds); otherwise `email.utils.parsedate_to_datetime(value)` — an HTTP-date; a naive datetime is taken as UTC; the result is `(moment - datetime.now(UTC)).total_seconds()`, never below `0.0`; a `ValueError` of the parser → `None` → checkpoint: `parsedate_to_datetime` raises `ValueError` for every value that is neither an HTTP-date nor an obsolete date form (verified for `-1`, `soon`, `1.5`, `+7`) — passed.
4. **Output**: seconds, or `None` when the API asks for no wait.

#### Checkpoint Summary
- Number and date forms: passed (verified: `"7"` → `7.0`; a date thirty seconds ahead → between 28 and 30).
- No header and a value of neither form → `None`: passed.
- A date in the past → `0.0`: passed.

### Trace: `OpenaiProvider.request`

#### Chain
1. **Input**: `prompt`, `timeout`.
2. **Step**: headers `Content-Type: application/json`; with a token `Authorization: Bearer <token>`; body `{"model": model, "messages": [{"role": "user", "content": prompt}]}` and `max_tokens` only when the limit of the provider is set.
3. **Step**: `logger.debug("llm request", extra={"provider": "openai", "url": "/v1/chat/completions", "body": body, "timeout": timeout})` — no header is logged.
4. **Step**: `response = self.client.post("/v1/chat/completions", json=body, headers=headers, timeout=timeout)` — the relative URL is joined with the `base_url` of the client → checkpoint: verified request `POST http://api.example.com/v1/chat/completions` — passed.
5. **Step**: failures of the transport, in this order because the classes overlap:
   - `httpx.TimeoutException` → `LLMProviderError("the API did not answer in time")`;
   - `httpx.NetworkError` or `httpx.RemoteProtocolError` → `LLMProviderError("the API cannot be reached", retryable=True)`;
   - any other `httpx.HTTPError` → `LLMProviderError(f"the request failed: {error}")`;
   each chained from the original → checkpoint: the hierarchy of httpx 0.29.0 — `TimeoutException`, `NetworkError`, `ProtocolError` (with `RemoteProtocolError`) and `ProxyError` under `TransportError`; `RemoteProtocolError` is not a `NetworkError` (verified) — passed.
6. **Step**: `logger.debug("llm response", extra={"provider": "openai", "status": response.status_code, "body": response.text})`.
7. **Step**: status 429 or `response.is_server_error` → `LLMProviderError(f"the API answered with status {status}", retryable=True, retry_after=retry_after_seconds(response))`; any other status without success → `LLMProviderError(f"the API answered with status {status}: {response.text}")` → checkpoint: `is_server_error` is true for 5xx, `is_client_error` for 4xx including 429 (verified) — passed.
8. **Step**: `response.json()["choices"][0]["message"]["content"]`; a `ValueError`, `KeyError`, `IndexError` or `TypeError`, or a value that is not text → `LLMProviderError("the answer of the API has an unexpected format")`.
9. **Output**: the answer.

#### Checkpoint Summary
- Without a token no `Authorization` header is sent (Ollama): passed.
- `max_tokens` is sent only when it is set: passed (verified: `max_tokens: 50` with a limit, absent without).
- Every failure leaves as `LLMProviderError`; only 429, 5xx and a connection failure are repeatable: passed.
- A wait asked by the API is carried by the failure: passed.

### Trace: `AnthropicProvider.request`

#### Chain
1. **Input**: `prompt`, `timeout`.
2. **Step**: without a token → `LLMProviderError("Anthropic provider requires an API key")` (the configuration reports a missing key earlier; the provider keeps the check for a host that creates one in code).
3. **Step**: headers `Content-Type: application/json`, `x-api-key: <token>`, `anthropic-version: 2023-06-01`; body `{"model": model, "messages": [...], "max_tokens": max_tokens or 4096}`.
4. **Step**: `self.client.post("/v1/messages", json=body, headers=headers, timeout=timeout)` → verified `POST http://api.example.com/v1/messages`.
5. **Step**: the same classification of failures and statuses as `OpenaiProvider.request`.
6. **Step**: `response.json()["content"][0]["text"]`, with the same guard.
7. **Output**: the answer.

#### Checkpoint Summary
- The Messages API, its headers and `max_tokens` (required by the API, 4096 by default): passed.
- The token appears in no record: the two DEBUG records carry the body and the status, not the headers — passed.

### Trace: `RagPipeline` (constructor)

#### Chain
1. **Input**: `index`, `llm_provider`, `prompt_template=DEFAULT_PROMPT_TEMPLATE`, `no_answer_text=DEFAULT_NO_ANSWER`, `default_top=10`.
2. **Step**: `check_prompt_template(prompt_template)` — the template must be text; every placeholder of the form `{word}` (a brace, an identifier that starts with a letter or an underscore, a brace — the opening brace not preceded by `$`) is collected; any other name is rejected first — a typo explains a missing placeholder — then `{context}` and `{query}` must be present → `ValueError` (`{question} is not a placeholder of the prompt template`, `the prompt template has no {context} placeholder`, `… no {query} placeholder`) → checkpoint: D13 — any other braces are plain text; the configuration reads the env file as written, so `${NAME}` stays in a template and is not a placeholder (verified: `{HOME}` of `${HOME}` is no longer reported once `$` is excluded) — passed.
3. **Step**: `default_top` below 1 → `ValueError` (the contract says «1 or greater»).
4. **Step**: the index, the provider, the template, the text and the number are kept.
5. **Output**: the pipeline.

#### Checkpoint Summary
- A template that breaks the rule is rejected when the pipeline is created: passed (verified for four templates).
- A pipeline works with any `Provider`: passed.

### Trace: `RagPipeline.ask`

#### Chain
1. **Input**: `query`; `top` — `None` means the default number of the pipeline.
2. **Step**: `self._index.search(query, top if top is not None else self._default_top)` → `list` of chunks with `text`, `source`, `score`, the nearest first.
3. **Step**: no chunk → `{"answer": self._no_answer_text, "sources": []}`; the LLM is not asked → checkpoint: results are not filtered by score, so an empty list means an empty index (the contract of `Index.search`) — passed.
4. **Step**: `context = "\n\n".join(texts)`; `sources = list(dict.fromkeys(sources of the chunks))` — unique, in the order of the chunks.
5. **Step**: `render_prompt(template, context, query, no_answer_text)` — one pass of a regular-expression substitution over the three names, replaced wherever they occur → checkpoint: a single pass, not three `str.replace` calls in a row — a chunk that itself contains `{query}` or `{fallback}` must not be substituted (step 5 of the trace: the substitution never rescans what it inserted) — passed.
6. **Step**: `answer = self._llm_provider.generate(prompt)`; a `LLMProviderError` is not caught.
7. **Output**: `{"answer": answer, "sources": sources}`.

#### Checkpoint Summary
- Type continuity: the output of `Index.search` (`list[dict]` with `text`, `source`, `score`) is what steps 4 and 5 read: passed.
- Interface alignment: the pipeline calls `generate(prompt)`, the one operation of `Provider`: passed.
- Verified prompt with the default template and one chunk: `Используй следующий контекст, чтобы ответить на вопрос:\n<context>\nAuth\n\nAuthorization uses OAuth two.\n</context>\n\nВопрос:\n<question>\nauthorization\n</question>\n\nЕсли предоставленный контекст недостаточен для ответа на вопрос — ответь "Недостаточно данных для ответа на данный вопрос".\nОтвечай на языке вопроса.` — passed.

### Trace: `ask` (the function)

#### Chain
1. **Input**: `query`, `index`, `llm_provider`, `top=10`, `prompt_template=DEFAULT_PROMPT_TEMPLATE`, `no_answer_text=DEFAULT_NO_ANSWER`.
2. **Step**: `RagPipeline(index, llm_provider, prompt_template, no_answer_text, default_top=top)` — the template is checked here.
3. **Step**: `pipeline.ask(query)` — the number of the call is the default of the pipeline.
4. **Output**: the result of the pipeline.

#### Checkpoint Summary
- The first four parameters are the ones of today's function; the result has the same keys: passed.

### Trace: `render_prompt` (internal helper of `sententia/rag/rag.py`)

#### Chain
1. **Input**: the template, `context`, `query`, `fallback`.
2. **Step**: `Placeholder.sub(replacement, template)` where `Placeholder = (?<!\$)\{([A-Za-z_][A-Za-z0-9_]*)\}` and the replacement returns the value for `context`, `query`, `fallback` and the match itself for any other name — there is no other name after the check of the constructor, which keeps the helper total.
3. **Output**: the prompt.

#### Checkpoint Summary
- Every occurrence is replaced, in one pass: passed (verified with `{context}|{query}|{fallback}|{context}`).

### Trace: `IndexSettings` (constructor)

#### Chain
1. **Input**: keyword arguments `embedder_model`, `chunk_size`, `chunk_overlap`, `passage_prefix`, `query_prefix`, `index_code_blocks`; every one has the default named by the contract (`"intfloat/multilingual-e5-base"`, `600`, `60`, `"passage: "`, `"query: "`, `True`).
2. **Step**: pydantic model with `kw_only=True`; field validators: `chunk_size > 0`, `chunk_overlap >= 0`; a model validator: `chunk_overlap < chunk_size`.
3. **Output**: the settings; `model_dump()` is the form stored in the identity of an index.

#### Checkpoint Summary
- Settings that break the rules are rejected when they are created (`pydantic.ValidationError`): passed (verified: `chunk_size=0`, `chunk_overlap=600` with the default size).
- The prefixes may be empty: passed (verified: `passage_prefix=""` builds an index).

### Trace: `Index` (constructor)

#### Chain
1. **Input**: `storage`, `index_path=None`, `default_top=10`, `settings=None` → `None` gives `IndexSettings()`.
2. **Step**: an `index_path` that is set but empty → `ValueError("index_path must be a non-empty string or None")` (the text of today).
3. **Step**: three locks are created — `_rebuild_lock` (serializes rebuilds, saves and loads), `_model_lock` (one `encode` at a time), `_state_lock` (the recorded check and the last save error); no index is in use yet.
4. **Step**: load the model — `SentenceTransformer(settings.embedder_model)`; any exception → `IndexBuildError(f"embedding model '{name}' cannot be loaded — check the name, the network access or the local path")` chained from it → checkpoint: the text is the one shown in `getting_started.md` — passed.
5. **Step**: in persistent mode, `_read_persisted()` — the file at `index_path` is opened as a ZIP archive; `manifest.json`, `chunks.json` and `vectors.bin` are read; the state is taken only when the format version is the current one, the number of chunks in the manifest equals the number of chunks read and `ntotal` of the vector index, the dimensions in the manifest equal `index.d`, and every chunk has exactly the keys `text` and `source`; any missing entry, damaged archive, wrong version or wrong count → `None` (nothing to keep) → checkpoint: `zipfile` raises `BadZipFile` for a file that is not an archive (verified with garbage bytes) and `OSError` for a missing file — both are caught — passed; `faiss.deserialize_index(np.frombuffer(data, dtype=np.uint8))` is the inverse of `faiss.serialize_index(index).tobytes()` (verified round trip on FAISS 1.16.1) — passed. A file `<index_path>.meta` that exists is reported once: INFO `obsolete metadata file ignored` with `path`.
6. **Step**: what is taken becomes the index in use; the first check — `_record_check()`: the identity computed from the knowledge base now is compared with the identity of the index in use, and the result and time are recorded. Not stale → INFO `index loaded` with `files`, `chunks`, `duration_ms`; the constructor ends.
7. **Step**: otherwise a new index is built — `_build()`: every file of `storage.list_files()` is read through `storage.read_bytes`; the SHA-256 of the bytes goes into the fingerprint, the text is decoded as UTF-8 and cleaned, the chunks are split and embedded batch by batch → a failure here ends the start when nothing usable was taken: `IndexBuildError(f"the index cannot be built: {error}")` — the error is the report, no record is written for it (the entry point prints the message and exits); with a usable but stale index taken: ERROR `index rebuild failed; the stale index stays in use`, and the service starts on the stale index.
8. **Step**: the knowledge base is read again — `_fingerprint()`; when it differs from what the build used and something usable was taken, the new index is discarded: the check is recorded afresh and WARNING `rebuild discarded: the knowledge base changed during the build`; the stale index stays. When nothing was taken, the new index is published and recorded as stale, and it is not saved.
9. **Step**: otherwise the new index is published — one assignment of the reference to the state; the check is recorded as not stale; INFO `index built` (nothing was taken) or `index rebuilt` (a stale index was taken) with `files`, `chunks`, `duration_ms`. A build that replaces a non-empty index with an empty one writes WARNING `non-empty index replaced by an empty one`.
10. **Step**: in persistent mode the new index is saved — `_save()`: a failed save is logged at ERROR (`index save failed`, with the traceback, `path`) and shown by `health()`; it does not stop the start.
11. **Output**: an `Index` with an index in use in every outcome but two (`IndexBuildError` for the model or for the first build).

#### Checkpoint Summary
- Loaded when files and settings are unchanged; rebuilt and saved when they changed or nothing usable existed: passed (verified: the second start logged `index loaded`; after a change `is_stale()` was true and the next start logged `index rebuilt`).
- A changed setting causes a rebuild: passed (verified: a different `chunk_size` against the same files).
- A save that fails does not stop the start: passed (verified: a move of the temporary file that fails with `disk full` — the start succeeds with `status == "degraded"` and `last_save_error == "disk full"`, and the index in use answers; the prototype first treated this as a failed first build until the two cases were separated — the contract requires the separation).
- Fail fast at the start without a usable index; degrade with one: passed (verified: a model whose `encode` fails — `IndexBuildError` with no persisted index, a stale index in use with one).
- A metadata file of an earlier version is ignored and reported at INFO: passed.

### Trace: `Index._build` (internal)

#### Chain
1. **Input**: the knowledge base through `storage` and the settings.
2. **Step**: for every path of `storage.list_files()` — `storage.read_bytes(path)`:
   - `OSError` of any kind (not found, permission denied, a directory named `*.md`) → WARNING `file skipped` with `path` and a `reason` (`the file is not found`, `permission denied`, otherwise the class and the text of the error); the file is in neither the fingerprint nor the chunks;
   - the bytes are read → `[path, sha256(bytes)]` goes into the fingerprint **even when the text cannot be decoded** — `data.decode("utf-8")` raising `UnicodeDecodeError` → WARNING `file skipped` with `reason` `the bytes are not valid UTF-8`; the file has no chunks → checkpoint: a readable file with broken encoding must stay in the fingerprint, otherwise every check would find it «changed» and the index would be rebuilt at every interval — passed; a file that cannot be read at all is in neither, so it causes no rebuild and no repeated warning (D37) — passed.
3. **Step**: `clean_markdown(text, settings.index_code_blocks)`:
   - code blocks indexed (the default): the text is split into prose and the content of paired fenced blocks (a fence line is a line that starts with three backticks after optional spaces); the prose is cleaned — images removed, links reduced to their text, heading markup removed, runs of blank lines reduced to one empty line, stripped — and the content of every code block is kept as it is; an unclosed fence is not a code block and stays in the prose → checkpoint: D11 and IND-2 — the content of a code block stays as written (`print('x')  # comment` and `[link](http://x)` survived, the fence lines did not), a `~~~` fence is not recognized — passed;
   - code blocks not indexed: today's pipeline on the whole text — a paired ```` ``` ```` block is removed by the regex of today, then the same cleaning of the prose → the results are those of today.
4. **Step**: `split_text(cleaned, chunk_size, chunk_overlap)` — the algorithm of today with the two parameters from the settings → chunks `{"text": chunk, "source": path}`.
5. **Step**: `self._embed([passage_prefix + chunk["text"] for chunk in chunks])`; with no chunk at all, `self._embed(["probe"])` only to learn the number of dimensions → an empty `IndexFlatIP(dim)` with no vector.
6. **Step**: `faiss.IndexFlatIP(dim)`; `index.add(vectors)` → checkpoint: float32, L2-normalized — the vectors of `_embed` are normalized, so the inner product is the cosine similarity (faiss.md) — passed.
7. **Output**: a state — the vector index, the chunks, the identity `{"sources": fingerprint, "settings": {"index": settings.model_dump(), "exclude_dir_suffixes": sorted(storage.exclude_dir_suffixes)}, "versions": {"format": 1, "cleaning": 1}}`, `saved=False`.

#### Checkpoint Summary
- The identity carries the content of the files, the indexing settings and the directory exclusions (IDX-1, IND-6): passed.
- An empty knowledge base gives an empty index whose dimensions come from one probe embedding: passed (verified: `chunks == 0`, search returns `[]`).
- One warning per skipped file per build: passed (verified: `file skipped` for a locked file and for a file with broken encoding).

### Trace: `Index._embed` (internal)

#### Chain
1. **Input**: a list of texts.
2. **Step**: the texts go through the model in batches of 64 (`BATCH_SIZE`); the model lock is taken for one batch and released before the next: `with self._model_lock: self._model.encode(batch, show_progress_bar=False)` → checkpoint: concurrent `encode` calls on one instance are not guaranteed to be safe by the library (sentence_transformers.md), so the model serves one request at a time, and a search waits at most one batch of a build — passed (verified under load: four threads searching while twenty rebuilds ran; the largest number of simultaneous `encode` calls was 1, no request failed).
3. **Step**: the parts are concatenated, the zero norms replaced by 1, the vectors divided by their norms, cast to float32.
4. **Output**: an array of shape `(len(texts), dimensions)`.

#### Checkpoint Summary
- `encode` returns a 2-D array for a list of texts (sentence_transformers.md): passed.
- `show_progress_bar=False` switches the bar off whatever the level of the library's logger: passed.

### Trace: `Index.index_directory`

#### Chain
1. **Input**: none.
2. **Step**: take `_rebuild_lock` — a refresh in course ends first.
3. **Step**: `_build()`; a failure is logged at ERROR (`index rebuild failed; the index in use stays untouched`, with the traceback) and raised; the index in use is untouched.
4. **Step**: `_fingerprint()` is compared with what the build used only to decide whether the result is stale.
5. **Step**: the new index is published whatever the comparison says; the check is recorded with that result.
6. **Output**: `{"files": <files of the fingerprint>, "chunks": <chunks>, "dimensions": <vectors' dimensions>}`; INFO `index built` with the three numbers, `duration_ms` and `stale`. The index is not saved.

#### Checkpoint Summary
- Forced full rebuild that publishes without saving (D9): passed (verified: the file on disk was not touched).
- When the files changed during the forced rebuild the index is stale and the next check rebuilds it: passed.

### Trace: `Index.search`

#### Chain
1. **Input**: `query`; `top` — `None` means `default_top`.
2. **Step**: the state in use is read once — `state = self._state`; no state, no chunk, or `top <= 0` → `[]` → checkpoint: FAISS raises an `AssertionError` for a `k` of zero or below (verified on FAISS 1.16.1), so the guard comes before the library — passed.
3. **Step**: `self._embed([query_prefix + query])` — waits at most one batch of a build (the model lock), never for a rebuild.
4. **Step**: `state.index.search(vector, top)` → the `top` nearest vectors; an index of `-1` (fewer vectors than asked) ends the list.
5. **Step**: `{"text", "source", "score"}` from the chunks of the same state → a request works with either the previous or the new state, never with a mixture, because the state was taken once in step 2 — passed (IDX-7).
6. **Step**: DEBUG `search completed` with `best_score` (the first score or `None`) and `results` — the number of results, as in every record.
7. **Output**: the results sorted by score from the highest, not filtered by score.

#### Checkpoint Summary
- A search during a rebuild is served from the index in use and never fails: passed (verified: a search answered from the old index while a rebuild was blocked inside its build).
- Results are not filtered by score: passed.
- The query prefix of the settings is put before the query: passed.

### Trace: `Index.save`

#### Chain
1. **Input**: none.
2. **Step**: in-memory mode → `ValueError("Cannot save: index is in in-memory mode")`.
3. **Step**: take `_rebuild_lock`; `_save(self._state)` → `_write(state)`:
   - the directory of the file is created when missing;
   - `manifest.json` = `{"format_version": 1, "identity": …, "chunks": <number>, "dimensions": <number>}`, `chunks.json` = the chunks in the order of the vectors, `vectors.bin` = `faiss.serialize_index(index).tobytes()` — written into one ZIP archive in memory;
   - a temporary file is created in the same directory (`tempfile.mkstemp`), the archive is written into it and closed, `Path(temporary).replace(path)` — the atomic rename of `os.replace` — moves it into place in one step; when anything fails before the move, the temporary file is removed → checkpoint: IDX-3 — after an interrupted save the file on disk is either the previous complete index or the new one, because the rename is atomic on one file system and the temporary file lives in the same directory — passed.
4. **Step**: a failure of the write → `last_save_error` is recorded, ERROR `index save failed` (with the traceback) is logged and the error is raised; a success → `last_save_error = None` and the state in use is marked saved.
5. **Output**: nothing.

#### Checkpoint Summary
- One ZIP archive file with three entries: passed (verified: `['manifest.json', 'chunks.json', 'vectors.bin']`, `chunks: 2`, `dimensions: 8`).
- A failed save leaves the index in use untouched and raises: passed.
- Raises `ValueError` in the in-memory mode: passed.

### Trace: `Index.load`

#### Chain
1. **Input**: none.
2. **Step**: in-memory mode → `ValueError("Cannot load: index is in in-memory mode")`.
3. **Step**: take `_rebuild_lock`; `_read_persisted()` → `None` (missing, incomplete, damaged, of another format) → `False`; the index in use does not change.
4. **Step**: the state read becomes the index in use; the check is recorded.
5. **Output**: `True`.

#### Checkpoint Summary
- After the call the index reports its staleness truthfully (the check runs on the loaded identity): passed.
- Verified: `load()` → `True` after a save; `False` after garbage was written to the file.

### Trace: `Index.is_stale`

#### Chain
1. **Input**: none.
2. **Step**: `_current_identity()` — `_fingerprint()` (every listed file is read; one that cannot be read is left out of the comparison and no record is written for it), the settings and `sorted(storage.exclude_dir_suffixes)`, the versions — is compared with `self._state.identity`.
3. **Step**: the result and the time (`datetime.now(UTC).isoformat()`) are recorded under `_state_lock`.
4. **Output**: `True` when the content of the files, the settings or the exclusions differ from what the index was built from.

#### Checkpoint Summary
- Every call compares afresh and records its result, whoever makes it: passed (verified: false, then true after one file changed, then false after a refresh).
- The check never waits for a rebuild (`_rebuild_lock` is not taken) and uses no model: passed.
- A file that cannot be read during the check does not stop the check: passed.

### Trace: `Index.refresh`

#### Chain
1. **Input**: none.
2. **Step**: take `_rebuild_lock` — a refresh in course ends first; two refreshes never run in parallel.
3. **Step**: `_record_check()` → the result goes to the health report and to INFO `index check` with `stale`.
4. **Step**: not stale → in persistent mode the state in use is saved when it is not saved yet (`_save`, which raises on failure); the method reports `False`.
5. **Step**: stale → `_build()`; a failure is logged at ERROR (`index rebuild failed; the index in use stays untouched`, with the traceback) and raised; the index in use is untouched.
6. **Step**: `_fingerprint()` differs from what the build used → the check is recorded afresh, WARNING `rebuild discarded: the knowledge base changed during the build`, the index in use stays, `False` → checkpoint: IDX-8 and D7 — a discarded rebuild is a normal outcome — passed (verified: `[('INFO', 'index check', True), ('WARNING', 'rebuild discarded …')]`, result `False`, the old chunks still in use, `is_stale()` true, the next refresh published the new files).
7. **Step**: the new index is published; the check is recorded as not stale; INFO `index rebuilt` with `files`, `chunks`, `duration_ms`.
8. **Step**: in persistent mode `_save()` — on failure the error is raised after the publication (the index in use is the new one; `health()` shows `degraded`) → checkpoint: D6 — memory first — passed.
9. **Output**: `True` when the index was rebuilt and published (and, in persistent mode, saved); `False` when there was nothing to do or the rebuild was discarded.

#### Checkpoint Summary
- Rebuilds never run in parallel: passed (verified: the second refresh waited for the first; one file read at a time was observed).
- A repeated call after a failed save repeats only the save and returns `False`: passed (verified: `refresh()` → `False` and `status == "ok"` afterwards).
- A request is served from the index in use during the whole refresh: passed.

### Trace: `Index.health`

#### Chain
1. **Input**: none.
2. **Step**: under `_state_lock` — the state in use, the recorded check and the last save error are read; nothing is computed.
3. **Output**: `{"status": "ok" | "degraded", "last_save_error": <text or None>, "chunks": <number>, "stale": <bool>, "checked_at": <ISO 8601 in UTC>}`.

#### Checkpoint Summary
- Never waits for a rebuild (the rebuild lock is not taken): passed (verified: answered while a rebuild was blocked inside its build).
- `degraded` from a failed save until a save succeeds: passed.
- Verified report of an empty index: `{"status": "ok", "last_save_error": None, "chunks": 0, "stale": False, "checked_at": "…"}`.

### Trace: `IndexBuildError`

#### Chain
1. **Input**: `message`.
2. **Step**: `Exception.__init__(message)`; the property `message` returns it.
3. **Output**: the error; the entry point prints `message` and exits with code 1.

#### Checkpoint Summary
- The text names the model when the model is concerned: passed (verified: `embedding model 'missing/nope' cannot be loaded — …`).

### Trace: `SententiaApp` (constructor)

#### Chain
1. **Input**: `mcp_path="/mcp"`, `mcp_json_response=True`, `mcp_stateless_http=True`, `server_info=None`, `periodic_job=None`, `job_interval=0`, `health_source=None`.
2. **Step**: a `FastAPI(title="Sententia API")` application, two empty lists (resources, tools) and the parameters are kept.
3. **Output**: the container; no server is created and no module of the MCP SDK is imported yet.

#### Checkpoint Summary
- The container imports nothing of the domain: passed (its imports are `sententia/endpoints`, `sententia/observability` and third-party packages).

### Trace: `SententiaApp.add_rest_resource`

#### Chain
1. **Input**: `resource` — an instance of a specializing `RESTResource`.
2. **Step**: for each of `get`, `post`, `put`, `delete`: the first class of the MRO of the resource, below `RESTResource`, that defines the method in its own `__dict__` provides the handler; `self._app.add_api_route(resource.url_rule, handler, methods=[NAME])` → the code of today, unchanged.
3. **Output**: the resource answers at its route; nothing is returned.

#### Checkpoint Summary
- Direct registration keeps `app.routes` flat with `.path` and `.methods` on every entry (fastapi.md, verified on FastAPI 0.168.4): passed.
- A method that is not overridden is not registered: passed (verified: only `('/search', {'POST'})`, `('/ask', {'POST'})`, `('/files/{path:path}', {'GET'})`).

### Trace: `SententiaApp.add_mcp_tool`

#### Chain
1. **Input**: `tool` — an instance of a specializing `MCPTool`.
2. **Step**: the tool is kept in the list; nothing is translated here.
3. **Output**: nothing.

#### Checkpoint Summary
- The failures of the tool are translated when the server is built: passed.

### Trace: `SententiaApp.build_mcp_server`

#### Chain
1. **Input**: none.
2. **Step**: `MCPServer` from `mcp.server.mcpserver` and `Icon`, `ToolAnnotations` from `mcp.types` are imported inside the method → checkpoint: the module `mcp.server.fastmcp` of 1.x raises `ModuleNotFoundError` on 2.x (read in the installed 2.4.1) — the import must be the new one — passed.
3. **Step**: the server metadata from `server_info`: an empty `title`, `instructions` or `website_url` becomes `None` (the server tells only what is set); `icons` becomes `[Icon(src=url) for url in icons]` or `None`; an empty `version` becomes `"0.0.0"`. Without a `server_info` the server gets its name only (verified: the client then sees `{'name': 'Sententia', 'version': ''}`; with an empty version it sees `0.0.0`).
4. **Step**: `MCPServer("Sententia", title=…, instructions=…, website_url=…, icons=…, version=…, log_level=None)` → checkpoints: the constructor of 2.4.1 has no `host`, no `port` and no transport settings (read in `server.py`) — they are passed to `run()` — passed; `log_level=None` is the only way to keep the SDK from configuring logging: with it `_configures_logging` is false and at start uvicorn gets `log_config=None` — passed.
5. **Step**: every tool is registered — `server.tool(title=tool.title, annotations=ToolAnnotations(read_only_hint=hints.read_only, idempotent_hint=hints.idempotent, open_world_hint=hints.open_world))(_create_handler(tool))` where the handler:
   - calls `tool.execute(**arguments)` inside `try`;
   - on an exception: `text = tool.expected_failure(error)`; `text is not None` → `raise ToolError(text) from error`; otherwise the exception is raised again;
   - carries `__name__ = tool.name`, `__doc__ = tool.description` and `__signature__` — the signature of `tool.execute` with the type annotations **resolved** (`inspect.signature(tool.execute, eval_str=True)`, without `self`).
   → checkpoints:
   - the SDK derives the JSON Schema from the signature of the function: `func_metadata` calls `inspect.signature(func, eval_str=True)`, which returns a `__signature__` as it is (read in `utilities/func_metadata.py`; standard library) — so annotations left as strings are never resolved by the SDK. Verified: with the wrapper of today (annotations as strings) the tools have no output schema and no structured content on 2.4.1, and on 1.30.0 the SDK logged `Cannot create schema for type list[SearchToolResult] … is not fully defined`; with resolved annotations `tools/list` carries `outputSchema` and a result carries `structuredContent` (`search`: `{"result": [...]}`) — D27 describes exactly this form — passed;
   - a tool error: the SDK raises `ToolError("Error executing tool <name>: <text>")` and returns `is_error=True` with that text, logging at INFO; any other exception becomes `UnexpectedToolError("Error executing tool <name>")` — the model receives only that text and the SDK logs the traceback at ERROR (read in `tools/base.py`, `server.py`; verified) — D34 and MCP-8, MCP-9 — passed;
   - a handler that is a plain function runs on a worker thread of the anyio pool (`anyio.to_thread.run_sync` in `call_fn`) — passed;
   - the title must be passed: the SDK generates none (verified on 2.4.1 and on 1.30.0: a tool registered without `title` is listed with `title=None`) — passed.
6. **Step**: `server.custom_route("/health", methods=["GET"])(self.health)` — the health route of the protocol-independent implementation → checkpoint: custom routes are appended to `_custom_starlette_routes` and read when the application is built for `run()`; they never require authorization (read in `server.py`) — passed.
7. **Output**: the server — not started.

#### Checkpoint Summary
- `tools/list` carries name, title and hints for the three tools (verified: `('search', 'search', {'readOnlyHint': True, 'idempotentHint': True, 'openWorldHint': False}, ['query', 'top'])` and the same for `ask` and `files`): passed.
- `initialize` carries the server metadata (verified with the in-process client in its legacy mode: `name='Sententia'`, `version='1.2.3'`, `icons=[{'src': …}]`): passed.
- The transport settings, the host and the port are not part of the server: passed.
- The server applies no logging configuration of its own: passed.

### Trace: `SententiaApp._create_handler` (internal)

#### Chain
1. **Input**: the tool.
2. **Step**: the function `handler(**kwargs)` of step 5 above is built and returned.
3. **Output**: the function the SDK registers.

#### Checkpoint Summary
- One place where an expected failure becomes a tool error (the answer to the open point of the ADR): in the registration, not in the tools — the tools stay free of the SDK, as `tool.md` says — passed.
- The signature of the handler equals the signature of `execute` (verified: `query` and `top` for `search`, `query` and `top` for `ask`, `path` for `files`; `top` of `ask` is `integer | null`): passed.

### Trace: `SententiaApp.run`

#### Chain
1. **Input**: `host="0.0.0.0"`, `port=8000`, `logging_config=None`.
2. **Step**: tools and resources registered together → `RuntimeError("Cannot run with both tools and resources registered. Modes are mutually exclusive.")` — the two modes exclude each other.
3. **Step**: `logging_config` given → `apply_logging_config(logging_config)`; `None` → the logging of the process stays as it is.
4. **Step**: the health route is registered on the FastAPI application when it is not there yet (`add_api_route("/health", self.health, methods=["GET"])`; repeated calls do not duplicate it).
5. **Step**: a job with an interval greater than zero → `PeriodicJob(periodic_job, job_interval)` and `start()`; otherwise no job.
6. **Step**: INFO `server started` with `mode` (`"mcp"` when tools are registered, else `"rest"`), `host`, `port`.
7. **Step**: the server — MCP mode: `self.build_mcp_server().run(transport="streamable-http", host=host, port=port, streamable_http_path=self._mcp_path, json_response=self._mcp_json_response, stateless_http=self._mcp_stateless_http)`; REST mode: `uvicorn.run(self._app, host=host, port=port, log_config=None, access_log=False)`; the call blocks until the server stops → checkpoints: `run()` of 2.4.1 takes the transport settings at start (verified kwargs `{'transport': 'streamable-http', 'host': '127.0.0.1', 'port': 9000, 'streamable_http_path': '/mcp', 'json_response': True, 'stateless_http': True}`) — passed; `log_config=None` keeps uvicorn from applying its defaults and `access_log=False` switches its access line off (fastapi.md; the signature of uvicorn 0.58.0 was read) — passed.
8. **Step**: `finally` — INFO `server stopped` with `mode`; the job, when there is one, is stopped.
9. **Output**: nothing.

#### Checkpoint Summary
- The logging configuration of a host applies to the whole process before the server starts: passed.
- The servers apply no logging configuration of their own; the REST server writes no access line: passed.
- `GET /health` is served in both modes on the same host and port without authentication: passed (verified through the ASGI application of the SDK: `/health` → 200 next to `/mcp`).
- The periodic job runs from the start of the server to its stop: passed (verified with an interval of 0.02 seconds: at least two runs while the server ran, one thread, and no run after the stop).

### Trace: `SententiaApp.health`

#### Chain
1. **Input**: `request` — the HTTP request (not read).
2. **Step**: `self._health_source()` when a source is given, else `{"status": "ok"}`; a failure of the source → ERROR `health source failed` (with the traceback) and `{"status": "error"}` — the endpoint still answers with 200, as OPS-1 demands.
3. **Step**: `JSONResponse(report)` → status 200 with the report as JSON.
4. **Output**: the response.

#### Checkpoint Summary
- Never waits for a rebuild or for another request: the method is `async def`, so it runs on the event loop and takes no worker thread (verified: the handler ran on the thread of the event loop, not on a worker thread) — D25 — passed.
- Without a health source the body is `{"status": "ok"}` and nothing else: passed.
- A bound `async def` method with the annotations `Request` and `JSONResponse` is accepted by `add_api_route` of FastAPI also under `from __future__ import annotations` (verified): passed.

### Trace: `McpServerInfo`

#### Chain
1. **Input**: keyword arguments `title`, `instructions`, `website_url`, `version` (default `""`) and `icons` (default `None`).
2. **Step**: a pydantic model with `kw_only=True`.
3. **Output**: the metadata; read by `build_mcp_server`.

#### Checkpoint Summary
- An empty value is not passed to the client: passed (the conversion happens in `build_mcp_server`).

### Trace: `PeriodicJob` (constructor, `start`, `stop`)

#### Chain
1. **Input**: `job` — a routine without arguments; `interval` — greater than zero, else `ValueError`.
2. **Step**: a `threading.Event` as the stop signal; `start()` creates a daemon thread named `sententia-periodic-job` once and starts it; a second `start()` does nothing.
3. **Step**: the loop of the thread — `while not self._stop.wait(self._interval)`: the wait takes one interval, then the job runs; the next wait begins only after the run → two runs never overlap and the first run is one interval after the start → checkpoint: `Event.wait(timeout)` returns false when the time passes and true when the event is set — standard library — passed.
4. **Step**: an exception of the job → ERROR `periodic job failed` with the traceback; the loop goes on.
5. **Step**: `stop()` sets the event: a waiting thread wakes at once and ends its loop; a run in course is not interrupted and no further run starts.
6. **Output**: nothing.

#### Checkpoint Summary
- The first run is one interval after the start; runs never overlap: passed (verified: two runs in 0.16 seconds with an interval of 0.02, the second run raised and the job ran again).
- A failure of the job stops neither the background execution nor the next run: passed.
- `stop()` ends the waiting at once; a run in course ends undisturbed: passed (verified: no run after the stop).

### Trace: `SearchResource.post`

#### Chain
1. **Input**: `request: SearchRequest` — `query`, `top` (1 to 100, default 10).
2. **Step**: `started_at = monotonic()`.
3. **Step**: `self._index.search(request.query, request.top)` — the query as it is; the index puts its prefix.
4. **Step**: `SearchResultItem(text, source, score)` for every chunk → `SearchResponse(results=…)`.
5. **Step**: `log_request("search", {"top": request.top}, started_at, results=len(results), query=request.query, best_score=results[0].score if results else None, response=response)`.
6. **Output**: the response; the status is always 200.

#### Checkpoint Summary
- Type continuity: `Index.search` returns `list[dict]` with `text`, `source`, `score`; the adapter reads exactly these keys: passed.
- The record carries the number asked for, the number found and the best score: passed.
- The resource holds no business logic: passed.

### Trace: `FilesResource.get`

#### Chain
1. **Input**: `path` — as given in the URL.
2. **Step**: `started_at = monotonic()`; `self._storage.read_file(path)`.
3. **Step**: failures of the storage — `PermissionError` → `log_request("files", {"path": path}, started_at, error="access_denied")` and `HTTPException(status_code=403, detail=str(error))`; `FileNotFoundError` or `UnicodeDecodeError` → `log_request(…, error="not_found")` and `HTTPException(status_code=404, detail=str(error))` → the record is written before the status is returned, as the contract demands.
4. **Step**: `FileResponse(text=content["text"], source=content["source"])`; `log_request("files", {"path": path}, started_at, results=1, response=response)`.
5. **Output**: the response.

#### Checkpoint Summary
- 404 for not found, outside the root, inside an excluded directory and not decodable; 403 for a file that cannot be read (verified through an HTTP client: `404 {"detail": "File not found: missing.md"}`): passed.
- The `detail` is the text of the storage's error — the same text the MCP client receives for the same failure: passed.

### Trace: `AskResource.post`

#### Chain
1. **Input**: `request: AskRequest` — `query`, `top` (`None` means the number of the pipeline).
2. **Step**: `started_at = monotonic()`; `self._rag.ask(request.query, request.top)`.
3. **Step**: `LLMProviderError` → `log_request("ask", {"top": request.top}, started_at, error="llm_unavailable")` and `HTTPException(status_code=502, detail=str(error))` → for a failure after the last attempt and for a request without a place the detail is `LLM unavailable` (verified: `502 {'detail': 'LLM unavailable'}`).
4. **Step**: `AskResponse(answer=answer["answer"], sources=answer["sources"])`; `log_request("ask", {"top": request.top}, started_at, results=len(response.sources), query=request.query, response=response)`.
5. **Output**: the response; a question without data is a regular answer.

#### Checkpoint Summary
- Interface alignment: the adapter calls `RagPipeline.ask(query, top)` — the constructor of the resource takes the pipeline, not the index and the provider: passed.
- The record carries the number asked for (or `None`) and the number of sources: passed.

### Trace: `SearchTool.execute`

#### Chain
1. **Input**: `query`, `top=10`.
2. **Step**: `started_at`; `self._index.search(query, top)`; `SearchToolResult` per chunk.
3. **Step**: `log_request("search", {"top": top}, started_at, results=len(results), query=query, best_score=…, response=results)`.
4. **Output**: `list[SearchToolResult]`; the SDK turns every item into a text block of compact JSON and sends the list as structured content `{"result": […]}` (verified).

#### Checkpoint Summary
- The type annotations of the parameters and of the result are kept on the registered handler — the SDK derives the schema from them: passed.
- An empty search gives the text `[]` (verified on 2.4.1 with structured output): passed.

### Trace: `FilesTool.execute`

#### Chain
1. **Input**: `path`.
2. **Step**: `started_at`; the path of the call is noted in a thread-local slot of the tool (`self._requested.path = path`) — one tool instance serves every thread of the pool, and `expected_failure` is called by the handler on the same thread right after `execute` raised.
3. **Step**: `self._storage.read_file(path)`; `PermissionError` → `log_request("files", {"path": path}, started_at, error="access_denied")` and the error is raised again; `FileNotFoundError` or `UnicodeDecodeError` → `log_request(…, error="not_found")` and the error is raised again.
4. **Step**: `FilesToolResult(text, source)`; `log_request("files", {"path": path}, started_at, results=1, response=result)`.
5. **Output**: the result.

#### Checkpoint Summary
- The tool raises ordinary exceptions and uses no type of the SDK: passed.
- The record is written before the failure is raised: passed.

### Trace: `FilesTool.expected_failure`

#### Chain
1. **Input**: `error` — the failure raised by `execute` on the same thread.
2. **Step**: `FileNotFoundError` or `UnicodeDecodeError` → `f"File not found: {path}"`; `PermissionError` → `f"Access denied: {path}"`; anything else → `None`.
3. **Output**: the text for the model, or `None`.

#### Checkpoint Summary
- Interface consistency — where the path comes from: the signature takes the error only. The storage names the path in its `FileNotFoundError` and in its `PermissionError`, but a `UnicodeDecodeError` raised by `data.decode` carries no file name (verified: the exception has no `filename`), so the text cannot be built from the error alone. The path of the call is therefore noted in a thread-local slot in `execute`; a thread-local, not an attribute of the tool, because several threads share one tool instance — passed (verified: after `execute("bad.md")` raised a `UnicodeDecodeError`, `expected_failure` returned `File not found: bad.md`).
- The contract's texts are produced exactly: passed.

### Trace: `AskTool.execute`

#### Chain
1. **Input**: `query`, `top=None`.
2. **Step**: `started_at`; `self._rag.ask(query, top)`.
3. **Step**: `LLMProviderError` → `log_request("ask", {"top": top}, started_at, error="llm_unavailable")` and the error is raised again.
4. **Step**: `AskToolResult(answer, sources)`; `log_request("ask", {"top": top}, started_at, results=len(result.sources), query=query, response=result)`.
5. **Output**: the result.

#### Checkpoint Summary
- A question without data is a regular result: passed.
- An unavailable LLM leaves the tool as it is: passed.

### Trace: `AskTool.expected_failure`

#### Chain
1. **Input**: `error`.
2. **Step**: `LLMProviderError` → `"LLM unavailable"`; anything else → `None`.
3. **Output**: the text, or `None`.

#### Checkpoint Summary
- Every failure of the LLM — a timeout, a status, the exhausted attempts, no place — reaches the model as `LLM unavailable` (verified through the in-process client: `Error executing tool ask: LLM unavailable`; for the files tool `Error executing tool files: File not found: missing.md`, `… File not found: bad.md` and `… Access denied: locked.md`): passed.

### Trace: the request and result models of the adapters — `SearchRequest`, `SearchResultItem`, `SearchResponse`, `FileResponse`, `AskRequest`, `AskResponse`, `SearchToolResult`, `FilesToolResult`, `AskToolResult`

#### Chain
1. **Input**: keyword arguments.
2. **Step**: pydantic models with `kw_only=True` and empty defaults — `SearchRequest(query="", top=10)` with `top` from 1 to 100, `SearchResultItem`, `SearchResponse`, `FileResponse`, `AskRequest(query="", top=None)`, `AskResponse`, `SearchToolResult`, `FilesToolResult`, `AskToolResult` — the code of today, unchanged.
3. **Output**: the models.

#### Checkpoint Summary
- The REST endpoints keep their request and response formats; the MCP tools keep the structure of their results: passed.
- `top` of `AskRequest` and of the two MCP tools carries no range, unlike `SearchRequest` (1 to 100) — intentional, as the code of today: a number below one is served as an empty search (the no-data answer, the text `[]`): passed.

### Trace: `main`

#### Chain
1. **Input**: `argv` — `None` means `sys.argv`.
2. **Step**: `_serve(argv)` runs inside `try`:
   a. `parse_cli_args(argv)` → a mistake of the parser raises `SystemExit(2)` and propagates as it is;
   b. `SententiaConfig(env_file=result.env_file, cli_overrides={the values of the result that are set})` — `env_file` is not an override; a `SententiaConfigError` goes to the handler of step 3;
   c. the cells of the domain are imported (`sententia.app`, `sententia.index`, `sententia.llm`, `sententia.rag`, `sententia.storage`, `sententia.observability`) **before** the logging configuration is applied → checkpoint: `transformers` installs a handler of its own when it is imported (read in its `logging.py`); `sententia.index` imports `sentence_transformers`, which imports `transformers` — applying the configuration after the import replaces that handler with the one of the service (the `transformers` logger is named in the configuration) — passed;
   d. `apply_logging_config(build_logging_config(config.log_level, config.log_format))`;
   e. `config.unknown_variables` → WARNING `unknown settings variables` with `variables`;
   f. the version — `importlib.metadata.version("sententia")`; `PackageNotFoundError` → `"0.0.0"` and WARNING `version of the package is unknown; the server reports 0.0.0`;
   g. INFO `service starting` with `mode` (`"mcp"` or `"rest"`), `host`, `port` and the main settings without secrets: `index_path`, `llm_protocol`, `llm_url`, `llm_model`, `embedder_model`, `chunk_size`, `chunk_overlap`, `index_code_blocks`, `exclude_dir_suffixes`, `ask_top`, `refresh_interval`, `log_level`, `log_format` — `llm_token` is never among them;
   h. `Storage(config.data_dir, config.exclude_dir_suffixes)`;
   i. `Index(storage, config.index_path, settings=IndexSettings(embedder_model=config.embedder_model, chunk_size=config.chunk_size, chunk_overlap=config.chunk_overlap, passage_prefix=config.passage_prefix, query_prefix=config.query_prefix, index_code_blocks=config.index_code_blocks))` — an `IndexBuildError` goes to the handler of step 3;
   j. the provider — `OpenaiProvider(config.llm_url, config.llm_model, config.llm_token, config.llm_timeout, config.llm_attempts, config.llm_max_tokens)` for the protocols `openai` and `ollama`, `AnthropicProvider(…)` with the same arguments for `anthropic`;
   k. `RagPipeline(index, provider, config.rag_prompt, config.rag_no_answer, config.ask_top)`;
   l. `SententiaApp(mcp_path=config.mcp_path, mcp_json_response=config.mcp_json_response, mcp_stateless_http=config.mcp_stateless_http, server_info=McpServerInfo(title=config.mcp_title, instructions=config.mcp_instructions, website_url=config.mcp_website_url, version=version, icons=config.mcp_icons), periodic_job=index.refresh, job_interval=config.refresh_interval, health_source=index.health)`;
   m. MCP mode (`config.mcp`) registers `SearchTool(index)`, `AskTool(rag)`, `FilesTool(storage)`; REST mode registers `SearchResource(index)`, `AskResource(rag)`, `FilesResource(storage)`;
   n. `app.run(host=config.host, port=config.port)` — no logging configuration is passed: the one of the service is already in effect;
   o. `finally: provider.close()`.
3. **Step**: a failure reaches `_fail(error)`: an error with a `message` (`SententiaConfigError`, `IndexBuildError`) → the message goes to stderr; any other exception → ERROR `service failed to start` with the traceback through the logger (it appears only when a logging configuration is in effect) and the line `sententia: <Class>: <error>` to stderr; then `SystemExit(1)`. A `SystemExit` is treated separately: code 0 (the help of the parser) and code 2 (a mistake of the parser) are passed on unchanged; any other code comes from the server — uvicorn ends the process with code 3 when it cannot bind the port (`STARTUP_FAILURE`, read in `uvicorn/config.py` and `server.py` of 0.58.0) — and the entry point writes `sententia: the server failed to start` to stderr and ends with code 1, as the contract demands for every failure at the start but the parser's. → checkpoint: verified for both modes (a server raising `SystemExit(3)` under REST and under MCP → exit code 1) — passed.
4. **Output**: nothing; the process ends when the server stops.

#### Checkpoint Summary
- The service starts without command-line arguments when the required settings come from the environment or the env file: passed (verified: `main([])` assembled REST mode from the four required variables of the environment).
- An invalid configuration stops the start with the message on stderr and exit code 1, without a traceback: passed (verified: four lines of the message, code 1).
- A model that cannot be loaded stops the start the same way and names the model: passed (verified).
- A mistake on the command line ends with code 2: passed (verified: `--nope`).
- A server that cannot start ends with code 1 and one line, never with the code of the server library: passed (verified in both modes).
- An unexpected exception at the start: one line on stderr and an ERROR record `service failed to start` with the traceback in the log of the service: passed (verified).
- The logging configuration is in effect before the first component is created: the records `unknown settings variables`, `service starting` and `index built` were written as JSON lines of the service — passed.
- The LLM token appears in no record: `service starting` lists the settings by name and the token is not among them — passed.
- The provider is closed after the server stops: passed.
- Both modes register three endpoints and never the other kind: passed.

---

## Algorithm Design

For every new and changed contract entity. «Algorithm» states behaviour, not code; the names in backticks are the ones used in the traces.

### `JsonFormatter`

**Responsibility**: the default form of the logs of the service — one JSON object per record.

**Algorithm:**
```
1. payload = {time: ISO 8601 in UTC from record.created, level: record.levelname,
              logger: record.name, message: record.getMessage()}
   → the fixed fields, in this order
2. FOR every (key, value) of record.__dict__ WHERE key not in STANDARD_ATTRIBUTES:
   - payload[key] = value                         → one field per contextual value
3. IF record.exc_info:
   - payload.exception = formatException(record.exc_info)
4. RETURN json.dumps(payload, ensure_ascii=False, default=str)
```

**Errors:**
- A contextual value without a JSON form → written with `str` (never an error of formatting).

**Edge Cases:**
- No context → only the four fixed fields.
- A message with `%` arguments → formatted by `getMessage()`.
- A traceback with newlines → escaped by `json.dumps`; the record stays one line.

### `TextFormatter`

**Responsibility**: a readable form of the same record for development.

**Algorithm:**
```
1. line = f"{time} {level} {logger}: {message}"
2. FOR every contextual (key, value): line += f" {key}={value!r}"
3. IF record.exc_info: line += "\n" + formatException(record.exc_info)
4. RETURN line
```

**Edge Cases:**
- A string with spaces (a prefix that ends with a space) stays visible through `repr`.

### `build_logging_config`

**Responsibility**: the logging configuration of the service for one level and one format.

**Algorithm:**
```
1. IF level not in (DEBUG, INFO, WARNING, ERROR, CRITICAL): RAISE ValueError
   IF log_format not in (json, text): RAISE ValueError
2. formatter = JsonFormatter when log_format is json, TextFormatter when it is text
3. RETURN the dictionary:
   - version 1, disable_existing_loggers False
   - formatters.service = the formatter class by its dotted name
   - handlers.stderr   = a stream handler to the error stream with the formatter
   - loggers.sententia = handler stderr, level <level>, propagate False
   - loggers.<name>    = handler stderr, level WARNING, propagate False
                         for dotenv, httpx, httpx2, mcp, sentence_transformers,
                         transformers, uvicorn
   - root              = handler stderr, level WARNING
```

**Errors:**
- `ValueError` naming the unknown value → the configuration of the service never passes one (it rejects the same values first).

**Edge Cases:**
- A logger of a library that is not named → served by the root logger at WARNING in the format of the service.
- The dictionary is a plain value: it can be built, compared and passed around.

### `apply_logging_config`

**Responsibility**: put a logging configuration in effect for the whole process.

**Algorithm:**
```
1. FOR every existing logger (root included):
   - remove its handlers, clear its filters, level NOTSET,
     propagate True, not disabled
2. dictConfig({**config, disable_existing_loggers: False})
```

**Errors:**
- A malformed dictionary → the error of `logging.config` (`ValueError`), not caught.

**Edge Cases:**
- Called twice → the second configuration replaces the first completely.
- Called before any logger exists → only the root is restored.
- A host's dictionary that omits `disable_existing_loggers` → existing loggers stay enabled.

### `log_request`

**Responsibility**: the record of one request, the same for REST and MCP.

**Algorithm:**
```
1. duration_ms = round((monotonic() - started_at) * 1000)
2. context = {operation, **params, results, duration_ms}; IF error: context.error = error
3. WRITE INFO "request completed" (or "request failed" when error is set) with context
4. IF query, best_score or response is set:
   - WRITE DEBUG "request details" with operation and the values that are set;
     response converted (model → model_dump(mode="json"), list of models → list of dumps)
```

**Edge Cases:**
- A request shorter than a millisecond → `duration_ms == 0`.
- Only `response` set (the `files` adapters) → the DEBUG record carries it alone.
- DEBUG switched off → the second record is not built.
- `error=""` → a completed request.

### `SententiaConfig`

**Responsibility**: every setting of the service, resolved from four sources and complete when created.

**Algorithm:**
```
1. (values, failures) = read_env_file(env_file)
   - no path or "" → ".env" of the working directory; absent → nothing to read
   - the file cannot be opened → one failure naming the path, no values
   - every binding with a key, without error and not empty → a value
     (an empty value is kept for the two prefixes); every binding with an error → a failure naming the line
2. sources, from the lowest to the highest priority: defaults < env file < environment
   with the prefix SENTENTIA_ < values given in code; then every cli_overrides value
   that is not None overwrites
3. empty rule: for every field a value that is missing, None or "" becomes the default
   — except passage_prefix and query_prefix, where "" is the setting
4. comma lists: exclude_dir_suffixes and mcp_icons are split (items stripped, empty items dropped)
5. FOR every setting IN THE ORDER OF THE SETTINGS (the table below):
   - check the value → the typed value, or one failure line
6. IF failures: RAISE SententiaConfigError with all the lines
   (the lines of the env file first, then the settings in their order)
7. unknown_variables = sorted names with the prefix, from the environment and the env
   file, that are not settings (compared in upper case)
8. RETURN the configuration
```

The checks, in the order of the settings (`NAME` is the variable):

| Setting | Check — the text after «— expected» when it fails |
|---------|----------------------------------------------------|
| `data_dir` | not empty, else `required (not set by CLI, environment or .env)`; the directory exists, else `an existing directory` (the line shows the path as given) |
| `index_path` | none; `""` → `None` |
| `llm_protocol` | not empty, else `required (not set by CLI, environment or .env)`; one of `openai`, `anthropic`, `ollama`, else `one of: openai, anthropic, ollama` (the value in single quotes) |
| `llm_url`, `llm_model` | not empty, else `required (not set by CLI, environment or .env)` |
| `llm_token` | `anthropic` without a token → `required for anthropic — expected an API key`; a value that is not text → `invalid type — expected an API key`; the value is never shown |
| `mcp` | a boolean (`true`/`false`, the forms pydantic accepts), else `true or false` |
| `host` | none |
| `port` | a whole number from 1 to 65535, else `a number from 1 to 65535` |
| `refresh_interval` | a whole number, 0 or greater, else `a whole number of seconds, 0 or greater` |
| `index_code_blocks` | a boolean, else `true or false` |
| `chunk_size` | a whole number greater than 0, else `a whole number greater than 0` |
| `chunk_overlap` | a whole number, 0 or greater, else `a whole number, 0 or greater, less than the chunk size`; then, when the chunk size itself passes its own check, less than the chunk size, else `a value less than the chunk size` |
| `embedder_model` | not empty, else `required (not set by CLI, environment or .env)` |
| `passage_prefix`, `query_prefix` | none — any text, empty included |
| `exclude_dir_suffixes` | none |
| `mcp_title`, `mcp_instructions` | not empty, else `required (not set by CLI, environment or .env)` |
| `mcp_website_url` | an `http` or `https` URL, else `an http or https URL` |
| `mcp_icons` | a list of `http` or `https` URLs, else `http or https URLs` (the first bad one is shown); a value that is not a list → `a comma-separated list of http or https URLs` |
| `mcp_json_response`, `mcp_stateless_http` | a boolean, else `true or false` |
| `mcp_path` | starts with `/`, else `a path that starts with /` |
| `ask_top` | a whole number, 1 or greater, else `a whole number, 1 or greater` |
| `rag_prompt` | text; no placeholder other than the three, else `{question} is not a placeholder — expected {context} and {query}` (a typo is reported first); then `{context}` and `{query}` present, else `{context} is missing — expected {context} and {query}` (or `{query}`) |
| `rag_no_answer` | not empty, else `required (not set by CLI, environment or .env)` |
| `llm_timeout` | a number greater than 0, else `a number of seconds greater than 0` |
| `llm_max_tokens` | none when `None`; a whole number greater than 0, else `a whole number greater than 0` |
| `llm_attempts` | a whole number, 1 or greater, else `a whole number, 1 or greater` |
| `log_level` | one of `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`, else `one of: DEBUG, INFO, WARNING, ERROR, CRITICAL` (the value in single quotes) |
| `log_format` | one of `json`, `text`, else `one of: json, text` (the value in single quotes) |

A number is parsed the way pydantic parses it (a string of digits, an integer); a boolean is not a number.

**Errors:**
- `SententiaConfigError` → one message with every failure → the command line prints it to stderr and exits with code 1; a library caller catches it and reads `message`.

**Edge Cases:**
- A variable of the environment with an empty value → not set (the default applies); for the two prefixes → the setting.
- A name in lower case in the env file (`sententia_port`) → the setting.
- `${NAME}` in a value → kept as written (no interpolation).
- An unquoted value of several lines in the env file → only the first line is the value, each other line is a failure naming its number.
- The env file given explicitly is missing → its failure line plus every setting that only it supplied is reported as required, in one message.
- `refresh_interval` of `0` → valid (no background refresh).
- `mcp_icons` empty or absent → `None`.

### `SententiaConfigError`

**Responsibility**: the error of an invalid configuration.

**Algorithm:**
```
1. keep message (every failure, one per line); str(error) is the same text
```

### `parse_cli_args`

**Responsibility**: read the command line into overrides of the settings.

**Algorithm:**
```
1. argv = sys.argv[1:] when argv is None
2. parser: data_dir (positional, optional), --env-file, --index-path,
   --llm-protocol (choices), --llm-url, --llm-model, --llm-token, --mcp (flag),
   --host, --port (integer) — every default None
3. parse → a mistake is reported by the parser and the program ends with code 2
4. RETURN ParseCliResult with the values that were given
```

**Errors:**
- `SystemExit(2)` from argparse → the operator sees the line of the parser.

**Edge Cases:**
- No arguments → every value `None`.
- `--mcp` given twice → `True`.
- `--port 0` or `70000` → the parser accepts an integer; the configuration rejects the value.

### `ParseCliResult`

**Responsibility**: the values that were given on the command line.

**Algorithm:**
```
1. keep the ten values; a value that was not given is None
```

**Edge Cases:**
- Without arguments the model is valid and every value is `None`.
- The configuration ignores every `None` when it applies the values as overrides.

### `MCPTool`

**Responsibility**: the base contract of an MCP tool.

**Algorithm:**
```
1. title → the name of the tool
2. annotations → ToolHints(read_only=True, idempotent=True, open_world=False)
3. expected_failure(error) → None
4. execute → RAISE NotImplementedError
```

**Edge Cases:**
- A tool that defines `name` as a class attribute (the three tools of the service) → `title` follows it.

### `ToolHints`

**Responsibility**: hints that tell an MCP client what a tool does to its environment.

**Algorithm:**
```
1. a pydantic model with read_only, idempotent and open_world;
   the defaults True, True, False — a tool that only reads, can be repeated
   and knows no world outside the knowledge base
```

### `RESTResource`

**Responsibility**: the base contract of a REST resource.

**Algorithm:**
```
1. url_rule → RAISE NotImplementedError
2. get, post, put, delete → RAISE NotImplementedError("Method Not Allowed")
```

**Edge Cases:**
- The code of today is kept as it is.

### `Storage`

**Responsibility**: the boundary of the knowledge base — which files belong to it and their content.

**Algorithm (`list_files`):**
```
1. FOR every directory of os.walk(base, followlinks=False):
   - leave out the subdirectories whose name ends with an excluded suffix
2. FOR every file whose name ends with ".md":
   - relative = _inside(path)
   - IF relative is not None: append it
3. RETURN the sorted paths
```

**Algorithm (`_inside`, the rule of membership):**
```
1. resolved = candidate.resolve()
   IF resolved is not inside base: RETURN None        → a traversal or a link outside
2. IF a directory of resolved relative to base ends with an excluded suffix:
   RETURN None                                        → an excluded directory, also through a link
3. RETURN the path as reached, relative to base
```

**Algorithm (`read_file`, `read_bytes`):**
```
1. candidate = normpath(base / file_path); relative = _inside(candidate)
   IF relative is None, or its name does not end with ".md", or it is not a file:
   RAISE FileNotFoundError("File not found: <file_path>")
2. data = read the bytes
   - PermissionError → RAISE PermissionError("Access denied: <file_path>")
   - another OSError  → RAISE FileNotFoundError("File not found: <file_path>")
3. read_bytes: RETURN data
   read_file:   RETURN {"text": data.decode("utf-8"), "source": <relative as reached>}
```

**Errors:**
- `FileNotFoundError` → REST 404, MCP `File not found: <path>`, the index skips the file.
- `PermissionError` → REST 403, MCP `Access denied: <path>`, the index skips the file.
- `UnicodeDecodeError` → REST 404, MCP `File not found: <path>`, the index skips the chunks of the file.

**Edge Cases:**
- The root itself has a name that ends with an excluded suffix → never excluded (only directories below the root are).
- A file is never matched by suffix: `wiki.next.md` belongs to the base.
- A directory named `*.md` → not a file → not found.
- The root does not exist → `list_files()` returns `[]`.
- The extension is compared exactly: `NOTE.MD` is neither listed nor readable.
- A symbolic link to a directory is not entered; a link to a file inside the root is a regular file reached by the link's own path; a link to a file outside the root is not found.
- An empty list of suffixes → nothing excluded.

### `Provider`

**Responsibility**: the contract of every LLM provider and the behaviour they share — the places, the time budget, the attempts and the pauses.

**Algorithm (constructor):**
```
1. IF timeout <= 0, max_attempts < 1, or max_tokens < 1 when it is set: RAISE ValueError
2. keep url without trailing slashes, model, token, timeout, max_attempts, max_tokens
3. client = one httpx.Client with base_url = url
```

**Algorithm (`generate`):**
```
1. IF no place is free among the eight of the process:
   RAISE LLMProviderError("LLM unavailable")
2. deadline = monotonic() + max(60, timeout)
3. attempt = 1
4. LOOP:
   a. remaining = deadline - monotonic()
      IF remaining <= 0: RAISE LLMProviderError("LLM unavailable") from the last failure
   b. TRY request(prompt, min(timeout, remaining))
      - success → RETURN the answer
      - LLMProviderError that is not repeatable → RAISE it as it is
      - LLMProviderError repeatable AND attempt >= max_attempts
        → RAISE LLMProviderError("LLM unavailable") from it
      - LLMProviderError repeatable with attempts left:
        pause = retry_after of the failure, or min(0.5 * 2 ** (attempt - 1), 30)
        WRITE WARNING "llm request will be repeated" (provider, attempt, reason, pause)
        remaining = deadline - monotonic()
        IF remaining <= 0: RAISE LLMProviderError("LLM unavailable") from it
        sleep(min(max(pause, 0), remaining)); attempt += 1
5. FINALLY: give the place back
```

**Errors:**
- `LLMProviderError("LLM unavailable")` → REST `/ask` 502 with that text; MCP `ask` → `LLM unavailable`; not repeatable.
- `LLMProviderError` that is not repeatable from `request` (a timeout, another status, a malformed answer) → raised unchanged → the same reactions of the adapters.
- `ValueError` at creation for a value that breaks a rule.

**Edge Cases:**
- `max_attempts == 1` → one attempt, no pause.
- `Retry-After` longer than the time that remains → the pause takes the rest of the budget, then the request fails without another attempt.
- `Retry-After: 0` → no pause.
- A timeout above sixty seconds → the budget is the timeout (nothing is cut).
- A failure that is not repeatable after a repeated one → raised as it is (the request ends).
- `close()` twice → no error.

### `LLMProviderError`

**Responsibility**: the one failure of a request to an LLM.

**Algorithm:**
```
1. keep message, retryable (default False), retry_after (default None)
2. str(error) = message
```

**Edge Cases:**
- Raised with one argument, as the code of today does → `retryable=False`, `retry_after=None`.

### `retry_after_seconds`

**Responsibility**: the wait the API asks for.

**Algorithm:**
```
1. value = response.headers.get("Retry-After"); absent → RETURN None
2. value stripped: digits only → RETURN float(value)
3. moment = parsedate_to_datetime(value)  (a naive datetime is taken as UTC)
   a ValueError of the parser → RETURN None
4. RETURN max(0, (moment - now in UTC) in seconds)
```

**Edge Cases:**
- A date in the past → `0.0`.
- A value of neither form (`soon`, `1.5`) → `None`.

### `OpenaiProvider`

**Responsibility**: the LLM provider for OpenAI and Ollama — one attempt against the chat completions API.

**Algorithm (`request`):**
```
1. headers = {Content-Type: application/json};
   IF token is set: headers.Authorization = "Bearer <token>"
2. body = {model, messages: [{role: "user", content: prompt}]};
   IF max_tokens is set: body.max_tokens = max_tokens
3. WRITE DEBUG "llm request" (provider, url, body, timeout) — no header
4. TRY response = client.post("/v1/chat/completions", json=body, headers, timeout)
   - TimeoutException                     → RAISE LLMProviderError(not repeatable)
   - NetworkError, RemoteProtocolError    → RAISE LLMProviderError(retryable)
   - another HTTPError                    → RAISE LLMProviderError(not repeatable)
5. WRITE DEBUG "llm response" (provider, status, body)
6. IF status 429 or 5xx → RAISE LLMProviderError(retryable, retry_after = retry_after_seconds(response))
   IF not a success      → RAISE LLMProviderError(not repeatable)
7. answer = response.json()["choices"][0]["message"]["content"]
   IF it cannot be read or is not text → RAISE LLMProviderError(not repeatable)
8. RETURN answer
```

**Errors:**
- Every failure is a `LLMProviderError`; only step 4's connection failures and step 6's first branch are repeatable.

**Edge Cases:**
- Without a token (Ollama) → no `Authorization` header.
- `max_tokens` not set → the field is not sent.

### `AnthropicProvider`

**Responsibility**: the LLM provider for Anthropic Claude — one attempt against the Messages API.

**Algorithm (`request`):** the one of `OpenaiProvider` with: the check of the token first (no token → `LLMProviderError`, not repeatable), the headers `x-api-key` and `anthropic-version: 2023-06-01`, the URL `/v1/messages`, `max_tokens` always present (the limit of the provider or 4096), and the answer at `["content"][0]["text"]`.

**Errors:** as `OpenaiProvider`.

**Edge Cases:**
- `max_tokens` not set → 4096 is sent.

### `RagPipeline`

**Responsibility**: answer questions from one index through one LLM, with one template.

**Algorithm (constructor):**
```
1. check the template:
   - not text → RAISE ValueError
   - names = every placeholder of the form {word} whose brace is not preceded by "$"
   - another name found     → RAISE ValueError naming it (a typo is reported first)
   - {context} or {query} missing → RAISE ValueError naming it
2. IF default_top < 1: RAISE ValueError
3. keep index, llm_provider, template, no_answer_text, default_top
```

**Algorithm (`ask`):**
```
1. results = index.search(query, top when it is not None else default_top)
2. IF no result:
   RETURN {"answer": no_answer_text, "sources": []}       → the LLM is not asked
3. context = the texts joined by a double newline
   sources = the unique paths, in the order of the chunks
4. prompt = the template with {context}, {query} and {fallback} replaced in one pass
5. answer = llm_provider.generate(prompt)                 → a failure is not caught
6. RETURN {"answer": answer, "sources": sources}
```

**Errors:**
- `ValueError` at creation for a template without its placeholders, with another placeholder, or for `default_top` below 1.
- `LLMProviderError` from `generate` → propagates to the adapter.

**Edge Cases:**
- A chunk that itself contains `{query}` or `{fallback}` → left as it is (one pass of substitution).
- `${context}` in a template → plain text.
- A template that uses `{fallback}` several times → every occurrence is replaced.
- An empty index → the no-data text, no LLM call.

### `ask`

The function of the cell.

**Responsibility**: answer one question in one call.

**Algorithm:**
```
1. pipeline = RagPipeline(index, llm_provider, prompt_template, no_answer_text, default_top=top)
2. RETURN pipeline.ask(query)
```

**Errors:**
- The ones of `RagPipeline` (the template is checked on every call).

**Edge Cases:**
- The default values of the parameters are the constants `DEFAULT_PROMPT_TEMPLATE` and `DEFAULT_NO_ANSWER` of the module, exported by the facade next to `RagPipeline` and `ask`.

### The default template

`DEFAULT_PROMPT_TEMPLATE` — the prompt of today with the context and the question in tags and two additions: the no-data text through `{fallback}` and the instruction about the language. The same text is kept in `sententia/config/config.py` as the default of `rag_prompt` (the configuration imports no cell of the domain); a test of the integration level asserts that the two constants are equal.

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

`DEFAULT_NO_ANSWER` — `Недостаточно данных для ответа на данный вопрос` (the phrase of today).

### `IndexSettings`

**Responsibility**: the parameters of indexing; with the content of the files they form the identity of an index.

**Algorithm:**
```
1. defaults: embedder_model "intfloat/multilingual-e5-base", chunk_size 600,
   chunk_overlap 60, passage_prefix "passage: ", query_prefix "query: ",
   index_code_blocks True
2. IF chunk_size <= 0 or chunk_overlap < 0 or chunk_overlap >= chunk_size:
   RAISE ValidationError (pydantic)
```

**Edge Cases:**
- `chunk_overlap == 0` → valid (no overlap); `chunk_overlap == chunk_size - 1` → valid.
- Empty prefixes → valid.

### `Index`

**Responsibility**: the index of the knowledge base, kept actual while the service runs. The algorithm below is the creation; every operation has its own section.

**Internal state:**
- `_state` — one immutable state: the vector index, the chunks, the identity (`sources`, `settings`, `versions`) and the flag `saved`. It is only ever replaced as a whole.
- `_rebuild_lock` — held by every operation that builds, saves or loads; `refresh`, `index_directory`, `save` and `load` take it.
- `_model_lock` — held around one `encode` call.
- `_state_lock` — held while the recorded check, its time and the last save error are read or written.
- `_stale`, `_checked_at`, `_last_save_error` — what `health()` reports.

**Algorithm:**
```
1. IF index_path is set and empty: RAISE ValueError
2. load the embedding model
   - a failure → RAISE IndexBuildError naming the model
3. taken = the persisted state read from the file (persistent mode), or nothing
   - a "<index_path>.meta" file that exists → WRITE INFO "obsolete metadata file ignored"
4. IF something is taken:
   - it becomes the index in use
   - IF the check finds it actual → WRITE INFO "index loaded"; DONE
5. TRY candidate = build()
   - a failure:
     - nothing was taken → RAISE IndexBuildError("the index cannot be built: …") — no record
     - something was taken   → WRITE ERROR "index rebuild failed; the stale index stays in use"; DONE
6. IF the knowledge base changed during the build AND something was taken:
   - record the check afresh; WRITE WARNING "rebuild discarded …"; DONE
7. publish candidate; record the check (stale exactly when the base changed meanwhile)
   - a non-empty index replaced by an empty one → WRITE WARNING "non-empty index replaced by an empty one"
   WRITE INFO "index built" (nothing was taken) or "index rebuilt" (files, chunks, duration)
8. IF persistent mode AND the base did not change:
   TRY save(candidate) — a failure is logged at ERROR and shown by health(); the start goes on
```

**Errors:**
- `IndexBuildError` → the entry point prints the message and exits with code 1.
- A failed first build with a usable stale index → ERROR record, the service starts on the stale index.
- A failed save → ERROR record `index save failed`, `health()` reports `degraded`.

**Edge Cases:**
- In-memory mode → step 3 and step 8 do not apply.
- The persisted file is of an earlier format, incomplete or damaged → nothing is taken; the index is built and the file is replaced.
- An empty knowledge base → an empty index; `chunks == 0`.
- The files change during the first build and nothing was taken → the new index is published as stale and is not saved; the next refresh rebuilds.

### `Index._build` (internal) and the cleaning of the text

**Algorithm:**
```
1. FOR every file of the knowledge base:
   - TRY data = storage.read_bytes(path)
     - OSError → WRITE WARNING "file skipped" (path, reason); CONTINUE
   - fingerprint += [path, sha256(data)]
   - TRY text = data.decode("utf-8")
     - UnicodeDecodeError → WRITE WARNING "file skipped" (path, reason); CONTINUE
   - cleaned = clean_markdown(text, index_code_blocks)
   - chunks += split_text(cleaned, chunk_size, chunk_overlap), each with its source path
2. vectors = embed(passage_prefix + text of every chunk), or embed(["probe"]) when there is no chunk
3. index = IndexFlatIP(dimensions of the vectors); add the vectors when there are chunks
4. RETURN a state: index, chunks, identity {sources: fingerprint,
   settings: {index: settings, exclude_dir_suffixes: sorted(storage.exclude_dir_suffixes)},
   versions: {format: 1, cleaning: 1}}, saved False
```

`clean_markdown(text, code_blocks)`:
```
1. IF NOT code_blocks: RETURN clean_prose(text without a paired ``` block)   — the pipeline of today
2. split the text into prose and the content of paired code blocks
   (a fence line starts with three backticks after optional spaces;
   a block ends at the next fence line; an unclosed fence is prose)
3. clean_prose of every prose part: images removed, links reduced to their text,
   heading markup removed, three or more newlines reduced to two, stripped
4. RETURN the parts that are not empty, joined by a double newline
```

`split_text(text, size, overlap)` — the function of today with two parameters; the algorithm does not change.

**Edge Cases:**
- A readable file with broken encoding → in the fingerprint, without chunks.
- A file that cannot be read at all → in neither.
- A file whose cleaned text is empty → no chunk, but it stays in the fingerprint.
- `~~~` fences → not recognized.

### `Index._embed` (internal)

**Algorithm:**
```
1. FOR every batch of 64 texts:
   - WITH the model lock: part = model.encode(batch, show_progress_bar=False)
2. concatenate the parts; norms of zero become 1; divide by the norms; cast to float32
3. RETURN the array (len(texts), dimensions)
```

### `Index.index_directory`

**Algorithm:**
```
1. WITH the rebuild lock:
2. TRY candidate = build()
   - a failure → WRITE ERROR "index rebuild failed; the index in use stays untouched"; RAISE it
3. stale = the fingerprint now differs from what the build used
4. publish candidate; record the check (stale)
5. WRITE INFO "index built" (files, chunks, dimensions, duration, stale)
6. RETURN {"files": …, "chunks": …, "dimensions": …}
```

**Edge Cases:**
- Not saved, in either mode; a later refresh or the host saves it.
- Waits for a refresh in course.

### `Index.search`

**Algorithm:**
```
1. state = the state in use; top_k = top, or default_top when top is None
2. IF no state, no chunk, or top_k <= 0: RETURN []
3. vector = embed([query_prefix + query])
4. distances, indices = state.index.search(vector, top_k)
5. results = for every position until an index of -1: the chunk of the state with its score
6. WRITE DEBUG "search completed" (best_score, results — the number of results)
7. RETURN results
```

**Edge Cases:**
- `top` above the number of chunks → fewer results.
- An empty index → `[]`.
- Called during a rebuild → the previous state until the new one is published.

### `Index.save`

**Algorithm:**
```
1. IF in-memory mode: RAISE ValueError
2. WITH the rebuild lock: save(the state in use)
```

`save(state)`:
```
1. TRY write(state)
   - a failure → last_save_error = the text of the error;
                WRITE ERROR "index save failed" (path, traceback); RAISE the error
2. last_save_error = None; the state in use is marked saved
```

`write(state)`:
```
1. create the directory of the file when it is missing
2. build one ZIP archive in memory with three entries:
   - manifest.json: {"format_version": 1, "identity": …, "chunks": n, "dimensions": d}
   - chunks.json:   the chunks in the order of the vectors
   - vectors.bin:   faiss.serialize_index(index) as bytes
3. write the archive into a temporary file of the same directory and close it
4. Path(temporary).replace(path)   — the atomic rename
   - a failure before the move → remove the temporary file; RAISE
```

**Errors:**
- `ValueError` in the in-memory mode.
- The error of the file system, after the ERROR record.

### `Index.load`

**Algorithm:**
```
1. IF in-memory mode: RAISE ValueError
2. WITH the rebuild lock:
   - taken = the persisted state; nothing usable → RETURN False
   - publish taken; record the check; RETURN True
```

**Edge Cases:**
- A damaged file → `False`, the index in use unchanged.

### `Index.is_stale`

**Algorithm:**
```
1. stale = the identity computed now (fingerprint, settings, exclusions, versions)
           differs from the identity of the state in use
2. record stale and the time
3. RETURN stale
```

**Edge Cases:**
- A file that cannot be read during the check → left out of the comparison, no record.

### `Index.refresh`

**Algorithm:**
```
1. WITH the rebuild lock:
2. IF NOT the check (recorded; INFO "index check", stale false):
   - IF persistent mode and the state is not saved: save(it)   → a failure is raised
   - RETURN False
3. WRITE INFO "index check" (stale true)
4. TRY candidate = build()
   - a failure → WRITE ERROR "index rebuild failed; the index in use stays untouched"; RAISE it
5. IF the fingerprint now differs from what the build used:
   - record the check afresh
   - WRITE WARNING "rebuild discarded: the knowledge base changed during the build"
   - RETURN False
6. publish candidate; record the check (not stale); WRITE INFO "index rebuilt"
7. IF persistent mode: save(candidate)     → a failure is raised after the publication
8. RETURN True
```

**Errors:**
- A failure of the build or of the save → ERROR record and the error raised to the caller; the background job catches it, logs it and goes on.

**Edge Cases:**
- Two callers at once → the second waits and then finds nothing to do (`False`).
- After a failed save → the next call saves and returns `False`.

### `Index.health`

**Algorithm:**
```
1. WITH the state lock: read the state in use, the recorded check, the last save error
2. RETURN {"status": "degraded" when a save error is recorded, else "ok",
           "last_save_error": the text or None,
           "chunks": the number of chunks of the state in use,
           "stale": the recorded result, "checked_at": the recorded time}
```

**Edge Cases:**
- Called while a rebuild runs → answers at once with the state before the rebuild.

### `IndexBuildError`

**Algorithm:**
```
1. keep message; str(error) = message
```

**Errors:**
- Raised for the model (`embedding model '<name>' cannot be loaded — check the name, the network access or the local path`) and for the first build (`the index cannot be built: <error>`).

### Records of the index cell

| Level | Event | Contextual values |
|-------|-------|-------------------|
| INFO | `index built`, `index rebuilt` | `files`, `chunks`, `duration_ms`, and `stale: true` when published stale at the start; `index built` is also the record of a forced rebuild, with its `stale` and its `dimensions` |
| INFO | `index loaded` | `files`, `chunks`, `duration_ms` |
| INFO | `index check` | `stale` |
| INFO | `obsolete metadata file ignored` | `path` |
| WARNING | `file skipped` | `path`, `reason` |
| WARNING | `rebuild discarded: the knowledge base changed during the build` | `files`, `chunks`, `duration_ms` |
| WARNING | `non-empty index replaced by an empty one` | — |
| ERROR | `index save failed` | `path`, with the traceback |
| ERROR | `index rebuild failed; the stale index stays in use` (the start, with a stale index in use), `index rebuild failed; the index in use stays untouched` (`refresh`, `index_directory`) | with the traceback |
| DEBUG | `search completed` | `best_score`, `results` (the number of results) |

### `SententiaApp`

**Responsibility**: the HTTP container — endpoints, a health report and a periodic job, served in REST mode or in MCP mode; no knowledge of the domain.

**Algorithm (`add_rest_resource`):** the code of today — every HTTP method that the class of the resource or a parent below `RESTResource` defines is registered on the FastAPI application at `url_rule`.

**Algorithm (`add_mcp_tool`):** the tool is kept.

**Algorithm (`build_mcp_server`):**
```
1. server = MCPServer("Sententia", log_level=None, title, instructions, website_url,
                      icons = [Icon(src = url) …], version)
   — without server_info: the name only;
     an empty title, instruction, URL or list of icons is passed as None;
     an empty version is passed as "0.0.0"
2. FOR every tool:
   server.tool(title = tool.title,
               annotations = ToolAnnotations(read_only_hint, idempotent_hint, open_world_hint
                                             from tool.annotations))(
       handler(tool))
3. server.custom_route("/health", methods=["GET"])(self.health)
4. RETURN the server
```

`handler(tool)` — the function the SDK registers:
```
1. name = tool.name, docstring = tool.description,
   signature = the one of tool.execute with the type annotations resolved and without self
2. WHEN CALLED with keyword arguments:
   TRY RETURN tool.execute(**arguments)
   - an exception: text = tool.expected_failure(error)
     - text is not None → RAISE ToolError(text) from error     → the model reads the text
     - otherwise         → RAISE the exception again           → the model reads a generic text
```

**Algorithm (`run`):**
```
1. IF tools and resources are registered: RAISE RuntimeError
2. IF logging_config is given: apply it to the process
3. register the health route on the FastAPI application when it is not there yet
4. IF a job is given with an interval greater than zero: job = PeriodicJob(job, interval); job.start()
5. WRITE INFO "server started" (mode, host, port)
6. TRY:
   - tools registered  → build_mcp_server().run(transport="streamable-http", host, port,
                          streamable_http_path, json_response, stateless_http)
   - otherwise         → uvicorn.run(app, host, port, log_config=None, access_log=False)
   FINALLY: WRITE INFO "server stopped" (mode); IF a job was started: job.stop()
```

**Algorithm (`health`):**
```
1. TRY report = health_source()  (or {"status": "ok"} without a source)
   - a failure → WRITE ERROR "health source failed"; report = {"status": "error"}
2. RETURN JSONResponse(report)   → status 200 whatever the report says
```

**Errors:**
- `RuntimeError` for the two kinds of endpoints together → the entry point reports it and exits with code 1.
- The failure of a server that cannot start (a port in use) → uvicorn logs the error and ends the process with `sys.exit(1)` (read in `uvicorn/server.py`); the entry point passes the `SystemExit` on.
- A failure of the health source → 200 with `{"status": "error"}`.

**Edge Cases:**
- Neither tools nor resources → the REST server with the health route alone.
- `run()` called twice on one container → one health route; a new job for every run, stopped at the end.
- `job_interval` of `0` or no job → no background thread.
- A tool whose `execute` has annotations that cannot be resolved in its module → `inspect.signature(…, eval_str=True)` raises a `NameError` when the handler is built (and the SDK itself refuses a signature it cannot evaluate with `InvalidSignature`) — the tools of the service import their result models as regular names.

### `McpServerInfo`

**Responsibility**: what an MCP client learns about the server beside its name.

**Algorithm:**
```
1. keep title, instructions, website_url, version ("" when unknown), icons (None when none)
```

**Edge Cases:**
- `version=""` → the client receives `0.0.0`.
- `icons=[]` → no icons are sent.

### `PeriodicJob`

**Responsibility**: a routine that runs in the background while the server runs.

**Algorithm:**
```
1. IF interval <= 0: RAISE ValueError
2. start(): IF the thread exists: RETURN; create a daemon thread and start it
3. the thread: LOOP
   - IF the stop signal is set within <interval> seconds: END
   - TRY job()  - an exception → WRITE ERROR "periodic job failed" (traceback); the loop goes on
4. stop(): set the stop signal
```

**Edge Cases:**
- `start()` twice → one thread.
- `stop()` during a run → the run ends undisturbed, no further run.
- The result of the job is ignored.

### `SearchResource`

**Responsibility**: the REST adapter of the search — `POST /search`.

**Algorithm (`post`):**
```
1. started_at = monotonic()
2. raw = index.search(request.query, request.top)
3. results = one SearchResultItem per chunk
4. log_request("search", {"top": request.top}, started_at, results = len(results),
               query = request.query, best_score = the first score or None, response = the response)
5. RETURN SearchResponse(results)
```

**Edge Cases:**
- No chunk → an empty list; the status is 200.
- A `top` outside 1 to 100 → 422 by the validation of the request, before the handler runs.

### `SearchTool`

**Responsibility**: the MCP tool of the search.

**Algorithm (`execute`):** the one of `SearchResource.post`, with `top` of the call in the record and the list of the result models as the response; the model is returned as a list.

### `FilesResource`

**Responsibility**: the REST adapter of the files — `GET /files/<path>`.

**Algorithm (`get`):**
```
1. started_at = monotonic()
2. TRY content = storage.read_file(path)
   - PermissionError → log_request("files", {"path": path}, started_at, error="access_denied")
                        RAISE HTTPException(403, detail = the text of the error)
   - FileNotFoundError or UnicodeDecodeError → log_request(…, error="not_found")
                        RAISE HTTPException(404, detail = the text of the error)
3. response = FileResponse(text, source)
4. log_request("files", {"path": path}, started_at, results=1, response = the response)
5. RETURN the response
```

**Edge Cases:**
- A directory named `*.md`, a path outside the root, a file of an excluded directory → 404.

### `FilesTool`

**Responsibility**: the MCP tool of the files.

**Algorithm (`execute`):** the one of `FilesResource.get` with two differences: the path of the call is noted first in a thread-local slot, and each failure is logged with its name and raised again as it is.

**Algorithm (`expected_failure`):**
```
1. FileNotFoundError or UnicodeDecodeError → "File not found: <the path of the call>"
2. PermissionError                    → "Access denied: <the path of the call>"
3. anything else                      → None
```

**Edge Cases:**
- Two threads calling one tool → each reads its own path from the thread-local slot.

### `AskResource`

**Responsibility**: the REST adapter of the question answering — `POST /ask`.

**Algorithm (`post`):**
```
1. started_at = monotonic()
2. TRY answer = rag.ask(request.query, request.top)
   - LLMProviderError → log_request("ask", {"top": request.top}, started_at, error="llm_unavailable")
                        RAISE HTTPException(502, detail = the text of the error)
3. response = AskResponse(answer["answer"], answer["sources"])
4. log_request("ask", {"top": request.top}, started_at, results = len(response.sources),
               query = request.query, response = the response)
5. RETURN the response
```

**Edge Cases:**
- No data → a regular answer with the no-data text and no source.
- `top` is `None` → the record carries `top: null`.

### `AskTool`

**Responsibility**: the MCP tool of the question answering.

**Algorithm (`execute`):** the one of `AskResource.post` with `top` of the call in the record and the result model returned.

**Algorithm (`expected_failure`):**
```
1. LLMProviderError → "LLM unavailable"
2. anything else    → None
```

### `SearchRequest`

**Responsibility**: the request of `POST /search` — a pydantic model with `kw_only=True`, the code of today.

**Algorithm:**
```
1. keep `query` (default `""`) and `top` (default 10, from 1 to 100)
2. be built by the adapter from what the domain returns
```

**Edge Cases:**
- `SearchRequest(top=0)` and `SearchRequest(top=101)` are refused by the model; 1 and 100 are accepted.

### `SearchResultItem`

**Responsibility**: one result of a search — a pydantic model with `kw_only=True`, the code of today.

**Algorithm:**
```
1. keep `text`, `source` and `score` — all with empty defaults
2. be built by the adapter from what the domain returns
```

**Edge Cases:**
- The model is built by `SearchResource.post` from a chunk of the index.

### `SearchResponse`

**Responsibility**: the response of `POST /search` — a pydantic model with `kw_only=True`, the code of today.

**Algorithm:**
```
1. keep `results` — a list of `SearchResultItem`, empty by default
2. be built by the adapter from what the domain returns
```

**Edge Cases:**
- A search without results gives an empty list, never `None`.

### `FileResponse`

**Responsibility**: the response of `GET /files/<path>` — a pydantic model with `kw_only=True`, the code of today.

**Algorithm:**
```
1. keep `text` and `source` — both empty by default
2. be built by the adapter from what the domain returns
```

**Edge Cases:**
- The model is built by `FilesResource.get` from the content of the storage.

### `AskRequest`

**Responsibility**: the request of `POST /ask` — a pydantic model with `kw_only=True`, the code of today.

**Algorithm:**
```
1. keep `query` (default `""`) and `top` (default `None` — the number of the pipeline)
2. be built by the adapter from what the domain returns
```

**Edge Cases:**
- `top=None` is a valid request: the pipeline uses its default number.

### `AskResponse`

**Responsibility**: the response of `POST /ask` — a pydantic model with `kw_only=True`, the code of today.

**Algorithm:**
```
1. keep `answer` (default `""`) and `sources` (an empty list by default)
2. be built by the adapter from what the domain returns
```

**Edge Cases:**
- A question without data gives the no-data text and an empty list.

### `SearchToolResult`

**Responsibility**: one result of the MCP search tool — a pydantic model with `kw_only=True`, the code of today.

**Algorithm:**
```
1. keep `text`, `source` and `score` — all with empty defaults
2. be built by the adapter from what the domain returns
```

**Edge Cases:**
- The SDK turns every model into a text block of compact JSON.

### `FilesToolResult`

**Responsibility**: the result of the MCP files tool — a pydantic model with `kw_only=True`, the code of today.

**Algorithm:**
```
1. keep `text` and `source` — both empty by default
2. be built by the adapter from what the domain returns
```

**Edge Cases:**
- The model is built by `FilesTool.execute` from the content of the storage.

### `AskToolResult`

**Responsibility**: the result of the MCP ask tool — a pydantic model with `kw_only=True`, the code of today.

**Algorithm:**
```
1. keep `answer` (default `""`) and `sources` (an empty list by default)
2. be built by the adapter from what the domain returns
```

**Edge Cases:**
- A question without data gives the no-data text and an empty list.

### `main`

**Responsibility**: assemble the standalone service from its cells and run it.

**Algorithm:**
```
1. TRY serve(argv):
   a. result = parse_cli_args(argv)
   b. config = SententiaConfig(env_file = result.env_file,
                               cli_overrides = the values of the result that are set)
   c. import the cells of the domain
   d. apply_logging_config(build_logging_config(config.log_level, config.log_format))
   e. IF config.unknown_variables:
      WRITE WARNING "unknown settings variables" (variables)
   f. version = the version of the package, or "0.0.0" with
      WARNING "version of the package is unknown; the server reports 0.0.0"
   g. WRITE INFO "service starting" (mode, host, port, the main settings without the token)
   h. storage = Storage(data_dir, exclude_dir_suffixes)
   i. TRY index = Index(storage, index_path, IndexSettings(…))
      - IndexBuildError → fail(error)
   j. provider = OpenaiProvider or AnthropicProvider for the protocol, with timeout,
      attempts and the token limit of the configuration
   k. rag = RagPipeline(index, provider, rag_prompt, rag_no_answer, ask_top)
   l. app = SententiaApp(transport settings, McpServerInfo(mcp_title, mcp_instructions,
                           mcp_website_url, version, mcp_icons), index.refresh,
                           refresh_interval, index.health)
   m. register three tools (MCP mode) or three resources (REST mode)
   n. TRY app.run(host, port)  FINALLY provider.close()
   - SententiaConfigError → fail(error)
   - another exception    → fail(error)
   - SystemExit with code 0 or 2 → pass it on (the help and the mistakes of the parser)
   - SystemExit with another code → WRITE "sententia: the server failed to start" to
     stderr; RAISE SystemExit(1)
```

`fail(error)`: the message of the error (or `sententia: <Class>: <error>`) goes to stderr; an unknown failure is also logged at ERROR as `service failed to start` with the traceback; then `SystemExit(1)`.

**Errors:**
- `SententiaConfigError` → the lines of the message on stderr, code 1.
- `IndexBuildError` → the message on stderr, code 1.
- A mistake of the parser → the line of the parser on stderr, code 2.
- Any other failure → one line on stderr, code 1; never a traceback.
- A server that cannot bind its port → uvicorn's `SystemExit(3)` becomes exit code 1; uvicorn's own error line is in the log.

**Edge Cases:**
- `main(None)` → reads `sys.argv`.
- `--help` → the parser prints the help and ends with code 0.
- A `SystemExit` that does not come from the parser is never passed on with its own code.
- The provider is closed when the server stops and when it fails to start.

### Records of the container, the adapters and the entry point

| Level | Logger | Event | Contextual values |
|-------|--------|-------|-------------------|
| INFO | `sententia.app.app` | `server started` | `mode`, `host`, `port` |
| INFO | `sententia.app.app` | `server stopped` | `mode` |
| ERROR | `sententia.app.app` | `health source failed` | traceback |
| ERROR | `sententia.app.periodic` | `periodic job failed` | traceback |
| INFO | `sententia.observability.records` | `request completed` | `operation`, the parameters, `results`, `duration_ms` |
| INFO | `sententia.observability.records` | `request failed` | the same and `error` (`not_found`, `access_denied`, `llm_unavailable`) |
| DEBUG | `sententia.observability.records` | `request details` | `operation`, `query`, `best_score`, `response` |
| WARNING | `sententia.llm.provider.provider` | `llm request will be repeated` | `provider`, `attempt`, `reason`, `pause` |
| DEBUG | `sententia.llm.openai.provider`, `sententia.llm.anthropic.provider` | `llm request`, `llm response` | `provider`, `url`, `body`, `timeout`; `provider`, `status`, `body` |
| WARNING | `sententia.__main__` | `unknown settings variables` | `variables` |
| WARNING | `sententia.__main__` | `version of the package is unknown; the server reports 0.0.0` | — |
| INFO | `sententia.__main__` | `service starting` | `mode`, `host`, `port`, the main settings |
| ERROR | `sententia.__main__` | `service failed to start` | traceback |

---

## Cross-cutting Concerns

- **Error handling**: one direction everywhere — fail fast at the start, degrade while running.
  - At the start, three errors carry a message for the operator and stop the service with exit code 1: `SententiaConfigError` (every failure of the settings in one message), `IndexBuildError` (the model, the first build), and any other exception (one line `sententia: <Class>: <error>`); a server that cannot bind its port also ends with code 1. A mistake of the parser keeps code 2.
  - While running, nothing is translated into a crash of a request that can still be served: a file that cannot be read is skipped, a failed rebuild keeps the index in use, a failed save is shown by `health()`, a failed periodic run is logged and the next run follows.
  - The adapters translate failures at the boundary: REST — 404, 403, 502 through `HTTPException` with the text of the error; MCP — an expected failure becomes a `ToolError` with its text, an unexpected one stays private.
  - The domain raises typed errors and never catches what it cannot handle: `RagPipeline` lets `LLMProviderError` through, `Index.refresh` raises the error of a build or a save.

  | Failure | Raised by | REST | MCP | Record |
  |---------|-----------|------|-----|--------|
  | File missing, outside the base, in an excluded directory, not decodable | `Storage.read_file` | 404 — `File not found: <path>`; for a file that is not decodable, the text of the decoding error | tool error `File not found: <path>` | INFO `request failed`, `error="not_found"` |
  | File cannot be read | `Storage.read_file` | 403 `Access denied: <path>` | tool error `Access denied: <path>` | INFO `request failed`, `error="access_denied"` |
  | LLM unavailable after the attempts, no place, timeout, another status | `Provider.generate` | 502 with the text (`LLM unavailable` after the attempts) | tool error `LLM unavailable` | INFO `request failed`, `error="llm_unavailable"`; WARNING per repeated attempt |
  | Unexpected exception in an endpoint | any | 500; uvicorn logs it | generic tool error `Error executing tool <name>`; the SDK logs it | ERROR with the traceback by the server |
  | Build or save fails in a refresh | `Index.refresh` | — | — | ERROR; the periodic job logs it and goes on |
  | Invalid arguments of an MCP tool | the SDK | — | tool error with the text of the validation | INFO by the SDK (hidden: `mcp` at WARNING) |

- **Logging**: standard `logging` only; one logger per module (`logging.getLogger(__name__)`), so the loggers of the service are `sententia.*`; contextual values through `extra`; lowercase messages with a stable event name.
  - Two formatters of the project, a JSON one by default and a text one; one handler to the error stream; the level acts on `sententia` only, third parties stay at WARNING; the format acts on the whole process.
  - The standalone service applies its configuration before the first component is created and after the cells of the domain are imported; a host passes its own configuration to `run()` or none.
  - What is logged — by level: INFO `service starting`, `server started`, `server stopped`, `index built`, `index loaded`, `index rebuilt`, `index check`, `obsolete metadata file ignored`, `request completed`, `request failed`; WARNING `file skipped`, `rebuild discarded …`, `non-empty index replaced by an empty one`, `llm request will be repeated`, `unknown settings variables`, `version of the package is unknown …`; ERROR `index save failed`, `index rebuild failed …`, `periodic job failed`, `health source failed`, `service failed to start`, and the unhandled request errors written by uvicorn and by the SDK; DEBUG `request details`, `search completed`, `llm request`, `llm response`.
  - The LLM token is never logged: no record carries `llm_token`, the headers of a request are never logged, and the warnings of the provider carry a status or a failure class.
  - The request record is written by the adapters only — a host that works with `Index` or `RagPipeline` directly gets no record per call.

- **Validation**:
  - Configuration — every setting at the creation of `SententiaConfig`, whatever the mode, in code as well as from the environment; all failures at once.
  - Env file — every line parsed, a file given explicitly must exist; the file is read as written.
  - `IndexSettings` — the chunk size and the overlap at creation.
  - `RagPipeline` — the template and the default number at creation; `SententiaConfig` applies the same rule to `rag_prompt`.
  - `Provider` — timeout, attempts and token limit at creation.
  - REST — the request models (pydantic): `top` of `/search` from 1 to 100; an invalid body is a 422 of FastAPI before the handler runs. The `top` of `/ask` and of the two MCP tools carries no range — by design, as the code of today: a number below one reaches `Index.search`, which returns no results, so ask answers with the no-data text without calling the LLM and the search tool returns `[]`.
  - MCP — the SDK validates the arguments against the schema derived from the annotations; invalid arguments are a tool error of the SDK.
  - Path — `Storage` never lets a path escape the root; a file that is not in the knowledge base is not found.

- **Caching**: none. The index in memory is the state of the service, replaced as a whole; the persisted file is read once at the start and written after every rebuild.

- **Concurrency**:
  - Every synchronous handler (REST and MCP alike) runs on a worker thread of the anyio pool of 40 threads per event loop; one instance of every component is shared by all of them.
  - `Index`: the state in use is an immutable object replaced by one assignment — a search takes the state once and works with it; rebuilds, saves and loads are serialized by one lock; the check of staleness takes no rebuild lock and uses no model; the embedding model serves one `encode` at a time under its own lock, released between the batches of a build, so a search waits at most one batch.
  - `Provider`: eight places for the whole process (`BoundedSemaphore`, taken without waiting); a request never holds its place longer than its budget.
  - `Storage`: immutable after creation, no state — safe for every thread.
  - `FilesTool`: the path of the current call is kept per thread.
  - `PeriodicJob`: one daemon thread; its runs never overlap; `stop()` does not wait for a run in course.
  - `SententiaApp.health`: an `async def` handler — no worker thread, no lock of the domain; the report never waits.
  - `apply_logging_config`: process-wide by design; called before the server starts.

---

## Usages Analysis

### Project-level practices

### `conventions` — `.goga/usages/conventions.md`
- **What it provides**: the mandatory rules of the project — relative imports inside the package, pydantic for every data model with `kw_only=True` and empty defaults, standard `logging` with contextual metadata, blank lines between logical blocks, Google-style docstrings, the structure and naming of tests, mocks only at external boundaries, Python 3.11 and above.
- **Where used**: every cell (`Use conventions for code writing rules and testing`); the test suite of this design follows its test rules.
- **Why chosen**: the base practice of the project, connected by the configuration of `.goga/config.yml`.
- **How exactly**: `from ..storage import Storage` (relative); `model_config = ConfigDict(kw_only=True)` on every model; `Field(default_factory=list)` for lists; `logger.info("event name", extra={…})`; test files `tests/<package>/test_<module>.py`, names `test_<what>_<scenario>`, classes `Test<Component>`, `tmp_path` for files, `mock.patch` at the import point, `pytest.raises` for expected errors, `@pytest.mark.parametrize` for boundaries.

### `logging` — `.goga/usages/cooks/logging.md`
- **What it provides**: loggers under the names of the modules, context through `extra`, the two formatters on `logging.Formatter`, a configuration as a dictionary for `dictConfig`, and which third-party loggers matter.
- **Where used**: `sententia/observability` (the formatters and the configuration), `sententia/llm/provider` (the warning of a repeated attempt), the two providers (DEBUG records), `sententia/index` (its events), `sententia/app` (start, stop, job failure), the entry point (start records).
- **Why chosen**: standard library only — D28; uvicorn and the SDK emit standard records, and a formatter gives all of them one shape.
- **How exactly**: `logging.getLogger(__name__)`; `logger.exception(...)` where a traceback belongs; `JsonFormatter` and `TextFormatter` subclass `logging.Formatter` and override `format`; the standard attributes of a record are told apart by `logging.makeLogRecord({}).__dict__`; `logging.config.dictConfig`; `uvicorn` and `mcp` are named at WARNING in the configuration, `uvicorn` is started with `log_config=None` and the SDK with `log_level=None`.

### `pydantic` — `.goga/usages/cooks/pydantic.md`
- **What it provides**: models with `kw_only` and defaults, validators, `BaseSettings` of pydantic-settings with `env_prefix`, `env_file` and `extra="ignore"`, `NoDecode` for comma-separated lists, how every error is collected and formatted.
- **Where used**: `sententia/config` (the settings model, `settings_customise_sources`, `NoDecode`, the wrap validator), `sententia/endpoints` (`ToolHints`), `sententia/index` (`IndexSettings`), `sententia/app` (`McpServerInfo`).
- **Why chosen**: the validation library of the project; pydantic-settings reads the environment with a prefix.
- **How exactly**: `SettingsConfigDict(env_prefix="SENTENTIA_", extra="ignore")`; the sources hook `settings_customise_sources` returns the init source, the environment source and a function that gives the values of the env file; `model_validator(mode="wrap")` sees the raw merged values of every field, which is what makes «all failures at once» possible including the rules that relate two settings; `pydantic.TypeAdapter` of `bool`, `int` and `float` for the coercions; `NoDecode` on the two list fields; `env_ignore_empty` is **not** used — the rule «an empty value counts as not set» is applied in the validator, field by field, because the two prefixes accept an empty value (the fix approved at this stage). The practice's own example builds one line per setting from `ValidationError.errors()`; this design keeps the rule and makes the model itself raise `SententiaConfigError`, because the relation rules cannot run after a failed field validation.

### `dotenv` — `.goga/usages/cooks/dotenv.md`
- **What it provides**: the syntax of the env file, the interpolation of python-dotenv, and the parser that yields a binding with its line number and an error flag.
- **Where used**: `sententia/config` (`read_env_file`).
- **Why chosen**: the settings library reports neither a broken line nor an unknown name, and interpolates `${NAME}` — D17.
- **How exactly**: `from dotenv.parser import parse_stream`; a binding has `key`, `value`, `original.line`, `error`; the file is read once with the parser — no second read, so nothing is substituted and no warning of the library is printed.

### `mcp` — `.goga/usages/cooks/mcp.md`
- **What it provides**: `MCPServer` of SDK 2.x, registration of a tool with its title and annotations, `ToolError`, custom routes, `run()` with the transport settings, the in-process `Client` for tests.
- **Where used**: `sententia/endpoints` (what the SDK does with the metadata and the failures of a tool), `sententia/app` (the server), the tests of the container.
- **Why chosen**: MCP SDK 2.x is imposed (D22); the practice was rewritten for it.
- **How exactly**: `from mcp.server.mcpserver import MCPServer`; `from mcp.types import Icon, ToolAnnotations`; `from mcp.server.mcpserver.exceptions import ToolError`; `MCPServer("Sententia", …, log_level=None)`; `server.tool(title=…, annotations=…)(handler)`; `server.custom_route("/health", methods=["GET"])(handler)`; `server.run(transport="streamable-http", host=…, port=…, streamable_http_path=…, json_response=…, stateless_http=…)`; in tests `async with Client(server) as client: await client.list_tools(); await client.call_tool(name, args)` and `Client(server, mode="legacy")` for `initialize`; `server.streamable_http_app(streamable_http_path=…)` with Starlette's `TestClient` for the health route next to `/mcp`.

### `httpx` — `.goga/usages/cooks/httpx.md`
- **What it provides**: one `Client` per provider, the timeout per request, the classes that tell a timeout from a connection failure, the `Retry-After` header.
- **Where used**: `sententia/llm/provider`, `sententia/llm/anthropic`, `sententia/llm/openai`.
- **Why chosen**: the providers stay on httpx (D23); `mcp` brings `httpx2`, and the two coexist.
- **How exactly**: `httpx.Client(base_url=url)`; `self.client.post("/v1/…", json=body, headers=headers, timeout=timeout)`; `except httpx.TimeoutException` first, then `except (httpx.NetworkError, httpx.RemoteProtocolError)`, then `except httpx.HTTPError`; `response.is_server_error`, `response.is_success`; `response.headers.get("Retry-After")`; in tests `httpx.MockTransport` with a handler that returns the prepared answers and records the requests.

### `fastapi` — `.goga/usages/cooks/fastapi.md`
- **What it provides**: the application, direct registration of routes, `HTTPException`, the types of Starlette, synchronous and asynchronous handlers, uvicorn without its own logging configuration.
- **Where used**: `sententia/app`, `sententia/api/files`, `sententia/api/ask`.
- **Why chosen**: the REST framework of the project.
- **How exactly**: `FastAPI(title="Sententia API")`; `app.add_api_route(path, handler, methods=[…])`; `raise HTTPException(status_code=404, detail=str(error)) from error`; `async def health(self, request: Request) -> JSONResponse`; `uvicorn.run(app, host=host, port=port, log_config=None, access_log=False)`; `starlette.testclient.TestClient` in tests.

### `faiss` — `.goga/usages/cooks/faiss.md`
- **What it provides**: `IndexFlatIP`, L2 normalization, `add` and `search`, the serialization into a byte array for the single file.
- **Where used**: `sententia/index`.
- **Why chosen**: the vector store of the project.
- **How exactly**: `faiss.IndexFlatIP(dim)`; `index.add(vectors)`; `index.search(vector, top_k)`; `faiss.serialize_index(index).tobytes()` and `faiss.deserialize_index(np.frombuffer(data, dtype=np.uint8))`.

### `sentence_transformers` — `.goga/usages/cooks/sentence_transformers.md`
- **What it provides**: the model by name or local path, the prefixes of E5, `encode` and its 2-D result, the note that concurrent `encode` calls are not guaranteed to be safe.
- **Where used**: `sententia/index`.
- **Why chosen**: the embedding library of the project; the model and the prefixes become settings.
- **How exactly**: `SentenceTransformer(settings.embedder_model)`; `model.encode(batch, show_progress_bar=False)`; the prefixes are put by the index before every text; concurrent calls are serialized by the lock of the model.

### `text_splitting` — `.goga/usages/cooks/text_splitting.md`
- **What it provides**: a character splitter with an overlap that cuts at a line break near the size.
- **Where used**: `sententia/index` (`split_text`).
- **Why chosen**: the algorithm of today; the contract says it does not change.
- **How exactly**: the function of today with `size` and `overlap` from the settings.

### `hexagonal` — `.goga/usages/cooks/hexagonal.md`
- **What it provides**: the role of an adapter at the boundary — routing, conversion, the request record and the translation of failures.
- **Where used**: the six adapters.
- **Why chosen**: the principle of the project; the practice now names the two duties at the boundary.
- **How exactly**: an adapter converts the request, calls the index, the pipeline or the storage, writes the record through `log_request`, and translates a failure into the form of its protocol.

### `openai_api` — `.goga/usages/cooks/openai_api.md`
- **What it provides**: `POST {url}/v1/chat/completions`, the body, the `Authorization` header, the place of the answer, the statuses that are repeated.
- **Where used**: `sententia/llm/openai`.
- **Why chosen**: the API of OpenAI; Ollama speaks the same API.
- **How exactly**: the body `{"model", "messages", "max_tokens"?}` (no `max_completion_tokens`), the header only with a token, the answer at `choices[0].message.content`; the status is inspected, `raise_for_status()` is not used.

### `ollama_api` — `.goga/usages/cooks/ollama_api.md`
- **What it provides**: the same chat completions API on a local server, without authentication.
- **Where used**: `sententia/llm/openai`.
- **Why chosen**: one provider serves both; the difference is the absent token.
- **How exactly**: no `Authorization` header; an unreachable server raises `ConnectError`, which the provider reports as a repeatable failure.

### `anthropic_api` — `.goga/usages/cooks/anthropic_api.md`
- **What it provides**: `POST {url}/v1/messages`, the headers `x-api-key` and `anthropic-version`, `max_tokens` required, the place of the answer.
- **Where used**: `sententia/llm/anthropic`.
- **Why chosen**: the API of Anthropic.
- **How exactly**: `max_tokens` is the limit of the provider or 4096; the answer at `content[0].text`.

### `rag_prompt` — inline practice of `sententia/rag`
- **What it provides**: the rules of the template — the three placeholders replaced wherever they occur, other braces plain text — and the four parts of the default template.
- **Where used**: `sententia/rag` (`check_prompt_template`, `render_prompt`, `DEFAULT_PROMPT_TEMPLATE`); the configuration keeps a copy of the two defaults.
- **Why chosen**: the rule is specific to the cell and short.
- **How exactly**: one regular expression for a placeholder and one pass of substitution; the default template under «The default template» above.

### Imported Usages

- `logging_setup` from `sententia/observability` — how the logs get one shape; the entry point builds and applies the configuration; the container applies the configuration of a host.
  - Path: `sententia/observability/.usages/logging_setup.md`
- `request_records` from `sententia/observability` — how an adapter writes the record of a request and the names of the expected failures.
  - Path: `sententia/observability/.usages/request_records.md`
- `implementing` from `sententia/llm/provider` — what a provider contributes: one `request`, the mapping of the failures, no repetition inside `request`.
  - Path: `sententia/llm/provider/.usages/implementing.md`
- `reading` from `sententia/storage` — the knowledge base, listing, reading as text and as bytes; the cell never skips a file on its own.
  - Path: `sententia/storage/.usages/reading.md`
- `searching` from `sententia/index` — the search, the prefix, results not filtered by score, safe during a rebuild.
  - Path: `sententia/index/.usages/searching.md`
- `asking` from `sententia/rag` — the pipeline, the template, the result without data, the failure that is not caught.
  - Path: `sententia/rag/.usages/asking.md`
- `llm_generating` from `sententia/llm` — one operation for the caller, what the provider does for it, `LLM unavailable`.
  - Path: `sententia/llm/.usages/llm_generating.md`
- `tool` from `sententia/endpoints` — the metadata of a tool and its expected failures; the tool uses no type of the SDK.
  - Path: `sententia/endpoints/.usages/tool.md`
- `resource` from `sententia/endpoints` — registration of a resource on the application.
  - Path: `sententia/endpoints/.usages/resource.md`
- `configuration` from `sententia/config` — how the entry point creates the configuration, the settings, the invalid configuration, the env file, the unknown variables.
  - Path: `sententia/config/.usages/configuration.md`
- `cli` from `sententia/cli` — every argument optional; the values as overrides.
  - Path: `sententia/cli/.usages/cli.md`
- `indexing` from `sententia/index` — creation of an index, its failures, the settings, refresh and health.
  - Path: `sententia/index/.usages/indexing.md`
- `index_file` from `sententia/index` — the single ZIP file and the identity it carries.
  - Path: `sententia/index/.usages/index_file.md`
- `app` from `sententia/app` — the parameters of the container and the reading of the settings into them.
  - Path: `sententia/app/.usages/app.md`
- `running` from `sententia/app` — registration, the periodic job, the start of the server, the logging configuration.
  - Path: `sententia/app/.usages/running.md`
- `health` from `sententia/app` — the report handed over by the assembling code.
  - Path: `sententia/app/.usages/health.md`
- `openai_provider` from `sententia/llm` — how the provider of OpenAI and Ollama is created from the settings.
  - Path: `sententia/llm/.usages/openai_provider.md`
- `anthropic_provider` from `sententia/llm` — how the provider of Anthropic is created from the settings.
  - Path: `sententia/llm/.usages/anthropic_provider.md`
- `search_resource` from `sententia/api` — how the REST search resource is created.
  - Path: `sententia/api/.usages/search_resource.md`
- `ask_resource` from `sententia/api` — how the REST question resource is created.
  - Path: `sententia/api/.usages/ask_resource.md`
- `files_resource` from `sententia/api` — how the REST file resource is created.
  - Path: `sententia/api/.usages/files_resource.md`
- `search_tool` from `sententia/mcp` — how the MCP search tool is created.
  - Path: `sententia/mcp/.usages/search_tool.md`
- `ask_tool` from `sententia/mcp` — how the MCP question tool is created.
  - Path: `sententia/mcp/.usages/ask_tool.md`
- `files_tool` from `sententia/mcp` — how the MCP files tool is created.
  - Path: `sententia/mcp/.usages/files_tool.md`

The imported practices supply context for the implementation; they create no obligation beyond the annotations of the importing CODEMANIFEST. Every practice connected in a CODEMANIFEST is referenced by at least one annotation of that file (`goga lint`: 0 errors).

---

## `.usages/` Update

The 27 cell-level practice files were rewritten together with the contracts at the architecture stage and were read against this design. One file was updated at this stage; the others are current.

### Cell: `sententia/config`
- **`configuration`** → `sententia/config/.usages/configuration.md`
  - Status: updated at this stage
  - Updates: the two prefixes may be empty (table and the rule under the settings) — the fix approved by the user.

### Cell: `sententia/observability`
- **`logging_setup`** → `sententia/observability/.usages/logging_setup.md`
  - Status: current. The formatters, the two arguments, the host passing a configuration to `run()`.
- **`request_records`** → `sententia/observability/.usages/request_records.md`
  - Status: current. The arguments and levels, the names of the expected failures, the form of the record. The example calls with dictionaries where an adapter of the service holds models — the routine accepts both (a model is converted before the record).

### Cell: `sententia/cli`
- **`cli`** → `sententia/cli/.usages/cli.md`
  - Status: current. Every argument optional, the hand-over to the configuration, code 2 for the parser and 1 for the configuration.

### Cell: `sententia/endpoints`
- **`resource`** → `sententia/endpoints/.usages/resource.md` — Status: current.
- **`tool`** → `sententia/endpoints/.usages/tool.md` — Status: current. The table of the two ways a failure reaches a model matches the container's handler.

### Cell: `sententia/storage`
- **`reading`** → `sententia/storage/.usages/reading.md` — Status: current. The examples of exclusions, links and errors match the rule of membership.

### Cell: `sententia/llm/provider`
- **`implementing`** → `sententia/llm/provider/.usages/implementing.md` — Status: current. The five steps of the base match `generate`.

### Cell: `sententia/llm`
- **`llm_generating`**, **`openai_provider`**, **`anthropic_provider`** — Status: current.

### Cell: `sententia/index`
- **`indexing`** → `sententia/index/.usages/indexing.md` — Status: current. The three outcomes at creation, the failures at the start, refresh and health.
- **`index_file`** → `sententia/index/.usages/index_file.md` — Status: current. The three entries and the three parts of the identity.
- **`searching`** → `sententia/index/.usages/searching.md` — Status: current.

### Cell: `sententia/app`
- **`app`**, **`running`**, **`health`** — Status: current. The parameters, the periodic job, the records of the container, the report.

### Cell: `sententia/rag`
- **`asking`** → `sententia/rag/.usages/asking.md` — Status: current. The default template described by its four parts; the same text is specified under «The default template».

### Cells: `sententia/api/search`, `sententia/api/files`, `sententia/api/ask`, `sententia/mcp/search`, `sententia/mcp/files`, `sententia/mcp/ask`
- **`search_resource`**, **`files_resource`**, **`ask_resource`**, **`search_tool`**, **`files_tool`**, **`ask_tool`** — Status: current. The constructors, the records, the failures and their texts.

### Cell: `sententia` (root)
- **`getting_started`**, **`api_reference`**, **`mcp_reference`** — Status: current. The start without arguments, the exit codes, the message of a model that cannot be loaded, the report of health, the metadata and the failures of the MCP tools.

No new practice file is needed: every functional domain of the new behaviour — logging, request records, the index file, health — has its file, and the platform changes below are documented in the README and the documentation site, not in a cell.

The project-level practices were read against the installed libraries and are accurate for the versions named in the header. No `Usages` entry of a CODEMANIFEST points to the `.usages/` directory of its own cell.

## Test Stack Trace

Every test below was executed against the prototype together with all the others — except the two marked «added at the design review», which are verified by tracing only. The registry names the files, the fixtures and the helpers; the three sections that follow hold one block per test function.

### General Setup

Every test runs in isolation. The autouse fixture `isolated_environment` of `tests/conftest.py` removes every `SENTENTIA_*` variable, makes the directory of the test the working directory (so no `.env` of the project tree is read) and resets the stand-in of the embedding model. The real FAISS is used — no module is replaced except the embedding model, which stands for the boundary to the Hugging Face Hub. HTTP is never made: the providers get a scripted transport. The MCP SDK is driven by its in-process client. A test that applies a logging configuration asks for `restore_logging`.

Shared fixtures and the stand-in — `tests/conftest.py`:

```python
"""Shared fixtures and the stand-in for the embedding model. PROTOTYPE for the design."""

from __future__ import annotations

import logging
import os
import sys
import threading
import types
import zlib
from pathlib import Path
from typing import Any, ClassVar

import numpy as np
import pytest

DIMENSIONS = 8


def _vector(text: str) -> Any:
    """A bag of words: every word adds one to the bucket decided by its name."""
    vector = np.zeros(DIMENSIONS, dtype="float32")
    for word in text.split():
        vector[zlib.crc32(word.encode("utf-8")) % DIMENSIONS] += 1.0
    return vector


class FakeSentenceTransformer:
    """Stands in for the embedding model at the boundary to the Hugging Face Hub.

    The vector of a text is the sum of one vector per word, so that two texts with more
    words in common are closer to each other. A model whose name starts with "missing/"
    cannot be loaded; with `failing` set, every `encode` raises. The class records every
    instance, the texts of every call and the largest number of calls that ran at the same
    time.
    """

    instances: ClassVar[list[FakeSentenceTransformer]] = []
    batches: ClassVar[list[list[str]]] = []
    max_concurrent: int = 0
    active: int = 0
    failing: bool = False
    lock = threading.Lock()

    def __init__(self, model_name_or_path: str) -> None:
        if model_name_or_path.startswith("missing/"):
            raise OSError(f"no model named {model_name_or_path}")
        self.model_name_or_path = model_name_or_path
        FakeSentenceTransformer.instances.append(self)

    def encode(self, sentences: Any, **kwargs: Any) -> Any:
        texts = [sentences] if isinstance(sentences, str) else list(sentences)
        with FakeSentenceTransformer.lock:
            FakeSentenceTransformer.active += 1
            FakeSentenceTransformer.max_concurrent = max(
                FakeSentenceTransformer.max_concurrent, FakeSentenceTransformer.active
            )
            FakeSentenceTransformer.batches.append(texts)
            if FakeSentenceTransformer.failing:
                raise RuntimeError("encode failed")
        try:
            return np.array([_vector(text) for text in texts], dtype="float32")
        finally:
            with FakeSentenceTransformer.lock:
                FakeSentenceTransformer.active -= 1


_st_module = types.ModuleType("sentence_transformers")
_st_module.SentenceTransformer = FakeSentenceTransformer  # type: ignore[attr-defined]
sys.modules["sentence_transformers"] = _st_module


def _loggers() -> list[logging.Logger]:
    return [logging.root] + [
        item for item in logging.root.manager.loggerDict.values() if isinstance(item, logging.Logger)
    ]


def _reset(logger: logging.Logger) -> None:
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    logger.filters.clear()
    logger.setLevel(logging.NOTSET)
    logger.propagate = True
    logger.disabled = False


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    """No SENTENTIA_* variable and no .env of the project tree reach a test; the stand-in starts clean."""
    for name in list(os.environ):
        if name.upper().startswith("SENTENTIA_"):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)
    FakeSentenceTransformer.instances.clear()
    FakeSentenceTransformer.batches.clear()
    FakeSentenceTransformer.max_concurrent = 0
    FakeSentenceTransformer.active = 0
    FakeSentenceTransformer.failing = False


@pytest.fixture
def restore_logging():
    """Puts every logger back as it was — for a test that applies a logging configuration.

    A logger created during the test is reset to its initial state: without this the
    `sententia` logger created by the first such test would keep the handler and the
    `propagate = False` of the configuration, and no later test would capture its records.
    """
    existing = {
        logger.name: (list(logger.handlers), logger.level, logger.propagate, logger.disabled, list(logger.filters))
        for logger in _loggers()
    }
    yield
    for logger in _loggers():
        _reset(logger)
        if logger.name in existing:
            handlers, level, propagate, disabled, filters = existing[logger.name]
            for handler in handlers:
                logger.addHandler(handler)
            logger.setLevel(level)
            logger.propagate = propagate
            logger.disabled = disabled
            logger.filters = list(filters)


@pytest.fixture
def fake_embedder():
    """The stand-in class — its instances, calls and concurrency counters."""
    return FakeSentenceTransformer


@pytest.fixture
def write(tmp_path):
    """Writes a Markdown file under the directory of the test and returns its path."""

    def _write(relative: str, text: str = "# Title\n\nSome text.") -> Path:
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    return _write


@pytest.fixture
def knowledge_base(write):
    """Two files of a knowledge base: `auth.md` speaks of authorization, `docs/setup.md` of the installation."""
    write("auth.md", "# Auth\n\nAuthorization uses OAuth two.")
    write("docs/setup.md", "# Setup\n\nInstall the service with pip.")


@pytest.fixture
def index(knowledge_base, tmp_path):
    """An in-memory index over the two files of the knowledge base."""
    from sententia.index import Index  # noqa: PLC0415
    from sententia.storage import Storage  # noqa: PLC0415

    return Index(Storage(str(tmp_path)))


FIELDS = ("operation", "top", "path", "results", "error", "query", "best_score", "response")


@pytest.fixture
def request_log(caplog):
    """Reads the records of requests written by an adapter: level, message and the fields of the record."""
    caplog.set_level(logging.DEBUG)

    def _read() -> list[tuple[str, str, dict[str, Any]]]:
        return [
            (record.levelname, record.message, {key: value for key, value in record.__dict__.items() if key in FIELDS})
            for record in caplog.records
            if record.name == "sententia.observability.records"
        ]

    return _read


@pytest.fixture
def recording_provider():
    """The class of a provider for the tests of a caller: it records the prompts and answers with one text."""
    from sententia.llm.provider import Provider  # noqa: PLC0415

    class Recorder(Provider):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*(args or ("http://llm.example.com", "model")), **kwargs)
            self.prompts: list[str] = []
            self.answer = "the answer"
            self.failure: Exception | None = None

        def request(self, prompt: str, timeout: float) -> str:
            self.prompts.append(prompt)
            if self.failure is not None:
                raise self.failure
            return self.answer

    return Recorder


@pytest.fixture
def answering_pipeline(index, recording_provider):
    """A pipeline over the index of the knowledge base and the recording provider: (pipeline, provider)."""
    from sententia.rag import RagPipeline  # noqa: PLC0415

    provider = recording_provider()
    return RagPipeline(index, provider), provider


REQUIRED = {
    "DATA_DIR": "{data_dir}",
    "LLM_PROTOCOL": "openai",
    "LLM_URL": "https://api.example.com",
    "LLM_MODEL": "gpt-4",
}


@pytest.fixture
def service_env(tmp_path, monkeypatch):
    """The standalone service configured through the environment; returns a setter for more variables."""

    def set(**variables: str) -> None:
        for name, value in {**REQUIRED, **variables}.items():
            monkeypatch.setenv("SENTENTIA_" + name.upper(), value.format(data_dir=tmp_path))

    return set
```

The fixtures a test asks for, with what each one gives:

| Fixture | What it gives |
|---------|---------------|
| `restore_logging` | puts every logger back as it was after the test applied a logging configuration |
| `base` | a knowledge base with files in nested directories, two directories named like service folders, a file with a suffix-like name and a non-Markdown file |
| `blocking_gate` | resets the counters of the blocking provider and returns `(the class, its release event)` |
| `fake_embedder` | the stand-in class of the embedding model — its instances, the texts of every call, the `failing` switch |
| `write` | writes a Markdown file under the directory of the test |
| `knowledge_base` | writes the two files of the knowledge base: `auth.md` and `docs/setup.md` |
| `index` | an in-memory `Index` over the knowledge base |
| `request_log` | reads the request records of the adapters — a list of `(level, message, fields)` |
| `recording_provider` | the class of a provider double for a caller: it records the prompts, answers `the answer`, raises `failure` when it is set |
| `answering_pipeline` | `(pipeline, provider)` — a `RagPipeline` over the index and a recording provider |
| `service_env` | the standalone service configured through the environment; a setter of more variables |
| `scripted_http` | gives the providers of the test a scripted HTTP transport; returns the script with the recorded `requests` |
| `no_sleep` | the pauses of the provider are recorded instead of slept |
| `failing_save` | makes the move of the temporary index file into place fail with `disk full` |
| `gated` | a `Storage` whose file reads pass a gate — `(storage, gate)` |
| `settings` | the required settings of the service in the environment |
| `tick` | a job that records the time of every run and fails on chosen runs |
| `parts` | `(storage, index, pipeline)` of the knowledge base |
| `rest_app` | a container with the three REST resources and the health source of the index |
| `mcp_app` | a container with the three MCP tools, full server metadata and the health source of the index |
| `resource` | `FilesResource` over a storage that excludes `.obsidian` |
| `tool` | `FilesTool` over a storage with a file of broken encoding and a locked file |
| `unlock` | restores the permissions of the locked file after the test |
| `service` | the required settings of the service in the environment and a known version; a setter of more variables |
| `assembly` | replaces the container by a recording stand-in and spies on the cells of the domain |
| `rest_service` | runs the entry point with the call to uvicorn intercepted — `(application, run arguments)` |
| `mcp_service` | runs the entry point in MCP mode with the start of the server intercepted — `(server, run arguments)` |
| `server_start` | intercepts the start of both servers; returns what they were given |
| `caplog` | the records captured by pytest |
| `capsys` | the output streams captured by pytest |
| `monkeypatch` | the patcher of pytest — it undoes every replacement after the test |
| `tmp_path` | the directory of the test |
| `kind` | a kind of damage done to the persisted file |
| `log_format` | the form of the logs |
| `formatter` | the dotted name of the formatter class |
| `level` | a level of the logs |
| `variable` | the name of the variable |
| `value` | the value given to the variable |
| `line` | the line of the error message |
| `field` | the name of the setting |
| `default` | the default of the setting |
| `argv` | the arguments of the command line |
| `error` | a class of a failure of the transport or of the storage |
| `template` | a prompt template |
| `message` | the text of the error |
| `kwargs` | keyword arguments of the constructor |
| `name` | a name |
| `top` | a number of results |
| `status` | a status of the API |
| `body` | a body of the answer |
| `parameters` | parameters of the container |
| `expected` | what the server must receive |
| `path` | a path asked from the files tool |
| `text` | the text the model receives |
| `request` | an HTTP request |
| `application` | an application |
| `read_number` | the number of the read that blocks |

Fixtures of a package — `tests/llm/conftest.py`:

```python
from __future__ import annotations

from typing import Any

import httpx
import pytest


class Script:
    """Answers the requests of one test from a script and records every request made."""

    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture
def scripted_http(monkeypatch):
    """Gives the providers of a test an HTTP client with a scripted transport; returns the script."""
    original = httpx.Client

    def install(*answers: Any) -> Script:
        script = Script(*answers)
        transport = httpx.MockTransport(script)
        monkeypatch.setattr(
            "sententia.llm.provider.provider.httpx.Client", lambda **kwargs: original(transport=transport, **kwargs)
        )
        return script

    return install


@pytest.fixture
def no_sleep(monkeypatch) -> list[float]:
    """The pauses of the provider are recorded instead of slept."""
    pauses: list[float] = []
    monkeypatch.setattr("sententia.llm.provider.provider.sleep", pauses.append)
    return pauses
```

Fixtures of a package — `tests/index/conftest.py`:

```python
from __future__ import annotations

import threading

import pytest
from sententia.storage import Storage


class Gate:
    """Blocks a build at a chosen read of a file and counts the reads made."""

    def __init__(self) -> None:
        self.reads = 0
        self.armed_at: int | None = None
        self.reached = threading.Event()
        self.release = threading.Event()
        self.lock = threading.Lock()
        self.active = 0
        self.max_active = 0

    def arm(self, read_number: int) -> None:
        """The read number `read_number` counted from now blocks until the gate is opened."""
        with self.lock:
            self.reads = 0
        self.armed_at = read_number
        self.reached.clear()
        self.release.clear()

    def before_read(self) -> None:
        with self.lock:
            self.reads += 1
            number = self.reads
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            if self.armed_at == number:
                self.reached.set()
                assert self.release.wait(5)
        finally:
            with self.lock:
                self.active -= 1


@pytest.fixture
def gated(tmp_path):
    """A storage whose file reads pass a gate; returns the storage and the gate."""

    def _make() -> tuple[Storage, Gate]:
        gate = Gate()

        class Gated(Storage):
            def read_bytes(self, file_path: str) -> bytes:
                gate.before_read()
                return super().read_bytes(file_path)

        return Gated(str(tmp_path)), gate

    return _make
```

Fixtures of a package — `tests/app/conftest.py`:

```python
from __future__ import annotations

import asyncio

import pytest
from sententia.api import AskResource, FilesResource, SearchResource
from sententia.app import McpServerInfo, SententiaApp
from sententia.index import Index
from sententia.mcp import AskTool, FilesTool, SearchTool
from sententia.rag import RagPipeline
from sententia.storage import Storage

SERVER_INFO = McpServerInfo(
    title="Sententia",
    instructions="Use search first, then ask.",
    website_url="https://qarium.github.io/sententia/",
    version="1.2.3",
    icons=["https://example.com/icon.png"],
)


@pytest.fixture
def parts(knowledge_base, tmp_path, recording_provider):
    """The three domain objects the endpoints of a mode are built from."""
    storage = Storage(str(tmp_path))
    index = Index(storage)
    pipeline = RagPipeline(index, recording_provider())
    return storage, index, pipeline


@pytest.fixture
def rest_app(parts) -> SententiaApp:
    storage, index, pipeline = parts
    app = SententiaApp(health_source=index.health)
    app.add_rest_resource(SearchResource(index))
    app.add_rest_resource(AskResource(pipeline))
    app.add_rest_resource(FilesResource(storage))
    return app


@pytest.fixture
def mcp_app(parts) -> SententiaApp:
    storage, index, pipeline = parts
    app = SententiaApp(server_info=SERVER_INFO, health_source=index.health)
    app.add_mcp_tool(SearchTool(index))
    app.add_mcp_tool(AskTool(pipeline))
    app.add_mcp_tool(FilesTool(storage))
    return app


def run(coroutine):
    """Runs a coroutine of the in-process MCP client on a fresh event loop."""
    return asyncio.run(coroutine)
```

### Source File Registry

| Test file | Source under test | Positive | Negative | Edge |
|-----------|--------------------|----------|----------|------|
| `tests/observability/test_init.py` | `sententia/observability/__init__.py` | 1 | 0 | 0 |
| `tests/observability/test_records.py` | `sententia/observability/records.py` | 6 | 0 | 4 |
| `tests/observability/test_logging_config.py` | `sententia/observability/logging_config.py` | 5 | 2 | 2 |
| `tests/config/test_errors.py` | `sententia/config/errors.py` | 1 | 0 | 0 |
| `tests/config/test_config.py` | `sententia/config/config.py` | 10 | 12 | 6 |
| `tests/cli/test_cli.py` | `sententia/cli/cli.py` | 5 | 1 | 3 |
| `tests/endpoints/test_rest.py` | `sententia/endpoints/rest.py` | 2 | 1 | 0 |
| `tests/endpoints/test_mcp.py` | `sententia/endpoints/mcp.py` | 4 | 0 | 2 |
| `tests/storage/test_storage.py` | `sententia/storage/storage.py` | 6 | 7 | 6 |
| `tests/llm/provider/test_errors.py` | `sententia/llm/provider/errors.py` | 3 | 0 | 0 |
| `tests/llm/provider/test_retry.py` | `sententia/llm/provider/retry.py` | 2 | 0 | 2 |
| `tests/llm/provider/test_provider.py` | `sententia/llm/provider/provider.py` | 10 | 7 | 7 |
| `tests/llm/openai/test_provider.py` | `sententia/llm/openai/provider.py` | 7 | 7 | 1 |
| `tests/llm/anthropic/test_provider.py` | `sententia/llm/anthropic/provider.py` | 5 | 6 | 0 |
| `tests/index/test_errors.py` | `sententia/index/errors.py` | 1 | 0 | 0 |
| `tests/index/test_settings.py` | `sententia/index/settings.py` | 2 | 1 | 1 |
| `tests/index/test_indexer.py` | `sententia/index/indexer.py` | 24 | 12 | 16 |
| `tests/rag/test_rag.py` | `sententia/rag/rag.py` | 10 | 4 | 4 |
| `tests/app/test_models.py` | `sententia/app/models.py` | 2 | 0 | 0 |
| `tests/app/test_periodic.py` | `sententia/app/periodic.py` | 1 | 2 | 2 |
| `tests/app/test_app.py` | `sententia/app/app.py` | 17 | 5 | 6 |
| `tests/api/search/test_models.py` | `sententia/api/search/models.py` | 3 | 1 | 1 |
| `tests/api/search/test_search.py` | `sententia/api/search/search.py` | 4 | 0 | 1 |
| `tests/api/files/test_models.py` | `sententia/api/files/models.py` | 1 | 0 | 0 |
| `tests/api/files/test_files.py` | `sententia/api/files/files.py` | 3 | 3 | 0 |
| `tests/mcp/search/test_models.py` | `sententia/mcp/search/models.py` | 1 | 0 | 0 |
| `tests/mcp/search/test_search.py` | `sententia/mcp/search/search.py` | 4 | 0 | 0 |
| `tests/mcp/files/test_models.py` | `sententia/mcp/files/models.py` | 1 | 0 | 0 |
| `tests/mcp/files/test_files.py` | `sententia/mcp/files/files.py` | 2 | 3 | 0 |
| `tests/api/ask/test_models.py` | `sententia/api/ask/models.py` | 2 | 0 | 0 |
| `tests/api/ask/test_ask.py` | `sententia/api/ask/ask.py` | 5 | 1 | 0 |
| `tests/mcp/ask/test_models.py` | `sententia/mcp/ask/models.py` | 1 | 0 | 0 |
| `tests/mcp/ask/test_ask.py` | `sententia/mcp/ask/ask.py` | 4 | 2 | 0 |
| `tests/test_main.py` | `sententia/__main__.py` | 14 | 6 | 3 |
| `tests/test_integration.py` | `sententia (root), sententia/config, sententia/index, sententia/rag — REST mode end to end` | 5 | 2 | 0 |
| `tests/test_mcp_integration.py` | `sententia (root), sententia/app, the three MCP tools — MCP mode end to end` | 5 | 2 | 0 |
| `tests/test_main_integration.py` | `sententia/__main__.py with sententia/cli and sententia/config` | 3 | 1 | 0 |

37 test files, 337 test functions, 444 test cases with the parametrized ones (207 positive, 160 negative, 77 edge). The files to remove from the suite of today are listed under Additional Instructions. Two of the tests — `test_generate_raises_a_late_failure_that_is_not_repeatable_as_it_is` and `test_format_renders_a_message_with_percent_arguments` — were added at the design review and are verified by tracing only.

Imports and helpers of every test file — the tests below use these names:

`tests/observability/test_init.py`:

```python
from __future__ import annotations
import sententia.observability as facade
```

`tests/observability/test_records.py`:

```python
from __future__ import annotations
import json
import logging
import sys
from unittest import mock
from sententia.api.search.models import SearchResponse, SearchResultItem
from sententia.observability import JsonFormatter, TextFormatter, log_request, records


def make_record(level: int, message: str, **extra: object) -> logging.LogRecord:
    return logging.getLogger("sententia.demo").makeRecord(
        "sententia.demo", level, __file__, 1, message, None, None, None, extra
    )


def failing_record(level: int, message: str, **extra: object) -> logging.LogRecord:
    try:
        raise RuntimeError("inner failure")
    except RuntimeError:
        record = make_record(level, message, **extra)
        record.exc_info = sys.exc_info()
        return record
```

`tests/observability/test_logging_config.py`:

```python
from __future__ import annotations
import logging
import pytest
from sententia.observability import TextFormatter, apply_logging_config, build_logging_config
```

`tests/config/test_errors.py`:

```python
from __future__ import annotations
from sententia.config import SententiaConfigError
```

`tests/config/test_config.py`:

```python
from __future__ import annotations
import pytest
from sententia.config import SententiaConfig, SententiaConfigError


@pytest.fixture
def settings(tmp_path, monkeypatch) -> dict[str, str]:
    """The required settings of the service, valid for an existing directory."""
    values = {
        "SENTENTIA_DATA_DIR": str(tmp_path),
        "SENTENTIA_LLM_PROTOCOL": "openai",
        "SENTENTIA_LLM_URL": "https://api.example.com",
        "SENTENTIA_LLM_MODEL": "gpt-4",
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return values
```

`tests/cli/test_cli.py`:

```python
from __future__ import annotations
import inspect
from unittest import mock
import pytest
from sententia.cli import ParseCliResult, parse_cli_args
```

`tests/endpoints/test_rest.py`:

```python
from __future__ import annotations
from typing import Any
import pytest
from sententia.endpoints import RESTResource
class EchoResource(RESTResource):
    url_rule = "/echo"

    def post(self, text: str) -> dict[str, Any]:
        return {"text": text}
```

`tests/endpoints/test_mcp.py`:

```python
from __future__ import annotations
import pytest
from sententia.endpoints import MCPTool, ToolHints
class LookupTool(MCPTool):
    name = "lookup"
    description = "Look something up"

    def execute(self, key: str) -> str:
        return key
```

`tests/storage/test_storage.py`:

```python
from __future__ import annotations
from pathlib import Path
import pytest
from sententia.storage import Storage


def write(root: Path, relative: str, text: str = "# Title\n\nSome text.") -> Path:
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target


@pytest.fixture
def base(tmp_path: Path) -> Path:
    write(tmp_path, "guide.md", "# Guide")
    write(tmp_path, "docs/auth.md", "# Auth")
    write(tmp_path, "docs/sub/deep.md", "# Deep")
    write(tmp_path, "notes/.obsidian/workspace.md", "# Workspace")
    write(tmp_path, "site/.next/cache.md", "# Cache")
    write(tmp_path, "wiki.next.md", "# Wiki")
    write(tmp_path, "script.py", "print('hi')")
    return tmp_path
```

`tests/llm/provider/test_errors.py`:

```python
from __future__ import annotations
import pytest
from sententia.llm.provider import LLMProviderError
```

`tests/llm/provider/test_retry.py`:

```python
from __future__ import annotations
import email.utils
import time
import httpx
import pytest
from sententia.llm.provider import retry_after_seconds
```

`tests/llm/provider/test_provider.py`:

```python
from __future__ import annotations
import logging
import threading
from typing import Any
import httpx
import pytest
from sententia.llm import OpenaiProvider
from sententia.llm.provider import LLMProviderError, Provider
class Clock:
    """A monotonic clock for a test: sleeping moves the clock and records the pause."""

    def __init__(self, monkeypatch) -> None:
        self.pauses: list[float] = []
        self.now = 0.0
        monkeypatch.setattr("sententia.llm.provider.provider.monotonic", lambda: self.now)
        monkeypatch.setattr("sententia.llm.provider.provider.sleep", self._sleep)

    def _sleep(self, seconds: float) -> None:
        self.pauses.append(seconds)
        self.now += seconds
class Scripted(Provider):
    """A provider whose single attempt answers from a list of outcomes — no HTTP involved."""

    def __init__(self, outcomes: list[Any], **kwargs: Any) -> None:
        super().__init__("http://api.example.com", "model", **kwargs)
        self.outcomes = list(outcomes)
        self.timeouts: list[float] = []

    def request(self, prompt: str, timeout: float) -> str:
        self.timeouts.append(timeout)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome
class Blocking(Provider):
    """A provider whose single attempt waits until the test releases it."""

    entered = 0
    full = threading.Event()
    release = threading.Event()

    def request(self, prompt: str, timeout: float) -> str:
        with places_lock:
            Blocking.entered += 1
            if Blocking.entered == 8:
                Blocking.full.set()
        Blocking.release.wait(5)
        return "late"
places_lock = threading.Lock()


def ok(text: str = "the answer") -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


def transport_error(error: type[httpx.HTTPError]) -> httpx.HTTPError:
    return error("failure", request=httpx.Request("POST", "http://api.example.com/v1/x"))


def repeatable(retry_after: float | None = None) -> LLMProviderError:
    return LLMProviderError("status 503", retryable=True, retry_after=retry_after)


@pytest.fixture(autouse=True)
def own_places(monkeypatch) -> None:
    monkeypatch.setattr(Provider, "_places", threading.BoundedSemaphore(8))


@pytest.fixture
def blocking_gate(monkeypatch) -> tuple[type[Blocking], threading.Event]:
    monkeypatch.setattr(Blocking, "entered", 0)
    monkeypatch.setattr(Blocking, "full", threading.Event())
    monkeypatch.setattr(Blocking, "release", threading.Event())
    return Blocking, Blocking.release


def warnings(caplog) -> list[tuple[int, str, float]]:
    return [(record.attempt, record.reason, record.pause) for record in caplog.records if record.levelname == "WARNING"]
```

`tests/llm/openai/test_provider.py`:

```python
from __future__ import annotations
import json
import logging
import httpx
import pytest
from sententia.llm import OpenaiProvider
from sententia.llm.provider import LLMProviderError, Provider
URL = "http://api.example.com/v1/chat/completions"


def ok(text: str = "the answer") -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


def transport_error(error: type[httpx.HTTPError]) -> httpx.HTTPError:
    return error("failure", request=httpx.Request("POST", URL))


def provider(**kwargs) -> OpenaiProvider:
    return OpenaiProvider("http://api.example.com", "gpt-4", "tok", **kwargs)
```

`tests/llm/anthropic/test_provider.py`:

```python
from __future__ import annotations
import json
import logging
import httpx
import pytest
from sententia.llm import AnthropicProvider
from sententia.llm.provider import LLMProviderError, Provider
URL = "http://api.example.com/v1/messages"


def ok(text: str = "the answer") -> httpx.Response:
    return httpx.Response(200, json={"content": [{"type": "text", "text": text}]})


def transport_error(error: type[httpx.HTTPError]) -> httpx.HTTPError:
    return error("failure", request=httpx.Request("POST", URL))


def provider(**kwargs) -> AnthropicProvider:
    return AnthropicProvider("http://api.example.com", "claude-3", "key", **kwargs)
```

`tests/index/test_errors.py`:

```python
from __future__ import annotations
from sententia.index import IndexBuildError
```

`tests/index/test_settings.py`:

```python
from __future__ import annotations
import pytest
from pydantic import ValidationError
from sententia.index import IndexSettings
```

`tests/index/test_indexer.py`:

```python
from __future__ import annotations
import hashlib
import json
import logging
import threading
import time
import zipfile
from pathlib import Path
import pytest
from sententia.index import Index, IndexBuildError, IndexSettings
from sententia.storage import Storage
AUTH = "# Auth\n\nAuthorization uses OAuth two."
AUTH_TEXT = "Auth\n\nAuthorization uses OAuth two."
CHANGED = "# Auth\n\nTotally different words now."
CHANGED_TEXT = "Auth\n\nTotally different words now."


def events(caplog) -> list[tuple[str, str]]:
    return [(record.levelname, record.message) for record in caplog.records if record.name == "sententia.index.indexer"]


def texts(index: Index) -> str:
    return " ".join(chunk["text"] for chunk in index.chunks)


def texts_of(results: list[dict]) -> str:
    return " ".join(item["text"] for item in results)


def run(target) -> threading.Thread:
    thread = threading.Thread(target=target)
    thread.start()
    return thread


def damage(path: Path, kind: str) -> None:
    if kind == "garbage":
        path.write_bytes(b"not an archive")
        return
    with zipfile.ZipFile(path) as archive:
        entries = {name: archive.read(name) for name in archive.namelist()}
    if kind == "truncated":
        data = path.read_bytes()
        path.write_bytes(data[: len(data) // 2])
    elif kind == "old-format":
        manifest = json.loads(entries["manifest.json"])
        manifest["format_version"] = 99
        entries["manifest.json"] = json.dumps(manifest).encode("utf-8")
    elif kind == "no-vectors":
        del entries["vectors.bin"]
    if kind != "truncated":
        with zipfile.ZipFile(path, "w") as archive:
            for name, data in entries.items():
                archive.writestr(name, data)


@pytest.fixture
def failing_save(monkeypatch):
    """Makes the move of the temporary file into place fail — the way a full disk would."""

    def start(message: str = "disk full") -> None:
        def refuse(source, destination) -> None:
            raise OSError(message)

        monkeypatch.setattr("sententia.index.indexer.os.replace", refuse)

    return start
```

`tests/rag/test_rag.py`:

```python
from __future__ import annotations
import inspect
import pytest
from sententia.index import Index, IndexSettings
from sententia.llm.provider import LLMProviderError
from sententia.rag import DEFAULT_NO_ANSWER, DEFAULT_PROMPT_TEMPLATE, RagPipeline, ask
from sententia.storage import Storage


def re_escape(message: str) -> str:
    return message.replace("{", "\\{").replace("}", "\\}")
```

`tests/app/test_models.py`:

```python
from __future__ import annotations
from sententia.app import McpServerInfo
```

`tests/app/test_periodic.py`:

```python
from __future__ import annotations
import logging
import threading
import time
import pytest
from sententia.app.periodic import PeriodicJob


@pytest.fixture
def tick():
    """A job that records the time of every run on a monotonic clock and can be told to fail."""

    class Tick:
        def __init__(self) -> None:
            self.times: list[float] = []
            self.fail_at: set[int] = set()
            self.lock = threading.Lock()

        def __call__(self) -> None:
            with self.lock:
                self.times.append(time.monotonic())
                number = len(self.times)
            if number in self.fail_at:
                raise RuntimeError(f"run {number} failed")

    return Tick()
```

`tests/app/test_app.py`:

```python
from __future__ import annotations
import inspect
import json
import logging
import threading
import time
from typing import Any
import pytest
from mcp.server.mcpserver import MCPServer
from sententia.app import McpServerInfo, SententiaApp
from sententia.endpoints import RESTResource
from sententia.index import Index
from sententia.mcp import FilesTool, SearchTool
from sententia.storage import Storage
from starlette.testclient import TestClient
from mcp import Client
from tests.app.conftest import SERVER_INFO, run
UVICORN_RUN = "sententia.app.app.uvicorn.run"
class Echo(RESTResource):
    url_rule = "/echo"

    def post(self, text: str) -> dict[str, str]:
        return {"text": text}


def listed(server: MCPServer) -> dict[str, Any]:
    async def read() -> dict[str, Any]:
        return {tool.name: tool for tool in (await server.list_tools())}

    return run(read())


def call(server: MCPServer, name: str, arguments: dict[str, Any]) -> Any:
    async def invoke() -> Any:
        async with Client(server) as client:
            return await client.call_tool(name, arguments)

    return run(invoke())


def connect_legacy(server: MCPServer) -> tuple[Any, Any]:
    async def connect() -> tuple[Any, Any]:
        async with Client(server, mode="legacy") as client:
            return client.server_info, client.instructions

    return run(connect())


def job_threads() -> list[threading.Thread]:
    return [thread for thread in threading.enumerate() if thread.name == "sententia-periodic-job"]
```

`tests/api/search/test_models.py`:

```python
from __future__ import annotations
import pytest
from pydantic import ValidationError
from sententia.api.search import SearchRequest, SearchResponse, SearchResultItem
```

`tests/api/search/test_search.py`:

```python
from __future__ import annotations
from sententia.api.search import SearchRequest, SearchResource
from sententia.endpoints import RESTResource
```

`tests/api/files/test_models.py`:

```python
from __future__ import annotations
from sententia.api.files import FileResponse
```

`tests/api/files/test_files.py`:

```python
from __future__ import annotations
import pytest
from fastapi import HTTPException
from sententia.api.files import FilesResource
from sententia.endpoints import RESTResource
from sententia.storage import Storage


@pytest.fixture
def resource(knowledge_base, tmp_path) -> FilesResource:
    return FilesResource(Storage(str(tmp_path), [".obsidian"]))
```

`tests/mcp/search/test_models.py`:

```python
from __future__ import annotations
from sententia.mcp.search import SearchToolResult
```

`tests/mcp/search/test_search.py`:

```python
from __future__ import annotations
from sententia.endpoints import MCPTool, ToolHints
from sententia.mcp.search import SearchTool, SearchToolResult
```

`tests/mcp/files/test_models.py`:

```python
from __future__ import annotations
from sententia.mcp.files import FilesToolResult
```

`tests/mcp/files/test_files.py`:

```python
from __future__ import annotations
import pytest
from sententia.endpoints import MCPTool, ToolHints
from sententia.mcp.files import FilesTool, FilesToolResult
from sententia.storage import Storage


@pytest.fixture
def tool(knowledge_base, tmp_path) -> FilesTool:
    (tmp_path / "broken.md").write_bytes(b"\xff\xfe not text")
    locked = tmp_path / "locked.md"
    locked.write_text("# Locked", encoding="utf-8")
    locked.chmod(0o000)
    return FilesTool(Storage(str(tmp_path)))


@pytest.fixture
def unlock(tmp_path):
    yield
    (tmp_path / "locked.md").chmod(0o644)
```

`tests/api/ask/test_models.py`:

```python
from __future__ import annotations
from sententia.api.ask import AskRequest, AskResponse
```

`tests/api/ask/test_ask.py`:

```python
from __future__ import annotations
import pytest
from fastapi import HTTPException
from sententia.api.ask import AskRequest, AskResource
from sententia.endpoints import RESTResource
from sententia.llm.provider import LLMProviderError
from sententia.rag import RagPipeline
from sententia.storage import Storage
PROMPT_OF_ONE_CHUNK = (
    "Используй следующий контекст, чтобы ответить на вопрос:\n"
    "<context>\nAuth\n\nAuthorization uses OAuth two.\n</context>\n\n"
    "Вопрос:\n<question>\nauthorization\n</question>\n\n"
    "Если предоставленный контекст недостаточен для ответа на вопрос — "
    'ответь "Недостаточно данных для ответа на данный вопрос".\n'
    "Отвечай на языке вопроса."
)
```

`tests/mcp/ask/test_models.py`:

```python
from __future__ import annotations
from sententia.mcp.ask import AskToolResult
```

`tests/mcp/ask/test_ask.py`:

```python
from __future__ import annotations
import pytest
from sententia.endpoints import MCPTool, ToolHints
from sententia.llm.provider import LLMProviderError
from sententia.mcp.ask import AskTool, AskToolResult
```

`tests/test_main.py`:

```python
from __future__ import annotations
import inspect
import json
import sys
from importlib.metadata import PackageNotFoundError
from unittest import mock
import pytest
import sententia
from sententia.__main__ import main
from sententia.app import McpServerInfo
from sententia.index import Index, IndexSettings
from sententia.llm import AnthropicProvider, OpenaiProvider
from sententia.rag import RagPipeline
from sententia.storage import Storage
DEFAULT_INSTRUCTIONS = (
    "Use search first to find relevant passages in the knowledge base. Then use ask to answer the user's question "
    "from those passages. Use files to read a full source page by its path from the results of search or ask. "
    "Answer in the language of the user's question."
)
REQUIRED = ("SENTENTIA_DATA_DIR", "SENTENTIA_LLM_PROTOCOL", "SENTENTIA_LLM_URL", "SENTENTIA_LLM_MODEL")
class RecordingContainer:
    """A stand-in for the container of the service: it records how it was built and what was registered."""

    calls: dict[str, object]

    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs
        RecordingContainer.calls["container"] = self
        self.tools: list[object] = []
        self.resources: list[object] = []

    def add_mcp_tool(self, tool: object) -> None:
        self.tools.append(tool)

    def add_rest_resource(self, resource: object) -> None:
        self.resources.append(resource)

    def run(self, **kwargs: object) -> None:
        RecordingContainer.calls["run"] = kwargs
        failure = RecordingContainer.calls.get("run_failure")
        if failure is not None:
            raise failure


@pytest.fixture
def service(tmp_path, monkeypatch):
    """The required settings of the service in the environment and a known version; sets more variables on request."""
    monkeypatch.setenv("SENTENTIA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SENTENTIA_LLM_PROTOCOL", "openai")
    monkeypatch.setenv("SENTENTIA_LLM_URL", "https://api.example.com")
    monkeypatch.setenv("SENTENTIA_LLM_MODEL", "gpt-4")
    monkeypatch.setattr("sententia.__main__.version", lambda _name: "1.2.3")

    def set(**variables: str) -> None:
        for name, value in variables.items():
            monkeypatch.setenv("SENTENTIA_" + name.upper(), value)

    return set


@pytest.fixture
def assembly(monkeypatch, restore_logging):
    """Replaces the container by a recording stand-in and spies on the cells of the domain."""
    calls: dict[str, object] = {}
    RecordingContainer.calls = calls
    spies = {
        "storage": mock.Mock(wraps=Storage),
        "index": mock.Mock(wraps=Index),
        "openai": mock.Mock(wraps=OpenaiProvider),
        "anthropic": mock.Mock(wraps=AnthropicProvider),
        "rag": mock.Mock(wraps=RagPipeline),
    }
    monkeypatch.setattr("sententia.app.SententiaApp", RecordingContainer)
    monkeypatch.setattr("sententia.storage.Storage", spies["storage"])
    monkeypatch.setattr("sententia.index.Index", spies["index"])
    monkeypatch.setattr("sententia.llm.OpenaiProvider", spies["openai"])
    monkeypatch.setattr("sententia.llm.AnthropicProvider", spies["anthropic"])
    monkeypatch.setattr("sententia.rag.RagPipeline", spies["rag"])
    calls["spies"] = spies
    yield calls
    if spies["rag"].call_args is not None:
        spies["rag"].call_args.args[1].close()


def stderr_records(capsys) -> list[dict[str, object]]:
    """The JSON lines the service wrote to the error stream."""
    return [json.loads(line) for line in capsys.readouterr().err.splitlines() if line.startswith("{")]
```

`tests/test_integration.py`:

```python
"""Integration: the standalone service in REST mode — from the environment to an HTTP answer."""
from __future__ import annotations
import json
import pytest
from sententia.config import SententiaConfig
from sententia.llm.provider import LLMProviderError
from sententia.rag import DEFAULT_NO_ANSWER, DEFAULT_PROMPT_TEMPLATE
from starlette.testclient import TestClient
AUTH = "Auth\n\nAuthorization uses OAuth two."
SETUP = "# Setup\n\nInstall the service with pip."
HEALTH_KEYS = {"status", "last_save_error", "chunks", "stale", "checked_at"}


@pytest.fixture
def rest_service(monkeypatch, service_env, recording_provider, restore_logging):
    """Runs the entry point with the call to uvicorn intercepted; returns (application, run arguments)."""
    captured: list[tuple[object, dict[str, object]]] = []
    monkeypatch.setattr(
        "sententia.app.app.uvicorn.run", lambda application, **kwargs: captured.append((application, kwargs))
    )
    monkeypatch.setattr("sententia.llm.OpenaiProvider", recording_provider)
    monkeypatch.setattr("sententia.__main__.version", lambda _name: "1.2.3")
    service_env()

    def start(*argv: str) -> tuple[object, dict[str, object]]:
        from sententia.__main__ import main  # noqa: PLC0415

        main(list(argv))
        return captured[-1]

    return start


def log_records(capsys) -> list[dict[str, object]]:
    return [json.loads(line) for line in capsys.readouterr().err.splitlines() if line.startswith("{")]
```

`tests/test_mcp_integration.py`:

```python
"""Integration: the standalone service in MCP mode — from the environment to what an MCP client receives."""
from __future__ import annotations
import asyncio
import json
from typing import Any
import pytest
from mcp.server.mcpserver import MCPServer
from sententia.config import SententiaConfig
from sententia.llm.provider import LLMProviderError
from sententia.storage import Storage
from starlette.testclient import TestClient
from mcp import Client
HINTS = {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


def log_lines(capsys) -> list[dict[str, object]]:
    """The JSON lines the service wrote to the error stream."""
    return [json.loads(line) for line in capsys.readouterr().err.splitlines() if line.startswith("{")]


def listing(server: MCPServer) -> list[Any]:
    async def read() -> list[Any]:
        async with Client(server) as client:
            return (await client.list_tools()).tools

    return run(read())


def calling(server: MCPServer, name: str, arguments: dict[str, Any]) -> Any:
    async def call() -> Any:
        async with Client(server) as client:
            return await client.call_tool(name, arguments)

    return run(call())


def connecting(server: MCPServer) -> tuple[Any, Any]:
    async def connect() -> tuple[Any, Any]:
        async with Client(server, mode="legacy") as client:
            return client.server_info, client.instructions

    return run(connect())


@pytest.fixture
def mcp_service(monkeypatch, service_env, recording_provider, restore_logging):
    """Runs the entry point in MCP mode with the start of the server intercepted; returns (server, run arguments)."""
    captured: list[tuple[MCPServer, dict[str, Any]]] = []
    monkeypatch.setattr(MCPServer, "run", lambda self, **kwargs: captured.append((self, kwargs)))
    monkeypatch.setattr("sententia.llm.OpenaiProvider", recording_provider)
    monkeypatch.setattr("sententia.__main__.version", lambda _name: "1.2.3")
    service_env(MCP="true")

    def start(*argv: str) -> tuple[MCPServer, dict[str, Any]]:
        from sententia.__main__ import main  # noqa: PLC0415

        main(list(argv))
        return captured[-1]

    return start
```

`tests/test_main_integration.py`:

```python
"""Integration: the entry point — command line, env file and environment together."""
from __future__ import annotations
import json
import pytest
from mcp.server.mcpserver import MCPServer


@pytest.fixture
def server_start(monkeypatch, restore_logging):
    """Intercepts the start of the server; returns what the servers were given."""
    calls: dict[str, object] = {}
    monkeypatch.setattr("sententia.app.app.uvicorn.run", lambda _application, **kwargs: calls.update({"rest": kwargs}))
    monkeypatch.setattr(MCPServer, "run", lambda self, **kwargs: calls.update({"mcp": kwargs, "server": self}))
    monkeypatch.setattr("sententia.__main__.version", lambda _name: "1.2.3")
    return calls


def env_file(tmp_path, **variables: str) -> str:
    """Writes an env file with the required settings and the given variables; returns its path."""
    content = {
        "SENTENTIA_DATA_DIR": str(tmp_path),
        "SENTENTIA_LLM_PROTOCOL": "openai",
        "SENTENTIA_LLM_URL": "https://api.example.com",
        "SENTENTIA_LLM_MODEL": "gpt-4",
        **variables,
    }
    path = tmp_path / "service.env"
    path.write_text("".join(f"{name}={value}\n" for name, value in content.items()), encoding="utf-8")
    return str(path)
```

---

How to read a scenario: **Setup** names the fixtures (described in their `conftest.py` under General Setup); **Input** is the first call of the unit under test or the table of a parametrized test; the code block is the test as it was executed against the prototype — its statements are the trace (what the unit and the helpers receive and return) and its `assert` statements are the assertions with the exact expected values; **Sufficiency** says what the test prevents. A test that appears under a file is written into that file next to the tests of the other categories.

### Positive Tests

The happy paths, the defaults and explicit values.

#### Cell group: `sententia/observability`

##### File: `tests/observability/test_init.py`

#### `test_observability_facade_exports_its_five_names`
- **Setup**: the shared fixtures only
- **Input**: the module of the facade — its `__all__`
```python
assert set(facade.__all__) == {
    "JsonFormatter",
    "TextFormatter",
    "apply_logging_config",
    "build_logging_config",
    "log_request",
}
for name in facade.__all__:
    assert getattr(facade, name) is not None
```
- **Sufficiency**: The five names of the cell must come from its facade; a missing export breaks the entry point and the adapters at import time.

##### File: `tests/observability/test_records.py`

#### `test_format_renders_fixed_fields_and_context`
- **Setup**: the shared fixtures only
- **Input**: `JsonFormatter().format(record)`
```python
record = make_record(logging.INFO, "index loaded", files=12, chunks=156)

line = json.loads(JsonFormatter().format(record))

assert list(line) == ["time", "level", "logger", "message", "files", "chunks"]
assert line["level"] == "INFO"
assert line["logger"] == "sententia.demo"
assert line["message"] == "index loaded"
assert line["files"] == 12
assert line["chunks"] == 156
assert line["time"].endswith("+00:00")
```
- **Sufficiency**: Pins the shape of a JSON record — the four fixed fields in their order and one field per contextual value; the logs are filtered by these names.

#### `test_format_renders_exception_as_own_field`
- **Setup**: the shared fixtures only
- **Input**: `JsonFormatter().format(record)`
```python
record = failing_record(logging.ERROR, "index save failed", path="/data/index.bin")

raw = JsonFormatter().format(record)

line = json.loads(raw)
assert line["message"] == "index save failed"
assert line["path"] == "/data/index.bin"
assert "RuntimeError: inner failure" in line["exception"]
assert "\n" not in raw
```
- **Sufficiency**: An exception must be told apart from the message as a field with its traceback, and the record must stay one line; a traceback printed raw would break JSON-line collectors.

#### `test_format_renders_readable_line`
- **Setup**: the shared fixtures only
- **Input**: `TextFormatter().format(record)`
```python
record = make_record(logging.INFO, "text line", operation="search", top=10, results=3, duration_ms=42)

line = TextFormatter().format(record)

assert line.endswith(" INFO sententia.demo: text line operation='search' top=10 results=3 duration_ms=42")
assert "+00:00" in line
assert "\n" not in line
```
- **Sufficiency**: Pins the text form: time, level, logger, message and `key=value` pairs; the space of a prefix stays visible through `repr`.

#### `test_format_appends_traceback`
- **Setup**: the shared fixtures only
- **Input**: `TextFormatter().format(record)`
```python
record = failing_record(logging.ERROR, "failed")

line = TextFormatter().format(record)

first, *rest = line.splitlines()
assert first.endswith(" ERROR sententia.demo: failed")
assert "RuntimeError: inner failure" in "\n".join(rest)
```
- **Sufficiency**: The text form carries the same traceback as the JSON form, after the line of the record.

#### `test_log_request_writes_completed_record_and_details`
- **Setup**: `caplog`
- **Input**: `log_request("search", {"top": 5}, 1000.0, results=1, query="what", best_score=0.9, response=response)`
```python
caplog.set_level(logging.DEBUG)
response = SearchResponse(results=[SearchResultItem(text="a", source="a.md", score=0.9)])

with mock.patch.object(records, "monotonic", return_value=1000.05):
    log_request("search", {"top": 5}, 1000.0, results=1, query="what", best_score=0.9, response=response)

completed, details = caplog.records
assert (completed.levelname, completed.message) == ("INFO", "request completed")
assert completed.operation == "search"
assert completed.top == 5
assert completed.results == 1
assert completed.duration_ms == 50
assert "what" not in completed.getMessage()
assert not hasattr(completed, "query")
assert (details.levelname, details.message) == ("DEBUG", "request details")
assert details.query == "what"
assert details.best_score == 0.9
assert details.response == {"results": [{"text": "a", "source": "a.md", "score": 0.9}]}
```
- **Sufficiency**: Pins both records of a request: the INFO record without the query text and the DEBUG record with query, best score and the response as plain data; without the conversion the response would be a multi-line repr.

#### `test_log_request_writes_failed_record`
- **Setup**: `caplog`
- **Input**: `log_request("files", {"path": "x.md"}, 0.0, error="not_found")`
```python
caplog.set_level(logging.DEBUG)

log_request("files", {"path": "x.md"}, 0.0, error="not_found")

(record,) = caplog.records
assert record.levelname == "INFO"
assert record.message == "request failed"
assert record.operation == "files"
assert record.path == "x.md"
assert record.results == 0
assert record.error == "not_found"
```
- **Sufficiency**: A request that ends with an expected failure is one record `request failed` with the name of the failure, still at INFO — the failure is an anticipated outcome.

##### File: `tests/observability/test_logging_config.py`

#### `test_build_logging_config_selects_formatter_by_format` (2 cases)
- **Setup**: the shared fixtures only
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize(
    ("log_format", "formatter"),
    [
        ("json", "sententia.observability.records.JsonFormatter"),
        ("text", "sententia.observability.records.TextFormatter"),
    ],
)
def test_build_logging_config_selects_formatter_by_format(self, log_format, formatter) -> None:
    config = build_logging_config("WARNING", log_format)

    assert config["version"] == 1
    assert config["disable_existing_loggers"] is False
    assert config["formatters"]["service"]["()"] == formatter
    assert config["handlers"]["stderr"] == {
        "class": "logging.StreamHandler",
        "formatter": "service",
        "stream": "ext://sys.stderr",
    }
    assert config["loggers"]["sententia"] == {"handlers": ["stderr"], "level": "WARNING", "propagate": False}
    assert config["root"] == {"handlers": ["stderr"], "level": "WARNING"}
```
- **Sufficiency**: Pins the dictionary — the formatter class by format, one handler to the error stream, the level on `sententia` only, WARNING on the root; a changed key would make `dictConfig` fail or leave the service unformatted.

#### `test_build_logging_config_keeps_third_party_at_warning`
- **Setup**: the shared fixtures only
- **Input**: `build_logging_config("DEBUG", "json")`
```python
config = build_logging_config("DEBUG", "json")

third_party = {name: entry for name, entry in config["loggers"].items() if name != "sententia"}
assert set(third_party) == {
    "dotenv",
    "httpx",
    "httpx2",
    "mcp",
    "sentence_transformers",
    "transformers",
    "uvicorn",
}
assert all(
    entry == {"handlers": ["stderr"], "level": "WARNING", "propagate": False} for entry in third_party.values()
)
```
- **Sufficiency**: The seven third-party loggers are named at WARNING without propagation — the library diagnostics stay out and nothing is written twice.

#### `test_build_logging_config_accepts_every_level` (5 cases)
- **Setup**: the shared fixtures only
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("level", ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
def test_build_logging_config_accepts_every_level(self, level) -> None:
    assert build_logging_config(level, "json")["loggers"]["sententia"]["level"] == level
```
- **Sufficiency**: Each of the five levels is passed to `sententia` unchanged — the setting of the service is forwarded as written.

#### `test_apply_logging_config_formats_every_logger`
- **Setup**: `restore_logging`, `capsys`
- **Input**: `apply_logging_config(build_logging_config("INFO", "json"))`
```python
apply_logging_config(build_logging_config("INFO", "json"))
logging.getLogger("sententia.demo").info("service event", extra={"answer": 42})
logging.getLogger("sententia.demo").debug("hidden by the level")
logging.getLogger("third.party").warning("shown warning")
logging.getLogger("third.party").info("hidden third party")

lines = [line for line in capsys.readouterr().err.splitlines() if line]
assert len(lines) == 2
assert all(line.startswith('{"time": ') for line in lines)
assert [__import__("json").loads(line)["message"] for line in lines] == ["service event", "shown warning"]
```
- **Sufficiency**: Proves the whole process gets one shape: a service record and a third-party warning appear as JSON lines, a service DEBUG record and a third-party INFO record are hidden by the levels.

#### `test_apply_logging_config_selects_the_text_form`
- **Setup**: `restore_logging`, `capsys`
- **Input**: `apply_logging_config(build_logging_config("DEBUG", "text"))`
```python
apply_logging_config(build_logging_config("DEBUG", "text"))
logging.getLogger("sententia.demo").debug("debug event", extra={"query": "x"})

(line,) = [line for line in capsys.readouterr().err.splitlines() if line]
assert line.endswith(" DEBUG sententia.demo: debug event query='x'")
```
- **Sufficiency**: The text configuration gives the readable line at DEBUG.

#### Cell group: `sententia/config`

##### File: `tests/config/test_errors.py`

#### `test_sententia_config_error_carries_its_message`
- **Setup**: the shared fixtures only
- **Input**: `SententiaConfigError("SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)")`
```python
error = SententiaConfigError("SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)")

assert error.message == "SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)"
assert str(error) == error.message
assert isinstance(error, Exception)
```
- **Sufficiency**: The entry point prints `message` and the library caller reads it; both need the attribute and the same text from `str`.

##### File: `tests/config/test_config.py`

#### `test_sententia_config_importable_from_facade`
- **Setup**: the shared fixtures only
- **Input**: the module of the facade — its `__all__`
```python
import sententia.config as facade  # noqa: PLC0415

assert set(facade.__all__) == {"SententiaConfig", "SententiaConfigError"}
```
- **Sufficiency**: The entry point imports both names from the facade.

#### `test_sententia_config_holds_32_settings`
- **Setup**: the shared fixtures only
- **Input**: the fields of the model
```python
fields = list(SententiaConfig.model_fields)

assert len(fields) == 32
assert "unknown_variables" not in fields
```
- **Sufficiency**: Pins the number of settings of the contract and that the computed `unknown_variables` is not a setting read from the environment.

#### `test_sententia_config_defaults`
- **Setup**: `settings`
- **Input**: `SententiaConfig()`
```python
config = SententiaConfig()

assert config.index_path is None
assert config.llm_token is None
assert config.mcp is False
assert config.host == "0.0.0.0"
assert config.port == 8000
assert config.refresh_interval == 60
assert config.index_code_blocks is True
assert config.chunk_size == 600
assert config.chunk_overlap == 60
assert config.embedder_model == "intfloat/multilingual-e5-base"
assert config.passage_prefix == "passage: "
assert config.query_prefix == "query: "
assert config.exclude_dir_suffixes == []
assert config.mcp_title == "Sententia"
assert config.mcp_website_url == "https://qarium.github.io/sententia/"
assert config.mcp_icons is None
assert config.mcp_json_response is True
assert config.mcp_stateless_http is True
assert config.mcp_path == "/mcp"
assert config.ask_top == 10
assert config.rag_no_answer == "Недостаточно данных для ответа на данный вопрос"
assert config.llm_timeout == 30.0
assert config.llm_max_tokens is None
assert config.llm_attempts == 3
assert config.log_level == "INFO"
assert config.log_format == "json"
assert config.unknown_variables == []
```
- **Sufficiency**: Pins the default of every setting with one — the behaviour of the service without a configuration depends on them.

#### `test_sententia_config_reads_environment`
- **Setup**: `settings`, `monkeypatch`
- **Input**: `SententiaConfig()`
```python
monkeypatch.setenv("SENTENTIA_PORT", "9000")
monkeypatch.setenv("SENTENTIA_CHUNK_SIZE", "400")
monkeypatch.setenv("SENTENTIA_LLM_TIMEOUT", "2.5")
monkeypatch.setenv("SENTENTIA_MCP", "true")

config = SententiaConfig()

assert config.port == 9000
assert config.chunk_size == 400
assert config.llm_timeout == 2.5
assert config.mcp is True
```
- **Sufficiency**: The variables with the prefix are read and typed: an integer, a float, a boolean.

#### `test_sententia_config_reads_comma_separated_lists`
- **Setup**: `settings`, `monkeypatch`
- **Input**: `SententiaConfig()`
```python
monkeypatch.setenv("SENTENTIA_EXCLUDE_DIR_SUFFIXES", ".git, .obsidian,,")
monkeypatch.setenv("SENTENTIA_MCP_ICONS", "https://a.example/i.png, http://b.example/j.png")

config = SententiaConfig()

assert config.exclude_dir_suffixes == [".git", ".obsidian"]
assert config.mcp_icons == ["https://a.example/i.png", "http://b.example/j.png"]
```
- **Sufficiency**: The two list settings are split by comma without spaces and empty items.

#### `test_sententia_config_reads_env_file`
- **Setup**: `settings`, `tmp_path`, `monkeypatch`
- **Input**: `SententiaConfig(env_file=str(env_file))`
```python
monkeypatch.delenv("SENTENTIA_LLM_MODEL")
env_file = tmp_path / "service.env"
env_file.write_text('SENTENTIA_LLM_MODEL="claude-3"\nSENTENTIA_PORT=7000\n', encoding="utf-8")

config = SententiaConfig(env_file=str(env_file))

assert config.llm_model == "claude-3"
assert config.port == 7000
```
- **Sufficiency**: A file given explicitly supplies values that the environment does not.

#### `test_sententia_config_priority_chain`
- **Setup**: `settings`, `tmp_path`, `monkeypatch`
- **Input**: `SententiaConfig( …`
```python
monkeypatch.setenv("SENTENTIA_PORT", "9000")
env_file = tmp_path / "service.env"
env_file.write_text(
    "SENTENTIA_PORT=7000\nSENTENTIA_HOST=10.0.0.2\nSENTENTIA_LLM_TOKEN=sk-from-file\n", encoding="utf-8"
)

config = SententiaConfig(
    env_file=str(env_file), cli_overrides={"port": 1, "host": "127.0.0.1", "llm_token": None}
)

assert config.port == 1
assert config.host == "127.0.0.1"
assert config.llm_token == "sk-from-file"
```
- **Sufficiency**: The order command line > environment > env file > defaults in one case; a `None` override overrides nothing.

#### `test_sententia_config_values_given_in_code`
- **Setup**: `tmp_path`
- **Input**: `SententiaConfig( …`
```python
config = SententiaConfig(
    data_dir=str(tmp_path),
    llm_protocol="ollama",
    llm_url="http://localhost:11434",
    llm_model="llama3",
    port=9000,
)

assert config.port == 9000
assert config.llm_protocol == "ollama"
```
- **Sufficiency**: A configuration built in code passes the same checks and keeps its values.

#### `test_sententia_config_reads_default_env_file`
- **Setup**: `settings`, `tmp_path`
- **Input**: `SententiaConfig()`
```python
(tmp_path / ".env").write_text("SENTENTIA_PORT=7100\n", encoding="utf-8")

assert SententiaConfig().port == 7100
```
- **Sufficiency**: The file `.env` of the working directory is read when no file is given.

#### `test_sententia_config_collects_unknown_variables`
- **Setup**: `settings`, `tmp_path`, `monkeypatch`
- **Input**: `SententiaConfig(env_file=str(env_file))`
```python
monkeypatch.setenv("SENTENTIA_FOO", "1")
monkeypatch.setenv("sententia_bar", "2")
env_file = tmp_path / "service.env"
env_file.write_text("SENTENTIA_BAZ=3\n", encoding="utf-8")

config = SententiaConfig(env_file=str(env_file))

assert config.unknown_variables == ["SENTENTIA_BAZ", "SENTENTIA_FOO", "sententia_bar"]
```
- **Sufficiency**: Unknown names from the environment (in any case) and from the env file are collected, sorted and not fatal (CFG-8).

#### Cell group: `sententia/cli`

##### File: `tests/cli/test_cli.py`

#### `test_parse_cli_args_importable_from_facade`
- **Setup**: the shared fixtures only
- **Input**: the routine itself — its signature
```python
assert callable(parse_cli_args)
assert set(inspect.signature(parse_cli_args).parameters) == {"argv"}
```
- **Sufficiency**: The entry point imports the routine from the facade with the one parameter of the contract.

#### `test_parse_cli_result_has_ten_optional_values`
- **Setup**: the shared fixtures only
- **Input**: the fields of the model
```python
fields = ParseCliResult.model_fields

assert set(fields) == {
    "data_dir",
    "env_file",
    "index_path",
    "llm_protocol",
    "llm_url",
    "llm_model",
    "llm_token",
    "mcp",
    "host",
    "port",
}
assert all(field.default is None for field in fields.values())
```
- **Sufficiency**: The ten values of the command line exist and every one defaults to `None` — nothing is mandatory (CFG-2).

#### `test_parse_cli_args_without_arguments_gives_none`
- **Setup**: the shared fixtures only
- **Input**: `parse_cli_args([])`
```python
result = parse_cli_args([])

assert result == ParseCliResult()
assert result.data_dir is None
assert result.mcp is None
assert result.port is None
```
- **Sufficiency**: Without arguments the result is valid; this is what lets the service start from `.env` alone.

#### `test_parse_cli_args_reads_every_argument`
- **Setup**: the shared fixtures only
- **Input**: `parse_cli_args( …`
```python
result = parse_cli_args(
    [
        "/docs",
        "--env-file",
        "/etc/sententia.env",
        "--index-path",
        "/data/index.bin",
        "--llm-protocol",
        "anthropic",
        "--llm-url",
        "https://api.anthropic.com",
        "--llm-model",
        "claude-3",
        "--llm-token",
        "sk-test",
        "--mcp",
        "--host",
        "127.0.0.1",
        "--port",
        "9000",
    ]
)

assert result == ParseCliResult(
    data_dir="/docs",
    env_file="/etc/sententia.env",
    index_path="/data/index.bin",
    llm_protocol="anthropic",
    llm_url="https://api.anthropic.com",
    llm_model="claude-3",
    llm_token="sk-test",
    mcp=True,
    host="127.0.0.1",
    port=9000,
)
```
- **Sufficiency**: Every argument of the command line reaches its field with its type.

#### `test_parse_cli_args_reads_sys_argv_by_default`
- **Setup**: the shared fixtures only
- **Input**: `parse_cli_args()`
```python
with mock.patch("sys.argv", ["sententia", "--mcp"]):
    result = parse_cli_args()

assert result.mcp is True
```
- **Sufficiency**: `argv=None` reads the command line of the process.

#### Cell group: `sententia/endpoints`

##### File: `tests/endpoints/test_rest.py`

#### `test_rest_resource_url_rule_is_abstract`
- **Setup**: the shared fixtures only
- **Input**: `RESTResource()`
```python
with pytest.raises(NotImplementedError):
    _ = RESTResource().url_rule
```
- **Sufficiency**: The route is defined by the specializing resource.

#### `test_rest_resource_override_answers`
- **Setup**: the shared fixtures only
- **Input**: `EchoResource()`
```python
resource = EchoResource()

assert resource.url_rule == "/echo"
assert resource.post("hello") == {"text": "hello"}
with pytest.raises(NotImplementedError, match="Method Not Allowed"):
    resource.get()
```
- **Sufficiency**: An overridden method answers; a method that is not overridden keeps the default.

##### File: `tests/endpoints/test_mcp.py`

#### `test_tool_hints_default_to_read_only_idempotent_closed_world`
- **Setup**: the shared fixtures only
- **Input**: `ToolHints()`
```python
hints = ToolHints()

assert hints.read_only is True
assert hints.idempotent is True
assert hints.open_world is False
assert ToolHints(read_only=False, idempotent=False, open_world=True) != hints
```
- **Sufficiency**: The default hints state that a tool only reads, can be repeated and knows no world outside the knowledge base — what every tool of the service sends to clients (MCP-7).

#### `test_mcp_tool_name_and_description_are_abstract`
- **Setup**: the shared fixtures only
- **Input**: `MCPTool()`
```python
tool = MCPTool()

with pytest.raises(NotImplementedError):
    _ = tool.name
with pytest.raises(NotImplementedError):
    _ = tool.description
```
- **Sufficiency**: The two properties are defined by the specializing tool.

#### `test_mcp_tool_execute_is_abstract`
- **Setup**: the shared fixtures only
- **Input**: `MCPTool().execute()`
```python
with pytest.raises(NotImplementedError):
    MCPTool().execute()
```
- **Sufficiency**: The execution is defined by the specializing tool.

#### `test_mcp_tool_title_equals_name`
- **Setup**: the shared fixtures only
- **Input**: `LookupTool()`
```python
assert LookupTool().title == "lookup"
```
- **Sufficiency**: The title follows the name — the SDK generates none (D27).

#### Cell group: `sententia/storage`

##### File: `tests/storage/test_storage.py`

#### `test_storage_importable_from_facade`
- **Setup**: the shared fixtures only
- **Input**: the module of the facade
```python
import sententia.storage as facade  # noqa: PLC0415

assert facade.__all__ == ["Storage"]
```
- **Sufficiency**: The facade gives the one type of the cell.

#### `test_storage_exclude_dir_suffixes_mirrors_parameter`
- **Setup**: `tmp_path`
- **Input**: `Storage(str(tmp_path))`
```python
assert Storage(str(tmp_path)).exclude_dir_suffixes == []
assert Storage(str(tmp_path), None).exclude_dir_suffixes == []
suffixes = [".git", ".obsidian"]
storage = Storage(str(tmp_path), suffixes)
suffixes.append(".later")

assert storage.exclude_dir_suffixes == [".git", ".obsidian"]
```
- **Sufficiency**: The property mirrors the constructor and returns a copy; an empty list excludes nothing.

#### `test_storage_list_files_returns_sorted_relative_paths`
- **Setup**: `base`
- **Input**: `Storage(str(base)).list_files()`
```python
assert Storage(str(base)).list_files() == [
    "docs/auth.md",
    "docs/sub/deep.md",
    "guide.md",
    "notes/.obsidian/workspace.md",
    "site/.next/cache.md",
    "wiki.next.md",
]
```
- **Sufficiency**: Pins the listing — every `.md` file at any depth, one sorted list; the index and the fingerprint are built from it.

#### `test_storage_read_file_returns_text_and_source`
- **Setup**: `base`
- **Input**: `Storage(str(base)).read_file("docs/sub/deep.md")`
```python
assert Storage(str(base)).read_file("docs/sub/deep.md") == {"text": "# Deep", "source": "docs/sub/deep.md"}
```
- **Sufficiency**: The content is the text and the relative path of the file.

#### `test_storage_read_bytes_returns_raw_bytes`
- **Setup**: `base`
- **Input**: `Storage(str(base)).read_bytes("russian.md")`
```python
content = "Заголовок\n".encode()
write(base, "russian.md", "Заголовок\n")

assert Storage(str(base)).read_bytes("russian.md") == content
```
- **Sufficiency**: The bytes are what the fingerprint hashes — non-ASCII text included.

#### `test_storage_file_is_never_matched_by_suffix`
- **Setup**: `base`
- **Input**: `Storage(str(base), [".next"])`
```python
storage = Storage(str(base), [".next"])

assert "wiki.next.md" in storage.list_files()
assert storage.read_file("wiki.next.md") == {"text": "# Wiki", "source": "wiki.next.md"}
```
- **Sufficiency**: A file is never matched by suffix: `wiki.next.md` is listed and readable with `.next` excluded (STO-2).

#### Cell group: `sententia/llm/provider, sententia/llm/anthropic, sententia/llm/openai`

##### File: `tests/llm/provider/test_errors.py`

#### `test_llm_provider_error_default_is_not_repeatable`
- **Setup**: the shared fixtures only
- **Input**: `LLMProviderError("the API did not answer in time")`
```python
error = LLMProviderError("the API did not answer in time")

assert error.message == "the API did not answer in time"
assert error.retryable is False
assert error.retry_after is None
assert str(error) == "the API did not answer in time"
```
- **Sufficiency**: A failure with one argument is not repeatable and asks for no wait — the usage of today keeps its meaning.

#### `test_llm_provider_error_keeps_retry_information`
- **Setup**: the shared fixtures only
- **Input**: `LLMProviderError("status 503", retryable=True, retry_after=7.0)`
```python
error = LLMProviderError("status 503", retryable=True, retry_after=7.0)

assert error.retryable is True
assert error.retry_after == 7.0
```
- **Sufficiency**: The two flags of a repeatable failure reach `generate` through the error object.

#### `test_llm_provider_error_matches_the_old_usage`
- **Setup**: the shared fixtures only
- **Input**: `LLMProviderError("API error")`
```python
with pytest.raises(LLMProviderError, match="API error"):
    raise LLMProviderError("API error")
```
- **Sufficiency**: `str(error)` is the message, so a caller that matches the text as before still works.

##### File: `tests/llm/provider/test_retry.py`

#### `test_retry_after_seconds_reads_a_number`
- **Setup**: the shared fixtures only
- **Input**: `retry_after_seconds(response("7"))`
```python
assert retry_after_seconds(response("7")) == 7.0
```
- **Sufficiency**: A number in `Retry-After` is the number of seconds to wait.

#### `test_retry_after_seconds_reads_an_http_date`
- **Setup**: the shared fixtures only
- **Input**: `retry_after_seconds(response(moment))`
```python
moment = email.utils.formatdate(time.time() + 30, usegmt=True)

assert 28 <= retry_after_seconds(response(moment)) <= 30
```
- **Sufficiency**: An HTTP-date becomes the seconds until that date (LLM-3).

##### File: `tests/llm/provider/test_provider.py`

#### `test_provider_importable_from_facade`
- **Setup**: the shared fixtures only
- **Input**: the module of the facade
```python
import sententia.llm.provider as facade  # noqa: PLC0415

assert set(facade.__all__) == {"LLMProviderError", "Provider", "retry_after_seconds"}
```
- **Sufficiency**: The facade gives the three names of the cell.

#### `test_provider_keeps_its_parameters`
- **Setup**: the shared fixtures only
- **Input**: `Provider("http://api.example.com/", "gpt-4", "tok", 12.5, 5, 200)`
```python
provider = Provider("http://api.example.com/", "gpt-4", "tok", 12.5, 5, 200)

assert provider.url == "http://api.example.com"
assert provider.model == "gpt-4"
assert provider.token == "tok"
assert provider.timeout == 12.5
assert provider.max_attempts == 5
assert provider.max_tokens == 200
assert isinstance(provider.client, httpx.Client)
provider.close()
```
- **Sufficiency**: Every parameter is kept and readable; the URL loses its trailing slash.

#### `test_provider_defaults`
- **Setup**: the shared fixtures only
- **Input**: `Provider("http://api.example.com", "gpt-4")`
```python
provider = Provider("http://api.example.com", "gpt-4")

assert provider.token is None
assert provider.timeout == 30.0
assert provider.max_attempts == 3
assert provider.max_tokens is None
provider.close()
```
- **Sufficiency**: The defaults of the contract: 30 seconds, three attempts, no token limit.

#### `test_provider_client_is_shared_between_requests`
- **Setup**: `scripted_http`
- **Input**: `OpenaiProvider("http://api.example.com", "gpt-4", "tok")`
```python
script = scripted_http(ok("one"), ok("two"))
provider = OpenaiProvider("http://api.example.com", "gpt-4", "tok")
client = provider.client

assert provider.generate("first") == "one"
assert provider.generate("second") == "two"

assert provider.client is client
assert len(script.requests) == 2
provider.close()
```
- **Sufficiency**: Two requests go through one client — connections are reused (LLM-1).

#### `test_provider_request_is_abstract`
- **Setup**: the shared fixtures only
- **Input**: `Provider("http://api.example.com", "gpt-4")`
```python
provider = Provider("http://api.example.com", "gpt-4")

with pytest.raises(NotImplementedError):
    provider.request("prompt", 1.0)
provider.close()
```
- **Sufficiency**: The base class does not talk to any API; a provider implements one attempt.

#### `test_generate_single_attempt_returns_answer`
- **Setup**: `scripted_http`
- **Input**: `OpenaiProvider("http://api.example.com", "gpt-4", "tok", timeout=10)`
```python
script = scripted_http(ok("the answer"))
provider = OpenaiProvider("http://api.example.com", "gpt-4", "tok", timeout=10)

assert provider.generate("hello") == "the answer"

(request,) = script.requests
assert request.extensions["timeout"]["read"] == 10
provider.close()
```
- **Sufficiency**: A success needs one attempt and passes the timeout of the provider to the request.

#### `test_generate_repeats_429_with_the_wait_of_the_api`
- **Setup**: `scripted_http`, `no_sleep`, `caplog`
- **Input**: `OpenaiProvider("http://api.example.com", "gpt-4", "tok")`
```python
caplog.set_level(logging.WARNING)
script = scripted_http(httpx.Response(429, headers={"Retry-After": "0"}), ok("the answer"))
provider = OpenaiProvider("http://api.example.com", "gpt-4", "tok")

assert provider.generate("hello") == "the answer"

assert len(script.requests) == 2
assert no_sleep == [0.0]
assert warnings(caplog) == [(1, "the API answered with status 429", 0.0)]
provider.close()
```
- **Sufficiency**: A 429 is repeated, the wait of the API replaces the growing pause, and one warning names the attempt and the reason (LLM-2, LLM-4).

#### `test_generate_repeats_connection_failures_with_growing_pauses`
- **Setup**: `scripted_http`, `no_sleep`, `caplog`
- **Input**: `OpenaiProvider("http://api.example.com", "gpt-4", "tok")`
```python
caplog.set_level(logging.WARNING)
script = scripted_http(transport_error(httpx.ConnectError), transport_error(httpx.ReadError), ok())
provider = OpenaiProvider("http://api.example.com", "gpt-4", "tok")

assert provider.generate("hello") == "the answer"

assert len(script.requests) == 3
assert no_sleep == [0.5, 1.0]
assert warnings(caplog) == [
    (1, "the API cannot be reached", 0.5),
    (2, "the API cannot be reached", 1.0),
]
provider.close()
```
- **Sufficiency**: Connection failures are repeated with the pauses half a second and one second, one warning each (LLM-2, LLM-3).

#### `test_generate_repeats_server_errors`
- **Setup**: `scripted_http`, `no_sleep`
- **Input**: `OpenaiProvider("http://api.example.com", "gpt-4", "tok")`
```python
script = scripted_http(httpx.Response(503, text="down"), httpx.Response(500, text="error"), ok())
provider = OpenaiProvider("http://api.example.com", "gpt-4", "tok")

assert provider.generate("hello") == "the answer"

assert len(script.requests) == 3
assert no_sleep == [0.5, 1.0]
provider.close()
```
- **Sufficiency**: A 500 and a 503 are repeated until an answer comes.

#### `test_generate_honours_retry_after_seconds`
- **Setup**: `scripted_http`, `no_sleep`
- **Input**: `OpenaiProvider("http://api.example.com", "gpt-4", "tok")`
```python
script = scripted_http(httpx.Response(503, headers={"Retry-After": "2"}), ok())
provider = OpenaiProvider("http://api.example.com", "gpt-4", "tok")

provider.generate("hello")

assert len(script.requests) == 2
assert no_sleep == [2.0]
provider.close()
```
- **Sufficiency**: A `Retry-After` of two seconds pauses two seconds.

##### File: `tests/llm/openai/test_provider.py`

#### `test_openai_provider_importable_from_facade`
- **Setup**: the shared fixtures only
- **Input**: the module of the facade
```python
import sententia.llm as facade  # noqa: PLC0415

assert set(facade.__all__) == {"AnthropicProvider", "OpenaiProvider"}
```
- **Sufficiency**: The facade of the providers gives the two providers.

#### `test_openai_provider_specializes_provider`
- **Setup**: the shared fixtures only
- **Input**: the class itself
```python
assert issubclass(OpenaiProvider, Provider)
assert "request" in OpenaiProvider.__dict__
assert "generate" not in OpenaiProvider.__dict__
```
- **Sufficiency**: A provider specializes `Provider` and implements `request`, not `generate` — the attempts belong to the base.

#### `test_request_sends_body_headers_and_limit`
- **Setup**: `scripted_http`
- **Input**: `provider(max_tokens=50)`
```python
script = scripted_http(ok())
instance = provider(max_tokens=50)

assert instance.request("hello", 10.0) == "the answer"

(request,) = script.requests
assert request.method == "POST"
assert str(request.url) == URL
assert request.headers["authorization"] == "Bearer tok"
assert request.headers["content-type"] == "application/json"
assert json.loads(request.content) == {
    "model": "gpt-4",
    "messages": [{"role": "user", "content": "hello"}],
    "max_tokens": 50,
}
assert request.extensions["timeout"]["read"] == 10.0
instance.close()
```
- **Sufficiency**: Pins the request of the API — the URL, the headers, the body and the token limit when it is set — against the practice of the API.

#### `test_request_without_token_sends_no_authorization`
- **Setup**: `scripted_http`
- **Input**: `OpenaiProvider("http://localhost:11434", "llama3")`
```python
script = scripted_http(ok())
instance = OpenaiProvider("http://localhost:11434", "llama3")

instance.request("hello", 5.0)

(request,) = script.requests
assert "authorization" not in request.headers
assert "max_tokens" not in json.loads(request.content)
instance.close()
```
- **Sufficiency**: Without a token no `Authorization` header and no token limit are sent — Ollama needs neither.

#### `test_request_does_not_send_the_limit_when_it_is_not_set`
- **Setup**: `scripted_http`
- **Input**: `provider()`
```python
script = scripted_http(ok())
instance = provider()

instance.request("hello", 5.0)

assert set(json.loads(script.requests[0].content)) == {"model", "messages"}
instance.close()
```
- **Sufficiency**: Without a token limit the field is absent — the default of the API applies.

#### `test_request_logs_details_without_the_key`
- **Setup**: `scripted_http`, `caplog`
- **Input**: `OpenaiProvider("http://api.example.com", "gpt-4", "tok-secret", max_tokens=20)`
```python
caplog.set_level(logging.DEBUG)
scripted_http(ok())
instance = OpenaiProvider("http://api.example.com", "gpt-4", "tok-secret", max_tokens=20)

instance.request("hello", 7.0)

records = [record for record in caplog.records if record.name.startswith("sententia.llm")]
assert [record.message for record in records] == ["llm request", "llm response"]
assert records[0].body == {
    "model": "gpt-4",
    "messages": [{"role": "user", "content": "hello"}],
    "max_tokens": 20,
}
assert records[0].timeout == 7.0
assert records[1].status == 200
assert "tok-secret" not in " ".join(repr(record.__dict__) for record in caplog.records)
instance.close()
```
- **Sufficiency**: Request and response are written at DEBUG and the key appears in no record of any logger — the only place where the secret could leak (LOG-2).

#### `test_generate_repeats_through_the_specialized_request`
- **Setup**: `scripted_http`, `no_sleep`
- **Input**: `OpenaiProvider("http://api.example.com", "gpt-4", None)`
```python
script = scripted_http(httpx.Response(503), ok("second attempt"))
instance = OpenaiProvider("http://api.example.com", "gpt-4", None)

assert instance.generate("hello") == "second attempt"

assert len(script.requests) == 2
assert no_sleep == [0.5]
instance.close()
```
- **Sufficiency**: The base and the provider work together: one repeated attempt through the real `request`.

##### File: `tests/llm/anthropic/test_provider.py`

#### `test_anthropic_provider_specializes_provider`
- **Setup**: the shared fixtures only
- **Input**: the class itself
```python
assert issubclass(AnthropicProvider, Provider)
assert "request" in AnthropicProvider.__dict__
assert "generate" not in AnthropicProvider.__dict__
```
- **Sufficiency**: A provider specializes `Provider` and implements `request`, not `generate` — the attempts belong to the base.

#### `test_request_sends_headers_body_and_default_limit`
- **Setup**: `scripted_http`
- **Input**: `AnthropicProvider("http://api.example.com", "claude-3", "sk-ant-secret")`
```python
script = scripted_http(ok())
instance = AnthropicProvider("http://api.example.com", "claude-3", "sk-ant-secret")

assert instance.request("hello", 10.0) == "the answer"

(request,) = script.requests
assert str(request.url) == URL
assert request.headers["x-api-key"] == "sk-ant-secret"
assert request.headers["anthropic-version"] == "2023-06-01"
assert request.headers["content-type"] == "application/json"
assert json.loads(request.content) == {
    "model": "claude-3",
    "messages": [{"role": "user", "content": "hello"}],
    "max_tokens": 4096,
}
assert request.extensions["timeout"]["read"] == 10.0
instance.close()
```
- **Sufficiency**: Pins the request of the Messages API — the URL, the three headers, the body and `max_tokens` 4096 when no limit is set — against the practice of the API.

#### `test_request_sends_the_limit_of_the_provider`
- **Setup**: `scripted_http`
- **Input**: `provider(max_tokens=100)`
```python
script = scripted_http(ok())
instance = provider(max_tokens=100)

instance.request("hello", 5.0)

assert json.loads(script.requests[0].content)["max_tokens"] == 100
instance.close()
```
- **Sufficiency**: The token limit of the provider is sent as `max_tokens`.

#### `test_request_logs_details_without_the_key`
- **Setup**: `scripted_http`, `caplog`
- **Input**: `AnthropicProvider("http://api.example.com", "claude-3", "sk-ant-secret")`
```python
caplog.set_level(logging.DEBUG)
scripted_http(ok())
instance = AnthropicProvider("http://api.example.com", "claude-3", "sk-ant-secret")

instance.request("hello", 7.0)

records = [record for record in caplog.records if record.name.startswith("sententia.llm")]
assert [(record.message, record.provider) for record in records] == [
    ("llm request", "anthropic"),
    ("llm response", "anthropic"),
]
assert "sk-ant-secret" not in " ".join(repr(record.__dict__) for record in caplog.records)
instance.close()
```
- **Sufficiency**: Request and response are written at DEBUG and the key appears in no record of any logger — the only place where the secret could leak (LOG-2).

#### `test_generate_repeats_through_the_specialized_request`
- **Setup**: `scripted_http`, `no_sleep`
- **Input**: `provider()`
```python
script = scripted_http(httpx.Response(500), ok("second attempt"))
instance = provider()

assert instance.generate("hello") == "second attempt"

assert len(script.requests) == 2
assert no_sleep == [0.5]
instance.close()
```
- **Sufficiency**: The base and the provider work together: one repeated attempt through the real `request`.

#### Cell group: `sententia/index`

##### File: `tests/index/test_errors.py`

#### `test_index_build_error_carries_its_message`
- **Setup**: the shared fixtures only
- **Input**: `IndexBuildError("the index cannot be built")`
```python
error = IndexBuildError("the index cannot be built")

assert error.message == "the index cannot be built"
assert str(error) == "the index cannot be built"
```
- **Sufficiency**: The entry point prints `message`; the text names the cause for the operator.

##### File: `tests/index/test_settings.py`

#### `test_index_settings_defaults`
- **Setup**: the shared fixtures only
- **Input**: `IndexSettings()`
```python
settings = IndexSettings()

assert settings.model_dump() == {
    "embedder_model": "intfloat/multilingual-e5-base",
    "chunk_size": 600,
    "chunk_overlap": 60,
    "passage_prefix": "passage: ",
    "query_prefix": "query: ",
    "index_code_blocks": True,
}
```
- **Sufficiency**: Pins the six defaults of indexing — the index built without settings depends on them.

#### `test_index_settings_keep_custom_values`
- **Setup**: the shared fixtures only
- **Input**: `IndexSettings( …`
```python
settings = IndexSettings(
    chunk_size=400, chunk_overlap=40, index_code_blocks=False, passage_prefix="", query_prefix=""
)

assert (settings.chunk_size, settings.chunk_overlap, settings.index_code_blocks) == (400, 40, False)
assert (settings.passage_prefix, settings.query_prefix) == ("", "")
```
- **Sufficiency**: Custom values are kept, empty prefixes included.

##### File: `tests/index/test_indexer.py`

#### `test_index_importable_from_facade`
- **Setup**: the shared fixtures only
- **Input**: the module of the facade
```python
import sententia.index as facade  # noqa: PLC0415

assert set(facade.__all__) == {"Index", "IndexBuildError", "IndexSettings"}
```
- **Sufficiency**: The facade gives the three names of the cell.

#### `test_index_has_its_operations`
- **Setup**: the shared fixtures only
- **Input**: the class itself
```python
for name in ("index_directory", "search", "save", "load", "is_stale", "refresh", "health"):
    assert callable(getattr(Index, name))
```
- **Sufficiency**: The seven operations of the contract exist.

#### `test_index_in_memory_builds_from_the_files`
- **Setup**: `index`
- **Input**: `index.health()`
```python
assert [chunk["source"] for chunk in index.chunks] == ["auth.md", "docs/setup.md"]
assert index.index_path is None
assert index.index.ntotal == 2
assert index.health()["status"] == "ok"
assert index.is_stale() is False
```
- **Sufficiency**: An index without a path is built from the files on creation and never saved.

#### `test_index_writes_index_built_at_creation`
- **Setup**: `index`, `caplog`
- **Input**: `Index(index.storage)`
```python
caplog.set_level(logging.INFO)

Index(index.storage)

(record,) = [record for record in caplog.records if record.message == "index built"]
assert (record.files, record.chunks) == (2, 2)
assert isinstance(record.duration_ms, int)
```
- **Sufficiency**: The record of a build names the files and the chunks and the duration is an integer of milliseconds (LOG-2).

#### `test_index_persistent_builds_and_saves_one_zip_file`
- **Setup**: `knowledge_base`, `tmp_path`
- **Input**: `Index(Storage(str(tmp_path)), str(path))`
```python
path = tmp_path / "data" / "index.bin"

index = Index(Storage(str(tmp_path)), str(path))

assert index.index_path == str(path)
assert path.exists()
assert not Path(f"{path}.meta").exists()
assert [item.name for item in path.parent.iterdir()] == ["index.bin"]
with zipfile.ZipFile(path) as archive:
    assert archive.namelist() == ["manifest.json", "chunks.json", "vectors.bin"]
    manifest = json.loads(archive.read("manifest.json"))
    chunks = json.loads(archive.read("chunks.json"))
assert manifest["format_version"] == 1
assert (manifest["chunks"], manifest["dimensions"]) == (2, 8)
digest = lambda name: hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()  # noqa: E731
assert manifest["identity"]["sources"] == [
    ["auth.md", digest("auth.md")],
    ["docs/setup.md", digest("docs/setup.md")],
]
assert manifest["identity"]["settings"]["index"]["chunk_size"] == 600
assert manifest["identity"]["versions"] == {"format": 1, "cleaning": 1}
assert [chunk["source"] for chunk in chunks] == ["auth.md", "docs/setup.md"]
```
- **Sufficiency**: Pins the layout of the index file — one ZIP archive with three entries, the identity with the SHA-256 of every file, no `*.meta` file and no temporary file left (IDX-3, D4).

#### `test_index_loads_persisted_index_when_nothing_changed`
- **Setup**: `knowledge_base`, `tmp_path`, `caplog`, `fake_embedder`
- **Input**: `Index(Storage(str(tmp_path)), path)`
```python
path = str(tmp_path / "index.bin")
Index(Storage(str(tmp_path)), path)
caplog.set_level(logging.INFO)
caplog.clear()

index = Index(Storage(str(tmp_path)), path)

assert events(caplog) == [("INFO", "index loaded")]
assert index.is_stale() is False
assert len(fake_embedder.batches) == 1  # only the build of the first index embedded something
```
- **Sufficiency**: An unchanged knowledge base is loaded, not rebuilt, and nothing is embedded again (success criterion 1).

#### `test_index_rebuilds_when_files_changed`
- **Setup**: `knowledge_base`, `tmp_path`, `caplog`
- **Input**: `Index(Storage(str(tmp_path)), path)`
```python
path = str(tmp_path / "index.bin")
Index(Storage(str(tmp_path)), path)
(tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")
caplog.set_level(logging.INFO)
caplog.clear()

index = Index(Storage(str(tmp_path)), path)

assert ("INFO", "index rebuilt") in events(caplog)
assert CHANGED_TEXT in texts(index)
with zipfile.ZipFile(path) as archive:
    assert "Totally" in archive.read("chunks.json").decode("utf-8")
```
- **Sufficiency**: A changed file makes the next start rebuild the index and replace the file with the new content.

#### `test_index_rebuilds_when_a_setting_changed`
- **Setup**: `knowledge_base`, `tmp_path`, `caplog`
- **Input**: `Index(Storage(str(tmp_path)), path)`
```python
path = str(tmp_path / "index.bin")
Index(Storage(str(tmp_path)), path)
caplog.set_level(logging.INFO)
caplog.clear()

index = Index(Storage(str(tmp_path)), path, settings=IndexSettings(chunk_size=20, chunk_overlap=5))

assert ("INFO", "index rebuilt") in events(caplog)
assert len(index.chunks) > 2
```
- **Sufficiency**: A changed setting is a new identity: the index is rebuilt exactly once (IND-6).

#### `test_index_loads_the_configured_model`
- **Setup**: `knowledge_base`, `tmp_path`, `fake_embedder`
- **Input**: `Index(Storage(str(tmp_path)), settings=IndexSettings(embedder_model="intfloat/multilingual-e5-small"))`
```python
Index(Storage(str(tmp_path)), settings=IndexSettings(embedder_model="intfloat/multilingual-e5-small"))

assert fake_embedder.instances[-1].model_name_or_path == "intfloat/multilingual-e5-small"
```
- **Sufficiency**: The model of the settings is the model that is loaded (IND-4).

#### `test_search_returns_nearest_chunks_sorted_by_score`
- **Setup**: `index`
- **Input**: `index.search("authorization")`
```python
results = index.search("authorization")

assert [item["source"] for item in results] == ["auth.md", "docs/setup.md"]
assert results[0]["score"] > results[1]["score"] > 0
assert set(results[0]) == {"text", "source", "score"}
```
- **Sufficiency**: The nearest chunk comes first and the scores fall — the order the adapters rely on.

#### `test_search_uses_default_top_and_the_top_of_the_call`
- **Setup**: `knowledge_base`, `tmp_path`
- **Input**: `Index(Storage(str(tmp_path)), default_top=1)`
```python
index = Index(Storage(str(tmp_path)), default_top=1)

assert len(index.search("authorization")) == 1
assert len(index.search("authorization", 2)) == 2
```
- **Sufficiency**: `default_top` applies when the call gives no number.

#### `test_search_puts_the_prefixes_before_the_texts`
- **Setup**: `index`, `fake_embedder`
- **Input**: `index.search("authorization")`
```python
fake_embedder.batches.clear()

index.search("authorization")

assert fake_embedder.batches == [["query: authorization"]]
```
- **Sufficiency**: The query reaches the model with the query prefix of the settings (IND-5).

#### `test_search_uses_the_prefixes_of_the_settings`
- **Setup**: `knowledge_base`, `tmp_path`, `fake_embedder`
- **Input**: `Index(Storage(str(tmp_path)), settings=IndexSettings(passage_prefix="p/", query_prefix="q/"))`
```python
index = Index(Storage(str(tmp_path)), settings=IndexSettings(passage_prefix="p/", query_prefix="q/"))
fake_embedder.batches.clear()

index.search("authorization")

assert fake_embedder.batches == [["q/authorization"]]
```
- **Sufficiency**: A custom query prefix replaces the default one.

#### `test_search_finds_code_blocks_by_default`
- **Setup**: `write`, `tmp_path`
- **Input**: `Index(Storage(str(tmp_path)))`
```python
write("code.md", "Intro text.\n```python\nprint('x')  # comment\n[link](http://x)\n```\n\nOutro text.\n")

index = Index(Storage(str(tmp_path)))

assert "print('x')  # comment" in texts(index)
assert "[link](http://x)" in texts(index)
assert "```" not in texts(index)
assert "Intro text." in texts(index)
```
- **Sufficiency**: With the default setting the content of a code block is indexed as written and the fence lines are gone (IND-1, D11).

#### `test_search_drops_code_blocks_when_disabled`
- **Setup**: `write`, `tmp_path`
- **Input**: `Index(Storage(str(tmp_path)), settings=IndexSettings(index_code_blocks=False))`
```python
write("code.md", "Intro text.\n```python\nprint('x')  # comment\n```\n\nOutro text.\n")

index = Index(Storage(str(tmp_path)), settings=IndexSettings(index_code_blocks=False))

assert "print" not in texts(index)
assert "Intro text." in texts(index)
assert "Outro text." in texts(index)
```
- **Sufficiency**: With the setting off a code block is removed as today; the prose around it stays.

#### `test_search_index_uses_chunk_size_and_overlap`
- **Setup**: `knowledge_base`, `tmp_path`
- **Input**: `Index(Storage(str(tmp_path)), settings=IndexSettings(chunk_size=20, chunk_overlap=5))`
```python
small = Index(Storage(str(tmp_path)), settings=IndexSettings(chunk_size=20, chunk_overlap=5))

assert len(small.chunks) == 5
assert all(len(chunk["text"]) <= 20 for chunk in small.chunks)
```
- **Sufficiency**: The chunk size and the overlap of the settings reach the splitter (IND-3).

#### `test_is_stale_changes_with_the_files`
- **Setup**: `index`, `write`
- **Input**: `index.health()`
```python
before = index.health()["checked_at"]

assert index.is_stale() is False
write("extra.md", "# Extra\n\nMore words.")
assert index.is_stale() is True
(write("extra.md").parent / "extra.md").unlink()
assert index.is_stale() is False
assert index.health()["checked_at"] >= before
```
- **Sufficiency**: A file added makes the index stale, the same file removed makes it current again; the time of the check moves.

#### `test_is_stale_when_a_file_changes`
- **Setup**: `index`, `write`
- **Input**: `index.is_stale()`
```python
write("auth.md", CHANGED)

assert index.is_stale() is True
```
- **Sufficiency**: A changed file is detected by its content (IDX-5, D2).

#### `test_is_stale_reports_the_time_of_the_check`
- **Setup**: `index`
- **Input**: `index.health()`
```python
first = index.health()["checked_at"]

time.sleep(0.001)
index.is_stale()

assert index.health()["checked_at"] > first
assert index.health()["checked_at"].endswith("+00:00")
```
- **Sufficiency**: Every check records its time in UTC.

#### `test_refresh_rebuilds_a_stale_index`
- **Setup**: `index`, `write`, `caplog`
- **Input**: `index.refresh()`
```python
caplog.set_level(logging.INFO)
write("auth.md", CHANGED)

assert index.refresh() is True

assert CHANGED_TEXT in texts(index)
assert index.is_stale() is False
assert events(caplog) == [("INFO", "index check"), ("INFO", "index rebuilt")]
```
- **Sufficiency**: A stale index is rebuilt, published and reported `True`, with the records `index check` and `index rebuilt` (IDX-6).

#### `test_search_during_rebuilds_never_fails`
- **Setup**: `index`, `write`, `fake_embedder`
- **Input**: four threads searching `authorization` while twenty files are written and refreshed
```python
stop = threading.Event()
failures: list[Exception] = []

def search() -> None:
    try:
        while not stop.is_set():
            assert index.search("authorization")[0]["source"] == "auth.md"
    except Exception as error:
        failures.append(error)

threads = [threading.Thread(target=search) for _ in range(4)]
for thread in threads:
    thread.start()
try:
    for number in range(20):
        write(f"extra{number % 2}.md", f"# Extra\n\nContent number {number}.")
        index.refresh()
finally:
    stop.set()
    for thread in threads:
        thread.join(5)

assert failures == []
assert fake_embedder.max_concurrent == 1
```
- **Sufficiency**: Four threads searching through twenty rebuilds never fail, and the model is never called by two threads at once — the lock of the model holds.

#### `test_index_directory_rebuilds_and_publishes_without_saving`
- **Setup**: `knowledge_base`, `tmp_path`
- **Input**: `Index(Storage(str(tmp_path)), str(path))`
```python
path = tmp_path / "index.bin"
index = Index(Storage(str(tmp_path)), str(path))
saved = path.read_bytes()
(tmp_path / "extra.md").write_text("# Extra\n\nMore words.", encoding="utf-8")

info = index.index_directory()

assert info == {"files": 3, "chunks": 3, "dimensions": 8}
assert "More words" in texts(index)
assert path.read_bytes() == saved
assert index.refresh() is False  # nothing to rebuild; the unsaved index is saved now
assert path.read_bytes() != saved
```
- **Sufficiency**: A forced rebuild publishes the new files without touching the file on disk; the next refresh saves it (D9).

#### `test_load_replaces_the_index_in_use`
- **Setup**: `knowledge_base`, `tmp_path`
- **Input**: `Index(Storage(str(tmp_path)), path)`
```python
path = str(tmp_path / "index.bin")
index = Index(Storage(str(tmp_path)), path)
(tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")
index.index_directory()
assert CHANGED_TEXT in texts(index)

assert index.load() is True

assert AUTH_TEXT in texts(index)
assert index.health()["stale"] is True
```
- **Sufficiency**: `load()` puts the persisted index back in use and records that it is stale.

#### `test_save_writes_the_index_in_use`
- **Setup**: `knowledge_base`, `tmp_path`
- **Input**: `Index(Storage(str(tmp_path)), str(path))`
```python
path = tmp_path / "index.bin"
index = Index(Storage(str(tmp_path)), str(path))
(tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")
index.index_directory()
saved = path.read_bytes()

index.save()

assert path.read_bytes() != saved
assert Index(Storage(str(tmp_path)), str(path)).health()["stale"] is False
```
- **Sufficiency**: `save()` writes the index in use, and the next start finds it current.

#### Cell group: `sententia/rag`

##### File: `tests/rag/test_rag.py`

#### `test_rag_facade_exports`
- **Setup**: the shared fixtures only
- **Input**: the module of the facade — its `__all__`
```python
import sententia.rag as facade  # noqa: PLC0415

assert set(facade.__all__) == {"DEFAULT_NO_ANSWER", "DEFAULT_PROMPT_TEMPLATE", "RagPipeline", "ask"}
```
- **Sufficiency**: The facade gives the two types and the two constants of the cell.

#### `test_ask_keeps_its_parameters`
- **Setup**: the shared fixtures only
- **Input**: the function `ask` itself — its signature
```python
signature = inspect.signature(ask)

assert list(signature.parameters) == [
    "query",
    "index",
    "llm_provider",
    "top",
    "prompt_template",
    "no_answer_text",
]
assert signature.parameters["top"].default == 10
assert signature.parameters["prompt_template"].default == DEFAULT_PROMPT_TEMPLATE
assert signature.parameters["no_answer_text"].default == DEFAULT_NO_ANSWER
```
- **Sufficiency**: The function keeps its first four parameters and the defaults of the template and the no-data text.

#### `test_ask_returns_answer_and_sources`
- **Setup**: `index`, `recording_provider`
- **Input**: `ask("authorization", index, provider)`
```python
provider = recording_provider()

assert ask("authorization", index, provider) == {
    "answer": "the answer",
    "sources": ["auth.md", "docs/setup.md"],
}
assert len(provider.prompts) == 1
```
- **Sufficiency**: One call answers with the text of the LLM and the sources of the chunks.

#### `test_ask_uses_top_and_the_default_of_the_pipeline`
- **Setup**: `index`, `recording_provider`
- **Input**: `RagPipeline(index, provider, default_top=1)`
```python
provider = recording_provider()
pipeline = RagPipeline(index, provider, default_top=1)

assert pipeline.ask("authorization") == {"answer": "the answer", "sources": ["auth.md"]}
assert pipeline.ask("authorization", 2) == {"answer": "the answer", "sources": ["auth.md", "docs/setup.md"]}
assert ask("authorization", index, provider, top=1)["sources"] == ["auth.md"]
```
- **Sufficiency**: The default number of the pipeline and the number of the call both reach the search (RAG-5).

#### `test_ask_builds_the_prompt_from_the_default_template`
- **Setup**: `index`, `recording_provider`
- **Input**: `ask("authorization", index, provider, top=1)`
```python
provider = recording_provider()

ask("authorization", index, provider, top=1)

assert provider.prompts == [
    "Используй следующий контекст, чтобы ответить на вопрос:\n"
    "<context>\n"
    "Auth\n\nAuthorization uses OAuth two.\n"
    "</context>\n\n"
    "Вопрос:\n<question>\nauthorization\n</question>\n\n"
    "Если предоставленный контекст недостаточен для ответа на вопрос — "
    'ответь "Недостаточно данных для ответа на данный вопрос".\n'
    "Отвечай на языке вопроса."
]
```
- **Sufficiency**: Pins the default prompt word for word — the template in tags with the no-data text and the instruction about the language (RAG-2, D14).

#### `test_ask_uses_a_custom_template`
- **Setup**: `index`, `recording_provider`
- **Input**: `RagPipeline( …`
```python
provider = recording_provider()
pipeline = RagPipeline(
    index, provider, prompt_template="Answer {query} from {context} with {fallback}", default_top=1
)

pipeline.ask("authorization")

assert provider.prompts == [
    "Answer authorization from Auth\n\nAuthorization uses OAuth two. with "
    "Недостаточно данных для ответа на данный вопрос"
]
```
- **Sufficiency**: A configured template replaces the default completely (RAG-1).

#### `test_ask_without_data_does_not_ask_the_llm`
- **Setup**: `tmp_path`, `recording_provider`
- **Input**: `RagPipeline(empty, provider)`
```python
provider = recording_provider()
provider.failure = AssertionError("the LLM must not be asked")
empty = Index(Storage(str(tmp_path)))
pipeline = RagPipeline(empty, provider)

assert pipeline.ask("anything") == {"answer": DEFAULT_NO_ANSWER, "sources": []}
assert ask("anything", empty, provider) == {"answer": DEFAULT_NO_ANSWER, "sources": []}
assert provider.prompts == []
```
- **Sufficiency**: An empty index gives the no-data text and no source, and the LLM is never called — through the pipeline and through the function (RAG-3).

#### `test_ask_no_data_text_is_configurable`
- **Setup**: `tmp_path`, `recording_provider`
- **Input**: `RagPipeline(Index(Storage(str(tmp_path))), provider, no_answer_text="No documents yet")`
```python
provider = recording_provider()
pipeline = RagPipeline(Index(Storage(str(tmp_path))), provider, no_answer_text="No documents yet")

assert pipeline.ask("anything") == {"answer": "No documents yet", "sources": []}
```
- **Sufficiency**: The no-data text of the pipeline is the one given (RAG-4).

#### `test_default_template_has_its_four_parts`
- **Setup**: the shared fixtures only
- **Input**: the constant `DEFAULT_PROMPT_TEMPLATE`
```python
template = DEFAULT_PROMPT_TEMPLATE

assert template.startswith(
    "Используй следующий контекст, чтобы ответить на вопрос:\n<context>\n{context}\n</context>\n\n"
)
assert "Вопрос:\n<question>\n{query}\n</question>\n\n" in template
assert template.count("{fallback}") == 1
assert template.rstrip().endswith("Отвечай на языке вопроса.")
assert "```" not in template
```
- **Sufficiency**: The default template has the four parts of the practice in their order and no backtick fence.

#### `test_default_no_answer_is_the_phrase_of_today`
- **Setup**: the shared fixtures only
- **Input**: the constant `DEFAULT_NO_ANSWER`
```python
assert DEFAULT_NO_ANSWER == "Недостаточно данных для ответа на данный вопрос"
```
- **Sufficiency**: The default no-data text is the phrase of the current prompt.

#### Cell group: `sententia/app`

##### File: `tests/app/test_models.py`

#### `test_mcp_server_info_defaults`
- **Setup**: the shared fixtures only
- **Input**: `McpServerInfo()`
```python
info = McpServerInfo()

assert info.model_dump() == {"title": "", "instructions": "", "website_url": "", "version": "", "icons": None}
```
- **Sufficiency**: Every field is empty or `None` by default — an empty value is what the container does not pass to a client.

#### `test_mcp_server_info_keeps_what_is_set`
- **Setup**: the shared fixtures only
- **Input**: `McpServerInfo(title="Sententia", version="1.2.3", icons=["https://example.com/i.png"])`
```python
info = McpServerInfo(title="Sententia", version="1.2.3", icons=["https://example.com/i.png"])

assert (info.title, info.version, info.icons) == ("Sententia", "1.2.3", ["https://example.com/i.png"])
assert info.website_url == ""
```
- **Sufficiency**: The values given are kept as they are.

##### File: `tests/app/test_periodic.py`

#### `test_periodic_job_first_run_is_one_interval_after_the_start`
- **Setup**: `tick`
- **Input**: `PeriodicJob(tick, 0.05)`
```python
job = PeriodicJob(tick, 0.05)
started = time.monotonic()

job.start()
time.sleep(0.13)
job.stop()

assert len(tick.times) == 2
assert tick.times[0] - started >= 0.05
assert tick.times[1] - tick.times[0] >= 0.05
```
- **Sufficiency**: No run before one interval and no run before the previous one plus an interval (IDX-11).

##### File: `tests/app/test_app.py`

#### `test_app_facade_exports`
- **Setup**: the shared fixtures only
- **Input**: the module of the facade — its `__all__`
```python
import sententia.app as facade  # noqa: PLC0415

assert set(facade.__all__) == {"McpServerInfo", "SententiaApp"}
```
- **Sufficiency**: The facade gives the container and its model.

#### `test_app_constructor_defaults`
- **Setup**: the shared fixtures only
- **Input**: the constructor itself — its signature
```python
parameters = list(inspect.signature(SententiaApp.__init__).parameters.items())[1:]

assert [(name, parameter.default) for name, parameter in parameters] == [
    ("mcp_path", "/mcp"),
    ("mcp_json_response", True),
    ("mcp_stateless_http", True),
    ("server_info", None),
    ("periodic_job", None),
    ("job_interval", 0),
    ("health_source", None),
]
```
- **Sufficiency**: Pins the seven parameters of the container with their defaults — the library use without parameters depends on them.

#### `test_app_has_its_operations`
- **Setup**: the shared fixtures only
- **Input**: the class itself
```python
for name in ("add_rest_resource", "add_mcp_tool", "build_mcp_server", "run", "health"):
    assert callable(getattr(SententiaApp, name))
```
- **Sufficiency**: The five operations of the contract exist.

#### `test_add_rest_resource_registers_the_overridden_methods_only`
- **Setup**: the shared fixtures only
- **Input**: `SententiaApp()`
```python
app = SententiaApp()
app.add_rest_resource(Echo())

routes = [(route.path, route.methods) for route in app._app.routes if hasattr(route, "methods")]

assert ("/echo", {"POST"}) in routes
assert ("/echo", {"GET"}) not in routes
```
- **Sufficiency**: Only the methods a resource overrides become routes — the code of today, kept.

#### `test_rest_endpoints_answer_through_http`
- **Setup**: `rest_app`
- **Input**: three HTTP requests to the application of the container and one for a missing file
```python
rest_app._register_health_route()
with TestClient(rest_app._app) as client:
    search = client.post("/search", json={"query": "authorization", "top": 1})
    ask = client.post("/ask", json={"query": "authorization"})
    files = client.get("/files/docs/setup.md")
    missing = client.get("/files/missing.md")

assert (search.status_code, [item["source"] for item in search.json()["results"]]) == (200, ["auth.md"])
assert (ask.status_code, ask.json()) == (200, {"answer": "the answer", "sources": ["auth.md", "docs/setup.md"]})
assert files.json() == {"text": "# Setup\n\nInstall the service with pip.", "source": "docs/setup.md"}
assert (missing.status_code, missing.json()) == (404, {"detail": "File not found: missing.md"})
```
- **Sufficiency**: The three REST endpoints answer over HTTP with the formats of today and 404 for a missing file.

#### `test_health_route_is_registered_once`
- **Setup**: the shared fixtures only
- **Input**: `SententiaApp()`
```python
app = SententiaApp()

app._register_health_route()
app._register_health_route()

assert [route.path for route in app._app.routes if getattr(route, "path", None) == "/health"] == ["/health"]
```
- **Sufficiency**: Two calls do not give two health routes.

#### `test_health_reports_the_source`
- **Setup**: `knowledge_base`, `tmp_path`
- **Input**: `SententiaApp(health_source=index.health)`
```python
index = Index(Storage(str(tmp_path)))
app = SententiaApp(health_source=index.health)
app._register_health_route()

with TestClient(app._app) as client:
    response = client.get("/health")

body = response.json()
assert response.status_code == 200
assert set(body) == {"status", "last_save_error", "chunks", "stale", "checked_at"}
assert (body["status"], body["last_save_error"], body["chunks"], body["stale"]) == ("ok", None, 2, False)
```
- **Sufficiency**: The report of the source is the body — its five keys and the facts of the index.

#### `test_health_handler_is_asynchronous`
- **Setup**: the shared fixtures only
- **Input**: the method `health` itself
```python
assert inspect.iscoroutinefunction(SententiaApp.health)
```
- **Sufficiency**: The handler must be a coroutine: only then does it run on the event loop and never wait for a worker thread (D25).

#### `test_build_mcp_server_lists_tools_with_titles_and_hints`
- **Setup**: `mcp_app`
- **Input**: `build_mcp_server()` of the container with three tools
```python
tools = listed(mcp_app.build_mcp_server())
hints = {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}

assert {name: tool.title for name, tool in tools.items()} == {
    "search": "search",
    "ask": "ask",
    "files": "files",
}
assert {
    name: tool.annotations.model_dump(by_alias=True, exclude_none=True) for name, tool in tools.items()
} == {
    "search": hints,
    "ask": hints,
    "files": hints,
}
assert {name: sorted(tool.input_schema["properties"]) for name, tool in tools.items()} == {
    "search": ["query", "top"],
    "ask": ["query", "top"],
    "files": ["path"],
}
```
- **Sufficiency**: `tools/list` carries the name, the title equal to the name, the three hints and the parameters of every tool (MCP-7).

#### `test_build_mcp_server_carries_the_metadata`
- **Setup**: `mcp_app`
- **Input**: `build_mcp_server()` of the container with full server metadata
```python
info, instructions = connect_legacy(mcp_app.build_mcp_server())

assert info.model_dump(by_alias=True, exclude_none=True) == {
    "name": "Sententia",
    "title": SERVER_INFO.title,
    "version": SERVER_INFO.version,
    "websiteUrl": SERVER_INFO.website_url,
    "icons": [{"src": "https://example.com/icon.png"}],
}
assert instructions == SERVER_INFO.instructions
```
- **Sufficiency**: `initialize` carries the title, the instructions, the website URL, the version and the icons (MCP-4).

#### `test_build_mcp_server_configures_no_logging`
- **Setup**: `mcp_app`, `monkeypatch`
- **Input**: `build_mcp_server()` while `logging.basicConfig` is watched
```python
calls: list[dict[str, Any]] = []
monkeypatch.setattr(logging, "basicConfig", lambda *_args, **kwargs: calls.append(kwargs))

mcp_app.build_mcp_server()

assert calls == []
```
- **Sufficiency**: The SDK is created with `log_level=None`: it calls no `basicConfig`, so the logging of the process stays with the service or the host (D31).

#### `test_mcp_tools_answer_through_the_client`
- **Setup**: `mcp_app`
- **Input**: four calls through the client of the SDK
```python
server = mcp_app.build_mcp_server()

search = call(server, "search", {"query": "authorization", "top": 1})
many = call(server, "search", {"query": "authorization"})
ask = call(server, "ask", {"query": "authorization"})
files = call(server, "files", {"path": "docs/setup.md"})

assert search.is_error is False
assert json.loads(search.content[0].text)["source"] == "auth.md"
assert search.structured_content == {
    "result": [
        {
            "text": "Auth\n\nAuthorization uses OAuth two.",
            "source": "auth.md",
            "score": pytest.approx(0.75, abs=0.01),
        }
    ]
}
assert len(many.content) == 2
assert json.loads(ask.content[0].text) == {"answer": "the answer", "sources": ["auth.md", "docs/setup.md"]}
assert json.loads(files.content[0].text) == {
    "text": "# Setup\n\nInstall the service with pip.",
    "source": "docs/setup.md",
}
```
- **Sufficiency**: The three tools answer through the client of the SDK — compact JSON text and structured content, `search` wrapped as `result` (D27).

#### `test_health_route_next_to_the_mcp_endpoint`
- **Setup**: `mcp_app`
- **Input**: `GET /health` on the application of the SDK
```python
server = mcp_app.build_mcp_server()
application = server.streamable_http_app(streamable_http_path="/mcp", json_response=True, stateless_http=True)

with TestClient(application) as client:
    response = client.get("/health")

assert (response.status_code, response.json()["status"]) == (200, "ok")
```
- **Sufficiency**: The health route answers next to the MCP endpoint in the application of the SDK (OPS-1).

#### `test_run_starts_the_rest_server_without_uvicorn_logging`
- **Setup**: `rest_app`, `monkeypatch`
- **Input**: `run(host='127.0.0.1', port=9000)` with the call to uvicorn intercepted
```python
calls: list[tuple[Any, dict[str, Any]]] = []
monkeypatch.setattr(UVICORN_RUN, lambda app, **kwargs: calls.append((app, kwargs)))

rest_app.run(host="127.0.0.1", port=9000)

((application, kwargs),) = calls
assert application is rest_app._app
assert kwargs == {"host": "127.0.0.1", "port": 9000, "log_config": None, "access_log": False}
assert [getattr(route, "path", None) for route in rest_app._app.routes if getattr(route, "path", None)] == [
    "/openapi.json",
    "/docs",
    "/docs/oauth2-redirect",
    "/redoc",
    "/search",
    "/ask",
    "/files/{path:path}",
    "/health",
]
```
- **Sufficiency**: uvicorn gets no logging configuration and writes no access line, and the health route is registered before the start (LOG-3).

#### `test_run_passes_transport_settings_to_the_mcp_server` (2 cases)
- **Setup**: `tmp_path`, `monkeypatch`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize(
    ("parameters", "expected"),
    [
        ({}, {"streamable_http_path": "/mcp", "json_response": True, "stateless_http": True}),
        (
            {"mcp_path": "/protocol", "mcp_json_response": False, "mcp_stateless_http": False},
            {"streamable_http_path": "/protocol", "json_response": False, "stateless_http": False},
        ),
    ],
)
def test_run_passes_transport_settings_to_the_mcp_server(self, tmp_path, monkeypatch, parameters, expected) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(MCPServer, "run", lambda _self, **kwargs: calls.append(kwargs))
    app = SententiaApp(**parameters)
    app.add_mcp_tool(FilesTool(Storage(str(tmp_path))))

    app.run(host="127.0.0.1", port=9000)

    assert calls == [{"transport": "streamable-http", "host": "127.0.0.1", "port": 9000, **expected}]
```
- **Sufficiency**: The path, the JSON switch and the stateless switch of the container are passed to the server when it starts, with the host and the port (MCP-3).

#### `test_run_starts_and_stops_the_periodic_job`
- **Setup**: `monkeypatch`
- **Input**: `SententiaApp(periodic_job=lambda: runs.append(1), job_interval=0.02)`
```python
runs: list[int] = []
seen: list[int] = []

def serve(app, **kwargs) -> None:
    time.sleep(0.13)
    seen.append(len(job_threads()))

monkeypatch.setattr(UVICORN_RUN, serve)
app = SententiaApp(periodic_job=lambda: runs.append(1), job_interval=0.02)

app.run()

assert len(runs) >= 2
assert seen == [1]
time.sleep(0.06)
count = len(runs)
time.sleep(0.05)
assert len(runs) == count
assert job_threads() == []
```
- **Sufficiency**: The job runs while the server runs, on one thread, and never after the stop (IDX-11).

#### `test_run_writes_started_and_stopped_records`
- **Setup**: `monkeypatch`, `caplog`
- **Input**: `SententiaApp().run(host="127.0.0.1", port=9000)`
```python
caplog.set_level(logging.INFO)
monkeypatch.setattr(UVICORN_RUN, lambda _app, **_kwargs: None)

SententiaApp().run(host="127.0.0.1", port=9000)

records = [record for record in caplog.records if record.name == "sententia.app.app"]
assert [(record.message, record.mode) for record in records] == [
    ("server started", "rest"),
    ("server stopped", "rest"),
]
assert (records[0].host, records[0].port) == ("127.0.0.1", 9000)
```
- **Sufficiency**: The start and the stop of the server are one record each with the mode, the host and the port (LOG-2).

#### Cell group: `sententia/api/search, sententia/api/files, sententia/api/ask`

##### File: `tests/api/search/test_models.py`

#### `test_search_request_defaults`
- **Setup**: the shared fixtures only
- **Input**: `SearchRequest()`
```python
request = SearchRequest()

assert request.model_dump() == {"query": "", "top": 10}
```
- **Sufficiency**: The request of `/search` keeps its defaults of today.

#### `test_search_result_item_defaults`
- **Setup**: the shared fixtures only
- **Input**: `SearchResultItem().model_dump()`
```python
assert SearchResultItem().model_dump() == {"text": "", "source": "", "score": 0.0}
```
- **Sufficiency**: One result keeps its three empty defaults.

#### `test_search_response_defaults_to_an_empty_list`
- **Setup**: the shared fixtures only
- **Input**: `SearchResponse()`
```python
assert SearchResponse().results == []
```
- **Sufficiency**: A response without results holds an empty list, never `None`.

##### File: `tests/api/search/test_search.py`

#### `test_search_resource_is_a_rest_resource_at_search`
- **Setup**: `index`
- **Input**: `SearchResource(index)`
```python
resource = SearchResource(index)

assert isinstance(resource, RESTResource)
assert resource.url_rule == "/search"
```
- **Sufficiency**: The resource is a `RESTResource` at `/search`.

#### `test_search_resource_post_returns_the_results`
- **Setup**: `index`
- **Input**: `SearchResource(index)`
```python
resource = SearchResource(index)

response = resource.post(SearchRequest(query="authorization", top=1))

assert response.model_dump() == {
    "results": [
        {
            "text": "Auth\n\nAuthorization uses OAuth two.",
            "source": "auth.md",
            "score": response.results[0].score,
        }
    ]
}
assert response.results[0].score > 0.7
```
- **Sufficiency**: The chunks of the index come back as the response model.

#### `test_search_resource_passes_the_query_as_it_is`
- **Setup**: `index`, `fake_embedder`
- **Input**: `SearchResource(index).post(SearchRequest(query="authorization"))`
```python
fake_embedder.batches.clear()

SearchResource(index).post(SearchRequest(query="authorization"))

assert fake_embedder.batches == [["query: authorization"]]
```
- **Sufficiency**: The adapter changes nothing in the query — the index puts its prefix.

#### `test_search_resource_writes_the_request_records`
- **Setup**: `index`, `request_log`
- **Input**: `SearchResource(index)`
```python
resource = SearchResource(index)

response = resource.post(SearchRequest(query="authorization", top=1))

completed, details = request_log()
assert completed[:2] == ("INFO", "request completed")
assert completed[2] == {"operation": "search", "top": 1, "results": 1}
assert details[:2] == ("DEBUG", "request details")
assert details[2] == {
    "operation": "search",
    "query": "authorization",
    "best_score": response.results[0].score,
    "response": response.model_dump(mode="json"),
}
```
- **Sufficiency**: Pins both records of a search: the numbers asked for and found at INFO, the query, the best score and the response at DEBUG (LOG-2).

##### File: `tests/api/files/test_models.py`

#### `test_file_response_defaults`
- **Setup**: the shared fixtures only
- **Input**: `FileResponse().model_dump()`
```python
assert FileResponse().model_dump() == {"text": "", "source": ""}
```
- **Sufficiency**: The response of the file endpoint keeps its two empty defaults.

##### File: `tests/api/files/test_files.py`

#### `test_files_resource_is_a_rest_resource_for_the_files`
- **Setup**: `resource`
- **Input**: `FilesResource` over a storage
```python
assert isinstance(resource, RESTResource)
assert resource.url_rule == "/files/{path:path}"
```
- **Sufficiency**: The resource is a `RESTResource` at the route with the path.

#### `test_files_resource_get_returns_the_file`
- **Setup**: `resource`
- **Input**: `resource.get("docs/setup.md")`
```python
response = resource.get("docs/setup.md")

assert response.model_dump() == {"text": "# Setup\n\nInstall the service with pip.", "source": "docs/setup.md"}
```
- **Sufficiency**: The text and the source path of the file come back as the response model.

#### `test_files_resource_writes_the_request_records`
- **Setup**: `resource`, `request_log`
- **Input**: `resource.get("docs/setup.md")`
```python
response = resource.get("docs/setup.md")

completed, details = request_log()
assert completed[:2] == ("INFO", "request completed")
assert completed[2] == {"operation": "files", "path": "docs/setup.md", "results": 1}
assert details[:2] == ("DEBUG", "request details")
assert details[2] == {"operation": "files", "response": response.model_dump(mode="json")}
```
- **Sufficiency**: Pins both records of a file request — the path and one result at INFO, the response at DEBUG.

#### Cell group: `sententia/mcp/search, sententia/mcp/files, sententia/mcp/ask`

##### File: `tests/mcp/search/test_models.py`

#### `test_search_tool_result_defaults`
- **Setup**: the shared fixtures only
- **Input**: `SearchToolResult().model_dump()`
```python
assert SearchToolResult().model_dump() == {"text": "", "source": "", "score": 0.0}
```
- **Sufficiency**: One result of the tool keeps its three empty defaults.

##### File: `tests/mcp/search/test_search.py`

#### `test_search_tool_metadata`
- **Setup**: the shared fixtures only
- **Input**: `SearchTool(None)`
```python
tool = SearchTool(None)

assert isinstance(tool, MCPTool)
assert tool.name == "search"
assert tool.title == "search"
assert tool.description == "Search for relevant documents in the knowledge base"
assert tool.annotations == ToolHints()
```
- **Sufficiency**: The tool has its name, the title equal to it, its description and the default hints.

#### `test_search_tool_execute_returns_the_results`
- **Setup**: `index`
- **Input**: `SearchTool(index).execute("authorization", 1)`
```python
results = SearchTool(index).execute("authorization", 1)

assert [type(result) for result in results] == [SearchToolResult]
assert results[0].source == "auth.md"
assert results[0].text == "Auth\n\nAuthorization uses OAuth two."
assert results[0].score > 0.7
```
- **Sufficiency**: The chunks come back as result models of the tool.

#### `test_search_tool_uses_top_ten_by_default`
- **Setup**: `index`
- **Input**: `SearchTool(index).execute("authorization")`
```python
assert len(SearchTool(index).execute("authorization")) == 2
```
- **Sufficiency**: The default number of results of the call is ten.

#### `test_search_tool_writes_the_request_records`
- **Setup**: `index`, `request_log`
- **Input**: `SearchTool(index).execute("authorization", 1)`
```python
results = SearchTool(index).execute("authorization", 1)

completed, details = request_log()
assert completed[:2] == ("INFO", "request completed")
assert completed[2] == {"operation": "search", "top": 1, "results": 1}
assert details[:2] == ("DEBUG", "request details")
assert details[2] == {
    "operation": "search",
    "query": "authorization",
    "best_score": results[0].score,
    "response": [result.model_dump(mode="json") for result in results],
}
```
- **Sufficiency**: Pins both records of a search through the tool — the same record as REST (LOG-2).

##### File: `tests/mcp/files/test_models.py`

#### `test_files_tool_result_defaults`
- **Setup**: the shared fixtures only
- **Input**: `FilesToolResult().model_dump()`
```python
assert FilesToolResult().model_dump() == {"text": "", "source": ""}
```
- **Sufficiency**: The result of the tool keeps its two empty defaults.

##### File: `tests/mcp/files/test_files.py`

#### `test_files_tool_metadata`
- **Setup**: the shared fixtures only
- **Input**: `FilesTool(None)`
```python
tool = FilesTool(None)

assert isinstance(tool, MCPTool)
assert tool.name == "files"
assert tool.title == "files"
assert tool.description == "Read file content by path"
assert tool.annotations == ToolHints()
```
- **Sufficiency**: The tool has its name, the title equal to it, its description and the default hints.

#### `test_files_tool_execute_returns_the_content`
- **Setup**: `tool`, `request_log`
- **Input**: `tool.execute("docs/setup.md")`
```python
result = tool.execute("docs/setup.md")

assert result == FilesToolResult(text="# Setup\n\nInstall the service with pip.", source="docs/setup.md")
completed, details = request_log()
assert completed[:2] == ("INFO", "request completed")
assert completed[2] == {"operation": "files", "path": "docs/setup.md", "results": 1}
assert details[2] == {"operation": "files", "response": result.model_dump(mode="json")}
```
- **Sufficiency**: The content comes back as the result model, and the record is written.

#### Cell group: `sententia/api/search, sententia/api/files, sententia/api/ask`

##### File: `tests/api/ask/test_models.py`

#### `test_ask_request_defaults`
- **Setup**: the shared fixtures only
- **Input**: `AskRequest().model_dump()`
```python
assert AskRequest().model_dump() == {"query": "", "top": None}
```
- **Sufficiency**: The request of `/ask` keeps its defaults of today — `top` is optional.

#### `test_ask_response_defaults`
- **Setup**: the shared fixtures only
- **Input**: `AskResponse().model_dump()`
```python
assert AskResponse().model_dump() == {"answer": "", "sources": []}
```
- **Sufficiency**: The response keeps an empty answer and an empty list of sources.

##### File: `tests/api/ask/test_ask.py`

#### `test_ask_resource_is_a_rest_resource_at_ask`
- **Setup**: `answering_pipeline`
- **Input**: `AskResource(pipeline)`
```python
pipeline, _ = answering_pipeline
resource = AskResource(pipeline)

assert isinstance(resource, RESTResource)
assert resource.url_rule == "/ask"
```
- **Sufficiency**: The resource is a `RESTResource` at `/ask`.

#### `test_ask_resource_post_returns_the_answer`
- **Setup**: `answering_pipeline`
- **Input**: `AskResource(pipeline).post(AskRequest(query="authorization"))`
```python
pipeline, _ = answering_pipeline

response = AskResource(pipeline).post(AskRequest(query="authorization"))

assert response.model_dump() == {"answer": "the answer", "sources": ["auth.md", "docs/setup.md"]}
```
- **Sufficiency**: The answer and the sources of the pipeline come back as the response model.

#### `test_ask_resource_passes_the_top_of_the_request`
- **Setup**: `answering_pipeline`
- **Input**: `AskResource(pipeline).post(AskRequest(query="authorization", top=1))`
```python
pipeline, provider = answering_pipeline

AskResource(pipeline).post(AskRequest(query="authorization", top=1))

assert provider.prompts == [PROMPT_OF_ONE_CHUNK]
```
- **Sufficiency**: The number of the request reaches the pipeline — the prompt holds that many chunks.

#### `test_ask_resource_without_data_is_a_regular_answer`
- **Setup**: `tmp_path`, `recording_provider`
- **Input**: `AskResource(RagPipeline(Index(Storage(str(tmp_path))), provider))`
```python
from sententia.index import Index  # noqa: PLC0415

provider = recording_provider()
provider.failure = AssertionError("the LLM must not be asked")
resource = AskResource(RagPipeline(Index(Storage(str(tmp_path))), provider))

response = resource.post(AskRequest(query="anything"))

assert response.model_dump() == {"answer": "Недостаточно данных для ответа на данный вопрос", "sources": []}
assert provider.prompts == []
```
- **Sufficiency**: A question without data is a regular answer with the no-data text and no source; the LLM is not asked (RAG-3).

#### `test_ask_resource_writes_the_request_records`
- **Setup**: `answering_pipeline`, `request_log`
- **Input**: `AskResource(pipeline).post(AskRequest(query="authorization"))`
```python
pipeline, _ = answering_pipeline

response = AskResource(pipeline).post(AskRequest(query="authorization"))

completed, details = request_log()
assert completed[:2] == ("INFO", "request completed")
assert completed[2] == {"operation": "ask", "top": None, "results": 2}
assert details[:2] == ("DEBUG", "request details")
assert details[2] == {"operation": "ask", "query": "authorization", "response": response.model_dump(mode="json")}
```
- **Sufficiency**: Pins both records of a question — the number asked for and the number of sources at INFO, the question and the response at DEBUG.

#### Cell group: `sententia/mcp/search, sententia/mcp/files, sententia/mcp/ask`

##### File: `tests/mcp/ask/test_models.py`

#### `test_ask_tool_result_defaults`
- **Setup**: the shared fixtures only
- **Input**: `AskToolResult().model_dump()`
```python
assert AskToolResult().model_dump() == {"answer": "", "sources": []}
```
- **Sufficiency**: The result of the tool keeps an empty answer and an empty list of sources.

##### File: `tests/mcp/ask/test_ask.py`

#### `test_ask_tool_metadata`
- **Setup**: the shared fixtures only
- **Input**: `AskTool(None)`
```python
tool = AskTool(None)

assert isinstance(tool, MCPTool)
assert tool.name == "ask"
assert tool.title == "ask"
assert tool.description == "Ask a question and get an answer based on indexed documents"
assert tool.annotations == ToolHints()
```
- **Sufficiency**: The tool has its name, the title equal to it, its description and the default hints.

#### `test_ask_tool_execute_returns_the_result`
- **Setup**: `answering_pipeline`, `request_log`
- **Input**: `AskTool(pipeline).execute("authorization")`
```python
pipeline, _ = answering_pipeline

result = AskTool(pipeline).execute("authorization")

assert result == AskToolResult(answer="the answer", sources=["auth.md", "docs/setup.md"])
completed, details = request_log()
assert completed[:2] == ("INFO", "request completed")
assert completed[2] == {"operation": "ask", "top": None, "results": 2}
assert details[2] == {"operation": "ask", "query": "authorization", "response": result.model_dump(mode="json")}
```
- **Sufficiency**: The answer and the sources come back as the result model, and the record carries `top` as `None`.

#### `test_ask_tool_passes_the_top_of_the_call`
- **Setup**: `answering_pipeline`, `request_log`
- **Input**: `AskTool(pipeline).execute("authorization", 1)`
```python
pipeline, _ = answering_pipeline

result = AskTool(pipeline).execute("authorization", 1)

assert result.sources == ["auth.md"]
completed, _ = request_log()
assert completed[2] == {"operation": "ask", "top": 1, "results": 1}
```
- **Sufficiency**: The number of the call reaches the pipeline and the record.

#### `test_ask_tool_without_data_is_a_regular_result`
- **Setup**: `tmp_path`, `recording_provider`
- **Input**: `AskTool(RagPipeline(Index(Storage(str(tmp_path))), provider)).execute("anything")`
```python
from sententia.index import Index  # noqa: PLC0415
from sententia.rag import RagPipeline  # noqa: PLC0415
from sententia.storage import Storage  # noqa: PLC0415

provider = recording_provider()
provider.failure = AssertionError("the LLM must not be asked")

result = AskTool(RagPipeline(Index(Storage(str(tmp_path))), provider)).execute("anything")

assert result.model_dump() == {"answer": "Недостаточно данных для ответа на данный вопрос", "sources": []}
assert provider.prompts == []
```
- **Sufficiency**: An empty index gives the no-data text as a regular result and the LLM is not asked (RAG-3).

#### Cell group: `sententia (root) and the cells together`

##### File: `tests/test_main.py`

#### `test_main_importable_with_its_signature`
- **Setup**: the shared fixtures only
- **Input**: the function `main` itself — its signature
```python
parameters = inspect.signature(main).parameters

assert list(parameters) == ["argv"]
assert parameters["argv"].default is None
```
- **Sufficiency**: The entry point keeps the signature of the contract.

#### `test_root_facade_exports_its_twenty_names`
- **Setup**: the shared fixtures only
- **Input**: the module `sententia` — its `__all__`
```python
assert sententia.__all__ == [
    "AnthropicProvider",
    "AskRequest",
    "AskResource",
    "AskResponse",
    "AskTool",
    "FileResponse",
    "FilesResource",
    "FilesTool",
    "Index",
    "MCPTool",
    "OpenaiProvider",
    "RESTResource",
    "SearchRequest",
    "SearchResource",
    "SearchResponse",
    "SearchResultItem",
    "SearchTool",
    "SententiaApp",
    "Storage",
    "ask",
]
```
- **Sufficiency**: The twenty public names of the library stay where they are exported today.

#### `test_root_facade_gives_every_name` (20 cases)
- **Setup**: the shared fixtures only
- **Input**: one name of `__all__` for each case
```python
@pytest.mark.parametrize("name", sententia.__all__)
def test_root_facade_gives_every_name(self, name) -> None:
    assert getattr(sententia, name) is not None
```
- **Sufficiency**: Every name of the facade resolves — the lazy imports still work.

#### `test_main_starts_without_arguments_from_the_environment`
- **Setup**: `service`, `assembly`, `knowledge_base`
- **Input**: `main([])`
```python
main([])

assert assembly["run"] == {"host": "0.0.0.0", "port": 8000}
container = assembly["container"]
assert (container.kwargs["mcp_path"], container.kwargs["mcp_json_response"]) == ("/mcp", True)
assert container.kwargs["mcp_stateless_http"] is True
assert container.kwargs["job_interval"] == 60
assert container.kwargs["server_info"] == McpServerInfo(
    title="Sententia",
    instructions=DEFAULT_INSTRUCTIONS,
    website_url="https://qarium.github.io/sententia/",
    version="1.2.3",
)
job, source = container.kwargs["periodic_job"], container.kwargs["health_source"]
assert isinstance(job.__self__, Index)
assert (job.__func__, source.__func__) == (Index.refresh, Index.health)
assert source.__self__ is job.__self__
```
- **Sufficiency**: The service is assembled from the environment alone: the transport defaults, the interval, the server metadata and the two bound methods of the index (success criterion 6).

#### `test_main_passes_the_settings_to_the_cells`
- **Setup**: `service`, `assembly`, `knowledge_base`
- **Input**: `main([])`
```python
service(
    INDEX_PATH="/data/index.bin",
    LLM_TOKEN="sk-secret",
    LLM_TIMEOUT="2.5",
    LLM_ATTEMPTS="5",
    LLM_MAX_TOKENS="100",
    EMBEDDER_MODEL="intfloat/multilingual-e5-small",
    CHUNK_SIZE="400",
    CHUNK_OVERLAP="40",
    PASSAGE_PREFIX="p/ ",
    QUERY_PREFIX="q/ ",
    INDEX_CODE_BLOCKS="false",
    EXCLUDE_DIR_SUFFIXES=".git, .obsidian",
    REFRESH_INTERVAL="0",
    ASK_TOP="3",
    RAG_PROMPT="Answer {query} with {context}",
    RAG_NO_ANSWER="Nothing found",
    MCP_PATH="/protocol",
    MCP_JSON_RESPONSE="false",
    MCP_STATELESS_HTTP="false",
    MCP_TITLE="Knowledge",
    MCP_ICONS="https://example.com/i.png",
    HOST="127.0.0.1",
    PORT="9000",
)
spies = assembly["spies"]

main([])

assert spies["storage"].call_args.args[1] == [".git", ".obsidian"]
index_call = spies["index"].call_args
assert index_call.args[1] == "/data/index.bin"
assert index_call.kwargs["settings"] == IndexSettings(
    embedder_model="intfloat/multilingual-e5-small",
    chunk_size=400,
    chunk_overlap=40,
    passage_prefix="p/ ",
    query_prefix="q/ ",
    index_code_blocks=False,
)
assert spies["openai"].call_args.args == ("https://api.example.com", "gpt-4", "sk-secret", 2.5, 5, 100)
assert spies["rag"].call_args.args[2:] == ("Answer {query} with {context}", "Nothing found", 3)
container = assembly["container"]
assert (container.kwargs["mcp_path"], container.kwargs["mcp_json_response"]) == ("/protocol", False)
assert container.kwargs["mcp_stateless_http"] is False
assert (container.kwargs["job_interval"], assembly["run"]) == (0, {"host": "127.0.0.1", "port": 9000})
assert (container.kwargs["server_info"].title, container.kwargs["server_info"].icons) == (
    "Knowledge",
    ["https://example.com/i.png"],
)
```
- **Sufficiency**: Every new setting reaches its cell — the storage, the index settings, the provider, the pipeline and the container (success criterion 6: every new setting takes effect).

#### `test_main_registers_three_resources_in_rest_mode`
- **Setup**: `service`, `assembly`, `knowledge_base`
- **Input**: `main([])`
```python
main([])

assert [type(resource).__name__ for resource in assembly["container"].resources] == [
    "SearchResource",
    "AskResource",
    "FilesResource",
]
assert assembly["container"].tools == []
```
- **Sufficiency**: REST mode registers the three resources and no tool.

#### `test_main_registers_three_tools_in_mcp_mode`
- **Setup**: `service`, `assembly`, `knowledge_base`
- **Input**: `main([])`
```python
service(MCP="true")

main([])

tools = assembly["container"].tools
assert [tool.name for tool in tools] == ["search", "ask", "files"]
assert [tool.title for tool in tools] == ["search", "ask", "files"]
assert assembly["container"].resources == []
```
- **Sufficiency**: MCP mode registers the three tools with their titles and no resource.

#### `test_main_uses_the_anthropic_provider_for_anthropic`
- **Setup**: `service`, `assembly`, `knowledge_base`
- **Input**: `main([])`
```python
service(LLM_PROTOCOL="anthropic", LLM_TOKEN="sk-ant")

main([])

spies = assembly["spies"]
assert spies["anthropic"].call_args.args == ("https://api.example.com", "gpt-4", "sk-ant", 30.0, 3, None)
spies["openai"].assert_not_called()
```
- **Sufficiency**: The protocol `anthropic` selects `AnthropicProvider` with the settings of the LLM.

#### `test_main_uses_the_openai_provider_for_ollama`
- **Setup**: `service`, `assembly`, `knowledge_base`
- **Input**: `main([])`
```python
service(LLM_PROTOCOL="ollama")

main([])

assembly["spies"]["anthropic"].assert_not_called()
assert assembly["spies"]["openai"].call_args.args[2] is None
```
- **Sufficiency**: The protocol `ollama` selects `OpenaiProvider` without a token.

#### `test_main_reads_the_version_from_the_package`
- **Setup**: `service`, `assembly`, `knowledge_base`, `monkeypatch`
- **Input**: `main([])`
```python
monkeypatch.setattr("sententia.__main__.version", lambda _name: "9.9.9")

main([])

assert assembly["container"].kwargs["server_info"].version == "9.9.9"
```
- **Sufficiency**: The version sent to clients is the version of the package (D26).

#### `test_main_applies_logging_before_the_first_component`
- **Setup**: `service`, `assembly`, `knowledge_base`, `monkeypatch`
- **Input**: `main([])`
```python
from sententia import observability  # noqa: PLC0415

order: list[str] = []
monkeypatch.setattr(observability, "apply_logging_config", lambda _config: order.append("logging"))
spies = assembly["spies"]
real_storage = Storage
monkeypatch.setattr(
    spies["storage"], "side_effect", lambda *args: (order.append("storage"), real_storage(*args))[1]
)

main([])

assert order == ["logging", "storage"]
```
- **Sufficiency**: The logging configuration is applied before the first component is created — the records of the start have the form of the service (LOG-2).

#### `test_main_writes_the_start_record_without_the_token`
- **Setup**: `service`, `assembly`, `knowledge_base`, `capsys`
- **Input**: `main([])`
```python
service(LLM_TOKEN="sk-secret-value", PORT="9000")

main([])

records = stderr_records(capsys)
starting = next(record for record in records if record["message"] == "service starting")
assert (starting["mode"], starting["host"], starting["port"]) == ("rest", "0.0.0.0", 9000)
assert (starting["llm_protocol"], starting["llm_model"], starting["refresh_interval"]) == (
    "openai",
    "gpt-4",
    60,
)
assert "llm_token" not in starting
assert "sk-secret-value" not in json.dumps(records)
```
- **Sufficiency**: The start record names the mode, the host, the port and the main settings; the token is in no record (LOG-2).

#### `test_main_command_line_overrides_the_environment`
- **Setup**: `service`, `assembly`, `knowledge_base`
- **Input**: `main(["--port", "9100"])`
```python
service(PORT="9000")

main(["--port", "9100"])

assert assembly["run"] == {"host": "0.0.0.0", "port": 9100}
```
- **Sufficiency**: An argument of the command line overrides the environment.

#### `test_main_directory_argument_overrides_the_setting`
- **Setup**: `service`, `assembly`, `monkeypatch`, `tmp_path`
- **Input**: `main([str(other), "--mcp"])`
```python
other = tmp_path / "other"
other.mkdir()

main([str(other), "--mcp"])

assert assembly["spies"]["storage"].call_args.args[0] == str(other)
assert len(assembly["container"].tools) == 3
```
- **Sufficiency**: The positional directory overrides the setting and the mode comes from the environment.

##### File: `tests/test_integration.py`

#### `test_rest_service_answers_search_ask_files_and_health`
- **Setup**: `rest_service`, `knowledge_base`
- **Input**: `rest_service()`
```python
application, _ = rest_service()

with TestClient(application) as client:
    search = client.post("/search", json={"query": "authorization", "top": 1})
    ask = client.post("/ask", json={"query": "authorization", "top": 1})
    files = client.get("/files/docs/setup.md")
    health = client.get("/health")

assert search.status_code == 200
assert [(item["text"], item["source"]) for item in search.json()["results"]] == [(AUTH, "auth.md")]
assert search.json()["results"][0]["score"] == pytest.approx(0.75, abs=0.01)
assert (ask.status_code, ask.json()) == (200, {"answer": "the answer", "sources": ["auth.md"]})
assert files.json() == {"text": SETUP, "source": "docs/setup.md"}
assert health.status_code == 200
assert set(health.json()) == HEALTH_KEYS
assert (health.json()["status"], health.json()["chunks"], health.json()["stale"]) == ("ok", 2, False)
```
- **Sufficiency**: End to end — environment, entry point, real index, HTTP: search, ask, files and health answer together (success criterion 9).

#### `test_rest_service_passes_host_and_port_without_uvicorn_logging`
- **Setup**: `rest_service`, `service_env`, `knowledge_base`
- **Input**: `rest_service()`
```python
service_env(HOST="127.0.0.1", PORT="9000")

_, run_arguments = rest_service()

assert run_arguments == {"host": "127.0.0.1", "port": 9000, "log_config": None, "access_log": False}
```
- **Sufficiency**: The host and the port of the settings reach uvicorn with no logging of its own.

#### `test_rest_service_logs_every_request_once`
- **Setup**: `rest_service`, `knowledge_base`, `capsys`
- **Input**: `rest_service()`
```python
application, _ = rest_service()
start_records = log_records(capsys)

with TestClient(application) as client:
    client.post("/search", json={"query": "authorization", "top": 1})
    client.post("/ask", json={"query": "authorization", "top": 1})
    client.get("/files/docs/setup.md")
    client.get("/files/missing.md")

records = log_records(capsys)
requests = [record for record in records if record["message"] in ("request completed", "request failed")]
assert [(record["message"], record["operation"], record["results"]) for record in requests] == [
    ("request completed", "search", 1),
    ("request completed", "ask", 1),
    ("request completed", "files", 1),
    ("request failed", "files", 0),
]
assert requests[-1]["error"] == "not_found"
assert all(
    record["level"] == "INFO" and "duration_ms" in record and "query" not in record for record in requests
)
assert not [record for record in records if record["level"] == "DEBUG"]
started = [record for record in start_records if record["message"] in ("service starting", "server started")]
assert [record["mode"] for record in started] == ["rest", "rest"]
```
- **Sufficiency**: Every request is one record at INFO — the same for a failed one — with no query text; nothing is written twice by an access log (LOG-2).

#### `test_configuration_and_rag_keep_the_same_defaults`
- **Setup**: `tmp_path`, `monkeypatch`
- **Input**: `SententiaConfig()`
```python
monkeypatch.setenv("SENTENTIA_DATA_DIR", str(tmp_path))
monkeypatch.setenv("SENTENTIA_LLM_PROTOCOL", "openai")
monkeypatch.setenv("SENTENTIA_LLM_URL", "https://api.example.com")
monkeypatch.setenv("SENTENTIA_LLM_MODEL", "gpt-4")

config = SententiaConfig()

assert config.rag_prompt == DEFAULT_PROMPT_TEMPLATE
assert config.rag_no_answer == DEFAULT_NO_ANSWER
assert (config.embedder_model, config.chunk_size, config.chunk_overlap) == (
    "intfloat/multilingual-e5-base",
    600,
    60,
)
```
- **Sufficiency**: The two copies of the default prompt and of the no-data text — one per cell — are equal; a difference would give the service another prompt than the library.

#### `test_index_and_storage_agree_on_the_knowledge_base`
- **Setup**: `knowledge_base`, `write`, `tmp_path`
- **Input**: `Index(Storage(str(tmp_path), [".next"]))`
```python
from sententia.index import Index  # noqa: PLC0415
from sententia.storage import Storage  # noqa: PLC0415

write("site/.next/cache.md", "# Cache")
index = Index(Storage(str(tmp_path), [".next"]))

assert [chunk["source"] for chunk in index.chunks] == ["auth.md", "docs/setup.md"]
assert index.is_stale() is False
(tmp_path / "site" / ".next" / "cache.md").write_text("# Changed", encoding="utf-8")

assert index.is_stale() is False  # a change inside an excluded directory never makes the index stale
```
- **Sufficiency**: A change inside an excluded directory never makes the index stale (STO-3).

##### File: `tests/test_mcp_integration.py`

#### `test_mcp_service_passes_transport_settings_host_and_port`
- **Setup**: `mcp_service`, `service_env`, `knowledge_base`
- **Input**: `mcp_service()`
```python
service_env(MCP_PATH="/protocol", MCP_JSON_RESPONSE="false", PORT="9000")

_, run_arguments = mcp_service()

assert run_arguments == {
    "transport": "streamable-http",
    "host": "0.0.0.0",
    "port": 9000,
    "streamable_http_path": "/protocol",
    "json_response": False,
    "stateless_http": True,
}
```
- **Sufficiency**: The transport settings of the environment reach the server when it starts (MCP-3).

#### `test_mcp_client_sees_three_tools_with_titles_and_hints`
- **Setup**: `mcp_service`, `knowledge_base`
- **Input**: `mcp_service()`
```python
server, _ = mcp_service()

tools = listing(server)

assert [tool.name for tool in tools] == ["search", "ask", "files"]
assert [tool.title for tool in tools] == ["search", "ask", "files"]
assert [tool.annotations.model_dump(by_alias=True, exclude_none=True) for tool in tools] == [HINTS] * 3
```
- **Sufficiency**: End to end: a client sees three tools with titles and hints (success criterion 5).

#### `test_mcp_client_sees_the_server_metadata_on_initialize`
- **Setup**: `mcp_service`, `service_env`, `knowledge_base`
- **Input**: `mcp_service()`
```python
service_env(MCP_TITLE="Docs", MCP_ICONS="https://example.com/i.png")
server, _ = mcp_service()
defaults = SententiaConfig()

info, instructions = connecting(server)

assert info.model_dump(by_alias=True, exclude_none=True) == {
    "name": "Sententia",
    "title": "Docs",
    "version": "1.2.3",
    "websiteUrl": defaults.mcp_website_url,
    "icons": [{"src": "https://example.com/i.png"}],
}
assert instructions == defaults.mcp_instructions
```
- **Sufficiency**: End to end: the title and the icons of the settings and the default instructions and website reach the client on `initialize` (MCP-4, MCP-5).

#### `test_mcp_client_gets_answers`
- **Setup**: `mcp_service`, `knowledge_base`
- **Input**: `mcp_service()`
```python
server, _ = mcp_service()

search = calling(server, "search", {"query": "authorization", "top": 1})
ask = calling(server, "ask", {"query": "authorization"})
files = calling(server, "files", {"path": "docs/setup.md"})

assert search.is_error is False
assert search.structured_content == {
    "result": [
        {
            "text": "Auth\n\nAuthorization uses OAuth two.",
            "source": "auth.md",
            "score": pytest.approx(0.75, abs=0.01),
        }
    ]
}
assert ask.structured_content == {"answer": "the answer", "sources": ["auth.md", "docs/setup.md"]}
assert files.structured_content == {
    "text": "# Setup\n\nInstall the service with pip.",
    "source": "docs/setup.md",
}
```
- **Sufficiency**: End to end: the three tools answer a client of the SDK.

#### `test_health_next_to_the_mcp_endpoint`
- **Setup**: `mcp_service`, `knowledge_base`
- **Input**: `mcp_service()`
```python
server, _ = mcp_service()
application = server.streamable_http_app(streamable_http_path="/mcp", json_response=True, stateless_http=True)

with TestClient(application) as client:
    response = client.get("/health")

assert response.status_code == 200
assert (response.json()["status"], response.json()["chunks"]) == ("ok", 2)
```
- **Sufficiency**: End to end: health answers next to the MCP endpoint (success criterion 9).

##### File: `tests/test_main_integration.py`

#### `test_service_starts_from_an_env_file_without_arguments`
- **Setup**: `server_start`, `tmp_path`, `knowledge_base`, `capsys`
- **Input**: `main([])`
```python
(tmp_path / ".env").write_text(
    f"SENTENTIA_DATA_DIR={tmp_path}\nSENTENTIA_LLM_PROTOCOL=ollama\n"
    "SENTENTIA_LLM_URL=http://localhost:11434\nSENTENTIA_LLM_MODEL=llama3\n",
    encoding="utf-8",
)

from sententia.__main__ import main  # noqa: PLC0415

main([])

assert server_start["rest"] == {"host": "0.0.0.0", "port": 8000, "log_config": None, "access_log": False}
records = [json.loads(line) for line in capsys.readouterr().err.splitlines() if line.startswith("{")]
starting = next(record for record in records if record["message"] == "service starting")
assert starting["llm_protocol"] == "ollama"
assert starting["mode"] == "rest"
```
- **Sufficiency**: The service starts with no argument at all from the default `.env` (success criterion 6).

#### `test_service_command_line_overrides_the_env_file`
- **Setup**: `server_start`, `tmp_path`, `knowledge_base`, `capsys`
- **Input**: `main(["--env-file", path, "--port", "9100", "--llm-model", "gpt-4o"])`
```python
path = env_file(tmp_path, SENTENTIA_PORT="9000", SENTENTIA_HOST="10.0.0.2")

from sententia.__main__ import main  # noqa: PLC0415

main(["--env-file", path, "--port", "9100", "--llm-model", "gpt-4o"])

assert server_start["rest"] == {"host": "10.0.0.2", "port": 9100, "log_config": None, "access_log": False}
records = [json.loads(line) for line in capsys.readouterr().err.splitlines() if line.startswith("{")]
starting = next(record for record in records if record["message"] == "service starting")
assert starting["llm_model"] == "gpt-4o"
```
- **Sufficiency**: The command line overrides two settings of the env file and leaves the rest.

#### `test_service_starts_in_mcp_mode_from_the_env_file`
- **Setup**: `server_start`, `tmp_path`, `knowledge_base`, `capsys`
- **Input**: `main(["--env-file", path])`
```python
path = env_file(tmp_path, SENTENTIA_MCP="true", SENTENTIA_MCP_PATH="/protocol", SENTENTIA_PORT="9000")

from sententia.__main__ import main  # noqa: PLC0415

main(["--env-file", path])

assert server_start["mcp"] == {
    "transport": "streamable-http",
    "host": "0.0.0.0",
    "port": 9000,
    "streamable_http_path": "/protocol",
    "json_response": True,
    "stateless_http": True,
}
records = [json.loads(line) for line in capsys.readouterr().err.splitlines() if line.startswith("{")]
starting = next(record for record in records if record["message"] == "service starting")
assert starting["mode"] == "mcp"
```
- **Sufficiency**: MCP mode, the path of the endpoint and the port come from an env file given explicitly.

### Negative Tests

Invalid input, failures of a dependency, files that cannot be read, requests that cannot be served.

#### Cell group: `sententia/observability`

##### File: `tests/observability/test_logging_config.py`

#### `test_build_logging_config_rejects_unknown_level` (4 cases)
- **Setup**: the shared fixtures only
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("level", ["info", "WARN", "", "VERBOSE"])
def test_build_logging_config_rejects_unknown_level(self, level) -> None:
    with pytest.raises(ValueError, match="unknown log level"):
        build_logging_config(level, "json")
```
- **Sufficiency**: A level outside the five is a mistake of the caller; it must fail at the builder, not later in `dictConfig`.

#### `test_build_logging_config_rejects_unknown_format` (3 cases)
- **Setup**: the shared fixtures only
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("log_format", ["JSON", "plain", ""])
def test_build_logging_config_rejects_unknown_format(self, log_format) -> None:
    with pytest.raises(ValueError, match="unknown log format"):
        build_logging_config("INFO", log_format)
```
- **Sufficiency**: A format outside json and text must fail at the builder.

#### Cell group: `sententia/config`

##### File: `tests/config/test_config.py`

#### `test_sententia_config_reports_every_required_setting`
- **Setup**: `tmp_path`
- **Input**: `SententiaConfig()`
```python
with pytest.raises(SententiaConfigError) as info:
    SententiaConfig()

assert info.value.message.splitlines() == [
    "SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)",
    "SENTENTIA_LLM_PROTOCOL: required (not set by CLI, environment or .env)",
    "SENTENTIA_LLM_URL: required (not set by CLI, environment or .env)",
    "SENTENTIA_LLM_MODEL: required (not set by CLI, environment or .env)",
]
assert str(info.value) == info.value.message
```
- **Sufficiency**: Four missing settings give four lines in the order of the settings — the operator fixes them in one run (D18).

#### `test_sententia_config_rejects_value_outside_its_rule` (16 cases)
- **Setup**: `settings`, `monkeypatch`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize(
    ("variable", "value", "line"),
    [
        (
            "SENTENTIA_LLM_PROTOCOL",
            "gpt",
            "SENTENTIA_LLM_PROTOCOL: 'gpt' — expected one of: openai, anthropic, ollama",
        ),
        ("SENTENTIA_PORT", "70000", "SENTENTIA_PORT: 70000 — expected a number from 1 to 65535"),
        ("SENTENTIA_PORT", "abc", "SENTENTIA_PORT: abc — expected a number from 1 to 65535"),
        ("SENTENTIA_PORT", "0", "SENTENTIA_PORT: 0 — expected a number from 1 to 65535"),
        (
            "SENTENTIA_REFRESH_INTERVAL",
            "-5",
            "SENTENTIA_REFRESH_INTERVAL: -5 — expected a whole number of seconds, 0 or greater",
        ),
        ("SENTENTIA_CHUNK_SIZE", "0", "SENTENTIA_CHUNK_SIZE: 0 — expected a whole number greater than 0"),
        (
            "SENTENTIA_CHUNK_OVERLAP",
            "700",
            "SENTENTIA_CHUNK_OVERLAP: 700 — expected a value less than the chunk size",
        ),
        ("SENTENTIA_ASK_TOP", "0", "SENTENTIA_ASK_TOP: 0 — expected a whole number, 1 or greater"),
        ("SENTENTIA_LLM_MAX_TOKENS", "0", "SENTENTIA_LLM_MAX_TOKENS: 0 — expected a whole number greater than 0"),
        ("SENTENTIA_LLM_ATTEMPTS", "0", "SENTENTIA_LLM_ATTEMPTS: 0 — expected a whole number, 1 or greater"),
        ("SENTENTIA_LLM_TIMEOUT", "0", "SENTENTIA_LLM_TIMEOUT: 0 — expected a number of seconds greater than 0"),
        ("SENTENTIA_MCP", "maybe", "SENTENTIA_MCP: maybe — expected true or false"),
        ("SENTENTIA_MCP_PATH", "mcp", "SENTENTIA_MCP_PATH: mcp — expected a path that starts with /"),
        (
            "SENTENTIA_MCP_WEBSITE_URL",
            "ftp://x",
            "SENTENTIA_MCP_WEBSITE_URL: ftp://x — expected an http or https URL",
        ),
        (
            "SENTENTIA_LOG_LEVEL",
            "verbose",
            "SENTENTIA_LOG_LEVEL: 'verbose' — expected one of: DEBUG, INFO, WARNING, ERROR, CRITICAL",
        ),
        ("SENTENTIA_LOG_FORMAT", "xml", "SENTENTIA_LOG_FORMAT: 'xml' — expected one of: json, text"),
    ],
)
def test_sententia_config_rejects_value_outside_its_rule(
    self, settings, monkeypatch, variable, value, line
) -> None:
    monkeypatch.setenv(variable, value)

    with pytest.raises(SententiaConfigError) as info:
        SententiaConfig()

    assert info.value.message == line
```
- **Sufficiency**: Each table row pins one message: the variable, the value and what is expected; the text is the contract of the configuration.

#### `test_sententia_config_reports_failures_together_in_order`
- **Setup**: `settings`, `monkeypatch`
- **Input**: `SententiaConfig()`
```python
monkeypatch.setenv("SENTENTIA_LLM_PROTOCOL", "gpt")
monkeypatch.setenv("SENTENTIA_PORT", "70000")
monkeypatch.setenv("SENTENTIA_CHUNK_SIZE", "abc")
monkeypatch.setenv("SENTENTIA_CHUNK_OVERLAP", "-1")

with pytest.raises(SententiaConfigError) as info:
    SententiaConfig()

assert info.value.message.splitlines() == [
    "SENTENTIA_LLM_PROTOCOL: 'gpt' — expected one of: openai, anthropic, ollama",
    "SENTENTIA_PORT: 70000 — expected a number from 1 to 65535",
    "SENTENTIA_CHUNK_SIZE: abc — expected a whole number greater than 0",
    "SENTENTIA_CHUNK_OVERLAP: -1 — expected a whole number, 0 or greater, less than the chunk size",
]
```
- **Sufficiency**: Failures of different kinds are reported together and in the order of the settings — including a relation rule next to a field rule.

#### `test_sententia_config_rejects_missing_directory`
- **Setup**: `monkeypatch`, `tmp_path`
- **Input**: `SententiaConfig()`
```python
monkeypatch.setenv("SENTENTIA_DATA_DIR", str(tmp_path / "missing"))
monkeypatch.setenv("SENTENTIA_LLM_PROTOCOL", "openai")
monkeypatch.setenv("SENTENTIA_LLM_URL", "https://api.example.com")
monkeypatch.setenv("SENTENTIA_LLM_MODEL", "gpt-4")

with pytest.raises(SententiaConfigError) as info:
    SententiaConfig()

assert info.value.message == f"SENTENTIA_DATA_DIR: {tmp_path / 'missing'} — expected an existing directory"
```
- **Sufficiency**: A data directory that does not exist stops the start before indexing (CFG-4).

#### `test_sententia_config_requires_token_for_anthropic`
- **Setup**: `settings`, `monkeypatch`
- **Input**: `SententiaConfig()`
```python
monkeypatch.setenv("SENTENTIA_LLM_PROTOCOL", "anthropic")

with pytest.raises(SententiaConfigError) as info:
    SententiaConfig()

assert info.value.message == "SENTENTIA_LLM_TOKEN: required for anthropic — expected an API key"
```
- **Sufficiency**: The token is required for anthropic only; the absence is reported at creation, not at the first question (CFG-3).

#### `test_sententia_config_rejects_bad_icon_url`
- **Setup**: `settings`, `monkeypatch`
- **Input**: `SententiaConfig()`
```python
monkeypatch.setenv("SENTENTIA_MCP_ICONS", "https://a.example/i.png, icon.png")

with pytest.raises(SententiaConfigError) as info:
    SententiaConfig()

assert info.value.message == "SENTENTIA_MCP_ICONS: icon.png — expected http or https URLs"
```
- **Sufficiency**: One bad icon URL is named — the SDK does not validate them (D19).

#### `test_sententia_config_rejects_prompt_template` (3 cases)
- **Setup**: `settings`, `monkeypatch`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize(
    ("template", "line"),
    [
        ("Answer the question.", "SENTENTIA_RAG_PROMPT: {context} is missing — expected {context} and {query}"),
        ("{context}", "SENTENTIA_RAG_PROMPT: {query} is missing — expected {context} and {query}"),
        (
            "{context} {question}",
            "SENTENTIA_RAG_PROMPT: {question} is not a placeholder — expected {context} and {query}",
        ),
    ],
)
def test_sententia_config_rejects_prompt_template(self, settings, monkeypatch, template, line) -> None:
    monkeypatch.setenv("SENTENTIA_RAG_PROMPT", template)

    with pytest.raises(SententiaConfigError) as info:
        SententiaConfig()

    assert info.value.message == line
```
- **Sufficiency**: A template without a placeholder or with another one is a configuration error naming the placeholder (RAG-1, D13).

#### `test_sententia_config_reports_missing_env_file`
- **Setup**: `tmp_path`
- **Input**: `SententiaConfig(env_file=str(missing))`
```python
missing = tmp_path / "missing.env"

with pytest.raises(SententiaConfigError) as info:
    SententiaConfig(env_file=str(missing))

assert info.value.message.splitlines() == [
    f"{missing}: cannot be read (No such file or directory) — expected an existing, readable env file",
    "SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)",
    "SENTENTIA_LLM_PROTOCOL: required (not set by CLI, environment or .env)",
    "SENTENTIA_LLM_URL: required (not set by CLI, environment or .env)",
    "SENTENTIA_LLM_MODEL: required (not set by CLI, environment or .env)",
]
```
- **Sufficiency**: A file given explicitly but missing is one line with its path, followed by the settings that only it could supply — all in one message (D17).

#### `test_sententia_config_reports_broken_line_of_env_file`
- **Setup**: `settings`, `tmp_path`
- **Input**: `SententiaConfig(env_file=str(env_file))`
```python
env_file = tmp_path / "service.env"
env_file.write_text("SENTENTIA_PORT=7000\nthis line is broken\n", encoding="utf-8")

with pytest.raises(SententiaConfigError) as info:
    SententiaConfig(env_file=str(env_file))

assert info.value.message == f"{env_file}: line 2 cannot be parsed — expected NAME=value lines"
```
- **Sufficiency**: A line that cannot be parsed is named by the file and its number.

#### `test_sententia_config_reports_unquoted_multiline_value`
- **Setup**: `settings`, `tmp_path`
- **Input**: `SententiaConfig(env_file=str(env_file))`
```python
env_file = tmp_path / "service.env"
env_file.write_text("SENTENTIA_RAG_NO_ANSWER=line one\nline two\n", encoding="utf-8")

with pytest.raises(SententiaConfigError) as info:
    SententiaConfig(env_file=str(env_file))

assert info.value.message == f"{env_file}: line 2 cannot be parsed — expected NAME=value lines"
```
- **Sufficiency**: A value of several lines without quotes is cut to its first line and the next line is reported by number — the silent loss of a prompt is what D17 rejects.

#### `test_sententia_config_token_stays_out_of_message_and_repr`
- **Setup**: `settings`, `monkeypatch`
- **Input**: `SententiaConfig()`
```python
monkeypatch.setenv("SENTENTIA_LLM_TOKEN", "sk-secret-value")
monkeypatch.setenv("SENTENTIA_PORT", "abc")

with pytest.raises(SententiaConfigError) as info:
    SententiaConfig()

assert "sk-secret-value" not in info.value.message
monkeypatch.setenv("SENTENTIA_PORT", "8000")
assert "sk-secret-value" not in repr(SententiaConfig())
```
- **Sufficiency**: The token never appears in an error message nor in the repr of the model (CFG-6).

#### `test_sententia_config_token_of_wrong_type_is_not_shown`
- **Setup**: `settings`
- **Input**: `SententiaConfig(llm_token=1234567890)`
```python
with pytest.raises(SententiaConfigError) as info:
    SententiaConfig(llm_token=1234567890)

assert "SENTENTIA_LLM_TOKEN: invalid type — expected an API key" in info.value.message.splitlines()
assert "1234567890" not in info.value.message
```
- **Sufficiency**: A token of a wrong type is reported by type only; its value is not printed.

#### Cell group: `sententia/cli`

##### File: `tests/cli/test_cli.py`

#### `test_parse_cli_args_mistake_ends_with_code_two` (4 cases)
- **Setup**: `capsys`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize(
    "argv",
    [
        ["--nope"],
        ["--llm-protocol", "invalid"],
        ["--port", "abc"],
        ["--port"],
    ],
)
def test_parse_cli_args_mistake_ends_with_code_two(self, capsys, argv) -> None:
    with pytest.raises(SystemExit) as info:
        parse_cli_args(argv)

    assert info.value.code == 2
    assert capsys.readouterr().err.startswith("usage: sententia")
```
- **Sufficiency**: An unknown option, a wrong value, a protocol outside the allowed ones and a missing value end with code 2 — the code of the parser, kept by the contract.

#### Cell group: `sententia/endpoints`

##### File: `tests/endpoints/test_rest.py`

#### `test_rest_resource_defaults_reject_every_method`
- **Setup**: the shared fixtures only
- **Input**: `RESTResource()`
```python
resource = RESTResource()

for method in ("get", "post", "put", "delete"):
    with pytest.raises(NotImplementedError, match="Method Not Allowed"):
        getattr(resource, method)()
```
- **Sufficiency**: The base class keeps its behaviour of today — a method that is not overridden is not allowed.

#### Cell group: `sententia/storage`

##### File: `tests/storage/test_storage.py`

#### `test_storage_list_files_leaves_out_excluded_directories`
- **Setup**: `base`
- **Input**: `Storage(str(base), [".obsidian", ".next"])`
```python
storage = Storage(str(base), [".obsidian", ".next"])

assert storage.list_files() == ["docs/auth.md", "docs/sub/deep.md", "guide.md", "wiki.next.md"]
```
- **Sufficiency**: A directory whose name ends with an excluded suffix is left out with its content (STO-2).

#### `test_storage_read_file_missing_file`
- **Setup**: `base`
- **Input**: `Storage(str(base)).read_file("missing.md")`
```python
with pytest.raises(FileNotFoundError, match=r"^File not found: missing.md$"):
    Storage(str(base)).read_file("missing.md")
```
- **Sufficiency**: A missing file is not found, with the path of the call in the message — the same text the MCP client receives.

#### `test_storage_read_file_rejects_other_extension`
- **Setup**: `base`
- **Input**: `Storage(str(base)).read_file("script.py")`
```python
with pytest.raises(FileNotFoundError, match=r"^File not found: script.py$"):
    Storage(str(base)).read_file("script.py")
```
- **Sufficiency**: Only `.md` files are readable (STO-4).

#### `test_storage_read_file_rejects_path_outside_root`
- **Setup**: `base`
- **Input**: `Storage(str(base)).read_file("../outside.md")`
```python
(base.parent / "outside.md").write_text("# Outside", encoding="utf-8")

with pytest.raises(FileNotFoundError, match=r"^File not found: ../outside.md$"):
    Storage(str(base)).read_file("../outside.md")
```
- **Sufficiency**: A path that leaves the root is not found — never a `ValueError`, so REST answers 404 and MCP an expected failure.

#### `test_storage_read_file_rejects_excluded_directory`
- **Setup**: `base`
- **Input**: `Storage(str(base), [".obsidian"])`
```python
storage = Storage(str(base), [".obsidian"])

with pytest.raises(FileNotFoundError, match=r"^File not found: notes/.obsidian/workspace.md$"):
    storage.read_file("notes/.obsidian/workspace.md")
with pytest.raises(FileNotFoundError):
    storage.read_bytes("notes/.obsidian/workspace.md")
```
- **Sufficiency**: A file of an excluded directory cannot be read as text nor as bytes (STO-3).

#### `test_storage_read_file_permission_denied`
- **Setup**: `base`
- **Input**: `Storage(str(base)).read_file("locked.md")`
```python
locked = write(base, "locked.md", "# Locked")
locked.chmod(0o000)
try:
    with pytest.raises(PermissionError, match=r"^Access denied: locked.md$"):
        Storage(str(base)).read_file("locked.md")
    with pytest.raises(PermissionError, match=r"^Access denied: locked.md$"):
        Storage(str(base)).read_bytes("locked.md")
finally:
    locked.chmod(0o644)
```
- **Sufficiency**: A file that cannot be read raises `PermissionError` with `Access denied` and the path — REST 403 and the MCP text come from it.

#### `test_storage_read_file_invalid_utf8`
- **Setup**: `base`
- **Input**: `Storage(str(base)).read_file("broken.md")`
```python
(base / "broken.md").write_bytes(b"\xff\xfe not text")

with pytest.raises(UnicodeDecodeError):
    Storage(str(base)).read_file("broken.md")
assert Storage(str(base)).read_bytes("broken.md") == b"\xff\xfe not text"
```
- **Sufficiency**: Broken encoding raises the error of the decoding, and the bytes stay readable — the index keeps the file in the fingerprint.

#### Cell group: `sententia/llm/provider, sententia/llm/anthropic, sententia/llm/openai`

##### File: `tests/llm/provider/test_provider.py`

#### `test_generate_without_place_fails_at_once`
- **Setup**: `monkeypatch`, `blocking_gate`
- **Input**: `Scripted(["never requested"])`
```python
monkeypatch.setattr(Provider, "_places", threading.BoundedSemaphore(1))
blocking, release = blocking_gate
holder = blocking("http://a", "m")
results: list[str] = []
thread = threading.Thread(target=lambda: results.append(holder.generate("first")))
thread.start()
other = Scripted(["never requested"])

with pytest.raises(LLMProviderError, match=r"^LLM unavailable$") as info:
    other.generate("second")
release.set()
thread.join(5)

assert info.value.retryable is False
assert other.outcomes == ["never requested"]
assert results == ["late"]
```
- **Sufficiency**: With every place taken a request fails at once with `LLM unavailable` and never reaches the API (LLM-7, D35).

#### `test_generate_after_the_last_attempt_fails_unavailable`
- **Setup**: `scripted_http`, `no_sleep`
- **Input**: `OpenaiProvider("http://api.example.com", "gpt-4", "tok", max_attempts=3)`
```python
script = scripted_http(httpx.Response(503), httpx.Response(503), httpx.Response(503))
provider = OpenaiProvider("http://api.example.com", "gpt-4", "tok", max_attempts=3)

with pytest.raises(LLMProviderError, match=r"^LLM unavailable$") as info:
    provider.generate("hello")

assert info.value.retryable is False
assert isinstance(info.value.__cause__, LLMProviderError)
assert len(script.requests) == 3
assert no_sleep == [0.5, 1.0]
provider.close()
```
- **Sufficiency**: After the last attempt the failure is `LLM unavailable`, not repeatable, chained from the last error — what REST and MCP translate (LLM-4).

#### `test_generate_does_not_repeat_a_timeout` (2 cases)
- **Setup**: `scripted_http`, `no_sleep`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("error", [httpx.ReadTimeout, httpx.ConnectTimeout])
def test_generate_does_not_repeat_a_timeout(self, scripted_http, no_sleep, error) -> None:
    script = scripted_http(transport_error(error), ok())
    provider = OpenaiProvider("http://api.example.com", "gpt-4", "tok")

    with pytest.raises(LLMProviderError, match=r"did not answer in time") as info:
        provider.generate("hello")

    assert info.value.retryable is False
    assert len(script.requests) == 1
    assert no_sleep == []
    provider.close()
```
- **Sufficiency**: A read timeout and a connect timeout end the request after one attempt (LLM-2).

#### `test_generate_does_not_repeat_a_client_error`
- **Setup**: `scripted_http`, `no_sleep`
- **Input**: `OpenaiProvider("http://api.example.com", "gpt-4", "tok")`
```python
script = scripted_http(httpx.Response(401, text="bad key"), ok())
provider = OpenaiProvider("http://api.example.com", "gpt-4", "tok")

with pytest.raises(LLMProviderError, match=r"status 401") as info:
    provider.generate("hello")

assert info.value.retryable is False
assert len(script.requests) == 1
assert no_sleep == []
provider.close()
```
- **Sufficiency**: A 401 ends the request after one attempt.

#### `test_generate_raises_a_failure_that_is_not_repeatable_as_it_is`
- **Setup**: the shared fixtures only
- **Input**: `Scripted([failure, "never reached"])`
```python
failure = LLMProviderError("the answer of the API has an unexpected format")
provider = Scripted([failure, "never reached"])

with pytest.raises(LLMProviderError) as info:
    provider.generate("hello")

assert info.value is failure
assert provider.outcomes == ["never reached"]
```
- **Sufficiency**: A failure that is not repeatable is raised unchanged — its text says what failed.

#### `test_generate_raises_a_late_failure_that_is_not_repeatable_as_it_is`
- **Setup**: `no_sleep`
- **Input**: `Scripted([repeatable(), failure], max_attempts=3)`
```python
failure = LLMProviderError("the answer of the API has an unexpected format")
provider = Scripted([repeatable(), failure], max_attempts=3)

with pytest.raises(LLMProviderError) as info:
    provider.generate("hello")

assert info.value is failure
assert provider.outcomes == []
assert no_sleep == [0.5]
```
- **Sufficiency**: A failure that is not repeatable after a repeated one is raised as it is, not wrapped into `LLM unavailable` — the request ends with the reason of the second attempt (the edge case of the algorithm).
- **Status**: added at the design review; verified by tracing, not executed on the prototype.

#### `test_provider_rejects_values_that_break_the_rules` (4 cases)
- **Setup**: the shared fixtures only
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("kwargs", [{"timeout": 0}, {"timeout": -1}, {"max_attempts": 0}, {"max_tokens": 0}])
def test_provider_rejects_values_that_break_the_rules(self, kwargs) -> None:
    with pytest.raises(ValueError, match="must be"):
        Provider("http://api.example.com", "gpt-4", **kwargs)
```
- **Sufficiency**: A timeout, a number of attempts or a token limit that breaks the rule of the contract is rejected at creation.

##### File: `tests/llm/openai/test_provider.py`

#### `test_request_reports_status_to_repeat` (4 cases)
- **Setup**: `scripted_http`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("status", [429, 500, 502, 503])
def test_request_reports_status_to_repeat(self, scripted_http, status) -> None:
    scripted_http(httpx.Response(status, headers={"Retry-After": "3"}, text="try later"))
    instance = provider()

    with pytest.raises(LLMProviderError) as info:
        instance.request("hello", 5.0)

    assert (info.value.message, info.value.retryable, info.value.retry_after) == (
        f"the API answered with status {status}",
        True,
        3.0,
    )
    instance.close()
```
- **Sufficiency**: A 429 and every 5xx status are repeatable and carry the wait of the API (LLM-2, LLM-3).

#### `test_request_reports_client_error_without_repetition` (4 cases)
- **Setup**: `scripted_http`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("status", [400, 401, 403, 404])
def test_request_reports_client_error_without_repetition(self, scripted_http, status) -> None:
    scripted_http(httpx.Response(status, text="bad key"))
    instance = provider()

    with pytest.raises(LLMProviderError) as info:
        instance.request("hello", 5.0)

    assert (info.value.message, info.value.retryable, info.value.retry_after) == (
        f"the API answered with status {status}: bad key",
        False,
        None,
    )
    instance.close()
```
- **Sufficiency**: Every other 4xx status ends the request and its text says which status came back.

#### `test_request_reports_connection_failure_to_repeat` (4 cases)
- **Setup**: `scripted_http`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize(
    "error", [httpx.ConnectError, httpx.ReadError, httpx.WriteError, httpx.RemoteProtocolError]
)
def test_request_reports_connection_failure_to_repeat(self, scripted_http, error) -> None:
    failure = transport_error(error)
    scripted_http(failure)
    instance = provider()

    with pytest.raises(LLMProviderError) as info:
        instance.request("hello", 5.0)

    assert (info.value.message, info.value.retryable, info.value.__cause__) == (
        "the API cannot be reached",
        True,
        failure,
    )
    instance.close()
```
- **Sufficiency**: A refused, dropped or broken connection is repeatable; the original error stays the cause.

#### `test_request_reports_timeout_without_repetition` (4 cases)
- **Setup**: `scripted_http`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("error", [httpx.ConnectTimeout, httpx.ReadTimeout, httpx.WriteTimeout, httpx.PoolTimeout])
def test_request_reports_timeout_without_repetition(self, scripted_http, error) -> None:
    failure = transport_error(error)
    scripted_http(failure)
    instance = provider()

    with pytest.raises(LLMProviderError) as info:
        instance.request("hello", 5.0)

    assert (info.value.message, info.value.retryable, info.value.__cause__) == (
        "the API did not answer in time",
        False,
        failure,
    )
    instance.close()
```
- **Sufficiency**: Every kind of timeout is not repeatable and keeps its cause.

#### `test_request_reports_other_transport_failure_without_repetition` (3 cases)
- **Setup**: `scripted_http`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("error", [httpx.ProxyError, httpx.UnsupportedProtocol, httpx.LocalProtocolError])
def test_request_reports_other_transport_failure_without_repetition(self, scripted_http, error) -> None:
    scripted_http(transport_error(error))
    instance = provider()

    with pytest.raises(LLMProviderError, match="the request failed") as info:
        instance.request("hello", 5.0)

    assert info.value.retryable is False
    instance.close()
```
- **Sufficiency**: A problem of the client itself — a proxy, an unsupported scheme, a malformed request — ends the request.

#### `test_request_reports_malformed_answer` (4 cases)
- **Setup**: `scripted_http`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize(
    "body",
    [{}, {"choices": []}, {"choices": [{"message": {}}]}, {"choices": [{"message": {"content": 42}}]}],
)
def test_request_reports_malformed_answer(self, scripted_http, body) -> None:
    scripted_http(httpx.Response(200, json=body))
    instance = provider()

    with pytest.raises(LLMProviderError, match="unexpected format") as info:
        instance.request("hello", 5.0)

    assert info.value.retryable is False
    instance.close()
```
- **Sufficiency**: A 2xx answer that does not have the shape of the API is not repeatable; without this a `KeyError` would escape as an unexpected failure.

#### `test_request_reports_body_that_is_not_json`
- **Setup**: `scripted_http`
- **Input**: `provider()`
```python
scripted_http(httpx.Response(200, text="<html>gateway</html>"))
instance = provider()

with pytest.raises(LLMProviderError, match="unexpected format"):
    instance.request("hello", 5.0)

instance.close()
```
- **Sufficiency**: An HTML page behind a 200 is a failure of the provider, not a crash.

##### File: `tests/llm/anthropic/test_provider.py`

#### `test_request_without_a_token_fails`
- **Setup**: the shared fixtures only
- **Input**: `AnthropicProvider("http://api.example.com", "claude-3", None)`
```python
instance = AnthropicProvider("http://api.example.com", "claude-3", None)

with pytest.raises(LLMProviderError, match="requires an API key") as info:
    instance.request("hello", 5.0)

assert info.value.retryable is False
instance.close()
```
- **Sufficiency**: The Messages API needs a key: without one the attempt fails at once and is not repeated.

#### `test_request_reports_status_to_repeat` (3 cases)
- **Setup**: `scripted_http`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("status", [429, 500, 503])
def test_request_reports_status_to_repeat(self, scripted_http, status) -> None:
    scripted_http(httpx.Response(status, headers={"Retry-After": "3"}))
    instance = provider()

    with pytest.raises(LLMProviderError) as info:
        instance.request("hello", 5.0)

    assert (info.value.message, info.value.retryable, info.value.retry_after) == (
        f"the API answered with status {status}",
        True,
        3.0,
    )
    instance.close()
```
- **Sufficiency**: A 429 and every 5xx status are repeatable and carry the wait of the API (LLM-2, LLM-3).

#### `test_request_reports_client_error_without_repetition` (3 cases)
- **Setup**: `scripted_http`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("status", [400, 401, 404])
def test_request_reports_client_error_without_repetition(self, scripted_http, status) -> None:
    scripted_http(httpx.Response(status, text="invalid request"))
    instance = provider()

    with pytest.raises(LLMProviderError) as info:
        instance.request("hello", 5.0)

    assert (info.value.message, info.value.retryable) == (
        f"the API answered with status {status}: invalid request",
        False,
    )
    instance.close()
```
- **Sufficiency**: Every other 4xx status ends the request and its text says which status came back.

#### `test_request_reports_connection_failure_to_repeat` (3 cases)
- **Setup**: `scripted_http`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("error", [httpx.ConnectError, httpx.ReadError, httpx.RemoteProtocolError])
def test_request_reports_connection_failure_to_repeat(self, scripted_http, error) -> None:
    scripted_http(transport_error(error))
    instance = provider()

    with pytest.raises(LLMProviderError) as info:
        instance.request("hello", 5.0)

    assert (info.value.message, info.value.retryable) == ("the API cannot be reached", True)
    instance.close()
```
- **Sufficiency**: A refused, dropped or broken connection is repeatable; the original error stays the cause.

#### `test_request_reports_timeout_without_repetition` (2 cases)
- **Setup**: `scripted_http`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("error", [httpx.ConnectTimeout, httpx.ReadTimeout])
def test_request_reports_timeout_without_repetition(self, scripted_http, error) -> None:
    scripted_http(transport_error(error))
    instance = provider()

    with pytest.raises(LLMProviderError) as info:
        instance.request("hello", 5.0)

    assert (info.value.message, info.value.retryable) == ("the API did not answer in time", False)
    instance.close()
```
- **Sufficiency**: Every kind of timeout is not repeatable and keeps its cause.

#### `test_request_reports_malformed_answer` (4 cases)
- **Setup**: `scripted_http`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("body", [{}, {"content": []}, {"content": [{"type": "text"}]}, {"content": [42]}])
def test_request_reports_malformed_answer(self, scripted_http, body) -> None:
    scripted_http(httpx.Response(200, json=body))
    instance = provider()

    with pytest.raises(LLMProviderError, match="unexpected format"):
        instance.request("hello", 5.0)

    instance.close()
```
- **Sufficiency**: A 2xx answer that does not have the shape of the API is not repeatable; without this a `KeyError` would escape as an unexpected failure.

#### Cell group: `sententia/index`

##### File: `tests/index/test_settings.py`

#### `test_index_settings_reject_values_that_break_the_rules` (4 cases)
- **Setup**: the shared fixtures only
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize(
    "kwargs",
    [{"chunk_size": 0}, {"chunk_size": -5}, {"chunk_overlap": -1}, {"chunk_overlap": 600}],
)
def test_index_settings_reject_values_that_break_the_rules(kwargs) -> None:
    with pytest.raises(ValidationError):
        IndexSettings(**kwargs)
```
- **Sufficiency**: A size that is not positive, a negative overlap or an overlap that is not below the size is rejected at creation.

##### File: `tests/index/test_indexer.py`

#### `test_index_rejects_empty_index_path`
- **Setup**: `tmp_path`
- **Input**: `Index(Storage(str(tmp_path)), "")`
```python
with pytest.raises(ValueError, match="non-empty string or None"):
    Index(Storage(str(tmp_path)), "")
```
- **Sufficiency**: An empty path is neither the in-memory mode nor a file — the value of today's error is kept.

#### `test_index_rebuilds_when_persisted_file_is_unusable` (4 cases)
- **Setup**: `knowledge_base`, `tmp_path`, `caplog`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("kind", ["garbage", "truncated", "old-format", "no-vectors"])
def test_index_rebuilds_when_persisted_file_is_unusable(self, knowledge_base, tmp_path, caplog, kind) -> None:
    path = tmp_path / "index.bin"
    Index(Storage(str(tmp_path)), str(path))
    damage(path, kind)
    caplog.set_level(logging.INFO)
    caplog.clear()

    index = Index(Storage(str(tmp_path)), str(path))

    assert ("INFO", "index built") in events(caplog)
    assert len(index.chunks) == 2
    assert Index(Storage(str(tmp_path)), str(path)).is_stale() is False  # the file was replaced by a complete one
```
- **Sufficiency**: Garbage, a truncated archive, an old format or a missing entry is not read: the index is built and the file replaced by a complete one (IDX-2).

#### `test_index_fails_when_model_cannot_be_loaded`
- **Setup**: `knowledge_base`, `tmp_path`
- **Input**: `Index(Storage(str(tmp_path)), settings=IndexSettings(embedder_model="missing/nope"))`
```python
with pytest.raises(IndexBuildError) as info:
    Index(Storage(str(tmp_path)), settings=IndexSettings(embedder_model="missing/nope"))

assert info.value.message == (
    "embedding model 'missing/nope' cannot be loaded — check the name, the network access or the local path"
)
assert isinstance(info.value.__cause__, OSError)
```
- **Sufficiency**: A model that cannot be loaded stops the creation with an error that names the model (CFG-9).

#### `test_index_fails_when_first_build_fails`
- **Setup**: `knowledge_base`, `tmp_path`, `fake_embedder`
- **Input**: `Index(Storage(str(tmp_path)), str(path))`
```python
path = tmp_path / "index.bin"
fake_embedder.failing = True

with pytest.raises(IndexBuildError) as info:
    Index(Storage(str(tmp_path)), str(path))

assert info.value.message == "the index cannot be built: encode failed"
assert not path.exists()
assert list(tmp_path.rglob("*.tmp")) == []
```
- **Sufficiency**: Without a usable index a failed first build is `IndexBuildError`, and no file or temporary file is left (D8).

#### `test_index_starts_on_stale_index_when_rebuild_fails`
- **Setup**: `knowledge_base`, `tmp_path`, `fake_embedder`, `caplog`
- **Input**: `Index(Storage(str(tmp_path)), path)`
```python
path = str(tmp_path / "index.bin")
Index(Storage(str(tmp_path)), path)
(tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")
caplog.set_level(logging.INFO)
caplog.clear()
fake_embedder.failing = True

index = Index(Storage(str(tmp_path)), path)
fake_embedder.failing = False

(error,) = [record for record in caplog.records if record.levelname == "ERROR"]
assert error.message == "index rebuild failed; the stale index stays in use"
assert index.health()["stale"] is True
assert AUTH_TEXT in texts(index)
assert [item["source"] for item in index.search("authorization")] == ["auth.md", "docs/setup.md"]
```
- **Sufficiency**: With a usable stale index a failed rebuild is logged at ERROR and the service starts on the stale index (D8).

#### `test_index_starts_degraded_when_save_fails`
- **Setup**: `knowledge_base`, `tmp_path`, `failing_save`, `fake_embedder`
- **Input**: `Index(Storage(str(tmp_path)), str(path))`
```python
path = tmp_path / "index.bin"
failing_save()

index = Index(Storage(str(tmp_path)), str(path))

assert index.health() == {
    "status": "degraded",
    "last_save_error": "disk full",
    "chunks": 2,
    "stale": False,
    "checked_at": index.health()["checked_at"],
}
assert not path.exists()
assert len(fake_embedder.batches) == 1
assert index.search("authorization")[0]["source"] == "auth.md"
```
- **Sufficiency**: A failed save at the start does not stop it: the index in use answers and `health()` reports `degraded` with the text of the error (IDX-4).

#### `test_refresh_raises_when_build_fails`
- **Setup**: `index`, `write`, `fake_embedder`, `caplog`
- **Input**: `index.refresh()`
```python
caplog.set_level(logging.ERROR)
write("auth.md", CHANGED)
fake_embedder.failing = True

with pytest.raises(RuntimeError, match="encode failed"):
    index.refresh()

(record,) = caplog.records
assert record.message == "index rebuild failed; the index in use stays untouched"
assert AUTH_TEXT in texts(index)
```
- **Sufficiency**: A failed build is logged at ERROR, raised, and leaves the index in use untouched (D7).

#### `test_refresh_raises_after_publication_when_save_fails`
- **Setup**: `knowledge_base`, `tmp_path`, `failing_save`, `monkeypatch`
- **Input**: `Index(Storage(str(tmp_path)), str(path))`
```python
path = tmp_path / "index.bin"
index = Index(Storage(str(tmp_path)), str(path))
saved = path.read_bytes()
(tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")
failing_save()

with pytest.raises(OSError, match="disk full"):
    index.refresh()

assert index.health()["status"] == "degraded"
assert index.health()["last_save_error"] == "disk full"
assert CHANGED_TEXT in texts(index)
assert index.health()["stale"] is False
assert path.read_bytes() == saved
monkeypatch.undo()

assert index.refresh() is False

assert index.health()["status"] == "ok"
assert path.read_bytes() != saved
```
- **Sufficiency**: A failed save is raised after the new index was published; the health report is degraded and the file on disk is still the previous complete one (D6, IDX-3).

#### `test_save_and_load_raise_in_memory_mode`
- **Setup**: `index`
- **Input**: `index.save()`
```python
with pytest.raises(ValueError, match="in-memory"):
    index.save()
with pytest.raises(ValueError, match="in-memory"):
    index.load()
```
- **Sufficiency**: `save()` and `load()` raise `ValueError` without a path.

#### `test_load_returns_false_for_an_unusable_file`
- **Setup**: `knowledge_base`, `tmp_path`
- **Input**: `Index(Storage(str(tmp_path)), str(path))`
```python
path = tmp_path / "index.bin"
index = Index(Storage(str(tmp_path)), str(path))
path.write_bytes(b"garbage")

assert index.load() is False

assert len(index.chunks) == 2
```
- **Sufficiency**: A damaged file leaves the index in use unchanged.

#### `test_health_reports_degraded_until_a_save_succeeds`
- **Setup**: `knowledge_base`, `tmp_path`, `failing_save`, `monkeypatch`
- **Input**: `Index(Storage(str(tmp_path)), str(path))`
```python
path = tmp_path / "index.bin"
failing_save()
index = Index(Storage(str(tmp_path)), str(path))
(tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")

with pytest.raises(OSError, match="disk full"):
    index.refresh()

assert index.health()["status"] == "degraded"
monkeypatch.undo()
index.refresh()

assert index.health() == {
    "status": "ok",
    "last_save_error": None,
    "chunks": 2,
    "stale": False,
    "checked_at": index.health()["checked_at"],
}
```
- **Sufficiency**: `degraded` with the text of the error after a failed save, `ok` with no text after a save succeeds (OPS-2).

#### `test_unreadable_files_are_skipped_with_a_warning`
- **Setup**: `knowledge_base`, `write`, `tmp_path`, `caplog`
- **Input**: `Index(Storage(str(tmp_path)))`
```python
caplog.set_level(logging.WARNING)
(tmp_path / "broken.md").write_bytes(b"\xff\xfe not text")
locked = write("locked.md", "# Locked")
locked.chmod(0o000)
try:
    index = Index(Storage(str(tmp_path)))
    stale_while_locked = index.is_stale()
finally:
    locked.chmod(0o644)

assert stale_while_locked is False
assert [chunk["source"] for chunk in index.chunks] == ["auth.md", "docs/setup.md"]
assert sorted((record.path, record.reason) for record in caplog.records) == [
    ("broken.md", "the bytes are not valid UTF-8"),
    ("locked.md", "permission denied"),
]
```
- **Sufficiency**: A file that cannot be read and a file of broken encoding are skipped with one warning each and the rest is indexed (IND-7, D15).

#### Cell group: `sententia/rag`

##### File: `tests/rag/test_rag.py`

#### `test_ask_lets_a_failure_of_the_llm_through`
- **Setup**: `index`, `recording_provider`
- **Input**: `RagPipeline(index, provider)`
```python
provider = recording_provider()
provider.failure = LLMProviderError("LLM unavailable")
pipeline = RagPipeline(index, provider)

with pytest.raises(LLMProviderError, match=r"LLM unavailable"):
    pipeline.ask("authorization")
```
- **Sufficiency**: A failure of the LLM is not caught here — the adapter decides how to report it.

#### `test_pipeline_rejects_a_template_that_breaks_the_rule` (5 cases)
- **Setup**: `index`, `recording_provider`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize(
    ("template", "message"),
    [
        ("Answer the question.", "the prompt template has no {context} placeholder"),
        ("{context}", "the prompt template has no {query} placeholder"),
        ("{query}", "the prompt template has no {context} placeholder"),
        ("{context} {query} {question}", "{question} is not a placeholder of the prompt template"),
        ("{context} {query} {Context}", "{Context} is not a placeholder of the prompt template"),
    ],
)
def test_pipeline_rejects_a_template_that_breaks_the_rule(
    self, index, recording_provider, template, message
) -> None:
    with pytest.raises(ValueError, match=re_escape(message)):
        RagPipeline(index, recording_provider(), template)
```
- **Sufficiency**: A template without a required placeholder or with another one is rejected when the pipeline is created, naming the placeholder (RAG-1, D13).

#### `test_ask_checks_the_template_on_every_call`
- **Setup**: `index`, `recording_provider`
- **Input**: `ask("authorization", index, recording_provider(), prompt_template="{context} only")`
```python
with pytest.raises(ValueError, match=r"no {query} placeholder"):
    ask("authorization", index, recording_provider(), prompt_template="{context} only")
```
- **Sufficiency**: The function builds a pipeline on every call, so a bad template fails on every call.

#### `test_pipeline_rejects_default_top_below_one`
- **Setup**: `index`, `recording_provider`
- **Input**: `RagPipeline(index, recording_provider(), default_top=0)`
```python
with pytest.raises(ValueError, match=r"1 or greater"):
    RagPipeline(index, recording_provider(), default_top=0)
```
- **Sufficiency**: A default number below one is rejected at creation.

#### Cell group: `sententia/app`

##### File: `tests/app/test_periodic.py`

#### `test_periodic_job_failure_does_not_stop_the_next_run`
- **Setup**: `tick`, `caplog`
- **Input**: `PeriodicJob(tick, 0.02)`
```python
caplog.set_level(logging.ERROR)
tick.fail_at = {1, 3}
job = PeriodicJob(tick, 0.02)

job.start()
time.sleep(0.15)
job.stop()

assert len(tick.times) >= 3
assert [record.message for record in caplog.records if record.levelname == "ERROR"] == [
    "periodic job failed"
] * 2
```
- **Sufficiency**: Two failing runs give two ERROR records and the job runs again — a failure stops neither the execution nor the next run (IDX-12).

#### `test_periodic_job_rejects_an_interval_that_is_not_positive`
- **Setup**: `tick`
- **Input**: `PeriodicJob(tick, interval)`
```python
for interval in (0, -1):
    with pytest.raises(ValueError, match="greater than zero"):
        PeriodicJob(tick, interval)
```
- **Sufficiency**: An interval of zero or below is not a period and is rejected at creation.

##### File: `tests/app/test_app.py`

#### `test_run_rejects_tools_and_resources_together`
- **Setup**: `rest_app`, `tmp_path`
- **Input**: `run()` with a tool and a resource registered
```python
rest_app.add_mcp_tool(FilesTool(Storage(str(tmp_path))))

with pytest.raises(RuntimeError, match="mutually exclusive"):
    rest_app.run()
```
- **Sufficiency**: The two modes exclude each other.

#### `test_health_source_failure_still_answers`
- **Setup**: `caplog`
- **Input**: `SententiaApp(health_source=broken)`
```python
def broken() -> dict[str, Any]:
    raise RuntimeError("source failed")

app = SententiaApp(health_source=broken)
app._register_health_route()
caplog.set_level(logging.ERROR)

with TestClient(app._app) as client:
    response = client.get("/health")

assert (response.status_code, response.json()) == (200, {"status": "error"})
assert [record.message for record in caplog.records] == ["health source failed"]
```
- **Sufficiency**: A failing source does not turn the health check into a 500: the failure is logged and the status says `error`.

#### `test_mcp_expected_failure_reaches_the_model_with_its_text` (3 cases)
- **Setup**: `mcp_app`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize(
    ("path", "text"),
    [
        ("missing.md", "Error executing tool files: File not found: missing.md"),
        ("docs", "Error executing tool files: File not found: docs"),
        ("../outside.md", "Error executing tool files: File not found: ../outside.md"),
    ],
)
def test_mcp_expected_failure_reaches_the_model_with_its_text(self, mcp_app, path, text) -> None:
    result = call(mcp_app.build_mcp_server(), "files", {"path": path})

    assert (result.is_error, result.content[0].text) == (True, text)
```
- **Sufficiency**: A file that is not found reaches the model with its path in the text of a tool error (MCP-8).

#### `test_mcp_unexpected_failure_stays_private`
- **Setup**: `caplog`
- **Input**: `SententiaApp()`
```python
class Crashing(SearchTool):
    name = "crash"
    description = "Raises"

    def execute(self, query: str, top: int = 10) -> list[str]:
        raise RuntimeError("secret detail")

app = SententiaApp()
app.add_mcp_tool(Crashing(None))
caplog.set_level(logging.ERROR)

result = call(app.build_mcp_server(), "crash", {"query": "x"})

assert (result.is_error, result.content[0].text) == (True, "Error executing tool crash")
assert [record.getMessage() for record in caplog.records if record.levelname == "ERROR"] == [
    "Tool 'crash' raised an unexpected exception"
]
```
- **Sufficiency**: An unexpected failure gives the model the generic text only; the detail goes to the log of the SDK at ERROR (MCP-9).

#### `test_run_writes_stopped_record_when_server_fails`
- **Setup**: `monkeypatch`, `caplog`
- **Input**: `SententiaApp().run()`
```python
caplog.set_level(logging.INFO)

def fail(app, **kwargs) -> None:
    raise SystemExit(3)

monkeypatch.setattr(UVICORN_RUN, fail)

with pytest.raises(SystemExit):
    SententiaApp().run()

records = [record for record in caplog.records if record.name == "sententia.app.app"]
assert [record.message for record in records] == ["server started", "server stopped"]
```
- **Sufficiency**: A server that fails to start still gives the record of the stop and passes the failure on.

#### Cell group: `sententia/api/search, sententia/api/files, sententia/api/ask`

##### File: `tests/api/search/test_models.py`

#### `test_search_request_rejects_top_outside_one_to_hundred` (3 cases)
- **Setup**: the shared fixtures only
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("top", [0, -1, 101])
def test_search_request_rejects_top_outside_one_to_hundred(top) -> None:
    with pytest.raises(ValidationError):
        SearchRequest(top=top)
```
- **Sufficiency**: A number of results outside 1 to 100 is refused before the handler runs.

##### File: `tests/api/files/test_files.py`

#### `test_files_resource_not_found_answers_404_after_the_record`
- **Setup**: `resource`, `write`, `request_log`
- **Input**: `resource.get("missing.md")`
```python
write("notes/.obsidian/workspace.md", "# Workspace")

with pytest.raises(HTTPException) as info:
    resource.get("missing.md")
with pytest.raises(HTTPException) as info_excluded:
    resource.get("notes/.obsidian/workspace.md")

assert info.value.status_code == 404
assert info.value.detail == "File not found: missing.md"
assert info_excluded.value.status_code == 404
assert [(level, message, fields) for level, message, fields in request_log()] == [
    ("INFO", "request failed", {"operation": "files", "path": "missing.md", "results": 0, "error": "not_found"}),
    (
        "INFO",
        "request failed",
        {"operation": "files", "path": "notes/.obsidian/workspace.md", "results": 0, "error": "not_found"},
    ),
]
```
- **Sufficiency**: A missing file and a file of an excluded directory answer 404 with the text of the storage, each after its record (STO-3).

#### `test_files_resource_undecodable_file_answers_404`
- **Setup**: `resource`, `tmp_path`
- **Input**: `resource.get("broken.md")`
```python
(tmp_path / "broken.md").write_bytes(b"\xff\xfe not text")

with pytest.raises(HTTPException) as info:
    resource.get("broken.md")

assert info.value.status_code == 404
```
- **Sufficiency**: A file that cannot be decoded answers 404, as today.

#### `test_files_resource_unreadable_file_answers_403`
- **Setup**: `resource`, `write`, `request_log`
- **Input**: `resource.get("locked.md")`
```python
locked = write("locked.md", "# Locked")
locked.chmod(0o000)
try:
    with pytest.raises(HTTPException) as info:
        resource.get("locked.md")
finally:
    locked.chmod(0o644)

assert (info.value.status_code, info.value.detail) == (403, "Access denied: locked.md")
((level, message, fields),) = request_log()
assert (level, message) == ("INFO", "request failed")
assert fields == {"operation": "files", "path": "locked.md", "results": 0, "error": "access_denied"}
```
- **Sufficiency**: A file that cannot be read answers 403 with `Access denied`, after the record with the name of the failure.

#### Cell group: `sententia/mcp/search, sententia/mcp/files, sententia/mcp/ask`

##### File: `tests/mcp/files/test_files.py`

#### `test_files_tool_raises_the_error_of_the_storage_after_the_record` (3 cases)
- **Setup**: `tool`, `unlock`, `request_log`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize(
    ("path", "error", "name", "text"),
    [
        ("missing.md", FileNotFoundError, "not_found", "File not found: missing.md"),
        ("broken.md", UnicodeDecodeError, "not_found", "File not found: broken.md"),
        ("locked.md", PermissionError, "access_denied", "Access denied: locked.md"),
    ],
)
def test_files_tool_raises_the_error_of_the_storage_after_the_record(  # noqa: PLR0913, PLR0917
    tool, unlock, request_log, path, error, name, text
) -> None:
    with pytest.raises(error) as info:
        tool.execute(path)

    assert tool.expected_failure(info.value) == text
    ((level, message, fields),) = request_log()
    assert (level, message) == ("INFO", "request failed")
    assert fields == {"operation": "files", "path": path, "results": 0, "error": name}
```
- **Sufficiency**: A missing, an undecodable and an unreadable file each raise the error of the storage after the record, and `expected_failure` gives the text with the path of the call.

#### `test_files_tool_expected_failure_is_none_for_other_errors`
- **Setup**: `tool`
- **Input**: a `RuntimeError` and a `ValueError`
```python
assert tool.expected_failure(RuntimeError("anything")) is None
assert tool.expected_failure(ValueError("not a lookup")) is None
```
- **Sufficiency**: Any other failure is not expected — it stays private.

#### `test_files_tool_keeps_the_path_of_its_own_call`
- **Setup**: `tool`, `unlock`, `tmp_path`
- **Input**: `tool.execute("first.md")`
```python
with pytest.raises(FileNotFoundError):
    tool.execute("first.md")
with pytest.raises(PermissionError):
    tool.execute("locked.md")
with pytest.raises(UnicodeDecodeError):
    tool.execute("broken.md")

assert tool.expected_failure(UnicodeDecodeError("utf-8", b"", 0, 1, "bad")) == "File not found: broken.md"
```
- **Sufficiency**: After several calls on one tool the text names the path of the call that failed — the path is kept per call, not per tool.

#### Cell group: `sententia/api/search, sententia/api/files, sententia/api/ask`

##### File: `tests/api/ask/test_ask.py`

#### `test_ask_resource_llm_unavailable_answers_502`
- **Setup**: `answering_pipeline`, `request_log`
- **Input**: `AskResource(pipeline).post(AskRequest(query="authorization", top=1))`
```python
pipeline, provider = answering_pipeline
provider.failure = LLMProviderError("LLM unavailable")

with pytest.raises(HTTPException) as info:
    AskResource(pipeline).post(AskRequest(query="authorization", top=1))

assert (info.value.status_code, info.value.detail) == (502, "LLM unavailable")
((level, message, fields),) = request_log()
assert (level, message) == ("INFO", "request failed")
assert fields == {"operation": "ask", "top": 1, "results": 0, "error": "llm_unavailable"}
```
- **Sufficiency**: An unavailable LLM answers 502 with `LLM unavailable`, after the record with the name of the failure (LLM-4).

#### Cell group: `sententia/mcp/search, sententia/mcp/files, sententia/mcp/ask`

##### File: `tests/mcp/ask/test_ask.py`

#### `test_ask_tool_lets_the_llm_failure_through_after_the_record`
- **Setup**: `answering_pipeline`, `request_log`
- **Input**: `AskTool(pipeline).execute("authorization")`
```python
pipeline, provider = answering_pipeline
provider.failure = LLMProviderError("the API did not answer in time")

with pytest.raises(LLMProviderError, match="did not answer in time"):
    AskTool(pipeline).execute("authorization")

((level, message, fields),) = request_log()
assert (level, message) == ("INFO", "request failed")
assert fields == {"operation": "ask", "top": None, "results": 0, "error": "llm_unavailable"}
```
- **Sufficiency**: A failure of the LLM is recorded with its name and raised as it is — the container turns it into the tool error.

#### `test_ask_tool_expected_failure_names_the_llm`
- **Setup**: the shared fixtures only
- **Input**: `AskTool(None)`
```python
tool = AskTool(None)

assert tool.expected_failure(LLMProviderError("any failure of the LLM")) == "LLM unavailable"
assert tool.expected_failure(RuntimeError("anything")) is None
```
- **Sufficiency**: Every failure of the LLM is the expected failure `LLM unavailable`; any other failure is not expected (MCP-8).

#### Cell group: `sententia (root) and the cells together`

##### File: `tests/test_main.py`

#### `test_main_closes_the_provider_after_the_server_stops`
- **Setup**: `service`, `assembly`, `knowledge_base`
- **Input**: `main([])`
```python
assembly["run_failure"] = SystemExit(3)
spies = assembly["spies"]

with pytest.raises(SystemExit):
    main([])

provider = spies["rag"].call_args.args[1]
assert provider.client.is_closed
```
- **Sufficiency**: The connection pool is closed when the server fails to start as well.

#### `test_main_invalid_configuration_exits_one_without_traceback`
- **Setup**: `tmp_path`, `capsys`
- **Input**: `main([])`
```python
with pytest.raises(SystemExit) as info:
    main([])

assert info.value.code == 1
err = capsys.readouterr().err
assert [line.split(":")[0] for line in err.strip().splitlines()] == list(REQUIRED)
assert all(line.endswith("required (not set by CLI, environment or .env)") for line in err.strip().splitlines())
assert "Traceback" not in err
```
- **Sufficiency**: An invalid configuration prints the four lines to stderr and exits with code 1 — no traceback (CFG-7).

#### `test_main_parser_mistake_exits_two`
- **Setup**: `service`, `capsys`
- **Input**: `main(["--nope"])`
```python
with pytest.raises(SystemExit) as info:
    main(["--nope"])

assert info.value.code == 2
assert "Traceback" not in capsys.readouterr().err
```
- **Sufficiency**: A mistake of the parser keeps its code 2.

#### `test_main_model_cannot_be_loaded_names_the_model`
- **Setup**: `service`, `capsys`
- **Input**: `main([])`
```python
service(EMBEDDER_MODEL="missing/nope")

with pytest.raises(SystemExit) as info:
    main([])

assert info.value.code == 1
lines = capsys.readouterr().err.strip().splitlines()
assert (
    lines[-1]
    == "embedding model 'missing/nope' cannot be loaded — check the name, the network access or the local path"
)
assert "Traceback" not in "\n".join(lines)
```
- **Sufficiency**: A model that cannot be loaded stops the start with its name as the last line and code 1 (CFG-9).

#### `test_main_server_start_failure_exits_one`
- **Setup**: `service`, `assembly`, `knowledge_base`, `capsys`
- **Input**: `main([])`
```python
assembly["run_failure"] = SystemExit(3)
capsys.readouterr()

with pytest.raises(SystemExit) as info:
    main([])

assert info.value.code == 1
err = capsys.readouterr().err
assert "sententia: the server failed to start" in err
assert "Traceback" not in err
```
- **Sufficiency**: A server that cannot start ends the service with code 1 and one line, not with the code of the server library.

#### `test_main_unexpected_failure_exits_one`
- **Setup**: `service`, `monkeypatch`, `capsys`
- **Input**: `main([])`
```python
def explode(*args: object, **kwargs: object) -> None:
    raise RuntimeError("cable pulled")

monkeypatch.setattr("sententia.storage.Storage", explode)

with pytest.raises(SystemExit) as info:
    main([])

assert info.value.code == 1
lines = capsys.readouterr().err.strip().splitlines()

assert lines[-1] == "sententia: RuntimeError: cable pulled"
assert all(line.startswith("{") for line in lines[:-1])  # records of the log, not a raw traceback
assert json.loads(lines[-2])["message"] == "service failed to start"
```
- **Sufficiency**: An unknown failure gives one line to stderr and code 1; the traceback is in the structured record of the log, not printed raw.

##### File: `tests/test_integration.py`

#### `test_rest_service_answers_502_when_llm_is_unavailable`
- **Setup**: `rest_service`, `recording_provider`, `monkeypatch`, `knowledge_base`
- **Input**: `rest_service()`
```python
class Down(recording_provider):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.failure = LLMProviderError("LLM unavailable")

monkeypatch.setattr("sententia.llm.OpenaiProvider", Down)
application, _ = rest_service()

with TestClient(application) as client:
    ask = client.post("/ask", json={"query": "authorization"})

assert (ask.status_code, ask.json()) == (502, {"detail": "LLM unavailable"})
```
- **Sufficiency**: End to end: an unavailable LLM is a 502 with `LLM unavailable` for the client (success criterion 10).

#### `test_rest_service_leaves_excluded_directories_out`
- **Setup**: `rest_service`, `service_env`, `knowledge_base`, `write`
- **Input**: `rest_service()`
```python
write("notes/.obsidian/workspace.md", "# Workspace")
service_env(EXCLUDE_DIR_SUFFIXES=".obsidian, .next")
application, _ = rest_service()

with TestClient(application) as client:
    files = client.get("/files/notes/.obsidian/workspace.md")
    search = client.post("/search", json={"query": "workspace"})

assert (files.status_code, files.json()) == (404, {"detail": "File not found: notes/.obsidian/workspace.md"})
assert [item["source"] for item in search.json()["results"]] == ["auth.md", "docs/setup.md"]
```
- **Sufficiency**: The exclusions of the settings keep a directory out of the index and out of file access (success criterion 8).

##### File: `tests/test_mcp_integration.py`

#### `test_mcp_client_gets_informative_expected_failures`
- **Setup**: `mcp_service`, `recording_provider`, `monkeypatch`, `knowledge_base`
- **Input**: `mcp_service()`
```python
class Down(recording_provider):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.failure = LLMProviderError("the API did not answer in time")

monkeypatch.setattr("sententia.llm.OpenaiProvider", Down)
server, _ = mcp_service()

files = calling(server, "files", {"path": "missing.md"})
ask = calling(server, "ask", {"query": "authorization"})

assert (files.is_error, files.content[0].text) == (
    True,
    "Error executing tool files: File not found: missing.md",
)
assert (ask.is_error, ask.content[0].text) == (True, "Error executing tool ask: LLM unavailable")
```
- **Sufficiency**: End to end: a missing file and an unavailable LLM reach the client with a text it can react to (MCP-8).

#### `test_mcp_client_gets_a_generic_text_and_the_log_gets_the_details`
- **Setup**: `mcp_service`, `monkeypatch`, `knowledge_base`, `capsys`
- **Input**: `mcp_service()`
```python
def explode(self, file_path: str) -> dict[str, str]:
    raise RuntimeError("secret detail")

monkeypatch.setattr(Storage, "read_file", explode)
server, _ = mcp_service()
capsys.readouterr()

files = calling(server, "files", {"path": "docs/setup.md"})

assert (files.is_error, files.content[0].text) == (True, "Error executing tool files")
errors = [record for record in log_lines(capsys) if record["level"] == "ERROR"]
assert [record["message"] for record in errors] == ["Tool 'files' raised an unexpected exception"]
assert "RuntimeError: secret detail" in errors[0]["exception"]
```
- **Sufficiency**: End to end: an unexpected failure gives the generic text while the traceback with the detail is in the log of the service (MCP-9).

##### File: `tests/test_main_integration.py`

#### `test_service_stops_on_a_broken_env_file`
- **Setup**: `server_start`, `tmp_path`, `capsys`
- **Input**: `main(["--env-file", path])`
```python
path = env_file(tmp_path)
with (tmp_path / "service.env").open("a", encoding="utf-8") as stream:
    stream.write("SENTENTIA_PORT=7000\nthis line is broken\n")

from sententia.__main__ import main  # noqa: PLC0415

with pytest.raises(SystemExit) as info:
    main(["--env-file", path])

assert info.value.code == 1
assert capsys.readouterr().err.strip().splitlines() == [
    f"{path}: line 6 cannot be parsed — expected NAME=value lines"
]
assert server_start == {}
```
- **Sufficiency**: A broken line of the env file stops the start with the file and the line number, code 1, before any server starts (D17).

### Edge Case Tests

Empty data, boundary values, empty and repeated calls, concurrency and time.

#### Cell group: `sententia/observability`

##### File: `tests/observability/test_records.py`

#### `test_format_writes_value_without_json_form_as_text`
- **Setup**: the shared fixtures only
- **Input**: `JsonFormatter().format(record)`
```python
record = make_record(logging.INFO, "value shown", value={"a"}, path="/a b/c.md")

line = json.loads(JsonFormatter().format(record))

assert line["value"] == "{'a'}"
assert line["path"] == "/a b/c.md"
```
- **Sufficiency**: A contextual value without a JSON form (a set, a path) must not make the formatter raise; it is written as text.

#### `test_log_request_without_details_writes_one_record`
- **Setup**: `caplog`
- **Input**: `log_request("ask", {"top": 10}, 0.0)`
```python
caplog.set_level(logging.DEBUG)

log_request("ask", {"top": 10}, 0.0)

assert len(caplog.records) == 1
assert caplog.records[0].message == "request completed"
```
- **Sufficiency**: Without query, score or response no DEBUG record is written; a record with empty fields would be noise.

#### `test_log_request_duration_in_milliseconds`
- **Setup**: `caplog`
- **Input**: `log_request("search", {"top": 1}, 7.0, results=1)`
```python
caplog.set_level(logging.INFO)

with mock.patch.object(records, "monotonic", return_value=7.0004):
    log_request("search", {"top": 1}, 7.0, results=1)

assert caplog.records[0].duration_ms == 0
```
- **Sufficiency**: The duration is an integer of milliseconds — a request shorter than a millisecond gives 0, not a float.

#### `test_format_renders_a_message_with_percent_arguments`
- **Setup**: the shared fixtures only
- **Input**: `JsonFormatter().format(record)` where the record was made with `%` arguments
```python
record = logging.getLogger("sententia.demo").makeRecord(
    "sententia.demo", logging.INFO, __file__, 1, "index %s", ("loaded",), None
)

line = json.loads(JsonFormatter().format(record))

assert line["message"] == "index loaded"
```
- **Sufficiency**: A message recorded with `%` arguments is formatted by `getMessage()` — the placeholders never reach the log (the edge case of the algorithm).
- **Status**: added at the design review; verified by tracing, not executed on the prototype.

##### File: `tests/observability/test_logging_config.py`

#### `test_apply_logging_config_repeated_call_replaces_previous`
- **Setup**: `restore_logging`
- **Input**: `apply_logging_config(build_logging_config("DEBUG", "json"))`
```python
apply_logging_config(build_logging_config("DEBUG", "json"))
logging.getLogger("sententia.demo.extra").info("creates a logger")

apply_logging_config(build_logging_config("ERROR", "text"))

service = logging.getLogger("sententia")
assert logging.getLevelName(service.level) == "ERROR"
assert len(service.handlers) == 1
assert isinstance(service.handlers[0].formatter, TextFormatter)
assert service.propagate is False
assert logging.getLogger("sententia.demo.extra").handlers == []
assert logging.getLevelName(logging.getLogger("sententia.demo.extra").level) == "NOTSET"
assert logging.getLevelName(logging.root.level) == "WARNING"
```
- **Sufficiency**: A second configuration replaces the first completely — one handler, the new level, the new formatter; a leftover handler would duplicate every record.

#### `test_apply_logging_config_keeps_loggers_created_before`
- **Setup**: `restore_logging`
- **Input**: `apply_logging_config(build_logging_config("INFO", "json"))`
```python
existing = logging.getLogger("sententia.created.early")

apply_logging_config(build_logging_config("INFO", "json"))

assert existing.disabled is False
assert existing.isEnabledFor(logging.INFO)
```
- **Sufficiency**: A logger created before the configuration (the module-level loggers of the cells) stays enabled — the default of `dictConfig` would silence them.

#### Cell group: `sententia/config`

##### File: `tests/config/test_config.py`

#### `test_sententia_config_empty_value_is_not_set` (4 cases)
- **Setup**: `settings`, `monkeypatch`
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize(
    ("variable", "field", "default"),
    [
        ("SENTENTIA_HOST", "host", "0.0.0.0"),
        ("SENTENTIA_LLM_TOKEN", "llm_token", None),
        ("SENTENTIA_INDEX_PATH", "index_path", None),
        ("SENTENTIA_CHUNK_SIZE", "chunk_size", 600),
    ],
)
def test_sententia_config_empty_value_is_not_set(self, settings, monkeypatch, variable, field, default) -> None:
    monkeypatch.setenv(variable, "")

    assert getattr(SententiaConfig(), field) == default
```
- **Sufficiency**: An empty variable falls back to the next source for a string, a secret, an optional path and a number (D20).

#### `test_sententia_config_empty_prefix_is_the_setting`
- **Setup**: `settings`, `monkeypatch`
- **Input**: `SententiaConfig()`
```python
monkeypatch.setenv("SENTENTIA_PASSAGE_PREFIX", "")
monkeypatch.setenv("SENTENTIA_QUERY_PREFIX", "")

config = SententiaConfig()

assert config.passage_prefix == ""
assert config.query_prefix == ""
```
- **Sufficiency**: The approved exception: an empty prefix is the setting `no prefix`, not the default (IND-5).

#### `test_sententia_config_keeps_env_file_as_written`
- **Setup**: `settings`, `tmp_path`
- **Input**: `SententiaConfig(env_file=str(env_file))`
```python
env_file = tmp_path / "service.env"
env_file.write_text(
    'SENTENTIA_RAG_PROMPT="Answer from {context}\nthe text ${HOME} and {query}"\nSENTENTIA_QUERY_PREFIX=\n',
    encoding="utf-8",
)

config = SententiaConfig(env_file=str(env_file))

assert config.rag_prompt == "Answer from {context}\nthe text ${HOME} and {query}"
assert config.query_prefix == ""
```
- **Sufficiency**: A quoted value of several lines is read whole and `${HOME}` stays in it — the env file is read without interpolation (D13, D17).

#### `test_sententia_config_accepts_prefix_next_to_a_word`
- **Setup**: `settings`, `monkeypatch`
- **Input**: `SententiaConfig()`
```python
monkeypatch.setenv("SENTENTIA_RAG_PROMPT", "Контекст:{context} Вопрос:{query}")

assert SententiaConfig().rag_prompt == "Контекст:{context} Вопрос:{query}"
```
- **Sufficiency**: A placeholder written right after a word is still a placeholder; the rule for `${NAME}` must not hide `{context}`.

#### `test_sententia_config_accepts_lower_case_name_in_env_file`
- **Setup**: `settings`, `tmp_path`
- **Input**: `SententiaConfig(env_file=str(env_file))`
```python
env_file = tmp_path / "service.env"
env_file.write_text("sententia_port=7200\n", encoding="utf-8")

assert SententiaConfig(env_file=str(env_file)).port == 7200
```
- **Sufficiency**: A name in lower case in the env file reaches its setting, as pydantic-settings treats the environment.

#### `test_sententia_config_zero_interval_is_valid`
- **Setup**: `settings`, `monkeypatch`
- **Input**: `SententiaConfig()`
```python
monkeypatch.setenv("SENTENTIA_REFRESH_INTERVAL", "0")

assert SententiaConfig().refresh_interval == 0
```
- **Sufficiency**: Zero switches the background refresh off and is a valid setting (IDX-11).

#### Cell group: `sententia/cli`

##### File: `tests/cli/test_cli.py`

#### `test_parse_cli_args_flag_given_twice`
- **Setup**: the shared fixtures only
- **Input**: `parse_cli_args(["--mcp", "--mcp"])`
```python
assert parse_cli_args(["--mcp", "--mcp"]).mcp is True
```
- **Sufficiency**: A flag given twice stays `True`.

#### `test_parse_cli_args_directory_named_like_an_option`
- **Setup**: the shared fixtures only
- **Input**: `parse_cli_args(["--", "--weird-dir"])`
```python
result = parse_cli_args(["--", "--weird-dir"])

assert result.data_dir == "--weird-dir"
```
- **Sufficiency**: `--` lets a directory whose name starts with dashes be given.

#### `test_parse_cli_args_port_out_of_range_is_accepted_by_parser`
- **Setup**: the shared fixtures only
- **Input**: `parse_cli_args(["--port", "70000"])`
```python
assert parse_cli_args(["--port", "70000"]).port == 70000
```
- **Sufficiency**: The parser reads an integer; the range is a rule of the configuration, which reports it with its own text.

#### Cell group: `sententia/endpoints`

##### File: `tests/endpoints/test_mcp.py`

#### `test_mcp_tool_annotations_default_to_tool_hints`
- **Setup**: the shared fixtures only
- **Input**: `LookupTool()`
```python
assert LookupTool().annotations == ToolHints()
```
- **Sufficiency**: A tool without its own hints sends the default hints.

#### `test_mcp_tool_expected_failure_is_none_by_default`
- **Setup**: the shared fixtures only
- **Input**: `MCPTool().expected_failure(ValueError("anything"))`
```python
assert MCPTool().expected_failure(ValueError("anything")) is None
assert LookupTool().expected_failure(ValueError("anything")) is None
```
- **Sufficiency**: A tool that declares no expected failures has none — its failures stay private (D34).

#### Cell group: `sententia/storage`

##### File: `tests/storage/test_storage.py`

#### `test_storage_empty_directory`
- **Setup**: `tmp_path`
- **Input**: `Storage(str(tmp_path)).list_files()`
```python
assert Storage(str(tmp_path)).list_files() == []
```
- **Sufficiency**: An empty directory is a valid knowledge base and lists nothing.

#### `test_storage_missing_root_lists_nothing`
- **Setup**: `tmp_path`
- **Input**: `Storage(str(tmp_path / "missing")).list_files()`
```python
assert Storage(str(tmp_path / "missing")).list_files() == []
```
- **Sufficiency**: A root that does not exist lists nothing instead of raising — the configuration reports the directory earlier.

#### `test_storage_root_itself_is_never_excluded`
- **Setup**: `tmp_path`
- **Input**: `Storage(str(root), [".obsidian"]).list_files()`
```python
root = tmp_path / ".obsidian"
write(root, "page.md")

assert Storage(str(root), [".obsidian"]).list_files() == ["page.md"]
```
- **Sufficiency**: Only directories below the root are matched; a root named like an excluded suffix still lists its files.

#### `test_storage_directory_named_like_a_file_is_not_a_file`
- **Setup**: `base`
- **Input**: `Storage(str(base))`
```python
(base / "folder.md").mkdir()
write(base, "folder.md/inner.md", "# Inner")

storage = Storage(str(base))
assert "folder.md/inner.md" in storage.list_files()
with pytest.raises(FileNotFoundError, match=r"^File not found: folder.md$"):
    storage.read_file("folder.md")
```
- **Sufficiency**: A directory named `*.md` is not a file: its files are listed, the directory itself is not found.

#### `test_storage_symbolic_links`
- **Setup**: `base`
- **Input**: `Storage(str(base))`
```python
outside = base.parent / "outside.md"
outside.write_text("# Outside", encoding="utf-8")
(base / "link-in.md").symlink_to(base / "docs" / "auth.md")
(base / "docs" / "link-out.md").symlink_to(outside)
(base / "linked-dir").symlink_to(base / "docs")
(base / "linked-outside").symlink_to(base.parent)

storage = Storage(str(base))
files = storage.list_files()

assert "link-in.md" in files
assert "docs/link-out.md" not in files
assert "linked-dir/auth.md" not in files
assert "linked-outside/outside.md" not in files
assert storage.read_file("link-in.md") == {"text": "# Auth", "source": "link-in.md"}
with pytest.raises(FileNotFoundError):
    storage.read_file("docs/link-out.md")
with pytest.raises(FileNotFoundError):
    storage.read_file("linked-outside/outside.md")
```
- **Sufficiency**: The four cases of links: a file inside the root is a regular file reached by its own path; a file outside is neither listed nor readable; a linked directory is not entered — also when it leads outside (D16).

#### `test_storage_extension_is_compared_exactly`
- **Setup**: `base`
- **Input**: `Storage(str(base))`
```python
write(base, "UPPER.MD", "# Upper")

storage = Storage(str(base))
assert "UPPER.MD" not in storage.list_files()
with pytest.raises(FileNotFoundError):
    storage.read_file("UPPER.MD")
```
- **Sufficiency**: Listing and reading agree on the extension; an upper-case `.MD` belongs to neither.

#### Cell group: `sententia/llm/provider, sententia/llm/anthropic, sententia/llm/openai`

##### File: `tests/llm/provider/test_retry.py`

#### `test_retry_after_seconds_without_a_usable_header_is_none` (5 cases)
- **Setup**: the shared fixtures only
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("value", [None, "soon", "1.5", "-1", ""])
def test_retry_after_seconds_without_a_usable_header_is_none(value) -> None:
    assert retry_after_seconds(response(value)) is None
```
- **Sufficiency**: Without the header, or with a value of neither form, the API asks for no wait — the growing pause applies.

#### `test_retry_after_seconds_date_in_the_past_is_zero`
- **Setup**: the shared fixtures only
- **Input**: `retry_after_seconds(response(moment))`
```python
moment = email.utils.formatdate(time.time() - 30, usegmt=True)

assert retry_after_seconds(response(moment)) == 0.0
```
- **Sufficiency**: A date in the past gives no negative pause.

##### File: `tests/llm/provider/test_provider.py`

#### `test_generate_gives_an_attempt_the_time_that_remains`
- **Setup**: `monkeypatch`
- **Input**: `Scripted([repeatable(retry_after=56.0), "the answer"], timeout=5)`
```python
clock = Clock(monkeypatch)
provider = Scripted([repeatable(retry_after=56.0), "the answer"], timeout=5)

assert provider.generate("hello") == "the answer"

assert clock.pauses == [56.0]
assert provider.timeouts == [5.0, 4.0]
```
- **Sufficiency**: The budget is sixty seconds: after a pause of 56 the next attempt gets the 4 seconds that remain — it cannot outlive the request (D32).

#### `test_generate_with_one_attempt`
- **Setup**: the shared fixtures only
- **Input**: `Scripted([repeatable(), "never reached"], max_attempts=1)`
```python
provider = Scripted([repeatable(), "never reached"], max_attempts=1)

with pytest.raises(LLMProviderError, match=r"^LLM unavailable$"):
    provider.generate("hello")

assert provider.outcomes == ["never reached"]
assert provider.timeouts == [30.0]
```
- **Sufficiency**: One attempt means one: a repeatable failure is not repeated and ends as `LLM unavailable`.

#### `test_generate_retry_after_beyond_the_budget_ends_the_request`
- **Setup**: `monkeypatch`
- **Input**: `Scripted([repeatable(retry_after=120.0), "never reached"], timeout=30)`
```python
clock = Clock(monkeypatch)
provider = Scripted([repeatable(retry_after=120.0), "never reached"], timeout=30)

with pytest.raises(LLMProviderError, match=r"^LLM unavailable$"):
    provider.generate("hello")

assert clock.pauses == [60.0]
assert provider.timeouts == [30.0]
assert provider.outcomes == ["never reached"]
```
- **Sufficiency**: A `Retry-After` of 120 seconds is cut to the budget of 60 and the request ends without a second attempt — a thread of the pool is never held for minutes (D32).

#### `test_generate_budget_is_the_larger_of_sixty_seconds_and_the_timeout`
- **Setup**: `monkeypatch`
- **Input**: `Scripted([repeatable(retry_after=150.0), "never reached"], timeout=100)`
```python
clock = Clock(monkeypatch)
provider = Scripted([repeatable(retry_after=150.0), "never reached"], timeout=100)

with pytest.raises(LLMProviderError, match=r"^LLM unavailable$"):
    provider.generate("hello")

assert clock.pauses == [100.0]
assert provider.timeouts == [100.0]
```
- **Sufficiency**: With a timeout of 100 seconds the budget is 100 — a larger timeout is not cut.

#### `test_generate_eight_places_for_the_whole_process`
- **Setup**: `blocking_gate`
- **Input**: `Scripted(["never requested"]).generate("ninth")`
```python
blocking, release = blocking_gate
threads = [
    threading.Thread(target=blocking("http://a", "m").generate, args=(f"prompt {number}",))
    for number in range(8)
]
for thread in threads:
    thread.start()
try:
    assert blocking.full.wait(5)

    with pytest.raises(LLMProviderError, match=r"^LLM unavailable$"):
        Scripted(["never requested"]).generate("ninth")
finally:
    release.set()
    for thread in threads:
        thread.join(5)
```
- **Sufficiency**: Eight requests hold all the places, the ninth fails at once; the limit counts every provider of the process.

#### `test_generate_place_is_given_back_after_a_failure`
- **Setup**: the shared fixtures only
- **Input**: `Scripted([repeatable(), repeatable(), repeatable()], max_attempts=3)`
```python
provider = Scripted([repeatable(), repeatable(), repeatable()], max_attempts=3)
with pytest.raises(LLMProviderError):
    provider.generate("first")

assert all(Provider._places.acquire(blocking=False) for _ in range(8))
for _ in range(8):
    Provider._places.release()
```
- **Sufficiency**: A failed request gives its place back — without this the ninth failure would exhaust the places for good.

#### `test_close_closes_the_client_and_can_be_repeated`
- **Setup**: `scripted_http`
- **Input**: `Provider("http://api.example.com", "gpt-4")`
```python
scripted_http()
provider = Provider("http://api.example.com", "gpt-4")
client = provider.client

provider.close()
provider.close()

assert client.is_closed
```
- **Sufficiency**: `close()` closes the pool and may be called twice.

##### File: `tests/llm/openai/test_provider.py`

#### `test_request_joins_the_url_with_the_base`
- **Setup**: `scripted_http`
- **Input**: `OpenaiProvider("http://api.example.com/", "gpt-4", "tok")`
```python
script = scripted_http(ok())
instance = OpenaiProvider("http://api.example.com/", "gpt-4", "tok")

instance.request("hello", 5.0)

assert str(script.requests[0].url) == URL
instance.close()
```
- **Sufficiency**: A base URL with a trailing slash gives the same endpoint.

#### Cell group: `sententia/index`

##### File: `tests/index/test_settings.py`

#### `test_index_settings_accept_the_boundaries` (3 cases)
- **Setup**: the shared fixtures only
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize(
    "kwargs", [{"chunk_overlap": 0}, {"chunk_overlap": 599}, {"chunk_size": 1, "chunk_overlap": 0}]
)
def test_index_settings_accept_the_boundaries(kwargs) -> None:
    assert IndexSettings(**kwargs).chunk_overlap == kwargs["chunk_overlap"]
```
- **Sufficiency**: An overlap of zero and an overlap just below the size are valid — the rule is strict only where the contract says so.

##### File: `tests/index/test_indexer.py`

#### `test_index_reports_obsolete_metadata_file`
- **Setup**: `knowledge_base`, `tmp_path`, `caplog`
- **Input**: `Index(Storage(str(tmp_path)), str(path))`
```python
path = tmp_path / "index.bin"
Path(f"{path}.meta").write_text("[]", encoding="utf-8")
caplog.set_level(logging.INFO)

Index(Storage(str(tmp_path)), str(path))

(record,) = [record for record in caplog.records if record.message == "obsolete metadata file ignored"]
assert record.path == str(path) + ".meta"
assert Path(f"{path}.meta").exists()
```
- **Sufficiency**: A `*.meta` file of an earlier version is ignored, left on disk and reported once (LOG-2).

#### `test_is_stale_ignores_a_file_that_cannot_be_read`
- **Setup**: `knowledge_base`, `write`, `tmp_path`
- **Input**: `Index(Storage(str(tmp_path)))`
```python
locked = write("locked.md", "# Locked\n\nHidden words.")
locked.chmod(0o000)
try:
    index = Index(Storage(str(tmp_path)))

    assert index.is_stale() is False
    locked.chmod(0o644)
    assert index.is_stale() is True
finally:
    locked.chmod(0o644)
```
- **Sufficiency**: A file that cannot be read is left out of the comparison; it makes the index stale only once it can be read.

#### `test_refresh_without_changes_returns_false`
- **Setup**: `index`, `caplog`, `fake_embedder`
- **Input**: `index.refresh()`
```python
caplog.set_level(logging.INFO)
built = len(fake_embedder.batches)

assert index.refresh() is False

assert events(caplog) == [("INFO", "index check")]
assert len(fake_embedder.batches) == built
```
- **Sufficiency**: A current index is not rebuilt — no call of the model — and `False` is reported.

#### `test_refresh_discards_a_rebuild_when_files_change_meanwhile`
- **Setup**: `knowledge_base`, `write`, `tmp_path`, `gated`, `caplog`
- **Input**: `Index(storage)`
```python
caplog.set_level(logging.INFO)
storage, gate = gated()
index = Index(storage)
write("auth.md", CHANGED)
caplog.clear()
gate.arm(4)  # the check reads 1-2, the build reads 3-4: the build is blocked on its second file
outcomes: list[bool] = []
thread = run(lambda: outcomes.append(index.refresh()))
try:
    assert gate.reached.wait(5)
    write("auth.md", "# Auth\n\nChanged again while building.")
finally:
    gate.release.set()
    thread.join(5)

assert outcomes == [False]
assert events(caplog) == [
    ("INFO", "index check"),
    ("WARNING", "rebuild discarded: the knowledge base changed during the build"),
]
assert AUTH_TEXT in texts(index)
assert index.health()["stale"] is True
caplog.clear()

assert index.refresh() is True

assert "Changed again" in texts(index)
assert events(caplog) == [("INFO", "index check"), ("INFO", "index rebuilt")]
```
- **Sufficiency**: A rebuild during which the files change is neither published nor saved: `False`, a warning, the old index in use, `stale` true, and the next refresh publishes the new files (IDX-8).

#### `test_refresh_after_failed_save_repeats_only_the_save`
- **Setup**: `knowledge_base`, `tmp_path`, `failing_save`, `monkeypatch`, `fake_embedder`
- **Input**: `Index(Storage(str(tmp_path)), str(path))`
```python
path = tmp_path / "index.bin"
failing_save()
index = Index(Storage(str(tmp_path)), str(path))
built = len(fake_embedder.batches)
monkeypatch.undo()

assert index.refresh() is False

assert len(fake_embedder.batches) == built
assert path.exists()
assert index.health()["status"] == "ok"
```
- **Sufficiency**: The next refresh repeats only the save — nothing is embedded again — and reports `False` (D6).

#### `test_refresh_calls_are_serialized`
- **Setup**: `knowledge_base`, `write`, `tmp_path`, `gated`
- **Input**: `Index(storage)`
```python
storage, gate = gated()
index = Index(storage)
write("auth.md", CHANGED)
gate.arm(3)  # the first refresh is blocked on the first read of its build
outcomes: list[tuple[str, bool]] = []
threads = [
    threading.Thread(target=lambda label=label: outcomes.append((label, index.refresh())))
    for label in ("first", "second")
]
threads[0].start()
try:
    assert gate.reached.wait(5)
    threads[1].start()
    time.sleep(0.2)
    assert gate.reads == 3  # the second refresh has not read a file: it waits for the first
finally:
    gate.release.set()
    for thread in threads:
        thread.join(5)

assert sorted(outcomes) == [("first", True), ("second", False)]
assert gate.max_active == 1
```
- **Sufficiency**: A second refresh waits for the first and then finds nothing to do; one file read at a time proves that no rebuild ran in parallel (IDX-9).

#### `test_search_during_rebuild_is_served_from_the_index_in_use`
- **Setup**: `knowledge_base`, `write`, `tmp_path`, `gated`
- **Input**: `Index(storage)`
```python
storage, gate = gated()
index = Index(storage)
write("auth.md", CHANGED)
gate.arm(3)
thread = run(index.refresh)
try:
    assert gate.reached.wait(5)
    results = index.search("authorization")
    health = index.health()
finally:
    gate.release.set()
    thread.join(5)

assert [item["source"] for item in results] == ["auth.md", "docs/setup.md"]
assert AUTH_TEXT in texts_of(results)
assert (health["stale"], health["chunks"]) == (True, 2)
assert CHANGED_TEXT in texts(index)
```
- **Sufficiency**: While a rebuild is blocked inside its build, a search answers from the previous index and the health report does not wait (IDX-7, OPS-3).

#### `test_index_directory_reports_stale_when_files_change`
- **Setup**: `knowledge_base`, `tmp_path`
- **Input**: `Index(Storage(str(tmp_path)))`
```python
index = Index(Storage(str(tmp_path)))
(tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")

index.index_directory()

assert index.health()["stale"] is False
assert CHANGED_TEXT in texts(index)
```
- **Sufficiency**: A forced rebuild after a change publishes the new content and reports it current.

#### `test_health_answers_while_a_rebuild_is_blocked`
- **Setup**: `knowledge_base`, `write`, `tmp_path`, `gated`
- **Input**: `Index(storage)`
```python
storage, gate = gated()
index = Index(storage)
write("auth.md", CHANGED)
gate.arm(3)
thread = run(index.refresh)
try:
    assert gate.reached.wait(5)
    started = time.monotonic()
    health = index.health()
    assert time.monotonic() - started < 1
finally:
    gate.release.set()
    thread.join(5)

assert (health["status"], health["chunks"], health["stale"]) == ("ok", 2, True)
```
- **Sufficiency**: The report is returned at once while a rebuild is blocked — it never waits (OPS-3).

#### `test_search_on_an_empty_index_returns_nothing`
- **Setup**: `tmp_path`
- **Input**: `Index(Storage(str(tmp_path)))`
```python
index = Index(Storage(str(tmp_path)))

assert index.search("anything") == []
assert index.search("anything", 50) == []
```
- **Sufficiency**: An empty index answers an empty list whatever the number asked.

#### `test_search_with_top_zero_or_negative`
- **Setup**: `index`
- **Input**: `index.search("authorization", 0)`
```python
assert index.search("authorization", 0) == []
assert index.search("authorization", -3) == []
```
- **Sufficiency**: Zero and a negative number give an empty list instead of the error of the vector library.

#### `test_search_with_top_above_the_number_of_chunks`
- **Setup**: `index`
- **Input**: `index.search("authorization", 50)`
```python
assert len(index.search("authorization", 50)) == 2
```
- **Sufficiency**: Asking for more chunks than there are gives every chunk and no padding.

#### `test_empty_directory_gives_an_empty_index`
- **Setup**: `tmp_path`, `fake_embedder`
- **Input**: `Index(Storage(str(tmp_path)))`
```python
index = Index(Storage(str(tmp_path)))

assert index.chunks == []
assert fake_embedder.batches == [["probe"]]
assert index.search("anything") == []
assert index.health()["chunks"] == 0
```
- **Sufficiency**: An empty knowledge base gives an empty index; one probe embedding supplies the number of dimensions.

#### `test_file_with_broken_encoding_stays_in_the_fingerprint`
- **Setup**: `knowledge_base`, `write`, `tmp_path`
- **Input**: `Index(Storage(str(tmp_path)))`
```python
(tmp_path / "broken.md").write_bytes(b"\xff\xfe not text")
index = Index(Storage(str(tmp_path)))

assert index.is_stale() is False
(tmp_path / "broken.md").write_bytes(b"\xfe\xff other bytes")

assert index.is_stale() is True
```
- **Sufficiency**: A readable file of broken encoding is part of the identity: a change in it makes the index stale, and an unchanged one does not rebuild at every check.

#### `test_index_warns_when_a_non_empty_index_becomes_empty`
- **Setup**: `knowledge_base`, `tmp_path`, `caplog`
- **Input**: `Index(Storage(str(tmp_path)))`
```python
index = Index(Storage(str(tmp_path)))
caplog.set_level(logging.WARNING)
caplog.clear()
(tmp_path / "auth.md").unlink()
(tmp_path / "docs" / "setup.md").unlink()

index.refresh()

(record,) = caplog.records
assert record.message == "non-empty index replaced by an empty one"
assert index.chunks == []
```
- **Sufficiency**: An index that becomes empty is reported once as a warning (D36).

#### `test_first_build_with_changing_base_publishes_a_stale_index`
- **Setup**: `knowledge_base`, `tmp_path`, `gated`, `caplog`
- **Input**: `Index(storage, str(path))`
```python
caplog.set_level(logging.INFO)
storage, gate = gated()
path = tmp_path / "index.bin"
gate.arm(2)  # the build reads 1-2: it is blocked on its second file
holders: list[Index] = []
thread = run(lambda: holders.append(Index(storage, str(path))))
try:
    assert gate.reached.wait(5)
    (tmp_path / "auth.md").write_text(CHANGED, encoding="utf-8")
finally:
    gate.release.set()
    thread.join(5)

assert not path.exists()
assert holders[0].health()["stale"] is True
assert AUTH_TEXT in texts(holders[0])
(record,) = [record for record in caplog.records if record.message == "index built"]
assert (record.files, record.stale) == (2, True)
```
- **Sufficiency**: When the files change during the first build and nothing was usable, the result is published as stale and not saved (D8).

#### Cell group: `sententia/rag`

##### File: `tests/rag/test_rag.py`

#### `test_sources_are_unique_in_the_order_of_the_chunks`
- **Setup**: `knowledge_base`, `tmp_path`, `recording_provider`
- **Input**: `RagPipeline(index, recording_provider())`
```python
index = Index(Storage(str(tmp_path)), settings=IndexSettings(chunk_size=20, chunk_overlap=5))
pipeline = RagPipeline(index, recording_provider())

assert pipeline.ask("authorization")["sources"] == ["auth.md", "docs/setup.md"]
```
- **Sufficiency**: With several chunks from one file the sources stay unique and in the order of the chunks.

#### `test_substitution_is_one_pass`
- **Setup**: `write`, `tmp_path`, `recording_provider`
- **Input**: `RagPipeline(Index(Storage(str(tmp_path))), provider, prompt_template="{context}|{fallback}|{query}")`
```python
write("tricky.md", "A chunk that mentions {fallback} and {query} as plain text.")
provider = recording_provider()
pipeline = RagPipeline(Index(Storage(str(tmp_path))), provider, prompt_template="{context}|{fallback}|{query}")

pipeline.ask("anything", 1)

assert provider.prompts == [
    "A chunk that mentions {fallback} and {query} as plain text.|"
    "Недостаточно данных для ответа на данный вопрос|anything"
]
```
- **Sufficiency**: A chunk that itself contains `{fallback}` or `{query}` is not substituted — three `replace` calls in a row would rewrite the context.

#### `test_template_keeps_a_dollar_name_as_text`
- **Setup**: `index`, `recording_provider`
- **Input**: `RagPipeline(index, provider, prompt_template="${HOME} stays; {query}; {context}", default_top=1)`
```python
provider = recording_provider()
pipeline = RagPipeline(index, provider, prompt_template="${HOME} stays; {query}; {context}", default_top=1)

pipeline.ask("authorization")

assert provider.prompts[0].startswith("${HOME} stays; authorization; ")
```
- **Sufficiency**: `${HOME}` in a template is plain text; only the three placeholders are replaced.

#### `test_every_occurrence_is_replaced`
- **Setup**: `index`, `recording_provider`
- **Input**: `RagPipeline(index, provider, prompt_template="{query}|{query}|{fallback}|{context}", default_top=1)`
```python
provider = recording_provider()
pipeline = RagPipeline(index, provider, prompt_template="{query}|{query}|{fallback}|{context}", default_top=1)

pipeline.ask("authorization")

assert provider.prompts == [
    f"authorization|authorization|{DEFAULT_NO_ANSWER}|Auth\n\nAuthorization uses OAuth two."
]
```
- **Sufficiency**: Every occurrence of a placeholder is replaced.

#### Cell group: `sententia/app`

##### File: `tests/app/test_periodic.py`

#### `test_periodic_job_stop_ends_the_waiting`
- **Setup**: `tick`
- **Input**: `PeriodicJob(tick, 0.02)`
```python
job = PeriodicJob(tick, 0.02)
job.start()
time.sleep(0.07)
job.stop()
time.sleep(0.05)  # a run that was in course at the stop ends undisturbed
count = len(tick.times)
time.sleep(0.1)

assert len(tick.times) == count
assert not any(
    thread.name == "sententia-periodic-job" and thread.is_alive() for thread in threading.enumerate()
)
```
- **Sufficiency**: After the stop no further run starts and the thread ends; a run in course is left to finish.

#### `test_periodic_job_start_twice_runs_one_thread`
- **Setup**: `tick`
- **Input**: `PeriodicJob(tick, 0.02)`
```python
job = PeriodicJob(tick, 0.02)
job.start()

job.start()
time.sleep(0.07)
job.stop()

assert len([thread for thread in threading.enumerate() if thread.name == "sententia-periodic-job"]) == 1
```
- **Sufficiency**: A second `start()` adds no second thread.

##### File: `tests/app/test_app.py`

#### `test_health_without_source_answers_ok`
- **Setup**: the shared fixtures only
- **Input**: `SententiaApp()`
```python
app = SententiaApp()
app._register_health_route()

with TestClient(app._app) as client:
    response = client.get("/health")

assert (response.status_code, response.json()) == (200, {"status": "ok"})
```
- **Sufficiency**: Without a health source the body is the status OK and nothing else.

#### `test_build_mcp_server_passes_only_what_is_set`
- **Setup**: `tmp_path`
- **Input**: `SententiaApp()`
```python
app = SententiaApp()
app.add_mcp_tool(FilesTool(Storage(str(tmp_path))))

info, instructions = connect_legacy(app.build_mcp_server())

assert info.model_dump(by_alias=True, exclude_none=True) == {"name": "Sententia", "version": ""}
assert instructions is None
```
- **Sufficiency**: Without server metadata the client learns the name only — no empty title, no instructions, no icons.

#### `test_build_mcp_server_reports_an_empty_version_as_zero`
- **Setup**: `tmp_path`
- **Input**: `SententiaApp(server_info=McpServerInfo())`
```python
app = SententiaApp(server_info=McpServerInfo())
app.add_mcp_tool(FilesTool(Storage(str(tmp_path))))
server = app.build_mcp_server()

info, instructions = connect_legacy(server)

assert info.model_dump(by_alias=True, exclude_none=True) == {"name": "Sententia", "version": "0.0.0"}
assert instructions is None
assert server.icons is None
```
- **Sufficiency**: An empty version reaches the client as `0.0.0` (D26).

#### `test_mcp_empty_search_gives_the_text_of_an_empty_list`
- **Setup**: `tmp_path`
- **Input**: `SententiaApp()`
```python
app = SententiaApp()
app.add_mcp_tool(SearchTool(Index(Storage(str(tmp_path)))))

result = call(app.build_mcp_server(), "search", {"query": "anything"})

assert [block.text for block in result.content] == ["[]"]
```
- **Sufficiency**: An empty search gives the text `[]`, not an empty content (D27).

#### `test_run_applies_the_logging_configuration_of_a_host`
- **Setup**: `monkeypatch`
- **Input**: `SententiaApp().run(logging_config=config)`
```python
applied: list[Any] = []
monkeypatch.setattr(UVICORN_RUN, lambda _app, **_kwargs: None)
monkeypatch.setattr("sententia.app.app.apply_logging_config", applied.append)
config = {"version": 1}

SententiaApp().run(logging_config=config)
SententiaApp().run()

assert applied == [config]
```
- **Sufficiency**: A configuration of a host is applied once; without one nothing is applied (LOG-3).

#### `test_run_without_interval_starts_no_job`
- **Setup**: `monkeypatch`
- **Input**: `SententiaApp(periodic_job=lambda: runs.append(1)).run()`
```python
runs: list[int] = []
monkeypatch.setattr(UVICORN_RUN, lambda _app, **_kwargs: None)

SententiaApp(periodic_job=lambda: runs.append(1)).run()

assert runs == []
assert job_threads() == []
```
- **Sufficiency**: With the default interval of zero no thread is started — a host decides itself when to refresh.

#### Cell group: `sententia/api/search, sententia/api/files, sententia/api/ask`

##### File: `tests/api/search/test_models.py`

#### `test_search_request_accepts_the_boundaries` (2 cases)
- **Setup**: the shared fixtures only
- **Input**: one row of the parametrized table in the code block for each case
```python
@pytest.mark.parametrize("top", [1, 100])
def test_search_request_accepts_the_boundaries(top) -> None:
    assert SearchRequest(top=top).top == top
```
- **Sufficiency**: One and one hundred are valid numbers of results.

##### File: `tests/api/search/test_search.py`

#### `test_search_resource_without_results_writes_a_record_without_score`
- **Setup**: `tmp_path`, `request_log`
- **Input**: `SearchResource(Index(Storage(str(tmp_path))))`
```python
from sententia.index import Index  # noqa: PLC0415
from sententia.storage import Storage  # noqa: PLC0415

resource = SearchResource(Index(Storage(str(tmp_path))))

response = resource.post(SearchRequest(query="anything"))

assert response.results == []
completed, (level, message, fields) = request_log()
assert completed[2] == {"operation": "search", "top": 10, "results": 0}
assert (level, message) == ("DEBUG", "request details")
assert fields == {"operation": "search", "query": "anything", "response": {"results": []}}
```
- **Sufficiency**: A search without results writes no score field and an empty response.

#### Cell group: `sententia (root) and the cells together`

##### File: `tests/test_main.py`

#### `test_main_warns_about_unknown_variables`
- **Setup**: `service`, `assembly`, `knowledge_base`, `capsys`
- **Input**: `main([])`
```python
service(FOO="1")

main([])

warnings = [record for record in stderr_records(capsys) if record["level"] == "WARNING"]
assert [(record["message"], record["variables"]) for record in warnings] == [
    ("unknown settings variables", ["SENTENTIA_FOO"])
]
```
- **Sufficiency**: An unknown variable gives one warning with its name and the service starts (CFG-8).

#### `test_main_warns_when_the_version_is_unknown`
- **Setup**: `service`, `assembly`, `knowledge_base`, `capsys`, `monkeypatch`
- **Input**: `main([])`
```python
def missing(name: str) -> str:
    raise PackageNotFoundError(name)

monkeypatch.setattr("sententia.__main__.version", missing)

main([])

warnings = [record for record in stderr_records(capsys) if record["level"] == "WARNING"]
assert [record["message"] for record in warnings] == [
    "version of the package is unknown; the server reports 0.0.0"
]
assert assembly["container"].kwargs["server_info"].version == "0.0.0"
```
- **Sufficiency**: Without the version of the package the server reports `0.0.0` and warns once (D26).

#### `test_main_reads_sys_argv_by_default`
- **Setup**: `service`, `assembly`, `knowledge_base`, `monkeypatch`
- **Input**: `main()`
```python
monkeypatch.setattr(sys, "argv", ["sententia", "--port", "9200"])

main()

assert assembly["run"] == {"host": "0.0.0.0", "port": 9200}
```
- **Sufficiency**: `argv=None` reads the command line of the process.

---

## Additional Instructions for the Implementation Agent

**CODEMANIFEST files are read-only.** A mismatch between the code and the contract is fixed in the code. The one contract edit of this stage (the empty prefixes) is already applied and linted.

### Names the test suite relies on

The tests patch, read and import the following names. They are internal — no contract names them — and the implementation must provide them exactly as written, or a test of this design cannot be written as specified.

- Names imported into a module, which a test replaces through the module: `uvicorn` in `sententia/app/app.py`; `apply_logging_config` in `sententia/app/app.py` (imported from `..observability`); `monotonic` in `sententia/observability/records.py`; `sleep` and `monotonic` in `sententia/llm/provider/provider.py` (`from time import monotonic, sleep`); `httpx` in `sententia/llm/provider/provider.py` (the providers get their client through `httpx.Client` of that module); `os` in `sententia/index/indexer.py`; `version` in `sententia/__main__.py` (`from importlib.metadata import version`).
- Facade attributes that the entry point resolves at call time: `SententiaApp` on `sententia.app`, `Storage` on `sententia.storage`, `Index` on `sententia.index`, `OpenaiProvider` and `AnthropicProvider` on `sententia.llm`, `RagPipeline` on `sententia.rag`. The entry point imports them inside its functions, as it does today.
- Private attributes: `SententiaApp._app` — the FastAPI application; `SententiaApp._register_health_route()` — puts the health route on that application when it is not there yet (called by `run()`); `Provider._places` — the `threading.BoundedSemaphore(8)` that belongs to the class and is shared by every provider.
- Public attributes: `Index.storage`, `Index.index_path`, `Index.index` (the vector index in use or `None`), `Index.chunks` (a list of copies of the chunks in use), `Provider.client`.
- Attributes of the errors: `message` on `SententiaConfigError`, `IndexBuildError`, `LLMProviderError`; `retryable` and `retry_after` on `LLMProviderError`.
- Fields of log records, passed through `extra`: `files`, `chunks`, `duration_ms`, `stale`, `path`, `reason`, `attempt`, `provider`, `pause`, `body`, `timeout`, `status`, `operation`, `top`, `results`, `error`, `query`, `best_score`, `response`, `mode`, `host`, `port`, `variables`.
- Messages on the error stream of the entry point: the lines of `error.message`; `sententia: the server failed to start` when the server ends the process with a `SystemExit` that is not the parser's; `sententia: <Class>: <error>` for any other failure, with the record `service failed to start` at ERROR in the log.

### What the lint of the prototype taught

The code of the prototype and its tests pass `ruff check` and `ruff format --check` with the rules of the project after the platform change. These points needed attention and will need it again:

- A signature that is the contract and has more than five parameters is suppressed on its `def` line with `# noqa: PLR0913, PLR0917`: `SententiaApp.__init__`, `Provider.__init__`, `log_request`, `ask`. A parameter that is the contract and is not used gets `# noqa: ARG002`: the `request` of `health`, the `error` of the default `expected_failure`. The hook of pydantic-settings names its unused parameters with a leading underscore (`_settings_cls`, `**_other`).
- `429` compared with a literal is a magic value (`PLR2004`): name it (`TOO_MANY_REQUESTS = 429`), as the number of places and the budget of sixty seconds are named.
- A facade re-exports through `__all__`, as the cells do today; an import that is not re-exported and not used is an error (`F401`).
- `os.replace` is reported by the rule of pathlib (`PTH105`): use `Path(temporary).replace(path)`. `try`/`except`/`pass` is `contextlib.suppress(Exception)`. An annotation in quotes is not needed under `from __future__ import annotations` (`UP037`).
- In tests: a pattern with metacharacters passed to `match=` is a raw string (`RUF043`); `pytest.raises(ValueError)` and `pytest.raises(OSError)` always carry `match=` (`PT011`); a symbolic link is `Path.symlink_to` (`PTH211`); a file is opened with `Path.open` (`PTH123`); a percent format is an f-string (`UP031`); a mutable class attribute is annotated `ClassVar` (`RUF012`); an unused parameter of a lambda starts with an underscore (`ARG005`); a property read for its exception is assigned (`_ = tool.name`, `B018`); a comment uses an ASCII hyphen and not an en dash (`RUF003`).
- The per-file ignores of `pyproject.toml` stay as they are: `RUF001` for the tests (a literal that mixes Latin chunk text with the Cyrillic prompt is reported) and for `sententia/rag/rag.py`.

### Platform — outside every cell

- `pyproject.toml`: `requires-python = ">=3.11"`; remove the classifier `Programming Language :: Python :: 3.10`; `[tool.ruff] target-version = "py311"`; drop `"UP045"` from the ignore list (D21). The declared minimum versions become honest: `mcp>=2.4.0,<3` (was `mcp>=1.27.0`), `pydantic>=2.12` (was `>=2.0`), `uvicorn>=0.31.1` (was `>=0.20`), `pydantic-settings>=2.7` (was `>=2.0`), and `python-dotenv>=1.0.1` becomes a direct dependency (D21, D22). `fastapi`, `httpx`, `faiss-cpu`, `sentence-transformers` and `numpy` stay as they are. No test library is added: the tests use `asyncio` of the standard library and pytest's own fixtures.
- `.github/workflows/tests.yml`: the matrix loses `3.10` — `python-versions: '["3.11", "3.12", "3.13", "3.14"]'`.
- `.goga/usages/conventions.md` and the thirteen practice files under `.goga/usages/cooks/` are already updated in the working tree; they are not touched (twelve were created or updated for this change, `text_splitting.md` stayed as it was).

### Tests of today

The suite of today asserts the behaviour that this change replaces. It is replaced file by file:

| File of today | What happens to it |
|--------------|--------------------|
| `tests/conftest.py` | Replaced: the stand-in for the embedding model gives deterministic vectors and records its calls; the mock of FAISS is removed — the real library is used |
| `tests/observability/`, `tests/app/conftest.py` | New: the three files of the observability cell; the fixtures of the container tests |
| `tests/observability/` (three files) | New directory with `__init__.py` |
| `tests/config/test_config.py` | Replaced; `test_errors.py` is new |
| `tests/cli/test_cli.py` | Replaced |
| `tests/endpoints/test_endpoints.py` | Replaced by `test_rest.py` and `test_mcp.py` |
| `tests/storage/test_storage.py` | Replaced |
| `tests/llm/provider/test_provider.py` | Replaced; `test_errors.py` and `test_retry.py` are new; `tests/llm/conftest.py` (the scripted HTTP transport) is new |
| `tests/llm/openai/test_provider.py`, `tests/llm/anthropic/test_provider.py` | Replaced |
| `tests/index/test_index.py`, `tests/index/test_index_in_memory.py`, `tests/index/conftest.py` (empty) | Replaced by `test_indexer.py`, `test_settings.py`, `test_errors.py` and a `conftest.py` with the gate |
| `tests/rag/test_rag.py` | Replaced |
| `tests/app/test_app.py` | Replaced; `test_models.py` and `test_periodic.py` are new; a `conftest.py` with the containers is new |
| `tests/api/ask/test_ask.py`, `tests/api/files/test_files.py`, `tests/api/search/test_search.py` | Replaced; a `test_models.py` is new next to each |
| `tests/mcp/ask/test_ask.py`, `tests/mcp/files/test_files.py`, `tests/mcp/search/test_search.py` | Replaced; a `test_models.py` is new next to each |
| `tests/mcp/test_integration.py` | Removed — it asserts `FastMCP`; the end-to-end scenarios of MCP mode are in `tests/test_mcp_integration.py` |
| `tests/test_main.py`, `tests/test_main_integration.py` | Replaced |
| `tests/test_integration.py`, `tests/test_in_memory_integration.py` | Replaced by one `tests/test_integration.py` (the scenarios of the in-memory index are in `tests/index/test_indexer.py`) |
| `tests/test_mcp_integration.py` | New |

After the change the suite holds 37 test files with 337 test functions — 444 test cases with the parametrized ones.

### What has to exist before what

- The platform change comes first. From the moment `mcp>=2.4.0,<3` is declared, the MCP mode of today does not import, and `goga lint` needs the CODEMANIFEST files only.
- The cells are implemented in the order of Entity Dependencies; the tests of a cell are written with it.
- `tests/conftest.py` is replaced before the first test of a cell that embeds something is run: the mock of FAISS in the file of today has no `serialize_index`, and its random vectors make no assertion about the nearest chunk possible.
- The documentation is written with the cell it describes, not at the end.

### Documentation (DOC-1)

The pages describe the service as it is after the change. What each one has to say:

- `README.md`: the start without arguments from `.env`; the command line as optional overrides only (the table of today marks four arguments as required); the whole list of settings in one table; `GET /health` with its fields; the structured logs; the single index file; the directory exclusions with the example list (`.git`, `.obsidian`, `.next`, `.prev`); MCP on Streamable HTTP with server metadata and tool metadata; Python 3.11 or newer.
- `docs/index.md` and `docs/getting-started.md`: the quick start from `.env`; what the start prints when it fails (a configuration error, a model that cannot be loaded) and the exit codes.
- `docs/configuration.md`: every setting of the table in `sententia/config/.usages/configuration.md` with its default and its rule; the priority command line > environment > env file > defaults; the rules of the env file (a file given explicitly must exist, a broken line is reported, no `${NAME}` substitution, a value of several lines in quotes); unknown variables; the form of an error message.
- `docs/indexing-and-search.md`: the index file (one file, three entries, atomic save); reuse only when files and settings match; `refresh()` and `is_stale()`; the periodic refresh and its interval; the failures and what the service does (fail fast at the start, degrade while running); the indexing settings — code blocks indexed by default, chunk size and overlap, the model, the prefixes that may be empty; a file that cannot be read is skipped.
- `docs/storage.md`: the directory exclusions by suffix, the matching rule and the example list; symbolic links; the errors of file access.
- `docs/llm-providers.md`: the shared client, the attempts, the growing pauses and `Retry-After`, the time budget, `LLM unavailable`; the settings `SENTENTIA_LLM_TIMEOUT`, `SENTENTIA_LLM_MAX_TOKENS`, `SENTENTIA_LLM_ATTEMPTS`.
- `docs/rag-pipeline.md`: the prompt template and its placeholders, the default template, the no-data answer without a call of the LLM, `SENTENTIA_ASK_TOP`, `SENTENTIA_RAG_PROMPT`, `SENTENTIA_RAG_NO_ANSWER`.
- `docs/mcp-tools.md`: Streamable HTTP instead of SSE; the three transport settings; the server metadata and its settings; the title and the hints of every tool; the tool errors a model receives; `GET /health` next to the endpoint.
- `docs/rest-api.md`: `GET /health`; the settings that change the answers (`top` by default, the no-data answer); the meaning of 502, 404 and 403.

### Validation commands

| Command | What it verifies |
|---------|------------------|
| `pytest tests/ -x` | The whole suite — on Python 3.11, 3.12, 3.13 and 3.14 |
| `ruff check sententia/` and `ruff format --check sententia/ tests/` | The lint and the format of the project |
| `goga lint` | 21 cells, 0 errors |
| `python -c "import sententia; [getattr(sententia, name) for name in sententia.__all__]"` | The twenty public names of the library |
| `python -c "from sententia.config import SententiaConfig; from sententia.cli import parse_cli_args"` | The two names that are exported by their cells and not by the top-level package |

### About the prototype

The algorithms, the traces and the tests of this document were exercised on a throw-away prototype outside the project tree (not a deliverable, not to be copied): 37 test files, 442 test cases, all passed on Python 3.12.16 and on Python 3.11.2 with the same versions of the libraries; the 49 cases of the configuration also pass on pydantic-settings 2.7.0; `ruff check` and `ruff format --check` clean under the configuration the platform change gives. No file of `/workspace/sententia` or `/workspace/tests` was changed by this stage apart from the approved edit of the configuration contract and its practice file.
