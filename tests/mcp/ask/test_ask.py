from __future__ import annotations

import pytest
from sententia.endpoints import MCPTool, ToolHints
from sententia.llm.provider import LLMProviderError
from sententia.mcp.ask import AskTool, AskToolResult


class TestAskToolContract:
    """Tests of the module under test."""

    def test_ask_tool_metadata(self) -> None:
        tool = AskTool(None)

        assert isinstance(tool, MCPTool)
        assert tool.name == "ask"
        assert tool.title == "ask"
        assert tool.description == "Ask a question and get an answer based on indexed documents"
        assert tool.annotations == ToolHints()


class TestAskTool:
    """Tests of the module under test."""

    def test_ask_tool_execute_returns_the_result(self, answering_pipeline, request_log) -> None:
        pipeline, _ = answering_pipeline

        result = AskTool(pipeline).execute("authorization")

        assert result == AskToolResult(answer="the answer", sources=["auth.md", "docs/setup.md"])
        completed, details = request_log()
        assert completed[:2] == ("INFO", "request completed")
        assert completed[2] == {"operation": "ask", "top": None, "results": 2}
        assert details[2] == {"operation": "ask", "query": "authorization", "response": result.model_dump(mode="json")}

    def test_ask_tool_passes_the_top_of_the_call(self, answering_pipeline, request_log) -> None:
        pipeline, _ = answering_pipeline

        result = AskTool(pipeline).execute("authorization", 1)

        assert result.sources == ["auth.md"]
        completed, _ = request_log()
        assert completed[2] == {"operation": "ask", "top": 1, "results": 1}

    def test_ask_tool_without_data_is_a_regular_result(self, tmp_path, recording_provider) -> None:
        from sententia.index import Index  # noqa: PLC0415
        from sententia.rag import RagPipeline  # noqa: PLC0415
        from sententia.storage import Storage  # noqa: PLC0415

        provider = recording_provider()
        provider.failure = AssertionError("the LLM must not be asked")

        result = AskTool(RagPipeline(Index(Storage(str(tmp_path))), provider)).execute("anything")

        assert result.model_dump() == {"answer": "Недостаточно данных для ответа на данный вопрос", "sources": []}
        assert provider.prompts == []

    @pytest.mark.parametrize("top", [0, -1])
    def test_ask_tool_top_below_one_is_a_regular_result_without_data(self, answering_pipeline, top) -> None:
        pipeline, provider = answering_pipeline
        provider.failure = AssertionError("the LLM must not be asked")

        result = AskTool(pipeline).execute("authorization", top)

        assert result.model_dump() == {"answer": "Недостаточно данных для ответа на данный вопрос", "sources": []}
        assert provider.prompts == []

    def test_ask_tool_lets_the_llm_failure_through_after_the_record(self, answering_pipeline, request_log) -> None:
        pipeline, provider = answering_pipeline
        provider.failure = LLMProviderError("the API did not answer in time")

        with pytest.raises(LLMProviderError, match="did not answer in time"):
            AskTool(pipeline).execute("authorization")

        ((level, message, fields),) = request_log()
        assert (level, message) == ("INFO", "request failed")
        assert fields == {"operation": "ask", "top": None, "results": 0, "error": "llm_unavailable"}

    def test_ask_tool_expected_failure_names_the_llm(self) -> None:
        tool = AskTool(None)

        assert tool.expected_failure(LLMProviderError("any failure of the LLM")) == "LLM unavailable"
        assert tool.expected_failure(RuntimeError("anything")) is None
