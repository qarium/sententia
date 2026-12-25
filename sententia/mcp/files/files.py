from __future__ import annotations

import threading
from time import monotonic
from typing import TYPE_CHECKING

from ...endpoints import MCPTool
from ...observability import log_request
from .models import FilesToolResult

if TYPE_CHECKING:
    from sententia.storage import Storage


class FilesTool(MCPTool):
    """MCP tool files — reads one file of the knowledge base."""

    name = "files"
    description = "Read file content by path"

    def __init__(self, storage: Storage) -> None:
        """Take the storage of the knowledge base.

        Args:
            storage: Access to the files of the knowledge base.
        """
        self._storage = storage
        self._requested = threading.local()

    def execute(self, path: str) -> FilesToolResult:
        """Read one file.

        A file that is not found or cannot be decoded raises the error of the storage;
        a file that cannot be read raises PermissionError. Every failure is written to
        the record of the request before it is raised, and the path of the call is noted
        in a thread-local slot first, so that `expected_failure` can name it on the same
        thread — one instance of the tool serves every thread of the pool.

        Args:
            path: Relative path of the file.

        Returns:
            The text of the file and its path.

        Raises:
            PermissionError: If the file cannot be read.
            FileNotFoundError: If the file is not found.
            UnicodeDecodeError: If the bytes of the file are not valid UTF-8.
        """
        started_at = monotonic()
        self._requested.path = path

        try:
            content = self._storage.read_file(path)
        except PermissionError:
            log_request("files", {"path": path}, started_at, error="access_denied")
            raise
        except (FileNotFoundError, UnicodeDecodeError):
            log_request("files", {"path": path}, started_at, error="not_found")
            raise

        result = FilesToolResult(text=content["text"], source=content["source"])

        log_request("files", {"path": path}, started_at, results=1, response=result)

        return result

    def expected_failure(self, error: Exception) -> str | None:
        """Tell an expected failure of the tool from an unexpected one.

        The path of the call is taken from the thread-local slot of the tool — the
        handler calls this method on the same thread right after `execute` raised,
        and a UnicodeDecodeError carries no file name of its own.

        Args:
            error: The failure raised when the tool is executed.

        Returns:
            "File not found: <path>" for a missing or undecodable file, "Access denied:
            <path>" for a file that cannot be read; None for any other failure.
        """
        path = getattr(self._requested, "path", "")

        if isinstance(error, (FileNotFoundError, UnicodeDecodeError)):
            return f"File not found: {path}"

        if isinstance(error, PermissionError):
            return f"Access denied: {path}"

        return None
