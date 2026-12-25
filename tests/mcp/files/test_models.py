from __future__ import annotations

from sententia.mcp.files import FilesToolResult


def test_files_tool_result_defaults() -> None:
    assert FilesToolResult().model_dump() == {"text": "", "source": ""}
