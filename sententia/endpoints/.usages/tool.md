# MCPTool — Abstract Base for MCP Tools

## Purpose

`MCPTool` is the abstract base class of the MCP tools of the service. A concrete tool is its specialization: it names
itself, describes itself and executes one operation. For the code that adds a tool to the MCP server.

## Usage

Subclass `MCPTool` and define the three abstract members:

```python
from sententia.endpoints import MCPTool


class SearchTool(MCPTool):
    @property
    def name(self) -> str:
        return "search"

    @property
    def description(self) -> str:
        return "Search for relevant documents"

    def execute(self, query: str, top: int = 10) -> list[str]:
        return ["result"]
```

## Metadata

| Member        | Default                                                        | Define your own when                               |
|---------------|----------------------------------------------------------------|----------------------------------------------------|
| `title`       | Equal to `name`                                                | The title shown to the client has to differ        |
| `annotations` | `ToolHints(read_only=True, idempotent=True, open_world=False)` | The tool changes something or reaches outside      |

The hints say that a tool only reads, can be repeated without effect and knows no world outside the knowledge base.
Every tool of Sententia is such a tool.

## Expected Failures

A failure the tool anticipates reaches the model with its text; any other failure stays private. Declare the expected
failures by overriding `expected_failure`:

```python
class FilesTool(MCPTool):
    ...

    def execute(self, path: str) -> FilesToolResult:
        return self.storage.read_file(path)  # may raise FileNotFoundError or PermissionError

    def expected_failure(self, error: Exception) -> str | None:
        match error:
            case FileNotFoundError():
                return "File not found"
            case PermissionError():
                return "Access denied"
        return None
```

| The tool raises in `execute`               | The model receives                                      | The server log                |
|--------------------------------------------|---------------------------------------------------------|-------------------------------|
| A failure named by `expected_failure`      | The text of the expected failure, as a tool error       | Nothing at ERROR              |
| Any other exception                        | A generic tool error without details                    | The failure with a traceback  |

Keep the set of expected failures closed. `execute` raises ordinary exceptions — the application container turns an
expected failure into a tool error of the protocol when it registers the tool. The tool itself uses no type of the
MCP SDK.

## Registration

The tool is handed to the application container, which registers it with its name, description, title and hints:

```python
app = SententiaApp()
app.add_mcp_tool(FilesTool(storage))
```

## Rules

- The base implementation of `execute` raises `NotImplementedError`
- `name` and `description` are required — the identifier of the tool and its description for MCP clients
- The type annotations of `execute` are kept: the MCP SDK derives the schema of the parameters from them
- A tool contains no business logic — it translates the call and the result
