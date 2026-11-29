# EPIC: floor-behaviour-fixes

## Appetite

MEDIUM, in two stages (two PRs). Stage 1: small behaviour fixes in the referrer guard, the
generator's checks and the OpenAPI refusal components, each test-first. Stage 2: the nesting
guards (one new absence guard) and a public way to wait for a stream follower, with the flaky
TC-36 debugged on top of it.

## Why

Review floors left behaviour defects open in seven issues: outcomes that disagree with the store
(an untyped referrer), with the spec (a failure that does not name the derived kind), with the
other checks of the same commit (a nesting race that stores a tree a deep read then refuses), or
that stop a consumer's start-up for no reason (an equal shared `$defs` entry). The toolkit's own
event-stream tests read private hub state, consumers cannot write the fixture the how-to asks of
them, and one of those tests times out under load. The change id was reserved for this work by
`review-floors` (its OPEN-1, OPEN-3 and OPEN-4, accepted by the owner on 2026-11-25).

Golden-thread parents: #252 (a, d, g3), #189 (n, o), #192 (a), #459 (W-1 to W-5, S-1 to S-6),
#235 (k, l), #214 (f), #271; `review-floors` `inputs/qa.md` OPEN-1, OPEN-3, OPEN-4. The consumer
need: a consumer registers refusal classes that bring `$defs` (W-1) and follows the event stream
in its tests (214-f); no consumer change is waiting on this one.

## Solution outline

**Stage 1, small behaviour fixes.** The same-commit referrer check treats a root with no type as
no referrer, as the store guard does. `Aggregates.remove` takes `readable` and `may_read` by
keyword only. The `InUse` texts agree in number. The theme failure names the derived kind, and the
mixed-kind failure separates modules with `, `. E-2 checks that the toolkit target a module names
generates that module. The refusal components accept a `$defs` entry already present with an equal
body, refuse a different body naming the class that brought it, and refuse FastAPI's two fixed
component names; the docs say what is not checked. The refusal tests cover every aggregate, show
the red of the widening, and cover a second class; the small type, docstring and helper tidy-ups of
#459 ride along.

**Stage 2, guards and test infrastructure.** A replace that changes a collection's member class
adds an absence guard to the commit's request, so it fails if a nesting collection of its class
came to hold it meanwhile. The three strict xfails of the nesting attack become passing tests by
fixing their defects. `EventHub` gains two public reads, `followers(tenant)` and
`backlog(tenant)`; the toolkit's follow helpers and the how-to use them with the testkit's
`wait_until_async`. TC-36's timeout is debugged from evidence and fixed at its cause.

## Key decisions

Each decision below was decided by the lead for the developer on 2026-11-28 (owner away); the
evidence is the question named in `inputs/qa.md`; signed off by the developer 2026-11-29
(`evidence/signoff.md`).

- **DEC-1**: Every item of the brief stays in: none is done on `develop` (Q1.1). #459 S-4 is a
  no-go ("not needed now", Q1.10). — rejected: dropping items without re-reading the code.
- **DEC-2**: A root with no `rdf:type` is no referrer in the same-commit check (`_types_of` returns
  `[]`), so the same commit and the store guard agree (Q1.2). — rejected: refusing untyped roots
  on add (a new rule on every add).
- **DEC-3**: `Aggregates.remove(..., *, readable=None, may_read=None)`, **BREAKING** for a
  positional caller, in the CHANGELOG (Q1.3). — rejected: keeping the positional form.
- **DEC-4**: E-2 passes a module beside the root only when the toolkit target whose `package` it
  names lists it in that target's own `generated_schemas`; else it fails naming the module, the
  package and that target's root schema (Q1.7). — rejected: a file-location test.
- **DEC-5**: A refusal class's `$defs` entry whose name is already a component, or already brought
  by another refusal class, passes when the bodies are equal and is listed once; a different body
  stops start-up naming the entry and the class that brought it. A refusal class's own name never
  passes a clash (Q1.8). — rejected: equality only between refusal classes.
