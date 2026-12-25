# Semantic Search

How to find chunks of the knowledge base. For the code that answers a search request — the REST and MCP adapters — and
for a host that embeds Sententia as a library.

```python
from sententia.index import Index

index = Index(storage, "/data/index.bin")
results = index.search("how to set up authorization", top=5)
# [{"text": "...", "source": "docs/auth.md", "score": 0.95}, ...]
```

| Parameter | Type          | Default       | Meaning            |
|-----------|---------------|---------------|--------------------|
| `query`   | `str`         | —             | Text of the search |
| `top`     | `int \| None` | `default_top` | Number of results  |

## Result

A list of dictionaries sorted by `score` — the cosine similarity — from the highest:

| Key      | Type    | Meaning                       |
|----------|---------|-------------------------------|
| `text`   | `str`   | Text of the chunk             |
| `source` | `str`   | Path of the file of the chunk |
| `score`  | `float` | Cosine similarity, from 0 to 1 |

## Rules

- The query prefix of the index settings is put before the query.
- Results are not filtered by score: the `top` nearest chunks come back whatever their score. An empty list means an
  empty index.
- A search is safe during a rebuild of the index: it is served from the index in use and never mixes two indexes.
- A search does not wait for a rebuild; it waits for the embedding model at most one batch of a build.
