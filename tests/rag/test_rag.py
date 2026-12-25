from __future__ import annotations

import inspect

import pytest
from sententia.index import Index, IndexSettings
from sententia.llm.provider import LLMProviderError
from sententia.rag import DEFAULT_NO_ANSWER, DEFAULT_PROMPT_TEMPLATE, RagPipeline, ask
from sententia.storage import Storage


def re_escape(message: str) -> str:
    return message.replace("{", "\\{").replace("}", "\\}")


class TestRagContract:
    """Tests of the module under test."""

    def test_rag_facade_exports(self) -> None:
        import sententia.rag as facade  # noqa: PLC0415

        assert set(facade.__all__) == {"DEFAULT_NO_ANSWER", "DEFAULT_PROMPT_TEMPLATE", "RagPipeline", "ask"}

    def test_ask_keeps_its_parameters(self) -> None:
        signature = inspect.signature(ask)

        assert list(signature.parameters) == [
            "query",
            "index",
            "llm_provider",
            "top",
            "prompt_template",
            "no_answer_text",
        ]
        assert signature.parameters["top"].default == 10
        assert signature.parameters["prompt_template"].default == DEFAULT_PROMPT_TEMPLATE
        assert signature.parameters["no_answer_text"].default == DEFAULT_NO_ANSWER

    def test_default_template_has_its_four_parts(self) -> None:
        template = DEFAULT_PROMPT_TEMPLATE

        assert template.startswith(
            "Используй следующий контекст, чтобы ответить на вопрос:\n<context>\n{context}\n</context>\n\n"
        )
        assert "Вопрос:\n<question>\n{query}\n</question>\n\n" in template
        assert template.count("{fallback}") == 1
        assert template.rstrip().endswith("Отвечай на языке вопроса.")
        assert "```" not in template

    def test_default_no_answer_is_the_phrase_of_today(self) -> None:
        assert DEFAULT_NO_ANSWER == "Недостаточно данных для ответа на данный вопрос"


