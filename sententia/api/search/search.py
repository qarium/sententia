from __future__ import annotations

from time import monotonic
from typing import TYPE_CHECKING

from ...endpoints import RESTResource
from ...observability import log_request
from .models import SearchRequest, SearchResponse, SearchResultItem

if TYPE_CHECKING:
    from sententia.index import Index


class SearchResource(RESTResource):
    """REST resource of the search — POST /search."""

    url_rule = "/search"

    def __init__(self, index: Index) -> None:
        """Take the index the search runs on.

        Args:
            index: The index the search runs on.
        """
        self._index = index

    def post(self, request: SearchRequest) -> SearchResponse:
        """Handle a search request.

        The query text is passed to the index as it is — the index puts its own prefix.
        The status is always 200; an empty search is an empty list of results.

        Args:
            request: The query and the number of results.

        Returns:
            The results of the search, sorted by score from the highest.
        """
        started_at = monotonic()

        raw = self._index.search(request.query, request.top)
        results = [SearchResultItem(text=item["text"], source=item["source"], score=item["score"]) for item in raw]
        response = SearchResponse(results=results)

        log_request(
            "search",
            {"top": request.top},
            started_at,
            results=len(results),
            query=request.query,
            best_score=results[0].score if results else None,
            response=response,
        )

        return response
