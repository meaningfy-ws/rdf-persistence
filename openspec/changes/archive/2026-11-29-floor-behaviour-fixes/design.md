> Derives from: EPIC `floor-behaviour-fixes` (`proposal.md`, DEC-1 to DEC-10); issues #252, #189,
> #192, #459, #235, #214, #271.

## Context

Seven issues hold behaviour defects left under review floors; `review-floors` reserved this change
for them (OPEN-1, OPEN-3, OPEN-4). Every item was re-read against `develop` at `8d3a0b1a`
(`inputs/qa.md` Q1.1): none is done. No LinkML model changes, so no `make generate` and no
generated file changes; every task is code, tests and docs.

## Goals / Non-Goals

**Goals:** each in-scope item's new outcome, proven by a test that fails first; TC-36 stable
under load; no test reads `EventHub._queues` or writes `EventHub._max_queue`.

**Non-Goals:** the proposal's no-gos; no query change on the paths #252 b, c and #235 n name.

## Decisions

PD-n are planning decisions taken here; each cites the DEC it implements.

- **PD-1 (DEC-2)** `_types_of` returns `sorted({...})` with no `or [""]`. `_link_rows` then yields
  no row for an untyped root, so `Transaction._links` holds none and `_refuse_links_to_removed`
  (`session.py:2034`) sees nothing, as the store guard's `?referrer a ?class` would not.
- **PD-2 (DEC-3)** `Aggregates.remove(self, tenant, principal, iri, if_version, cls, *, readable=None,
  may_read=None)`. CHANGELOG `### ⚠ BREAKING` under `[Unreleased]`.
- **PD-3 (252-g3)** `referenced_removals.py`: `f"{', '.join(refused)} {'is' if len(refused) == 1
  else 'are'} still referred to"`; `session._veil_in_use`: `"a dependent part of it is"` for one
  IRI, `"a dependent part of each is"` for several. No shared helper: two modules, two layers,
  one line each.
- **PD-4 (189-n)** `_folder_message`'s theme branch reads `f"is not in a theme: a {kind.value}
  target's layer folder is {PACKAGE}.<theme>.<layer>, and the theme is one of {...}"`.
