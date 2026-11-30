<!-- Parents: issues #533 (L1-1), #517 (L1-2) of the full review of floor-behaviour-fixes (archive
     2026-11-29-floor-behaviour-fixes, design.md "Full review"); #516 first item (D-16 of archive
     2026-11-29-generic-api-collection-routes, its "Stage 1 challenge" L3-5 and "Stage 2 challenge"
     L1-1, L4+L5-1). Internal: toolkit correctness, no consumer need. -->

# EPIC: guard-hardening

## Appetite

SMALL. Two stages, each its own PR. Golden-thread parents: issue #533 (`GuardContext`'s no-op
absence guard, PD-12 and DEC-7 of `floor-behaviour-fixes`), issue #517 (the nesting guard's
unguarded read), and the first item of issue #516 (the cascade's service-written check, D-16 and
DEC-13 of `generic-api-collection-routes`); `rp-reference-collections` "A collection may nest
collections of its own kind" and "Deleting a collection keeps its members unless a cascade is asked
for"; `rp-service-api` "A collection is deleted with its members on request"; `rp-aggregate-store`
"Several aggregates of one tenant commit atomically". No consumer need: the first consumer is not
known to hit any of the three (RISK-1, RISK-2 say what if it does).

## Why

Three review findings left under the floor say the same thing in three places: a guard that
looks in force is not. A `GuardContext` built by hand accepts an absence guard and checks none of
it at commit (#533). A save that nests a collection reads the nested collection's member class
once and relies on a version read later, so a member-class change landing between the two reads
is stored (#517). The cascade's refusal of service-written members sits in the router, so a Python
call of `Collaboration.delete_cascade` deletes them, and the router checks only the members the
caller may read (#516). Each is small and low in likelihood; together they are the guards' last
known gaps, and each gets harder to close as more code builds on them.

## Solution outline

- **Both nesting checks rely on what they read** (#517, DEC-2). `WriteGuards._unlike_nested`
  relies on the version of each new nested collection it reads from the store; a change after that
  read refuses the save with a `Conflict`. The cascade's `_require_nested_alike` relies on the
  version of each nested collection it reads too, belt and braces: its removes already guard the
  head versions, so no race is proven there.
- **The cascade refuses service-written members itself.** The check moves from the router into
  `ReferenceCollections.delete_cascade`, after its `max_roots` and delete checks, over every member
  it would delete; the router's own loop goes, and the HTTP answer stays `400 bad-query` (#516).
- **A hand-built context fails closed** (DEC-4). `GuardContext.rely_on_absent`'s default
  raises instead of doing nothing, so a guard offered to a context no transaction wired is a loud
  programming error, not a silent pass (#533).

The PLAN: [`design.md`](design.md) (decisions D-1 to D-6, delivery decisions D-7 to D-11, the error matrix, the risks) and
[`tasks.md`](tasks.md).

## Key decisions

Shaped by the planner on 2026-11-29 (owner away), from the code read on `develop` at `9eed2ea1`;
evidence in `inputs/qa.md`. **The owner decided DEC-2, DEC-3 and DEC-4 on 2026-11-29** (DEC-2
changed from the planner's proposal); DEC-1 and DEC-5 follow from them.

- **DEC-1** (Q-1): Scope is #533, #517 and the first item of #516. The rest of #516 is a No-go
  here; the issue stays open for it.
- **DEC-2** (Q-2) — **accepted by the owner, 2026-11-29, changed from the planner's proposal.**
  #517 is fixed in both places. `_unlike_nested` (`write_guards.py` l.433) reads a new nested
  member's graph with `Session.get_graph` and relies on nothing; the walk that relies later
  (`_rely_on_walked`, l.370) reads the version again, so a change between the two reads is relied
  on at its new version and stored: the real gap, proven by a test that fails today.
  `_require_nested_alike` (`reference_collections.py` l.293), which the issue names, also relies
  on the version of each nested collection it reads, inside the cascade's transaction. *Why (the
  owner):* belt and braces. The cascade removes every head at its version (l.274-277), so no race
  is proven there and none is claimed: its test is a pin, not a race the fix closes. *Planner's
  proposal, overruled:* fix `_unlike_nested` only, since the cascade holds no `GuardContext` and
  its removes are the guard.
- **DEC-3** (Q-3) — **accepted by the owner, 2026-11-29.** The service-written check of DEC-13 moves into
  `ReferenceCollections.delete_cascade`, after `_require_room` (`max_roots`) and
  `_require_deletable`, over every member the cascade would delete (named, and ruled ones the
  caller may read), and raises `BadQuery` naming the class: the route's answer is unchanged. Naming
  it leaks nothing: it runs after `_require_deletable`, and every action implies `read`
  (`access/services/access.py` l.8). A Python caller is refused too
  (**Changed**). *Rejected:* keeping it in the router (D-16's status quo); a flag that lets a
  Python caller cascade service-written members (no caller needs it).
- **DEC-4** (Q-4) — **accepted by the owner, 2026-11-29.** #533 option 1, fail closed:
  `GuardContext.rely_on_absent`'s default raises `RuntimeError` when called. `rely_on` keeps having
  no default: every hand-built context already passes its own (`lambda *_: None` in the four test
  sites). *Alternatives:* 1b, make `rely_on_absent` a required field (fails at construction, but
  four test sites and any consumer construction must change even when they never use it); 2, warn
  once and pass (a warning in a test log is still a guard that holds nothing); 3, keep the
  documented no-op (the finding stays). Why 1: the only caller of `rely_on_absent` is a member-class
  change (`write_guards.py` l.283); a context that cannot check it should refuse at that point,
  and no existing construction changes.
- **DEC-5** (Q-5): Stage 1 (#517, #516) starts at once; stage 2 (#533, option 1 of
  `design.md#d-4`) follows on its own branch after stage 1 merges; it waits for nothing else.

## Rabbit-holes

- `GuardContext`'s GitNexus impact reads CRITICAL by breadth (89 direct, 347 in all, on an index
  212 commits behind): almost every write guard and validator names the type. Only the five
  constructions change behaviour (one in `Transaction._context`, four in tests); DEC-4 changes no
  signature. Re-index at stage start and read it again before the stage-2 commit.
- `_rely_on` raises `Conflict` at once when one transaction relies on a graph at two versions
  (`session.py` l.1491-1508). D-1 makes that the usual refusal of the race, before the commit:
  that is intended, not a defect to work around.
- Moving the check must not read every member's head before `max_roots` refuses: `_require_room`
  stays first (#516's L4+L5-1 is closed by removing the router's pre-read, not by a new check).

## No-gos

- The rest of #516: L1-2 (`Operation-Index` on a commit `InUse`), L4+L5-2/3/4, L3-1 to L3-4, the
  tests, suggestions and docs items. Trigger: the next change on the generic routes picks them.
- A commit-side checker for a hand-built `GuardContext` (an "unwired transaction" that collects
  guards): DEC-4 refuses; it does not emulate.
- Changing `rely_on`'s contract or `_rely_on`'s two-version `Conflict`.
- Deep cascades, or any change to which members a cascade deletes.

---

## What Changes

- A save of a nesting collection relies on the version of each new nested collection it read; a
  member-class change racing it is refused with a `Conflict` (#517). A cascade relies on the
  version of each nested collection whose member class it checked.
- `Collaboration.delete_cascade` refuses, with `BadQuery`, a cascade over a member of a
  service-written class, whoever calls it; the route no longer checks it itself, and no longer
  lists the members first (#516). **Changed** for Python callers.
- Stage 2: `GuardContext.rely_on_absent` called on a context no transaction
  built raises `RuntimeError` (#533).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-reference-collections`: "A collection may nest collections of its own kind" (the nested
  member's member class races the save), "Deleting a collection keeps its members unless a cascade
  is asked for" (service-written members, any caller; a nested member's race).
- `rp-service-api`: "A collection is deleted with its members on request" (every member, not only
  the readable ones).
- `rp-aggregate-store` (stage 2, DEC-4): ADDED "A write guard's context checks what it is given".

## Impact

`rdf_persistence/collaboration/services/{write_guards,reference_collections,collaboration}.py`,
`rdf_persistence/api/entrypoints/router.py`, `rdf_persistence/persistence/services/session.py`
(stage 2); tests under `tests/unit/{collaboration,api,persistence}` and
`tests/integration/store/test_collaboration.py`; `tests/audit/scenario-map.csv`; docs
`architecture/data-flows.adoc`, `howto/reference-collections.adoc`; `CHANGELOG.md`. No model
change, no `make generate` (no file under an `rp-manifest.json` `inputs` is edited: the code only
imports `schema_structure`), no adapter change.

## Delivered

Reconciled by the lead on 2026-11-30 (P-0004), against the code merged.

| Shaped | Delivered | PR |
|---|---|---|
| #517: the nesting save relies on its nested reads (DEC-2, D-1) | As shaped; T1, T2 (red first), T4 on Fuseki | #566 |
| #517: the cascade relies on its nested reads (DEC-2, D-2) | As shaped, the cascade a second caller of the private `_rely_on`; T3 a pin. The full review found that the new `get_graph` read made a nested collection gone mid-cascade a `NotFound`; it is skipped, as any member already gone (D-10 FR-1) | #566, #571 |
| #516 item 1: the cascade refuses service-written members itself (DEC-3, D-3) | As shaped, with one difference: the check runs after the member-class check too, not only after `max_roots` and `_require_deletable`, so an invalid store still answers `StoredDataInvalid` (D-7). T5, T6 (red first) | #566 |
| #533: a hand-built context fails closed (DEC-4 option 1, D-4) | As shaped; T7 (red first), the spec's positive scenario mapped (D-10 FR-3) | #571 |
| Docs, CHANGELOG, scenario map (D-5) | As shaped, plus the refusal order of D-7 in the how-to and the CHANGELOG | #566, #569, #571 |
| Stage 2 after stage 1 merges (DEC-5) | Built in parallel on its own branch while stage 1 was reviewed (D-8); merged after it | #571 |
| Merge on green CI (the method) | Merged on the local gates at the owner's request (D-9) | all |
| Merge third of four, before generic-write-contract | generic-write-contract merged first. It added a sixth `GuardContext` construction, in production (`WriteTransformers.reader`), a read-only snapshot that never reaches `rely_on_absent`; its tests pass against DEC-4's fail-closed default (D-11). The shape's "five constructions" (Rabbit-holes) is five plus this one | #571 |

What Changes, Capabilities and Impact above hold as delivered; the spec deltas are true of the
code. Not delivered, and why: nothing the shape promised. Left under the floor and recorded in
`design.md` (*Stage 1 challenge*, *Full review*): eight older gaps of
`howto/reference-collections.adoc`, the untested error-matrix row "class changes back, newer
version", and the review's Warnings and Suggestions below Critical.
