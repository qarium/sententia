---
status: accepted
---

# Sententia operational readiness: technical decisions

Sententia is being made operable — a fresh index, a working MCP mode, validated configuration, health and logs (PRD: `prd.md` in this directory). This record settles what the PRD left open or ambiguous: how the index is identified and kept fresh, how failures are handled, and which defaults to build on. The direction is the same everywhere: answers stay fresh and the service stays up whenever it can, the operator learns about a problem before the service starts or from `/health`, and the third-party libraries (MCP SDK, uvicorn, pydantic-settings) are used the way they work rather than against it.

## Terms

- **Sources** — the `.md` files under the data directory outside the excluded directories.
- **Source fingerprint** — what the sources contain at a given moment.
- **Index identity** — the source fingerprint and the settings an index was built from.
- **Stale** — the index in use does not match the current sources. It says nothing about the persisted file.
- **Discarded rebuild** — a rebuild started by a refresh during which the sources changed. It is not published while there is a previous index to keep (D8).
- **Degraded** — the last save attempt failed.
- **Request budget** — the time within which all attempts of one LLM request and the pauses between them must end (D32).
- **Expected failure of a tool** — one of the closed set of conditions a tool anticipates and reports to the model with its text (D34).
- **Host** — a program that embeds Sententia as a library. **Operator** — the person who runs the standalone service.

## Decisions

The core of the record is D2, D4, D6–D8, D22–D25, D28–D30, D32, D34 and D35; the other decisions refine them. D34–D38 were added after an independent review of the first version and keep their own numbers.

### Index identity and persistence

- **D1. The `idx` branch is a prototype, not a base.** Nothing is built on it and it is not merged; its tests may serve as a starting point. It holds an earlier take on index freshness, but it differs from the PRD where it matters: a rebuild is published and marked stale when the sources change during it (IDX-8: it is not published), rebuilds run from one thread only (IDX-9: they are serialized), and the persisted state is three files (IDX-3: one atomic unit).
- **D2. Sources are identified by content, never by timestamps.** The source fingerprint is the sorted set of pairs (relative path, SHA-256 of the file bytes), computed by reading the files at every check. The knowledge base is synchronized by wiki-sync, which rewrites every file at each sync, so modification times say nothing; reading the content costs milliseconds for a Markdown base.
- **D3. The identity of an index** is the source fingerprint, the indexing settings (embedding model, both prefixes, chunk size and overlap, code-block setting, directory exclusions — IDX-1) and an internal version of the storage format and of the cleaning pipeline. The version makes a future change of the pipeline cause exactly one rebuild. Not part of the identity: the revision of the model weights (a model is identified by name), the default `top`, the prompt, the LLM settings and the refresh interval.
- **D4. The persisted index is one file.** Vectors, chunks, identity and format version live in the single file at `index_path`; it is written to a temporary file in the same directory and moved into place with an atomic rename. Only one file gives the literal guarantee of IDX-3: after an interrupted save either the previous complete index or the new one is on disk. The earlier layout (`<index_path>` and `<index_path>.meta`) is not read, and the file need not open with FAISS tools directly.
- **D38. One index file belongs to one process.** Two processes pointing at the same `index_path` is not a supported setup. The file stays complete in that case — each process writes its own temporary file and the rename is atomic — but the last save wins.

### Staleness, refresh and failures

- **D5. "Stale" has one meaning everywhere** — in `is_stale()`, in the health report and in the logs: the index in use does not match the current sources. Whether the persisted file is current is a separate fact, reported by `status` and `last_save_error`.
- **D6. Memory first.** A rebuilt index is published as soon as it is built; saving comes after. When the save fails, the service keeps answering from the new index — `stale` stays false —, logs the failure at ERROR and reports `degraded` with the error text; `refresh()` raises the save error to its caller after publishing. As long as the current index is published but not saved and still matches the sources, the periodic check repeats only the save, never the rebuild; when the sources have changed, it rebuilds as usual. Without a periodic check the next call to `refresh()` does the same. After a successful save the state is `ok` again.
- **D7. `refresh()` returns `True` or `False` for normal outcomes only** — rebuilt and saved, nothing to do, rebuild discarded. Any failure, of the rebuild or of the save, is logged at ERROR and raised to the caller; the background check catches it and continues (IDX-12).
- **D8. Fail fast at start, degrade while running.**
    - No usable index at all and the first build fails: the start stops with a clear error, like the other start-up errors.
    - A usable but stale persisted index exists and the rebuild at start-up fails: the service starts on it — `stale` is true and the failure is logged at ERROR — and the periodic check repeats the attempt.
    - There is nothing to keep (no usable persisted index) and the sources change during the build: the result is published with `stale` true and is not saved. When a usable stale persisted index exists, IDX-8 applies unchanged and it stays.
    - The server listens only after the first index is ready; there is no `starting` state.
