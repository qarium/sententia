"""Integration: the entry point — command line, env file and environment together."""

from __future__ import annotations

import json

import pytest
from mcp.server.mcpserver import MCPServer


@pytest.fixture
def server_start(monkeypatch, restore_logging):
    """Intercepts the start of the server; returns what the servers were given."""
    calls: dict[str, object] = {}
    monkeypatch.setattr("sententia.app.app.uvicorn.run", lambda _application, **kwargs: calls.update({"rest": kwargs}))
    monkeypatch.setattr(MCPServer, "run", lambda self, **kwargs: calls.update({"mcp": kwargs, "server": self}))
    monkeypatch.setattr("sententia.__main__.version", lambda _name: "1.2.3")
    return calls


def env_file(tmp_path, **variables: str) -> str:
    """Writes an env file with the required settings and the given variables; returns its path."""
    content = {
        "SENTENTIA_DATA_DIR": str(tmp_path),
        "SENTENTIA_LLM_PROTOCOL": "openai",
        "SENTENTIA_LLM_URL": "https://api.example.com",
        "SENTENTIA_LLM_MODEL": "gpt-4",
        **variables,
    }
    path = tmp_path / "service.env"
    path.write_text("".join(f"{name}={value}\n" for name, value in content.items()), encoding="utf-8")
    return str(path)


class TestServiceStart:
    """Tests of the module under test."""

    def test_service_starts_from_an_env_file_without_arguments(
        self, server_start, tmp_path, knowledge_base, capsys
    ) -> None:
        (tmp_path / ".env").write_text(
            f"SENTENTIA_DATA_DIR={tmp_path}\nSENTENTIA_LLM_PROTOCOL=ollama\n"
            "SENTENTIA_LLM_URL=http://localhost:11434\nSENTENTIA_LLM_MODEL=llama3\n",
            encoding="utf-8",
        )

        from sententia.__main__ import main  # noqa: PLC0415

        main([])

        assert server_start["rest"] == {"host": "0.0.0.0", "port": 8000, "log_config": None, "access_log": False}
        records = [json.loads(line) for line in capsys.readouterr().err.splitlines() if line.startswith("{")]
        starting = next(record for record in records if record["message"] == "service starting")
        assert starting["llm_protocol"] == "ollama"
        assert starting["mode"] == "rest"

    def test_service_command_line_overrides_the_env_file(self, server_start, tmp_path, knowledge_base, capsys) -> None:
        path = env_file(tmp_path, SENTENTIA_PORT="9000", SENTENTIA_HOST="10.0.0.2")

        from sententia.__main__ import main  # noqa: PLC0415

        main(["--env-file", path, "--port", "9100", "--llm-model", "gpt-4o"])

        assert server_start["rest"] == {"host": "10.0.0.2", "port": 9100, "log_config": None, "access_log": False}
        records = [json.loads(line) for line in capsys.readouterr().err.splitlines() if line.startswith("{")]
        starting = next(record for record in records if record["message"] == "service starting")
        assert starting["llm_model"] == "gpt-4o"

    def test_service_starts_in_mcp_mode_from_the_env_file(self, server_start, tmp_path, knowledge_base, capsys) -> None:
        path = env_file(tmp_path, SENTENTIA_MCP="true", SENTENTIA_MCP_PATH="/protocol", SENTENTIA_PORT="9000")

        from sententia.__main__ import main  # noqa: PLC0415

        main(["--env-file", path])

        assert server_start["mcp"] == {
            "transport": "streamable-http",
            "host": "0.0.0.0",
            "port": 9000,
            "streamable_http_path": "/protocol",
            "json_response": True,
            "stateless_http": True,
        }
        records = [json.loads(line) for line in capsys.readouterr().err.splitlines() if line.startswith("{")]
        starting = next(record for record in records if record["message"] == "service starting")
        assert starting["mode"] == "mcp"

    def test_service_stops_on_a_broken_env_file(self, server_start, tmp_path, capsys) -> None:
        path = env_file(tmp_path)
        with (tmp_path / "service.env").open("a", encoding="utf-8") as stream:
            stream.write("SENTENTIA_PORT=7000\nthis line is broken\n")

        from sententia.__main__ import main  # noqa: PLC0415

        with pytest.raises(SystemExit) as info:
            main(["--env-file", path])

        assert info.value.code == 1
        assert capsys.readouterr().err.strip().splitlines() == [
            f"{path}: line 6 cannot be parsed — expected NAME=value lines"
        ]
        assert server_start == {}

    def test_service_stops_on_an_env_file_that_is_not_utf8(self, server_start, tmp_path, capsys) -> None:
        path = tmp_path / "legacy.env"
        path.write_bytes("SENTENTIA_RAG_NO_ANSWER=Нет данных\n".encode("cp1251"))

        from sententia.__main__ import main  # noqa: PLC0415

        with pytest.raises(SystemExit) as info:
            main(["--env-file", str(path)])

        assert info.value.code == 1
        assert capsys.readouterr().err.strip().splitlines() == [
            f"{path}: cannot be read as UTF-8 — expected a UTF-8 env file",
            "SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)",
            "SENTENTIA_LLM_PROTOCOL: required (not set by CLI, environment or .env)",
            "SENTENTIA_LLM_URL: required (not set by CLI, environment or .env)",
            "SENTENTIA_LLM_MODEL: required (not set by CLI, environment or .env)",
        ]
        assert server_start == {}
