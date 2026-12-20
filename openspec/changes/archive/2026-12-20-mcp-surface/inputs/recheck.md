<!-- SECONDARY INPUT: preserved, never groomed. -->

# Re-check of B8's findings on develop at `e9d227672` (2026-12-04)

The review was pinned at `1431881bb`. Paths are under `rdf_persistence/` unless they start with
`tests/`, `docs/` or `openspec/`. Every row read by the planner.

| Finding | Result | Evidence today |
|---|---|---|
| F-P5-002 (MCP part) | still open | No MCP code or dependency: no `mcp` import in `rdf_persistence/`, no `mcp` in `pyproject.toml` or `uv.lock`; the only hits are survey pages under `docs/modules/ROOT/pages/background/soa/` and `.github/workflows/ci.yaml:27` (a path filter for `.mcp.json`). `build_router` (`api/entrypoints/router.py:1135-1173`) mounts REST only. |
| F-P4-001 | still open | No acting-for concept today; B5 adds it (`enforcement-in-the-core` DEC-7: the token's `act` claim, a ceiling per agent). `VerifiedCaller` has no `agent` (`model/technical/access/rp_access_services.yaml`). |
| F-P4-002 | still open | `JwksTokenVerifier` (`access/adapters/jwks.py:62-197`) checks one `audience` (`:68-114`, `:164-177`) and serves no protected-resource metadata; no route under `/.well-known/`. No unit of work spans requests: one request, one session (`router.py`). |
| F-P4-003 | still open | No read-only switch, tool group or delete switch exists for any surface; REST's only switch is `declined_moves` (`api/entrypoints/service.py:77`). |

## What B8 builds on (state on `develop`, and what B5 and B6 change)

| Need | Today | After B5 / B6 (their plans) |
|---|---|---|
| A checked session for a verified caller | none: `ServiceKit.session` (`kit.py:971`) is unchecked | B5 D-6: `kit.caller_session`, `kit.checked_session`, `kit.guard`, `kit.caller_of`; B6 D-2 moves them to `kit_access.py` (`KitAccess`), the kit keeps them as delegates |
| One decision point | `AccessRules.require` through `Gate.check` (`auth.py:43-57`) | B5 D-1: `AccessPolicy.decide`, `allowed_actions`, `roles`; the gate keeps its early check on it |
| The agent | none | B5 D-3: `VerifiedCaller.agent`, `Authorised.agent`, the verifier reads `act`; B5 D-1 step 2: the ceiling |
| Writes with a guard | `Aggregates.create`, `replace`, `remove` take `may_read` (`api/services/aggregates.py:196`, `:230`, `:281`) | B5 D-6: they take `guard` |
| A read through a checked session | `Aggregates.read` (`aggregates.py:183-194`) opens `tenant_session` with neither `may_read` nor `guard`; REST relies on the gate's early check | B5 does not list it (D-6 table); B8 reads through `kit.checked_session` itself (design D-5) |
| Listing | `DocumentApi.listing` (`router.py:335-357`): `kit.listings.plan`, then `kit.session(...).page(plan)` | B5 D-6: `kit.checked_session`; B6 D-3 moves `DocumentApi` to its own module. Both take a `Request`; B8 calls the services under them, never `DocumentApi` |
| Lookup | `ServiceKit.lookup(tenant, caller, text, types, limit)` (`kit.py:756-781`): HTTP-free | B6 D-2: `KitLookup.lookup`, kit delegate unchanged |
| Tenant listing | `Tenancy.visible_tenants(caller, rules, limit=, offset=)` (`tenancy/services/tenancy.py:878`) | unchanged by B5 (D-1: `kit.rules` still answers `AccessRules`) |
| Transitions | `Collaboration.transition` through `kit.collaboration(authorised)` (`router.py:572-597`) | B5 D-6: guarded, `caller_of` keeps the agent; B6 D-2: `KitCollaboration` |
| Error bodies | `kind_of(error)`, `problem_for(base, kind, detail)`, `in_use_problem`, `structured_problem` (`api/entrypoints/problems.py:169-250`); `WWW_AUTHENTICATE`, `BEARER` (`:37-38`) | unchanged by B6 (no-go: no status or text change) |
| Model schemas | the generated component schemas per class, `component_schemas` (`api/services/components.py:79`) | unchanged |
| The commit's activity | `provenance.completed(..., principal=...)` sets `was_associated_with=[principal.id]` (`provenance/services/provenance.py:137-180`); `activity_triples` writes it (`:210-233`); called from `Session._completed` (`persistence/services/session.py:1901-1906`) | B4 moves `_completed` into its commit modules; B5 leaves the activity as is (B5 rabbit-hole, todo for B8) |
| Listing on workflow slots | the workflow mixin `rp:UnderWorkflow` holds `workflow_status` and `assigned_to` (`model/rp_workflow.yaml:74-78`); `list_request` filters on any slot name not reserved (`persistence/services/list_parameters.py:1-7`) | unchanged; S7's query is `assigned_to=<me>&workflow_status=<state>` (task 0.2 confirms on the toy) |

## Outside facts (fetch helper, 2026-12-04; each with its source)

- `mcp` 2.3.0 is the current release of the official Python SDK (PyPI, uploaded 2026-10-02); it
  implements MCP 2026-07-28 and serves earlier revisions too (`py.sdk.modelcontextprotocol.io/whats-new/`).
  Its runtime requirements include `starlette`, `pydantic>=2.12`, `pyjwt[crypto]>=2.10.1`,
  `anyio>=4.9`, `opentelemetry-api>=1.28`, `httpx2`, `mcp-types`, `jsonschema`, `python-multipart`,
  `sse-starlette`, `uvicorn` (PyPI metadata). The toolkit's pins (`pydantic==2.14.2`,
  `pyjwt==2.15.1`, `anyio==4.16.0`, `opentelemetry-api<1.46`) fall inside those ranges; the
  `starlette` range against `fastapi==0.162.0` is unverified until `uv lock` (task 1.1).
