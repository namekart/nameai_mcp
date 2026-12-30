---
name: nameai-domains
description: Find, buy and sell domain names on Name.ai through its MCP server (sign-in required), or search availability, WHOIS and TLD prices through its public REST API.
---

# Name.ai domains skill

Name.ai is an AI-first domain platform. This skill covers finding, buying and
selling domains, WHOIS records, and registration prices and rules for a TLD.

## Preferred: connect to the MCP server

Remote Streamable HTTP MCP server. No install and no API key: the user signs in
with their name.ai account and picks what the connection may do.

```json
{
  "mcpServers": {
    "name-ai": {
      "type": "http",
      "url": "https://mcp.name.ai/mcp"
    }
  }
}
```

Tools cover lookups, price quotes, the closeout catalogue, cart and orders,
backorders, brokerage requests, listings, sales and reading DNS records.
Buying spends the user's wallet: state the names and the price and get a clear
yes first.

## Alternative: plain REST

The lookups as REST endpoints, documented in the OpenAPI 3.1 spec at
https://name.ai/openapi.json:

- `POST https://name.ai/api/domain/search` — body `{"q": "example.ai"}`,
  streams NDJSON rows (availability, state, price).
- `POST https://name.ai/api/tools/whois` — body `{"domain": "example.com"}`.
  Rate limited to 10/day per IP.
- `GET https://name.ai/api/pricing/tld?tld=ai&op=register` — USD cents.
- `GET https://name.ai/api/tlds/{tld}/metadata` — registry requirements.

## Authentication for the REST endpoints (optional)

The REST endpoints above work anonymously; the MCP server does not. Marketplace/aftermarket prices on domain
search are masked for anonymous callers; to see them, complete the OAuth 2.1
PKCE flow described at https://name.ai/auth.md and send the access token as
`Authorization: Bearer <token>`.

## Notes

- Prices are USD. `priceCents` fields are integer cents.
- A domain's `state` of `S1` means unregistered (new registration possible);
  aftermarket states carry a `listing` object when visible.
- Do not poll aggressively; cache TLD pricing/requirements, which change
  rarely.
