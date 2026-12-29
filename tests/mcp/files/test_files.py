from __future__ import annotations

import pytest
from sententia.endpoints import MCPTool, ToolHints
from sententia.mcp.files import FilesTool, FilesToolResult
from sententia.storage import Storage


@pytest.fixture
def tool(knowledge_base, tmp_path) -> FilesTool:
    (tmp_path / "broken.md").write_bytes(b"\xff\xfe not text")
    locked = tmp_path / "locked.md"
    locked.write_text("# Locked", encoding="utf-8")
    locked.chmod(0o000)
    return FilesTool(Storage(str(tmp_path)))


@pytest.fixture
def unlock(tmp_path):
    yield
    (tmp_path / "locked.md").chmod(0o644)


class TestFilesToolContract:
    """Tests of the module under test."""

    def test_files_tool_metadata(self) -> None:
        tool = FilesTool(None)

        assert isinstance(tool, MCPTool)
        assert tool.name == "files"
        assert tool.title == "files"
        assert tool.description == "Read file content by path"
        assert tool.annotations == ToolHints()


@pytest.mark.parametrize(
    ("path", "error", "name", "text"),
    [
        ("missing.md", FileNotFoundError, "not_found", "File not found: missing.md"),
        ("broken.md", UnicodeDecodeError, "not_found", "File not found: broken.md"),
        ("locked.md", PermissionError, "access_denied", "Access denied: locked.md"),
    ],
)
def test_files_tool_raises_the_error_of_the_storage_after_the_record(  # noqa: PLR0913, PLR0917
    tool, unlock, request_log, path, error, name, text
) -> None:
    with pytest.raises(error) as info:
        tool.execute(path)

    assert tool.expected_failure(info.value) == text
    ((level, message, fields),) = request_log()
    assert (level, message) == ("INFO", "request failed")
    assert fields == {"operation": "files", "path": path, "results": 0, "error": name}


class TestFilesTool:
    """Tests of the module under test."""

    def test_files_tool_execute_returns_the_content(self, tool, request_log) -> None:
        result = tool.execute("docs/setup.md")

        assert result == FilesToolResult(text="# Setup\n\nInstall the service with pip.", source="docs/setup.md")
        completed, details = request_log()
        assert completed[:2] == ("INFO", "request completed")
        assert completed[2] == {"operation": "files", "path": "docs/setup.md", "results": 1}
        assert details[2] == {"operation": "files", "response": result.model_dump(mode="json")}

    def test_files_tool_expected_failure_is_none_for_other_errors(self, tool) -> None:
        assert tool.expected_failure(RuntimeError("anything")) is None
        assert tool.expected_failure(ValueError("not a lookup")) is None

    def test_files_tool_keeps_the_path_of_its_own_call(self, tool, unlock, tmp_path) -> None:
        with pytest.raises(FileNotFoundError):
            tool.execute("first.md")
        with pytest.raises(PermissionError):
            tool.execute("locked.md")
        with pytest.raises(UnicodeDecodeError):
            tool.execute("broken.md")

        assert tool.expected_failure(UnicodeDecodeError("utf-8", b"", 0, 1, "bad")) == "File not found: broken.md"
