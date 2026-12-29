from __future__ import annotations


class LLMProviderError(Exception):
    """Failure of a request to an LLM.

    Attributes:
        message: What failed, in a text for the operator — never the token.
        retryable: True when the same request can succeed on another attempt.
        retry_after: Seconds the API asked to wait, when it did; None when it did not.
    """

    def __init__(
        self,
        message: str,
        retryable: bool = False,
        retry_after: float | None = None,
    ) -> None:
        """Keep the text of the failure and its retry information.

        Args:
            message: What failed, in a text for the operator.
            retryable: True when the same request can succeed on another attempt.
            retry_after: Seconds to wait, when the API asked for a pause.
        """
        super().__init__(message)

        self._message = message
        self._retryable = retryable
        self._retry_after = retry_after

    @property
    def message(self) -> str:
        """Text of the failure. It mirrors the constructor parameter."""
        return self._message

    @property
    def retryable(self) -> bool:
        """Whether the request can be repeated. It mirrors the constructor parameter."""
        return self._retryable

    @property
    def retry_after(self) -> float | None:
        """Seconds to wait, when the API asked for a pause. It mirrors the constructor parameter."""
        return self._retry_after
