# EPIC: kit-api-gaps, three gaps in the ServiceKit's public surface

Closes rdf-persistence#410, #414 and #477. Serves MWB2 (D-12): the Hatchet import worker's
privileged token (v2-04-source-intake F-3, D-22), the batch transition's `model_copy` of an
`Authorised` (v2-06-cm-review T-2), and the second `Workflows.from_files` in `mwb2/bootstrap.py`
`_kit_rules` (mwb2-toolkit-v0-17 task 3.3). Golden-thread parents: PD-13 (the kit the routes
share, toolkit-v1-foundation), PD-9 (the access check of every route), the `rp-identity`,
`rp-service-api` and `rp-workflow` capabilities.

## Appetite

SMALL. One capability, the `ServiceKit` a consumer composes, touched in three places; the existing
structure (the identity port, `AccessRules.require`, `Gate.authorised`, `Workflows`) is reused as
is. One stage.

## Why

A consumer composing the kit meets three walls where the toolkit should give it the door. A worker
that never manages accounts must hold the identity provider's admin token. A route acting on many
aggregates must copy an `Authorised` by its fields to act on each. A write rule that needs a
workflow must load the schema and the workflow files a second time, a copy that can drift from the
kit's. Each is generic to any consumer; MWB2 lives with the three workarounds now.

## Solution outline

- A kit can be built with no identity. Its `kit.identity` is then a null identity whose every
  operation raises a named error. Nothing the toolkit does needs an identity (seed F-1).
- `kit.authorise(checked, iri, action)` gives an `Authorised` for a further aggregate of the same
  tenant under the same caller, refusing exactly as `require_aggregate` does, with no route id.
- The kit takes a `Workflows` the consumer already built, checks it against its own schema and
  roles, and keeps that very object as `kit.workflows`; the consumer hands the same object's
  `Workflow`s to its rules. `service_view` is exported so that building it parses the schema once.

Outcome: MWB2 drops the worker's Zitadel token, the `model_copy`, and the second parse, using the
public API only.

## Key decisions

