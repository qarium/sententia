from __future__ import annotations

import pytest
from fastapi import HTTPException
from sententia.api.ask import AskRequest, AskResource
from sententia.endpoints import RESTResource
from sententia.llm.provider import LLMProviderError
from sententia.rag import RagPipeline
from sententia.storage import Storage

PROMPT_OF_ONE_CHUNK = (
    "Используй следующий контекст, чтобы ответить на вопрос:\n"
    "<context>\nAuth\n\nAuthorization uses OAuth two.\n</context>\n\n"
    "Вопрос:\n<question>\nauthorization\n</question>\n\n"
    "Если предоставленный контекст недостаточен для ответа на вопрос — "
    'ответь "Недостаточно данных для ответа на данный вопрос".\n'
    "Отвечай на языке вопроса."
)


class TestAskResourceContract:
    """Tests of the module under test."""

    def test_ask_resource_is_a_rest_resource_at_ask(self, answering_pipeline) -> None:
        pipeline, _ = answering_pipeline
        resource = AskResource(pipeline)

        assert isinstance(resource, RESTResource)
        assert resource.url_rule == "/ask"


class TestAskResource:
    """Tests of the module under test."""

    def test_ask_resource_post_returns_the_answer(self, answering_pipeline) -> None:
        pipeline, _ = answering_pipeline

        response = AskResource(pipeline).post(AskRequest(query="authorization"))

        assert response.model_dump() == {"answer": "the answer", "sources": ["auth.md", "docs/setup.md"]}

    def test_ask_resource_passes_the_top_of_the_request(self, answering_pipeline) -> None:
        pipeline, provider = answering_pipeline

        AskResource(pipeline).post(AskRequest(query="authorization", top=1))

        assert provider.prompts == [PROMPT_OF_ONE_CHUNK]

    def test_ask_resource_without_data_is_a_regular_answer(self, tmp_path, recording_provider) -> None:
        from sententia.index import Index  # noqa: PLC0415

        provider = recording_provider()
        provider.failure = AssertionError("the LLM must not be asked")
        resource = AskResource(RagPipeline(Index(Storage(str(tmp_path))), provider))

        response = resource.post(AskRequest(query="anything"))

        assert response.model_dump() == {"answer": "Недостаточно данных для ответа на данный вопрос", "sources": []}
        assert provider.prompts == []

    @pytest.mark.parametrize("top", [0, -1])
    def test_ask_resource_top_below_one_is_a_regular_answer_without_data(self, answering_pipeline, top) -> None:
        pipeline, provider = answering_pipeline
        provider.failure = AssertionError("the LLM must not be asked")

        response = AskResource(pipeline).post(AskRequest(query="authorization", top=top))

        assert response.model_dump() == {"answer": "Недостаточно данных для ответа на данный вопрос", "sources": []}
        assert provider.prompts == []

    def test_ask_resource_writes_the_request_records(self, answering_pipeline, request_log) -> None:
        pipeline, _ = answering_pipeline

        response = AskResource(pipeline).post(AskRequest(query="authorization"))

        completed, details = request_log()
        assert completed[:2] == ("INFO", "request completed")
        assert completed[2] == {"operation": "ask", "top": None, "results": 2}
        assert details[:2] == ("DEBUG", "request details")
        assert details[2] == {
            "operation": "ask",
            "query": "authorization",
            "response": response.model_dump(mode="json"),
        }

    def test_ask_resource_llm_unavailable_answers_502(self, answering_pipeline, request_log) -> None:
        pipeline, provider = answering_pipeline
        provider.failure = LLMProviderError("LLM unavailable")

        with pytest.raises(HTTPException) as info:
            AskResource(pipeline).post(AskRequest(query="authorization", top=1))

        assert (info.value.status_code, info.value.detail) == (502, "LLM unavailable")
        ((level, message, fields),) = request_log()
        assert (level, message) == ("INFO", "request failed")
        assert fields == {"operation": "ask", "top": 1, "results": 0, "error": "llm_unavailable"}