- **D9. The forced operations keep today's meaning.** `index_directory()` rebuilds and publishes without saving; `save()` and `load()` do what the caller asks. Afterwards they report staleness truthfully. In persistent mode an index published by a forced rebuild is saved by the periodic check when one runs; without it the host saves it. When the sources changed during the forced rebuild, the index is stale and the next check rebuilds it.
- **D10. Checks and concurrency.** `is_stale()` compares afresh on every call and records the result; the health report shows the most recent check whoever made it — start-up, the periodic check or a host's call. Periodic checks never overlap: the next one starts one interval after the previous one has finished. A caller that waited for another `refresh()` to finish acts by the common rules.
- **D36. A non-empty index replaced by an empty one is reported.** An empty data directory is allowed, so a lost directory — a typo in the path, an unmounted volume — looks the same as an empty knowledge base: the service rebuilds the index as empty, overwrites the persisted one and answers "no data" until the files return. A WARNING is logged when this happens, and the documentation tells the operator to watch `chunks` in the health report, not only `status`.

### Indexing, storage and RAG

- **D11. Code blocks are indexed as they are, with the fence lines removed.** Fence lines are markup and noise for search, and in a custom prompt template that wraps the context in backticks they would break the wrapping; every other cleaning step follows "markup is removed, content stays". `~~~` fences and unclosed fences are not recognized, as today. The splitting algorithm does not change, so a long code block may be cut at a chunk boundary.
- **D12. No relevance threshold.** Search returns the `top` nearest chunks whatever the score, so "nothing found" means an empty result list — in practice an empty index. For a question unrelated to the knowledge base the LLM still receives the nearest chunks, as today. A minimum score is rejected deliberately: cosine scores of relevant and irrelevant chunks overlap and depend on the model and the language, so any default would either hide existing data or change today's answers. A threshold may come back as an optional setting; the score of the best search result is logged at DEBUG, so that it can later be chosen from data.
- **D13. Prompt template placeholders.** `{context}`, `{query}` and `{fallback}` are replaced wherever they occur; any other braces are plain text and need no escaping; any other placeholder of the form `{word}` is a configuration error — almost always a typo that would leave the model without a context.
- **D14. The default prompt wraps the context and the question in `<context>` and `<question>` tags** instead of backtick fences, so that no backticks inside a chunk can break the wrapping. The rest of the prompt keeps its text. This refines RAG-2.
- **D15. Any failure to read one file skips that file** — not only a decoding error: permission denied, a broken symbolic link, a directory named `*.md`, a file removed between listing and reading. A WARNING names the file and the reason; the other files are indexed (IND-7).
- **D16. Encoding and symbolic links stay as they are.** UTF-8 only, without encoding detection. Directories reached through symbolic links are not traversed; a link to a `.md` file inside the root is indexed, a link outside the root is skipped with a warning.
- **D37. An unreadable file is reported when it is skipped, not on every check.** The WARNING of D15 belongs to the event "file skipped while indexing" and is written at every build — start-up, refresh, forced rebuild. A periodic check that only computes the fingerprint does not repeat it: when a file becomes unreadable, the fingerprint changes, the index is rebuilt and the warning is written once; then all is quiet until the file changes again.

### Configuration

