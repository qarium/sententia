# FilesTool — MCP File Reader Tool

## Purpose

`FilesTool` is the MCP tool that reads one file of the knowledge base by path.

## Usage

```python
from sententia.mcp.files import FilesTool

tool = FilesTool(storage=storage)
content = tool.execute(path="docs/auth.md")
# → FilesToolResult(text="# Authorization\n...", source="docs/auth.md")
```

## What an MCP Client Sees

| Element    | Value                                   |
|------------|-----------------------------------------|
| Name       | `files`                                 |
| Title      | `files`                                 |
| Hints      | Read-only, idempotent, closed-world     |
| Parameters | `path: str`                             |
| Result     | `FilesToolResult` — `text` and `source` |

## Error Handling

| Situation                                  | What the model receives                              |
|--------------------------------------------|------------------------------------------------------|
| The file is not found or cannot be decoded | A tool error: `File not found: <path>`               |
| The file cannot be read                    | A tool error: `Access denied: <path>`                |
| Any other failure                          | A generic tool error; the details go to the server log |

When the tool is called directly, `execute` raises the error of the storage — `FileNotFoundError` or `PermissionError`.
The application container turns it into the tool error at registration; `expected_failure` names the failures.

Every call writes one record at INFO with the operation `files`, the path and the duration; a failed call adds the name
of the failure.

## Rules

- The tool holds no business logic: it reads the file through the storage and converts the content.
- Only `.md` files inside the knowledge base are served; a file of an excluded directory is not found.
