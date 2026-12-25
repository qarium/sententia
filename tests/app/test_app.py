from __future__ import annotations

import inspect
import json
import logging
import threading
import time
from typing import Any

import pytest
from mcp.server.mcpserver import MCPServer
from sententia.app import McpServerInfo, SententiaApp
from sententia.endpoints import RESTResource
from sententia.index import Index
from sententia.mcp import FilesTool, SearchTool
from sententia.storage import Storage
from starlette.testclient import TestClient

from mcp import Client
from tests.app.conftest import SERVER_INFO, run

UVICORN_RUN = "sententia.app.app.uvicorn.run"


class Echo(RESTResource):
    url_rule = "/echo"

    def post(self, text: str) -> dict[str, str]:
        return {"text": text}


def listed(server: MCPServer) -> dict[str, Any]:
    async def read() -> dict[str, Any]:
        return {tool.name: tool for tool in (await server.list_tools())}

    return run(read())


def call(server: MCPServer, name: str, arguments: dict[str, Any]) -> Any:
    async def invoke() -> Any:
        async with Client(server) as client:
            return await client.call_tool(name, arguments)

    return run(invoke())


def connect_legacy(server: MCPServer) -> tuple[Any, Any]:
    async def connect() -> tuple[Any, Any]:
        async with Client(server, mode="legacy") as client:
            return client.server_info, client.instructions

    return run(connect())


def job_threads() -> list[threading.Thread]:
    return [thread for thread in threading.enumerate() if thread.name == "sententia-periodic-job"]


class TestSententiaAppContract:
    """Tests of the module under test."""

    def test_app_facade_exports(self) -> None:
        import sententia.app as facade  # noqa: PLC0415

        assert set(facade.__all__) == {"McpServerInfo", "SententiaApp"}

    def test_app_constructor_defaults(self) -> None:
        parameters = list(inspect.signature(SententiaApp.__init__).parameters.items())[1:]

        assert [(name, parameter.default) for name, parameter in parameters] == [
            ("mcp_path", "/mcp"),
            ("mcp_json_response", True),
            ("mcp_stateless_http", True),
            ("server_info", None),
            ("periodic_job", None),
            ("job_interval", 0),
            ("health_source", None),
        ]

    def test_app_has_its_operations(self) -> None:
        for name in ("add_rest_resource", "add_mcp_tool", "build_mcp_server", "run", "health"):
            assert callable(getattr(SententiaApp, name))

    def test_health_handler_is_asynchronous(self) -> None:
        assert inspect.iscoroutinefunction(SententiaApp.health)