- **D17. The environment file is checked.** `--env-file` given explicitly but missing or unreadable is a start-up error with the path; a line that cannot be parsed is a start-up error with the file and the line number; a missing default `.env` is fine. The settings library ignores both today, and a multi-line prompt written without quotes is cut to its first line.
- **D18. All configuration errors are reported at once**, one per line, in the order of the settings, in a fixed form `NAME: what is wrong — what is expected`. The command line prints them to stderr and exits with code 1 (argument errors of the parser keep code 2); the library raises one error with the same text.
- **D19. Every setting is validated at creation, whatever the mode** — a bad MCP path in REST mode or a prompt without `{context}` stops the start. The website URL and the icon URLs must be valid http(s) URLs; the SDK does not check them.
- **D20. Settings keep empty defaults, as the conventions require; requiredness is a validation rule of the configuration** — an empty value counts as not set. `None` stays only where the meaning is "not set": `index_path`, `llm_token`, `llm_max_tokens`, `mcp_icons`.
- **D21. Python 3.11 everywhere, with honest minimum versions**: `requires-python`, the classifiers, the conventions, the ruff target version (the `UP045` exception is dropped) and the CI matrix in `.github/workflows/tests.yml`. The declared minimum versions that `mcp` 2.4.0 raises are updated to what is really needed — `pydantic>=2.12` and `uvicorn>=0.31.1` — because a declared bound is a contract too. For the same reason `pydantic-settings` is declared from 2.7, where `NoDecode` appears, and `python-dotenv` becomes a direct dependency — the configuration reads the env file with its parser to report a broken line (D17).

### MCP and health

- **D22. The package depends on `mcp>=2.4.0,<3`.** The lower bound: 2.1.0 stops sending the text of an unexpected exception to the client (MCP-9), 2.4.0 adds `log_level=None` — the only way to keep the SDK from configuring logging itself — and requires Python 3.11. The upper bound: the open range `mcp>=1.27.0` is what broke the MCP mode.
- **D23. The LLM providers stay on `httpx`.** `mcp` 2.x depends on `httpx2`, a separate package; the two clients coexist in one process without conflict.
- **D24. The application container stays free of domain dependencies**, as its contract says today. The periodic refresh and the health report need facts about the index; the root cell hands the container a periodic job with its interval and a source of the health report. The container defines neither the job nor the fields of the report. It takes exactly one report: when there is more than one source — for example, the deployment wrapper adds the status of syncs later — the composing side combines them into that report; the container has no merge rule. The job lives from the start of the server to its stop, the same way in both modes; its first run is one interval after the start.
- **D25. Health is a built-in capability of the container with one implementation for both modes**: a FastAPI route in REST mode and a custom route of the SDK in MCP mode, on the same port and without authentication. `checked_at` is an ISO 8601 time in UTC. The report never waits for a free thread of the common pool.
- **D26. The server version comes from the package metadata.** When it is unavailable — a run from a source checkout — the server reports `0.0.0` and logs one WARNING at start; the SDK would otherwise send an empty string.
- **D27. "The same result format" of the MCP tools means the same structure and fields.** Decoration is the SDK's: compact JSON text instead of indented, the text `[]` for an empty search, no generated titles in the schemas. The structured content of `search` is wrapped as `{"result": […]}`, as in 1.x. The SDK generates no tool title, so the title is passed explicitly and equals the tool name (MCP-7).
- **D34. Expected failures of an MCP tool are declared explicitly.** The expected failures are a closed set — file not found, access denied (`files`), LLM unavailable (`ask`). They are raised as tool errors of the SDK and reach the model with their text (MCP-8). Any other exception stays an ordinary exception: the SDK hides its text from the model and logs it with a traceback at ERROR (MCP-9). Without this the migration would break MCP-8 — in SDK 1.x the text of any exception reached the model, in 2.x only that of an explicit tool error. Where the translation happens is left to the design stage (see the open points).

### Logging and LLM requests

