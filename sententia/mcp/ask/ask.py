from __future__ import annotations

from time import monotonic
from typing import TYPE_CHECKING

from ...endpoints import MCPTool
from ...llm.provider import LLMProviderError
from ...observability import log_request
from .models import AskToolResult

if TYPE_CHECKING:
    from sententia.rag import RagPipeline


class AskTool(MCPTool):
    """MCP tool ask — answers a question from the knowledge base."""

    name = "ask"
    description = "Ask a question and get an answer based on indexed documents"

    def __init__(self, rag: RagPipeline) -> None:
        """Take the RAG pipeline that answers.

        Args:
            rag: The RAG pipeline that answers.
        """
        self._rag = rag

    def execute(self, query: str, top: int | None = None) -> AskToolResult:
        """Answer a question.

        A question with no data is a regular result — the no-data text and no source.
        An unavailable LLM — `LLMProviderError` — leaves the tool as it is; the failure
        is written to the record of the request before it is raised, and `expected_failure`
        turns it into the one text the model receives.

        Args:
            query: The question.
            top: Number of context chunks. None — the number the pipeline is configured with.

        Returns:
            The answer and its sources.

        Raises:
            LLMProviderError: The LLM failed after the attempts.
        """
        started_at = monotonic()

        try:
            answer = self._rag.ask(query, top)
        except LLMProviderError:
            log_request("ask", {"top": top}, started_at, error="llm_unavailable")
            raise

        result = AskToolResult(answer=answer["answer"], sources=answer["sources"])

        log_request(
            "ask",
            {"top": top},
            started_at,
            results=len(result.sources),
            query=query,
            response=result,
        )

        return result

    def expected_failure(self, error: Exception) -> str | None:
        """Name the failure the tool expects.

        Args:
            error: The failure raised when the tool is executed.

        Returns:
            "LLM unavailable" for `LLMProviderError` — the text tells the model that the
            question cannot be answered now; None for any other failure.
        """
        if isinstance(error, LLMProviderError):
            return "LLM unavailable"

        return None
