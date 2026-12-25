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
- When the health source fails, the body is `{"status": "error"}` and nothing else; the failure is written at ERROR
  (`health source failed`) with its traceback.
- In MCP mode the route lives next to the MCP endpoint; it is not part of the MCP protocol.
