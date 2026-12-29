# FastAPI — a framework for HTTP API

## Creating an application

```python
from fastapi import FastAPI

app = FastAPI(title="Knowage API")
```

## Route registration on the application

Register a route directly on the `FastAPI` instance when the caller wants each route to appear in `app.routes` as a flat `APIRoute` with `.path` and `.methods`. Prefer this form when registering handlers bound to class instances.

```python
# endpoint — a class instance with a str property `url_rule` and a bound method `handle`
app.add_api_route(
    endpoint.url_rule,           # "/search"
    endpoint.handle,             # bound method
    methods=["POST"],
)
```

Direct registration via `app.add_api_route(...)` keeps `app.routes` flat across the supported `fastapi>=0.100` range (including 0.136.1 and 0.137.0).

## Router composition with APIRouter

Group routes into an `APIRouter` and attach the whole group to the application. Use this form when routes are assembled in a separate module and composed into the app as a unit.

```python
from fastapi import APIRouter

router = APIRouter()

router.add_api_route(
    endpoint.url_rule,           # "/search"
    endpoint.handle,             # bound method
    methods=[endpoint.method],   # ["POST"]
)

app.include_router(router)
```

In FastAPI 0.137+ (Starlette 1.x), `app.include_router(router)` keeps the attached router in `app.routes` as a lazy `_IncludedRouter` wrapper. Such entries expose neither `.path` nor `.methods` until request matching unfolds them. Do not read `app.routes` expecting a flat list of `Route`/`APIRoute` when routes are attached via `include_router` — use direct registration via `app.add_api_route(...)` instead.

## POST with body (Pydantic model)

```python
@router.post("/search", response_model=SearchResponse)
async def search(request: SearchRequest) -> SearchResponse:
    return SearchResponse(results=[])
```

## GET with path parameter

The `{param:path}` syntax captures the entire remaining URL path including forward slashes:

```python
@router.get("/files/{file_path:path}", response_model=FileResponse)
async def get_file(file_path: str) -> FileResponse:
    return FileResponse(text="...", source=file_path)
```

## Running via uvicorn

```python
import uvicorn

uvicorn.run(app, host="0.0.0.0", port=8000)
```

## Exception handling

```python
from fastapi import HTTPException

# In an endpoint — raise, never return
raise HTTPException(status_code=404, detail="File not found")

# Global exception handler
@app.exception_handler(FileNotFoundError)
async def file_not_found_handler(request, exc):
    return JSONResponse(status_code=404, content={"detail": str(exc)})
```

## Synchronous and Asynchronous Handlers

| Handler     | Runs                                                             | Waits for a worker thread |
|-------------|------------------------------------------------------------------|---------------------------|
| `def`       | In a worker thread of the anyio pool — 40 threads per event loop | Yes                       |
| `async def` | On the event loop                                                | No                        |

The pool is shared by everything synchronous in the process, the tools of the MCP SDK included. A
handler that waits — for an LLM answer, for a rebuild — holds one of its threads. A handler that has
to answer while others wait is `async def`.

## A Route That Always Answers 200

A health report is a plain route, not a REST resource: it answers HTTP 200 with a JSON body whatever
it reports, and does not wait for a worker thread.

```python
async def health() -> dict:
    return {"status": "ok"}


app.add_api_route("/health", health, methods=["GET"])
```

A dictionary returned by a handler becomes the JSON body.

## Running Under a Foreign Logging Configuration

When the logging of the process is configured by someone else — the service itself or a host —,
uvicorn must not apply its own defaults:

```python
import uvicorn

uvicorn.run(app, host="0.0.0.0", port=8000, log_config=None, access_log=False)
```

- `log_config=None`: uvicorn applies no logging configuration; logging stays as it was configured.
- `access_log=False`: uvicorn writes no access line per request. The switch is independent of the
  logging configuration and belongs to REST mode — in MCP mode the SDK starts uvicorn itself and
  does not pass it. Use it when the handlers write their own request records, so that one
  request does not appear twice.
- An unhandled exception in a handler is logged by uvicorn at ERROR with a traceback.

## Types of Starlette

`fastapi.Request` and `fastapi.Response` are the types of Starlette, re-exported by FastAPI.
`fastapi.responses` re-exports its responses — `JSONResponse`, `PlainTextResponse` and the others.