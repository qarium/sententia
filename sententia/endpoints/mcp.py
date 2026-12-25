from __future__ import annotations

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

    @property
    def title(self) -> str:
        """Title of the tool shown to MCP clients. Equals the name by default."""
        return self.name

    @property
    def annotations(self) -> ToolHints:
        """Hints that tell a client what the tool does to its environment."""
        return ToolHints(read_only=True, idempotent=True, open_world=False)

    def execute(self, *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError

    def expected_failure(self, error: Exception) -> str | None:  # noqa: ARG002
        """Tell an expected failure of the tool from an unexpected one.

        Args:
            error: The failure raised when the tool is executed.

        Returns:
            What the model receives when the failure is expected; None when
            the failure is not expected.
        """
        return None


class ToolHints(BaseModel):
    """Hints about a tool for an MCP client.

    Attributes:
        read_only: The tool does not modify its environment.
        idempotent: A repeated call with the same arguments has no additional effect.
        open_world: The tool may interact with entities outside the knowledge base.
    """

    model_config = ConfigDict(kw_only=True)

    read_only: bool = True
    idempotent: bool = True
    open_world: bool = False
