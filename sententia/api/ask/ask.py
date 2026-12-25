from __future__ import annotations

from time import monotonic
from typing import TYPE_CHECKING

from fastapi import HTTPException

from ...endpoints import RESTResource
from ...llm.provider import LLMProviderError
from ...observability import log_request
from .models import AskRequest, AskResponse

if TYPE_CHECKING:
    from sententia.rag import RagPipeline


class AskResource(RESTResource):
    """REST resource of the question answering — POST /ask."""

    url_rule = "/ask"

    def __init__(self, rag: RagPipeline) -> None:
        """Take the RAG pipeline that answers.

        Args:
            rag: The RAG pipeline that answers.
        """
        self._rag = rag

    def post(self, request: AskRequest) -> AskResponse:
        """Handle a question.

        A question with no data is a regular answer — the no-data text and no source.
        An unavailable LLM — `LLMProviderError` — answers 502; the failure is written to
        the record of the request before the status is returned.

        Args:
            request: The question and, when set, the number of context chunks.

        Returns:
            The answer and its sources.
        """
        started_at = monotonic()

        try:
            answer = self._rag.ask(request.query, request.top)
        except LLMProviderError as exc:
            log_request("ask", {"top": request.top}, started_at, error="llm_unavailable")
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        response = AskResponse(answer=answer["answer"], sources=answer["sources"])

        log_request(
            "ask",
            {"top": request.top},
            started_at,
            results=len(response.sources),
            query=request.query,
            response=response,
        )

        return response
