"""Entry point of the standalone service: one configuration, one assembly, one server."""

from __future__ import annotations

import logging
import sys
from importlib.metadata import PackageNotFoundError, version

logger = logging.getLogger(__name__)

UNKNOWN_VERSION = "0.0.0"


def main(argv: list[str] | None = None) -> None:
    """Entry point of the standalone service: it assembles the service and runs it until it stops.

    A failure at the start reaches the operator as one message, never a traceback: the parser
    keeps its own codes, any other failure ends the program with the code 1.

    Args:
        argv: Command-line arguments. None means sys.argv.
    """
    try:
        _serve(argv)
    except SystemExit as error:
        if error.code in (0, 2):
            raise

        print("sententia: the server failed to start", file=sys.stderr)
        raise SystemExit(1) from error
    except Exception as error:
        _fail(error)


def _fail(error: Exception) -> None:
    """Report a failure at the start to the operator as one message and end with the code 1.

    An error that carries a message for the operator — an invalid configuration, an index
    that cannot be created — reports that message. Any other failure is logged with its
    traceback and reported as one line without the traceback.

    Args:
        error: The failure raised while the service started or ran.
    """
    if hasattr(error, "message"):
        print(error.message, file=sys.stderr)
    else:
        logger.exception("service failed to start")
        print(f"sententia: {type(error).__name__}: {error}", file=sys.stderr)

    raise SystemExit(1) from error


def _serve(argv: list[str] | None) -> None:
    """Assemble the standalone service from one configuration and run the server until it stops.

    The order of the start matters: the command line and the configuration first, then the cells
    of the domain — the import of the index cell installs the log handlers of its third-party
    libraries — and only then the logging configuration of the service replaces them.

    Args:
        argv: Command-line arguments. None means sys.argv.
    """
    from .cli import parse_cli_args  # noqa: PLC0415
    from .config import SententiaConfig  # noqa: PLC0415

    result = parse_cli_args(argv)

    cli_overrides = {
        name: value
        for name, value in {
            "data_dir": result.data_dir,
            "index_path": result.index_path,
            "llm_protocol": result.llm_protocol,
            "llm_url": result.llm_url,
            "llm_model": result.llm_model,
            "llm_token": result.llm_token,
            "mcp": result.mcp,
            "host": result.host,
            "port": result.port,
        }.items()
        if value is not None
    }

    config = SententiaConfig(env_file=result.env_file, cli_overrides=cli_overrides)

    from .app import McpServerInfo, SententiaApp  # noqa: PLC0415
    from .index import Index, IndexSettings  # noqa: PLC0415
    from .llm import AnthropicProvider, OpenaiProvider  # noqa: PLC0415
    from .observability import apply_logging_config, build_logging_config  # noqa: PLC0415
    from .rag import RagPipeline  # noqa: PLC0415
    from .storage import Storage  # noqa: PLC0415

    apply_logging_config(build_logging_config(config.log_level, config.log_format))

    if config.unknown_variables:
        logger.warning("unknown settings variables", extra={"variables": config.unknown_variables})

    try:
        package_version = version("sententia")
    except PackageNotFoundError:
        package_version = UNKNOWN_VERSION
        logger.warning("version of the package is unknown; the server reports 0.0.0")

    logger.info(
        "service starting",
        extra={
            "mode": "mcp" if config.mcp else "rest",
            "host": config.host,
            "port": config.port,
            "index_path": config.index_path,
            "llm_protocol": config.llm_protocol,
            "llm_url": config.llm_url,
            "llm_model": config.llm_model,
            "embedder_model": config.embedder_model,
            "chunk_size": config.chunk_size,
            "chunk_overlap": config.chunk_overlap,
            "index_code_blocks": config.index_code_blocks,
            "exclude_dir_suffixes": config.exclude_dir_suffixes,
            "ask_top": config.ask_top,
            "refresh_interval": config.refresh_interval,
            "log_level": config.log_level,
            "log_format": config.log_format,
        },
    )

    storage = Storage(config.data_dir, config.exclude_dir_suffixes)

    index = Index(
        storage,
        config.index_path,
        settings=IndexSettings(
            embedder_model=config.embedder_model,
            chunk_size=config.chunk_size,
            chunk_overlap=config.chunk_overlap,
            passage_prefix=config.passage_prefix,
            query_prefix=config.query_prefix,
            index_code_blocks=config.index_code_blocks,
        ),
    )

    provider_arguments = (
        config.llm_url,
        config.llm_model,
        config.llm_token,
        config.llm_timeout,
        config.llm_attempts,
        config.llm_max_tokens,
    )

    if config.llm_protocol in ("openai", "ollama"):
        provider = OpenaiProvider(*provider_arguments)
    else:
        provider = AnthropicProvider(*provider_arguments)

    rag = RagPipeline(index, provider, config.rag_prompt, config.rag_no_answer, config.ask_top)

    app = SententiaApp(
        mcp_path=config.mcp_path,
        mcp_json_response=config.mcp_json_response,
        mcp_stateless_http=config.mcp_stateless_http,
        server_info=McpServerInfo(
            title=config.mcp_title,
            instructions=config.mcp_instructions,
            website_url=config.mcp_website_url,
            version=package_version,
            icons=config.mcp_icons,
        ),
        periodic_job=index.refresh,
        job_interval=config.refresh_interval,
        health_source=index.health,
    )

    if config.mcp:
        from .mcp import AskTool, FilesTool, SearchTool  # noqa: PLC0415

        app.add_mcp_tool(SearchTool(index))
        app.add_mcp_tool(AskTool(rag))
        app.add_mcp_tool(FilesTool(storage))
    else:
        from .api import AskResource, FilesResource, SearchResource  # noqa: PLC0415

        app.add_rest_resource(SearchResource(index))
        app.add_rest_resource(AskResource(rag))
        app.add_rest_resource(FilesResource(storage))

    try:
        app.run(host=config.host, port=config.port)
    finally:
        provider.close()


if __name__ == "__main__":
    main()
