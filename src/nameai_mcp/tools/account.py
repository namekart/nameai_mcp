"""Who is connected."""

from mcp.server.mcpserver import MCPServer

from nameai_mcp.api import account as api
from nameai_mcp.schemas.outputs import Account
from nameai_mcp.tools.annotations import READ


async def get_account() -> Account:
    """Show which name.ai account is connected and what the user allowed this connection to do.

    `permissions` lists the allowed scopes, for example "cart:write". Use it when another tool says it is not allowed.
    """
    data = await api.me()
    user, token = data.get("user") or {}, data.get("token") or {}
    return Account(
        id=user.get("id"),
        email=user.get("email"),
        name=user.get("name"),
        permissions=token.get("effective_scopes") or token.get("scopes") or [],
    )


def register(mcp: MCPServer) -> None:
    mcp.tool(title="Connected account", annotations=READ)(get_account)
