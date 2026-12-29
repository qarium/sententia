from __future__ import annotations

import pytest
from sententia.endpoints import MCPTool, ToolHints


class LookupTool(MCPTool):
    name = "lookup"
    description = "Look something up"

    def execute(self, key: str) -> str:
        return key


class TestMcpToolContract:
    """Tests of the module under test."""

    def test_tool_hints_default_to_read_only_idempotent_closed_world(self) -> None:
        hints = ToolHints()

        assert hints.read_only is True
        assert hints.idempotent is True
        assert hints.open_world is False
        assert ToolHints(read_only=False, idempotent=False, open_world=True) != hints

    def test_mcp_tool_title_equals_name(self) -> None:
        assert LookupTool().title == "lookup"

    def test_mcp_tool_annotations_default_to_tool_hints(self) -> None:
        assert LookupTool().annotations == ToolHints()

    def test_mcp_tool_expected_failure_is_none_by_default(self) -> None:
        assert MCPTool().expected_failure(ValueError("anything")) is None
        assert LookupTool().expected_failure(ValueError("anything")) is None


class TestMcpTool:
    """Tests of the module under test."""

    def test_mcp_tool_name_and_description_are_abstract(self) -> None:
        tool = MCPTool()

        with pytest.raises(NotImplementedError):
            _ = tool.name
        with pytest.raises(NotImplementedError):
            _ = tool.description

    def test_mcp_tool_execute_is_abstract(self) -> None:
        with pytest.raises(NotImplementedError):
            MCPTool().execute()
