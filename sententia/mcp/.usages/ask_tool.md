# AskTool — MCP Question-Answer Tool

## Purpose

`AskTool` is the MCP tool that answers a question from the knowledge base through a RAG pipeline.

## Usage

```python
from sententia.mcp.ask import AskTool

tool = AskTool(rag=RagPipeline(index=index, llm_provider=provider))
result = tool.execute(query="how to configure authorization?")
# → AskToolResult(answer="To configure...", sources=["docs/auth.md", "docs/setup.md"])

# Override the number of context chunks
result = tool.execute(query="how to configure authorization?", top=5)
```

## What an MCP Client Sees

| Element    | Value                                          |
|------------|------------------------------------------------|
| Name       | `ask`                                          |
| Title      | `ask`                                          |
| Hints      | Read-only, idempotent, closed-world            |
| Parameters | `query: str`, `top: int \| None = None`        |
| Result     | `AskToolResult` — `answer` and `sources`       |

## Error Handling

| Situation                      | What the model received                                        |
|--------------------------------|----------------------------------------------------------------|
| The knowledge base has no data | A regular result: the no-data text and an empty list of sources |
| The LLM is unavailable         | A tool error with the text `LLM unavailable`                    |
| Any other failure              | A generic tool error; the details go to the server log          |

When the tool is called directly, `execute` raises `LLMProviderError` from `sententia.llm.provider` when the LLM is
unavailable. The application container turns it into the tool error at registration — `expected_failure` names the
failure.

Every call writes one record at INFO with the operation `ask`, the number of context chunks asked for, the number of
sources and the duration. The question text appears at DEBUG only.

## Rules

- The tool holds no business logic: it converts the call, asks the pipeline and converts the result.
