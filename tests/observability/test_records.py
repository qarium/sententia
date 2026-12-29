from __future__ import annotations

import json
import logging
import sys
from unittest import mock

from sententia.api.search.models import SearchResponse, SearchResultItem
from sententia.observability import JsonFormatter, TextFormatter, log_request, records


def make_record(level: int, message: str, **extra: object) -> logging.LogRecord:
    return logging.getLogger("sententia.demo").makeRecord(
        "sententia.demo", level, __file__, 1, message, None, None, None, extra
    )


def failing_record(level: int, message: str, **extra: object) -> logging.LogRecord:
    try:
        raise RuntimeError("inner failure")
    except RuntimeError:
        record = make_record(level, message, **extra)
        record.exc_info = sys.exc_info()
        return record


class TestRecords:
    """Tests of the module under test."""

    def test_format_renders_fixed_fields_and_context(self) -> None:
        record = make_record(logging.INFO, "index loaded", files=12, chunks=156)

        line = json.loads(JsonFormatter().format(record))

        assert list(line) == ["time", "level", "logger", "message", "files", "chunks"]
        assert line["level"] == "INFO"
        assert line["logger"] == "sententia.demo"
        assert line["message"] == "index loaded"
        assert line["files"] == 12
        assert line["chunks"] == 156
        assert line["time"].endswith("+00:00")

    def test_format_renders_exception_as_own_field(self) -> None:
        record = failing_record(logging.ERROR, "index save failed", path="/data/index.bin")

        raw = JsonFormatter().format(record)

        line = json.loads(raw)
        assert line["message"] == "index save failed"
        assert line["path"] == "/data/index.bin"
        assert "RuntimeError: inner failure" in line["exception"]
        assert "\n" not in raw

    def test_format_renders_readable_line(self) -> None:
        record = make_record(logging.INFO, "text line", operation="search", top=10, results=3, duration_ms=42)

        line = TextFormatter().format(record)

        assert line.endswith(" INFO sententia.demo: text line operation='search' top=10 results=3 duration_ms=42")
        assert "+00:00" in line
        assert "\n" not in line

    def test_format_appends_traceback(self) -> None:
        record = failing_record(logging.ERROR, "failed")

        line = TextFormatter().format(record)

        first, *rest = line.splitlines()
        assert first.endswith(" ERROR sententia.demo: failed")
        assert "RuntimeError: inner failure" in "\n".join(rest)

    def test_log_request_writes_completed_record_and_details(self, caplog) -> None:
        caplog.set_level(logging.DEBUG)
        response = SearchResponse(results=[SearchResultItem(text="a", source="a.md", score=0.9)])

        with mock.patch.object(records, "monotonic", return_value=1000.05):
            log_request("search", {"top": 5}, 1000.0, results=1, query="what", best_score=0.9, response=response)

        completed, details = caplog.records
        assert (completed.levelname, completed.message) == ("INFO", "request completed")
        assert completed.operation == "search"
        assert completed.top == 5
        assert completed.results == 1
        assert completed.duration_ms == 50
        assert "what" not in completed.getMessage()
        assert not hasattr(completed, "query")
        assert (details.levelname, details.message) == ("DEBUG", "request details")
        assert details.query == "what"
        assert details.best_score == 0.9
        assert details.response == {"results": [{"text": "a", "source": "a.md", "score": 0.9}]}

    def test_log_request_writes_failed_record(self, caplog) -> None:
        caplog.set_level(logging.DEBUG)

        log_request("files", {"path": "x.md"}, 0.0, error="not_found")

        (record,) = caplog.records
        assert record.levelname == "INFO"
        assert record.message == "request failed"
        assert record.operation == "files"
        assert record.path == "x.md"
        assert record.results == 0
        assert record.error == "not_found"

    def test_log_request_without_details_writes_one_record(self, caplog) -> None:
        caplog.set_level(logging.DEBUG)

        log_request("ask", {"top": 10}, 0.0)

        assert len(caplog.records) == 1
        assert caplog.records[0].message == "request completed"

    def test_log_request_duration_in_milliseconds(self, caplog) -> None:
        caplog.set_level(logging.INFO)

        with mock.patch.object(records, "monotonic", return_value=7.0004):
            log_request("search", {"top": 1}, 7.0, results=1)

        assert caplog.records[0].duration_ms == 0

    def test_format_writes_value_without_json_form_as_text(self) -> None:
        record = make_record(logging.INFO, "value shown", value={"a"}, path="/a b/c.md")

        line = json.loads(JsonFormatter().format(record))

        assert line["value"] == "{'a'}"
        assert line["path"] == "/a b/c.md"

    def test_format_renders_a_message_with_percent_arguments(self) -> None:
        record = logging.getLogger("sententia.demo").makeRecord(
            "sententia.demo", logging.INFO, __file__, 1, "index %s", ("loaded",), None
        )

        line = json.loads(JsonFormatter().format(record))

        assert line["message"] == "index loaded"
