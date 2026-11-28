> Derives from: EPIC `testkit-store-hook` (proposal.md), GitHub issue #413.

One stage, one PR (`feat(testkit)`), layer: `testkit` only. Each task runs its narrow checks; the
task gate is `make test-changed check-quality`.

## 1. Stage 1: the hook

- [x] 1.1 Test first, in `tests/unit/testkit/test_fakes.py`, then implement
  `FakeStore.after_read` in `rdf_persistence/testkit/fakes.py` (`design.md#decisions` PD-1 to
  PD-3, `design.md#algorithm--approach`, every row of `design.md#error-matrix`). The tests cover
  the spec scenarios "a change planted after a read", "the nth read", "a callback does not trigger
  itself", "a failed read fires nothing", "a mistaken hook", plus: the pinning test (a real
  `Session.get_graph` over `FakeStore` fires the hook, PD-2); the graph returned holds the version
  from before the callback; two hooks on one read fire in registration order; a callback's
  exception leaves the read; calls inside a callback still show in `sent`; an IRI `term` refuses
  raises `ValueError` and arms nothing; a `ContextVar` the caller set is at its default inside the
  callback (PD-3's fresh context). Update the `FakeStore` docstring to name `after_read` and
  `Session.get_graph` as what it matches (RISK-1).
- [x] 1.2 The issue's acceptance in the unit tier (spec scenario "a change planted after a read",
  `design.md#algorithm--approach`, worked example): over the collaboration test fixtures of
  `tests/unit/collaboration/` (a workflow-governed aggregate at `v1`), first arm `after_read` with
  a callback that transitions it through the kit, then read it with `get_graph` (the hook fires on
  this read, which returns `v1`), then `transition` at `v1` raises `Conflict` from its version
  check (`transitions.py` line 115). Arming after the read is wrong: the hook would fire on
  `transition`'s own read and test another path. Depends on 1.1.
- [ ] 1.3 The feature scenario "A change planted between a read and a write" in
  `tests/feature/testkit_faults.feature`, tagged `# spec: rp-testkit / a change planted after a
  read`, with its steps in `tests/feature/test_testkit_faults.py`, over the toy service with its
  relay running and `RUNS` (twenty) runs in a loop, as "The request takes the armed fault" does
  (`design.md#risks--trade-offs` RISK-2). Each run, inside `kit.relay.paused()`: arm
  `after_read(book, callback)` whose callback replaces the book over `scene.http` as Ada; `GET`
  the book (the read the hook fires on) and keep its ETag; `PUT` the book with `If-Match` that
  ETag. Then every `PUT` is answered 409 conflict and no sleep is used. If the `GET` reads the
  book's graph more than once (count with `sent("query")` first), arm `nth` at its last read, so
  the ETag it answers is the old one. Depends on 1.1.
- [ ] 1.4 Docs: a section `[#plant-a-change]` "Plant a change between a read and a write" in
  `docs/modules/ROOT/pages/user-manual/test.adoc`, after `[#hold-writes]`: the example of 1.3, when
  to use it rather than `hold`, counting reads with `sent("query")`, the relay advice (RISK-2), the
  callback's rules (async, no nested `asyncio.run`, its own calls do not count, it runs in a fresh
  context and joins no bus run, no open `hold` on an operation it calls), and that the tenant root
  is not matched (`design.md#error-matrix`). Add `after_read` to the `rdf_persistence.testkit` row of
  `docs/modules/ROOT/pages/architecture/index.adoc` only if that row lists `FakeStore` methods (it
  does not today, so no change there). Gate: `make check-docs`.
- [ ] 1.5 Lead: `make check-all`, then the PR into `develop`. The PR body says `Closes #413` and names
  MWB2 `v2-06-cm-review` D-8, so MWB2 drops its `@needs-testkit-hook` skip when it pins the
  next release, whichever it is (DEC-8). No release task: this change cuts none.

## Roadmap

- [ ] 1.1 · [ ] 1.2 · [ ] 1.3 · [ ] 1.4 · [ ] 1.5 (1.2, 1.3 and 1.4 may run in parallel after 1.1)

## Verification

The spec scenarios of `specs/rp-testkit/spec.md` each have a test (1.1 to 1.3); `make check-all`
green; `openspec validate testkit-store-hook --strict` passes. No existing test moves.
