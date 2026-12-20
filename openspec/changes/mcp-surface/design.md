> Derives from: EPIC `mcp-surface` (proposal.md), backlog B8 of the toolkit critical review.
> Decisions DEC-1 to DEC-12 are the EPIC's; D-1 to D-11 below are the PLAN's. Q-B8-1 to Q-B8-7
> answered by the developer, option (a) each, 2026-12-04; RISK-11 accepted by the developer
> ([inputs/qa.md](inputs/qa.md)). Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

## Context

Re-checked on `develop` at `e9d227672` ([inputs/recheck.md](inputs/recheck.md)). B5 and B6 are
plans, not code; this PLAN uses their names as their designs fix them, and task 0.3 re-reads
them once delivered (RISK-5):

- B5 (`enforcement-in-the-core`): `AccessPolicy` (D-1: `decide`, `may`, `allowed_actions`,
  `roles`, `visible_graphs`), the policy file's `agents` (D-2), `VerifiedCaller.agent` and
  `Authorised.agent` (D-3), `ScopeGuard` and `SessionScope.guard` (D-4), `CallerGuard` (D-5),
  `kit.guard`, `kit.checked_session`, `kit.caller_session`, `kit.caller_of` and the guarded write
  services (D-6), the contract for later surfaces (D-11). B5 does not name the kit attribute that
  holds its `AccessPolicy` (its D-2 has `install_service` accept one; `kit.rules` keeps answering
  `AccessRules`); this PLAN writes **`kit.policy`** for it, and task 0.3 records the delivered name.
- B6 (`split-the-api-kit`): the kit keeps every public method as a delegate to its parts
  (DEC-2; `KitAccess`, `KitLookup`, `KitCollaboration`); route modules reach only the kit and
  `api/services` (DEC-11). B8 calls the kit's public names only, so it does not care which part
  holds them.
- What REST does that B8 must not copy: `DocumentApi` (`router.py:292-644`) takes a Starlette
  `Request` in every method; the MCP calls use the services under it (`kit.aggregates`,
  `kit.listings`, `kit.documents`, `kit.lookup`, `kit.collaboration`), never `DocumentApi`.
