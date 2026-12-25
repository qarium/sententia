from __future__ import annotations

from sententia.mcp.search import SearchToolResult


def test_search_tool_result_defaults() -> None:
    assert SearchToolResult().model_dump() == {"text": "", "source": "", "score": 0.0}