- `fastapi-mcp` 0.4.0 is its latest release (2025-07-28), requires `mcp>=1.12`, `requests`, `rich`,
  `typer`, `pydantic-settings`, `uvicorn`, and turns FastAPI operations into tools (PyPI metadata).
- MCP 2026-07-28 has no protocol-level session (spec, server/tools). A protected server is an
  OAuth 2.1 resource server: it MUST serve RFC 9728 metadata, validate tokens and their audience
  (RFC 8707), answer 401 to a missing or invalid token, and accept no token issued for another
  resource (spec, basic/authorization).
- SDK: low-level `mcp.server.Server("name", on_list_tools=..., on_call_tool=...)`; `Tool(name,
  description, input_schema, output_schema)` with schemas as plain dicts; `CallToolResult(content,
  structured_content, is_error)`; the low-level server does not validate arguments against
  `input_schema`; an exception other than `MCPError` becomes a sanitised `-32603`;
  `streamable_http_app(stateless_http=True)`; the host app must run `session_manager.run()` in its
  own lifespan (mounted lifespans do not run). The SDK's own auth (`TokenVerifier.verify_token`,
  `AuthSettings`, `get_access_token()`) is documented for the high-level `MCPServer`, not for the
  low-level `Server`.
- `ToolAnnotations(read_only_hint, destructive_hint, idempotent_hint, open_world_hint)`; the spec:
  clients MUST treat annotations as untrusted unless the server is trusted; there SHOULD be a
  human in the loop able to deny an invocation; servers MUST validate inputs and enforce access.
- Elicitation by a server-to-client request fails on 2026-07-28 connections; the portable form
  returns an `InputRequiredResult` the client retries.
- Tests: `mcp.Client(server)` connects in memory and skips the HTTP layer, auth included; no ASGI
  test client is documented.
- Not read: the spec's authorization security-considerations page; the end of the SDK migration
  guide.
