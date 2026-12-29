"""The fixtures of the container cell: the domain objects of a mode and an app per mode."""

from __future__ import annotations

import asyncio

import pytest
from sententia.api import AskResource, FilesResource, SearchResource
from sententia.app import McpServerInfo, SententiaApp
from sententia.index import Index
from sententia.mcp import AskTool, FilesTool, SearchTool
from sententia.rag import RagPipeline
from sententia.storage import Storage

SERVER_INFO = McpServerInfo(
    title="Sententia",
    instructions="Use search first, then ask.",
    website_url="https://qarium.github.io/sententia/",
    version="1.2.3",
    icons=["https://example.com/icon.png"],
)


@pytest.fixture
def parts(knowledge_base, tmp_path, recording_provider):
    """The three domain objects the endpoints of a mode are built from."""
    storage = Storage(str(tmp_path))
    index = Index(storage)
    pipeline = RagPipeline(index, recording_provider())
    return storage, index, pipeline


@pytest.fixture
def rest_app(parts) -> SententiaApp:
    storage, index, pipeline = parts
    app = SententiaApp(health_source=index.health)
    app.add_rest_resource(SearchResource(index))
    app.add_rest_resource(AskResource(pipeline))
    app.add_rest_resource(FilesResource(storage))
    return app


@pytest.fixture
def mcp_app(parts) -> SententiaApp:
    storage, index, pipeline = parts
    app = SententiaApp(server_info=SERVER_INFO, health_source=index.health)
    app.add_mcp_tool(SearchTool(index))
    app.add_mcp_tool(AskTool(pipeline))
    app.add_mcp_tool(FilesTool(storage))
    return app


def run(coroutine):
    """Runs a coroutine of the in-process MCP client on a fresh event loop."""
    return asyncio.run(coroutine)
