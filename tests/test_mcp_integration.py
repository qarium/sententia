"""Integration: the standalone service in MCP mode — from the environment to what an MCP client receives."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from mcp.server.mcpserver import MCPServer
from sententia.config import SententiaConfig
from sententia.llm.provider import LLMProviderError
from sententia.storage import Storage
from starlette.testclient import TestClient

from mcp import Client

HINTS = {"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


def log_lines(capsys) -> list[dict[str, object]]:
    """The JSON lines the service wrote to the error stream."""
    return [json.loads(line) for line in capsys.readouterr().err.splitlines() if line.startswith("{")]


def listing(server: MCPServer) -> list[Any]:
    async def read() -> list[Any]:
        async with Client(server) as client:
            return (await client.list_tools()).tools

    return run(read())


def calling(server: MCPServer, name: str, arguments: dict[str, Any]) -> Any:
    async def call() -> Any:
        async with Client(server) as client:
            return await client.call_tool(name, arguments)

    return run(call())


def connecting(server: MCPServer) -> tuple[Any, Any]:
    async def connect() -> tuple[Any, Any]:
        async with Client(server, mode="legacy") as client:
            return client.server_info, client.instructions

    return run(connect())


@pytest.fixture
def mcp_service(monkeypatch, service_env, recording_provider, restore_logging):
    """Runs the entry point in MCP mode with the start of the server intercepted; returns (server, run arguments)."""
    captured: list[tuple[MCPServer, dict[str, Any]]] = []
    monkeypatch.setattr(MCPServer, "run", lambda self, **kwargs: captured.append((self, kwargs)))
    monkeypatch.setattr("sententia.llm.OpenaiProvider", recording_provider)
    monkeypatch.setattr("sententia.__main__.version", lambda _name: "1.2.3")
    service_env(MCP="true")

    def start(*argv: str) -> tuple[MCPServer, dict[str, Any]]:
        from sententia.__main__ import main  # noqa: PLC0415

        main(list(argv))
        return captured[-1]

    return start


class TestMcpService:
    """Tests of the module under test."""

    def test_mcp_service_passes_transport_settings_host_and_port(
        self, mcp_service, service_env, knowledge_base
    ) -> None:
        service_env(MCP_PATH="/protocol", MCP_JSON_RESPONSE="false", PORT="9000")

        _, run_arguments = mcp_service()

        assert run_arguments == {
            "transport": "streamable-http",
            "host": "0.0.0.0",
            "port": 9000,
            "streamable_http_path": "/protocol",
            "json_response": False,
            "stateless_http": True,
        }

    def test_mcp_client_sees_three_tools_with_titles_and_hints(self, mcp_service, knowledge_base) -> None:
        server, _ = mcp_service()

        tools = listing(server)

        assert [tool.name for tool in tools] == ["search", "ask", "files"]
        assert [tool.title for tool in tools] == ["search", "ask", "files"]
        assert [tool.annotations.model_dump(by_alias=True, exclude_none=True) for tool in tools] == [HINTS] * 3

    def test_mcp_client_sees_the_server_metadata_on_initialize(self, mcp_service, service_env, knowledge_base) -> None:
        service_env(MCP_TITLE="Docs", MCP_ICONS="https://example.com/i.png")
        server, _ = mcp_service()
        defaults = SententiaConfig()

        info, instructions = connecting(server)

        assert info.model_dump(by_alias=True, exclude_none=True) == {
            "name": "Sententia",
            "title": "Docs",
            "version": "1.2.3",
            "websiteUrl": defaults.mcp_website_url,
            "icons": [{"src": "https://example.com/i.png"}],
        }
        assert instructions == defaults.mcp_instructions

    def test_mcp_client_gets_answers(self, mcp_service, knowledge_base) -> None:
        server, _ = mcp_service()

        search = calling(server, "search", {"query": "authorization", "top": 1})
        ask = calling(server, "ask", {"query": "authorization"})
        files = calling(server, "files", {"path": "docs/setup.md"})

        assert search.is_error is False
        assert search.structured_content == {
            "result": [
                {
                    "text": "Auth\n\nAuthorization uses OAuth two.",
                    "source": "auth.md",
                    "score": pytest.approx(0.75, abs=0.01),
                }
            ]
        }
        assert ask.structured_content == {"answer": "the answer", "sources": ["auth.md", "docs/setup.md"]}
        assert files.structured_content == {
            "text": "# Setup\n\nInstall the service with pip.",
            "source": "docs/setup.md",
        }

    def test_health_next_to_the_mcp_endpoint(self, mcp_service, knowledge_base) -> None:
        server, _ = mcp_service()
        application = server.streamable_http_app(streamable_http_path="/mcp", json_response=True, stateless_http=True)

        with TestClient(application) as client:
            response = client.get("/health")

        assert response.status_code == 200
        assert (response.json()["status"], response.json()["chunks"]) == ("ok", 2)

    def test_mcp_client_gets_informative_expected_failures(
        self, mcp_service, recording_provider, monkeypatch, knowledge_base
    ) -> None:
        class Down(recording_provider):
            def __init__(self, *args, **kwargs) -> None:
                super().__init__(*args, **kwargs)
                self.failure = LLMProviderError("the API did not answer in time")

        monkeypatch.setattr("sententia.llm.OpenaiProvider", Down)
        server, _ = mcp_service()

        files = calling(server, "files", {"path": "missing.md"})
        ask = calling(server, "ask", {"query": "authorization"})

        assert (files.is_error, files.content[0].text) == (
            True,
            "Error executing tool files: File not found: missing.md",
        )
        assert (ask.is_error, ask.content[0].text) == (True, "Error executing tool ask: LLM unavailable")

    def test_mcp_client_gets_a_generic_text_and_the_log_gets_the_details(
        self, mcp_service, monkeypatch, knowledge_base, capsys
    ) -> None:
        def explode(self, file_path: str) -> dict[str, str]:
            raise RuntimeError("secret detail")

        monkeypatch.setattr(Storage, "read_file", explode)
        server, _ = mcp_service()
        capsys.readouterr()

        files = calling(server, "files", {"path": "docs/setup.md"})

        assert (files.is_error, files.content[0].text) == (True, "Error executing tool files")
        errors = [record for record in log_lines(capsys) if record["level"] == "ERROR"]
        assert [record["message"] for record in errors] == ["Tool 'files' raised an unexpected exception"]
        assert "RuntimeError: secret detail" in errors[0]["exception"]
