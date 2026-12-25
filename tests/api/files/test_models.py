from __future__ import annotations

from sententia.api.files import FileResponse


def test_file_response_defaults() -> None:
    assert FileResponse().model_dump() == {"text": "", "source": ""}
