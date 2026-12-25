from __future__ import annotations

import inspect
import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from ..endpoints import MCPTool, RESTResource
from ..observability import apply_logging_config
from .models import McpServerInfo
from .periodic import PeriodicJob

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

    from sententia.endpoints import ToolHints

logger = logging.getLogger(__name__)


class SententiaApp:
    """HTTP container of the service — endpoints, a health report and a periodic job, served in REST or MCP mode.

    The cell knows no domain: what the endpoints do, what the job is and what the report
    contains is decided by the code that assembles the service. The two modes exclude each
    other — tools start the MCP server, resources start the REST server. Health is part of
    the container in both modes: one route, the same report.

    Args:
        mcp_path: Path of the MCP endpoint.
        mcp_json_response: Whether the MCP endpoint answers with JSON instead of a stream of events.
        mcp_stateless_http: Whether every request to the MCP endpoint stands alone, without a session.
        server_info: What an MCP client learns about the server beside its name. None — only the name.
        periodic_job: A routine the container runs in the background while the server runs. None — no job.
        job_interval: Seconds between two runs of the job. 0 — the job is not started.
        health_source: A routine that gives the report of GET /health. None — the report holds the status only.
    """

    def __init__(  # noqa: PLR0913, PLR0917
        self,
        mcp_path: str = "/mcp",
        mcp_json_response: bool = True,
        mcp_stateless_http: bool = True,
        server_info: McpServerInfo | None = None,
        periodic_job: Callable[[], None] | None = None,
        job_interval: float = 0,
        health_source: Callable[[], dict[str, Any]] | None = None,
    ) -> None:
        """Create the container — no server is created and no module of the MCP SDK is imported yet."""
        self._app = FastAPI(title="Sententia API")
        self._resources: list[RESTResource] = []
        self._tools: list[MCPTool] = []
        self._mcp_path = mcp_path
        self._mcp_json_response = mcp_json_response
        self._mcp_stateless_http = mcp_stateless_http
        self._server_info = server_info
        self._periodic_job = periodic_job
        self._job_interval = job_interval
        self._health_source = health_source

    def add_rest_resource(self, resource: RESTResource) -> None:
        """Register a REST resource. It answers at the route the resource names.

        Every HTTP method that the class of the resource or a parent below `RESTResource`
        defines in its own right is registered; the defaults of the base class are not.

        Args:
            resource: An instance of the specialized `RESTResource` type.
        """
        for method_name in ("get", "post", "put", "delete"):
            for cls in type(resource).__mro__:
                if cls is RESTResource:
                    break
                if method_name in cls.__dict__:
                    handler = getattr(resource, method_name)
                    self._app.add_api_route(resource.url_rule, handler, methods=[method_name.upper()])
                    break

        self._resources.append(resource)

    def add_mcp_tool(self, tool: MCPTool) -> None:
        """Register an MCP tool under its name, with its description, title and hints.

        The failures of the tool are translated when the MCP server is built.

        Args:
            tool: An instance of the specialized `MCPTool` type, with its hints as `ToolHints`.
        """
        self._tools.append(tool)

    def _create_handler(self, tool: MCPTool):
        """Build the function the SDK registers for the tool.

        The handler calls `tool.execute` and translates its failures: an expected one —
        one the declaration of expected failures names — becomes a `ToolError` whose text
        the model reads; any other failure is raised again and stays private. The handler
        carries the name and the description of the tool and the signature of `execute`
        with the type annotations resolved — the SDK derives the schema of the tool from it.

        Args:
            tool: The registered tool the handler calls.

        Returns:
            The handler the SDK registers under the name of the tool.
        """
        from mcp.server.mcpserver.exceptions import ToolError  # noqa: PLC0415

        def handler(**kwargs: Any) -> Any:
            try:
                return tool.execute(**kwargs)
            except Exception as error:
                text = tool.expected_failure(error)
                if text is not None:
                    raise ToolError(text) from error
                raise

        signature = inspect.signature(tool.execute, eval_str=True)

        handler.__name__ = tool.name
        handler.__doc__ = tool.description
        handler.__signature__ = signature  # type: ignore[attr-defined]

        return handler

    def build_mcp_server(self) -> MCPServer:
        """Build the MCP server from what is registered — without starting it.

        The transport settings, the host and the port are not part of the server — they
        are passed when it starts. The server applies no logging configuration of its own.

        Returns:
            The server with the registered tools, the health route and the server metadata.
        """
        from mcp.server.mcpserver import MCPServer  # noqa: PLC0415
        from mcp.types import Icon, ToolAnnotations  # noqa: PLC0415

        metadata: dict[str, Any] = {}
        if self._server_info is not None:
            metadata = {
                "title": self._server_info.title or None,
                "instructions": self._server_info.instructions or None,
                "website_url": self._server_info.website_url or None,
                "icons": [Icon(src=url) for url in self._server_info.icons] if self._server_info.icons else None,
                "version": self._server_info.version or "0.0.0",
            }

        server = MCPServer("Sententia", **metadata, log_level=None)

        for tool in self._tools:
            hints: ToolHints = tool.annotations
            annotations = ToolAnnotations(
                read_only_hint=hints.read_only,
                idempotent_hint=hints.idempotent,
                open_world_hint=hints.open_world,
            )
            server.tool(title=tool.title, annotations=annotations)(self._create_handler(tool))

        server.custom_route("/health", methods=["GET"])(self.health)

        return server

    def _register_health_route(self) -> None:
        """Put the health route on the FastAPI application when it is not there yet."""
        if not any(getattr(route, "path", None) == "/health" for route in self._app.routes):
            self._app.add_api_route("/health", self.health, methods=["GET"])

    def run(self, host: str = "0.0.0.0", port: int = 8000, logging_config: dict[str, Any] | None = None) -> None:
        """Start the server and serve until it stops.

        Tools and resources exclude each other: tools start the MCP server, resources the
        REST server — with neither, the REST server serves the health route alone. The
        servers apply no logging configuration of their own, and the REST server writes no
        access line. GET /health is served in both modes on the same host and port.

        Args:
            host: Address the server binds to.
            port: Port of the server.
            logging_config: A logging configuration of a host. None — the logging of the process stays as it is.

        Raises:
            RuntimeError: Tools and resources are registered together.
        """
        if self._tools and self._resources:
            raise RuntimeError("Cannot run with both tools and resources registered. Modes are mutually exclusive.")

        if logging_config is not None:
            apply_logging_config(logging_config)

        self._register_health_route()

        job: PeriodicJob | None = None
        if self._periodic_job is not None and self._job_interval > 0:
            job = PeriodicJob(self._periodic_job, self._job_interval)
            job.start()

        mode = "mcp" if self._tools else "rest"
        logger.info("server started", extra={"mode": mode, "host": host, "port": port})
        try:
            if self._tools:
                self.build_mcp_server().run(
                    transport="streamable-http",
                    host=host,
                    port=port,
                    streamable_http_path=self._mcp_path,
                    json_response=self._mcp_json_response,
                    stateless_http=self._mcp_stateless_http,
                )
            else:
                uvicorn.run(self._app, host=host, port=port, log_config=None, access_log=False)
        finally:
            logger.info("server stopped", extra={"mode": mode})
            if job is not None:
                job.stop()

    async def health(self, request: Request) -> JSONResponse:  # noqa: ARG002
        """Answer GET /health with the report of the health source.

        The handler runs on the event loop — it never waits for a rebuild or for another
        request. It answers with the status 200 whatever the report says.

        Args:
            request: The HTTP request.

        Returns:
            The report as JSON with the status 200; after a failure of the source the
            report holds the status error alone.
        """
        try:
            report = self._health_source() if self._health_source is not None else {"status": "ok"}
        except Exception:
            logger.exception("health source failed")
            report = {"status": "error"}

        return JSONResponse(report)
