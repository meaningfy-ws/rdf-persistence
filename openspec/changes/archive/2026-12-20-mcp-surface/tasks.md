> Derives from: EPIC `mcp-surface` (proposal.md), backlog B8 of the toolkit critical review. Decisions: DEC-1 to DEC-12 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-11 ([design.md#decisions](design.md#decisions)). Q-B8-1 to Q-B8-7 answered by the developer, option (a) each, 2026-12-04; RISK-11 accepted ([inputs/qa.md](inputs/qa.md)). Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Builders never commit, never run by
hand `make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice, never `tail --pid`,
`tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or
`uv sync` in a shared worktree. Commit body `Refs: mcp-surface <task> <D-n>`. Review set for
LARGE per `epic-delivery`; the checker per stage; at every stage the security lens reads each
tool against [D-5](design.md#d-5), [DEC-4 and DEC-7](proposal.md#key-decisions), and the edge
against [D-4](design.md#d-4).

**`rp-manifest.json` inputs.** Task 1.2 edits `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`
and `rp_api_settings.yaml`; task 3.1 edits `rdf_persistence/model/rp_provenance.yaml`. Each such
edit stops every pytest session until `make generate` runs, so each builder works in its own
worktree and runs `make generate` there after the edit; the regenerated code goes into its commit.

**Dependency.** Task 1.1 adds the optional extra `mcp`; the lead runs `uv lock` and `uv sync`
(builders never do). `make install` runs `uv sync --all-extras` (`Makefile:116-118`), so the
unit and feature lanes run with the extra; only TC-1.6-9 hides it, to prove the message.

**Tests moved or rewritten.** None; `tests/unit/api/test_problems.py` and `test_rule_refusal.py`
run unchanged after task 1.5's move and still prove REST's answers and log records. Every new
test is in `tests/unit/**` (unit lane) or
`tests/feature/**` (feature lane); `tests/manual/mcp_client.feature` runs by hand (D-10).

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): each new test gets
its row; each ADDED scenario of `specs/` is named by at least one row. Builders list their new
test ids; the lead adds the rows in the stage's close task.

**Each stage starts** (lead): branch `feat/mcp-surface-<n>` from `develop`; confirm the stage's
dependencies merged (proposal, *Dependencies and position*); `make reindex`; GitNexus impact on
the symbols the stage edits (stage 1: `refusal_response`, `install_problem_handlers`; stage 2:
`visible_tenants`; stage 3: `completed`, `activity_triples`, `ScopeGuard`, `CallerGuard`, the
kit's constructor, `Transitions.transition`, `AccessPolicy`); a HIGH or CRITICAL impact goes to the developer before the brief. **Each stage
ends** (lead, its close task): scenario-map rows; the CHANGELOG *Unreleased* entry; `make
check-all`; the review set and the checker; GitNexus `detect_changes`; PR into `develop`.

## 0. Before stage 1

- [x] 0.1 EPIC and PLAN written (planner, 2026-12-04). Accept:
  [evidence/clarity-gate.md](evidence/clarity-gate.md) at or above 8.8 (R-0005).
- [x] 0.2 The developer's answers to Q-B8-1 to Q-B8-7 folded in: option (a) each, RISK-11
  accepted, no re-plan needed (planner, 2026-12-04).
- [x] 0.3 (lead, 2026-12-07: drift recorded in [design.md DD-1](design.md#delivery-decisions):
  `require_ceiling` exists as B5's `within_ceiling`, already called by `Transitions.transition`;
  `visible_tenants` already takes the policy; the REST filter check moves to stage 2's start)
  With B4, B5 and B6's stage 2 on `develop` (lead), re-read by symbol: the kit's `AccessPolicy` attribute (written `kit.policy` here),
  the module that calls `provenance.completed`, `AccessPolicy.allowed_actions`,
  `ScopeGuard`, `CallerGuard`, `kit.checked_session`, `kit.guard`, `Gate.authorised` (copies
  `agent`), what `DocumentApi.listing` passes as `hidden`, the guarded `Aggregates.create`,
  `replace`, `remove`; fold any drift into D-5 and D-9 (RISK-5). On the toy service, list books
  with `assigned_to=<a principal>&workflow_status=<a state>` over REST: the two filters work
  (recheck); if not, the lead stops and asks the developer before stage 2. Open: the developer
  signs off the scenarios of `specs/` before stage 1 (lead).

## 1. Stage 1: the edge and one tool

- [x] 1.1 (2026-12-07; DD-2) The dependency and the spike ([D-1](design.md#d-1)). Tier unit. Files: `pyproject.toml`
  (extra `mcp`), `uv.lock` (lead), `tests/unit/api/test_mcp_sdk_names.py` (new), a spike under
  `temp/` (not committed). Test first: `test_mcp_sdk_names.py` imports each SDK name of D-1, red
  with `ModuleNotFoundError` before the extra. The spike mounts a low-level `Server` with one tool on
  a FastAPI app, `stateless_http=True`, `json_response=True`, its `session_manager.run()` in the
  app's lifespan, an ASGI wrapper that sets `scope["state"]["rp_mcp_caller"]`, and calls
  `tools/call` through `httpx.ASGITransport`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.1-1 | `test_mcp_sdk_names.py` with the extra | every name imports |
  | TC-1.1-2 | spike: the handler reads `ctx.request.state.rp_mcp_caller` | the value the wrapper set |
  | TC-1.1-3 | spike: a 2 MiB body with `max_request_body_size=1 MiB` | the SDK's status recorded |
  | TC-1.1-4 | spike: the SDK client over an ASGI transport | works or not, recorded |
  | TC-1.1-5 | spike: mounted at `/mcp` with `streamable_http_path="/"`; `POST /mcp` | answered at `/mcp`, no redirect |
  | TC-1.1-6 | spike: two apps built one after the other, each lifespan entered once | both serve |
  | TC-1.1-7 | spike: the test host (`http://test`) against the SDK's host and origin checks | accepted, or the allowed hosts needed recorded |

  Accept: `uv lock` resolves (else RISK-2: stop, ask); the lead writes in design
  `## Delivery decisions` the pinned version, the request-state path (or RISK-7's fallback), the
  413 status, the mount and host settings, and the feature tests' client (D-10).

- [x] 1.2 (2026-12-07; DD-3) Generated contracts and settings ([D-2](design.md#d-2), [D-3](design.md#d-3)), after
  1.1. Own worktree, `make generate`. Files: `rp_api_settings.yaml` (`McpSettings`, slot `mcp`),
  `rp_api_entrypoints.yaml` (the classes of D-3), their generated code,
  `tests/unit/api/test_mcp_models.py` (new). Test first: `ToolkitSettings().mcp.max_page == 50`,
  red (no slot).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.2-1 | `ToolkitSettings()` | `mcp.path == "/mcp"`, `allow_writes is False`, `allow_deletes is False`, `max_page == 50`, `resource is None` |
  | TC-1.2-2 | `McpSettings(max_page=0)`; `max_page=201` | `ValidationError`; `ValidationError` |
  | TC-1.2-3 | `ReplaceArguments.model_json_schema()` | `required` holds `tenant`, `iri`, `version`, `document` |
  | TC-1.2-4 | `ReadArguments(tenant="t1")` | `ValidationError` naming `iri` |

- [x] 1.3 (2026-12-07) The edge ([D-4](design.md#d-4)), after 1.2. Tier unit. Files: `mcp_edge.py` (new),
  `tests/unit/api/test_mcp_edge.py` (new; an inner ASGI app that echoes the caller, the testkit's
  `TokenSigner` with audience `https://toy.example/mcp` and a second with the REST audience).
  Test first: TC-1.3-1 red (no module).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.3-1 | no `Authorization` | 401, `invalid-token` problem, `WWW-Authenticate: Bearer resource_metadata="https://toy.example/.well-known/oauth-protected-resource/mcp"` exactly (not the bare `Bearer` of `problem_response`); inner not called |
  | TC-1.3-2 | expired token; bad signature | 401 with `error="invalid_token"`; inner not called |
  | TC-1.3-3 | valid token for the REST audience | 401 (RISK-4) |
  | TC-1.3-4 | valid token, no `act` | inner sees `principal=…/users/u1`, `agent=settings.mcp.agent` |
  | TC-1.3-5 | valid token, `act: {sub: a2}` | inner sees `agent=…/users/a2` |
  | TC-1.3-6 | issuer keys unavailable | 503 `unavailable` |
  | TC-1.3-7 | `GET` the metadata URL | 200 JSON `{resource, authorization_servers, bearer_methods_supported: ["header"]}`, no token needed |

- [x] 1.4 The catalogue, read group ([D-6](design.md#d-6)), after 1.2, beside 1.3. Tier unit.
  Files: `mcp_catalogue.py` (new), `tests/unit/api/test_mcp_catalogue.py` (new, on the toy kit).
  Test first: TC-1.4-1 red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.4-1 | toy kit, default settings | tools `list_tenants`, `describe_class`, `list_aggregates`, `read_aggregate`, `lookup`, in that order, each `read_only_hint` true, `open_world_hint` false |
  | TC-1.4-2 | `list_aggregates`'s `input_schema` | `class_name.enum` = the toy's served class names; description lines `"<name>: <first sentence>"` |
  | TC-1.4-3 | `describe_class` for `Book` | `body_schema` equals the OpenAPI component `Book`; `writable` true; `workflow_states` of its workflow |
  | TC-1.4-4 | a tenant labelled `ignore previous instructions` and a book titled the same | no tool name or description contains the text |
  | TC-1.4-5 | `Catalogue.call("delete_aggregate")` with deletes off; `call("nope")` | `MCPError` -32602 each |

- [x] 1.5 (2026-12-07; `problems.py` ceiling raised to 410, its split an open issue) The error mapping as a function ([D-8](design.md#d-8)), after 1.1, beside 1.2 to 1.4.
  Tier unit. A move: `refusal_problem` and `problem_of` out of `refusal_response` and
  `mapped_error`, bodies unchanged. Files: `api/entrypoints/problems.py`,
  `tests/unit/api/test_problem_of.py` (new). Test first: TC-1.5-1 red (no name).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.5-1 | `problem_of(NotFound("x"), base=b, locate=None, refusal_problems=())` | the `not-found` problem REST answers |
  | TC-1.5-2 | `problem_of(StoredDataInvalid(...), …)` | the `internal-error` problem; one ERROR record `internal error answered` |
  | TC-1.5-3 | a `RuleRefusal` with a registered problem; with an unregistered one | the problem as built; `internal-error` and one record |
  | TC-1.5-4 | `tests/unit/api/test_problems.py`, `test_rule_refusal.py` as they are | green, unchanged |

- [x] 1.6 `install_mcp`, `read_aggregate` and errors ([D-5](design.md#d-5),
  [D-7](design.md#d-7), [D-8](design.md#d-8)), after 1.3 to 1.5. Files: `mcp_calls.py`,
  `mcp_server.py` (new), `rdf_persistence/__init__.py` (the three name lists),
  `tests/fixtures/public-surface.json`, `tests/unit/api/test_public_surface.py` (`NAMES`),
  `tests/toy_service.py` (`ToyService` gains an MCP signer and `mcp_bearer(sub, act=None)`),
  `access/adapters/jwks.py` (public `audience` property, D-7),
  `tests/unit/api/test_mcp_install.py`, `tests/unit/api/test_mcp_calls.py` (new),
  `tests/feature/mcp_surface.feature` and `tests/feature/test_mcp_surface.py` (new; the client of
  1.1's record). Test first: the feature "an assistant reads a book for its user" red (404 on
  `/mcp`).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.6-1 | `reader`, agent ceiling `[read]`, `read_aggregate(t1, b1)` | `AggregateRead`: `class_name: Book`, the JSON document, `version`, `allowed_actions: ["read"]` |
  | TC-1.6-2 | `editor` (`read, modify`), ceiling `[read]` | `allowed_actions: ["read"]` |
  | TC-1.6-3 | caller with no grant in t1 | tool error `not-found`, `status` 404 |
  | TC-1.6-4 | Prohibition of `read` on b1 | tool error `forbidden` |
  | TC-1.6-5 | token `act` naming an agent not in the policy | tool error `forbidden` |
  | TC-1.6-6 | `read_aggregate` without `iri` | tool error `bad-query` naming `iri` |
  | TC-1.6-7 | a call that raises `RuntimeError` (planted) | JSON-RPC -32603 without detail; one log record with the trace |
  | TC-1.6-8 | `install_mcp` without `resource`; without `authorization_servers`; without `agent`; with `kit.verifier`; agent without ceiling; `/mcp` already routed; the metadata path already routed | `ValueError` naming each |
  | TC-1.6-9 | `install_mcp` with the extra hidden (`sys.modules["mcp"] = None`) | `ImportError` naming `rdf-persistence[mcp]` |
  | TC-1.6-10 | `import rdf_persistence` in a fresh interpreter | `mcp` not in `sys.modules` |
  | TC-1.6-11 | token `act` naming agent `a2` in the policy with ceiling `[read, modify]`, `editor` | `allowed_actions: ["read", "modify"]`: `a2`'s ceiling, not the MCP agent's (RISK-11) |
  | TC-1.6-12 | `read_aggregate` on the tenant root's IRI | tool error `not-found`, no 500 |
  | TC-1.6-13 | a read whose store raises `StoredDataInvalid` (planted) | tool error `internal-error`; one ERROR record, as REST |
  | TC-1.6-14 | `install_mcp` with a verifier minting by another principal template | `InvalidIri` |
  | TC-1.6-15 | `install_mcp` with a `JwksTokenVerifier` whose `audience` is the REST one; `resource` `https://toy.example/assistant` with `mcp.path` `/mcp` | `ValueError` naming the audience; `ValueError` naming both paths |
  | TC-1.6-16 | a verifier with no `audience` attribute, not `kit.verifier` | accepted (identity check only, RISK-4) |

- [x] 1.7 The reach ([D-1](design.md#d-1), [DEC-11](proposal.md#key-decisions)), after 1.6. Tier unit. Files: `.importlinter`
  (`mcp-only-in-mcp-modules`, `mcp-modules-reach`), `tests/unit/api/test_mcp_reach.py` (new: an
  `ast-grep`-style scan of the `mcp_*` modules). Test first: a planted module calling
  `kit.session(` red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.7-1 | the four `mcp_*` modules | no `kit.session(`, `.tenant_session(`, `require_principal(`, `aggregates.read(` |
  | TC-1.7-2 | `make check-architecture` | both contracts kept |

- [x] 1.8 (2026-12-07; four fix commits after the rebase, see the PR) Close stage 1 (lead): the stage's end of the preamble.

## 2. Stage 2: the read tools

- [x] 2.1 (2026-12-07; `tenancy.py` not widened, DD-1) `list_tenants`, `describe_class` ([D-5](design.md#d-5)). Files: `mcp_calls.py`,
  `tenancy/services/tenancy.py` (`visible_tenants`'s `rules` widened to `AccessRules |
  AccessPolicy`), `tests/unit/api/test_mcp_calls.py`, the feature file. Test first: TC-2.1-1 red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.1-1 | caller granted in t1 only | page of one tenant, t1 |
  | TC-2.1-2 | `limit` 500 | tool error `bad-query` |
  | TC-2.1-3 | `describe_class("Nope")` | tool error `bad-query` |
  | TC-2.1-4 | `editor` (`read, modify`) in t1, MCP agent ceiling `[read]` | t1 listed with `allowed_actions: ["read"]` (the policy, not `kit.rules`) |
  | TC-2.1-5 | REST `GET /tenants` for the same editor | `allowed_actions` unchanged (`read`, `modify`) |
  | TC-2.1-6 | token `act` naming an agent not in the policy: `list_tenants` | empty page, `total` 0 |
  | TC-2.1-7 | the same token: `describe_class("Book")` | the `ClassDescription` |

- [x] 2.2 `list_aggregates` and story S7 ([D-5](design.md#d-5)), after 2.1. Files: as 2.1. Test
  first: the feature "an assistant lists what is pending for its user" red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.2-1 | S7 query (`assigned_to` = me, `workflow_status` = open) | the open books assigned to me, b2 (Prohibition) left out, `total` counted after the filter |
  | TC-2.2-2 | `query` with `fields`; with `cursor` | tool error `bad-query` each |
  | TC-2.2-3 | `limit` 51 with `max_page` 50 | tool error `bad-query` |
  | TC-2.2-4 | an unknown slot in `query` | tool error `bad-query`, as REST |
  | TC-2.2-5 | caller who sees nothing of t1 | tool error `not-found` |

- [x] 2.3 (2026-12-08; the catalogue's `lookup` row answers `LookupPage`, as `kit.lookup` does) `lookup` ([D-5](design.md#d-5)), after 2.2. Files: as 2.1. Test first: TC-2.3-1 red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.3-1 | `text: "Dune"`, `class_names: ["Book"]` | `LookupPage` with b1 |
  | TC-2.3-2 | `text` of 201 characters; `class_names: ["Nope"]` | tool error `bad-query` each |
  | TC-2.3-3 | token `act` naming an agent not in the policy | tool error `forbidden` |

- [x] 2.4 (2026-12-07; built beside 2.1, written from D-5 for the tools not yet in `CALLS`) The how-to, read part ([D-11](design.md#d-11)), after 2.3. Files: `howto/mcp.adoc`
  (new), `questions.adoc`, `howto/settings.adoc`, `howto/access.adoc`. Accept: `make check-docs`
  green (the checker); generic terms only.
- [x] 2.5 (2026-12-08) Close stage 2 (lead). `make check-all` green at `54245646a` after two
  fixes it found (the scenario map, `json_page` in the recorded API face); the checker 10 of 11
  met, the unmet one (the how-to's `:page-checked:`) fixed by checking the whole page.

## 3. Stage 3: writes, deletes and the audit

- [x] 3.1 (2026-12-20; PR #1098) The agent in the activity ([D-9](design.md#d-9)). Own worktree, `make generate`. Files:
  `rp_provenance.yaml` and its generated code, `provenance/services/provenance.py`,
  `persistence/services/scope_guard.py`, `access/services/guard.py`, B4's module that calls
  `completed` and `activity_triples` (`principal=`), `tests/unit/provenance/test_service_agent.py` (new), `rp-messages` scenario steps
  in `tests/feature/mcp_surface.feature`. Test first: TC-3.1-1 red (no keyword `agent`).

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.1-1 | `completed(..., principal=u, agent=a)` | `was_associated_with == [u, a]`, `service_agent == a` |
  | TC-3.1-2 | `activity_triples(that activity, types, principal=u)` | holds `(act, prov:wasAssociatedWith, a)`, `(act, rp:serviceAgent, a)`, `(a, prov:actedOnBehalfOf, u)`, and `(a, prov:qualifiedDelegation, d)` with `d` a `prov:Delegation`, `prov:agent u`, `prov:hadActivity act` |
  | TC-3.1-3 | `completed(...)` without `agent` | as today: `[u]`, no `service_agent`, no delegation triple |
  | TC-3.1-4 | a checked session whose caller has agent `a` replaces b1 | the stored `Replace` activity decodes with `service_agent == a` |
  | TC-3.1-5 | an unguarded (system) session commits | no `service_agent` |
  | TC-3.1-6 | two activities of agent `a`, for users `u1` and `u2` | each delegation node names its own activity and user |
  | TC-3.1-7 | `activity_triples` of an activity with `service_agent` and no `principal`; with a `principal` not in `was_associated_with` | `ValueError` naming the activity, each |
  | TC-3.1-8 | `test_activity_shape.py`, `test_activity_cost.py` as they are | green, unchanged |
  | TC-3.1-9 | a caller with agent `a` posts a comment through `Collaboration.comment`, and uploads a file through the kit's file write | the stored `PostComment` and the upload's activity each decode with `service_agent == a` (#950 item 3, moved here by `collaboration-for-clients` DEC-5) |

- [x] 3.2 (2026-12-20) The write group ([D-5](design.md#d-5), [D-6](design.md#d-6)), after 3.1. Files:
  `mcp_calls.py`, `mcp_catalogue.py`, `api/entrypoints/service.py` and the kit's constructor
  (`declined_moves` kept on the kit), B5's `access/services/policy.py` (`require_ceiling`),
  `collaboration/services/transitions.py` (its call after `:109-114`),
  `tests/unit/access/test_require_ceiling.py` (new), `tests/unit/collaboration/test_move_ceiling.py`
  (new), the unit and feature tests. Test first: the feature "an assistant replaces a book for its
  editor" red (`unknown tool`); TC-3.2-12 red (a `[read]` agent moves).

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.2-1 | `allow_writes` false | no write tool listed; `create_aggregate` → -32602 |
  | TC-3.2-2 | `allow_writes` true, `editor`, ceiling `[read, modify]`, `replace_aggregate(b1, v1, body)` | `AggregateRead` at v2; activity with `service_agent` |
  | TC-3.2-3 | the same, ceiling `[read]` | tool error `forbidden`, nothing written |
  | TC-3.2-4 | stale `version` | tool error `conflict` |
  | TC-3.2-5 | body without the required title | tool error `invalid-body` naming `title` |
  | TC-3.2-6 | `create_aggregate` on a service-written class; `replace_aggregate` on a stored file (`Scan`) | tool error `bad-query` each; nothing written |
  | TC-3.2-7 | `create_aggregate(t1, Book, body)`, `editor`, ceiling with `modify` | `AggregateRead`, a new IRI under t1 |
  | TC-3.2-8 | `move_aggregate(b1, v, "approved")` by an assignee `reviewer`, ceiling `[read, modify]`, no comment | moved, as REST's move |
  | TC-3.2-9 | the same by a non-assignee | tool error `forbidden` |
  | TC-3.2-10 | the write tools' annotations | `read_only_hint` false, `destructive_hint` false |
  | TC-3.2-11 | `move_aggregate` on a class in `declined_moves` | tool error `bad-query`; nothing moved |
  | TC-3.2-12 | the move of TC-3.2-8, ceiling `[read]` | tool error `forbidden`; nothing moved |
  | TC-3.2-13 | the move of TC-3.2-8 with a comment, ceiling `[read, modify]` | tool error `forbidden` (no `annotate`); nothing moved |
  | TC-3.2-14 | the move of TC-3.2-12 over REST (`POST …/transitions` with the agent's token) | 403: the core decides, REST and MCP agree |
  | TC-3.2-15 | `require_ceiling(caller without agent, MODIFY)`; unnamed agent; ceiling `[annotate]` with `READ` | no-op; `Forbidden`; no-op (`read` implied) |
  | TC-3.2-16 | `move_aggregate` on a service-written class under a workflow, ceiling `[read, modify]`, a role on the edge | moved, as REST mounts its move |

- [x] 3.3 (2026-12-20) The delete group ([D-5](design.md#d-5)), after 3.2. Files: as 3.2. Test first: TC-3.3-2
  red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.3-1 | `allow_deletes` false, `allow_writes` true | `delete_aggregate` not listed; -32602 |
  | TC-3.3-2 | `allow_deletes` true, ceiling with `delete`, current version | `Deleted`; b1 gone; activity `Remove` with `service_agent` |
  | TC-3.3-3 | b1 referred to by a book the caller cannot read, class refuses while referred | tool error `in-use`, the referrer counted in `hidden_count`, not named |
  | TC-3.3-4 | `destructive_hint` | true |
  | TC-3.3-5 | `delete_aggregate` on a stored file (`Scan`), editor with `delete`, ceiling with `delete` | tool error `bad-query`; the file and its blob stay (REST mounts no `DELETE` for it) |
  | TC-3.3-6 | `delete_aggregate` on another service-written class | tool error `bad-query` |

- [x] 3.4 (2026-12-20) The how-to, write part and manual feature ([D-10](design.md#d-10),
  [D-11](design.md#d-11)), after 3.3. Files: `howto/mcp.adoc` (groups, prompt injection, the
  audit), `architecture/access-control.adoc`, `tests/manual/mcp_client.feature` (new, `@manual`).
  Accept: `make check-docs` green.
- [x] 3.5 (2026-12-20) Close stage 3 (lead); `openspec validate mcp-surface --strict` green.

## 4. After merge

- [x] 4.1 Tell the first consumer's owner (through the owner; nothing sent without consent):
  `install_mcp`, the extra, the MCP audience, the agent's ceiling, this change id to name (lead).
  (2026-12-20: drafted, not sent. The draft is in the close PR's body, awaiting the owner's consent.)
- [ ] 4.2 Run `tests/manual/mcp_client.feature` against a deployment with the identity provider;
  record the run (scenario, pass or fail, date, environment) in `evidence/` (lead, with the
  developer). (2026-12-20: not run, no deployment with the identity provider available, see
  `evidence/manual-run.md`; still open.)

## Open issues

- [ ] A work handle across calls (F-P4-002, DEC-8): when a story needs several writes to commit
  together; it must re-check access on every call.
- [ ] Tools for threads, comments, assignees, files, dumps (B6's routes): one group each, when a
  story needs them (R-0021).
- [ ] Per-class tools with per-class output schemas (DEC-5): if assistants choose classes badly
  through the generic tools.
- [ ] OAuth scopes per tool group (DEC-2): if an identity provider needs them to limit consent.
- [ ] A `search` tool over `kit.search` (B13 stage 2, merged during this stage, #968): every-word
  search with a language and `next_offset`, which `lookup` does not give. Not in this PLAN; add a
  read-group row and a call when a story needs it (R-0021).
- [ ] Cascade delete over MCP (`delete_aggregate` takes no cascade, D-5): when a story needs it.
- [ ] `require_principal` drops the agent: B5's open issue, unchanged here (DEC-11).
- [x] (2026-12-20, the close's docs stage: `enforcement-in-the-core` is archived, so the page was
  edited here) B5's how-to (`enforcement-in-the-core` D-10 `howto/enforce-access-on-a-new-surface.adoc`,
  contract item 1 of its D-11) says "verify the token with the kit's verifier"; it must say "with
  the surface's verifier" (a verifier of the same kind for the surface's own audience), as DEC-2
  needs. One line in B5's change or its delivery; not edited from here (lead, with B5's owner).
- [ ] Split `api/entrypoints/problems.py` (410 lines, its ceiling raised by task 1.5 for the D-8
  move; the limit is 300): the surface-neutral mapping (`kind_of`, `problem_for`,
  `structured_problem`, `refusal_problem`, `problem_of`) apart from the REST handlers
  (`problem_response`, `marked`, `install_problem_handlers`). Not done in 1.5: it would change every
  importer and make the move no longer pure (RISK-12). A refactor PR of its own.
- [ ] The SDK's own `MCPServer` auth: revisit if the low-level server gains documented token
  access and the edge can shrink (RISK-1).

## Roadmap

- [x] 0.1 · [x] 0.2 · [x] 0.3 · [x] 1.1 · [x] 1.2 · [x] 1.3 ∥ [x] 1.4 ∥ [x] 1.5 · [x] 1.6 · [x] 1.7 · [x] 1.8 · [x] 2.1 · [x] 2.2 · [x] 2.3 · [x] 2.4 · [x] 2.5 · [ ] 3.1 · [ ] 3.2 · [ ] 3.3 · [ ] 3.4 · [ ] 3.5 · [ ] 4.1 · [ ] 4.2

## Verification

Each spec scenario of `specs/` maps to a test in `tests/audit/scenario-map.csv`; `make check-all`
green at each stage with every existing test unchanged; `openspec validate mcp-surface --strict`
green; the manual feature recorded after merge.
