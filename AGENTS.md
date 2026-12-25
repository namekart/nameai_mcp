# AGENTS.md — nameai_mcp

Remote MCP server for name.ai: find, buy and sell domain names for the signed-in user. Python, FastAPI, the
official `mcp` SDK, Streamable HTTP. Production: `https://mcp.name.ai/mcp`. Tools, layout, configuration and
how to add a tool: [README.md](README.md).

Connect: paste `mcp.json` from this repo into your client config, or
`claude mcp add --transport http name-ai https://mcp.name.ai/mcp`, then sign in with a name.ai account.

## Rules for this repo

- Every tool needs sign-in. Keep `auth=` and `token_verifier=` on `MCPServer`.
- Only the name.ai user API and public lookups. No Partner API.
- Every tool has a title, a docstring the model can act on, annotations, an input and an output type.
  Use `DESTRUCTIVE` for anything that spends money or takes something away.
- Never retry a write in `api/client.py`. Never add another way to pay than the wallet.
- Values that go into an API path use the types in `schemas/inputs.py`; their patterns block path tricks.
- Never log or return a token. This repository is public.
- `search_premium_domains` shares one name.ai limit of 600 a minute; keep `limits.GLOBAL_PER_MIN` under it.
- Run `uv run pytest` before a push. A new tool without a case in `tests/test_tools.py` fails the suite.
- The Dockerfile copies README.md because pyproject.toml declares it: keep it out of .dockerignore. The image
  runs as a non-root user, so the server must not write to disk.