class TestSententiaApp:
    """Tests of the module under test."""

    def test_add_rest_resource_registers_the_overridden_methods_only(self) -> None:
        app = SententiaApp()
        app.add_rest_resource(Echo())

        routes = [(route.path, route.methods) for route in app._app.routes if hasattr(route, "methods")]

        assert ("/echo", {"POST"}) in routes
        assert ("/echo", {"GET"}) not in routes

    def test_rest_endpoints_answer_through_http(self, rest_app) -> None:
        rest_app._register_health_route()
        with TestClient(rest_app._app) as client:
            search = client.post("/search", json={"query": "authorization", "top": 1})
            ask = client.post("/ask", json={"query": "authorization"})
            files = client.get("/files/docs/setup.md")
            missing = client.get("/files/missing.md")

        assert (search.status_code, [item["source"] for item in search.json()["results"]]) == (200, ["auth.md"])
        assert (ask.status_code, ask.json()) == (200, {"answer": "the answer", "sources": ["auth.md", "docs/setup.md"]})
        assert files.json() == {"text": "# Setup\n\nInstall the service with pip.", "source": "docs/setup.md"}
        assert (missing.status_code, missing.json()) == (404, {"detail": "File not found: missing.md"})

    def test_health_route_is_registered_once(self) -> None:
        app = SententiaApp()

        app._register_health_route()
        app._register_health_route()

        assert [route.path for route in app._app.routes if getattr(route, "path", None) == "/health"] == ["/health"]

    def test_health_reports_the_source(self, knowledge_base, tmp_path) -> None:
        index = Index(Storage(str(tmp_path)))
        app = SententiaApp(health_source=index.health)
        app._register_health_route()

        with TestClient(app._app) as client:
            response = client.get("/health")

        body = response.json()
        assert response.status_code == 200
        assert set(body) == {"status", "last_save_error", "chunks", "stale", "checked_at"}
        assert (body["status"], body["last_save_error"], body["chunks"], body["stale"]) == ("ok", None, 2, False)

    def test_build_mcp_server_lists_tools_with_titles_and_hints(self, mcp_app) -> None:
        tools = listed(mcp_app.build_mcp_server())
        hints = {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}

        assert {name: tool.title for name, tool in tools.items()} == {
            "search": "search",
            "ask": "ask",
            "files": "files",
        }
        assert {
            name: tool.annotations.model_dump(by_alias=True, exclude_none=True) for name, tool in tools.items()
        } == {
            "search": hints,
            "ask": hints,
            "files": hints,
        }
        assert {name: sorted(tool.input_schema["properties"]) for name, tool in tools.items()} == {
            "search": ["query", "top"],
            "ask": ["query", "top"],
            "files": ["path"],
        }

    def test_build_mcp_server_carries_the_metadata(self, mcp_app) -> None:
        info, instructions = connect_legacy(mcp_app.build_mcp_server())

        assert info.model_dump(by_alias=True, exclude_none=True) == {
            "name": "Sententia",
            "title": SERVER_INFO.title,
            "version": SERVER_INFO.version,
            "websiteUrl": SERVER_INFO.website_url,
            "icons": [{"src": "https://example.com/icon.png"}],
        }
        assert instructions == SERVER_INFO.instructions

    def test_build_mcp_server_configures_no_logging(self, mcp_app, monkeypatch) -> None:
        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(logging, "basicConfig", lambda *_args, **kwargs: calls.append(kwargs))

        mcp_app.build_mcp_server()

        assert calls == []

    def test_mcp_tools_answer_through_the_client(self, mcp_app) -> None:
        server = mcp_app.build_mcp_server()

        search = call(server, "search", {"query": "authorization", "top": 1})
        many = call(server, "search", {"query": "authorization"})
        ask = call(server, "ask", {"query": "authorization"})
        files = call(server, "files", {"path": "docs/setup.md"})

        assert search.is_error is False
        assert json.loads(search.content[0].text)["source"] == "auth.md"
        assert search.structured_content == {
            "result": [
                {
                    "text": "Auth\n\nAuthorization uses OAuth two.",
                    "source": "auth.md",
                    "score": pytest.approx(0.75, abs=0.01),
                }
            ]
        }
        assert len(many.content) == 2
        assert json.loads(ask.content[0].text) == {"answer": "the answer", "sources": ["auth.md", "docs/setup.md"]}
        assert json.loads(files.content[0].text) == {
            "text": "# Setup\n\nInstall the service with pip.",
            "source": "docs/setup.md",
        }

    def test_health_route_next_to_the_mcp_endpoint(self, mcp_app) -> None:
        server = mcp_app.build_mcp_server()
        application = server.streamable_http_app(streamable_http_path="/mcp", json_response=True, stateless_http=True)

        with TestClient(application) as client:
            response = client.get("/health")

        assert (response.status_code, response.json()["status"]) == (200, "ok")

    def test_run_starts_the_rest_server_without_uvicorn_logging(self, rest_app, monkeypatch) -> None:
        calls: list[tuple[Any, dict[str, Any]]] = []
        monkeypatch.setattr(UVICORN_RUN, lambda app, **kwargs: calls.append((app, kwargs)))

        rest_app.run(host="127.0.0.1", port=9000)

        ((application, kwargs),) = calls
        assert application is rest_app._app
        assert kwargs == {"host": "127.0.0.1", "port": 9000, "log_config": None, "access_log": False}
        assert [getattr(route, "path", None) for route in rest_app._app.routes if getattr(route, "path", None)] == [
            "/openapi.json",
            "/docs",
            "/docs/oauth2-redirect",
            "/redoc",
            "/search",
            "/ask",
            "/files/{path:path}",
            "/health",
        ]

    @pytest.mark.parametrize(
        ("parameters", "expected"),
        [
            ({}, {"streamable_http_path": "/mcp", "json_response": True, "stateless_http": True}),
            (
                {"mcp_path": "/protocol", "mcp_json_response": False, "mcp_stateless_http": False},
                {"streamable_http_path": "/protocol", "json_response": False, "stateless_http": False},
            ),
        ],
    )
    def test_run_passes_transport_settings_to_the_mcp_server(self, tmp_path, monkeypatch, parameters, expected) -> None:
        calls: list[dict[str, Any]] = []
        monkeypatch.setattr(MCPServer, "run", lambda _self, **kwargs: calls.append(kwargs))
        app = SententiaApp(**parameters)
        app.add_mcp_tool(FilesTool(Storage(str(tmp_path))))

        app.run(host="127.0.0.1", port=9000)

        assert calls == [{"transport": "streamable-http", "host": "127.0.0.1", "port": 9000, **expected}]

    def test_run_starts_and_stops_the_periodic_job(self, monkeypatch) -> None:
        runs: list[int] = []
        seen: list[int] = []

        def serve(app, **kwargs) -> None:
            time.sleep(0.13)
            seen.append(len(job_threads()))

        monkeypatch.setattr(UVICORN_RUN, serve)
        app = SententiaApp(periodic_job=lambda: runs.append(1), job_interval=0.02)

        app.run()

        assert len(runs) >= 2
        assert seen == [1]
        time.sleep(0.06)
        count = len(runs)
        time.sleep(0.05)
        assert len(runs) == count
        assert job_threads() == []

    def test_run_writes_started_and_stopped_records(self, monkeypatch, caplog) -> None:
        caplog.set_level(logging.INFO)
        monkeypatch.setattr(UVICORN_RUN, lambda _app, **_kwargs: None)

        SententiaApp().run(host="127.0.0.1", port=9000)

        records = [record for record in caplog.records if record.name == "sententia.app.app"]
        assert [(record.message, record.mode) for record in records] == [
            ("server started", "rest"),
            ("server stopped", "rest"),
        ]
        assert (records[0].host, records[0].port) == ("127.0.0.1", 9000)

    def test_run_rejects_tools_and_resources_together(self, rest_app, tmp_path) -> None:
        rest_app.add_mcp_tool(FilesTool(Storage(str(tmp_path))))

        with pytest.raises(RuntimeError, match="mutually exclusive"):
            rest_app.run()

    def test_health_source_failure_still_answers(self, caplog) -> None:
        def broken() -> dict[str, Any]:
            raise RuntimeError("source failed")

        app = SententiaApp(health_source=broken)
        app._register_health_route()
        caplog.set_level(logging.ERROR)

        with TestClient(app._app) as client:
            response = client.get("/health")

        assert (response.status_code, response.json()) == (200, {"status": "error"})
        assert [record.message for record in caplog.records] == ["health source failed"]

    @pytest.mark.parametrize(
        ("path", "text"),
        [
            ("missing.md", "Error executing tool files: File not found: missing.md"),
            ("docs", "Error executing tool files: File not found: docs"),
            ("../outside.md", "Error executing tool files: File not found: ../outside.md"),
        ],
    )
    def test_mcp_expected_failure_reaches_the_model_with_its_text(self, mcp_app, path, text) -> None:
        result = call(mcp_app.build_mcp_server(), "files", {"path": path})

        assert (result.is_error, result.content[0].text) == (True, text)

    def test_mcp_unexpected_failure_stays_private(self, caplog) -> None:
        class Crashing(SearchTool):
            name = "crash"
            description = "Raises"

            def execute(self, query: str, top: int = 10) -> list[str]:
                raise RuntimeError("secret detail")

        app = SententiaApp()
        app.add_mcp_tool(Crashing(None))
        caplog.set_level(logging.ERROR)

        result = call(app.build_mcp_server(), "crash", {"query": "x"})

        assert (result.is_error, result.content[0].text) == (True, "Error executing tool crash")
        assert [record.getMessage() for record in caplog.records if record.levelname == "ERROR"] == [
            "Tool 'crash' raised an unexpected exception"
        ]

    def test_run_writes_stopped_record_when_server_fails(self, monkeypatch, caplog) -> None:
        caplog.set_level(logging.INFO)

        def fail(app, **kwargs) -> None:
            raise SystemExit(3)

        monkeypatch.setattr(UVICORN_RUN, fail)

        with pytest.raises(SystemExit):
            SententiaApp().run()

        records = [record for record in caplog.records if record.name == "sententia.app.app"]
        assert [record.message for record in records] == ["server started", "server stopped"]

    def test_health_without_source_answers_ok(self) -> None:
        app = SententiaApp()
        app._register_health_route()

        with TestClient(app._app) as client:
            response = client.get("/health")

        assert (response.status_code, response.json()) == (200, {"status": "ok"})

    def test_build_mcp_server_passes_only_what_is_set(self, tmp_path) -> None:
        app = SententiaApp()
        app.add_mcp_tool(FilesTool(Storage(str(tmp_path))))

        info, instructions = connect_legacy(app.build_mcp_server())

        assert info.model_dump(by_alias=True, exclude_none=True) == {"name": "Sententia", "version": ""}
        assert instructions is None

    def test_build_mcp_server_reports_an_empty_version_as_zero(self, tmp_path) -> None:
        app = SententiaApp(server_info=McpServerInfo())
        app.add_mcp_tool(FilesTool(Storage(str(tmp_path))))
        server = app.build_mcp_server()

        info, instructions = connect_legacy(server)

        assert info.model_dump(by_alias=True, exclude_none=True) == {"name": "Sententia", "version": "0.0.0"}
        assert instructions is None
        assert server.icons is None

    def test_mcp_empty_search_gives_the_text_of_an_empty_list(self, tmp_path) -> None:
        app = SententiaApp()
        app.add_mcp_tool(SearchTool(Index(Storage(str(tmp_path)))))

        result = call(app.build_mcp_server(), "search", {"query": "anything"})

        assert [block.text for block in result.content] == ["[]"]

    def test_run_applies_the_logging_configuration_of_a_host(self, monkeypatch) -> None:
        applied: list[Any] = []
        monkeypatch.setattr(UVICORN_RUN, lambda _app, **_kwargs: None)
        monkeypatch.setattr("sententia.app.app.apply_logging_config", applied.append)
        config = {"version": 1}

        SententiaApp().run(logging_config=config)
        SententiaApp().run()

        assert applied == [config]

    def test_run_without_interval_starts_no_job(self, monkeypatch) -> None:
        runs: list[int] = []
        monkeypatch.setattr(UVICORN_RUN, lambda _app, **_kwargs: None)

        SententiaApp(periodic_job=lambda: runs.append(1)).run()

        assert runs == []
        assert job_threads() == []
