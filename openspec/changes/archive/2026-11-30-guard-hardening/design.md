# Design: guard-hardening

> Derives from: EPIC `guard-hardening` (`proposal.md`; issues #533, #517, #516 first item). Its
> DEC-1 to DEC-5 are cited, not restated. Planning decisions are D-n, each a heading
> (`design.md#d-1`, …).

## Context

Code facts, read on `develop` at `9eed2ea1`:

- `GuardContext` (`persistence/services/session.py` l.563-584) is a frozen dataclass:
  `collected`, `rely_on` (no default), `removed`, `read_cache`, and `rely_on_absent`, defaulting to
  `_no_absence_guard` (l.559), which does nothing. `Transaction._context` (l.1455-1463) is the only
  construction in the package and wires all five.
- Construction sites (`GuardContext(`), the blast radius of #533: `session.py` l.1457;
  `tests/unit/testkit/test_reader_conformance.py` l.92; `tests/unit/collaboration/test_find_adversarial.py`
  l.103; `tests/unit/collaboration/test_aggregate_validators.py` l.483;
  `tests/unit/collaboration/test_write_guards.py` l.190. Each test site passes a no-op `rely_on`
  (`lambda *_: None`; `lambda iri, version: None` at l.190) and no `rely_on_absent`. None reaches a member-class change.
  `tests/unit/persistence/test_session_absence_guard.py` imports `_no_absence_guard` (l.11, l.94).
  `tests/unit/testkit/test_model_guard.py` l.76 lists `GuardContext` as hand-written. No module
  of `rdf_persistence/testkit` builds one. Readers of the type (89 direct by GitNexus) only annotate
  or read fields.
- `rely_on_absent`'s one caller: `WriteGuards._check_held_member_class` (`collaboration/services/
  write_guards.py` l.283), on a stored collection whose member class changes. `rely_on`'s callers:
  `write_guards.py` l.379, l.383 (`_rely_on_walked`) and `aggregate_validators.py` l.431.
- `WriteGuards._unlike_nested` (l.433-451) reads each new nested member (exact class, not stored
  in the collection) through `_collected_or_stored` (l.453-460: `graph, _, _ =
  await session.get_graph(iri)`, the version dropped). `_check_no_cycle` (l.348-367) then builds
  `_skeleton` from a second read (`graphs_with(NESTS, true)`, l.407) and relies on each reached
  collection at the skeleton's version, or, for a leaf, at `session.heads(...)`'s version
  (l.378-383). A member whose member class changed between the two reads is not "alike", so it is
  relied on as a leaf at its new version.
- `Transaction._rely_on` (l.1491-1508) raises `Conflict` naming the IRI when one transaction relies
  on one graph at two versions.
- `ReferenceCollections.delete_cascade` (`collaboration/services/reference_collections.py`
  l.220-279): `_require_room` (l.265, `max_roots`), `_require_deletable` (l.266), `heads` (l.267),
  `_require_of_member_class`, `_require_nested_alike` (l.293-310, `root_values` of each nested
  head), then one transaction removing the collection and each head at `head.head_version`
  (l.272-279; `remove_parts` guards that version).
- `DocumentApi._remove_with_members` (`api/entrypoints/router.py` l.411-429) lists
  `collaboration.members(iri)` (readable members only), reads their heads, and raises `BadQuery`
  for a member whose `kit.documents.served_class(head_types)` is service-written
  (`schema/services/schema_structure.py` `is_service_written` l.300, `stored_file_class` l.268).
- Test aids: `FakeStore.after_read(iri, callback, nth=1)` (`testkit/fakes.py` l.305) fires after
  `Session.get_graph(iri)`'s query; `before(store, op, fn, when=…)` in
  `tests/unit/collaboration/test_collaboration_cascade.py` (TC-36); the Fuseki race test
  `test_a_member_class_change_races_a_new_holder_on_the_real_store`
  (`tests/integration/store/test_collaboration.py` l.296-337).

## Goals / Non-Goals

**Goals:** the MODIFIED requirements of `specs/rp-reference-collections/spec.md` and
`specs/rp-service-api/spec.md` (stage 1); the ADDED requirement of
`specs/rp-aggregate-store/spec.md` (stage 2, DEC-4 option 1).

**Non-Goals:** the EPIC's No-gos; any model change.

## Decisions

### D-1

**`_unlike_nested` relies on what it read** (DEC-2). For each new nested member that the
transaction did not collect, it reads `graph, _, version = await session.get_graph(iri)` and calls
`check.context.rely_on(iri, version)` before decoding it. A collected member is read as collected
and relied on by nothing (its own change is its guard, as today). `_collected_or_stored` returns
the version too (`(graph, version | None)`) or `_unlike_nested` reads the two cases itself; the
builder picks the smaller diff. Effects:

- a member-class change committed after this read and before the walk: the walk relies on the new
  version, `_rely_on` raises `Conflict` naming the member, at collect time;
- after the walk and before the commit: the commit's version guard fails, `Conflict` naming it
  (as today);
- no change: the walk relies on the same version again, which `_rely_on` accepts (one guard).

### D-2

**The cascade's nested read is relied on too** (DEC-2, the owner's belt and braces).

1. `_require_nested_alike` reads each nested head with `graph, _, version = await
   self._session.get_graph(iri)` (in place of `root_values(iri, [v.MEMBER_CLASS])`), takes the
   member class from that graph, and returns `list[tuple[str, str]]`: the `(iri, version)` of each
   nested collection it checked.
2. `delete_cascade`, inside its `transaction` block and before the removes, calls
   `transaction._rely_on(iri, version)` for each. A nested collection removed at the same version
   adds a second guard that says the same; one read at a newer version than its head makes the
   commit a `Conflict` naming it.
3. `_rely_on` becomes a private piece `reference_collections.py` may call, as `_require_match`
   already is: `tests/unit/collaboration/test_private_transaction_pieces.py` l.24-25 widens
   `"_rely_on"` to `{DEFINED_IN, "collaboration/services/reference_collections.py"}` with a comment
   naming DEC-2, and `architecture/data-flows.adoc` l.686-689 (the private pieces table) names the
   cascade as its second caller.

No race is claimed here: T3 pins the behaviour (green before and after), and no test pretends a
race the change closes. A red T3 before the change stops the builder: the premise of DEC-2 that
the removes already guard is false, and the lead revises the PLAN.

### D-3

**The service-written check in `delete_cascade`** (DEC-3).

1. `ReferenceCollections` gains a `functools.cached_property` (per instance; `cached_property` is
   already imported) mapping service-written class IRIs to names:
   `{view.get_uri(n, expand=True): n for n, c in view.all_classes().items() if
   is_service_written(view, c, stored_file=stored_file_class(view))}` (imported from
   `schema/services/schema_structure.py`, as `referenced_removals.py` does; that file is not
   edited, so no `make generate`).
2. `delete_cascade`, after `heads` (l.267) and before `_require_of_member_class`, calls
   `_require_not_service_written(heads)`: the first head (IRI order) any of whose `head_types` is in
   the map raises `BadQuery("a cascade deletes no <Name>: it is written by the service")`, the
   route's text today. Nothing is deleted. Every member left is one the caller may delete, so may
   read (`access.py` l.8: every action implies `read`): naming its class leaks nothing.
3. `DocumentApi._remove_with_members` keeps `_require_stored` and calls `delete_cascade`; its
   `members` call and loop go, and its docstring's `BadQuery` points at `delete_cascade`. Unused
   imports go (`stored_file_class` stays for l.555 and l.841).
4. `Collaboration.delete_cascade`'s docstring names the refusal; `ReferenceCollections.delete_cascade`'s
   `Raises: BadQuery` gains "or a member is of a class the service writes".

`_require_room` and `_require_deletable` stay before any head is read, so an oversized cascade
still reads no head (TC-36c stays green).

### D-4

**Fail closed on an unwired absence guard** (DEC-4, option 1, accepted by the owner on
2026-11-29). The other options are kept as the record of what was weighed.

- Option 1 (taken): `_no_absence_guard` becomes `_unwired_absence_guard`, which raises
  `RuntimeError("this GuardContext was built outside a transaction and checks no absence guard;
  use the context the transaction hands the guard")`. The field comment and the class docstring
  say so. `test_session_absence_guard.py` imports the new name.
- Option 1b: `@dataclass(frozen=True, kw_only=True)`, `rely_on_absent` without a default; the four
  test sites pass `rely_on_absent=lambda *_: None`; `_no_absence_guard` goes.
- Option 2: the default logs one WARNING per process (`step="unwired-absence-guard"`) and
  passes.
- Option 3: no code; `data-flows.adoc` states the default; #533 closed with this record.

`rely_on` is unchanged in every option.

### D-5

**Docs and records.** `howto/reference-collections.adoc` (the `delete_cascade` refusals table,
l.381, gains the service-written `BadQuery`; *Delete with its members over HTTP*, l.407, says the
check is the method's, over every member). `architecture/data-flows.adoc` l.686-689 (stage 1: the
cascade as `_rely_on`'s second caller, D-2), l.565-572 and l.691-696 (stage 2: what a hand-built
context does). `CHANGELOG.md` `### Changed` (the cascade, any caller)
and `### Fixed` (#517; stage 2 #533). `tests/audit/scenario-map.csv`: one row per new spec scenario.

### D-6

**Issues.** After stage 1 merges, #517 closes and #516's first box is ticked with the PR; #516 stays
open. After stage 2, #533 closes with the option taken.

## Delivery decisions

### D-7

**The service-written check runs after `_require_of_member_class`** (stage 1, the lead,
2026-11-30). D-3 step 2 placed it before; `make check-all` then failed
`test_a_member_of_another_class_named_by_an_unguarded_collection_is_refused_and_stays`
(`test_collaboration_collections_adversarial.py`, PD-27 item 1): a stored `Scan` (service-written
in the toy schema) under a shelf of books answered `BadQuery` "a cascade deletes no Scan" instead
of `StoredDataInvalid` naming the shelf, against task 1.2's Accept (every existing cascade test
unchanged and green). The check moves one step: after the member-class check, before
`_require_nested_alike`. An invalid store is reported as invalid; the check still follows
`_require_room` and `_require_deletable`, so an oversized cascade reads no head (T6) and an
undeletable member is `Forbidden` first (T5); nothing is deleted on either refusal. No scenario or
spec delta changes.

### D-8

**Stage 2 is built while stage 1 is in review** (the lead, 2026-11-30, the owner's "advance with
subagents in parallel"). `tasks.md` starts stage 2 after stage 1 merges; its files are disjoint
from stage 1's, so it is built on its own branch (`feat/guard-hardening-stage-2`, worktree
`.worktrees/guard-hardening-2`) off `develop`, rebased on `develop` after stage 1 merges, and gated
and reviewed there. The merge order is unchanged: stage 1 first.

### D-9

**Merge on the local gates, without waiting for CI** (the owner, 2026-11-30: "skip the CI, only
local must pass green"). For this EPIC the lead merges a stage once `make check-all` and
`make test-containers` pass on the PR's head (or on a head that differs from it only by `develop`'s
own gated commits and the hand-over note); CI's light lint (R-0001) is not waited for.

### D-11

**Stage 2 merges after generic-write-contract, which merged first** (the lead, 2026-11-30). The
planned order put this change before it; generic-write-contract merged (#568, #570) while stage 2
was gated. Its code adds a sixth construction of `GuardContext`, in production:
`WriteTransformers.reader` (`collaboration/services/aggregate_validators.py`), a read-only
snapshot "relying on nothing" (its DEC-6). It never reaches `rely_on_absent`, whose one caller is
still `WriteGuards._check_held_member_class` with the transaction's own context, so DEC-4's
fail-closed default does not reach it. Checked on the rebased head: the transformer and batch
tests (`tests/feature/test_write_transformers.py`, `test_batch_json_ld.py`,
`tests/unit/api/test_write_transformers_*.py`, `test_transactions_route.py`, `test_write_all.py`,
`tests/unit/collaboration/test_write_transformers.py`, `test_public_surface.py`) and this stage's
four test files all pass; `make check-quality` passes. `make check-all` and `make test-containers`
ran green on the pre-rebase head `93ff409b` (D-9).

### Stage 1 challenge

Review (L2+L3, one pass, P-0005), checker and cold reader; no Critical finding.
`result: stage=1 role=reviewer lens=L2+L3 findings=5 accepted=0`;
`result: stage=1 role=checker verdict=pass findings=2 accepted=0`; the cold reader of
`howto/reference-collections.adoc` named 9 gaps.

Applied as light chores (wording only, no behaviour): two code comments of the lead's that said
more than the code (L2-W2); the D-7 order stated in the how-to and the CHANGELOG (L2-S1, and the
cold reader's "delete checks" gap); a sentence of `data-flows.adoc` put back after the cycle
sentence it had split from its "therefore" (checker 1). The stage's gates run on the head that
carries them, after the rebase (L2-W1).

Under the floor:

- L2-S2: no test fails if the D-2 loop is deleted; T3 is a pin by the owner's choice (DEC-2, no
  race claimed); the error-matrix row "class changes back, newer version" stays untested.
- L3-S3: `_service_written_classes` is rebuilt per `ReferenceCollections`, which `Collaboration`
  builds per request; cheap, lift it to the kit only if a profile asks.
- Checker 2: a long table cell in `data-flows.adoc` (source only).
- Cold reader, 8 gaps older than this change in `howto/reference-collections.adoc` (no full order
  of the cascade's refusals, `max_roots` against "500", "skipped" against "skipped or named in a
  `Conflict`", terms used before they are explained): a docs follow-up, in the hand-over note.

### Full review

Over both stages at the end of the epic (P-0005: L1, L2, L3 apart, L4+L5 as one), started while
stage 1 was gated (D-8) and decided on stage 2's branch.

```text
result: stage=1+2 role=reviewer lens=L1 findings=4 accepted=1
result: stage=1+2 role=reviewer lens=L2 findings=7 accepted=2
result: stage=1+2 role=reviewer lens=L3 findings=5 accepted=0
result: stage=1+2 role=reviewer lens=L4+L5 findings=6 accepted=0
result: stage=2 role=checker verdict=pass findings=1 accepted=1
```

The checker's one finding (the Roadmap line of `tasks.md` behind the ticked tasks) was a lead
light chore.

#### D-10

**Accepted, one fix pass (one fixer).**

- **FR-1 (L1-W1, re-labelled Critical: a defect stage 1 added, against the method's contract).**
  `_require_nested_alike` now reads each nested collection with `get_graph`, which raises
  `NotFound` for a graph that is gone; before, `root_values` returned nothing. A nested collection
  deleted between `heads` and that read aborts the cascade with `NotFound`, where
  `Collaboration.delete_cascade` says a member already gone is skipped. Fix: a gone nested
  collection is skipped (not checked, not relied on), test first. The method's docstring, which
  says the caller may not read the nested collection (false since `_require_deletable` runs
  first, L4+L5-S5), is corrected in the same edit.
- **FR-2 (L2-W1).** The stage-2 row of `tests/audit/scenario-map.csv` quotes the feature's
  scenario name; it quotes the spec's, as every other row does.
- **FR-3 (L2-W2, Critical for L2: a spec scenario of the ADDED requirement without a test that
  proves it).** "a transaction's context takes an absence guard" has no map row, and its only
  candidate test compares the default by identity. Fix: map the existing test that relies on an
  absence through `t._context()` and commits to a `Conflict`, or, if none proves the scenario,
  make the identity test call it and assert nothing is raised; one map row.

**Rejected.**

- L1-W2: the commit's `Conflict` may name a nested collection the caller may not read. Moot:
  `_require_deletable` runs first and every action implies `read` (`access.py`), D-3.
- Under the floor: L1-S1 and L4+L5-S5b (a full `get_graph` per nested collection; capped by
  `max_roots`); L2-W3 (the write-guard T7 test is the negative case; the positive is mapped by
  FR-3); L2-S4 (`rely_on` has no default, docstring); L2-S5, L2-S6, L2-S7 (merge notes, the
  cascade's relied reads unnamed in the CHANGELOG, the impact re-read, which the lead runs);
  L3-W1 and L4+L5-S5a (`_require_nested_alike` returns versions under a `_require_` name),
  L3-W2 (RISK-6), L3-W3 (`_collected_or_stored`'s `None`), L3-S1, L3-S2; L4+L5-W1 (the
  `RuntimeError` text could also say "or pass `rely_on_absent=` in a test"), L4+L5-S1 (the #533
  entry under `Fixed`, not `Changed`), L4+L5-S2 (the RISK-2 way out in the CHANGELOG),
  L4+L5-S3 (a second sort of heads already in IRI order).

## Algorithm / approach

Worked example 1 (D-1): shelf S (`Book`, nests false) is stored. T2 replaces nesting shelf P to
hold S. `_unlike_nested` reads S at v1 and relies on (S, v1). Another writer commits S with member
class `Author` (no holder is stored, so its absence guard passes): S is v2. T2's walk finds S not
alike, reads its head at v2, calls `rely_on(S, v2)`: `Conflict` naming S. P is not stored. Today
the walk relies on (S, v2) alone and P is stored holding an `Author` shelf.

Worked example 2 (D-3): shelf s1 names author a1, whose class is `rp_writes: service`. A Python
caller runs `collaboration.delete_cascade(s1, v)`: room and delete checks pass, the heads show
a1's class, `BadQuery` "a cascade deletes no Author: it is written by the service". Nothing is
deleted. Over HTTP the same refusal is the 400 `bad-query` of today.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Read the member class and the version in two queries | Rely on the version of the graph decoded (D-1) | The gap between them is the race |
| Check service-written members in the route | Check in `delete_cascade` (D-3) | A Python caller bypasses the route |
| Check before `_require_room` | After room and delete checks | An oversized cascade must read no head (TC-36c) |
| Check before `_require_deletable` | After it (D-3) | Its class could then be that of a member the caller may not read (PD-28) |
| Give a hand-built context a working-looking no-op | Raise (D-4, option 1) | A silent pass is the finding |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A nested member's class changes after `_unlike_nested` read it, before the walk | `_rely_on` at two versions | `Conflict` naming the member at collect time; nothing stored (D-1) |
| … after the walk, before the commit | the commit's version guard | `Conflict` naming it (as today) |
| The nested member is collected by the same transaction | `context.collected` | read as collected, not relied on (as today) |
| `get_graph`'s version and the head's version differ for an unchanged graph | every nesting save would `Conflict` | existing nesting tests and the Fuseki test go red; the lead stops (RISK-3) |
| A nested collection's class changes during a cascade, after `_require_nested_alike` read it | the remove's version guard, and the relied version (D-2) | `Conflict` naming it, nothing deleted (pinned by T3) |
| … between `heads` and `_require_nested_alike`'s `get_graph` | the graph read shows the new class | `StoredDataInvalid` naming the cascaded collection (as today); nothing deleted; no test (the store is then invalid, which that refusal states) |
| … the class changes back between the heads and the read (same class, newer version) | the relied version differs from the removed one | `Conflict` naming it (new with D-2; no test, no race claimed) |
| A cascade over a service-written member, by HTTP or Python | `head_types` in the map (D-3) | `BadQuery` naming the class; nothing deleted |
| An oversized cascade | `_require_room` | `CommitTooLarge`, no head read (unchanged) |
| A member the caller may not delete | `_require_deletable` | `Forbidden` before the service-written check (unchanged order) |
| A schema with no service-written class | empty map | no refusal, no extra query |
| A head whose types name a service-written class and a client-written one | any type in the map | refused (stricter than the router's most-specific `served_class`; no toy class has two such types) |
| `rely_on_absent` on a hand-built context | option 1: the default raises | `RuntimeError` naming the fix (D-4) |
| A consumer builds a `GuardContext` and changes a member class through it | `RuntimeError` | loud in its tests; CHANGELOG (RISK-1) |

## Risks / Trade-offs

Planner's answers to the general questions (owner away); accepted by the owner at sign-off,
2026-11-30 (`evidence/signoff.md`).

- **RISK-1** What outside the work could change: the consumer builds a `GuardContext` by hand (its
  own write guard tests). Who is hurt: its tests, only where a member-class change runs through
  it; how badly: a `RuntimeError` in a test, never silent data. What we do: the CHANGELOG line;
  option 1 changes no constructor. Accepted.
- **RISK-2** The consumer calls `Collaboration.delete_cascade` from Python over members of a
  service-written class (a clean-up job). Who: that job, refused with `BadQuery` after upgrade; how
  badly: a failed job, nothing deleted. What we do: CHANGELOG **Changed**; the job deletes those
  members through its own session. Accepted; a re-shape if the owner wants a Python opt-out.
- **RISK-3** The version `get_graph` returns differs in form from the one the walk relies on, so
  D-1 makes unchanged saves conflict. Likelihood low (both read the graph's version triple). Caught
  by the existing nesting tests and the Fuseki race test before merge.
- **RISK-4** Other open changes (`fine-grained-access`, `second-store`, …) edit `router.py`,
  `write_guards.py` or `session.py`: a rebase conflict, no behaviour risk. The lead rebases.
- **RISK-5** (closed) DEC-4 left unconfirmed: the owner confirmed it on 2026-11-29.
- **RISK-6** D-2 widens who may call the private `_rely_on` (the pin of
  `test_private_transaction_pieces.py`). Who: the next reader of the transaction's private pieces;
  how badly: a guard reached by a second path. What we do: the widened pin names DEC-2, and the
  private-pieces table of `data-flows.adoc` lists it; `_rely_on` stays private. Accepted by the
  owner, 2026-11-30.

## Tests

Tier unit unless named. Test first: each red before its code (T1, T3, T4 and T6's existing tests
are pins: green before, and they must stay green).

| Id | Proves | File |
|---|---|---|
| T1 | the issue's race (pin): T2 reads, the other writer changes S's member class and commits, T2's commit is a `Conflict`; S keeps `Author`, P does not hold S | `tests/unit/collaboration/test_collaboration_nesting_adversarial.py` |
| T2 | the window (red today): `FakeStore.after_read(S, …)` commits S's member-class change right after `_unlike_nested`'s read; `Conflict` naming S, P not stored | same |
| T3 | the pin for `_require_nested_alike` (D-2), the issue's two-transaction shape applied to the cascade; green before and after D-2, no race claimed: L1 and L2 built with `collections_put`/`tree`, as `test_collaboration_nesting_adversarial.py` l.385 does; `before(store, "update", …)` (`collaboration_data.py` l.152) runs a guard-less write of L2 with member class `Author` through a plain `fake_session(store, tenant_iri=TENANT)` `replace_graph`, as `regenre` (l.126) does (a guarded save of L2 is refused: L1 holds it); `Conflict` with `iris == (L2,)`, L1 and L2 stored | `tests/unit/collaboration/test_collaboration_cascade.py` |
| T4 | T1 on Fuseki: a parameter `a-holder-loses-to-a-member-class-change` of the existing race test, with its own branch: inside `session.transaction() as t`, `t.replace_graph(A, nesting(A, B))`, then the other writer commits B with member class `Author` (`session.replace_graph`); `Conflict` with `refused.value.iris == (B,)`; A does not hold B; B's member class is `{"Author"}` | `tests/integration/store/test_collaboration.py` |
| T5 | a Python `kit.collaboration(…).delete_cascade` over a service-written member is `BadQuery` naming the class, and nothing is deleted; a member the caller may not delete is still `Forbidden` (the order of D-3) | `tests/unit/api/test_cascade_delete_route.py`, beside the DEC-13 tests, on their `written` fixture (no new generated schema: TC-28 caps the generator users) |
| T6 | the route's existing DEC-13 tests unchanged (`test_cascade_delete_route.py` l.242-290, pin); new, red today: on a three-root service (`served(authors_by_service, toolkit=ToolkitSettings(limits=LimitSettings(max_roots=3)))`, as l.186-191 builds one), a shelf of authors (`member_class="Author"`) naming four authors made with `stored_author` (every `Author` is service-written in that schema) answers 413, not 400 (today the route reads heads and answers 400 first); nothing is deleted; and `shelves.scene.service.store.sent("query")` (a `FakeStore`, `tests/toy_service.py` l.236) holds no heads query sent by the request, as TC-36c checks with `HEADS` | `tests/unit/api/test_cascade_delete_route.py` |
| T7 | stage 2, option 1: a hand-built context raises `RuntimeError` on `rely_on_absent`; `Transaction._context`'s does not (the existing l.94 test, renamed) ; the write guard with a hand-built context on a member-class change raises it | `tests/unit/persistence/test_session_absence_guard.py`, `tests/unit/collaboration/test_write_guards.py` |

No test is moved in stage 1. Rewritten: `test_private_transaction_pieces.py`'s `_rely_on` entry
(D-2; still in the unit lane, still pinning every caller of the private pieces). T4 adds a
parameter to an integration test (the `make test-containers` lane).

## Open Questions

None. DEC-2, DEC-3 and DEC-4 were decided by the owner on 2026-11-29 (`inputs/qa.md`).
