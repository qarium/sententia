# MCP Tools

The MCP Server is available when started with the `--mcp` flag. Transport: Streamable HTTP at the `/mcp` endpoint.

Clients connect via SSE to `http://<host>:<port>/mcp`.

## search

Semantic search over the knowledge base.

**Title:** `search` — equal to the name.

**Hints:** read-only, idempotent, closed world — the tool only reads, can be repeated without effect and knows no world outside the knowledge base.

**Arguments:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `query` | `str` | — | Text of the search |
| `top` | `int` | `10` | Maximum number of results |

**Result:**

```json
[
  {
    "text": "Text fragment...",
    "source": "docs/auth.md",
    "score": 0.95
  }
]
```

The results are ordered by `score`, from the highest (the cosine similarity). A search that finds nothing gives `[]`.

## ask

Q&A with RAG pipeline.

**Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `query` | `str` | — | Question text |
| `top` | `int \| null` | `null` | Number of context chunks for RAG. Falls back to server default |

**Result:**

```json
{
  "answer": "To set up authentication...",
  "sources": ["docs/auth.md", "docs/setup.md"]
}
```

## files

Read file content by path.

**Title:** `files` — equal to the name.

**Hints:** read-only, idempotent, closed world — the tool only reads, can be repeated without effect and knows no world outside the knowledge base.

**Arguments:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `path` | `str` | — | Relative file path |

**Result:**

```json
{
  "text": "# Authentication\n\n...",
  "source": "docs/auth.md"
}
```

The text of the file and its path as the tool received them.

!!! error "Tool errors"
    The model receives one of two tool errors:

    - `File not found: <path>` — the file is missing, outside the knowledge base, inside an excluded directory or not decodable. The model can react, for example by finding the right path through a search.
    - `Access denied: <path>` — the file exists but cannot be read.