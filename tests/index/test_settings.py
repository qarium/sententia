from __future__ import annotations

import pytest
from pydantic import ValidationError
from sententia.index import IndexSettings


def test_index_settings_defaults() -> None:
    settings = IndexSettings()

    assert settings.model_dump() == {
        "embedder_model": "intfloat/multilingual-e5-base",
        "chunk_size": 600,
        "chunk_overlap": 60,
        "passage_prefix": "passage: ",
        "query_prefix": "query: ",
        "index_code_blocks": True,
    }


def test_index_settings_keep_custom_values() -> None:
    settings = IndexSettings(
        chunk_size=400, chunk_overlap=40, index_code_blocks=False, passage_prefix="", query_prefix=""
    )

    assert (settings.chunk_size, settings.chunk_overlap, settings.index_code_blocks) == (400, 40, False)
    assert (settings.passage_prefix, settings.query_prefix) == ("", "")


@pytest.mark.parametrize(
    "kwargs",
    [{"chunk_size": 0}, {"chunk_size": -5}, {"chunk_overlap": -1}, {"chunk_overlap": 600}],
)
def test_index_settings_reject_values_that_break_the_rules(kwargs) -> None:
    with pytest.raises(ValidationError):
        IndexSettings(**kwargs)


@pytest.mark.parametrize(
    "kwargs", [{"chunk_overlap": 0}, {"chunk_overlap": 599}, {"chunk_size": 1, "chunk_overlap": 0}]
)
def test_index_settings_accept_the_boundaries(kwargs) -> None:
    assert IndexSettings(**kwargs).chunk_overlap == kwargs["chunk_overlap"]
