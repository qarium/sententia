from __future__ import annotations


class IndexBuildError(Exception):
    """Error of the start of the index: the model cannot be loaded, or the first index cannot be built."""

    def __init__(self, message: str) -> None:
        """Initialize the error with its text.

        Args:
            message: What failed, in a text for the operator; when the model is concerned, the text names the model.
        """
        self._message = message
        super().__init__(message)

    @property
    def message(self) -> str:
        """Text of the error. It mirrors the constructor parameter."""
        return self._message
