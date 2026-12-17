<!-- Parents: backlog EPIC B8 of openspec/changes/archive/2026-12-04-toolkit-critical-review/
     (analysis/p8-synthesis.md, Backlog row 7, approved by the owner 2026-12-04); the review's DEC-13
     (surfaces in the order REST, MCP, gated SPARQL, GraphQL); the owner's option B
     (analysis/p6-generate-or-configure.md, § Owner's decision; record-rules-and-decisions DEC-1);
     enforcement-in-the-core DEC-1, DEC-7, DEC-12 (the decision point and the contract for later
     surfaces); split-the-api-kit DEC-2, DEC-9, DEC-11; capabilities rp-mcp-surface (new),
     rp-messages. Seeds: inputs/seed.md, inputs/recheck.md, inputs/qa.md. -->

# EPIC: The MCP surface

> **Status 2026-12-18 (portfolio review):** stages 1 and 2 are delivered (#965, #993). Stage 3
> (writes, deletes and the audit) is next and waits for nothing: `enforcement-in-the-core`,
> `split-the-session` and `split-the-api-kit` are archived. `gated-sparql-graphql` starts after it.

**Golden-thread parents:** backlog EPIC **B8** of the toolkit critical review
(`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog,
row 7), answering F-P5-002 (critical; its MCP part, SPARQL is B9), F-P4-001, F-P4-002 and F-P4-003;
the review's DEC-13 (MCP is the second surface); the owner's option B
(`analysis/p6-generate-or-configure.md`, § Owner's decision: "Routes and MCP tools: built at
start-up from the schema, one generic surface per protocol"); `enforcement-in-the-core` DEC-1,
DEC-7 and DEC-12, the decision point and the contract this surface is the first to follow;
capabilities `rp-mcp-surface` (new) and `rp-messages`.

**Need served (D-12):** a consumer lets its users' assistants read, and where it allows, write
the users' data over MCP, each call bounded by the user's rights and the assistant's ceiling,
without writing an MCP server; story S7 of the review ("a reviewer asks an assistant what is
pending for me"). The first consumer's change names this change id when it serves MCP.

**The answers:** the developer answered Q-B8-1 to Q-B8-7 on 2026-12-04, option (a) each, Q-B8-5
confirmed explicitly, and accepted RISK-11 ([inputs/qa.md](inputs/qa.md)). Each decision cites its
question as `(Q-B8-n (a))`.

## Appetite

**LARGE.** A new surface with its own protocol, authentication edge and tool catalogue, a new
optional dependency, settings and generated models, and a change to what every commit records
(the agent in its activity). No existing route, status or stored data changes. Three stages, one
PR each.

## Why

Only REST exists (F-P5-002, critical): an assistant cannot act for a user, so story S7 cannot be
built. The platforms that do this (Supabase, Directus) run every MCP call under the connecting
user's own permissions and add guardrails on top: read-only mode, tool groups, deletes off,
prompt injection named as the main risk (F-P4-001, F-P4-003). MCP 2026-07-28 makes a protected
server an OAuth 2.1 resource server with audience-bound tokens and no protocol session
(F-P4-002). B5 has just put one decision point below every surface, with service agents capped by
a ceiling; MCP is the first surface written on it, so it either proves B5's contract or shows
where the contract falls short.

## Solution outline

1. **A resource server at the toolkit's own edge** (DEC-2, DEC-3). `install_mcp` mounts an MCP
   endpoint on the consumer's FastAPI app, beside the REST routes. Before any MCP message is read,
   the edge verifies the bearer token with a verifier built for the MCP resource's audience, serves
   the RFC 9728 metadata, answers 401 with the metadata's address, and names the agent: the token's
   `act` agent when present, else the surface's configured agent, whose ceiling the policy file
   must hold.
2. **The same check as REST** (DEC-4). Each tool runs the gate's early check on B5's policy, then
   reads and writes through the kit's checked session or collaboration, as B5 DEC-12 prescribes.
   MCP code decides no access.
3. **Tools from the model** (DEC-1, DEC-5). The official MCP SDK's low-level server carries the
   protocol; nine generic tools are listed, their argument and result classes generated from
   LinkML, the class names and per-class body schemas read from the schema at start-up.
4. **Guardrails** (DEC-6, DEC-7). Read tools only by default; writes and deletes are separate
   groups a deployment turns on; every write names the version it read; untrusted stored text
   never enters a tool's name or description.
5. **What the audit records** (DEC-9). A commit made through an agent names it: the activity is
   associated with the user and the agent, and the agent acted on the user's behalf.

## Key decisions

- **DEC-1** (Q-B8-1 (a)) The official MCP Python SDK (`mcp`, pinned, an optional extra
  `rdf-persistence[mcp]`), its low-level `Server` with stateless streamable HTTP, mounted by a new
  `install_mcp(app, kit, *, verifier)`; only the toolkit's MCP modules import it. Rejected:
  `fastapi-mcp` (last release 2025-07-28 on `mcp` 1.x; one tool per REST operation, 9 per class;
  replays the REST route in process with the caller's token, which MCP's token rules forbid);
  the SDK's high-level `MCPServer` (builds schemas from Python type hints, so model-derived schemas
  would need generated Python per class); our own JSON-RPC (P-0008).
- **DEC-2** (Q-B8-2 (a)) The toolkit is the resource server at its own edge: the composition
  root passes a `TokenVerifier` whose audience is the MCP resource (RFC 8707); `install_mcp`
  refuses the REST verifier object itself. The edge serves the protected-resource metadata from
  settings and answers 401 with `WWW-Authenticate: Bearer resource_metadata="…"`. No OAuth scopes:
  the policy decides. This refines `enforcement-in-the-core` D-11 item 1 ("verify the token with
  the kit's verifier"): a surface with its own audience verifies with its own verifier of the same
  kind; the report asks B5's how-to to say so. Rejected: the REST verifier (a token for the REST
  API would be accepted, the passthrough MCP forbids); the SDK's auth (documented for `MCPServer`
  only, and it would bypass the toolkit's verifier, which reads B5's `act`).
- **DEC-3** (Q-B8-3 (a)) Every MCP call acts through an agent: the token's `act` agent (B5
  DEC-7) when the token carries one, else `settings.mcp.agent`; `install_mcp` refuses to start when
  the policy file has no ceiling for that agent. So no MCP call ever has the user's full rights.
  Accepted: a token issued for the MCP audience whose `act` names another agent of the policy acts
  under that agent's ceiling, which may be wider than the MCP agent's; issuing such a token is the
  identity provider's deliberate token exchange (design RISK-11, accepted by the developer
  2026-12-04). Rejected: no agent (an assistant with the user's every right); the OAuth client id (`azp`) as the
  agent (dynamic client registration mints ids no policy can name beforehand).
- **DEC-4** Every tool follows B5 DEC-12: verified caller (the edge), the gate's early check
  (`Gate.check` or `Gate.tenant_access` with the tool's action), a checked session
  (`kit.checked_session`, `kit.collaboration`, or a write service with `guard=kit.guard(...)`),
  refusals mapped by the REST functions. Rejected: a check of its own (the finding of B5).
- **DEC-5** (Q-B8-4 (a)) Nine generic tools (`list_tenants`, `describe_class`,
  `list_aggregates`, `read_aggregate`, `lookup`; `create_aggregate`, `replace_aggregate`,
  `move_aggregate`; `delete_aggregate`), each taking `tenant` and, where it applies, a `class` from
  an enum of served classes. Their argument and result classes are LinkML classes in
  `rp_api_entrypoints.yaml`, generated (the contract); the enums, descriptions and per-class body
  schemas are built at start-up from the schema and the generated component schemas (behaviour,
  option B). Rejected: a tool per class and operation (about 150 tools for 30 classes, beyond what
  an assistant chooses among well); generated tool code (option B).
- **DEC-6** (Q-B8-5 (a), confirmed explicitly) Three tool groups: `read` (always on), `write` (create, replace,
  move) and `delete`, each switched on by its own setting, both off by default (design D-2).
  A move of a class whose move the consumer declined (`declined_moves`) is refused over MCP too.
  Create, replace and delete refuse a service-written class, a move does not: exactly the routes
  REST mounts. A move by an agent needs `modify` in its ceiling, and its comment `annotate`,
  checked in the core's `Transitions.transition`, so REST and MCP agree (design D-5).
  Every replace, move and delete
  names the `version` the assistant read, refused as a conflict when stale. Tools carry MCP
  annotations (`read_only_hint`, `destructive_hint`), which compliant clients use to ask the person
  before a non-read-only call. Rejected: a two-step confirm handle (state across calls, DEC-8);
  elicitation (a server-to-client request fails on 2026-07-28 connections).
- **DEC-7** Untrusted text is kept apart: tool names and descriptions come only from toolkit text
  and the schema; stored values appear only inside a result's structured JSON; arguments are
  validated against the generated classes before any call (the low-level SDK does not). The how-to
  names prompt injection as the main risk and the guardrails against it. Rejected: filtering stored
  text (no reliable filter; it changes the data).
- **DEC-8** A call commits at most once, and the `version` it names guards the gap between its
  reads and its write (a replace or a move opens two or three sessions); no work handle across
  calls. The access is loaded per call,
  so a revoked grant counts at the next call (B5's open todo on revocation inside a long session
  closes). Rejected: a work handle now (F-P4-002 recommends one for multi-call state; no story needs
  it yet, R-0021): a todo.
- **DEC-9** (Q-B8-6 (a)) The agent is recorded: a commit through a checked session whose
  caller has an agent records an activity associated with the user and the agent, with
  `<agent> prov:actedOnBehalfOf <user>` and the agent in a new optional slot `service_agent` of
  `Activity`. B5's todo closes. Rejected: spans only (the audit would not hold it); leaving it (S6
  and S7 cannot tell the assistant's writes from the user's).
- **DEC-10** (Q-B8-7 (a)) No commit-time SHACL guard: every MCP write sends a body that the
  generic write validates (`Documents`, B5's `require_conforms`) or is a move, which the workflow
  checks. B5's todo closes for MCP. Rejected: a guard on every commit (a stored aggregate and a
  body validate differently, B5's note; no MCP path needs it).
- **DEC-11** MCP modules reach only the kit, `api/services` and the problem functions (as B6
  DEC-11 for route modules) and never open `kit.session`, `tenancy.tenant_session` or
  `require_principal`; a tooling test holds it. B5's open issue on `require_principal` stays B5's.
- **DEC-12** Errors: a refused or failed call is a tool result marked as an error, carrying the
  problem body REST would answer, built and logged by one function both surfaces call (design
  D-8); an unknown or switched-off tool is a protocol error (-32602); an error REST does not map is
  the SDK's sanitised -32603, logged once. Authentication failures are HTTP 401 at the edge, before
  MCP. Rejected: an error vocabulary of MCP's own (an assistant would read two).

## Rabbit-holes

- **A work handle across calls** (F-P4-002, the target's `WorkHandle`): DEC-8, a todo.
- **Per-class tools or per-class output schemas.** Generic tools with a `describe_class` tool are
  enough for S7 (DEC-5); per-class tools are a todo if assistants choose badly.
- **Elicitation and confirmation handles** (DEC-6): the client's human in the loop confirms.
- **Comments, threads, assignees, files and dumps as tools.** B6 serves them over REST; as tools
  they are a todo, one group each, when a story needs them (R-0021).
- **OAuth scopes per tool group.** The policy and the ceiling decide (DEC-2); scopes are a todo if
  an identity provider needs them to limit consent.
- **The authorization server.** Client registration, consent and token issuance are the identity
  provider's; the toolkit only verifies.

## No-gos

- No access decision in MCP code; no `kit.session`, unguarded `tenant_session` or
  `require_principal` for a caller (DEC-4, DEC-11).
- No MCP call with the user's full rights: always an agent with a ceiling (DEC-3).
- No change to a REST route, status, header or OpenAPI text for a caller without an agent. For a
  caller with an agent, a REST move without `modify` in its ceiling now answers 403 (TC-3.2-14).
  No public name changes other than the new `install_mcp`, `AccessPolicy.require_ceiling`,
  `JwksTokenVerifier.audience` and `kit.declined_moves`.
- No stored data migration; existing activities stay as they are (the new slot is optional).
- No state across calls, no protocol session, no elicitation (DEC-6, DEC-8).
- No commit-time SHACL guard (DEC-10).
- No `mcp` import outside the toolkit's MCP modules; no `mcp` in the base dependencies.
- No consumer terms in package code, tests or pages.

## Dependencies and position

Eighth in the backlog's order, after B7. Merged on `develop` before each stage:

- **Stage 1:** B4 (`split-the-session`) delivered, which B5 builds on (its commit module calls
  `provenance.completed`, edited in stage 3); B5 (`enforcement-in-the-core`) every stage (`AccessPolicy`, `ScopeGuard`,
  `CallerGuard`, `kit.checked_session`, `caller_session`, `guard`, `caller_of`, `Authorised.agent`,
  `VerifiedCaller.agent`, the policy file's `agents`); B6 (`split-the-api-kit`) stage 2 (the kit's
  parts: B8 calls the kit's public delegates, never a part module, so B6's later stages do not
  block it).
- **Stages 2 and 3:** the stage before.
- B10's generator contract is not needed: the tools' schemas come from generated Pydantic classes
  and the existing component schemas.

B9 (gated SPARQL, GraphQL) is the next surface on the same point; B17 carries this change's
how-to into the client-side docs.

---

## What Changes

- New optional extra `mcp` in `pyproject.toml` (`mcp`, pinned); `uv.lock`.
- New modules `rdf_persistence/api/entrypoints/mcp_edge.py`, `mcp_catalogue.py`, `mcp_calls.py`,
  `mcp_server.py` (`install_mcp`); `install_mcp` joins the root package's public names.
- `ToolkitSettings` gains a group `mcp` (`McpSettings`, design D-2); new generated classes for
  the tools' arguments and results and for the protected-resource metadata in
  `rp_api_entrypoints.yaml` (design D-3).
- `problems.py`: the error-to-problem mapping and its logging move out of
  `install_problem_handlers` into one public function both surfaces call (design D-8; REST's
  answers unchanged). The kit keeps `declined_moves`; `Tenancy.visible_tenants` takes B5's policy,
  so an agent's ceiling applies to the tenant listing.
- B5's `AccessPolicy` gains `require_ceiling`; `Transitions.transition` calls it, so a move by a
  service agent needs `modify` (and `annotate` with a comment) in the agent's ceiling, over every
  surface. Only agent callers, new with B5, are affected. `JwksTokenVerifier` gains a public
  `audience` property.
- `.importlinter`: `mcp` only in the MCP modules; the MCP modules reach only the kit,
  `api/services` and `problems`.
- B5's `ScopeGuard` gains `agent`; `CallerGuard.agent` returns the caller's agent;
  `provenance.completed` takes `agent`; `Activity` gains `service_agent`; `activity_triples`
  writes the agent's association and delegation.
- Docs: a new how-to answering "How do I let a user's assistant use my service over MCP?"
  (`howto/mcp.adoc`), the agents section of `howto/access.adoc`, `howto/settings.adoc`, the
  surface in `architecture/access-control.adoc`; `questions.adoc`.

## Capabilities

### New Capabilities

- `rp-mcp-surface`: the MCP endpoint, its authentication, its tools, groups and errors.

### Modified Capabilities

- `rp-messages`: ADDED "A commit made through a service agent names the agent".

## Impact

`pyproject.toml`, `uv.lock`; `rdf_persistence/api/entrypoints/` (four new modules; `problems.py`,
`service.py` and the kit's constructor edited), `rdf_persistence/tenancy/services/tenancy.py`
(`visible_tenants`), `rdf_persistence/collaboration/services/transitions.py`, B5's
`access/services/policy.py`, `access/adapters/jwks.py` (`audience`),
`rdf_persistence/__init__.py` and the public-name lists; `rdf_persistence/model/technical/api/`
`rp_api_entrypoints.yaml` and `rp_api_settings.yaml`, `rdf_persistence/model/rp_provenance.yaml`
with their generated code; B5's `persistence/services/scope_guard.py` and
`access/services/guard.py`; `provenance/services/provenance.py` and B4's commit module; `.importlinter`;
new tests in `tests/unit/api/`, `tests/unit/provenance/`, `tests/feature/`, `tests/manual/`;
`tests/audit/scenario-map.csv`; `docs/modules/ROOT/pages/howto/mcp.adoc` (new),
`howto/access.adoc`, `howto/settings.adoc`, `architecture/access-control.adoc`, `questions.adoc`;
`CHANGELOG.md`. The first
consumer: nothing changes unless it calls `install_mcp`; then it adds the extra, a verifier for the
MCP audience, the agent's ceiling to its policy file and the identity provider's client set-up.
