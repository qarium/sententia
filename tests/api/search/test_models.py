from __future__ import annotations

import pytest
from pydantic import ValidationError
from sententia.api.search import SearchRequest, SearchResponse, SearchResultItem


def test_search_request_defaults() -> None:
    request = SearchRequest()

    assert request.model_dump() == {"query": "", "top": 10}


def test_search_result_item_defaults() -> None:
    assert SearchResultItem().model_dump() == {"text": "", "source": "", "score": 0.0}


def test_search_response_defaults_to_an_empty_list() -> None:
    assert SearchResponse().results == []


@pytest.mark.parametrize("top", [0, -1, 101])
def test_search_request_rejects_top_outside_one_to_hundred(top) -> None:
    with pytest.raises(ValidationError):
        SearchRequest(top=top)


@pytest.mark.parametrize("top", [1, 100])
def test_search_request_accepts_the_boundaries(top) -> None:
    assert SearchRequest(top=top).top == top