- **DEC-1** (answered: Q-1, 2026-11-28): `identity` becomes an optional keyword of `ServiceKit` and
  `install_service`, default `None`; absent, `kit.identity` is a `NoIdentity()`. `NoIdentity`
  implements the `Identity` port in `access/services/identity.py` (no I/O, so the services layer may
  hold it; the kit, in entrypoints, may import it) and is exported. Each of its six methods raises
  the new `IdentityNotWired` (`core/domain/exceptions.py`, a `PersistenceError`), answered as a 500
  internal error like `StoreNotWired`: it is a wiring fault, not the caller's. Reason: `kit.identity`
  keeps the type `Identity`, so no consumer route needs a `None` check. Rejected: `kit.identity:
  Identity | None` (every caller checks, mypy breaks consumers); a read-only identity that still
  finds and lists (it would still need a provider token, the thing #410 removes).
- **DEC-2** (answered: Q-2, 2026-11-28): `ServiceKit.authorise(checked: Authorised, iri: str, action:
  Action) -> Authorised` is synchronous. It applies `AccessRules.require` to the caller of
  `checked` and the access `checked` already holds, and builds the answer through
  `Gate.authorised`. Reason: one access read per request, as `kit.rules.may` already works; the
  collaboration re-checks on every call. Rejected: reloading the access record per IRI (N store
  reads for a batch of N, and an async signature for no gain within one request).
- **DEC-3**: `kit.authorise` refuses an `Authorised` that `require_application` answered
  (`ValueError`, naming `require_application`): an application authorisation is no authorisation
  on a tenant (`require_application`'s own docstring). Reason: #414 asks for tenants and
  aggregates only; the application's scope rules would otherwise apply by accident.
- **DEC-4** (answered: Q-3, 2026-11-28): `ServiceKit` and `install_service` take `workflows: Sequence[Path] |
  Workflows`. A given `Workflows` is re-checked against the kit's view and rules (every role named
  is defined, every class maps to the same workflow) and kept as `kit.workflows`, the same object;
  a mismatch raises `InvalidWorkflow` naming the class or the role. Reason: smallest change, one
  parse of the workflow files, and drift is caught at start-up instead of possible. Rejected: the
  reader exposing `workflow_for` (widens the `AggregateReader` port, its fake and every rule's test,
  for one need); a rule factory `(kit) -> rule` (a two-phase registration, and a rule that depends
  on the whole kit).
- **DEC-5** (answered: Q-4, 2026-11-28): `service_view` is exported from `rdf_persistence`, documented with
  its existing warning (shared, never modify). Reason: a consumer that builds its `Workflows` over
  `service_view(schema)` shares the kit's parse; with `load_schema` it would parse twice, which
  still works (DEC-4 checks content, not identity).
- **DEC-6** (answered: Q-5, 2026-11-28): one stage, one PR, three task groups, one per issue.

## Rabbit-holes

- Do not split the `Identity` port into a read and a write port: #410 needs absence, not a
  narrower port.
- `authorise` must not grow a "reload if stale" option: the request's snapshot is the contract
  (DEC-2); a grant revoked mid-request is seen by the next request, as today.
- The re-check of a given `Workflows` compares the class-to-workflow map; it must not compare
  `SchemaView` objects, which differ between `load_schema` and `service_view` for the same file.
- Order with the other planners' changes: `uml-workflow-assignee-tags` may touch workflow loading;
  `testkit-store-hook` may touch how the testkit builds a kit. This change goes first or rebases;
  neither blocks it.

## No-gos

- No change to the `Identity` port's methods, to `ZitadelIdentity`, or to how tokens are verified.
- No reader or rule-signature change; no rule factory.
- No authorisation on application data through `authorise`; no change to `require`,
  `require_aggregate` or `require_application`.
- No new route; no change to the OpenAPI document.
- No MWB2 change here: MWB2 adopts the release in its own change.

---

## What Changes

- `ServiceKit(identity=...)` and `install_service(identity=...)` become optional; new
  `NoIdentity` and `IdentityNotWired`, both exported.
- New `ServiceKit.authorise(checked, iri, action) -> Authorised`.
- `ServiceKit(workflows=...)` and `install_service(workflows=...)` also take a `Workflows`; new
  re-check of a given `Workflows`; `service_view` exported.
- `Workflows.require_consistent(view, rules)` is public, since the kit calls it; the private helpers
  `_identity_or_none_wired` and `_workflows_of` (`kit.py`) and `_require_same_workflows` and
  `_name_or_none` (`workflows.py`) keep `ServiceKit.__init__` and `require_consistent` within the
  complexity gate (X-1). `IdentityNotWired` has its row in `ERROR_KINDS`.
- Docs: the settings how-to (a worker kit without identity), the access-control page and the
  store-and-read manual (`authorise`), the workflow how-to (sharing a `Workflows` with a rule), the
  question of the worker kit in `questions.adoc`, and the three new names in the public API
  reference.
- Two existing tests change (design.md D-7): the error table of `tests/unit/api/test_problems.py` and
  the public-surface snapshot, because both enumerate what this change adds to.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-identity`: a kit may have no identity; its identity operations then raise a named error.
- `rp-service-api`: a consumer authorises a further aggregate by IRI.
- `rp-workflow`: a service takes workflows already loaded, checked against its schema and roles.

## Impact

`rdf_persistence/api/entrypoints/kit.py`, `api/entrypoints/service.py`, `api/entrypoints/problems.py`,
`access/services/identity.py`, `core/domain/exceptions.py`, `collaboration/services/workflows.py`,
`rdf_persistence/__init__.py`; the feature file `tests/feature/kit_api_gaps.feature` with its steps,
five new unit test files, `tests/unit/api/test_problems.py`, `tests/unit/package/test_public_surface.py`,
`tests/fixtures/public-surface.json` and `tests/toy_service.py` (its `workflows` type widened); five
docs pages (`howto/settings.adoc`, `howto/workflow.adoc`, `architecture/access-control.adoc`,
`user-manual/store-and-read.adoc`, `questions.adoc`) and the reference partial
`partials/reference/public-api.adoc`. No breaking change: every current call keeps working.
Release: minor.

## Reconciliation (delivered 2026-11-28)

One stage, one PR, as shaped. The PR number is filled in at merge.

| Item | Delivered as | PR | Differs from the shape |
|---|---|---|---|
| DEC-1 | `identity` optional in `ServiceKit` and `install_service`; `NoIdentity` (six methods raising `IdentityNotWired`, message naming the method) in `access/services/identity.py`; `IdentityNotWired` in `core/domain/exceptions.py` with an `INTERNAL_ERROR` row in `ERROR_KINDS`; both exported | #TBD | No. The default is applied by the private `_identity_or_none_wired` |
| DEC-2 | `ServiceKit.authorise(checked, iri, action)`, synchronous, no store read, `AccessRules.require` then `Gate.authorised` | #TBD | No |
| DEC-3 | `authorise` raises `ValueError` naming `require_application` when `checked.caller_access.tenant` is the application | #TBD | No |
| DEC-4 | `workflows: Sequence[Path] \| Workflows` in both signatures; a given `Workflows` goes through the new `Workflows.require_consistent(view, rules)` and is kept as `kit.workflows`; `InvalidWorkflow` names the role or the class | #TBD | No. `require_consistent` is public, and the kit reaches it through the private `_workflows_of`. `Workflows` also keeps its labels and places to re-run the check |
| DEC-5 | `service_view` exported from `rdf_persistence`, with its warning kept in the how-to | #TBD | No |
| DEC-6 | One stage, one PR, three task groups plus a group D for features and docs | #TBD | Delivered as five commits; the code of groups A to C is in one (D-8) |
| #410 | A worker kit builds with no identity; `kit.identity` is a `NoIdentity` | #TBD | No |
| #414 | `kit.authorise` on a further aggregate of the tenant | #TBD | No |
| #477 | A given `Workflows` is re-checked and shared with the kit | #TBD | No |

Beyond the shape:

- Two existing tests changed, against tasks.md "No existing test changes" (D-7): the error table of
  `tests/unit/api/test_problems.py` and the public-surface snapshot (`tests/fixtures/public-surface.json`,
  `tests/unit/package/test_public_surface.py`).
- Docs: five pages and the reference partial, not four pages (`questions.adoc` and
  `partials/reference/public-api.adoc` were added).
- `make check-all` stopped at the complexity gate (X-1); two private helpers in `kit.py` and two in
  `workflows.py` were extracted with no change of behaviour.
- The review (design.md) added a test through the kit for a `Workflows` with a role the service
  lacks (W2).

Promised, not delivered:

- Nothing in behaviour. Two claims of the shape have no dedicated test, under the floor (design.md
  Review): `authorise` on a tenant no longer active in the snapshot (W3: the task list did not name
  that row, and `AccessRules.require` holds and tests the refusal); the 500 for `IdentityNotWired`
  being "logged once" (S7: the toolkit's error logging is tested where it lives).
