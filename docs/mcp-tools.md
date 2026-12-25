# MCP Tools

The MCP server is available when started with the `--mcp` flag. Transport: Streamable HTTP — the client connects to `http://<host>:<port>/mcp` over HTTP, not via SSE.

## Transport settings

| Setting | Default | Meaning |
|---------|---------|---------|
| `SENTENTIA_MCP_PATH` | `"/mcp"` | Path of the MCP endpoint |
| `SENTENTIA_MCP_JSON_RESPONSE` | `True` | JSON answers instead of a stream of events |
| `SENTENTIA_MCP_STATELESS_HTTP` | `True` | Every request stands alone, without a session |

## Server metadata

On `initialize` a client learns about the server beside its name:

| Metadata | Setting | Default |
|----------|---------|---------|
| Title | `SENTENTIA_MCP_TITLE` | `"Sententia"` |
| Instructions | `SENTENTIA_MCP_INSTRUCTIONS` | English default text |
| Website URL | `SENTENTIA_MCP_WEBSITE_URL` | `"https://qarium.github.io/sententia/"` |
| Version | the version of the package | — |
| Icons | `SENTENTIA_MCP_ICONS` | `None` |

The instructions guide the model that uses the server: search first, then ask, and read a full source page with files. An empty value is not passed to the client — the server tells only what is set; a version left empty reaches the client as `0.0.0`, and `SENTENTIA_MCP_ICONS` accepts a comma-separated list of `http` or `https` URLs.

Every tool of the server carries its title and its hints. The title of each tool equals its name. The hints are the same for all three: read-only, idempotent, closed world — the tools only read the knowledge base, a repeated call has no additional effect, and no tool knows a world outside it.

An expected failure of a tool — one its declaration names — reaches the model with its text as a tool error. Any other failure stays private: the model receives only the generic text `Error executing tool <name>`, and the traceback goes to the server log.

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

Q&A over the knowledge base — the question is answered from the indexed documents by the RAG pipeline.

**Title:** `ask` — equal to the name.

**Hints:** read-only, idempotent, closed world — the tool only reads, can be repeated without effect and knows no world outside the knowledge base.

**Arguments:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `query` | `str` | — | The question |
| `top` | `int \| null` | `null` | Number of context chunks. `null` — the number the pipeline is configured with |

**Result:**

```json
{
  "answer": "To set up authentication...",
  "sources": ["docs/auth.md", "docs/setup.md"]
}
```

The answer to the question and the paths of the files it is based on. When the knowledge base has no data for the question, the answer is the no-data text («Недостаточно данных для ответа на данный вопрос») and `sources` is empty — a regular result, not an error.

!!! error "Tool errors"
    The model receives one tool error:

    - `LLM unavailable` — the LLM did not answer: a timeout, an error status or the attempts exhausted. The question cannot be answered now; every failure of the LLM reaches the model under this one text.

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

## Health

`GET /health` lives next to the MCP endpoint on the same host and port — it is not part of the MCP protocol and never requires authorization. The answer is HTTP 200 whatever the report says, and it never waits for a rebuild or for another request; the fields of the report are described in the [REST API guide](rest-api.md#get-health).