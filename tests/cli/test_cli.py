from __future__ import annotations

import inspect
from unittest import mock

import pytest
from sententia.cli import ParseCliResult, parse_cli_args


class TestCliContract:
    """Tests of the module under test."""

    def test_parse_cli_args_importable_from_facade(self) -> None:
        assert callable(parse_cli_args)
        assert set(inspect.signature(parse_cli_args).parameters) == {"argv"}

    def test_parse_cli_result_has_ten_optional_values(self) -> None:
        fields = ParseCliResult.model_fields

        assert set(fields) == {
            "data_dir",
            "env_file",
            "index_path",
            "llm_protocol",
            "llm_url",
            "llm_model",
            "llm_token",
            "mcp",
            "host",
            "port",
        }
        assert all(field.default is None for field in fields.values())


class TestCli:
    """Tests of the module under test."""

    def test_parse_cli_args_without_arguments_gives_none(self) -> None:
        result = parse_cli_args([])

        assert result == ParseCliResult()
        assert result.data_dir is None
        assert result.mcp is None
        assert result.port is None

    def test_parse_cli_args_reads_every_argument(self) -> None:
        result = parse_cli_args(
            [
                "/docs",
                "--env-file",
                "/etc/sententia.env",
                "--index-path",
                "/data/index.bin",
                "--llm-protocol",
                "anthropic",
                "--llm-url",
                "https://api.anthropic.com",
                "--llm-model",
                "claude-3",
                "--llm-token",
                "sk-test",
                "--mcp",
                "--host",
                "127.0.0.1",
                "--port",
                "9000",
            ]
        )

        assert result == ParseCliResult(
            data_dir="/docs",
            env_file="/etc/sententia.env",
            index_path="/data/index.bin",
            llm_protocol="anthropic",
            llm_url="https://api.anthropic.com",
            llm_model="claude-3",
            llm_token="sk-test",
            mcp=True,
            host="127.0.0.1",
            port=9000,
        )

    def test_parse_cli_args_reads_sys_argv_by_default(self) -> None:
        with mock.patch("sys.argv", ["sententia", "--mcp"]):
            result = parse_cli_args()

        assert result.mcp is True

    @pytest.mark.parametrize(
        "argv",
        [
            ["--nope"],
            ["--llm-protocol", "invalid"],
            ["--port", "abc"],
            ["--port"],
        ],
    )
    def test_parse_cli_args_mistake_ends_with_code_two(self, capsys, argv) -> None:
        with pytest.raises(SystemExit) as info:
            parse_cli_args(argv)

        assert info.value.code == 2
        assert capsys.readouterr().err.startswith("usage: sententia")

    def test_parse_cli_args_flag_given_twice(self) -> None:
        assert parse_cli_args(["--mcp", "--mcp"]).mcp is True

    def test_parse_cli_args_directory_named_like_an_option(self) -> None:
        result = parse_cli_args(["--", "--weird-dir"])

        assert result.data_dir == "--weird-dir"

    def test_parse_cli_args_port_out_of_range_is_accepted_by_parser(self) -> None:
        assert parse_cli_args(["--port", "70000"]).port == 70000
