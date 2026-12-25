from __future__ import annotations

from sententia.config import SententiaConfigError


class TestSententiaConfigError:
    """Tests of the module under test."""

    def test_sententia_config_error_carries_its_message(self) -> None:
        error = SententiaConfigError("SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)")

        assert error.message == "SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)"
        assert str(error) == error.message
        assert isinstance(error, Exception)
