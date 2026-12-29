"""Contract tests of the models of the container cell."""

from __future__ import annotations

from sententia.app import McpServerInfo


class TestMcpServerInfo:
    """Tests of the module under test."""

    def test_mcp_server_info_defaults(self) -> None:
        info = McpServerInfo()

        assert info.model_dump() == {"title": "", "instructions": "", "website_url": "", "version": "", "icons": None}

    def test_mcp_server_info_keeps_what_is_set(self) -> None:
        info = McpServerInfo(title="Sententia", version="1.2.3", icons=["https://example.com/i.png"])

        assert (info.title, info.version, info.icons) == ("Sententia", "1.2.3", ["https://example.com/i.png"])
        assert info.website_url == ""
