# nameai-mcp

Remote MCP server for [name.ai](https://name.ai). It lets Claude and other MCP clients find, buy and sell
domain names for the signed-in user. It covers the same things as the
[name.ai API](https://name.ai/developers/api-keys), under the same rules. It does not cover the Partner API.

Every tool needs sign-in. The user signs in on name.ai and picks, per area, whether the connection may
read, write or do nothing.

## Tools

| Area | Tools |
|---|---|
| Lookups | `search_domain`, `search_premium_domains`, `whois_lookup`, `tld_registration_price`, `tld_requirements`, `domain_quote` |
| Account | `get_account` |
| DNS | `dns_records` (read only) |
| Closeout catalogue | `search_catalogue`, `get_catalogue_domain` |
| Cart and orders | `get_cart`, `add_to_cart`, `remove_from_cart`, `buy_domain`, `buy_cart`, `get_order` |
| Requests | `list_backorders`, `create_backorder`, `cancel_backorder`, `list_brokerage_requests`, `get_brokerage_request`, `create_brokerage_request` |
| Selling | `list_my_listings`, `get_my_listing`, `update_my_listing`, `delist_my_listing`, `relist_my_listing`, `list_my_sales` |

Purchases are paid from the name.ai wallet only. Funds and cards are added on name.ai, never through MCP.

## Code layout

```
src/nameai_mcp/
  app.py         web app: /mcp, /health, discovery documents
  server.py      puts the MCP server together
  config.py      environment settings
  auth/          token check (verifier), sign-in settings, scopes
  tools/         what the model sees: one module per area
  api/           calls to name.ai: pooled client, errors, one function per endpoint, lookup allowance
  schemas/       tool input and output types (Pydantic)
  cleaning.py    tidies lists from the API (pandas)
  limits.py      limit and cache for search_premium_domains
  views/         HTML cards for hosts that support MCP Apps
```

To add a tool: add the call in `api/account.py`, the result type in `schemas/outputs.py`, the function in the
matching `tools/` module and a line in its `register()`, then a case in `tests/test_tools.py`.

## How a call works

1. No token: `401` with `resource_metadata`, which leads the client to name.ai's OAuth server
   (dynamic registration, PKCE, `resource` parameter).
2. The token is checked with name.ai (RFC 7662, kept for 60 s) and must have been issued for this server.
3. The tool calls the name.ai API with the user's own token plus this server's key. name.ai decides what
   the user may do.

Reads are retried once, except `domain_quote`. Writes are never retried here. Buying needs an `idempotency_key`, so the client can
safely repeat a purchase after a timeout.

## Configuration

| Variable | Meaning |
|---|---|
| `NAMEAI_API_BASE_URL` | name.ai to call and to sign in with. Default `https://name.ai` |
| `MCP_PUBLIC_URL` | Public address of this server, without `/mcp`. Default `https://mcp.name.ai` |
| `MCP_ALLOWED_HOSTS` | Extra hostnames this server answers to, comma-separated. The one in `MCP_PUBLIC_URL` always works |
| `OAUTH_INTROSPECTION_SECRET` | Required. Same value as on name.ai |
| `HOST`, `PORT` | Bind address. Default `0.0.0.0:8000` |

name.ai's `NEXT_PUBLIC_MCP_URL` must be `<MCP_PUBLIC_URL>/mcp`, and its `OAUTH_ACCOUNT_SCOPES_SINCE`
must be set, or it gives this server's tokens no account access.

## Development

```sh
uv sync
OAUTH_INTROSPECTION_SECRET=dev uv run uvicorn nameai_mcp.app:app --reload
uv run pytest
uv run python scripts/e2e.py https://<stage-host>/mcp   # signs in like a real client
```

## Deploying

Docker image, stateless, so it can run as more than one container (`limits.py` counts per container).
`main` is production, `https://mcp.name.ai/mcp`. `stage` is staging. Deploy name.ai first when both change.

name.ai also describes this server in its `/.well-known/mcp.json`, server card, `llms.txt` and developer
pages. Change them together with the tools.
