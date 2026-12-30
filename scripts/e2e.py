"""End-to-end check of a deployed MCP server, signing in the way a real client does.

    uv run python scripts/e2e.py https://<stage-host>/mcp [--tokens FILE]

It prints a sign-in link. Open it, sign in, pick the access and approve. Tokens are kept in --tokens (readable
only by you), so the next run needs no sign-in. It creates nothing: every write in it is one that must be refused.
"""

import argparse
import asyncio
import json
import os
import urllib.parse
import uuid
from pathlib import Path

from mcp import Client
from mcp.client.auth import OAuthClientProvider
from mcp.shared.auth import AuthorizationCodeResult, OAuthClientInformationFull, OAuthClientMetadata, OAuthToken

PORT = 8976
REDIRECT = f"http://127.0.0.1:{PORT}/callback"


class FileStore:
    def __init__(self, path: Path | None):
        self.path = path
        self.data = json.loads(path.read_text()) if path and path.exists() else {}

    def _save(self, key, value):
        self.data[key] = value.model_dump(mode="json", exclude_none=True)
        if self.path:
            with os.fdopen(os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
                json.dump(self.data, f)

    async def get_tokens(self):
        return OAuthToken.model_validate(self.data["tokens"]) if "tokens" in self.data else None

    async def set_tokens(self, tokens):
        self._save("tokens", tokens)

    async def get_client_info(self):
        return OAuthClientInformationFull.model_validate(self.data["client"]) if "client" in self.data else None

    async def set_client_info(self, client_info):
        self._save("client", client_info)


async def show_link(url: str) -> None:
    print(f"SIGN IN: {url}", flush=True)


async def wait_for_callback() -> AuthorizationCodeResult:
    done = asyncio.get_running_loop().create_future()

    async def handle(reader, writer):
        path = (await reader.readline()).split()[1].decode()
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(path).query))
        writer.write(b"HTTP/1.1 200 OK\r\ncontent-type: text/plain\r\nconnection: close\r\n\r\nConnected. You can close this tab.")
        await writer.drain()
        writer.close()
        if not done.done() and ("code" in query or "error" in query):
            done.set_result(query)

    async with await asyncio.start_server(handle, "127.0.0.1", PORT):
        query = await asyncio.wait_for(done, 900)
    if "error" in query:
        raise SystemExit(f"Sign-in refused: {query}")
    return AuthorizationCodeResult(code=query["code"], state=query.get("state"), iss=query.get("iss"))


async def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("url")
    args.add_argument("--tokens", type=Path)
    opts = args.parse_args()
    auth = OAuthClientProvider(
        server_url=opts.url,
        client_metadata=OAuthClientMetadata(
            client_name="name.ai MCP end-to-end check", redirect_uris=[REDIRECT], token_endpoint_auth_method="none"
        ),
        storage=FileStore(opts.tokens),
        redirect_handler=show_link,
        callback_handler=wait_for_callback,
    )
    failed = []

    async with Client(opts.url, auth=auth, read_timeout_seconds=60) as client:
        tools = (await client.list_tools()).tools
        print(f"CONNECTED: {len(tools)} tools")

        async def call(name, expect_error=False, **arguments):
            result = await client.call_tool(name, arguments)
            body = result.structured_content or (result.content[0].text if result.content else None)
            ok = bool(result.is_error) == expect_error
            if not ok:
                failed.append(name)
            shown = body if result.is_error else json.dumps(body)
            print(f"{'ok  ' if ok else 'FAIL'} {name}: {shown[:220]}")
            return None if result.is_error else body

        await call("get_account")
        await call("search_domain", domain="quietharbor.ai", include_alternates=False)
        await call("search_premium_domains", keyword="pay", limit=2)
        await call("tld_requirements", tld="ai")
        await call("domain_quote", domain="nameai-mcp-e2e-check.com")
        await call("dns_records", expect_error=True, domain="not-mine-example.com")
        page = await call("search_catalogue", limit=2, sort="price-asc")
        await call("get_cart")
        offer = (page or {}).get("offers", [None])[0] if (page or {}).get("offers") else None
        if offer:
            domain, price = offer["domain"], offer["price_cents"]
            await call("get_catalogue_domain", domain=domain)
            # One cent too low: the price check must refuse it, so nothing can be bought.
            await call("add_to_cart", expect_error=True, domain=domain, expected_price_cents=max(1, price - 1))
            await call("buy_domain", expect_error=True, domain=domain, expected_price_cents=max(1, price - 1), idempotency_key=str(uuid.uuid4()))
        await call("get_order", expect_error=True, order_id=str(uuid.uuid4()))
        await call("list_backorders")
        await call("list_brokerage_requests")
        await call("get_brokerage_request", expect_error=True, request_id=str(uuid.uuid4()))
        await call("list_my_listings", limit=3)
        await call("get_my_listing", expect_error=True, domain="not-mine-example.com")
        await call("update_my_listing", expect_error=True, domain="not-mine-example.com", bin_price=100)
        await call("list_my_sales", limit=3)

    print("FAILED: " + ", ".join(failed) if failed else "ALL OK")
    raise SystemExit(bool(failed))


if __name__ == "__main__":
    asyncio.run(main())