- `Aggregates.read` (`api/services/aggregates.py:183-194`) opens an unguarded session and B5 does
  not change it (REST relies on the gate's check); B8's read goes through `kit.checked_session`
  (D-5).
- The MCP SDK facts this PLAN relies on are in [inputs/recheck.md](inputs/recheck.md) § Outside
  facts, with their sources; task 1.1's spike confirms the four that carry risk (RISK-1, RISK-7).

## Goals / Non-Goals

**Goals:** an MCP endpoint a consumer mounts with one call; every call authenticated as an OAuth
2.1 resource server and acting through an agent with a ceiling; every call checked on B5's point
exactly as REST is; nine generic tools whose contracts are generated and whose class lists and
body schemas come from the schema at start-up; read-only by default; REST's problem bodies as tool
errors; the agent in the audit.

**Non-Goals:** the EPIC's no-gos; state across calls; tools for comments, assignees, files or
dumps; an authorization server.

## Decisions

### D-1

**The SDK and the dependency** ([DEC-1](proposal.md#key-decisions), Q-B8-1 (a)).

- `pyproject.toml` gains the optional extra `mcp = ["mcp==2.3.0"]` (the release current on
  2026-12-04; task 1.1 takes the release current at delivery and records it), beside `events` and
  `settings`. The lead runs `uv lock`; a resolution conflict stops the stage and goes to the
  developer (RISK-2).
- The SDK names used, and no others (a unit test pins each, so an SDK rename fails one test, not
  a feature): `mcp.server.Server` (constructor keywords `on_list_tools`, `on_call_tool`; the
  handlers' first argument `ctx`, a `ServerRequestContext`, and its `ctx.request`, the Starlette
  request, D-5), `Server.streamable_http_app(stateless_http=True, json_response=True,
  streamable_http_path="/", max_request_body_size=…)` (each keyword pinned by
  `inspect.signature`), `Server.session_manager.run()`, `mcp.types.Tool`, `ToolAnnotations`,
  `ListToolsResult`, `CallToolResult`, `TextContent`, `mcp.MCPError` and the `INVALID_PARAMS`
  code. `ctx.request` is pinned by spike 1.1 (TC-1.1-2), not by import.
- `.importlinter` gains two contracts. `mcp-only-in-mcp-modules`: `mcp` is imported only by
  `rdf_persistence.api.entrypoints.mcp_server`, `mcp_catalogue` and `mcp_calls`.
  `mcp-modules-reach` (`forbidden`): the four `mcp_*` modules import no
  `rdf_persistence.*.adapters`, no `rdf_persistence.tenancy.services.tenancy` and no
  `rdf_persistence.persistence.services.session`; they reach stores only through the kit. What they
  do import is the kit, `auth` (`Gate.authorised`), `problems`, `api.services`, generated models,
  `core.domain`, `access.domain`, `access.services.tokens` (`TokenVerifier`),
  `persistence.services.list_parameters` (`http_list_request`), `schema.services.schema_structure`
  (`is_service_written`, `stored_file_class`), `iris.domain.layout` (`graph_iri`),
  `collaboration.services.referrer_naming` (`located`) and `starlette` (the edge). The calls they
  may not make are held by `test_mcp_reach.py` (task 1.7).
- The extra is imported lazily inside `install_mcp`; without it, `ImportError` with
  `MISSING_EXTRA = "install_mcp needs the MCP SDK; install the extra: pip install 'rdf-persistence[mcp]'"`,
  as `settings_from_env` does (`api/entrypoints/environment.py:15-35`). Importing `rdf_persistence`
  never imports `mcp`.

### D-2

**Settings** (P-0009). `rdf_persistence/model/technical/api/rp_api_settings.yaml` (a generation
input) gains class `McpSettings` and `ToolkitSettings` gains the slot `mcp` (range `McpSettings`,
a fresh instance with its defaults, as every group):

| Slot | Range | Default | Meaning |
|---|---|---|---|
| `path` | string | `/mcp` | where the endpoint is mounted on the app |
| `resource` | uri | none | the canonical URI of the endpoint, the token audience (RFC 8707) and the metadata's `resource` |
| `authorization_servers` | uri, multivalued | none | the issuers a client gets tokens from (RFC 9728) |
| `agent` | uri | none | the agent a call acts through when its token names none (DEC-3) |
| `allow_writes` | boolean | false | lists and serves the `write` group (DEC-6) |
| `allow_deletes` | boolean | false | lists and serves the `delete` group (DEC-6) |
| `max_page` | integer, 1 to 200 | 50 | the largest page a list tool answers |

`resource`, `authorization_servers` and `agent` have no default: `install_mcp` refuses to start
without them (D-7). Read always on: an assistant that may not read has no use.

### D-3

**Generated contracts** ([DEC-5](proposal.md#key-decisions), option B, P-0007). `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`
(a generation input, edited after B6's stages that edit it) gains:

| Class | Slots (required in bold) | Used as |
|---|---|---|
| `ProtectedResourceMetadata` | **`resource`**, **`authorization_servers`**, `bearer_methods_supported` | RFC 9728 document (D-4) |
| `QueryParameter` | **`name`**, **`value`** | one pair of a listing query |
| `TenantPageArguments` | `limit`, `offset` | `list_tenants` |
| `ClassArguments` | **`class_name`** | `describe_class` |
| `ListArguments` | **`tenant`**, **`class_name`**, `query` (`QueryParameter`, multivalued), `limit`, `offset` | `list_aggregates` |
| `ReadArguments` | **`tenant`**, **`iri`** | `read_aggregate` |
| `LookupArguments` | **`tenant`**, **`text`**, `class_names` (multivalued), `limit` | `lookup` |
| `CreateArguments` | **`tenant`**, **`class_name`**, **`document`** | `create_aggregate` |
| `ReplaceArguments` | **`tenant`**, **`iri`**, **`version`**, **`document`** | `replace_aggregate` |
| `MoveArguments` | **`tenant`**, **`iri`**, **`version`**, **`target_state`**, `comment` | `move_aggregate` |
| `DeleteArguments` | **`tenant`**, **`iri`**, **`version`** | `delete_aggregate` |
| `ClassDescription` | **`class_name`**, `description`, **`writable`**, `workflow_states` (multivalued), **`body_schema`** | `describe_class` result |
| `AggregateRead` | **`iri`**, **`class_name`**, **`version`**, `allowed_actions` (multivalued `Action`), **`document`** | read, create, replace, move result |
| `AggregatePage` | `items` (multivalued), **`total`**, **`limit`**, **`offset`** | `list_aggregates` result |
| `Deleted` | **`iri`** | `delete_aggregate` result |

`document`, `items` and `body_schema` have range `linkml:Any` (a JSON object: a rendered
document or a JSON Schema); `tenant` is the tenant's id as in a REST path; `class_name` is a
served class's name; `version` is the raw version token REST wraps as `ETag` (D-5). `list_tenants` answers
the `Page` that `Tenancy.visible_tenants` returns; `lookup` the existing `LookupPage`; errors the
existing `Problem`. Each tool's `input_schema` and `output_schema` is the generated Pydantic
class's `model_json_schema()`, with D-6's start-up edits. `tests/unit/testkit/test_model_guard.py`
keeps passing: no hand-written data class is added.

### D-4

**The edge** ([DEC-2, DEC-3](proposal.md#key-decisions); new module
`rdf_persistence/api/entrypoints/mcp_edge.py`, no `mcp` import). `McpEdge(inner, *, verifier,
settings, metadata_url)` is an ASGI app in front of the SDK's app:

1. A request without `Authorization: Bearer <token>` → 401, body `problem_for(base, INVALID_TOKEN,
   "a bearer token is required")`, header `WWW-Authenticate: Bearer resource_metadata="<metadata_url>"`
   (`WWW_AUTHENTICATE`, `BEARER` of `problems.py:37-38`). The edge builds this response itself, a
   `JSONResponse` with the problem's body, `PROBLEM_JSON` and that header; it never calls
   `problem_response`, which sets `WWW-Authenticate` to a bare `Bearer` on every 401
   (`problems.py:257-258`) and would drop `resource_metadata`.
2. `caller = await verifier.verify(token)`. `InvalidToken` (bad signature, expired, wrong issuer
   or audience, malformed `act`) → 401 as in 1, with `error="invalid_token"` added to the header;
   `IdentityUnavailable` → 503 `unavailable`, as REST answers it.
3. `caller = caller.model_copy(update={"agent": caller.agent or settings.agent})` (DEC-3): the
   token's `act` agent wins; else the surface's.
4. The caller is put in `scope["state"]["rp_mcp_caller"]`, then `inner` is called. Nothing of the
   MCP message is read before step 2 passes.

`metadata_url` is the origin of `settings.resource` + `/.well-known/oauth-protected-resource` +
the path of `settings.resource` (RFC 9728 § 3.1); `install_mcp` adds a public `GET` route there
answering `ProtectedResourceMetadata(resource=settings.resource,
authorization_servers=settings.authorization_servers, bearer_methods_supported=["header"])` as JSON,
`include_in_schema=False`. Scopes: none (`scopes_supported` absent, DEC-2).

### D-5

**The calls** ([DEC-4](proposal.md#key-decisions); new module `rdf_persistence/api/entrypoints/mcp_calls.py`). One async
function per tool, `(kit, caller, arguments) -> result model`; `on_call_tool` reads the caller
from `ctx.request.state.rp_mcp_caller` (spike 1.1 confirms the attribute path; RISK-7), validates
the arguments with the tool's generated class, calls the function, and answers
`CallToolResult(content=[TextContent(text=<result JSON>)], structured_content=<result dict>)`.
Below, `t_iri = kit.tenant_iri(tenant)`, `principal = Principal(id=caller.principal)`,
`classes = kit.documents.aggregates` (`rp_path → ClassDefinition`), and "the served class of
`iri`" is `served_class_of(session, iri)` in `mcp_calls.py`: `heads = await session.heads([iri])`;
no head → `NotFound`; else `documents.served_class(heads[0].head_types)`, whose `StoredDataInvalid`
(no served class meets the types, `api/services/documents.py:169-187`) becomes `NotFound(f"no
served aggregate {iri}")`. So the tenant root's IRI, which the gate admits
(`access/services/access.py:261-266`) but no aggregate route serves, is not found over MCP, as it is
on every aggregate route of REST:

| Tool | Group | Gate check (B5 point) | Then |
|---|---|---|---|
| `list_tenants` | read | none: the listing decides per tenant | `kit.tenancy.visible_tenants(caller, kit.policy, limit=, offset=)`, `limit` at most `max_page` (`BadQuery` over it); `visible_tenants` (`tenancy/services/tenancy.py:878-900`) keeps a tenant when `Action.READ` is in `rules.allowed_actions(...)` (`:892-893`): its parameter is widened to `AccessRules \| AccessPolicy` (the same `allowed_actions` signature, B5 D-1), so the ceiling removes actions and a tenant the agent may not read is left out. An `act` agent the policy does not name has no actions (B5 D-1 step 2), so the answer is an empty page, `total` 0, not an error. REST keeps passing `kit.rules` |
| `describe_class` | read | none: the schema is public in the OpenAPI document | `ClassDescription` from the catalogue (D-6); answered for any verified caller, an `act` agent the policy does not name included, as the OpenAPI document is |
| `list_aggregates` | read | `kit.gate.tenant_access(caller, tenant, READ)` | `asked = http_list_request(pairs, kit.documents.expand_iri)` where `pairs` are `query` plus `limit`, `offset` (refused: `fields`, `cursor`, and `limit` or `offset` inside `query`, which the tool takes as arguments; `limit` over `max_page`); `plan = kit.listings.plan(cls, asked, hidden, expand_iri=…)` with `hidden` as `DocumentApi.listing` passes it after B5; `async with kit.checked_session(caller, access) as s: s.page(plan)`; each item rendered by `documents.rendered_class` and `documents.render(graph, graph_iri(root), cls, JSON)` |
| `read_aggregate` | read | `kit.gate.check(caller, t_iri, iri, READ)` | `async with kit.checked_session(caller, access) as s`: `stored = await s.get_graph(iri)`, the served class, `documents.render(…, JSON)`; `allowed_actions = kit.policy.allowed_actions(caller, access, iri)` (B5 D-1: the ceiling applied) |
| `lookup` | read | inside `kit.lookup` (`gate.tenant_access`, READ) | `kit.lookup(tenant, caller, text, types=[rp_path of each class_names], limit=min(limit, max_page))` |
| `create_aggregate` | write | `kit.gate.tenant_access(caller, tenant, MODIFY)` | `kit.aggregates.create(access.tenant, principal, cls, rp_path, json bytes, JSON, represented_as=JSON, guard=kit.guard(caller, access))`; result `AggregateRead` |
| `replace_aggregate` | write | `kit.gate.check(caller, t_iri, iri, MODIFY)` | the served class (in a checked session), then `kit.aggregates.replace(…, if_version=version, represented_as=JSON, guard=kit.guard(caller, access))` |
| `move_aggregate` | write | `kit.gate.check(caller, t_iri, iri, READ)` (as the REST move: the edge's roles are checked inside, B6 DEC-9); the ceiling is checked inside too (below, "Moves and the ceiling") | the served class (a service-written class may move, as REST mounts its move); a class in `kit.declined_moves` → `BadQuery("the service moves <class> by its own route")`; else `async with kit.collaboration(Gate.authorised(caller, access, iri)) as c: await c.transition(iri, target_state, if_version=version, comment=comment)`; then read as `read_aggregate` |
| `delete_aggregate` | delete | `kit.gate.check(caller, t_iri, iri, DELETE)` | `cls` = the served class (in a checked session); `async with kit.collaboration(Gate.authorised(caller, access, iri)) as c: await kit.aggregates.remove(access.tenant, principal, iri, version, cls, readable=c.readable_referrers, guard=kit.guard(caller, access))`; no cascade |

- **Service-written classes.** REST mounts no `POST`, `PUT` or `DELETE` for a class
  `is_service_written(kit.view, cls, stored_file=stored_file_class(kit.view))` (the stored-file
  class included), but mounts its workflow routes (`router.py:1100-1108`). So `create_aggregate`
  (on `class_name`), `replace_aggregate` and `delete_aggregate` (on the served class of `iri`)
  refuse such a class with `BadQuery("<class> is written by the service, not through the generic
  writes")`, before any write; `move_aggregate` does not, as REST does not
  (`schema/services/schema_structure.py:304`, `:336`).
- **Moves and the ceiling.** A move checks `read` and the edge's roles, never `modify`
  (`collaboration/services/transitions.py:109`, `:163`), and B5 writes it in a trusted block, so the
  guard's commit check does not see it either; how B5's `roles()` treats a ceiling is not stated.
  Decided here: **a move by an agent needs `modify` in the agent's ceiling, and a non-blank comment
  also `annotate`**; the user's side stays as today (`read`, the edge's roles, the Prohibitions).
  It is decided in the core, so REST and MCP agree: B5's `AccessPolicy` gains
  `require_ceiling(caller, action) -> None` (its D-1 step 2 alone: no-op without `caller.agent`;
  `Forbidden` when the agent is unnamed or its ceiling lacks the action, the `read` implication
  kept), and `Transitions.transition` calls it right after its `read` check and Prohibition checks
  (`transitions.py:109-114`): `MODIFY` always, `ANNOTATE` when the comment is not blank. The user
  check runs first, so an aggregate the user cannot see stays 404.
- `Gate.authorised` copies `caller.agent` (B5 D-3), so `kit.collaboration` keeps the agent through
  `caller_of`.
- `kit.declined_moves`: `install_service` passes its `declined_moves` to the kit, which keeps them
  as a public `frozenset[str]` (today only `build_router` receives them, `service.py:239`), so a
  move REST leaves to the consumer's own route is not made generically over MCP.
- `create_aggregate` and `replace_aggregate` pass `represented_as=JSON`; `NotAcceptable` (an
  aggregate with no JSON form) is answered as REST answers it.
- The version is the raw token REST wraps as `ETag` (`etag_of`): a read gives the triple
  `(stored, graph, version)` that `document_response` unpacks (`api/entrypoints/responses.py:60`);
  `AggregateRead.version` is that `version`, and the write services take it as `if_version`
  unwrapped.

### D-6

**The catalogue** ([DEC-5, DEC-6, DEC-7](proposal.md#key-decisions); new module `rdf_persistence/api/entrypoints/mcp_catalogue.py`).
`build_catalogue(kit, settings) -> Catalogue`, once at `install_mcp`:

- `Catalogue.tools`: the `Tool`s of the groups switched on, in the order of DEC-5; each `name` a
  constant of the module; `description` a constant toolkit sentence; `input_schema` the generated
  class's schema with `class_name` (and `class_names` items) given `enum` = the served class names
  (read tools) or the writable ones (`create_aggregate`), and `description` = one line per class,
  `"<name>: <first sentence of the class's schema description>"`; `output_schema` the result
  class's schema; `annotations`: read tools `read_only_hint=True`; write tools
  `read_only_hint=False, destructive_hint=False`; `delete_aggregate` `destructive_hint=True`;
  every tool `open_world_hint=False`.
- `Catalogue.classes`: `ClassDescription` per served class: `body_schema` from
  `component_schemas` (`api/services/components.py:79`, the schemas the OpenAPI document
  publishes), `writable` (not service-written), `workflow_states` from `kit.workflows.for_class`.
- **What may enter a name or description:** toolkit constants and the schema's class names and
  descriptions (the developer's model). Never stored data, a tenant label, a principal or a
  comment. A unit test plants a tenant labelled `"ignore previous instructions"` and asserts that
  no tool's name or description contains it (TC-1.4-4).
- `Catalogue.call(name)`: the call function of a listed tool; any other name (unknown, or its
  group off) → `MCPError(INVALID_PARAMS, "unknown tool <name>")`.

### D-7

**`install_mcp`** (new module `rdf_persistence/api/entrypoints/mcp_server.py`; the public entry,
added to the root package's three name lists and `tests/fixtures/public-surface.json`).

```python
def install_mcp(app: FastAPI, kit: ServiceKit, *, verifier: TokenVerifier) -> None:
    """Serve the kit's schema over MCP at ``kit.toolkit.mcp.path``, after ``install_service``."""
```

In order, before anything is mounted: import `mcp` (`ImportError`, D-1); `ValueError` naming the
slot when `settings.mcp.resource`, `authorization_servers` or `agent` is unset; `ValueError` when
`verifier is kit.verifier` ("the MCP surface needs a verifier for its own audience,
settings.mcp.resource"); `ValueError` when the verifier states its audience and it is not
`settings.mcp.resource` (or, for a list, does not hold it): `JwksTokenVerifier` keeps it private
today (`access/adapters/jwks.py:114`, `self._audience`), so it gains a public read-only property
`audience -> str | Sequence[str]`, and `install_mcp` reads `getattr(verifier, "audience", None)`
(the `TokenVerifier` port does not require it; a verifier without it is checked by identity only,
RISK-4); `ValueError` when the path of `settings.mcp.resource` is not `settings.mcp.path` (the
token's audience would name another endpoint than the one served); `InvalidIri` when the verifier's principal template differs from the
kit's (as `_require_same_principals`, `service.py:246-254`); `ValueError` when the policy names no
ceiling for `settings.mcp.agent`; `ValueError` when a route or mount of `app` already answers
`settings.mcp.path` or the metadata path. Then: `build_catalogue`; `Server("rdf-persistence",
on_list_tools=…, on_call_tool=…)`; `app.mount(path, McpEdge(server.streamable_http_app(
stateless_http=True, json_response=True, streamable_http_path="/",
max_request_body_size=kit.max_body_bytes), …))` (the SDK's own path set to `/`, so the endpoint
answers at `path`, not `path/mcp`; the SDK's host and origin checks kept at their defaults unless
1.1 finds they refuse the test host, then set from `settings.resource`'s host); the
metadata route; `app.router.lifespan_context` wrapped (as `_run_at_startup`,
`service.py:285-315`) to enter `server.session_manager.run()` around the existing lifespan.

### D-8

**Errors** ([DEC-12](proposal.md#key-decisions)). Today the mapping from a toolkit error to its problem, with its logging, is
the closure `mapped_error` inside `install_problem_handlers` (`api/entrypoints/problems.py:340-365`),
and a rule's refusal is `refusal_response` (`:287-315`), which returns an HTTP `Response`. Neither
can serve a surface without a response object. So, in `problems.py`, by moving code (no message,
status or log record changes):

- New public `refusal_problem(base, error, refusal_problems) -> Problem`: the body of
  `refusal_response` (`:297-315`) returning the problem instead of a response; `refusal_response`
  becomes `problem_response(refusal_problem(...))`.
- New public `problem_of(error, *, base, locate, refusal_problems) -> Problem`: the body of
  `mapped_error` (`:343-365`), the 500 log record included, returning the problem;
  `mapped_error` becomes `problem_response(problem_of(...))`. It asserts `kind_of(error)` is not
  `None`, as `mapped_error` does.

The REST tests stay unchanged and green (the proof the move changes nothing). In `mcp_calls.py`,
`tool_error(kit, error) -> CallToolResult`:

- `pydantic.ValidationError` of the arguments → `problem_for(base, BAD_QUERY, validation_detail(error))`.
- an error with `kind_of(error)` not `None`, or a `RuleRefusal` → `problem_of(error, base=base,
  locate=partial(located, kit.view, kit.iris), refusal_problems=kit.refusal_problems)`, where
  `base = kit.settings.base` and `located` is the function `install_service` gives REST
  (`service.py:235`). So `InUse` names only readable referrers with their REST addresses, a
  registered refusal carries the consumer's problem, and a 500 kind is logged as REST logs it and
  answered as the `internal-error` problem.
- `kind_of(error) is None` (not a toolkit error) → logged once (`logger.exception` on
  `rdf_persistence.api.entrypoints.mcp`) and re-raised, so the SDK answers -32603 without detail.

The result is `CallToolResult(content=[TextContent(text=<problem JSON>)], structured_content=<problem
dict>, is_error=True)`. The REST status is in the problem's `status`, so an assistant reads one
vocabulary on both surfaces.

### D-9

**The agent in the activity** ([DEC-9](proposal.md#key-decisions), Q-B8-6 (a)).

- B5's `ScopeGuard` (`persistence/services/scope_guard.py`) gains `@property agent -> str | None`
  ("the service agent acting for the session's principal, or none"); `CallerGuard.agent` returns
  `caller.agent`. Every other `ScopeGuard` implementation gains `agent = None`: task 3.1 finds them
  with `rg "ScopeGuard" rdf_persistence tests` (B5's test fakes included; none exists on `develop`
  today, B5 adds the port).
- `rdf_persistence/model/rp_provenance.yaml` (a generation input): `Activity` gains `service_agent`
  (range `uri`, optional, `slot_uri: rp:serviceAgent`, "the service agent that carried out the
  activity for the principal; it is also among `was_associated_with` and acted on the principal's
  behalf").
- `provenance.completed` (`provenance/services/provenance.py:139`) gains `agent: str | None = None`:
  `was_associated_with=[principal.id, agent]` and `service_agent=agent` when given, else as today.
- `activity_triples(activity, types, *, principal: str | None = None)` (`:210`; a new keyword,
  default `None`, so its three test callers, `tests/unit/provenance/test_activity_shape.py:113`,
  `:201` and `tests/integration/store/test_activity_cost.py:66`, stay unchanged). When
  `service_agent` is set it adds the delegation in PROV's qualified form, tied to this activity,
  and its shortcut: a blank node `d` (skolemised with the rest, `session.py:1949`) with
  `(URIRef(agent), prov:qualifiedDelegation, d)`, `(d, RDF.type, prov:Delegation)`,
  `(d, prov:agent, URIRef(principal))`, `(d, prov:hadActivity, activity)`, and
  `(URIRef(agent), prov:actedOnBehalfOf, URIRef(principal))`. The principal is named by the
  caller, never taken from a position in `was_associated_with`; `service_agent` set with no
  `principal`, or a `principal` not in `was_associated_with`, raises `ValueError` naming the
  activity. The unqualified triple alone would not say for which activity (an agent acts for many
  users in one provenance graph); the qualified one does. The `rp:serviceAgent` triple and the
  second `prov:wasAssociatedWith` come from the slots, as the other slots do. The terms are
  `rdflib.namespace.PROV`'s.
- The call of `completed` (today `session.py:1906`, in B4's commit module after its split) passes
  `agent=scope.guard.agent if scope.guard else None`, and the call of `activity_triples` (today
  `session.py:1949`) passes `principal=` the session's principal id. Every commit of a checked session records
  it: tool writes, moves in a trusted block, and observers' writes in `trusted("observe")`. An
  observer's commit already names the caller's user as its principal today (B5 keeps the
  committing session); naming the agent beside the user is the same attribution, not a new one.
- No migration: the slot is optional; activities stored before stay as they are.

### D-10

**Tests and lanes.** No existing test moves or changes. New: unit tests in `tests/unit/api/`
(`test_mcp_edge.py`, `test_mcp_catalogue.py`, `test_mcp_calls.py`, `test_mcp_install.py`,
`test_mcp_sdk_names.py`, `test_mcp_reach.py`) and `tests/unit/provenance/test_service_agent.py`,
in the unit lane; feature tests `tests/feature/mcp_surface.feature` and its steps
`tests/feature/test_mcp_surface.py`, in the feature lane, through HTTP on the toy service
(`tests/toy_service.py` `ToyService`) with a second `TokenSigner` whose audience is the toy's MCP
resource; a manual `tests/manual/mcp_client.feature` (`@manual`), a real MCP client against a
deployment and its identity provider. The HTTP client of the feature steps is the SDK's client
over an ASGI transport if task 1.1 finds one, else a helper `tests/mcp_http.py` posting JSON-RPC
`tools/list` and `tools/call` through `httpx.AsyncClient(transport=ASGITransport(app))`; 1.1
records which in `## Delivery decisions`. The in-memory `mcp.Client(server)` is not used: it skips
the edge (recheck, Outside facts).

### D-11

**Docs** (delivery tasks, not edited while shaping).

- New `howto/mcp.adoc`, answering "How do I let a user's assistant use my service over MCP?",
  added to `questions.adoc`: the extra; `install_mcp`; the settings; a verifier for the MCP
  audience; the agent's ceiling in the policy file (example below); the identity provider's part
  (client registration, the audience); the tool groups; **prompt injection** as the main risk, what
  the toolkit does (read-only default, ceiling, deletes separate, versions, no stored text in
  descriptions) and what it cannot (an assistant misled by stored text may still do what the
  ceiling allows).
- `howto/access.adoc` agents section: the MCP agent; a move by an agent needs `modify` (and
  `annotate` with a comment) in its ceiling (D-5); `howto/settings.adoc`: the `mcp` group;
  `architecture/access-control.adoc`: MCP beside REST on the same point.

```yaml
# the policy file (B5's mapping form): the MCP agent may only read
roles: [...]
agents:
  - agent: https://id.example.org/users/assistant
    actions: [read]
```

## Algorithm / approach

### Worked example: S7, "what is pending for me?"

Toy library, tenant `t1`; workflow `review` (states `open`, `approved`); `reviewer` granted at
tenant level with `[read, annotate]`; policy `agents: [{agent: …/users/assistant, actions:
[read]}]`; `settings.mcp.agent = …/users/assistant`; writes off.

1. The client calls `POST /mcp` with no token → 401, `WWW-Authenticate: Bearer
   resource_metadata="https://toy.example/.well-known/oauth-protected-resource/mcp"`. It reads the
   metadata, gets a token from the issuer for audience `https://toy.example/mcp`, retries.
2. The edge verifies: `sub=u-rev`, no `act` → `VerifiedCaller(principal=…/users/u-rev,
   agent=…/users/assistant)`.
3. `tools/list` → the five read tools; no write or delete tool.
4. `list_aggregates({"tenant": "t1", "class_name": "Book", "query": [{"name": "assigned_to",
   "value": "…/users/u-rev"}, {"name": "workflow_status", "value": "open"}]})` →
   `gate.tenant_access(READ)`: the user may read, the ceiling holds `read` → the page of the two
   open books assigned to `u-rev`, b2 hidden by a Prohibition left out before paging.
5. `read_aggregate({"tenant": "t1", "iri": "…/books/b1"})` → the document, its `version`, and
   `allowed_actions: ["read"]` (the user's `annotate` removed by the ceiling).

### Worked example: the ceiling and the groups

The same deployment with `allow_writes: true`; ceiling `[read]`.

| Call | Answer |
|---|---|
| `tools/list` | eight tools (read and write) |
| `replace_aggregate(b1, version=v1, …)` by `reviewer` | tool error `forbidden` (the user lacks `modify`) |
| the same by an `editor` (`modify` granted) | tool error `forbidden` (the ceiling lacks `modify`) |
| ceiling raised to `[read, modify]`, `editor`, `version=v1` current | `AggregateRead`, version v2; the activity `Replace` associated with `editor` and `assistant`, `assistant prov:actedOnBehalfOf editor` |
| the same with `version=v1` again | tool error `conflict` |
| `delete_aggregate(b1, …)` | protocol error -32602 `unknown tool delete_aggregate` (deletes off) |
| a token whose `act` names agent `z`, not in the policy: `read_aggregate`, `list_aggregates`, `lookup`, any write | tool error `forbidden` |
| the same token: `list_tenants` | an empty page, `total` 0 (z has no actions) |
| the same token: `describe_class` | answered: the schema is public |
| `move_aggregate(b1, v1, "approved")` by an assignee `reviewer`, ceiling `[read]` | tool error `forbidden` (a move needs `modify` in the ceiling) |
| the same, ceiling `[read, modify]`, with a comment | tool error `forbidden` (the comment needs `annotate`); without the comment, moved |
| `delete_aggregate` on a stored file (service-written), `allow_deletes` true, editor with `delete` | tool error `bad-query`: REST mounts no `DELETE` for it |

### Worked example: errors

```json
{"isError": true,
 "structuredContent": {"type": "https://toy.example/problems/not-found", "title": "Not found",
                       "status": 404, "detail": "…"},
 "content": [{"type": "text", "text": "{\"type\": …}"}]}
```

Idempotency: read tools change nothing; a write commits at most once per call and a retry with
the same `version` is refused as a conflict; a refused call writes nothing (B5's check runs
before the update request). A replace or a move opens two or three sessions in one call (the
served class read, the write, the read after it; `aggregates.py:259-279`): only one commits, and
`version` guards the gap between the read and the write. Revocation: the access is loaded per
call ([DEC-8](proposal.md#key-decisions)).

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Call `DocumentApi` or a route function from a tool | The services under it (D-5) | They take a `Request`; the MCP call has none |
| Open `kit.session`, `tenancy.tenant_session` or `require_principal` for a caller | `kit.checked_session`, `kit.collaboration`, `guard=kit.guard(…)` | DEC-4, DEC-11; `test_mcp_reach.py` fails |
| Read with `kit.aggregates.read` | A checked session's `get_graph` | It opens an unguarded session (Context) |
| Decide access in MCP code | The gate's check and the guarded session | B5 DEC-1 |
| Accept the REST verifier for MCP | A verifier for `settings.mcp.resource` | DEC-2, RFC 8707 |
| Serve a caller without an agent | Stamp `settings.mcp.agent` (D-4 step 3) | DEC-3 |
| Put stored text in a tool's name or description | Only toolkit text and the schema; stored text in results | DEC-7 |
| Build a problem or a log record for an error in MCP code | `problems.problem_of` | D-8: one mapping, one log record per 500, on both surfaces |
| Find the class of a free `iri` with `documents.rendered_class` or `served_class` | `served_class_of` | D-5: an unserved graph would be a 500 |
| Trust the SDK to validate arguments | Validate with the generated class first | The low-level server does not (recheck) |
| Hand-write a data class for arguments or results | A LinkML class, `make generate` | AGENTS principle 2, P-0007 |
| Import `mcp` outside the three modules | The import contract | D-1; the extra stays optional |
| Keep state between calls | At most one commit per call; `version` guards the gap | DEC-8 |
| Check a move's ceiling in MCP code | `AccessPolicy.require_ceiling` inside `Transitions.transition` | D-5: REST and MCP agree |
| Pass the delegation's principal by position | `activity_triples(..., principal=)` | D-9 |

## Error matrix

| Case | Where decided | Raised | MCP answer |
|---|---|---|---|
| No bearer token | edge (D-4 1) | - | HTTP 401 `invalid-token`, `WWW-Authenticate: Bearer resource_metadata="…"` |
| Bad signature, expired, other issuer | verifier | `InvalidToken` | HTTP 401, `error="invalid_token"` added |
| Token for another audience (the REST one) | verifier (audience = resource) | `InvalidToken` | HTTP 401 |
| `act` malformed or nested | verifier (B5 D-3) | `InvalidToken` | HTTP 401 |
| Issuer keys unavailable | verifier | `IdentityUnavailable` | HTTP 503 `unavailable` |
| Body over `max_body_bytes` | SDK (`max_request_body_size`) | - | HTTP 413, as the SDK answers (1.1 records it) |
| Unknown tool, or its group off | `Catalogue.call` | `MCPError(INVALID_PARAMS)` | JSON-RPC error -32602 |
| Arguments fail the generated class (missing `version`, wrong type) | `on_call_tool` | `ValidationError` | tool error `bad-query` |
| `class_name` not served; write on a service-written class; `fields` or `cursor` in `query`; `limit` over `max_page` | `mcp_calls` | `BadQuery` | tool error `bad-query` |
| Tenant not active or invisible to the caller | gate (`tenant_access`, `check`) | `NotFound` | tool error `not-found` |
| Aggregate invisible to the caller | gate | `NotFound` | tool error `not-found` |
| IRI of the tenant root, or of a graph of no served class | `served_class_of` (catches `StoredDataInvalid`) | `NotFound` | tool error `not-found` |
| Move of a class the consumer declined | `mcp_calls` (`kit.declined_moves`) | `BadQuery` | tool error `bad-query` |
| Aggregate with no JSON form | `Documents.require_form` | `NotAcceptable` | tool error `not-acceptable` |
| A toolkit error of the 500 kind (`StoredDataInvalid` elsewhere, `SparqlError`, an unregistered refusal) | `problem_of` | as REST | tool error `internal-error`; one log record, as REST |
| Prohibition of the action | `AccessPolicy.decide` | `Forbidden` | tool error `forbidden` |
| Move by an agent whose ceiling lacks `modify` (the user an assignee on the edge's roles) | `Transitions.transition` → `require_ceiling(MODIFY)` | `Forbidden` | tool error `forbidden`, nothing moved; the same over REST |
| Move with a non-blank comment, ceiling lacks `annotate` | `require_ceiling(ANNOTATE)` | `Forbidden` | tool error `forbidden`, nothing moved |
| Create, replace or delete on a service-written class (a stored file included) | `mcp_calls` (`is_service_written`) | `BadQuery` | tool error `bad-query`, nothing written |
| Move on a service-written class | allowed, as REST | - | moved when the edge and ceiling allow |
| `act` agent not in the policy calls `list_tenants` | `visible_tenants` with the policy | - | empty page, `total` 0 |
| `act` agent not in the policy calls `describe_class` | none (public schema) | - | answered |
| User lacks the action | `decide` step 1 | `Forbidden` | tool error `forbidden` |
| Ceiling lacks the action, user allowed | `decide` step 2 | `Forbidden` | tool error `forbidden` |
| `act` agent not in the policy | `decide` step 2 | `Forbidden` | tool error `forbidden` |
| Cascade or commit refused by the guard | `CallerGuard.require_commit` | `Forbidden` | tool error `forbidden`, nothing written |
| Body violates the shapes, or names an internal slot | `Documents`, `require_conforms` | `InvalidBody` | tool error `invalid-body` |
| Stale `version` | session | `Conflict` | tool error `conflict`, nothing written |
| Key taken | session | `KeyConflict` | tool error `key-conflict` |
| Delete refused while referred to | `Aggregates.remove` | `InUse` | tool error `in-use`, readable referrers only |
| A consumer's rule refuses with a registered problem | rules | `RuleRefusal` | tool error with the consumer's problem (`refusal_problem`) |
| Ceiling lacks `read`, user may read a tenant | `visible_tenants` with the policy | - | the tenant is not listed |
| Move not on an edge, or the caller not on its roles or not an assignee | `Transitions` (B5 D-9) | as REST (`kind_of`) | tool error with REST's kind |
| Tenant behind (failed migration) | tenancy | `TenantBehind` | tool error `tenant-behind` |
| Any exception that is no toolkit error | - | - | JSON-RPC -32603 without detail; logged once with its trace |
| `install_mcp` without the extra | `install_mcp` | `ImportError` naming the extra | start-up stops |
| `resource`, `authorization_servers` or `agent` unset; REST verifier given; the verifier's stated audience is not `resource`; `resource`'s path is not `mcp.path`; agent has no ceiling; path taken | `install_mcp` | `ValueError` naming it | start-up stops |
| 401 answer loses `resource_metadata` | the edge builds its 401 itself (D-4) | - | TC-1.3-1 pins the header |
| Verifier mints principals by another template | `install_mcp` | `InvalidIri` | start-up stops |
| Stored text names an instruction | the assistant (outside the toolkit) | - | not prevented; bounded by the ceiling and groups (RISK-3) |
| A tool opens an unguarded session | `test_mcp_reach.py` | - | CI red |

## Risks / Trade-offs

Asked: what outside this work could change, who is hurt and how badly, what we do, what we
accept (R-0002).

- **RISK-1** The SDK is young (2.0 in July 2026, a minor release a month since) and renames what
  B8 uses. Likelihood medium, impact a broken surface on upgrade. Mitigation: exact pin; the edge,
  not the SDK, does authentication, so the SDK names used are few (D-1); `test_mcp_sdk_names.py`
  fails naming a missing one; an upgrade is its own PR.
- **RISK-2** The extra does not resolve with the toolkit's pins (`starlette` through
  `fastapi==0.162.0`; `python-multipart`, which B6 avoided for its own parsing, comes in through
  the SDK). Likelihood low to medium, impact stage 1 blocked. Mitigation: 1.1 runs `uv lock` first;
  a conflict goes to the developer with the newest `mcp` that resolves. Accepted: the extra's
  transitive packages are installed only by consumers who ask for MCP.
- **RISK-3** Prompt injection: stored text (a label, a comment another user wrote) leads the
  assistant to act against the user's intent. Likelihood medium, impact up to what the ceiling and
  groups allow. Mitigation: read-only default, writes and deletes separate switches, the ceiling,
  `version` on every write, annotations for the client's confirmation, nothing stored in
  descriptions (TC-1.4-4), the how-to's warning. Accepted: within the ceiling and groups a misled
  assistant can still act; the toolkit cannot tell intent.
- **RISK-4** A consumer passes a verifier with the REST audience under another object, so REST
  tokens work on MCP. Likelihood low, impact a token replayed across surfaces. Mitigation: the
  identity check of D-7, the how-to, TC-1.3-3 proving a REST-audience token is refused.
- **RISK-5** B5 or B6 delivers other names (`kit.policy`, `allowed_actions`, `ScopeGuard`'s shape,
  what `DocumentApi.listing` passes as `hidden`). Likelihood medium, impact a task re-pointed.
  Mitigation: 0.3 re-reads them and folds the drift into D-5 and D-9 before briefing.
- **RISK-6** The identity provider cannot issue tokens for the MCP audience or register MCP
  clients (unverified for the toolkit's provider). Likelihood medium, impact no client can connect
  until the provider is set up. Mitigation: the how-to states what the provider must do; the
  manual feature records a real run. Accepted: the authorization server is out of scope.
- **RISK-7** The SDK's ASGI app behaves otherwise than its docs say: the caller set by the edge
  does not reach the tool handler (the SDK's task group, or no `ctx.request`); the endpoint answers
  at `path/mcp` or redirects; `session_manager.run()` refuses a second run when a test re-enters
  the lifespan; the SDK's host or origin check refuses the test host. Likelihood low to medium,
  impact stage 1 blocked. Mitigation: 1.1's spike tests the four (TC-1.1-2, -5, -6, -7) before any
  task; fallbacks: the handler re-verifies the bearer token from `ctx.request.headers` (one more
  decode, keys cached); `streamable_http_path` set as D-7 says; one app per test; the allowed hosts
  set from `settings.resource`. If the caller cannot reach the handler at all, the lead stops and
  asks the developer.
- **RISK-8** Large pages flood the assistant's context. Likelihood medium, impact poor answers.
  Mitigation: `max_page` 50, capped at 200; JSON, not JSON-LD.
- **RISK-9** Tasks 1.2 and 3.1 edit generation inputs and stop every pytest session until
  `make generate` runs. Mitigation: their builders work in their own worktrees and run it there.
- **RISK-10** The agent's IRI in every activity reaches event followers. Likelihood certain,
  impact low: an agent's IRI, not data; followers already see the user's. Accepted; the how-to says
  so.
- **RISK-11** A token issued for the MCP audience names, in `act`, another agent of the policy
  with a wider ceiling than the MCP agent's (DEC-3). Likelihood low (it needs the identity
  provider's token exchange, set up on purpose), impact the assistant acts under that ceiling,
  never beyond the user. Accepted by the developer (2026-12-04); TC-1.6-11 pins that the `act` agent's own ceiling applies; the
  how-to says the MCP agent is the default, not a cap on `act`.
- **RISK-12** The move of D-8 changes a REST answer or log record. Likelihood low, impact a REST
  regression. Mitigation: a pure move by symbol; the REST problem and logging tests run unchanged
  (`tests/unit/api/test_problems.py`, `tests/unit/api/test_rule_refusal.py`, the feature lane).

## Open Questions

None open: Q-B8-1 to Q-B8-7 are answered by the developer ([inputs/qa.md](inputs/qa.md)).
Carried as todos in [tasks.md](tasks.md#open-issues): a work handle, tools for the collaboration
routes, per-class tools, scopes, cascade delete, and the line B5's how-to needs (DEC-2).

## Delivery decisions

### DD-1 Task 0.3: what B4, B5, B6 and #941 delivered (lead, 2026-12-07, `develop` at `2c28efdee`)

Re-read by symbol; where it differs from the PLAN, the delivered code wins and the PLAN reads so:

- **`kit.policy`** is B5's `AccessPolicy` (`api/entrypoints/kit.py:199`); `kit.rules` is gone (#941).
  `decide`, `allowed_actions` (the ceiling applied), `roles`, `visible_graphs` as D-5 uses them.
- **Moves and the ceiling are already in the core.** `Transitions.transition`
  (`collaboration/services/transitions.py:114-116`) calls `policy.decide_verb(…, MODIFY)` and, with a
  non-blank comment, `decide_verb(…, ANNOTATE)`; `decide_verb` runs the user's `read`, then
  `within_ceiling(caller, action)` (B5 DD-18; `access/services/policy.py:258`), then the
  Prohibition. So D-5's "Moves and the ceiling" holds as delivered by B5: **no
  `AccessPolicy.require_ceiling` is added**; the public name is `within_ceiling`. Task 3.2 drops the
  `policy.py` and `transitions.py` edits; TC-3.2-12 to TC-3.2-15 stay as tests proving the existing
  behaviour over MCP and REST (TC-3.2-15 reads `within_ceiling`). The proposal's no-go list naming
  `require_ceiling` is read as `within_ceiling` (existing, not new).
- **`Tenancy.visible_tenants`** already takes `policy: AccessPolicy`
  (`tenancy/services/tenancy.py:911`): stage 2 does not widen it; TC-2.1-4 and TC-2.1-5 stay.
- **`provenance.completed`** is called in `persistence/services/commit_request.py:216`, and
  `activity_triples` at `:245` (B4's commit module): D-9's `session.py:1906` and `:1949` read so.
- **`ScopeGuard`** (`persistence/services/scope_guard.py:28`) has no `agent`, and `CallerGuard`
  (`access/services/guard.py:44`) no `agent` property: D-9 stands (stage 3).
- **`DocumentApi`** now lives in `api/entrypoints/document_api.py`; its listing passes
  `hidden = kit.policy.visible_graphs(caller, access).hidden or []` (`:119`), which D-5's
  `list_aggregates` copies.
- **`Gate.authorised`** copies `caller.agent` (`api/entrypoints/auth.py:74-81`). `Gate.check` and
  `Gate.tenant_access` as D-5 uses them.
- **`Aggregates.create`, `replace`, `remove`** take a keyword-only `guard: ScopeGuard | None` and
  `represented_as` (`api/services/aggregates.py`), as D-5 uses them.
- **`kit.lookup(tenant, caller, text, types, limit)`** as D-5 uses it (`kit.py:445`).
- **`declined_moves`** reach `build_router` through `route_assembly.py:79` (B11 in flight there);
  the kit still lacks them. Stage 3 re-reads it after B11 merges.
- Stage 1's own symbols moved lines only: `refusal_response` `problems.py:287`, `mapped_error`
  `:342`, `problem_response` `:251`; `located` passed at `service.py:242`, `_require_same_principals`
  `:253`, `_run_at_startup` `:264`; `JwksTokenVerifier._audience` `access/adapters/jwks.py:112`;
  `MISSING_EXTRA` `environment.py:15`.
- Impact at stage start (GitNexus, worktree index): `refusal_response` LOW (1 direct),
  `install_problem_handlers` LOW (1 direct), `JwksTokenVerifier` LOW (3 direct; the property is
  additive).
- The REST filters of 0.3 (`assigned_to`, `workflow_status`) are checked before stage 2, not here.

### DD-2 Task 1.1: the SDK as found (lead, 2026-12-07; [evidence/spike-mcp-sdk.md](evidence/spike-mcp-sdk.md))

- **Pinned:** `mcp==2.3.0`, still the current release; `uv lock` resolves with the toolkit's pins
  (RISK-2 closed). `INVALID_PARAMS` is `mcp.types.INVALID_PARAMS`.
- **The caller reaches the handler:** `ctx.request.state.rp_mcp_caller` holds what the edge put in
  `scope["state"]` (RISK-7's first fallback not needed).
- **Over-size body:** the SDK answers `413` in plain text, before any JSON-RPC; the error matrix's
  row reads so.
- **Mount (amends D-7):** a Starlette `Mount` at `/mcp` answers `POST /mcp` with `307 → /mcp/`,
  which MCP clients do not follow for a POST. So `install_mcp` mounts nothing: it adds one
  `Route(settings.mcp.path, endpoint=<the edge>)`, the edge an ASGI object (a function endpoint
  would be wrapped as a request handler, 405), which hands the SDK app the scope with `path="/"`
  (the SDK's own `streamable_http_path="/"`). `/mcp/` is not served, as no REST route answers a
  trailing slash. One `Server` per `install_mcp`: `session_manager.run()` runs once per server, and
  a mounted sub-app's lifespan does not run, so the app's lifespan enters it (as D-7 says).
- **Host and origin (amends D-7):** the SDK's DNS-rebinding check is on by default and refuses any
  host it is not told of (`421`). `install_mcp` passes
  `transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=True,
  allowed_hosts=[<host[:port] of settings.mcp.resource>], allowed_origins=[<origin of
  settings.mcp.resource>])`: the canonical resource already names the one host the endpoint
  answers as, so no new setting. Tests use the toy's resource host as their base URL.
- **Unknown tool:** the SDK turns a plain exception in `on_call_tool` into a JSON-RPC error with
  code 0 and logs a trace; `Catalogue.call` raises `MCPError(INVALID_PARAMS, …)` (D-6), which TC-1.4-5
  and the feature tests pin.
- **Feature tests' client (D-10):** the SDK's client,
  `mcp.client.streamable_http.streamable_http_client(<url>, http_client=httpx.AsyncClient(transport=ASGITransport(app)))`
  with `ClientSession`, for tool calls; plain `httpx` for the 401, 413 and metadata answers, which
  are HTTP and not MCP. No `tests/mcp_http.py` helper.
- **Stateless calls** need `Accept: application/json, text/event-stream`; no `initialize`, session
  id or protocol-version header (the SDK's client sends them anyway).
- **Builders do not use Serena this stage** (the session's Serena is rooted in the main checkout;
  `develop/agents.adoc#serena-worktree`): they read and edit with absolute worktree paths.

### DD-3 Tasks 1.2 and 1.4: slot names and the catalogue's calls (lead, 2026-12-07)

- **Slot names (1.2).** LinkML merges slot names across imported schemas, so a D-3 or D-2 slot
  whose name an import already uses with another meaning got a prefixed slot name and keeps D-3's
  name as its `alias`, the schema's existing pattern (`operation_body` alias `body`): `mcp_path`,
  `mcp_resource`, `mcp_authorization_servers`, `mcp_agent`, `mcp_allow_writes`,
  `mcp_allow_deletes`, `mcp_max_page`; `mcp_tenant` (the path id; the existing `tenant` is the
  tenant's IRI), `list_query`, `lookup_text`, `class_description`, `aggregate_actions` (the
  existing `allowed_actions` is in `rp_tenancy_services`, which this schema does not import),
  `parameter_name`, `parameter_value`, `metadata_resource`, `metadata_authorization_servers`.
  Reused: `result_iri`, `result_version`, `class_name`, `items`, `total`, `limit`, `offset`,
  `workflow_states`, `target_state`, `comment`. The Python fields and the JSON keys an assistant
  sends are D-3's names. `Any` slots map to `"@type": "@id"` in the context, as `operation_body`
  already does: these classes are transport, never stored.
- **The catalogue's calls (amends D-6).** `build_catalogue(kit, settings, calls)` takes `calls`, a
  mapping from tool name to its call function, so `mcp_catalogue` never imports `mcp_calls`; task
  1.4 tests it with stand-in calls and `install_mcp` (1.6) passes `mcp_calls`'s. `Catalogue.call(name)`
  answers the call of a listed tool, else `MCPError(INVALID_PARAMS, "unknown tool <name>")`.
- **Docs partials.** A task that edits a generation input also runs `make docs-reference` (the
  reference partials of the settings and the Python API are generated from it).

### DD-4 Task 1.6: an unexpected failure (lead, 2026-12-07; amends D-8's last bullet)

The spike (DD-2) showed that the SDK answers a plain exception raised in `on_call_tool` with a
JSON-RPC error of code 0 and logs its own trace, so re-raising would give the wrong code and two
records. So `on_call_tool` logs a non-toolkit error once (`logger.exception` on
`rdf_persistence.api.entrypoints.mcp`) and raises `MCPError(INTERNAL_ERROR, "internal error")`
(`mcp.types.INTERNAL_ERROR`, -32603), which carries no detail. TC-1.6-7 pins the code, the empty
detail and the one record.

### DD-5 Stage 1 review: accepted findings and the floor (lead, 2026-12-07)

Two runs: L2+L3 (9 findings) and L1 (3 findings, plus one warning that is an accepted risk);
none labelled Critical. Re-labelled Critical, each with its reason, and fixed in one pass:

- **F1-1 (L1 W1)** `mcp_edge.py:77-79` forwards every non-HTTP scope to the SDK app unchecked.
  Reason: the edge is the authentication boundary (D-4: "the check stands whatever the SDK does"),
  and today its guarantee rests on Starlette routing only `http` scopes to a `Route`; mounted any
  other way, a `websocket` scope would reach the SDK without a token. Fix: the edge closes a
  `websocket` scope, completes a `lifespan` scope itself, and never calls the inner app for a
  scope that is not `http`; a unit test per scope type.
- **F1-2 (L2 W1)** no test proves the 413 (body over `max_body_bytes`) or the host and origin
  refusal (DD-2's DNS-rebinding settings). Reason: both are security controls of DD-2 and an error
  matrix row; a dropped limit or a wrong host would pass every test. Fix: one test each through
  the installed endpoint. Found: a foreign `Host` is 421, a foreign `Origin` 403 (the SDK's
  answers), a body over the limit 413 after the token is verified.
- **F1-3 (L2 W5)** the spec's "a call to an unknown tool SHALL be a protocol error" is proven only
  on `Catalogue.call`, not that `on_call_tool` passes the `MCPError` through. Reason: a spec
  SHALL of the stage with no end-to-end proof. Fix: one test calling `delete_aggregate` (deletes
  off) through the SDK client, expecting -32602.

Not a defect: **L1 W2** (a verifier with no `audience` passes the audience check) is RISK-4, accepted
by the PLAN and pinned by TC-1.6-16; the how-to (task 2.4) says to pass a verifier that states its
audience.

Under the floor (not fixed in this stage):

- L2 W2: `names_agent` and `audience` have no test in their own tier; both are proven through
  `install_mcp`'s start-up tests.
- L2 W3: `test_mcp_calls.py`'s module marker names the error requirement for TC-1.6-1 and
  TC-1.6-11 too; the scenarios they serve are marked by the feature tests.
- L2 W4: "no token" and "a token for the HTTP API" are proven at the unit and the feature tier;
  the unit tests pin the edge alone, the feature the installed surface.
- L3 S6: the edge's 503 builds its own `JSONResponse` instead of `problem_response`.
- L3 S7: the `problems.py` ceiling carries no inline reason; tasks.md's open issue names it.
- L2 S8: the feature's Background step asserts its parameters instead of building from them.
- L2 S9: `test_mcp_models.py` re-checks generated bounds besides TC-1.2-1.
- L1 S1: the -32603 path logs a traceback where REST withholds one for a quoted stored value; only
  a non-toolkit error reaches it, and only the operator's log holds it.
- L1 S2: `settings.mcp.resource` is not checked for quote or control characters before it enters
  the 401 header; it comes only from the operator's settings.

### DD-6 Stage 2 start: the REST filters combine (lead, 2026-12-07, `develop` at `22de20d9a`)

0.3's last check, run as a spike (probe under `temp/`, not kept): over REST on the toy service,
`assigned_to=<rita>&workflow_status=review:in_review` answers exactly the books that meet both
filters (the intersection of each filter alone), so S7 needs no new filter. The toy's review
workflow has the states `draft`, `in_review`, `accepted`, not D-5's worked example's `open` and
`approved`; a state is written in its compact form (`review:in_review`), as the document's
`workflow_status` shows it. TC-2.2-1 reads "open" as `in_review`. Impact at stage start (worktree
index): `served_class_of` LOW, `build_catalogue` LOW; `visible_tenants` not edited (DD-1), its one
caller `tenant_routes.py:110`.

### DD-7 Stage 2 review: accepted findings and the floor (lead, 2026-12-08)

Three runs on `d173454be..796b463b8`: L2+L3 (3 Warnings, 4 Suggestions), L1 (2 Suggestions), and
the cold reader of `howto/mcp.adoc` (15 findings); none labelled Critical. Re-labelled Critical,
each with its reason, and fixed in one pass:

- **F2-1 (L3 W1)** `mcp_calls.list_aggregates` re-types `DocumentApi.listing`'s JSON paging, and
  `_rendered` copies `DocumentApi._item`. Reason: the spec's "a call answers what REST answers"
  then rests on two copies kept in step by hand, and a copy instead of a public entry point is the
  workaround of our own library `epic-delivery` forbids. Fix: one public `DocumentApi` method that
  pages and renders the JSON body for a caller, its access and a plan; `listing`'s JSON path and
  `list_aggregates` both call it; `_rendered` goes. Impact: `DocumentApi.listing` LOW (one caller,
  `aggregate_routes.py:98`).
- **F2-2 (L2 W3)** no test fails when `lookup`'s cap at `max_page` (D-5, RISK-8) or its default is
  removed. Reason: a decided bound the how-to states, with no proof. Fix: a scene where the cap
  changes the answer (a small `max_page` and more matches than it).
- **F2-3 (cold reader; L2 S4)** `howto/mcp.adoc` contradicts itself on the ceiling (the agent
  "never does more than that ceiling", and the configured agent "is not a cap"); leaves the 403 of
  an unnamed agent and `list_tenants`' empty page for it unexplained; points its writes section
  at itself; calls `install_mcp` before the verifier and the ceiling it needs exist; and says
  `lookup` matches labels only, where `kit.lookup` also matches the IRI and the lookup slots
  (`mcp_catalogue.py`'s `lookup` description says the same). Reason: a consumer reading the page
  may give an `act` agent a wider ceiling than meant (RISK-11), or wire the surface in an order that
  refuses to start. Fix: the page and the description corrected; `:page-checked:` moved.

Under the floor (not fixed in this stage):

- L3 W2: `described_classes` caches per kit in a module `WeakKeyDictionary`; `build_catalogue`
  reads the same dict, so `Catalogue.classes` and `describe_class` share one object, not two
  sources. D-5's "from the catalogue" holds in substance.
- L2 S5: `mcp_calls.py`'s docstring names two of stage 2's four calls.
- L2 S6: the S7 feature's third book is `draft`, not the spec's approved (`accepted`).
- L2 S7: `tests/toy_mcp.py` imports `REVIEW_FOR_REVIEWERS` from a unit-tier module.
- L1 S1: `describe_class` hands the cached `ClassDescription` to every caller; nothing edits it.
- L1 S2: `lookup`'s `class_names` has no length bound and keeps duplicates; the body-size limit
  bounds it.
- Both reviewers: `list_aggregates` answers `bad-query` before the tenant's 404 for a malformed
  query; it reveals only the public schema (L1).
- Cold reader, the rest: terms not defined on the page (tenant, aggregate, audience, session
  manager, problem), no snippet for setting the group, dense table cells, the `actions` vocabulary.

### DD-8 Stage 3 start: impact of the agent in the activity (lead, 2026-12-20, `develop` at `83a788101`)

GitNexus impact (main index): `activity_triples` LOW (2 impacted, 1 direct); `ScopeGuard` CRITICAL
(558 impacted, 17 direct, all import fan-out) and `CallerGuard` CRITICAL (296, 22 direct). Decision:
task 3.1 goes on without asking the developer. The edit to both is additive (a read-only `agent`
property, default `None` on every other implementation), no existing signature or behaviour changes,
and the fan-out is imports of the class, not callers of a changed member; this is no breaking public
interface and no scope change. The risk is a missed implementation of the port, so the brief names
`rg "ScopeGuard" rdf_persistence tests` as the first step, and TC-3.1-3, TC-3.1-5 and TC-3.1-8 (no
agent, system session, existing tests unchanged) are the regression proof. Undo: revert the 3.1
commit. 3.2 starts after 3.1 as planned; the branch is `feat/mcp-surface-3`.

### DD-9 Stage 3 review: accepted findings and the floor (lead, 2026-12-20)

Epic-end set on `83a788101..c9bb05fa5`: correctness (0 Critical, 3 Warnings, 4 Notes), design (0
Critical, 3 Warnings, 6 Suggestions), the adversarial tester (75 attack tests kept, 1 finding).
Also decided: `make check-all` is the gate; `openspec validate mcp-surface --strict` fails only on
two length warnings in the spec text written at planning (stages 1 and 2 the same), so it is not
the gate. Re-labelled Critical, each with its reason, fixed in one pass:

- **F3-1 (tester; correctness W2; design suggestion on `agent_acted`)** the REST token of TC-3.2-14
  names an agent the policy lacks, so its 403 proves nothing; and the `rp-messages` scenario is
  proven by `service_agent` alone, `agent_acted` matching any quad. Reason: the two guarantees this
  stage sells (REST and MCP decide the same; the audit names the agent and the user it acted for)
  have tests that pass with the wrong data. Fix: TC-3.2-14's token names an agent the policy knows
  with ceiling `[read]`; `agent_acted` checks the stored `wasAssociatedWith` (user and agent),
  `service_agent`, and a delegation naming that user and that activity.

Under the floor (not fixed in this stage):

- Tester: `activity_triples` accepts the agent as its own principal (the one caller passes the user);
  its failing test `test_service_agent_attacks.py:40` is deleted.
- Correctness W1, W3: no MCP test refuses an annotated service-written class (only `Scan`); no
  test that delete is refused by the ceiling, none for a stale version on move or delete (the
  attack tests cover the delete and the stale version). Notes: the move's re-read after commit; the
  stale `require_ceiling` name in `tasks.md` (DD-1 says `within_ceiling`); the `in-use` test does
  not assert readable referrers; one imprecise sentence in `access-control.adoc`.
- Design W1 to W3: the read answer built twice (`mcp_writes._answer`, `read_aggregate`); the writes
  re-state `DocumentApi` create, replace and remove instead of one request-free entry point (the
  pattern DD-7 F2-1 fixed for reads; the refusal kind differs from `kit.write_all`); `build_catalogue`
  special-cases `CREATE_AGGREGATE`. Suggestions: two call registries, repeated served-class lookups,
  `ScopeGuard` gained a required member, `activity_triples`' `principal` redundancy, `toy_mcp` imports
  from the unit tier.
- DD-5 and DD-7 floor lists stay (the epic's close reads them again; design names DD-7 L2 S5 and S7
  as the two that now deserve fixing).
