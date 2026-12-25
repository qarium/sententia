# MCP Python SDK 2.x

## Purpose

The `mcp` library is the official Model Context Protocol Python SDK for building MCP servers and
clients. Sententia exposes its tools to MCP clients (Claude Desktop, Cursor, and others) over the
Streamable HTTP transport.

**Package:** `mcp>=2.4.0,<3` — requires Python >=3.11. Checked against 2.4.1.

The package brings its own HTTP client, `httpx2`. The LLM providers keep `httpx`; the two clients
live in one process without conflict.

## What Changed from 1.x

| 1.x                                                                                          | 2.x                                                                                  |
|----------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------|
| `FastMCP` from `mcp.server.fastmcp`                                                          | `MCPServer` from `mcp.server.mcpserver`; the old module raises `ModuleNotFoundError` |
| `json_response`, `stateless_http`, the path, `settings.host` and `settings.port` at creation | The transport settings, `host` and `port` are passed to `run()`                      |
| The text of any exception reached the model                                                  | Only the text of a `ToolError` reaches the model (since 2.1.0)                       |
| The SDK always configured logging                                                            | `log_level=None` leaves logging alone (since 2.4.0)                                  |

## Key Components

### MCPServer

A high-level server class: tools are Python functions registered on it, and `run()` starts it.

```python
from mcp.server.mcpserver import MCPServer

server = MCPServer(
    name="Sententia",
    title="Sententia",
    instructions="Use search first, then ask. Use files to read the full page.",
    website_url="https://qarium.github.io/sententia/",
    version="1.2.3",
    log_level=None,
)
```

| Parameter      | Default        | Description                                                            |
|----------------|----------------|------------------------------------------------------------------------|
| `name`         | `"mcp-server"` | Name that identifies the server to clients                             |
| `title`        | `None`         | Human-readable name for clients to display                             |
| `instructions` | `None`         | Guidance for the model on how to use the server                        |
| `website_url`  | `None`         | URL of the server's website                                            |
| `icons`        | `None`         | List of `Icon` for clients to display                                  |
| `version`      | `""`           | Version of the server, sent to clients                                 |
| `log_level`    | `"INFO"`       | Level the SDK configures logging at; with `None` it configures nothing |

The constructor has no `host`, no `port` and no transport settings — they are passed to `run()`.

`Icon` comes from the protocol types: `from mcp.types import Icon`. Only `src` is required. The
protocol describes it as a URI that starts with `http:`, `https:` or `data:`, but does not validate
it — the URLs are checked when the configuration of the service is created.

### Tool Definition

The type annotations of the function drive the JSON Schema of the parameters.

#### Decorator-Based Registration

```python
from mcp.types import ToolAnnotations

READ_ONLY = ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False)


@server.tool(title="Search", annotations=READ_ONLY)
def search(query: str, top: int = 10) -> list[str]:
    """Search the knowledge base."""
    return ["result-1", "result-2"]
```

#### Programmatic Registration of an Existing Method

Invoke `server.tool()` as a function and pass a callable — without decorator syntax. This pattern
registers tools that live in objects of their own:

```python
class MyTool:
    @property
    def name(self) -> str:
        return "my_tool"

    @property
    def description(self) -> str:
        return "Tool description"

    def execute(self, query: str, top: int = 5) -> list[str]:
        return ["result"]


tool = MyTool()


def wrapper(query: str, top: int = 5) -> list[str]:
    return tool.execute(query, top)


wrapper.__name__ = tool.name
wrapper.__doc__ = tool.description

server.tool(title="My tool", annotations=READ_ONLY)(wrapper)
```

`server.add_tool(wrapper, name=..., title=..., description=..., annotations=...)` registers the
same function without a decorator; `tool()` and `add_tool()` take the same metadata: `name`,
`title`, `description`, `annotations`, `icons`, `meta`, `structured_output`.

#### Wrapper Function Requirements

- Set `__name__` to the tool name exposed in the MCP protocol, or pass `name`
- Set `__doc__` to the tool description, or pass `description` — the SDK reads the docstring as the
  description
- Pass `title` explicitly: the SDK generates no title, and a tool without one has none in
  `tools/list`
- Preserve type annotations on all parameters — the SDK derives the JSON Schema from the signature
- Delegate to `tool.execute()` with the matching arguments

#### General Rules

- Both sync and async functions are supported
- A sync function runs on a worker thread of the anyio pool — 40 threads per event loop, shared
  with the sync handlers of FastAPI in the same process. A function that waits holds one of them.
- Return types — Pydantic models, dataclasses, and built-in collections — are serialized
  automatically

### Tool Metadata

`ToolAnnotations` (`from mcp.types import ToolAnnotations`) is a set of hints for the client:

