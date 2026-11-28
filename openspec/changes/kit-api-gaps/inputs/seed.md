# Seeds of `kit-api-gaps` (secondary, never groomed)

The EPIC (`../proposal.md`) is the shaped truth; this file keeps what it was shaped from.
Shaped on 2026-11-28 by the planner in subagent mode (no developer in the loop): the open
questions below went back to the lead as one round; the EPIC carries them as provisional `DEC-`s.

## The issues

### rdf-persistence#410: ServiceKit without the privileged identity (background workers)

A background worker that writes as members cannot build a `ServiceKit` without the privileged
identity adapter. `ServiceKit(identity=...)` is required; `Identity` covers find, list, disable,
enable and global-role grants; the top level exports only `ZitadelIdentity`, which needs a service
token with user-management roles. Expected: either `identity` is optional (absent: the kit refuses
identity operations with a named error), or a public read-only / null identity is exported.
Acceptance: GIVEN a kit built without an identity, WHEN a unit of work commits as a member, THEN it
succeeds. GIVEN the same kit, WHEN an identity operation is called, THEN it raises a named error.
Impact: MWB2 (v2-04-source-intake, F-3, D-22): the Hatchet import worker holds
`ZITADEL_SERVICE_TOKEN`.

### rdf-persistence#414: authorise a further aggregate by IRI under the same caller

A service acting on several aggregates in one request (a batch moving each member) can check each
by IRI with `kit.rules.may(caller, access, iri, action)`, but has no public way to get an
`Authorised` for it. `kit.require_aggregate` takes a route path and an aggregate id (the consumer
would have to cut the IRI into an id, against its rule that IRI segments are never parsed); the
toolkit's builder of `Authorised` is not exported. Consumer handling today:
`checked.model_copy(update={"checked_target": iri})`. Expected: `kit.authorise(checked, iri,
action) -> Authorised`, refusing as `require_aggregate` does (Prohibitions included). Acceptance:
GIVEN an `Authorised` for a tenant or an aggregate, and the IRI of another aggregate of the tenant,
WHEN the consumer authorises READ on that IRI, THEN it gets an `Authorised` whose `checked_target`
is that IRI, or the refusal `require_aggregate` would give, with no route id involved.

### rdf-persistence#477: a write rule cannot reach the kit's Workflows

A rule that needs its aggregate's `Workflow` has no way to receive the one the kit builds from
`workflows=[...]`: the rule is registered before the kit exists, and neither the rule signature
`(old, new, who, reader)` nor the reader exposes the kit's `Workflows`. The consumer builds a second
`Workflows.from_files(files, load_schema(schema), access)`: schema and workflow files parsed twice
(also in every worker kit); the two copies could drift. Ask, one of: the reader exposes
`workflow_for(cls)`; `aggregate_rules` accepts a factory `(kit) -> rule`; `ServiceKit` takes a
pre-built `Workflows`.

## What was read

- `AGENTS.md`, the common planner brief, the lead's prompt (leaning for #477: a pre-built
  `Workflows`).
- `rdf_persistence/api/entrypoints/kit.py` (`ServiceKit.__init__`, `require`, `require_aggregate`,
  `collaboration`), `api/entrypoints/auth.py` (`Gate.check`, `Gate.authorised`, the one builder of
  `Authorised`), `api/entrypoints/service.py` (`install_service`), `api/entrypoints/problems.py`
  (`ERROR_KINDS`: `StoreNotWired` → internal error, `IdentityUnavailable` → unavailable).
- `access/services/identity.py` (the `Identity` port), `access/services/access.py`
  (`AccessRules.require`, `may`, `_scope`), `core/domain/exceptions.py`.
- `collaboration/services/workflows.py` (`Workflows.__init__`, `from_files`, `for_class`; the rules
  are used only to check role names at construction, the view only to map classes),
  `collaboration/services/aggregate_validators.py` (`aggregate_rules`, `AggregateReader`),
  `schema/services/schema.py` (`load_schema`, `service_view`, which is cached per file content).
- `rdf_persistence/__init__.py` (exports), `.importlinter` (layers), `testkit/fakes.py`
  (`FakeIdentity`, `FakeAggregateReader`), `tests/unit/package/test_public_api.py`.
- Specs: `rp-identity`, `rp-service-api` (the consumer-API requirements), `rp-workflow`, `rp-access`.
- Archived changes as models: `consumer-write-rules`, `write-rules-followups`,
  `langstring-followups`.
- MWB2 (read only): `mwb2/bootstrap.py` (`_kit_rules`, `build_kit`, `_adapters`, `create_worker`),
  `mwb2/services/review.py` (`_move_members`, the `model_copy` workaround),
  `mwb2/entrypoints/accounts.py` (the one consumer of `kit.identity`),
  `openspec/changes/v2-06-cm-review/design.md` T-2, `mwb2-requirements-v2/roadmap.md`.

## Findings from the code

- F-1: the toolkit itself never calls an `Identity` method. `ServiceKit` only stores it as
  `kit.identity`; only a consumer's own routes use it (MWB2: the accounts routes). Making it
  optional touches no toolkit route.
- F-2: `Gate.authorised` is the one place an `Authorised` is built; `AccessRules.require` already
  refuses as `require_aggregate` does (NotFound outside the tenant or for nothing visible,
  Forbidden for a Prohibition or a missing permission). `kit.authorise` is a thin public door to
  the two.
- F-3: `Workflows` uses the `AccessRules` only to check role names and the `SchemaView` only to map
  classes to workflows, both at construction. A pre-built `Workflows` can be re-checked against the
  kit's own view and rules without reading a file.
- F-4: `service_view(schema)` is cached by file content, and the kit uses it; a consumer that builds
  its `Workflows` over `service_view(schema)` parses the schema once in all. It is not exported
  today (`load_schema` is).
- F-5: `Authorised` from `require_application` has the application IRI as its tenant; authorising an
  aggregate under it is not something #414 asks for.

## Open questions (sent to the lead as one round; provisional answers in the EPIC)

- Q-1 (#410): optional `identity` with a null default, or only an exported null identity the
  consumer passes? Recommended: optional, defaulting to `NoIdentity()`, also exported.
- Q-2 (#414): does `kit.authorise` reuse the access loaded with `checked`, or reload it from the
  store? Recommended: reuse (synchronous, one read per request).
- Q-3 (#477): which of the three options? Recommended: a pre-built `Workflows`, re-checked by the
  kit (the lead's leaning, confirmed by F-3).
- Q-4 (#477): export `service_view` so the consumer parses the schema once? Recommended: yes.
- Q-5: one stage and one PR for the three issues? Recommended: yes (SMALL, one surface).