- **PD-5 (189-o)** `mixed_kind_problems` joins with `", "`.
- **PD-6 (DEC-4)** `python_package_problems(view, folder, package, toolkit_packages, generated_by)`
  gains `generated_by: Callable[[str], tuple[str, frozenset[str]]]`: for a package of
  `toolkit_packages`, the file name of that target's root schema and the names of the modules it
  generates (`generated_schemas(load_schema(root), root.parent)`). `_elsewhere_problems` calls it
  only for a module whose package is in `toolkit_packages`, and fails when the module's name is not
  in the set. `steps._generated_by(run)` builds it from `read_targets(run.base / PYPROJECT)`,
  memoised per package within one call of `_hard_problems` (a dict local to the call). On an
  application's run `toolkit_packages` is empty, so `generated_by` is never called. The new
  parameter breaks the one direct call outside `steps.py`,
  `tests/generator/unit/test_ext_pydantic_split.py:992`
  (`python_package_problems(view, beside, ROOT_PACKAGE, ())`): it passes a `generated_by` that
  fails the test if called (a consumer's run never asks). The new failure text is
  `<module> names python_package <package>, whose target <root file name> does not generate it`.
  `rp_access` has its own target, so a mismatch naming `rp_access` is reported today already: the
  red test asserts that exact text (`rp_access names python_package <files package>, whose target
  rp_files.yaml does not generate it`), never only a line naming `rp_access`.
- **PD-7 (DEC-5, DEC-6)** `_refusal_components` keeps its signature and uses
  `FASTAPI_COMPONENTS = ("HTTPValidationError", "ValidationError")`; the algorithm is below. The
  docs (`architecture/api.adoc:217`, `user-manual/access.adoc:337`) say: a clash with a toolkit or
  generated component, another registered class or FastAPI's two names stops start-up; an equal
  shared definition is listed once; the models of the application's own routes are not checked
  and a class named like one replaces it in the document, so name refusal classes `...Problem`.
- **PD-8 (#459 S-1 to S-3, W-4, S-5)** `_accepting_refusals(document: dict[str, object], tags:
  set[str], refs: list[dict[str, str]])` (a `cast` inside, as `_without_item_schemas` does);
  `_listed` returns `list(dict.fromkeys(c for c in registered if c is not Problem))`;
  `install_service`'s `Raises:` gives the `ValueError` its own line; TC-4's docstring says the
  generated cases rarely reach the refusal and the explicit cases prove it; the create and replace
  refusal tests share one helper `_refused_call(refusing, path, method, body, headers)` that does
  the `from_asgi`, `Case`, call and validation; the `refusing` fixture `return`s.
- **PD-9 (#459 W-5)** `test_a_generic_write_answers_the_refusal_problem_too` is parametrised over
  `sorted(ToyService().kit.documents.aggregates)` and finds each aggregate's create (`post`) and
  replace (`put`) by its tag in the document; an aggregate with no such operation fails the test
  (none expected: every aggregate of the toy has both).
- **PD-10 (#459 W-3)** A new test validates the body of a refused create (status 409, `holder`
  set) against the 409 schema of the document built without refusal classes (`ToyService()`), and
  expects it not to conform (the closed `Problem` refuses `holder`). Either schemathesis with the
  unwidened schema or `jsonschema` with the document's components as the registry; the outcome is
  what matters.
- **PD-11 (#459 S-6)** A test rule `always_held` in `tests/toy_service.py` refuses every write
  with `HeldKeyProblem` at 409; registered for `Author`, a replace of a stored author through the
  generic route answers 409 and conforms to the widened document.
- **PD-12 (DEC-7)** `GuardContext` (a frozen dataclass whose `removed` and `read_cache` have
  defaults) gains, as its last field after `read_cache`, `rely_on_absent: Callable[[str,
  Sequence[tuple[URIRef, Node]]], None] = _no_absence_guard` (a module-level no-op), so the four
  direct constructions, all by keyword, keep working unchanged:
  `tests/unit/collaboration/test_aggregate_validators.py:483`,
  `tests/unit/testkit/test_reader_conformance.py:92`,
  `tests/unit/collaboration/test_write_guards.py:190`,
  `tests/unit/collaboration/test_find_adversarial.py:103`. (Placed after `rely_on` without a
  default it would fail at import; with no default at the end it would break those four.) The
  default is safe only because `Transaction._context` always passes its own: a unit test asserts
  that it does. The call is `(class IRI, statements)`: the commit fails if, when its request starts, an
  aggregate graph other than those the transaction writes holds a root typed with that class
  stating every `(predicate, object)`. `Transaction` keeps them in `self._absences` and renders
  them at commit, like `_late_part_guards`, with the transaction's written graphs (every graph in
  `self._roots`: adds, replaces and removes) in `FILTER (?g$n NOT IN (...))`; `$n` is the guard's
  index so no two join. The fragment lives in `session.py`:
  ```
  FILTER NOT EXISTS {
    GRAPH ?g$n { ?holder$n a $class ; $statements }
    GRAPH $registry { ?g$n $p_kind $aggregate ; $p_owned_by ?holder$n }
    FILTER (?g$n NOT IN ($written))
  }
  ```
  A failed absence guard adds no reason to `_diagnose`, so the `Conflict` reads "the commit lost a
  race with another writer; read again and retry" and names no root. `WriteGuards` calls it from
  `_check_held_member_class` when the collection is replaced (`not check.adding`) and its member
  class differs from the stored one, with `(own class IRI, [(v.HAS_PART, URIRef(iri)), (v.NESTS,
  Literal(True))])`. The stored member class comes from `session.root_values(iri,
  [v.MEMBER_CLASS])`, read once per replace of a collection (one more read on that path only).
- **PD-13 (DEC-8, T-4)** `_skeleton` pops every IRI of `context.removed`; `_holders` skips a
  holder in `context.removed`.
- **PD-14 (DEC-8, T-5)** `delete_cascade`, when the stored collection nests, reads the member
  class of each head stored with exactly the collection's class (`session.root_values`, one read
  per nested collection) and raises `StoredDataInvalid(f"the collection {collection} names a
  nested collection of another member class")` before the transaction opens. The nested
  collection is not named: the caller may not read it.
- **PD-15 (DEC-8, T-6)** `_walk_from` is one multi-source breadth-first walk: a single
  `collections.deque` seeded with `(m, m, 0)` for every `new` member `m`, in order, then
  `popleft` and the one shared `reached` set. A walk per start would still return the first
  start's way, not the shortest over all starts; with one queue, the first time `root` is met is on
  a shortest way from any new member, and `origin` names the member that way starts from.
  The 100 000-deep chain tests stay green (iterative, no recursion).
- **PD-16 (DEC-9)** `EventHub.followers(tenant) -> int` returns `len(self._queues.get(tenant,
  ()))`; `EventHub.backlog(tenant) -> int` returns `sum(q.qsize() for q in
  self._queues.get(tenant, ()))`. Neither inserts into the `defaultdict` (use `.get`).
  `tests/events_follow.py`: `listening(hub, tenant, n=1)` and `drained(hub, tenant)` wait with
  `wait_until_async(..., timeout=TIMEOUT, poll_seconds=0.001)` on those reads; every caller of
  `listening`/`drained` (found by grep: about twenty today, in `tests/unit/api/test_events_route.py`,
  `tests/unit/api/test_service_view_guard.py`, the other `tests/unit/api` files and the feature
  steps) passes the tenant (`scene.tenant_iri`). `test_open_event_stream.py:41`, `test_event_stream.py:107,369`,
  `test_event_hub.py:96,109` move to the public reads. `test_events_route.py:166` builds its hub as
  the first TC-36 test does (`EventHub(events=EventSettings(hub_queue_size=2))` set on the kit).
  The private `_max_queue` read in `test_toolkit_wiring_adversarial.py:44` stays: it checks the
  wiring of a setting, not a follower, and is out of #214's scope (stated in the test's docstring).
- **PD-17 (DEC-10)** #271 is planned as an investigation (task 2.6), not a fix: see below.
- **PD-18** The how-to `user-manual/test.adoc#event-stream` "Hear a commit" replaces "(your
  fixture, never a fixed sleep)" by code: `await wait_until_async(following, "the stream follows",
  timeout=3, poll_seconds=0.01)` with `async def following(): return kit.hub.followers(tenant) >=
  1`, and says why: a follower hears only what follows its subscription; `backlog` is named for a
  test that must know the stream took what was offered.

## Algorithm / approach

**PD-7, the refusal components** (`found` starts empty; `taken` are the routes' components):

```
for cls in listed:
    schema = cls.model_json_schema(ref_template=...)
    defs = schema.pop("$defs", {})
    name = cls.__name__
    if name in taken or name in found or name in FASTAPI_COMPONENTS:
        raise ValueError(f"refusal problem {name} is already a component schema")
    found[name] = schema
    for entry, body in defs.items():
        if entry in FASTAPI_COMPONENTS:
            raise ValueError(f"refusal problem {name} brings {entry}, a component FastAPI names")
        held = taken.get(entry, found.get(entry))
        if held is None:
            found[entry] = body
        elif held != body:
            raise ValueError(f"refusal problem {name} brings {entry}, already a component schema with another body")
