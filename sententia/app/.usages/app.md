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
