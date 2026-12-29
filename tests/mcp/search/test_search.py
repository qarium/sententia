from __future__ import annotations

import pytest
from sententia.endpoints import MCPTool, ToolHints
from sententia.mcp.search import SearchTool, SearchToolResult


class TestSearchToolContract:
    """Tests of the module under test."""

    def test_search_tool_metadata(self) -> None:
        tool = SearchTool(None)

        assert isinstance(tool, MCPTool)
        assert tool.name == "search"
        assert tool.title == "search"
        assert tool.description == "Search for relevant documents in the knowledge base"
        assert tool.annotations == ToolHints()


class TestSearchTool:
    """Tests of the module under test."""

    def test_search_tool_execute_returns_the_results(self, index) -> None:
        results = SearchTool(index).execute("authorization", 1)

        assert [type(result) for result in results] == [SearchToolResult]
        assert results[0].source == "auth.md"
        assert results[0].text == "Auth\n\nAuthorization uses OAuth two."
        assert results[0].score > 0.7

    def test_search_tool_uses_top_ten_by_default(self, index) -> None:
        assert len(SearchTool(index).execute("authorization")) == 2

    @pytest.mark.parametrize("top", [0, -1])
    def test_search_tool_top_below_one_gives_no_results(self, index, top) -> None:
        assert SearchTool(index).execute("authorization", top) == []

    def test_search_tool_writes_the_request_records(self, index, request_log) -> None:
        results = SearchTool(index).execute("authorization", 1)

        completed, details = request_log()
        assert completed[:2] == ("INFO", "request completed")
        assert completed[2] == {"operation": "search", "top": 1, "results": 1}
        assert details[:2] == ("DEBUG", "request details")
        assert details[2] == {
            "operation": "search",
            "query": "authorization",
            "best_score": results[0].score,
            "response": [result.model_dump(mode="json") for result in results],
        }