```

Worked examples: `A` and `B` both bring `Status = {"enum": ["x"]}` → start, `Status` once, both
refer to `#/components/schemas/Status`. `B`'s `Status = {"enum": ["y"]}` → `ValueError` naming
`B` and `Status`. A class named `Book` → today's message. Two distinct classes named
`HeldKeyProblem` → the second raises (`_listed` keeps distinct classes).

**PD-12, the race closed** (S of `Book`, nesting P of `Book`, both read before either commits):
T2 saves P holding S: its check relies on S's version (today's). T1 saves S with member class
`Author`: no stored holder now, so the overlay check passes; S's member class changes, so T1 adds
`rely_on_absent(Shelf IRI, [(hasPart, S), (nests, true)])`. T2 commits first; T1's request starts
with P stored, the absence guard fails, nothing is written, `Conflict`. A retry of T1 reads P and
is refused with `InvalidBody` (today's message). In the other order T2 conflicts on S's version
(today). Same transaction: T1 replaces P without S, then S: P's graph is in `$written`, so the
stored P does not fail the guard, and the overlay already sees P without S.

**#271, the investigation (task 2.6)**, by `superpowers:systematic-debugging`:
1. Discriminate first: give each of the three streams of the test its own failure message (wrap
   each `await` in a check that names `listener`, `bob` or `again`), and log `followers`/`backlog`
   at each step, so any failure of step 2 names its stream.
2. Reproduce, bounded: the lead runs `make test-unit` in the background for the whole loop
   (restarted whenever it ends before the loop does; the one sanctioned load: never `make test`,
   `make test-fast`, `make check-all` or `pytest --testmon`), and beside it a shell loop of
   `uv run pytest tests/unit/api/test_events_route.py -n 8` (xdist on, `pytest-randomly` on, so
   random order). Stop at the first of: 200 runs, 2 hours, or enough failures to name a stream.
   The command, the run count, the failures and the rate go in `evidence/tc36-debugging.md`.
   **If nothing fails by the cap**, stop the loop and go to step 3b: record "not reproduced".
3. Hypotheses, one at a time, each with the evidence that confirms or refutes it:
   - H1: `listening` counts every follower of every tenant, so it can pass on a follower that is
     not `bob` (a stream still leaving); `a1` then goes nowhere and `bob` gets `0 of 3`.
     Evidence: `followers(tenant)` before `bob` opens is not 0.
   - H2 (the lead's): `drained` polls the private queues and passes while `bob` is starved
     between taking `a1` and sending it. Evidence: `bob` fails with `0 of 3` while `backlog` was 0.
   - H3: `again`'s resume (`relayed_since(a1, ...)`) finds nothing under load, so it waits for
     live events that never come. Evidence: the failure names `again`.
   - H4: the listener's own queue (size 2) fills under load, so `a1, *missed` is short and a
     later stream waits for events that never come. Evidence: the listener got fewer than 4.
   3a. With failures: the stream named picks the hypothesis to test first; confirm or refute
   each with its evidence, one at a time.
   3b. Not reproduced: write one deterministic test per testable hypothesis that forces its
   state, no sleeps: H1, a second follower of the tenant kept subscribed while `bob` opens (the
   test asserts `bob` still gets `a1`); H3, after the commits, `relayed_since(a1, ...)` returns
   the missed activities, in order (the test asserts exactly those); H4, the listener's queue
   filled before it reads (the test asserts the stream ends on the full queue, and a resume from
   `a1` returns each missed activity once). H2 is not deterministic (it needs a starved loop):
   evidence only, from step 2. Fix what a test shows; if none fails, record "not reproduced" and
   leave #271 open with that evidence.
4. Fix at the cause in the test (for H1: wait until `followers(t) == 0` before a stream opens,
   then until `followers(t) == 1`; not `>= before + 1`, which a stale stream leaving while the new
   one joins keeps at `before` for ever, attack A-10); if the cause is in the hub, the route or
   `relayed_since`, stop and record a new PD in this file before changing product code (the
   rabbit-hole of the proposal).
5. Accept: the deterministic tests of 3b pass (they are kept); and, after the fix, a loop under
   the same load passes `N` consecutive runs, `N = max(50, ceil(3 / rate))`, `rate` the failure
   rate measured in step 2 (with no failure measured, `N = 50` after the 3b tests). The evidence
   file holds the before and after counts and the hypothesis confirmed or "not reproduced".
   Builder acceptance for a fix in the test: `uv run pytest tests/unit/api/test_events_route.py`
   and `make test-changed check-quality`; the loop is the lead's.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Raise the 30 s timeout or add a sleep to TC-36 | Find which stream waits and why | A longer wait hides the race (DEC-10) |
| Compare `$defs` bodies as JSON text | Compare the dicts | Key order differs, the meaning does not |
| Load every toolkit target's schema in E-2 | Load only the packages a module names, once | A toolkit run has ~20 targets (RISK-3) |
| Put the absence guard on every collection replace | Only when the member class changes | An existing holder with the same class is legal |
| Read the transaction's own writes in the absence guard | Exclude `$written`; the overlay judges them | The guard sees the store at request start |
| Name the holder in the race's `Conflict` | No root named | The holder may be hidden from the writer |
| Keep `hub._queues` reads "just in the helpers" | `followers` / `backlog` | The acceptance of #214 and #271 |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| Untyped root links a root the commit removes | same-commit check, PD-1 | no `InUse`; commit applies (spec scenario) |
| Typed root links a root the commit removes | same-commit check | `InUse` naming the root (unchanged) |
| Positional `readable` to `Aggregates.remove` | Python | `TypeError`; CHANGELOG BREAKING |
| Theme folder wrong | boundary check | `TARGET_KIND` problem naming target, package, kind; nothing written |
| Two technical modules beside domain ones | boundary check | message names `m1, m2` |
| Module names a toolkit package whose target does not generate it | hard check, PD-6 | `PYTHON_PACKAGE_MISMATCH` naming module, package, root; nothing written |
| Named target's root schema does not load | `load_schema` raises | the run fails with the loader's error (as any schema fault) |
| Equal shared `$defs` | `_refusal_components` | start, listed once |
| Different `$defs` body / class name clash / FastAPI name | `_refusal_components` | `ValueError` at start-up naming it |
| Refusal class named like an app route model | not checked | replaces it in the document; docs say so (RISK-5) |
| Member-class change loses to a new holder | absence guard fails at request start | `Conflict`, no root named, nothing written; retry gets `InvalidBody` |
| Member-class change while the same transaction drops the holder | holder graph in `$written` | commits |
| Holder of another class (subclass of the collection class) | not matched (`a $class` exact) | not guarded: #235 o1, a no-go |
| Cascade over a nested collection of another member class | PD-14 | `StoredDataInvalid` naming the collection; nothing deleted |
| A collection removed earlier in the transaction on the path | PD-13 | not on the walk; no false cycle |
| `followers`/`backlog` of an unknown tenant | `.get` | 0, no key inserted |
| A holder whose `nests` is stored in another lexical form than `Literal(True)` | not matched | the mapper writes `Literal(True)`, the form `_skeleton`'s `graphs_with` already relies on; a raw write is out of contract |
| A toolkit module that passed E-2 only because it was weak | `make check-generated` in task 1.4 | RISK-8 |
| TC-36 still flaky after the fix | the `N`-run loop (step 5) | the task is not done; the next hypothesis, within the step-2 cap |
| TC-36 not reproduced in 200 runs or 2 hours | step 2's cap | the deterministic tests of step 3b; "not reproduced" recorded |

## Risks / Trade-offs

- **RISK-1** A consumer calls `Aggregates.remove` positionally. Likelihood low (none found in the
  consumer, Q1.3), impact: a `TypeError` at upgrade. Accepted, CHANGELOG BREAKING.
- **RISK-2** Someone matches the old texts ("is still referred to" for several, the theme message,
  `a,b`). Likelihood low, impact: a test string. Accepted; CHANGELOG `Changed` lines.
- **RISK-3** E-2's extra schema loads slow `make generate`. Likelihood medium, impact small. The
  load is per named package, once per hard check (PD-6). The lead times `make generate` before and
  after in task 1.4 and records both in the PR; above +20 % the lead memoises per run.
- **RISK-4** The absence guard costs the store. Likelihood low: placed only on a member-class
  change, a rare write. Accepted.
- **RISK-5** A consumer's refusal class named `HTTPValidationError`/`ValidationError` stops
  start-up after the upgrade. That class was silently replacing FastAPI's schema: the refusal is
  the fix. The known consumer's refusal classes are named `...Problem` and are not affected
  (`inputs/qa.md` Q1.8). A class named like an application route model stays unchecked (DEC-6).
- **RISK-6** Another open change touches the same files (`second-store`, `fine-grained-access`,
  `graphql-read-api`, `ldes-view`, `test-time-cuts` are open). The lead re-reads the rows of this
  PLAN against `develop` at each stage start and rebases before the stage PR.
- **RISK-8** The stronger E-2 fails one of the toolkit's own modules, which passed only because
  the check was weak (a module whose `python_package` names a target that does not import it;
  attack A-6). Likelihood low to medium, impact: stage 1 blocked. Mitigation: task 1.4 runs the
  hard check over the toolkit's own targets first (`make check-generated`, the lead); a module
  found is fixed in its annotation or the target's table by the lead (a model change: the lead's
  `make generate`), recorded as a delivery decision.
- **RISK-7** #271's cause is in product code (H3: `relayed_since`). Then the fix leaves this
  appetite; PD-17 says stop and decide. Likelihood unknown until step 2.

## Test design per scenario

Each line: spec or feature scenario → test (tier, file) → what fails first.

- rp-reverse-references "an untyped root added in the same commit" → unit,
  `tests/unit/persistence/test_session_referenced_removal.py` (it holds the same-commit tests):
  today raises `InUse`. "a typed root" → existing coverage kept. "the message
  agrees in number" → unit, `tests/unit/collaboration/test_referenced_removals.py`: two roots give
  "are"; plus the veiled text in the session test of `_veil_in_use`.
- `Aggregates.remove` keyword-only → unit, `tests/unit/api/test_iri_policy_adversarial.py` (beside its call at `:257`, which passes
  neither keyword and stays as is): a positional `readable` raises `TypeError`.
- rp-generation "a technical target under no theme" → `tests/generator/unit/test_boundary_check.py::test_a_toolkit_target_whose_segment_before_the_layer_is_no_theme_is_named`
  asserts `a technical target`; "two technical modules" → a new case beside
  `test_a_target_of_technical_and_other_modules_is_refused_naming_the_technical_one` asserting
  `m1, m2`.
- rp-generation "a package whose target does not generate the module" →
  `tests/generator/unit/test_python_package_rule.py`: `rp_access` renamed to the files theme's
  package (`FILES_PACKAGE`); "generates the module" → the existing passing test kept.
- rp-service-api, the five new scenarios → `tests/unit/api/test_openapi.py`, with two test-only
  `Problem` subclasses bringing an enum `Status` (equal / different). W-5, W-3, S-6 →
  `test_openapi.py` and `tests/unit/api/test_contract.py`.
- rp-reference-collections: the race → unit on the fakes,
  `tests/unit/collaboration/test_collaboration_nesting_adversarial.py`, with `raw_and_guarded`
  and two transactions read before either commits (as the "leaf race" test does); "no holder" and
  "in the transaction that frees it" → same file; T-4, T-5, T-6 → the three xfails lose the mark;
  integration on Fuseki: the race scenario in `tests/integration/store/test_collaboration.py` (the guard is
  SPARQL: the fake store must not be the only judge).
- rp-events → unit, `tests/unit/events/test_event_hub.py`, the four scenarios.
- `features/floor_behaviour_fixes.feature` → `tests/feature/test_floor_behaviour_fixes.py`, the
  business-language scenarios (the race and the refusal components).

**Tests moved or rewritten** (each stays in its lane, `make test-fast`/`make check-all` unit lane
unless stated): the three xfail tests (unit, now proving the fix, not the defect);
`tests/events_follow.py` helpers and every caller of `listening`/`drained` (grep) (unit and
feature lanes: still prove the
same event outcomes, now waiting on the tenant's own follower); `test_events_route.py` TC-36 (unit
lane: still proves a full queue ends the stream and a resume gets every missed activity once);
`test_event_hub.py:96,109`, `test_event_stream.py:107,369`, `test_open_event_stream.py:41` (unit:
same assertions through `followers`); `test_a_generic_write_answers_the_refusal_problem_too`
(unit: now every aggregate); the refused create/replace tests (unit: same validation, one helper).

## Open Questions

None blocking. The cause of #271 is unknown by design: task 2.6 finds it (PD-17, RISK-7).

## Delivery decisions

The lead's, recorded for the developer's validation at the end (R-0007).

- **D-1** Tasks 1.3 and 1.4 edit generator inputs (`boundary.py`, `python_package.py`,
  `steps.py`), so they run one after the other in their own worktree,
  `.worktrees/floor-behaviour-fixes-gen` (P-0047), whose commits the lead cherry-picks onto
  `feat/floor-behaviour-fixes`. Serena is active on the main worktree only, so those builders
  read and edit with absolute paths and no Serena (`develop/agents.adoc#serena-worktree`).
- **D-2** The review set follows P-0005 over the workflow's MEDIUM default: stage 1 gets one pass
  of L2 and L3 together; stage 2, the last, gets the full review (L1, L2, L3 as separate passes,
  L4 and L5 as one), which covers its L2 and L3 pass. A checker runs after each stage's fix pass.
- **D-3** Tester: no. The PLAN has no `## Invariants` section and no stage risk asks for one; the
  error matrix rows are each proven by a builder's failing-first test.
- **D-4** Task 1.4's run of the stronger E-2 over the toolkit's own targets (RISK-8) is the
  builder's `make generate` in the generator worktree, then the lead's `make check-generated`
  after the commit; `make generate` is timed before (46 s, no diff) and after (RISK-3).
- **D-5** PD-9's premise "every aggregate of the toy has both" is false: `scans` is written
  through a consumer route (`aggregate_routes("scans", written=False)` in `test_openapi.py`). W-5
  is parametrised over the toy's aggregates minus those that table declares `written=False`, read
  from that one table, so an aggregate that loses a generic write it should have still fails.
- **D-6** PD-16's swap of `kit.hub` at `test_events_route.py:166` cannot work: the relay keeps the
  hub it was built with, so the second TC-36 test's commits never reach the new hub (task 2.5,
  reproduced three times). That test instead builds its own service with
  `ToyService(toolkit=ToolkitSettings(events=EventSettings(hub_queue_size=2)))`, so kit, hub and
  relay share the size and no test writes `_max_queue`. Done in task 2.6, which reworks that test
  for #271; 2.5's grep acceptance is checked after 2.6.

