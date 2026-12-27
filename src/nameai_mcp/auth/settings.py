"""Sign-in is required for the whole /mcp endpoint."""

from mcp.server.auth.settings import AuthSettings

from nameai_mcp import config
from nameai_mcp.auth import scopes


def auth_settings() -> AuthSettings:
    # Plain strings: AnyHttpUrl(...) would add a trailing "/", and clients compare the issuer exactly (RFC 8414).
    return AuthSettings.model_validate(
        {
            "issuer_url": config.API_BASE_URL,
            "resource_server_url": config.MCP_ENDPOINT,
            "required_scopes": scopes.REQUIRED,
            "scopes_supported": scopes.SUPPORTED,
            "validate_token_resource": True,
        }
    )
