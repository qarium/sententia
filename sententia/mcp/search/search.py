from __future__ import annotations

from time import monotonic
from typing import TYPE_CHECKING

from ...endpoints import MCPTool
from ...observability import log_request
from .models import SearchToolResult

if TYPE_CHECKING:
    from sententia.index import Index


class SearchTool(MCPTool):
    """MCP tool search — semantic search over the knowledge base."""

    name = "search"
    description = "Search for relevant documents in the knowledge base"

    def __init__(self, index: Index) -> None:
        """Take the index the search runs on.

        Args:
            index: The index the search runs on.
        """
        self._index = index

    def execute(self, query: str, top: int = 10) -> list[SearchToolResult]:
        """Search the knowledge base.

        The query text is passed to the index as it is — the index puts its own prefix.
        An empty search gives an empty list; the SDK turns every result into a text
        block of compact JSON.

        Args:
            query: Text of the search.
            top: Maximum number of results.

        Returns:
            The results of the search, sorted by score from the highest.
        """
        started_at = monotonic()

        raw = self._index.search(query, top)
        results = [SearchToolResult(text=item["text"], source=item["source"], score=item["score"]) for item in raw]

        log_request(
            "search",
            {"top": top},
            started_at,
            results=len(results),
            query=query,
            best_score=results[0].score if results else None,
            response=results,
        )

        return results
