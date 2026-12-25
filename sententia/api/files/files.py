from __future__ import annotations

from time import monotonic
from typing import TYPE_CHECKING

from fastapi import HTTPException

from ...endpoints import RESTResource
from ...observability import log_request
from .models import FileResponse

if TYPE_CHECKING:
    from sententia.storage import Storage


class FilesResource(RESTResource):
    """REST resource of the files — GET /files/<path>."""

    url_rule = "/files/{path:path}"

    def __init__(self, storage: Storage) -> None:
        """Take the storage of the knowledge base.

        Args:
            storage: Access to the files of the knowledge base.
        """
        self._storage = storage

    def get(self, path: str) -> FileResponse:
        """Handle a request for one file.

        A file that is not found answers 404 — a missing file, a path outside the root,
        a file of an excluded directory, a file with another extension; a file that cannot
        be decoded answers 404; a file that cannot be read answers 403. Every failure is
        written to the record of the request before the status is returned, and the detail
        of the error is the text of the error of the storage.

        Args:
            path: Relative path of the file, as given in the URL.

        Returns:
            The text of the file and its path.

        Raises:
            HTTPException: 404 for a file that is not found or not decodable,
                403 for a file that cannot be read.
        """
        started_at = monotonic()

        try:
            content = self._storage.read_file(path)
        except PermissionError as error:
            log_request("files", {"path": path}, started_at, error="access_denied")
            raise HTTPException(status_code=403, detail=str(error)) from error
        except (FileNotFoundError, UnicodeDecodeError) as error:
            log_request("files", {"path": path}, started_at, error="not_found")
            raise HTTPException(status_code=404, detail=str(error)) from error

        response = FileResponse(text=content["text"], source=content["source"])

        log_request("files", {"path": path}, started_at, results=1, response=response)

        return response