### Stage 1 review (L2+L3, one pass): findings decided

Accepted, re-labelled Critical:
- **F1** (Warning → Critical: it breaks P-0048, a hard rule)
  `tests/unit/persistence/test_session_referenced_removal.py:394`: the typed-root test repeats
  `test_e10_…` (`:173`). Drop it; the untyped case and e10's typed case become one parametrized
  table, each assert with a message.
- **F6** (Warning → Critical: the change made them state behaviour the code does not have)
  the `Raises:` of `service.py:149` and `openapi.py:709`, and `architecture/api.adoc:41`, say what
  PD-7 now does: an equal shared definition is listed once; a different body, a class named like a
  component or another listed class, and FastAPI's two names (as a class or as a definition, any
  body) stop start-up.

Under the floor (not fixed in this change):
- F2 `architecture/generation.adoc:254-260, :415-417` omit E-2's new failure text.
- F3 no test of a `$defs` entry named like a FastAPI component.
- F4 no test that `_generated_by` loads a package once.
- F5 W-3's test does not check that the failure is the refused `holder`.
- F7 no CHANGELOG `### Fixed` line for #252 a.
- F8 `UNWRITTEN` is derived from the path shape, not from the `written` flag.
- F9 the refusal check depends on registration order when one class's `$defs` hold another
  registered class with an equal body.
