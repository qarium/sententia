from __future__ import annotations


class SententiaConfigError(Exception):
    """Error of an invalid configuration. It is raised when the configuration is created."""

    def __init__(self, message: str) -> None:
        """Initialize the error with its text.

        Args:
            message: Every failure of the configuration, one per line, in the order of the settings.
        """
        super().__init__(message)
        self.message = message

    @property
    def message(self) -> str:
        """Text of the error. It mirrors the constructor parameter."""
        return self._message

    @message.setter
    def message(self, value: str) -> None:
        self._message = value
