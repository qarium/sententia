from __future__ import annotations

from typing import Any

import pytest
from sententia.endpoints import RESTResource


class EchoResource(RESTResource):
    url_rule = "/echo"

    def post(self, text: str) -> dict[str, Any]:
        return {"text": text}


class TestRestResource:
    """Tests of the module under test."""

    def test_rest_resource_url_rule_is_abstract(self) -> None:
        with pytest.raises(NotImplementedError):
            _ = RESTResource().url_rule

    def test_rest_resource_override_answers(self) -> None:
        resource = EchoResource()

        assert resource.url_rule == "/echo"
        assert resource.post("hello") == {"text": "hello"}
        with pytest.raises(NotImplementedError, match="Method Not Allowed"):
            resource.get()

    def test_rest_resource_defaults_reject_every_method(self) -> None:
        resource = RESTResource()

        for method in ("get", "post", "put", "delete"):
            with pytest.raises(NotImplementedError, match="Method Not Allowed"):
                getattr(resource, method)()