- F10 `pytest.raises(TypeError)` for `Aggregates.remove` has no `match`.
- F11 the PR's RISK-3 timings name the generator worktree's commits (fixed in the PR body).

### Full review (L1, L2, L3, L4+L5): findings decided

Accepted, re-labelled Critical:
- **G1** (L2 Warning 1 → Critical: the evidence would claim a probe of H1 that cannot fail)
  `test_a_follower_kept_subscribed_does_not_take_a_new_streams_event` waits for two followers, so
  it never uses the one-follower wait H1 blames. The probe keeps a second follower subscribed and
  waits as TC-36 does (`listening(hub, tenant)`), then asserts `bob` gets `a1`. If it then fails,
  H1 is confirmed and step 4's fix goes into TC-36 (wait until `followers == 0`, then `== 1`);
  the evidence file says which.

Decided by the lead:
- **D-7** (L2 Warning 2, rejected) the H4 probe is not a repeat of TC-36: TC-36 reaches the full
  queue by timing, the probe forces it before the stream reads (step 3b planned it). Kept.
- **D-8** (L2 Warning 3) #271: the PLAN says "not reproduced" leaves it open; the developer's
  session prompt says close it. The lead closes it with the evidence and says a recurrence reopens
  it: TC-36's per-stream messages now name the stream and its trace (raised with the developer in
  session).

Under the floor (not fixed in this change):
- L1-1 a hand-built `GuardContext` silently guards nothing (documented default).
- L1-2 `_require_nested_alike` does not `rely_on` the nested heads it reads; a member-class change
  of a nested collection between that read and the commit is not refused (follow-up #517).
- L2-S1 TC-36's `bob` waits at `>= 1` after the listener ends (attack A-10); folded into G1, since
  H1 was confirmed (the exact waits fix it).
- L2-S2, L4-W4 the Fuseki race test branches three ways on one parameter.
- L2-S3 no test of the guard's refusal text counting 0 collections between.
- L3-S1, L4-W2 the alias `Node` reuses rdflib's name; L3-S2 feature steps import `tests/unit`
  helpers (precedent exists).
- L4-W1 a nesting collection's replace reads the same root twice; L4-W3 `heard` catches
  `BaseException`; L4-W5 `problem_bringing` copied in two test files.
- L4-S6 to L4-S13: repeated member-class reads, `_exact_heads` re-implemented, `GeneratedBy`
  re-spelled and targets read twice, `_check_held_member_class` doing two jobs, the author-replace
  test not using `_refused_call`, `FASTAPI_COMPONENTS` placement, TC-36's duplicated trace, the
  feature `World.go` typing and a step name.
