from __future__ import annotations


class SententiaConfigError(Exception):
    """Error of an invalid configuration. It is raised when the configuration is created."""

    def __init__(self, message: str) -> None:
        """Initialize the error with its text.

        Args:
            message: Every failure of the configuration, one per line, in the order of the settings.
        """
        raise NotImplementedError

    @property
    def message(self) -> str:
        """Text of the error. It mirrors the constructor parameter."""
        raise NotImplementedError