| Field              | Meaning                                                                                                       |
|--------------------|---------------------------------------------------------------------------------------------------------------|
| `title`            | A human-readable title inside the annotations; the title in `tools/list` is the `title` parameter of `tool()` |
| `read_only_hint`   | The tool does not modify its environment                                                                      |
| `destructive_hint` | The tool may make destructive updates — meaningful only when `read_only_hint` is false                        |
| `idempotent_hint`  | Repeated calls with the same arguments have no additional effect                                              |
| `open_world_hint`  | The tool may interact with external entities                                                                  |

The tools of Sententia read the local knowledge base and change nothing: `read_only_hint=True`,
`idempotent_hint=True`, `open_world_hint=False`.

### Standalone Server (Streamable HTTP)

Streamable HTTP is the transport of the service. The server runs as a standalone ASGI application
through `run()`, which is synchronous and blocks until the server stops:

```python
server.run(
    transport="streamable-http",
    host="0.0.0.0",
    port=8000,
    streamable_http_path="/mcp",
    json_response=True,
    stateless_http=True,
)
```

| Parameter              | Default       | Description                              |
|------------------------|---------------|------------------------------------------|
| `host`                 | `"127.0.0.1"` | Bind address                             |
| `port`                 | `8000`        | Port                                     |
| `streamable_http_path` | `"/mcp"`      | URL path of the MCP endpoint             |
| `json_response`        | `False`       | JSON responses instead of SSE streams    |
| `stateless_http`       | `False`       | No sessions — every request stands alone |

When `host` is `127.0.0.1`, `localhost` or `::1` and no transport security is passed, the SDK
switches on protection against DNS rebinding: only these hosts and origins are accepted.

### Expected Failures of a Tool

| The tool raises     | The model receives                           | The SDK logs              |
|---------------------|----------------------------------------------|---------------------------|
| `ToolError`         | The message of the error, in an error result | INFO, without a traceback |
| Any other exception | Only `Error executing tool <name>`           | ERROR, with a traceback   |

```python
from mcp.server.mcpserver.exceptions import ToolError

raise ToolError("File not found: docs/missing.md")
```

A failure the tool expects — a missing file, an unavailable LLM — is raised as `ToolError`, so that
the model can read it and react. The text reaches the model with the prefix
`Error executing tool <name>:`. The text of any other exception stays on the server.

### Custom HTTP Routes

An HTTP route of the same application and port, outside the MCP protocol — a health check, for
example:

```python
from starlette.requests import Request
from starlette.responses import JSONResponse


@server.custom_route("/health", methods=["GET"])
async def health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})
```

- The handler is an `async` function that takes a Starlette `Request` and returns a Starlette
  `Response`. FastAPI re-exports these types: `fastapi.Request`, `fastapi.Response`,
  `fastapi.responses.JSONResponse`.
- An `async` handler runs on the event loop and does not wait for a worker thread.
- Custom routes are registered before the server starts — they are read when the application is
  built for `run()`.
- Custom routes never require authorization.

### Results of Tools

- A `str` becomes one text block as it is.
- A list or a tuple is flattened: every item is converted by the same rules. A list of Pydantic
  models becomes several text blocks, each one compact JSON.
- Anything else that is not a string becomes a text block of compact JSON.
- `None` adds no content. A structured tool answers an empty list with the text `[]`.
- A tool whose return annotation is a Pydantic model also sends structured content; a list result
  is wrapped there as `{"result": [...]}`.

## Logging

- With the default `log_level`, the SDK calls `logging.basicConfig` when the server is created.
  When the root logger has no handler, that sets its level and adds a handler of its own; when it
  already has one, nothing changes.
- With `log_level=None` nothing is configured at creation, and at start the SDK runs uvicorn with
  `log_config=None`.
- The service relies on `log_level=None`: its own logging configuration applies to the whole
  process.

## Testing Without a Network

`Client` of the SDK connects a client to the server in one process: in tests a `Server` or an
`MCPServer` instance is passed directly.

```python
from mcp import Client


async def read_tools(server):
    async with Client(server) as client:
        tools = await client.list_tools()
        result = await client.call_tool("search", {"query": "text"})


async def read_server_metadata(server):
    async with Client(server, mode="legacy") as client:
        info = client.server_info
        instructions = client.instructions
```

- `tools/list` and `tools/call` go through this client, so the tool metadata and the tool errors are
  read as a client sees them.
- In the default mode an in-process server is connected without an `initialize` handshake: the
  client asks `server/discover` and dispatches directly. A test of `initialize` needs
  `mode="legacy"`, which forces the handshake; afterwards `client.server_info` (name, title,
  website URL, icons, version) and `client.instructions` carry what the server sent.
  `client.session` gives the full session API of the client.

The public coroutines of the server work without a client as well, with one difference on a
failure:

- `await server.list_tools()` returns the tools with their titles and annotations.
- `await server.call_tool(name, arguments)` returns the result of a successful call and raises on a
  failure instead of building an error result — `ToolError` for an expected failure,
  `UnexpectedToolError` for a crash.
- The error result that the model receives is built by the protocol handler of the SDK, not by these
  coroutines.
