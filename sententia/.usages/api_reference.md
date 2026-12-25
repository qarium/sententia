# API Reference

What the REST API exchanges with its clients. Base URL: `http://<host>:<port>`. For the author of a REST client.

## POST /search

Search for relevant documents.

Request (`SearchRequest`):

```json
{"query": "text", "top": 10}
```

Response (`SearchResponse`):

```json
{"results": [{"text": "...", "source": "file.md", "score": 0.95}]}
```

Always 200; an empty knowledge base gives an empty list.

## POST /ask

Answer generation (RAG).

Request (`AskRequest`):

```json
{"query": "question text", "top": 5}
```

`top` is optional — the default of the server applies when it is not set.

Response (`AskResponse`):

```json
{"answer": "...", "sources": ["file1.md", "file2.md"]}
```

| Situation                      | Result                                                   |
|--------------------------------|----------------------------------------------------------|
| The knowledge base has no data | 200 — the no-data text as `answer`, `sources` is `[]`     |
| The LLM is unavailable         | 502                                                      |

## GET /files/<path>

File contents.

Response (`FileResponse`):

```json
{"text": "contents", "source": "path/to/file.md"}
```

| Failure                                    | Status |
|--------------------------------------------|--------|
| The file is not found or cannot be decoded | 404    |
| The file cannot be read                    | 403    |
| The path leaves the root directory         | 404    |
| The file is inside an excluded directory   | 404    |

## GET /health

The state of the service, without authentication.

```json
{"status": "ok", "last_save_error": null, "chunks": 156, "stale": false, "checked_at": "2026-12-24T16:33:14+00:00"}
```

Always 200, whatever the report says:

| Field             | Meaning                                                |
|-------------------|--------------------------------------------------------|
| `status`          | `ok`, or `degraded` while the last save attempt failed |
| `last_save_error` | `null`, or the text of the last save error             |
| `chunks`          | Number of chunks in the index in use                   |
| `stale`           | Whether the index is considered stale                  |
| `checked_at`      | Time of the last staleness check — UTC, ISO 8601       |
