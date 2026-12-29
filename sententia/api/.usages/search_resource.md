# SearchResource — REST Search Resource

## Purpose

`SearchResource` is the REST adapter of the search (POST /search). It takes a `SearchRequest`, delegates the search to
the index and returns a `SearchResponse`.

## Usage

```python
from sententia.api.search import SearchRequest, SearchResource, SearchResponse

resource = SearchResource(index=index)
response = resource.post(SearchRequest(query="как настроить авторизацию?", top=10))
for item in response.results:
    print(item.source, item.score, item.text[:80])
```

## Constructor Parameters

- `index: Index` — the index the search runs on

## Request Model

`SearchRequest`:

- `query: str` — search query string (defaults to `""`)
- `top: int` — number of results, range 1–100 (defaults to `10`)

## Response Model

`SearchResponse`:

- `results: list[SearchResultItem]` — the results, sorted by score from the highest

`SearchResultItem`:

- `text: str` — text of the chunk
- `source: str` — path of the file the chunk comes from
- `score: float` — relevance score

## Record of a Request

Every request writes one record at INFO with the operation `search`, the number of results asked for and found, and the
duration. The query text and the best score appear at DEBUG only.

## Rules

- The resource holds no business logic: it converts the request, calls the index and converts the result.
- The status is always 200 — a search does not fail on an empty knowledge base, it returns no results.
