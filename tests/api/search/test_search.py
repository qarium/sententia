from __future__ import annotations

from sententia.api.search import SearchRequest, SearchResource
from sententia.endpoints import RESTResource


class TestSearchResourceContract:
    """Tests of the module under test."""

    def test_search_resource_is_a_rest_resource_at_search(self, index) -> None:
        resource = SearchResource(index)

        assert isinstance(resource, RESTResource)
        assert resource.url_rule == "/search"


class TestSearchResource:
    """Tests of the module under test."""

    def test_search_resource_post_returns_the_results(self, index) -> None:
        resource = SearchResource(index)

        response = resource.post(SearchRequest(query="authorization", top=1))

        assert response.model_dump() == {
            "results": [
                {
                    "text": "Auth\n\nAuthorization uses OAuth two.",
                    "source": "auth.md",
                    "score": response.results[0].score,
                }
            ]
        }
        assert response.results[0].score > 0.7

    def test_search_resource_passes_the_query_as_it_is(self, index, fake_embedder) -> None:
        fake_embedder.batches.clear()

        SearchResource(index).post(SearchRequest(query="authorization"))

        assert fake_embedder.batches == [["query: authorization"]]

    def test_search_resource_writes_the_request_records(self, index, request_log) -> None:
        resource = SearchResource(index)

        response = resource.post(SearchRequest(query="authorization", top=1))

        completed, details = request_log()
        assert completed[:2] == ("INFO", "request completed")
        assert completed[2] == {"operation": "search", "top": 1, "results": 1}
        assert details[:2] == ("DEBUG", "request details")
        assert details[2] == {
            "operation": "search",
            "query": "authorization",
            "best_score": response.results[0].score,
            "response": response.model_dump(mode="json"),
        }

    def test_search_resource_without_results_writes_a_record_without_score(self, tmp_path, request_log) -> None:
        from sententia.index import Index  # noqa: PLC0415
        from sententia.storage import Storage  # noqa: PLC0415

        resource = SearchResource(Index(Storage(str(tmp_path))))

        response = resource.post(SearchRequest(query="anything"))

        assert response.results == []
        completed, (level, message, fields) = request_log()
        assert completed[2] == {"operation": "search", "top": 10, "results": 0}
        assert (level, message) == ("DEBUG", "request details")
        assert fields == {"operation": "search", "query": "anything", "response": {"results": []}}
