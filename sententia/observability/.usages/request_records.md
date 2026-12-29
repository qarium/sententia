# Request Records

How an adapter writes the record of one request. For the code at the boundary of a protocol — REST resources and MCP
tools alike — so that both modes write the same record.

One routine writes the records: `log_request`.

## Writing the Record of a Request

Take the time when the request starts, do the work of the operation, then write the record.

```python
from time import monotonic

from sententia.observability import log_request

started_at = monotonic()
results = index.search(request.query, top=request.top)
response = SearchResponse(results=[...])
log_request(
    "search",
    {"top": request.top},
    started_at,
    results=len(results),
    query=request.query,
    best_score=results[0]["score"] if results else None,
    response=response,
)
```

## Arguments

| Argument      | Level | Meaning                                                             |
|---------------|-------|---------------------------------------------------------------------|
| `operation`   | INFO  | Name of the operation as the client sees it: `search`, `ask`, `files` |
| `params`      | INFO  | Parameters of the request by name — never the query text            |
| `started_at`  | —     | Value of the monotonic clock taken when the request started          |
| `results`     | INFO  | Number of items returned to the client; 0 when none                 |
| `error`       | INFO  | Name of an expected failure; empty when the request succeeded       |
| `query`       | DEBUG | Text of the question or the search                                  |
| `best_score`  | DEBUG | Score of the best search result                                     |
| `response`    | DEBUG | What is returned to the client                                      |

## A Request That Ends With an Expected Failure

Write the record before the failure is returned in the form of the protocol:

```python
try:
    content = storage.read_file(path)
except FileNotFoundError:
    log_request("files", {"path": path}, started_at, error="not_found")
    raise HTTPException(status_code=404, detail="File not found")
```

## Names of Expected Failures

| Name              | Operation | Failure                   |
|-------------------|-----------|---------------------------|
| `not_found`       | `files`   | The file is not found     |
| `access_denied`   | `files`   | The file cannot be read   |
| `llm_unavailable` | `ask`     | The LLM stays unavailable |

## What Is Written

One record at INFO — `request completed`, or `request failed` when an expected failure is named:

```json
{"time": "...", "level": "INFO", "logger": "sententia.observability.records", "message": "request completed", "operation": "search", "top": 10, "results": 3, "duration_ms": 42}
```

At DEBUG the same routine adds the query text, the best score and the response.

## Rules

- Every request gets one record at INFO, in REST mode and in MCP mode alike.
- The query text never appears at INFO.
- A request that ends with an unexpected failure has no record of its own: the server logs the failure at ERROR with a traceback.