- **DEC-6**: Start-up also refuses a refusal class or `$defs` entry named `HTTPValidationError` or
  `ValidationError` (FastAPI's fixed components); the models of an application's own routes are not
  checked, and the docs say so (Q1.9). — rejected: building the whole document at start-up.
- **DEC-7**: A member-class change is guarded by a `FILTER NOT EXISTS` absence guard that
  `GuardContext` offers write guards, excluding the graphs the transaction itself writes; a failed
  guard is a `Conflict` naming no one (Q2.1). — rejected: version guards (they cannot name a holder
  that does not exist yet).
- **DEC-8**: T-4, T-5 and T-6 are fixed, and their tests lose `xfail` (Q2.2). — rejected: keeping
  the tripwires.
- **DEC-9**: `EventHub.followers(tenant) -> int` and `EventHub.backlog(tenant) -> int` are the
  public reads; no new testkit waiter: `wait_until_async` polls them (Q2.3). — rejected: a testkit
  `until_following` (a second waiting contract, and it would still need the reads).
- **DEC-10**: #271 is debugged before it is fixed (systematic debugging: reproduce, discriminate,
  one hypothesis at a time), bounded at 200 runs or 2 hours under `make test-unit` as the load,
  with one deterministic test per hypothesis if it does not reproduce; its acceptance is those
  tests plus `max(50, ceil(3 / measured failure rate))` passing runs, xdist on, random order on
  (Q2.4; the bound and the count from the clarity gate's run 1, 2026-11-29). — rejected: a longer timeout or a flaky marker.
  Outcome: not reproduced in 200 runs; H1 confirmed by its probe and fixed in the test; 50 runs
  green after the fix (`evidence/tc36-debugging.md`).

## Rabbit-holes

- 192-a's extra schema loads: load another target's schema only for a package a module names, once
  per package per run; carrying the targets on `Run` is 192-d, a no-go.
- 235-k: the guard is about the stored state at request start. The holders the transaction itself
  collects are the existing overlay's job; do not make the guard read the transaction's own writes.
- T-5: the cascade checks only the nested collections it deletes, one level; a deep walk of the
  tree on delete is not asked for.
- #271: do not change the hub's or the route's behaviour to make the test pass unless the evidence
  shows a product defect; then it is a new decision in `design.md`, logged, not a silent fix.
- W-1: comparing bodies means comparing JSON values (dicts), never their text.

## No-gos

- #252 b and c, #235 n (C-1): they change the queries; they stay in their issues until a profile
  under load shows their cost (`review-floors` OPEN-2).
- #235 o1 (a subclass of a collection class nested in its parent): needs a toy model change.
- #192 c, d, g (the theme-target flag, `--project`, resolved paths): the generator's structure
  (`review-floors` OPEN-6).
- #125 entirely (load items and the Redis broker stop).
- #459 S-4 (grouping the three OpenAPI helpers): not needed now.
- No testkit `until_following` helper (DEC-9); no change to the stream's or the hub's delivery.
- No change to what a consumer's generated code imports, or to any generated file.
- #235's L1-2 follow-up (`_require_nested_alike` does not `rely_on` the nested heads it reads):
  #517.

---

## What Changes

- `referrers._types_of` returns `[]` for an untyped root (252-a).
- **BREAKING** `Aggregates.remove`: `readable` and `may_read` are keyword-only (252-d).
- `InUse` texts: "is" for one root, "are" for several; the veiled text likewise (252-g3).
- `boundary.py`: the theme failure names the derived kind (189-n); `, ` between modules (189-o).
- `python_package.py`: E-2 checks the named target's own closure (192-a).
- `openapi.py`: equal `$defs` pass, different bodies and FastAPI's names refused; `_listed`,
  `_accepting_refusals` typed and shortened; `install_service`'s docstring split (W-1, S-1 to S-3).
- Tests: W-2, W-3, W-4, W-5, S-5, S-6. W-5 covers every aggregate the toy writes through the
  generic routes, not every aggregate (D-5: `scans` is written through a consumer route).
- `GuardContext` gains an absence guard for a held collection; `WriteGuards` uses it on a
  member-class change (235-k).
- `_walk_from` breadth first (T-6); removed roots leave the skeleton and the holders (T-4); the
  cascade refuses a nested collection of another member class (T-5).
- `EventHub.followers`, `EventHub.backlog`; `tests/events_follow.py` and every test reading
  `hub._queues` or writing `hub._max_queue` move to public API; the how-to's fixture becomes code
  (214-f). TC-36 (#271): the cause was in the test (H1: the one-follower wait passed on another
  follower); TC-36 now waits for exactly 0, then exactly 1 follower; its second test builds its
  own service with a queue of two (D-6). No product change.
- Docs: `architecture/api.adoc`, `architecture/data-flows.adoc` (`GuardContext`),
  `user-manual/access.adoc`, `user-manual/test.adoc`,
  `howto/reference-collections.adoc` (if it states the race), CHANGELOG.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-reverse-references`: an untyped root is no referrer in the same commit; the `InUse` text
  agrees in number.
- `rp-generation`: the theme failure names the kind; modules joined with `, `; E-2 checks the
  named target's closure.
- `rp-service-api`: the refusal components' clash rule (equal `$defs`, FastAPI's names).
- `rp-reference-collections`: the member-class race closed; removed roots off the walk; the
  shortest way back counted; the cascade refuses a nested collection of another member class.
- `rp-events`: the hub tells how many follow a tenant and what they have not taken.

`Aggregates.remove`'s signature is named in no spec (checked); it changes in code, docs and the
CHANGELOG only.

## Impact

Library: `persistence/services/{referrers,session}.py`, `api/services/aggregates.py`,
`collaboration/services/{referenced_removals,write_guards,reference_collections}.py`,
`api/entrypoints/{openapi,service}.py`, `events/services/event_hub.py`. Generator:
`rdf_persistence_generation/checks/{boundary,python_package}.py`, `steps.py`. Tests in
`tests/unit/{persistence,api,collaboration,events}`, `tests/generator/unit`, `tests/feature`,
`tests/events_follow.py`. No model (LinkML) change, so no `make generate` and no generated file
changes. Public surface: `EventHub` is reached as `ServiceKit.hub`; it gains two methods.
