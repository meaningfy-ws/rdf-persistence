# Seeds: testkit-store-hook

> Secondary input, never groomed or deleted. The EPIC (`../proposal.md`) is the shaped truth.
> Shaped 2026-11-28 by the planner in subagent mode: it could not ask the developer, so each
> developer decision is a provisional `DEC-n` in the EPIC, and the questions are listed below.

## The issue: rdf-persistence#413 (open, filed by the developer for MWB2)

**testkit: a hook between a read and a write, to prove a version conflict deterministically**

> A consumer cannot plant a concurrent change at a chosen point of a service call (after aggregate
> X is read and before it is written), so a version conflict cannot be proven deterministically in
> a test over the testkit. Bus observers run only after a commit, and
> `FakeStore.hold(operation, until)` makes calls meet without ordering which one applies first.
>
> Reproduction: a service moves the members of a collection one by one: for each member it reads
> the aggregate, then calls `Collaboration.transition(iri, to, if_version=<version just read>)`. To
> test that a member changed between its read and its move is reported (the toolkit's `Conflict`),
> the test must move that member elsewhere exactly between the two calls. An observer on an
> earlier member's move fires before the member is read; `hold` on two transitions leaves the
> winner to chance.
>
> Expected: a testkit hook that runs a callback at a chosen store call, e.g.
> `FakeStore.on(operation, nth, callback)` (after the nth `get_graph` of an IRI), or a `hold` that
> releases the held calls in a given order.
>
> Acceptance: GIVEN a service that reads aggregate A and then transitions it at the read version
> WHEN the test registers a callback on the read of A that transitions A first THEN the service's
> transition raises `Conflict`, on every run.
>
> Context: found by a consumer (MWB2, v2-06-cm-review D-8): its "changed meanwhile" batch scenario
> is written and skipped until such a hook exists; no workaround was made.

## What was read

- `rdf_persistence/testkit/fakes.py`: `_Instrumented` (`on(operation, error, times, after)` is
  fault injection, so the name `on` is taken; `sent`), `_Hold`, `FakeStore.hold`, `_gate`,
  `FakeStore.after_update` (an existing one-slot hook, awaited after every successful `update`).
- `rdf_persistence/persistence/services/store.py`: the `Store` port has no `get_graph`; an
  aggregate is read by `query` with a CONSTRUCT.
- `rdf_persistence/persistence/services/session.py`: `READ_GRAPH` (line 160) and
  `Session.get_graph` (line 773), which sends `fill(READ_GRAPH, graph=term(graph_iri(iri)))`;
  the tenant root reads its meta graph instead. Line 1220 uses `READ_GRAPH` for loaded graphs
  (other graph IRIs).
- `rdf_persistence/iris/domain/layout.py`: `graph_iri(root) = root + GRAPH_SUFFIX`.
- `rdf_persistence/collaboration/services/transitions.py` line 114: `transition` reads the
  aggregate with `get_graph` and raises `Conflict` when the held version is not `if_version`.
- Callers of `get_graph` across `collaboration`, `api`, `persistence`, `tenancy` (one read path
  for an aggregate: every service reads it the same way).
- `openspec/specs/rp-testkit/spec.md`: "A test can hold concurrent writes", "A fault test can keep
  the relay out".
- Archived changes `2026-11-26-test-control-testkit`, `2026-11-20-testkit-event-stream`,
  `2026-11-08-testkit-wait-until` (shape and size of earlier testkit work).
- `docs/modules/ROOT/pages/user-manual/test.adoc` `[#hold-writes]`; `tests/feature/
  testkit_faults.feature` and `test_testkit_faults.py` (twenty runs per scenario, RISK-5 there).
- MWB2 (read only): `openspec/changes/v2-06-cm-review/design.md` D-8 and finding T-1;
  `tests/feature/features/cm_review_batch.feature` (scenario "a member changed after the batch
  read it", tagged `@needs-testkit-hook`, skipped by `tests/feature/conftest.py`);
  `mwb2/services/review.py` (`_move_member`: `_read_cm` through `session.get_graph`, then
  `collaboration.transition(iri, to, if_version=version)`, `Conflict` mapped to
  `changed_meanwhile`); `tests/feature/service.py` (each request is its own `asyncio.run` over an
  `httpx.AsyncClient` with `ASGITransport`, and `service.store` is a `FakeStore`).

## What the reading settled

- The batch is one task that reads then writes, member after member. Nothing runs concurrently, so
  a `hold`, ordered or not, has nothing to hold against: the planted change must run *inside* the
  read. The issue's second option is rejected for that reason.
- MWB2's steps are separate `asyncio.run` calls, so registration must be a plain method callable
  from a sync Given step, and the callback must be async, awaited in the loop of the When step.
- The callback cannot use MWB2's sync `service.call` (it nests `asyncio.run` inside a running
  loop); it must use an async client or the kit directly. Guidance for the docs.

## Open questions (one round, for the developer)

- **Q-1** The hook's form: a read-specific `after_read(iri, callback, nth=1)` (recommended) or a
  generic `after(operation, callback, nth, matching=<predicate on the SPARQL>)`.
- **Q-2** An unfired hook: say nothing (recommended; the scenario's Then catches it) or give a way
  to assert that every hook fired.
- **Q-3** The release: in the next MINOR on its own (recommended) or bundled with `kit-api-gaps`.
