from __future__ import annotations

import inspect
import json
import sys
from importlib.metadata import PackageNotFoundError
from unittest import mock

import pytest
import sententia
from sententia.__main__ import main
from sententia.app import McpServerInfo
from sententia.index import Index, IndexSettings
from sententia.llm import AnthropicProvider, OpenaiProvider
from sententia.rag import RagPipeline
from sententia.storage import Storage

DEFAULT_INSTRUCTIONS = (
    "Use search first to find relevant passages in the knowledge base. Then use ask to answer the user's question "
    "from those passages. Use files to read a full source page by its path from the results of search or ask. "
    "Answer in the language of the user's question."
)
REQUIRED = ("SENTENTIA_DATA_DIR", "SENTENTIA_LLM_PROTOCOL", "SENTENTIA_LLM_URL", "SENTENTIA_LLM_MODEL")


class RecordingContainer:
    """A stand-in for the container of the service: it records how it was built and what was registered."""

    calls: dict[str, object]

    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs
        RecordingContainer.calls["container"] = self
        self.tools: list[object] = []
        self.resources: list[object] = []

    def add_mcp_tool(self, tool: object) -> None:
        self.tools.append(tool)

    def add_rest_resource(self, resource: object) -> None:
        self.resources.append(resource)

    def run(self, **kwargs: object) -> None:
        RecordingContainer.calls["run"] = kwargs
        failure = RecordingContainer.calls.get("run_failure")
        if failure is not None:
            raise failure


@pytest.fixture
def service(tmp_path, monkeypatch):
    """The required settings of the service in the environment and a known version; sets more variables on request."""
    monkeypatch.setenv("SENTENTIA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SENTENTIA_LLM_PROTOCOL", "openai")
    monkeypatch.setenv("SENTENTIA_LLM_URL", "https://api.example.com")
    monkeypatch.setenv("SENTENTIA_LLM_MODEL", "gpt-4")
    monkeypatch.setattr("sententia.__main__.version", lambda _name: "1.2.3")

    def set(**variables: str) -> None:
        for name, value in variables.items():
            monkeypatch.setenv("SENTENTIA_" + name.upper(), value)

    return set


@pytest.fixture
def assembly(monkeypatch, restore_logging):
    """Replaces the container by a recording stand-in and spies on the cells of the domain."""
    calls: dict[str, object] = {}
    RecordingContainer.calls = calls
    spies = {
        "storage": mock.Mock(wraps=Storage),
        "index": mock.Mock(wraps=Index),
        "openai": mock.Mock(wraps=OpenaiProvider),
        "anthropic": mock.Mock(wraps=AnthropicProvider),
        "rag": mock.Mock(wraps=RagPipeline),
    }
    monkeypatch.setattr("sententia.app.SententiaApp", RecordingContainer)
    monkeypatch.setattr("sententia.storage.Storage", spies["storage"])
    monkeypatch.setattr("sententia.index.Index", spies["index"])
    monkeypatch.setattr("sententia.llm.OpenaiProvider", spies["openai"])
    monkeypatch.setattr("sententia.llm.AnthropicProvider", spies["anthropic"])
    monkeypatch.setattr("sententia.rag.RagPipeline", spies["rag"])
    calls["spies"] = spies
    yield calls
    if spies["rag"].call_args is not None:
        spies["rag"].call_args.args[1].close()


def stderr_records(capsys) -> list[dict[str, object]]:
    """The JSON lines the service wrote to the error stream."""
    return [json.loads(line) for line in capsys.readouterr().err.splitlines() if line.startswith("{")]


class TestMainContract:
    """Tests of the module under test."""

    def test_main_importable_with_its_signature(self) -> None:
        parameters = inspect.signature(main).parameters

        assert list(parameters) == ["argv"]
        assert parameters["argv"].default is None

    def test_root_facade_exports_its_twenty_names(self) -> None:
        assert sententia.__all__ == [
            "AnthropicProvider",
            "AskRequest",
            "AskResource",
            "AskResponse",
            "AskTool",
            "FileResponse",
            "FilesResource",
            "FilesTool",
            "Index",
            "MCPTool",
            "OpenaiProvider",
            "RESTResource",
            "SearchRequest",
            "SearchResource",
            "SearchResponse",
            "SearchResultItem",
            "SearchTool",
            "SententiaApp",
            "Storage",
            "ask",
        ]

    @pytest.mark.parametrize("name", sententia.__all__)
    def test_root_facade_gives_every_name(self, name) -> None:
        assert getattr(sententia, name) is not None


