# Tasks

I have a ready set of tasks:

1. **Index actuality.** The persistent index is loaded only if it matches the files (content fingerprint), otherwise it is rebuilt; `refresh()` is safely callable from a background thread while queries are being processed (publication of the new state is atomic; if the data changes during a rebuild, the result is discarded); saving to disk is atomic.

2. **Migration to MCP 2.x.** Dependency `mcp>=2`, `requires-python >=3.11`. `SententiaApp` uses `MCPServer`; transport parameters (`json_response`, `stateless_http`, the `/mcp` path) are parameters of `SententiaApp`/the config, `host`/`port` are passed to `run()`. Update the MCP tests, README, `docs/mcp-tools.md`, `.usages/mcp.md`.

2b. **MCP metadata configuration.** Server metadata is set through configuration (ENV/.env): `SENTENTIA_MCP_TITLE` (default «Sententia»), `SENTENTIA_MCP_INSTRUCTIONS` (guidance for the model: first `search`, then `ask`; `files` — reading the source page; response language), `SENTENTIA_MCP_WEBSITE_URL` (link to the documentation), version — from the package metadata, `SENTENTIA_MCP_ICONS` (optional); they are passed to `MCPServer(name, title, instructions, website_url, version, icons)`. The `MCPTool` contract gets `title` (default = `name`) and `annotations` — for `search`/`ask`/`files` by default `readOnlyHint=True`, `idempotentHint=True`, `openWorldHint=False` (they read the local knowledge base and change nothing); `_create_wrapper` passes them to `MCPServer.tool(title=…, annotations=…)`. The metadata is visible in `initialize` and `tools/list` and is covered by tests.

3. **Configurable indexing.** The Markdown cleaning policy (code blocks are indexed by default), chunk size and overlap, the embedder model — through configuration. A broken file encoding does not crash a rebuild.

4. **Configuration from the environment.** Full configuration through `SENTENTIA_*` / `.env` without CLI flags; the flags are optional and only override. Types and requiredness are validated by the config (`Literal` for the protocol), errors — with a clear message. New settings: `ask_top`, chunk model and parameters, prompt, MCP parameters.

5. **Operations.** `GET /health` in both modes (in MCP — via `custom_route`); structured logging per conventions; `run()` lets the host set the log configuration. LLM providers reuse the HTTP client, retry requests on 429/5xx, timeouts and token limits are configurable.

6. **Storage.** Exclusions by directory suffixes (service folders of external sinks do not get into the index and `/files`).

7. **RAG.** The prompt is configurable; when the search result is empty, the LLM is not called.
