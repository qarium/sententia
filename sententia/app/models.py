from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class McpServerInfo(BaseModel):
    """What an MCP client learns about the server on connection, beside its name.

    An empty value is not passed to the client: the server tells only what is set.
    """

    model_config = ConfigDict(kw_only=True)

    title: str = ""
    instructions: str = ""
    website_url: str = ""
    version: str = ""
    icons: list[str] | None = None