class TestMain:
    """Tests of the module under test."""

    def test_main_starts_without_arguments_from_the_environment(self, service, assembly, knowledge_base) -> None:
        main([])

        assert assembly["run"] == {"host": "0.0.0.0", "port": 8000}
        container = assembly["container"]
        assert (container.kwargs["mcp_path"], container.kwargs["mcp_json_response"]) == ("/mcp", True)
        assert container.kwargs["mcp_stateless_http"] is True
        assert container.kwargs["job_interval"] == 60
        assert container.kwargs["server_info"] == McpServerInfo(
            title="Sententia",
            instructions=DEFAULT_INSTRUCTIONS,
            website_url="https://qarium.github.io/sententia/",
            version="1.2.3",
        )
        job, source = container.kwargs["periodic_job"], container.kwargs["health_source"]
        assert isinstance(job.__self__, Index)
        assert (job.__func__, source.__func__) == (Index.refresh, Index.health)
        assert source.__self__ is job.__self__

    def test_main_passes_the_settings_to_the_cells(self, service, assembly, knowledge_base) -> None:
        service(
            INDEX_PATH="/data/index.bin",
            LLM_TOKEN="sk-secret",
            LLM_TIMEOUT="2.5",
            LLM_ATTEMPTS="5",
            LLM_MAX_TOKENS="100",
            EMBEDDER_MODEL="intfloat/multilingual-e5-small",
            CHUNK_SIZE="400",
            CHUNK_OVERLAP="40",
            PASSAGE_PREFIX="p/ ",
            QUERY_PREFIX="q/ ",
            INDEX_CODE_BLOCKS="false",
            EXCLUDE_DIR_SUFFIXES=".git, .obsidian",
            REFRESH_INTERVAL="0",
            ASK_TOP="3",
            RAG_PROMPT="Answer {query} with {context}",
            RAG_NO_ANSWER="Nothing found",
            MCP_PATH="/protocol",
            MCP_JSON_RESPONSE="false",
            MCP_STATELESS_HTTP="false",
            MCP_TITLE="Knowledge",
            MCP_ICONS="https://example.com/i.png",
            HOST="127.0.0.1",
            PORT="9000",
        )
        spies = assembly["spies"]

        main([])

        assert spies["storage"].call_args.args[1] == [".git", ".obsidian"]
        index_call = spies["index"].call_args
        assert index_call.args[1] == "/data/index.bin"
        assert index_call.kwargs["settings"] == IndexSettings(
            embedder_model="intfloat/multilingual-e5-small",
            chunk_size=400,
            chunk_overlap=40,
            passage_prefix="p/ ",
            query_prefix="q/ ",
            index_code_blocks=False,
        )
        assert spies["openai"].call_args.args == ("https://api.example.com", "gpt-4", "sk-secret", 2.5, 5, 100)
        assert spies["rag"].call_args.args[2:] == ("Answer {query} with {context}", "Nothing found", 3)
        container = assembly["container"]
        assert (container.kwargs["mcp_path"], container.kwargs["mcp_json_response"]) == ("/protocol", False)
        assert container.kwargs["mcp_stateless_http"] is False
        assert (container.kwargs["job_interval"], assembly["run"]) == (0, {"host": "127.0.0.1", "port": 9000})
        assert (container.kwargs["server_info"].title, container.kwargs["server_info"].icons) == (
            "Knowledge",
            ["https://example.com/i.png"],
        )

    def test_main_registers_three_resources_in_rest_mode(self, service, assembly, knowledge_base) -> None:
        main([])

        assert [type(resource).__name__ for resource in assembly["container"].resources] == [
            "SearchResource",
            "AskResource",
            "FilesResource",
        ]
        assert assembly["container"].tools == []

    def test_main_registers_three_tools_in_mcp_mode(self, service, assembly, knowledge_base) -> None:
        service(MCP="true")

        main([])

        tools = assembly["container"].tools
        assert [tool.name for tool in tools] == ["search", "ask", "files"]
        assert [tool.title for tool in tools] == ["search", "ask", "files"]
        assert assembly["container"].resources == []

    def test_main_uses_the_anthropic_provider_for_anthropic(self, service, assembly, knowledge_base) -> None:
        service(LLM_PROTOCOL="anthropic", LLM_TOKEN="sk-ant")

        main([])

        spies = assembly["spies"]
        assert spies["anthropic"].call_args.args == ("https://api.example.com", "gpt-4", "sk-ant", 30.0, 3, None)
        spies["openai"].assert_not_called()

    def test_main_uses_the_openai_provider_for_ollama(self, service, assembly, knowledge_base) -> None:
        service(LLM_PROTOCOL="ollama")

        main([])

        assembly["spies"]["anthropic"].assert_not_called()
        assert assembly["spies"]["openai"].call_args.args[2] is None

    def test_main_reads_the_version_from_the_package(self, service, assembly, knowledge_base, monkeypatch) -> None:
        monkeypatch.setattr("sententia.__main__.version", lambda _name: "9.9.9")

        main([])

        assert assembly["container"].kwargs["server_info"].version == "9.9.9"

    def test_main_applies_logging_before_the_first_component(
        self, service, assembly, knowledge_base, monkeypatch
    ) -> None:
        from sententia import observability  # noqa: PLC0415

        order: list[str] = []
        monkeypatch.setattr(observability, "apply_logging_config", lambda _config: order.append("logging"))
        spies = assembly["spies"]
        real_storage = Storage
        monkeypatch.setattr(
            spies["storage"], "side_effect", lambda *args: (order.append("storage"), real_storage(*args))[1]
        )

        main([])

        assert order == ["logging", "storage"]

    def test_main_writes_the_start_record_without_the_token(self, service, assembly, knowledge_base, capsys) -> None:
        service(LLM_TOKEN="sk-secret-value", PORT="9000")

        main([])

        records = stderr_records(capsys)
        starting = next(record for record in records if record["message"] == "service starting")
        assert (starting["mode"], starting["host"], starting["port"]) == ("rest", "0.0.0.0", 9000)
        assert (starting["llm_protocol"], starting["llm_model"], starting["refresh_interval"]) == (
            "openai",
            "gpt-4",
            60,
        )
        assert "llm_token" not in starting
        assert "sk-secret-value" not in json.dumps(records)

    def test_main_command_line_overrides_the_environment(self, service, assembly, knowledge_base) -> None:
        service(PORT="9000")

        main(["--port", "9100"])

        assert assembly["run"] == {"host": "0.0.0.0", "port": 9100}

    def test_main_directory_argument_overrides_the_setting(self, service, assembly, monkeypatch, tmp_path) -> None:
        other = tmp_path / "other"
        other.mkdir()

        main([str(other), "--mcp"])

        assert assembly["spies"]["storage"].call_args.args[0] == str(other)
        assert len(assembly["container"].tools) == 3

    def test_main_closes_the_provider_after_the_server_stops(self, service, assembly, knowledge_base) -> None:
        assembly["run_failure"] = SystemExit(3)
        spies = assembly["spies"]

        with pytest.raises(SystemExit):
            main([])

        provider = spies["rag"].call_args.args[1]
        assert provider.client.is_closed

    def test_main_warns_about_unknown_variables(self, service, assembly, knowledge_base, capsys) -> None:
        service(FOO="1")

        main([])

        warnings = [record for record in stderr_records(capsys) if record["level"] == "WARNING"]
        assert [(record["message"], record["variables"]) for record in warnings] == [
            ("unknown settings variables", ["SENTENTIA_FOO"])
        ]

    def test_main_warns_when_the_version_is_unknown(
        self, service, assembly, knowledge_base, capsys, monkeypatch
    ) -> None:
        def missing(name: str) -> str:
            raise PackageNotFoundError(name)

        monkeypatch.setattr("sententia.__main__.version", missing)

        main([])

        warnings = [record for record in stderr_records(capsys) if record["level"] == "WARNING"]
        assert [record["message"] for record in warnings] == [
            "version of the package is unknown; the server reports 0.0.0"
        ]
        assert assembly["container"].kwargs["server_info"].version == "0.0.0"

    def test_main_reads_sys_argv_by_default(self, service, assembly, knowledge_base, monkeypatch) -> None:
        monkeypatch.setattr(sys, "argv", ["sententia", "--port", "9200"])

        main()

        assert assembly["run"] == {"host": "0.0.0.0", "port": 9200}

    def test_main_invalid_configuration_exits_one_without_traceback(self, tmp_path, capsys) -> None:
        with pytest.raises(SystemExit) as info:
            main([])

        assert info.value.code == 1
        err = capsys.readouterr().err
        assert [line.split(":")[0] for line in err.strip().splitlines()] == list(REQUIRED)
        assert all(line.endswith("required (not set by CLI, environment or .env)") for line in err.strip().splitlines())
        assert "Traceback" not in err

    def test_main_parser_mistake_exits_two(self, service, capsys) -> None:
        with pytest.raises(SystemExit) as info:
            main(["--nope"])

        assert info.value.code == 2
        assert "Traceback" not in capsys.readouterr().err

    def test_main_model_cannot_be_loaded_names_the_model(self, service, restore_logging, capsys) -> None:
        service(EMBEDDER_MODEL="missing/nope")

        with pytest.raises(SystemExit) as info:
            main([])

        assert info.value.code == 1
        lines = capsys.readouterr().err.strip().splitlines()
        assert (
            lines[-1]
            == "embedding model 'missing/nope' cannot be loaded — check the name, the network access or the local path"
        )
        assert "Traceback" not in "\n".join(lines)

    def test_main_server_start_failure_exits_one(self, service, assembly, knowledge_base, capsys) -> None:
        assembly["run_failure"] = SystemExit(3)
        capsys.readouterr()

        with pytest.raises(SystemExit) as info:
            main([])

        assert info.value.code == 1
        err = capsys.readouterr().err
        assert "sententia: the server failed to start" in err
        assert "Traceback" not in err

    def test_main_unexpected_failure_exits_one(self, service, monkeypatch, restore_logging, capsys) -> None:
        def explode(*args: object, **kwargs: object) -> None:
            raise RuntimeError("cable pulled")

        monkeypatch.setattr("sententia.storage.Storage", explode)

        with pytest.raises(SystemExit) as info:
            main([])

        assert info.value.code == 1
        lines = capsys.readouterr().err.strip().splitlines()

        assert lines[-1] == "sententia: RuntimeError: cable pulled"
        assert all(line.startswith("{") for line in lines[:-1])  # records of the log, not a raw traceback
        assert json.loads(lines[-2])["message"] == "service failed to start"
