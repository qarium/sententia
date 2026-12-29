from __future__ import annotations

import pytest
from sententia.config import SententiaConfig, SententiaConfigError


@pytest.fixture
def settings(tmp_path, monkeypatch) -> dict[str, str]:
    """The required settings of the service, valid for an existing directory."""
    values = {
        "SENTENTIA_DATA_DIR": str(tmp_path),
        "SENTENTIA_LLM_PROTOCOL": "openai",
        "SENTENTIA_LLM_URL": "https://api.example.com",
        "SENTENTIA_LLM_MODEL": "gpt-4",
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return values


class TestSententiaConfigContract:
    """Tests of the module under test."""

    def test_sententia_config_importable_from_facade(self) -> None:
        import sententia.config as facade  # noqa: PLC0415

        assert set(facade.__all__) == {"SententiaConfig", "SententiaConfigError"}

    def test_sententia_config_holds_32_settings(self) -> None:
        fields = list(SententiaConfig.model_fields)

        assert len(fields) == 32
        assert "unknown_variables" not in fields


class TestSententiaConfig:
    """Tests of the module under test."""

    def test_sententia_config_reads_environment(self, settings, monkeypatch) -> None:
        monkeypatch.setenv("SENTENTIA_PORT", "9000")
        monkeypatch.setenv("SENTENTIA_CHUNK_SIZE", "400")
        monkeypatch.setenv("SENTENTIA_LLM_TIMEOUT", "2.5")
        monkeypatch.setenv("SENTENTIA_MCP", "true")

        config = SententiaConfig()

        assert config.port == 9000
        assert config.chunk_size == 400
        assert config.llm_timeout == 2.5
        assert config.mcp is True

    def test_sententia_config_priority_chain(self, settings, tmp_path, monkeypatch) -> None:
        monkeypatch.setenv("SENTENTIA_PORT", "9000")
        env_file = tmp_path / "service.env"
        env_file.write_text(
            "SENTENTIA_PORT=7000\nSENTENTIA_HOST=10.0.0.2\nSENTENTIA_LLM_TOKEN=sk-from-file\n", encoding="utf-8"
        )

        config = SententiaConfig(
            env_file=str(env_file), cli_overrides={"port": 1, "host": "127.0.0.1", "llm_token": None}
        )

        assert config.port == 1
        assert config.host == "127.0.0.1"
        assert config.llm_token == "sk-from-file"

    def test_sententia_config_values_given_in_code(self, tmp_path) -> None:
        config = SententiaConfig(
            data_dir=str(tmp_path),
            llm_protocol="ollama",
            llm_url="http://localhost:11434",
            llm_model="llama3",
            port=9000,
        )

        assert config.port == 9000
        assert config.llm_protocol == "ollama"

    def test_sententia_config_reads_comma_separated_lists(self, settings, monkeypatch) -> None:
        monkeypatch.setenv("SENTENTIA_EXCLUDE_DIR_SUFFIXES", ".git, .obsidian,,")
        monkeypatch.setenv("SENTENTIA_MCP_ICONS", "https://a.example/i.png, http://b.example/j.png")

        config = SententiaConfig()

        assert config.exclude_dir_suffixes == [".git", ".obsidian"]
        assert config.mcp_icons == ["https://a.example/i.png", "http://b.example/j.png"]

    def test_sententia_config_reads_env_file(self, settings, tmp_path, monkeypatch) -> None:
        monkeypatch.delenv("SENTENTIA_LLM_MODEL")
        env_file = tmp_path / "service.env"
        env_file.write_text('SENTENTIA_LLM_MODEL="claude-3"\nSENTENTIA_PORT=7000\n', encoding="utf-8")

        config = SententiaConfig(env_file=str(env_file))

        assert config.llm_model == "claude-3"
        assert config.port == 7000

    def test_sententia_config_reads_default_env_file(self, settings, tmp_path) -> None:
        (tmp_path / ".env").write_text("SENTENTIA_PORT=7100\n", encoding="utf-8")

        assert SententiaConfig().port == 7100

    def test_sententia_config_reports_missing_env_file(self, tmp_path) -> None:
        missing = tmp_path / "missing.env"

        with pytest.raises(SententiaConfigError) as info:
            SententiaConfig(env_file=str(missing))

        assert info.value.message.splitlines() == [
            f"{missing}: cannot be read (No such file or directory) — expected an existing, readable env file",
            "SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)",
            "SENTENTIA_LLM_PROTOCOL: required (not set by CLI, environment or .env)",
            "SENTENTIA_LLM_URL: required (not set by CLI, environment or .env)",
            "SENTENTIA_LLM_MODEL: required (not set by CLI, environment or .env)",
        ]

    def test_sententia_config_reports_env_file_that_is_not_utf8(self, settings, tmp_path) -> None:
        env_file = tmp_path / "legacy.env"
        env_file.write_bytes("SENTENTIA_RAG_NO_ANSWER=Нет данных\n".encode("cp1251"))

        with pytest.raises(SententiaConfigError) as info:
            SententiaConfig(env_file=str(env_file))

        assert info.value.message == f"{env_file}: cannot be read as UTF-8 — expected a UTF-8 env file"

    def test_sententia_config_reports_default_env_file_that_is_not_utf8(self, settings, tmp_path) -> None:
        (tmp_path / ".env").write_bytes(b"SENTENTIA_PORT=\xff\xfe\n")

        with pytest.raises(SententiaConfigError) as info:
            SententiaConfig()

        assert info.value.message == ".env: cannot be read as UTF-8 — expected a UTF-8 env file"

    def test_sententia_config_reports_broken_line_of_env_file(self, settings, tmp_path) -> None:
        env_file = tmp_path / "service.env"
        env_file.write_text("SENTENTIA_PORT=7000\nthis line is broken\n", encoding="utf-8")

        with pytest.raises(SententiaConfigError) as info:
            SententiaConfig(env_file=str(env_file))

        assert info.value.message == f"{env_file}: line 2 cannot be parsed — expected NAME=value lines"

    def test_sententia_config_reports_unquoted_multiline_value(self, settings, tmp_path) -> None:
        env_file = tmp_path / "service.env"
        env_file.write_text("SENTENTIA_RAG_NO_ANSWER=line one\nline two\n", encoding="utf-8")

        with pytest.raises(SententiaConfigError) as info:
            SententiaConfig(env_file=str(env_file))

        assert info.value.message == f"{env_file}: line 2 cannot be parsed — expected NAME=value lines"

    def test_sententia_config_keeps_env_file_as_written(self, settings, tmp_path) -> None:
        env_file = tmp_path / "service.env"
        env_file.write_text(
            'SENTENTIA_RAG_PROMPT="Answer from {context}\nthe text ${HOME} and {query}"\nSENTENTIA_QUERY_PREFIX=\n',
            encoding="utf-8",
        )

        config = SententiaConfig(env_file=str(env_file))

        assert config.rag_prompt == "Answer from {context}\nthe text ${HOME} and {query}"
        assert config.query_prefix == ""

    def test_sententia_config_accepts_lower_case_name_in_env_file(self, settings, tmp_path) -> None:
        env_file = tmp_path / "service.env"
        env_file.write_text("sententia_port=7200\n", encoding="utf-8")

        assert SententiaConfig(env_file=str(env_file)).port == 7200

    @pytest.mark.parametrize(
        ("variable", "field", "default"),
        [
            ("SENTENTIA_HOST", "host", "0.0.0.0"),
            ("SENTENTIA_LLM_TOKEN", "llm_token", None),
            ("SENTENTIA_INDEX_PATH", "index_path", None),
            ("SENTENTIA_CHUNK_SIZE", "chunk_size", 600),
            ("SENTENTIA_EXCLUDE_DIR_SUFFIXES", "exclude_dir_suffixes", []),
            ("SENTENTIA_MCP_ICONS", "mcp_icons", None),
        ],
    )
    def test_sententia_config_empty_value_is_not_set(self, settings, monkeypatch, variable, field, default) -> None:
        monkeypatch.setenv(variable, "")

        assert getattr(SententiaConfig(), field) == default

    def test_sententia_config_empty_prefix_is_the_setting(self, settings, monkeypatch) -> None:
        monkeypatch.setenv("SENTENTIA_PASSAGE_PREFIX", "")
        monkeypatch.setenv("SENTENTIA_QUERY_PREFIX", "")

        config = SententiaConfig()

        assert config.passage_prefix == ""
        assert config.query_prefix == ""

    def test_sententia_config_accepts_prefix_next_to_a_word(self, settings, monkeypatch) -> None:
        monkeypatch.setenv("SENTENTIA_RAG_PROMPT", "Контекст:{context} Вопрос:{query}")

        assert SententiaConfig().rag_prompt == "Контекст:{context} Вопрос:{query}"

    def test_sententia_config_defaults(self, settings) -> None:
        config = SententiaConfig()

        assert config.index_path is None
        assert config.llm_token is None
        assert config.mcp is False
        assert config.host == "0.0.0.0"
        assert config.port == 8000
        assert config.refresh_interval == 60
        assert config.index_code_blocks is True
        assert config.chunk_size == 600
        assert config.chunk_overlap == 60
        assert config.embedder_model == "intfloat/multilingual-e5-base"
        assert config.passage_prefix == "passage: "
        assert config.query_prefix == "query: "
        assert config.exclude_dir_suffixes == []
        assert config.mcp_title == "Sententia"
        assert config.mcp_website_url == "https://qarium.github.io/sententia/"
        assert config.mcp_icons is None
        assert config.mcp_json_response is True
        assert config.mcp_stateless_http is True
        assert config.mcp_path == "/mcp"
        assert config.ask_top == 10
        assert config.rag_no_answer == "Недостаточно данных для ответа на данный вопрос"
        assert config.llm_timeout == 30.0
        assert config.llm_max_tokens is None
        assert config.llm_attempts == 3
        assert config.log_level == "INFO"
        assert config.log_format == "json"
        assert config.unknown_variables == []

    def test_sententia_config_reports_every_required_setting(self, tmp_path) -> None:
        with pytest.raises(SententiaConfigError) as info:
            SententiaConfig()

        assert info.value.message.splitlines() == [
            "SENTENTIA_DATA_DIR: required (not set by CLI, environment or .env)",
            "SENTENTIA_LLM_PROTOCOL: required (not set by CLI, environment or .env)",
            "SENTENTIA_LLM_URL: required (not set by CLI, environment or .env)",
            "SENTENTIA_LLM_MODEL: required (not set by CLI, environment or .env)",
        ]
        assert str(info.value) == info.value.message

    @pytest.mark.parametrize(
        ("variable", "value", "line"),
        [
            (
                "SENTENTIA_LLM_PROTOCOL",
                "gpt",
                "SENTENTIA_LLM_PROTOCOL: 'gpt' — expected one of: openai, anthropic, ollama",
            ),
            ("SENTENTIA_PORT", "70000", "SENTENTIA_PORT: 70000 — expected a number from 1 to 65535"),
            ("SENTENTIA_PORT", "abc", "SENTENTIA_PORT: abc — expected a number from 1 to 65535"),
            ("SENTENTIA_PORT", "0", "SENTENTIA_PORT: 0 — expected a number from 1 to 65535"),
            (
                "SENTENTIA_REFRESH_INTERVAL",
                "-5",
                "SENTENTIA_REFRESH_INTERVAL: -5 — expected a whole number of seconds, 0 or greater",
            ),
            ("SENTENTIA_CHUNK_SIZE", "0", "SENTENTIA_CHUNK_SIZE: 0 — expected a whole number greater than 0"),
            (
                "SENTENTIA_CHUNK_OVERLAP",
                "700",
                "SENTENTIA_CHUNK_OVERLAP: 700 — expected a value less than the chunk size",
            ),
            ("SENTENTIA_ASK_TOP", "0", "SENTENTIA_ASK_TOP: 0 — expected a whole number, 1 or greater"),
            ("SENTENTIA_LLM_MAX_TOKENS", "0", "SENTENTIA_LLM_MAX_TOKENS: 0 — expected a whole number greater than 0"),
            ("SENTENTIA_LLM_ATTEMPTS", "0", "SENTENTIA_LLM_ATTEMPTS: 0 — expected a whole number, 1 or greater"),
            ("SENTENTIA_LLM_TIMEOUT", "0", "SENTENTIA_LLM_TIMEOUT: 0 — expected a number of seconds greater than 0"),
            (
                "SENTENTIA_LLM_TIMEOUT",
                "abc",
                "SENTENTIA_LLM_TIMEOUT: abc — expected a number of seconds greater than 0",
            ),
            ("SENTENTIA_MCP", "maybe", "SENTENTIA_MCP: maybe — expected true or false"),
            ("SENTENTIA_MCP_PATH", "mcp", "SENTENTIA_MCP_PATH: mcp — expected a path that starts with /"),
            (
                "SENTENTIA_MCP_WEBSITE_URL",
                "ftp://x",
                "SENTENTIA_MCP_WEBSITE_URL: ftp://x — expected an http or https URL",
            ),
            (
                "SENTENTIA_LOG_LEVEL",
                "verbose",
                "SENTENTIA_LOG_LEVEL: 'verbose' — expected one of: DEBUG, INFO, WARNING, ERROR, CRITICAL",
            ),
            ("SENTENTIA_LOG_FORMAT", "xml", "SENTENTIA_LOG_FORMAT: 'xml' — expected one of: json, text"),
        ],
    )
    def test_sententia_config_rejects_value_outside_its_rule(
        self, settings, monkeypatch, variable, value, line
    ) -> None:
        monkeypatch.setenv(variable, value)

        with pytest.raises(SententiaConfigError) as info:
            SententiaConfig()

        assert info.value.message == line

    def test_sententia_config_reports_failures_together_in_order(self, settings, monkeypatch) -> None:
        monkeypatch.setenv("SENTENTIA_LLM_PROTOCOL", "gpt")
        monkeypatch.setenv("SENTENTIA_PORT", "70000")
        monkeypatch.setenv("SENTENTIA_CHUNK_SIZE", "abc")
        monkeypatch.setenv("SENTENTIA_CHUNK_OVERLAP", "-1")

        with pytest.raises(SententiaConfigError) as info:
            SententiaConfig()

        assert info.value.message.splitlines() == [
            "SENTENTIA_LLM_PROTOCOL: 'gpt' — expected one of: openai, anthropic, ollama",
            "SENTENTIA_PORT: 70000 — expected a number from 1 to 65535",
            "SENTENTIA_CHUNK_SIZE: abc — expected a whole number greater than 0",
            "SENTENTIA_CHUNK_OVERLAP: -1 — expected a whole number, 0 or greater, less than the chunk size",
        ]

    def test_sententia_config_rejects_missing_directory(self, monkeypatch, tmp_path) -> None:
        monkeypatch.setenv("SENTENTIA_DATA_DIR", str(tmp_path / "missing"))
        monkeypatch.setenv("SENTENTIA_LLM_PROTOCOL", "openai")
        monkeypatch.setenv("SENTENTIA_LLM_URL", "https://api.example.com")
        monkeypatch.setenv("SENTENTIA_LLM_MODEL", "gpt-4")

        with pytest.raises(SententiaConfigError) as info:
            SententiaConfig()

        assert info.value.message == f"SENTENTIA_DATA_DIR: {tmp_path / 'missing'} — expected an existing directory"

    def test_sententia_config_requires_token_for_anthropic(self, settings, monkeypatch) -> None:
        monkeypatch.setenv("SENTENTIA_LLM_PROTOCOL", "anthropic")

        with pytest.raises(SententiaConfigError) as info:
            SententiaConfig()

        assert info.value.message == "SENTENTIA_LLM_TOKEN: required for anthropic — expected an API key"

    def test_sententia_config_rejects_bad_icon_url(self, settings, monkeypatch) -> None:
        monkeypatch.setenv("SENTENTIA_MCP_ICONS", "https://a.example/i.png, icon.png")

        with pytest.raises(SententiaConfigError) as info:
            SententiaConfig()

        assert info.value.message == "SENTENTIA_MCP_ICONS: icon.png — expected http or https URLs"

    @pytest.mark.parametrize(
        ("template", "line"),
        [
            ("Answer the question.", "SENTENTIA_RAG_PROMPT: {context} is missing — expected {context} and {query}"),
            ("{context}", "SENTENTIA_RAG_PROMPT: {query} is missing — expected {context} and {query}"),
            (
                "{context} {question}",
                "SENTENTIA_RAG_PROMPT: {question} is not a placeholder — expected {context} and {query}",
            ),
        ],
    )
    def test_sententia_config_rejects_prompt_template(self, settings, monkeypatch, template, line) -> None:
        monkeypatch.setenv("SENTENTIA_RAG_PROMPT", template)

        with pytest.raises(SententiaConfigError) as info:
            SententiaConfig()

        assert info.value.message == line

    def test_sententia_config_token_stays_out_of_message_and_repr(self, settings, monkeypatch) -> None:
        monkeypatch.setenv("SENTENTIA_LLM_TOKEN", "sk-secret-value")
        monkeypatch.setenv("SENTENTIA_PORT", "abc")

        with pytest.raises(SententiaConfigError) as info:
            SententiaConfig()

        assert "sk-secret-value" not in info.value.message
        monkeypatch.setenv("SENTENTIA_PORT", "8000")
        assert "sk-secret-value" not in repr(SententiaConfig())

    def test_sententia_config_token_of_wrong_type_is_not_shown(self, settings) -> None:
        with pytest.raises(SententiaConfigError) as info:
            SententiaConfig(llm_token=1234567890)

        assert "SENTENTIA_LLM_TOKEN: invalid type — expected an API key" in info.value.message.splitlines()
        assert "1234567890" not in info.value.message

    def test_sententia_config_zero_interval_is_valid(self, settings, monkeypatch) -> None:
        monkeypatch.setenv("SENTENTIA_REFRESH_INTERVAL", "0")

        assert SententiaConfig().refresh_interval == 0

    def test_sententia_config_collects_unknown_variables(self, settings, tmp_path, monkeypatch) -> None:
        monkeypatch.setenv("SENTENTIA_FOO", "1")
        monkeypatch.setenv("sententia_bar", "2")
        env_file = tmp_path / "service.env"
        env_file.write_text("SENTENTIA_BAZ=3\n", encoding="utf-8")

        config = SententiaConfig(env_file=str(env_file))

        assert config.unknown_variables == ["SENTENTIA_BAZ", "SENTENTIA_FOO", "sententia_bar"]

    def test_sententia_config_ignores_names_without_the_prefix_in_env_file(self, settings, tmp_path) -> None:
        env_file = tmp_path / "service.env"
        env_file.write_text("# a comment\nOTHER_APP=1\n\nPATH=/usr/bin\n", encoding="utf-8")

        config = SententiaConfig(env_file=str(env_file))

        assert config.unknown_variables == []
        assert config.port == 8000
