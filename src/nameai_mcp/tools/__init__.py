"""One module per area. To add an area: write a module with register(mcp) and list it here."""

from mcp.server.mcpserver import MCPServer

from nameai_mcp.tools import account, buying, catalogue, dns, listings, lookup, requests

_AREAS = (lookup, account, catalogue, buying, requests, listings, dns)


def register_all(mcp: MCPServer) -> None:
    for area in _AREAS:
        area.register(mcp)
