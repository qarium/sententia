from __future__ import annotations

import pytest
from fastapi import HTTPException
from sententia.api.files import FilesResource
from sententia.endpoints import RESTResource
from sententia.storage import Storage


@pytest.fixture
def resource(knowledge_base, tmp_path) -> FilesResource:
    return FilesResource(Storage(str(tmp_path), [".obsidian"]))


class TestFilesResourceContract:
    """Tests of the module under test."""

    def test_files_resource_is_a_rest_resource_for_the_files(self, resource) -> None:
        assert isinstance(resource, RESTResource)
        assert resource.url_rule == "/files/{path:path}"


class TestFilesResource:
    """Tests of the module under test."""

    def test_files_resource_get_returns_the_file(self, resource) -> None:
        response = resource.get("docs/setup.md")

        assert response.model_dump() == {"text": "# Setup\n\nInstall the service with pip.", "source": "docs/setup.md"}

    def test_files_resource_writes_the_request_records(self, resource, request_log) -> None:
        response = resource.get("docs/setup.md")

        completed, details = request_log()
        assert completed[:2] == ("INFO", "request completed")
        assert completed[2] == {"operation": "files", "path": "docs/setup.md", "results": 1}
        assert details[:2] == ("DEBUG", "request details")
        assert details[2] == {"operation": "files", "response": response.model_dump(mode="json")}

    def test_files_resource_not_found_answers_404_after_the_record(self, resource, write, request_log) -> None:
        write("notes/.obsidian/workspace.md", "# Workspace")

        with pytest.raises(HTTPException) as info:
            resource.get("missing.md")
        with pytest.raises(HTTPException) as info_excluded:
            resource.get("notes/.obsidian/workspace.md")

        assert info.value.status_code == 404
        assert info.value.detail == "File not found: missing.md"
        assert info_excluded.value.status_code == 404
        assert [(level, message, fields) for level, message, fields in request_log()] == [
            (
                "INFO",
                "request failed",
                {"operation": "files", "path": "missing.md", "results": 0, "error": "not_found"},
            ),
            (
                "INFO",
                "request failed",
                {"operation": "files", "path": "notes/.obsidian/workspace.md", "results": 0, "error": "not_found"},
            ),
        ]

    def test_files_resource_undecodable_file_answers_404(self, resource, tmp_path) -> None:
        (tmp_path / "broken.md").write_bytes(b"\xff\xfe not text")

        with pytest.raises(HTTPException) as info:
            resource.get("broken.md")

        assert info.value.status_code == 404

    def test_files_resource_unreadable_file_answers_403(self, resource, write, request_log) -> None:
        locked = write("locked.md", "# Locked")
        locked.chmod(0o000)
        try:
            with pytest.raises(HTTPException) as info:
                resource.get("locked.md")
        finally:
            locked.chmod(0o644)

        assert (info.value.status_code, info.value.detail) == (403, "Access denied: locked.md")
        ((level, message, fields),) = request_log()
        assert (level, message) == ("INFO", "request failed")
        assert fields == {"operation": "files", "path": "locked.md", "results": 0, "error": "access_denied"}
