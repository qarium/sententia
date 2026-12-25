from typing import Any

from pydantic import BaseModel, ConfigDict


class MCPTool:
    """Base class for MCP tools. Defines tool contract for MCP clients."""

    @property
    def name(self) -> str:
        raise NotImplementedError

    @property
    def description(self) -> str:
        raise NotImplementedError

    def execute(self, *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError


class ToolHints(BaseModel):
    """Hints about a tool for an MCP client.

    Attributes:
        read_only: The tool does not modify its environment.
        idempotent: A repeated call with the same arguments has no additional effect.
        open_world: The tool may interact with entities outside the knowledge base.
    """

    model_config = ConfigDict(kw_only=True)

    read_only: bool = False
    idempotent: bool = False
    open_world: bool = False
