# MCP Reference

What the MCP server exchanges with its clients. For the author of an MCP client and for the assistant that uses the
server.

The server speaks Streamable HTTP. The endpoint is `http://<host>:<port>/mcp`; it answers with JSON by default, and
every request stands alone.

## The Server

On connection the client learns:

| Element      | Value                                                                                          |
|--------------|------------------------------------------------------------------------------------------------|
| Name         | `Sententia`                                                                                    |
| Title        | `Sententia`                                                                                    |
| Instructions | Search first, then ask; read full pages with files; answer in the language of the question      |
| Website      | `https://qarium.github.io/sententia/`                                                          |
| Version      | The version of the package                                                                     |

## The Tools

Every tool is read-only, idempotent and closed-world: the tools read the local knowledge base and change nothing. A
result is compact JSON; a list of results gives one text block per item.

### search

Retrieve relevant documents.

Parameters: `query: str`, `top: int = 10`

Result: `[{"text": "...", "source": "file.md", "score": 0.95}, ...]`

### ask

Answer questions using RAG.

Parameters: `query: str`, `top: int | None = None`

Result: `{"answer": "...", "sources": ["file1.md", "file2.md"]}` — or the no-data text with no sources when the
knowledge base is empty.

### files

Read file contents.

Parameters: `path: str`

Result: `{"text": "contents", "source": "path/to/file.md"}`

## Failures

| Situation                                 | What the model received                       |
|-------------------------------------------|-----------------------------------------------|
| A file is not found or cannot be decoded  | A tool error: `File not found: <path>`        |
| A file cannot be read                     | A tool error: `Access denied: <path>`         |
| The LLM is unavailable                    | A tool error: `LLM unavailable`               |
| Any other failure                         | A generic tool error; the details go to the server log |

## Health

`GET /health` answers on the same port, next to the MCP endpoint — with the same report as in REST mode.
