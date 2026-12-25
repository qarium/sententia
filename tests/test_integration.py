"""Integration: the standalone service in REST mode — from the environment to an HTTP answer."""

from __future__ import annotations

import json

import pytest
from sententia.config import SententiaConfig
from sententia.llm.provider import LLMProviderError
from sententia.rag import DEFAULT_NO_ANSWER, DEFAULT_PROMPT_TEMPLATE
from starlette.testclient import TestClient

AUTH = "Auth\n\nAuthorization uses OAuth two."
SETUP = "# Setup\n\nInstall the service with pip."
HEALTH_KEYS = {"status", "last_save_error", "chunks", "stale", "checked_at"}


@pytest.fixture
def rest_service(monkeypatch, service_env, recording_provider, restore_logging):
    """Runs the entry point with the call to uvicorn intercepted; returns (application, run arguments)."""
    captured: list[tuple[object, dict[str, object]]] = []
    monkeypatch.setattr(
        "sententia.app.app.uvicorn.run", lambda application, **kwargs: captured.append((application, kwargs))
    )
    monkeypatch.setattr("sententia.llm.OpenaiProvider", recording_provider)
    monkeypatch.setattr("sententia.__main__.version", lambda _name: "1.2.3")
    service_env()

    def start(*argv: str) -> tuple[object, dict[str, object]]:
        from sententia.__main__ import main  # noqa: PLC0415

        main(list(argv))
        return captured[-1]

    return start


def log_records(capsys) -> list[dict[str, object]]:
    return [json.loads(line) for line in capsys.readouterr().err.splitlines() if line.startswith("{")]


class TestRestService:
    """Tests of the module under test."""

    def test_rest_service_answers_search_ask_files_and_health(self, rest_service, knowledge_base) -> None:
        application, _ = rest_service()

        with TestClient(application) as client:
            search = client.post("/search", json={"query": "authorization", "top": 1})
            ask = client.post("/ask", json={"query": "authorization", "top": 1})
            files = client.get("/files/docs/setup.md")
            health = client.get("/health")

        assert search.status_code == 200
        assert [(item["text"], item["source"]) for item in search.json()["results"]] == [(AUTH, "auth.md")]
        assert search.json()["results"][0]["score"] == pytest.approx(0.75, abs=0.01)
        assert (ask.status_code, ask.json()) == (200, {"answer": "the answer", "sources": ["auth.md"]})
        assert files.json() == {"text": SETUP, "source": "docs/setup.md"}
        assert health.status_code == 200
        assert set(health.json()) == HEALTH_KEYS
        assert (health.json()["status"], health.json()["chunks"], health.json()["stale"]) == ("ok", 2, False)

    def test_rest_service_passes_host_and_port_without_uvicorn_logging(
        self, rest_service, service_env, knowledge_base
    ) -> None:
        service_env(HOST="127.0.0.1", PORT="9000")

        _, run_arguments = rest_service()

        assert run_arguments == {"host": "127.0.0.1", "port": 9000, "log_config": None, "access_log": False}

    def test_rest_service_logs_every_request_once(self, rest_service, knowledge_base, capsys) -> None:
        application, _ = rest_service()
        start_records = log_records(capsys)

        with TestClient(application) as client:
            client.post("/search", json={"query": "authorization", "top": 1})
            client.post("/ask", json={"query": "authorization", "top": 1})
            client.get("/files/docs/setup.md")
            client.get("/files/missing.md")

        records = log_records(capsys)
        requests = [record for record in records if record["message"] in ("request completed", "request failed")]
        assert [(record["message"], record["operation"], record["results"]) for record in requests] == [
            ("request completed", "search", 1),
            ("request completed", "ask", 1),
            ("request completed", "files", 1),
            ("request failed", "files", 0),
        ]
        assert requests[-1]["error"] == "not_found"
        assert all(
            record["level"] == "INFO" and "duration_ms" in record and "query" not in record for record in requests
        )
        assert not [record for record in records if record["level"] == "DEBUG"]
        started = [record for record in start_records if record["message"] in ("service starting", "server started")]
        assert [record["mode"] for record in started] == ["rest", "rest"]

    def test_configuration_and_rag_keep_the_same_defaults(self, tmp_path, monkeypatch) -> None:
        monkeypatch.setenv("SENTENTIA_DATA_DIR", str(tmp_path))
        monkeypatch.setenv("SENTENTIA_LLM_PROTOCOL", "openai")
        monkeypatch.setenv("SENTENTIA_LLM_URL", "https://api.example.com")
        monkeypatch.setenv("SENTENTIA_LLM_MODEL", "gpt-4")

        config = SententiaConfig()

        assert config.rag_prompt == DEFAULT_PROMPT_TEMPLATE
        assert config.rag_no_answer == DEFAULT_NO_ANSWER
        assert (config.embedder_model, config.chunk_size, config.chunk_overlap) == (
            "intfloat/multilingual-e5-base",
            600,
            60,
        )

    def test_index_and_storage_agree_on_the_knowledge_base(self, knowledge_base, write, tmp_path) -> None:
        from sententia.index import Index  # noqa: PLC0415
        from sententia.storage import Storage  # noqa: PLC0415

        write("site/.next/cache.md", "# Cache")
        index = Index(Storage(str(tmp_path), [".next"]))

        assert [chunk["source"] for chunk in index.chunks] == ["auth.md", "docs/setup.md"]
        assert index.is_stale() is False
        (tmp_path / "site" / ".next" / "cache.md").write_text("# Changed", encoding="utf-8")

        assert index.is_stale() is False  # a change inside an excluded directory never makes the index stale

    def test_rest_service_answers_502_when_llm_is_unavailable(
        self, rest_service, recording_provider, monkeypatch, knowledge_base
    ) -> None:
        class Down(recording_provider):
            def __init__(self, *args, **kwargs) -> None:
                super().__init__(*args, **kwargs)
                self.failure = LLMProviderError("LLM unavailable")

        monkeypatch.setattr("sententia.llm.OpenaiProvider", Down)
        application, _ = rest_service()

        with TestClient(application) as client:
            ask = client.post("/ask", json={"query": "authorization"})

        assert (ask.status_code, ask.json()) == (502, {"detail": "LLM unavailable"})

    def test_rest_service_leaves_excluded_directories_out(
        self, rest_service, service_env, knowledge_base, write
    ) -> None:
        write("notes/.obsidian/workspace.md", "# Workspace")
        service_env(EXCLUDE_DIR_SUFFIXES=".obsidian, .next")
        application, _ = rest_service()

        with TestClient(application) as client:
            files = client.get("/files/notes/.obsidian/workspace.md")
            search = client.post("/search", json={"query": "workspace"})

        assert (files.status_code, files.json()) == (404, {"detail": "File not found: notes/.obsidian/workspace.md"})
        assert [item["source"] for item in search.json()["results"]] == ["auth.md", "docs/setup.md"]
