from __future__ import annotations

from sententia.index import IndexBuildError


class TestIndexBuildError:
    """Tests of the module under test."""

    def test_index_build_error_carries_its_message(self) -> None:
        error = IndexBuildError("the index cannot be built")

        assert error.message == "the index cannot be built"
        assert str(error) == "the index cannot be built"
