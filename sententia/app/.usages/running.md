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