class TestRag:
    """Tests of the module under test."""

    def test_ask_returns_answer_and_sources(self, index, recording_provider) -> None:
        provider = recording_provider()

        assert ask("authorization", index, provider) == {
            "answer": "the answer",
            "sources": ["auth.md", "docs/setup.md"],
        }
        assert len(provider.prompts) == 1

    def test_ask_uses_top_and_the_default_of_the_pipeline(self, index, recording_provider) -> None:
        provider = recording_provider()
        pipeline = RagPipeline(index, provider, default_top=1)

        assert pipeline.ask("authorization") == {"answer": "the answer", "sources": ["auth.md"]}
        assert pipeline.ask("authorization", 2) == {"answer": "the answer", "sources": ["auth.md", "docs/setup.md"]}
        assert ask("authorization", index, provider, top=1)["sources"] == ["auth.md"]

    def test_ask_builds_the_prompt_from_the_default_template(self, index, recording_provider) -> None:
        provider = recording_provider()

        ask("authorization", index, provider, top=1)

        assert provider.prompts == [
            "Используй следующий контекст, чтобы ответить на вопрос:\n"
            "<context>\n"
            "Auth\n\nAuthorization uses OAuth two.\n"
            "</context>\n\n"
            "Вопрос:\n<question>\nauthorization\n</question>\n\n"
            "Если предоставленный контекст недостаточен для ответа на вопрос — "
            'ответь "Недостаточно данных для ответа на данный вопрос".\n'
            "Отвечай на языке вопроса."
        ]

    def test_ask_uses_a_custom_template(self, index, recording_provider) -> None:
        provider = recording_provider()
        pipeline = RagPipeline(
            index, provider, prompt_template="Answer {query} from {context} with {fallback}", default_top=1
        )

        pipeline.ask("authorization")

        assert provider.prompts == [
            "Answer authorization from Auth\n\nAuthorization uses OAuth two. with "
            "Недостаточно данных для ответа на данный вопрос"
        ]

    def test_ask_without_data_does_not_ask_the_llm(self, tmp_path, recording_provider) -> None:
        provider = recording_provider()
        provider.failure = AssertionError("the LLM must not be asked")
        empty = Index(Storage(str(tmp_path)))
        pipeline = RagPipeline(empty, provider)

        assert pipeline.ask("anything") == {"answer": DEFAULT_NO_ANSWER, "sources": []}
        assert ask("anything", empty, provider) == {"answer": DEFAULT_NO_ANSWER, "sources": []}
        assert provider.prompts == []

    def test_ask_no_data_text_is_configurable(self, tmp_path, recording_provider) -> None:
        provider = recording_provider()
        pipeline = RagPipeline(Index(Storage(str(tmp_path))), provider, no_answer_text="No documents yet")

        assert pipeline.ask("anything") == {"answer": "No documents yet", "sources": []}

    def test_ask_lets_a_failure_of_the_llm_through(self, index, recording_provider) -> None:
        provider = recording_provider()
        provider.failure = LLMProviderError("LLM unavailable")
        pipeline = RagPipeline(index, provider)

        with pytest.raises(LLMProviderError, match=r"LLM unavailable"):
            pipeline.ask("authorization")

    @pytest.mark.parametrize(
        ("template", "message"),
        [
            ("Answer the question.", "the prompt template has no {context} placeholder"),
            ("{context}", "the prompt template has no {query} placeholder"),
            ("{query}", "the prompt template has no {context} placeholder"),
            ("{context} {query} {question}", "{question} is not a placeholder of the prompt template"),
            ("{context} {query} {Context}", "{Context} is not a placeholder of the prompt template"),
        ],
    )
    def test_pipeline_rejects_a_template_that_breaks_the_rule(
        self, index, recording_provider, template, message
    ) -> None:
        with pytest.raises(ValueError, match=re_escape(message)):
            RagPipeline(index, recording_provider(), template)

    def test_ask_checks_the_template_on_every_call(self, index, recording_provider) -> None:
        with pytest.raises(ValueError, match=r"no {query} placeholder"):
            ask("authorization", index, recording_provider(), prompt_template="{context} only")

    def test_pipeline_rejects_default_top_below_one(self, index, recording_provider) -> None:
        with pytest.raises(ValueError, match=r"1 or greater"):
            RagPipeline(index, recording_provider(), default_top=0)

    def test_sources_are_unique_in_the_order_of_the_chunks(self, knowledge_base, tmp_path, recording_provider) -> None:
        index = Index(Storage(str(tmp_path)), settings=IndexSettings(chunk_size=20, chunk_overlap=5))
        pipeline = RagPipeline(index, recording_provider())

        assert pipeline.ask("authorization")["sources"] == ["auth.md", "docs/setup.md"]

    def test_substitution_is_one_pass(self, write, tmp_path, recording_provider) -> None:
        write("tricky.md", "A chunk that mentions {fallback} and {query} as plain text.")
        provider = recording_provider()
        pipeline = RagPipeline(Index(Storage(str(tmp_path))), provider, prompt_template="{context}|{fallback}|{query}")

        pipeline.ask("anything", 1)

        assert provider.prompts == [
            "A chunk that mentions {fallback} and {query} as plain text.|"
            "Недостаточно данных для ответа на данный вопрос|anything"
        ]

    def test_template_keeps_a_dollar_name_as_text(self, index, recording_provider) -> None:
        provider = recording_provider()
        pipeline = RagPipeline(index, provider, prompt_template="${HOME} stays; {query}; {context}", default_top=1)

        pipeline.ask("authorization")

        assert provider.prompts[0].startswith("${HOME} stays; authorization; ")

    def test_every_occurrence_is_replaced(self, index, recording_provider) -> None:
        provider = recording_provider()
        pipeline = RagPipeline(index, provider, prompt_template="{query}|{query}|{fallback}|{context}", default_top=1)

        pipeline.ask("authorization")

        assert provider.prompts == [
            f"authorization|authorization|{DEFAULT_NO_ANSWER}|Auth\n\nAuthorization uses OAuth two."
        ]
