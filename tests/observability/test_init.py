from __future__ import annotations

import sententia.observability as facade


class TestObservabilityFacade:
    """Tests of the module under test."""

    def test_observability_facade_exports_its_five_names(self) -> None:
        assert set(facade.__all__) == {
            "JsonFormatter",
            "TextFormatter",
            "apply_logging_config",
            "build_logging_config",
            "log_request",
        }
        for name in facade.__all__:
            assert getattr(facade, name) is not None
