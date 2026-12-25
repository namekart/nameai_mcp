"""Sign-in is required for the whole /mcp endpoint."""

from mcp.server.auth.settings import AuthSettings
from pydantic import AnyHttpUrl

from nameai_mcp import config
from nameai_mcp.auth import scopes


def auth_settings() -> AuthSettings:
    return AuthSettings(
        issuer_url=AnyHttpUrl(config.API_BASE_URL),
        resource_server_url=AnyHttpUrl(config.MCP_ENDPOINT),
        required_scopes=scopes.REQUIRED,
        scopes_supported=scopes.SUPPORTED,
        validate_token_resource=True,
    )