- **D28. Standard `logging` with a JSON formatter of this project** (fields taken from `extra`) and a text formatter for development. No new dependency: uvicorn and the MCP SDK emit standard records, and a formatter is what gives all of them one shape. The conventions allow `structlog` for this case; it is not taken, and the logging rule of the conventions is amended with this change — standard `logging` with the project's JSON formatter — so that nobody is caught between the two texts.
- **D29. The log level acts on the service's own loggers** (`sententia*`); third-party loggers stay at WARNING. The format acts on the whole process.
- **D30. Records about requests are written by the adapters at the protocol boundary**, through one helper shared by REST and MCP. A request is a notion of the protocol, and a host that works with `Index` directly gets no record per call. The domain logs only its own events and failures.
- **D31. A logging configuration is a dictionary for `logging.config.dictConfig`**, applied once before the server starts — in the standalone service before the first component is created, because the records of the start-up (the index events above all) are written before the server runs and have to be in the service's format. When the host passes none, the service leaves logging untouched — so uvicorn and the SDK must be kept from applying their own defaults (`log_config=None` and `log_level=None`).
- **D32. A repeated LLM request is bounded in time.** The pause between attempts grows (half a second, then a second, and so on) up to thirty seconds; when the API sends `Retry-After`, that value is honoured within the time that remains for the request. Attempts and pauses together take at most sixty seconds, or the configured timeout when that is larger. The budget is tracked on a monotonic clock: a pause and the timeout of an attempt never exceed the time that remains, and when nothing remains the request fails as after the last attempt (LLM-4). The reason is the thread pool: every handler is synchronous and runs in a common pool of forty threads, a request waiting for the LLM holds one of them, and a synchronous handler does not notice that the client has gone away. Without the budget one request could hold a thread for about ninety seconds, or for minutes with a long `Retry-After`.
- **D33. Language of texts.** English for the model (instructions, tool descriptions, tool error texts) and for the operator (configuration errors, log messages). The default RAG prompt and the default no-data text are Russian. Both defaults are configurable.
- **D35. LLM requests cannot occupy the whole thread pool.** At most a fixed number of LLM requests run at the same time — fewer than the pool has threads. An `ask` request that gets no place fails at once with the same error as after the last attempt, instead of waiting. Search, file access and `/health` keep free threads during an LLM failure. The limit is a constant now; it may become a setting later.

## Considered options

| Decision | Rejected alternative | Why rejected |
|----------|----------------------|--------------|
| D2 | Quick path by modification time and size, reading only changed files | Misses changes: every file is rewritten at each sync, and some file systems keep one-second time resolution |
| D4 | Several files with a consistency check at load | An interruption between the renames loses the previous complete index |
| D6 | All or nothing: keep the previous index until the rebuild is saved | Stale answers for as long as the disk is broken, and a full re-embedding at every interval |
| D7 | Return `False` on a failure | A host cannot tell a failure from "nothing to do" |
| D8 | Rebuild at start until the sources stop changing | The start can hang while files are being written |
| D11 | Code blocks kept together with their fence lines | Fence lines are markup and noise for search, and they break a context wrapped in backticks |
| D12 | A minimum relevance score | Scores overlap across models and languages; a default would hide existing data or change today's answers |
| D13 | Strict `str.format` | Every brace in a prompt would need doubling |
| D16 | Encoding detection; traversing directories through symbolic links | A new dependency and less predictable results; protection against cycles |
| D17 | Leave the environment file to the settings library | Both problems are silent today |
| D18 | Stop at the first error | The operator fixes one error per restart |
| D19 | Validate only what the current mode uses | The error waits until somebody switches the mode |
| D20 | Declare the settings required in pydantic | Breaks the conventions on defaults and needs every message reformatted |
| D21 | Leave the declared minimum versions as they are | They promise combinations that cannot work: `pydantic` 2.0 does not satisfy what `mcp` 2.4.0 needs |
| D22 | `mcp>=2`, as the PRD said at first | 2.0.x sends the text of unexpected exceptions to the client; before 2.4.0 the SDK configures logging itself |
| D23 | Move the providers to `httpx2` | Rewriting providers, tests and three practices for a young library, while the two clients coexist |
| D24, D25 | Give the container the index; health as a registered REST resource; a container that merges several reports by `status` | Couples the HTTP container to the domain; MCP mode registers no REST resources; a merging container would have to know the meaning of the fields it does not define |
| D28 | `structlog` or `python-json-logger` | A new dependency, while the standard records need a formatter anyway |
| D29 | The level on the root logger | At DEBUG the log drowns in library diagnostics, and uvicorn access lines duplicate the own request records |
| D30 | Request records from a wrapper in the container, or from the domain | The container would need to know result shapes; a library host would get a record per call |
| D32 | `Retry-After` without a ceiling | A request can hold a thread of the common pool for minutes, and dozens of such requests stop search and file access |
| D32 | A ceiling of thirty seconds per wait | Simple, but a request can still hold a thread for up to 150 seconds; the budget bounds exactly what matters — the time a thread is held |
| D32 | A budget of sixty seconds whatever the timeout | A timeout above sixty seconds would be cut silently, and the setting would not work |
| D32 | An attempt always gets its full timeout | The request could outlive the budget by one timeout, and the guarantee would not hold |
| D34 | Leave the exceptions of the tools as they are | In SDK 2.x the model would receive only `Error executing tool <name>` for a missing file — MCP-8 broken |
| D35 | Accept the risk of pool exhaustion | Search and file access would stop answering during an LLM failure with dozens of waiting `ask` requests |
| D36 | Keep the persisted non-empty index when the data directory is empty | After a real deletion of all files the index would never become empty |
| D37 | A warning at every periodic check | A permanently unreadable file would produce a warning every interval |

