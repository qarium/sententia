from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sententia.index import Index
    from sententia.llm.provider import Provider

DEFAULT_PROMPT_TEMPLATE = """Используй следующий контекст, чтобы ответить на вопрос:
<context>
{context}
</context>

Вопрос:
<question>
{query}
</question>

Если предоставленный контекст недостаточен для ответа на вопрос — ответь "{fallback}".
Отвечай на языке вопроса."""

DEFAULT_NO_ANSWER = "Недостаточно данных для ответа на данный вопрос"

PLACEHOLDER = re.compile(r"(?<!\$)\{([A-Za-z_][A-Za-z0-9_]*)\}")
PROMPT_PLACEHOLDERS = ("context", "query", "fallback")
REQUIRED_PLACEHOLDERS = ("context", "query")


def check_prompt_template(template: str) -> None:
    """Check the rule of the template: a typo is reported first, then a missing placeholder.

    Every placeholder of the form `{word}` whose brace is not preceded by `$` must be one
    of `{context}`, `{query}` and `{fallback}`; `{context}` and `{query}` must be present.

    Args:
        template: Text of the template.

    Raises:
        ValueError: The template is not text, carries another placeholder, or misses
            `{context}` or `{query}`.
    """
    if not isinstance(template, str):
        raise ValueError("the prompt template must be text")

    found = PLACEHOLDER.findall(template)

    for name in found:
        if name not in PROMPT_PLACEHOLDERS:
            raise ValueError(f"{{{name}}} is not a placeholder of the prompt template")

    for name in REQUIRED_PLACEHOLDERS:
        if name not in found:
            raise ValueError(f"the prompt template has no {{{name}}} placeholder")


def render_prompt(template: str, context: str, query: str, fallback: str) -> str:
    """Render the prompt from the template in one pass of a regular-expression substitution.

    Every occurrence of `{context}`, `{query}` and `{fallback}` is replaced; any other
    braces are plain text, and the inserted text is never rescanned.

    Args:
        template: Text of the template.
        context: The texts of the context chunks, joined by a double newline.
        query: Text of the question.
        fallback: The no-data text.

    Returns:
        The rendered prompt.
    """
    values = {"context": context, "query": query, "fallback": fallback}

    def replace(match: re.Match[str]) -> str:
        return values.get(match.group(1), match.group(0))

    return PLACEHOLDER.sub(replace, template)


class RagPipeline:
    """RAG pipeline configured for one index and one LLM."""

    def __init__(
        self,
        index: Index,
        llm_provider: Provider,
        prompt_template: str = DEFAULT_PROMPT_TEMPLATE,
        no_answer_text: str = DEFAULT_NO_ANSWER,
        default_top: int = 10,
    ) -> None:
        """Check the template and configure the pipeline.

        Args:
            index: The index the chunks come from.
            llm_provider: The LLM that answers.
            prompt_template: Template of the prompt. Defaults to the template of the service.
            no_answer_text: Text given instead of an answer when the knowledge base has no
                data. Defaults to the phrase of the service.
            default_top: Number of context chunks for a question that sets no number; 1 or
                greater.

        Raises:
            ValueError: The template breaks the rule, or `default_top` is below 1.
        """
        check_prompt_template(prompt_template)

        if default_top < 1:
            raise ValueError("the number of context chunks is 1 or greater")

        self._index = index
        self._llm_provider = llm_provider
        self._prompt_template = prompt_template
        self._no_answer_text = no_answer_text
        self._default_top = default_top

    def ask(self, query: str, top: int | None = None) -> dict[str, Any]:
        """Answer one question from the knowledge base.

        Args:
            query: Text of the question.
            top: Number of context chunks. None — the default number of the pipeline.

        Returns:
            The keys "answer" and "sources" — the text of the answer, and the paths of the
            files the chunks came from: unique, in the order of the chunks.

        Raises:
            LLMProviderError: The LLM failed after the attempts; the failure is not caught
                here.
        """
        results = self._index.search(query, top if top is not None else self._default_top)

        if not results:
            return {"answer": self._no_answer_text, "sources": []}

        context = "\n\n".join(result["text"] for result in results)
        sources = list(dict.fromkeys(result["source"] for result in results))

        prompt = render_prompt(self._prompt_template, context, query, self._no_answer_text)

        answer = self._llm_provider.generate(prompt)

        return {"answer": answer, "sources": sources}


def ask(  # noqa: PLR0913, PLR0917
    query: str,
    index: Index,
    llm_provider: Provider,
    top: int = 10,
    prompt_template: str = DEFAULT_PROMPT_TEMPLATE,
    no_answer_text: str = DEFAULT_NO_ANSWER,
) -> dict[str, Any]:
    """Answer one question from the knowledge base in one call.

    Args:
        query: Text of the question.
        index: The index the chunks come from.
        llm_provider: The LLM that answers.
        top: Number of context chunks.
        prompt_template: Template of the prompt. Defaults to the template of the service.
        no_answer_text: Text given instead of an answer when the knowledge base has no data.
            Defaults to the phrase of the service.

    Returns:
        The same result `RagPipeline` gives for the question.

    Raises:
        ValueError: The template breaks the rule — it is checked on every call.
        LLMProviderError: The LLM failed after the attempts.
    """
    pipeline = RagPipeline(index, llm_provider, prompt_template, no_answer_text, default_top=top)

    return pipeline.ask(query)
