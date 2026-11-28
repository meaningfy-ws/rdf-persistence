> Derives from: EPIC `kit-api-gaps` (proposal.md, DEC-1 to DEC-6); issues #410, #414, #477.

## Context

`ServiceKit` (`api/entrypoints/kit.py`) is what a consumer's composition root builds, directly for
a worker or through `install_service` for an API. Three of its inputs and outputs fall short (the
EPIC's Why). The code facts the PLAN rests on are in `inputs/seed.md` F-1 to F-5: the toolkit never
calls `kit.identity`; `AccessRules.require` and `Gate.authorised` already hold the refusal and the
builder `authorise` needs; `Workflows` uses its view and rules only at construction.

## Goals / Non-Goals

**Goals:** the three acceptance criteria of the issues, through the public API only, with no
current call broken; each MWB2 workaround becomes one public call (the snippets in "Algorithm").
Fails if an old-signature test breaks, `make check-architecture` fails, or a scenario has no test;
checked as in tasks.md "Verification".

**Non-Goals:** the EPIC's No-gos.

## Decisions

The EPIC's DEC-1 to DEC-6 hold. New choices made while planning:

- **PD-1**: `NoIdentity` is a plain class with six `async` methods, each raising
  `IdentityNotWired`, whose message is exactly
  `f"{method}: the kit has no identity; pass identity= to ServiceKit or install_service"`, with
  `method` the operation's name (for example `list_accounts`). It holds no state and needs no `aclose`. Rejected: a class
  generated from LinkML (it is behaviour, not a model; PD-24 covers data).
- **PD-2**: `IdentityNotWired` sits in `ERROR_KINDS` next to `StoreNotWired`, as `INTERNAL_ERROR`.
  It is listed before any broader `PersistenceError` row, as the table's order requires.
- **PD-3**: `authorise` builds the caller as `collaboration` does:
  `VerifiedCaller(principal=checked.principal, global_roles=checked.global_roles)`, and calls
  `self.rules.require(caller, checked.caller_access, iri, action)`, then
  `Gate.authorised(caller, checked.caller_access, iri)`. The application check of DEC-3 compares
  `checked.caller_access.tenant` with `str(self.iris.application)` before anything else.
- **PD-4**: `Workflows` gains `require_consistent(view, rules) -> None`, reading no file. It
  re-runs `_check` with `rules` on each workflow of `self._by_name` (`Workflows` keeps its labels
  and `places`), rebuilds `_by_class(view, self._by_name, places)` and `_by_iri` from it, and
  compares them with `self._by_class` and `self._by_iri` by `workflow_name`; the first class (or
  class IRI) whose workflow differs, or that is in one map only, raises `InvalidWorkflow` naming it
  and both workflow names (or "none"). The IRI map counts: `keep_state` reads it, so equal class
  names under other class IRIs would leave writes unchecked.
- **PD-5**: the kit dispatches on type: `workflows if isinstance(workflows, Workflows) else
  Workflows.from_files(workflows, view, self.rules)`, calling `require_consistent(view, self.rules)`
  in the first case. A `str` or a single `Path` is not a `Sequence[Path]` the kit accepts today
  either; no new check.

## Algorithm / approach

All three are synchronous checks or constructions, run once per call; none writes, so each is
safe to retry.

**#410.** `ServiceKit(..., identity: Identity | None = None, ...)`:
`self.identity = identity if identity is not None else NoIdentity()`. `install_service` passes it
through. MWB2's worker then reads:

```python
kit = ServiceKit(store=store, files=files, verifier=verifier, settings=settings, **_kit_rules(...))
await kit.identity.list_accounts()   # IdentityNotWired: the kit has no identity ... (list_accounts)
```

**#414.** MWB2's `_move_members` becomes `member = kit.authorise(checked, iri, Action.READ)`; the
separate `kit.rules.may` test before it stays if the consumer wants to count hidden members, or is
replaced by catching `NotFound`. Worked cases, with a caller holding `member` on tenant T:

| `checked` | `iri` | `action` | Answer |
|---|---|---|---|
| on T | aggregate A of T | READ | `Authorised`, `checked_target` = A |
| on aggregate A of T | aggregate B of T | READ | `Authorised`, `checked_target` = B |
| on T | A, with a Prohibition of READ on A for the caller | READ | `Forbidden` |
| on T | aggregate of tenant U | READ | `NotFound` |
| on T | T itself | READ | `Authorised`, `checked_target` = T |
| from `require_application` | any | any | `ValueError` |

**#477.** MWB2's `_kit_rules`:

```python
view = service_view(schema)
flows = Workflows.from_files(workflows, view, access)
cm_workflow = flows.for_class(ConceptualMapping.__name__)
return {..., "workflows": flows}          # the kit keeps this very object as kit.workflows
```

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| `kit.identity: Identity \| None` | `NoIdentity()` default | consumers would check `None` everywhere (DEC-1) |
| Build an `Authorised(...)` in `authorise` | `Gate.authorised` | the one builder never drops the global roles |
| Reload the access record in `authorise` | use `checked.caller_access` | DEC-2 |
| Compare `view is self.view` for a given `Workflows` | compare the class map | `load_schema` and `service_view` views differ as objects (EPIC Rabbit-holes) |
| Copy the given `Workflows` into a new one | keep the given object | the rule and the kit must share it (DEC-4) |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| Identity method called on a kit built without one | `NoIdentity` method | `IdentityNotWired` naming the method; over HTTP 500 `internal-error`, logged once |
| `authorise` on an IRI outside the tenant, or not an aggregate IRI | `AccessRules._scope` | `NotFound`, as `require_aggregate` |
| `authorise` with a Prohibition on the target | `AccessRules.require` | `Forbidden` |
| `authorise` where the caller sees nothing of the target | `AccessRules.require` | `NotFound` |
| `authorise` where the caller sees but may not take `action` | `AccessRules.require` | `Forbidden` |
| `authorise` on a tenant no longer active in the snapshot | `AccessRules.require` | `NotFound` |
| `authorise` on a `require_application` answer | PD-3 comparison | `ValueError` naming `require_application` |
| A grant revoked after `checked` was made, same request | not detected (snapshot) | accepted (RISK-2); the collaboration re-checks with its own access |
| Given `Workflows` names a role the kit's rules lack | `require_consistent` | `InvalidWorkflow` at construction, naming the role |
| Given `Workflows` maps a class or class IRI to another workflow than the kit's schema says, or misses one | `require_consistent` | `InvalidWorkflow` at construction, naming the class or IRI |
| Given `Workflows` built from another schema whose classes the kit lacks | `require_consistent` (class in one map only) | `InvalidWorkflow` naming the class |

## Risks / Trade-offs

- **RISK-1** (likelihood medium, impact low): the parallel changes `uml-workflow-assignee-tags`
  and `testkit-store-hook` edit `workflows.py` or the kit's constructor at the same time. Mitigation:
  small, local edits; whichever merges second rebases. Accepted.
- **RISK-2** (low, low): `authorise` uses the request's access snapshot, so a grant revoked during a
  long batch still authorises the rest of that batch. Accepted: the same holds for `kit.rules.may`
  today, and `Collaboration` reloads access where it matters (`access_of`).
- **RISK-3** (low, medium): a consumer passes `NoIdentity` to an API whose account routes need an
  identity; the fault shows only when such a route is called. Mitigation: the 500 names the cause
  in the log; the settings how-to says which kits may omit it. Accepted.
- **RISK-4** (low, low): a consumer mutates the shared `service_view` once it is exported.
  Mitigation: the export keeps the docstring's warning; no new exposure, `kit.view` is the same
  object already.
- Trade-off: `workflows` takes a union type; a consumer reading the signature sees two ways. The
  docstring says when to use which.

## Open Questions

None. Q-1 to Q-5 were answered on 2026-11-28 as recommended (`inputs/qa.md`).
