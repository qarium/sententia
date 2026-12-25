from __future__ import annotations

import pytest
from sententia.llm.provider import LLMProviderError


class TestLLMProviderError:
    """Tests of the module under test."""

    def test_llm_provider_error_default_is_not_repeatable(self) -> None:
        error = LLMProviderError("the API did not answer in time")

        assert error.message == "the API did not answer in time"
        assert error.retryable is False
        assert error.retry_after is None
        assert str(error) == "the API did not answer in time"

    def test_llm_provider_error_keeps_retry_information(self) -> None:
        error = LLMProviderError("status 503", retryable=True, retry_after=7.0)

        assert error.retryable is True
        assert error.retry_after == 7.0

    def test_llm_provider_error_matches_the_old_usage(self) -> None:
        with pytest.raises(LLMProviderError, match="API error"):
            raise LLMProviderError("API error")
