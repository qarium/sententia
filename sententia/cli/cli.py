from __future__ import annotations

import argparse
import sys

from pydantic import BaseModel, ConfigDict


class ParseCliResult(BaseModel):
    """Values given on the command line.

    A value that is None was not given and overrides nothing.

    Attributes:
        data_dir: Path to the directory with the Markdown files.
        env_file: Path to the env configuration file. None means the default env file is read.
        index_path: Path to the file of the persisted index. None means the setting decides
            between a persisted and an in-memory index.
        llm_protocol: Protocol of the LLM provider (openai, anthropic, ollama).
        llm_url: Base URL of the LLM API endpoint.
        llm_model: LLM model identifier.
        llm_token: API key. None means the key comes from the environment or the env file.
        mcp: MCP server mode flag. None means the setting decides the mode.
        host: Server bind address. None means the setting decides.
        port: Server port. None means the setting decides.
    """

    model_config = ConfigDict(kw_only=True)

    data_dir: str | None = None
    env_file: str | None = None
    index_path: str | None = None
    llm_protocol: str | None = None
    llm_url: str | None = None
    llm_model: str | None = None
    llm_token: str | None = None
    mcp: bool | None = None
    host: str | None = None
    port: int | None = None


def parse_cli_args(argv: list[str] | None = None) -> ParseCliResult:
    """Read the command line into overrides of the settings.

    Every argument is an optional override of a setting — nothing on the command line is
    mandatory. A mistake on the command line is reported by the parser and ends the program
    with the code 2.

    Args:
        argv: Argument list. None means use sys.argv.

    Returns:
        ParseCliResult: the values that were given; every other value is None.
    """
    if argv is None:
        argv = sys.argv[1:]

    parser = argparse.ArgumentParser(prog="sententia")

    parser.add_argument("data_dir", nargs="?", default=None, help="Path to Markdown files directory")
    parser.add_argument("--env-file", default=None, help="Path to env configuration file")
    parser.add_argument("--index-path", default=None, help="Path to the index file — one ZIP archive")
    parser.add_argument(
        "--llm-protocol",
        choices=["openai", "anthropic", "ollama"],
        default=None,
        help="LLM provider type",
    )
    parser.add_argument("--llm-url", default=None, help="LLM API endpoint URL")
    parser.add_argument("--llm-model", default=None, help="LLM model identifier")
    parser.add_argument("--llm-token", default=None, help="API key")
    parser.add_argument("--mcp", action="store_true", default=None, help="Run as MCP Server")
    parser.add_argument("--host", default=None, help="Server bind address")
    parser.add_argument("--port", type=int, default=None, help="Server port")

    args = parser.parse_args(argv)

    return ParseCliResult(**vars(args))
