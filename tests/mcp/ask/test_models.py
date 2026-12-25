from __future__ import annotations

from sententia.mcp.ask import AskToolResult


def test_ask_tool_result_defaults() -> None:
    assert AskToolResult().model_dump() == {"answer": "", "sources": []}
