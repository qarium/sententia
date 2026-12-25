# REST API

The REST API is available when started without the `--mcp` flag. Base URL: `http://localhost:8000`.

## POST /search

Semantic search for relevant documents.

**Request:**

```json
{
  "query": "how to set up authentication",
  "top": 10
}
```

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `query` | `str` | `""` | Search query text |
| `top` | `int` | `10` | Maximum number of results; from 1 to 100 |

**Response:**

```json
{
  "results": [
    {
      "text": "Document text fragment...",
      "source": "docs/auth.md",
      "score": 0.95
    }
  ]
}
```

The results are ordered by `score`, from the highest (the cosine similarity). A search that finds nothing gives an empty list, and the status is still 200.

## POST /ask

Answer generation based on RAG (search + LLM).

**Request:**

```json
{
  "query": "how to set up authentication?",
  "top": 5
}
```

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `query` | `str` | `""` | User question text |
| `top` | `int \| null` | `null` | Number of context chunks. `null` — the number the pipeline is configured with |

**Response:**

```json
{
  "answer": "To set up authentication...",
  "sources": ["docs/auth.md", "docs/setup.md"]
}
```

The status is always 200 for a question that can be served. A question the knowledge base has no data for is a regular answer: `answer` is the no-data text `"Недостаточно данных для ответа на данный вопрос"` and `sources` is empty.

| Code | Meaning |
|------|---------|
| 200 | The answer and the paths of the files it is based on; without data — the no-data text and no source |
| 502 | The LLM failed; `detail` is the text of the error — `LLM unavailable` after the attempts |

The detail of an error is the same text an MCP client receives for the same failure.

## GET /files/{path}

Get file content by relative path.

**Response:**

```json
{
  "text": "# Authentication\n\n...",
  "source": "docs/auth.md"
}
```

| Code | Meaning |
|------|---------|
| 200 | The file was read; `text` is its content, `source` is its path in the knowledge base |
| 404 | The file is not found — a missing file, a path outside the knowledge base, a file of an excluded directory, a file with another extension — or its bytes are not valid UTF-8; `detail` is the text of the storage error, e.g. `File not found: <path>` |
| 403 | The file cannot be read; `detail` is `Access denied: <path>` |

The detail of an error is the same text an MCP client receives for the same failure.

## GET /health

Liveness of the service. The endpoint answers with the status 200 whatever the report says — a probe reads the body to learn the state. It is part of the application container: it answers in both modes, REST and MCP, on the same host and port, without authentication.

**Response:**

```json
{
  "status": "ok",
  "last_save_error": null,
  "chunks": 156,
  "stale": false,
  "checked_at": "2026-12-24T16:33:14+00:00"
}
```

| Field | Meaning |
|-------|---------|
| `status` | `ok`, or `degraded` since a failed save of the index until a save succeeds |
| `last_save_error` | The text of the last failed save of the index; `null` — none |
| `chunks` | The number of chunks of the index in use |
| `stale` | Whether the knowledge base changed since the index was built |
| `checked_at` | The time of the last staleness check in UTC, ISO 8601 |

The fields above are the report of the index of Sententia. The answer describes the state as it was at the last check — it never waits for a rebuild of the index or for another request.