## Consequences

- A persisted index of an earlier version is rebuilt once, at the first start. The old `<index_path>.meta` file stays on disk and is reported by one INFO line at start.
- **Every staleness check reads the whole knowledge base, and every change rebuilds everything.** A change in one file re-embeds the whole base — incremental indexing is out of the PRD's scope — and with code blocks indexed the base is larger. The build takes CPU in the same process that embeds queries and needs memory for two indexes at once. Its duration is logged; on a large base compare it with the refresh interval: changes become visible after the next check plus the build time (PRD, success criterion 3).
- **A knowledge base that changes during every build keeps the index stale.** Each build is discarded and reported as a WARNING at every check; there is no back-off.
- With a non-empty index the LLM is always called for `ask` (D12); the honest "no data" answer rests on the instruction in the prompt.
- `refresh()` raises on a failure (D7): a host that calls it handles the exception or asks `is_stale()` first. A repeated call after a failed save repeats only the save and returns `False`, because nothing was rebuilt; the state returns to `ok` regardless of the returned value.
- Two HTTP clients live in one process: `httpx` for the LLM providers and `httpx2` brought by `mcp` (D23).
- A configuration created in code is validated as well (D20): required settings must be supplied there too, so tests and library code that build a configuration are affected.
- The JSON formatter is written in this project by the conventions; the formatter of the deployment wrapper is not copied.
- MCP clients receive compact JSON text in tool results instead of indented JSON (D27).
- SDK 2.x takes the transport settings (JSON responses, stateless HTTP, endpoint path) when the server runs, not when it is created; the container passes them at start, as MCP-3 says.
- The SDK switches on protection against DNS rebinding for local hosts; check it when the service is bound to `127.0.0.1` behind a proxy.
- **An abandoned LLM request holds its thread until its budget ends** — at most sixty seconds by default: a synchronous handler does not notice that the client has gone away.
- Under a load above the limit of concurrent LLM requests, `ask` fails fast instead of waiting (D35).
- **A lost data directory looks like an empty knowledge base** (D36): the service replaces a non-empty index with an empty one and answers "no data" until the files return. A probe should watch `chunks`, not only `status`.
- The service has no authentication by design and is meant for a trusted network: it listens on all interfaces by default, and `/health` returns the text of the last save error as is — it may contain a path.
- The health report can grow without a second endpoint: the composing side adds sources to the one report it hands over (D24).
- After the migration an expected failure reaches the model only when it is declared as a tool error (D34): a new kind of expected failure has to be added to that closed set explicitly.

## Open points for the design stage

- **Where an expected failure of an MCP tool is turned into the SDK's tool error** — in the tool adapters or in the wrapper that registers them with the server. This record fixes the behaviour (D34) and leaves the placement to the design of the cells.
- **The mechanism and the value of the limit on concurrent LLM requests** (D35).
- **Variable interpolation in the env file** — python-dotenv substitutes `${NAME}` by default, with an empty string for an unknown name, while D13 promises that other braces are plain text; whether the file is read without interpolation is decided in the design of the configuration.
