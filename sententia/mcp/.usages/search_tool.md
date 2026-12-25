# SearchTool — MCP Search Tool

## Purpose

`SearchTool` is the MCP tool that searches the knowledge base. It retrieves the chunks that match a query and returns
them with text, source and relevance score.

## Usage

```python
from sententia.mcp.search import SearchTool

tool = SearchTool(index=index)
results = tool.execute(query="how to configure authorization", top=10)
# → [SearchToolResult(text="...", source="docs/auth.md", score=0.95), ...]
```

## What an MCP Client Sees

| Element    | Value                                                                            |
|------------|----------------------------------------------------------------------------------|
| Name       | `search`                                                                         |
| Title      | `search`                                                                         |
| Hints      | Read-only, idempotent, closed-world                                              |
| Parameters | `query: str`, `top: int = 10`                                                    |
| Result     | One text block per result, each one compact JSON with `text`, `source` and `score` |

## Record of a Request

Every call writes one record at INFO with the operation `search`, the number of results asked for and found, and the
duration. The query text and the best score appear at DEBUG only.

## Rules

- The tool holds no business logic: it converts the call, searches the index and converts the result.
- The type annotations of `execute` are part of the contract: the MCP server derives the schema of the tool from them.
