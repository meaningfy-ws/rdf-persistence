# Spike: MCP SDK 2.3.0 (task 1.1)

Spike code: `temp/mcp_spike/spike.py` (not committed). A FastAPI app, a low-level `Server` with one
tool `whoami`, `app.mount("/mcp", Wrapper(server.streamable_http_app(stateless_http=True,
json_response=True, streamable_http_path="/", max_request_body_size=1048576)))`,
`server.session_manager.run()` in the app lifespan (entered with `app.router.lifespan_context`),
driven by `httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test")`.
`Wrapper` sets `scope["state"]["rp_mcp_caller"]` before calling the SDK app.

Requests as sent: headers `Accept: application/json, text/event-stream`, `Content-Type:
application/json`; no session id and no `MCP-Protocol-Version` header needed (a call with
`MCP-Protocol-Version: 2025-06-18` also answers 200). No `initialize` is needed in stateless mode.

- `tools/list`: `{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}`
- `tools/call`: `{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"whoami","arguments":{}}}`

| TC | Answer | Evidence | Recommended setting |
|---|---|---|---|
| 1.1-1 | yes | `uv run --frozen pytest tests/unit/api/test_mcp_sdk_names.py`: 15 passed; `INVALID_PARAMS` is `mcp.types.INVALID_PARAMS` (-32602); `ServerRequestContext` is `mcp.server.ServerRequestContext` | none |
| 1.1-2 | yes | `ctx.request.state.rp_mcp_caller` read in the handler returned `sentinel-caller`: `200 {"result":{"content":[{"text":"sentinel-caller","type":"text"}],"isError":false}}`. `ServerRequestContext.request` is the Starlette request (`None` when no HTTP request) | read it through `ctx.request.state` |
| 1.1-3 | 413 | 2 MiB body, limit 1 MiB: `413 Request body too large` (plain text, not JSON-RPC) | `max_request_body_size` from settings |
| 1.1-4 | yes | `from mcp.client.streamable_http import streamable_http_client`; `streamable_http_client("http://test/mcp", http_client=httpx.AsyncClient(transport=ASGITransport(app), base_url="http://test"))` yields streams; `ClientSession(read, write)`, `initialize()`, `list_tools()` -> `['whoami']`, `call_tool("whoami", {})` -> `sentinel-caller`. Needs `/mcp` to answer without redirect (see 1.1-5) | feature tests may use the SDK client or plain httpx POSTs |
| 1.1-5 | no, not as mounted | `app.mount("/mcp", sdk_app)` with `streamable_http_path="/"`: `POST /mcp` answers `307 Location: http://test/mcp/`; `POST /mcp/` answers 200. With an extra ASGI route `Route("/mcp", endpoint=<ASGI object>)` appended before the mount, whose object calls the wrapper with `scope` copy `path="/"`, `raw_path=b"/"`: `POST /mcp` answers 200, no redirect (the endpoint must be a callable object, not a function, or Starlette treats it as a GET-only request handler: 405) | `install_mcp` registers both: the bare-path route and the mount (D-7 amended) |
| 1.1-6 | yes | two apps built one after the other, each lifespan entered once: both `200` on `tools/call` | a fresh `Server` per `install_mcp` call (`session_manager.run()` runs once per `Server`) |
| 1.1-7 | needs a setting | `host` defaults to `127.0.0.1`, which auto-enables DNS-rebinding protection (allowed hosts `127.0.0.1:*`, `localhost:*`, `[::1]:*`): `Host: test` answers `421 Invalid Host header`. With `transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False)`: 200. By the source, a non-local `host=` with no `transport_security` also turns it off (not run) | pass `transport_security` explicitly: allowed hosts and origins from settings; tests use `enable_dns_rebinding_protection=False` or allow `test` |

Also recorded:

- Unknown tool: the handler decides. A `ValueError("unknown tool nope")` raised in the handler became
  `200 {"jsonrpc":"2.0","id":3,"error":{"code":0,"message":"unknown tool nope"}}` and the SDK logged
  a traceback. For `INVALID_PARAMS` (-32602) raise `mcp.MCPError`; not run in the spike.
- The mounted sub-app's own lifespan does not run under `app.mount`; the app lifespan must enter
  `server.session_manager.run()` (as done).
- `Server.streamable_http_app` also takes `auth`, `token_verifier`, `session_idle_timeout`,
  `max_sessions`, `transport_security`, `host`; `Server.__init__` takes `get_tool_input_schema`.
