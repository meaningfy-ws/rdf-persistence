> Derives from: EPIC `testkit-store-hook` (proposal.md), GitHub issue #413.

## Context

`FakeStore` (`rdf_persistence/testkit/fakes.py`) already has two test controls: `on` (faults) and
`hold` (concurrent calls meet), and one bare hook, `after_update`. None of them can run code
between one task's read of an aggregate and its write. The `Store` port has no `get_graph`: an
aggregate is read by `Session.get_graph(iri)`, which sends one `query`, the text
`fill(READ_GRAPH, graph=term(graph_iri(iri)))` (`persistence/services/session.py` lines 160, 785).
Every toolkit service reads an aggregate this way, including `Collaboration.transition`, which
then raises `Conflict` when the held version is not `if_version` (`transitions.py` line 114).

## Goals / Non-Goals

**Goals:** the hook of the EPIC (DEC-1 to DEC-7); the issue's acceptance proven over
`Collaboration.transition`; one feature scenario over the toy service; the docs section.

**Non-Goals:** the EPIC's no-gos. Also no change to `on`, `hold`, `sent` or `after_update`.

## Decisions

- **PD-1** The hooks live in a list on the store, `self._read_hooks: list[_ReadHook]`, one small
  private class per armed hook holding the expected query text, the reads still to see (`nth`) and
  the callback. Several hooks may be armed, on one IRI or several; on one read they fire in
  registration order. Rejected: a dict by IRI, which needs a second rule for two hooks on one IRI.
- **PD-2** The expected text is computed once at registration with the session's own pieces
  (`READ_GRAPH`, `fill`, `term`, `graph_iri`), imported, never copied. A change to the session's
  read text then changes the hook with it, and task 1.1's pinning test (a real `Session.get_graph`
  fires the hook) fails if they ever part.
- **PD-3** "Inside a callback" is a module-level `ContextVar[bool]` (default `False`). The callback
  runs as its own task in a fresh `contextvars.Context()` in which only that flag is `True`:
  `await asyncio.create_task(_run_callback(callback), context=ctx)`, where `_run_callback` awaits
  `callback()`. Tasks the callback starts copy that context, so their calls are inside too; other
  tasks (the relay, a concurrent request) are not. The fresh context is what makes the callback
  "another user": it does not inherit the caller's context variables, in particular the message
  bus's `_run` and `_depth` (`messaging/services/messagebus.py` lines 52-53). Inherited, a callback
  fired by a read inside `MessageBus.handle` would join the caller's run: its commands would count
  towards the caller's `max_messages`, and the commands its observers `send` would be queued to run
  after the caller's handler, that is after the write the test means to refuse. A trace span the
  callback opens starts a new trace. Awaiting the task passes the callback's exception, and a
  cancellation of the caller, through. Rejected: an instance flag, which would also silence a
  concurrent task's reads; setting the flag in the caller's context, which leaks the bus run.

## Algorithm / approach

Registration, `after_read(iri, callback, *, nth=1)`, synchronous:

1. `nth` must be an `int` of at least 1 (a `bool` is refused), and `iri` a non-empty string;
   otherwise `ValueError` naming the value. An IRI that `term` refuses (a space, a `>`) raises its
   `SparqlError`, itself a `ValueError`, from step 2. Nothing is armed in either case.
2. Append `_ReadHook(text=fill(READ_GRAPH, graph=term(graph_iri(iri))), left=nth,
   callback=callback)`.

In `FakeStore.query`, after the result is computed and before it is returned:

1. If the call is inside a callback (PD-3), or the query raised, do nothing more.
2. For each armed hook, in registration order, whose `text` equals the query: decrement `left`.
   Collect those that reach 0 and remove them from the list (disarmed before any callback runs,
   DEC-5).
3. For each collected hook, in order: run its callback as PD-3 says and await it. An exception leaves `query` as is; the hooks still waiting after it in step 3 do not run
   and are not re-armed.
4. Return the result computed before step 1.

The result of a `READ_GRAPH` query is a CONSTRUCT graph, built when rdflib evaluates the query,
so it holds the state before the callback. Task 1.1 pins this: the version the caller reads is
the old one.

Idempotency: a hook fires at most once (it is removed before its callback runs). Registration has
no side effect on the data.

**Worked example (the issue's acceptance, MWB2's scenario).** Book `B` is at version `v1`.
`store.after_read(B, plant)` is armed; `plant` moves `B` through the kit as Ada. The service under
test reads `B` (read 1, outside callbacks): the hook is removed, `plant` runs, and its own reads
and writes of `B` count for nothing, so `B` is now at `v2`. The service gets back the graph and
`v1`. It calls `transition(B, to, if_version=v1)`, whose own `get_graph` reads `v2` and raises
`Conflict`. MWB2 arms the hook on CM-2 in its Given step; in the When step the batch's first read
of CM-2 fires it, and the report says `changed_meanwhile`. If MWB2's authorisation reads CM-2
first, it arms with `nth=2`; `sent("query")` shows the reads.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Copy the `READ_GRAPH` text into the testkit | Import it and the helpers (PD-2) | A copy drifts silently and the hook stops firing |
| Fire on a substring of the graph IRI | Exact text of the read (DEC-3) | Listing and referrer queries name the graph too |
| Run the callback before the read | After it, before the return (DEC-2) | The caller would read the planted state and see no conflict |
| Leave the hook armed while its callback runs | Remove it first (DEC-5) | The callback reads the same aggregate and would fire itself |
| Sleep or poll in the tests | Await the call and assert | The point of the hook is a fixed order |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| `nth` below 1 or not an int; empty `iri` | Registration checks | `ValueError` naming the value; nothing armed |
| An IRI `term` refuses | `SparqlError` (a `ValueError`) at registration | It propagates; nothing armed |
| The matched read fails (fault, `DatabaseGone`) | The query raised | The read raises as today; no count, no callback (DEC-2) |
| The callback raises | Its exception | It leaves the caller's read as that exception; the hook stays disarmed |
| A sync callback (returns `None`, not an awaitable) | `TypeError` from the `await` | It leaves the read as that error; DEC-4 says async only, the type hint says so too |
| The callback reads or writes the same aggregate | The context flag (PD-3) | Not counted, fires nothing; recorded in `sent`, takes armed faults |
| The callback blocks or nests `asyncio.run` | Hang or `RuntimeError` in the consumer's test | Not the fake's to catch; the docs say to use an async client or the kit |
| The hook never fires (wrong IRI, tenant root, `nth` too high) | The consumer's assertion: no `Conflict` | Accepted (DEC-7); the docs show `sent("query")` to count reads |
| A relay or observer task reads the aggregate first | `nth` used up early; the test fails | Docs: arm inside `kit.relay.paused()`; RISK-2 |
| A held `query` (`hold("query", …)`) is the matched read | It waits, then runs | The hook runs after the released read, as for any read |
| The callback calls an operation under an open `hold` | Its call waits at the gate while the caller's read waits on the callback | Not prevented: the hold fills from other tasks or releases at its `timeout`, then `AssertionError` on exit if short. Docs: close the hold before the read that fires a hook |
| The read runs inside `MessageBus.handle` | PD-3's fresh context | The callback's commands start their own run; nothing joins the caller's |
| The session's read text changes | Task 1.1's pinning test fails | Fix the hook in the same PR (PD-2) |

## Risks / Trade-offs

- **RISK-1** The session changes how it reads an aggregate (a second query, a new text).
  Likelihood low, impact: consumer tests that rely on the hook stop proving anything. Mitigation:
  PD-2 and the pinning test; the hook's docstring names `Session.get_graph` as what it matches.
- **RISK-2** A background task (relay, observer) reads the aggregate and uses up a count, so the
  hook fires at the wrong read. Likelihood low (the relay reads activity graphs), impact: a
  flaky consumer test. Mitigation: docs advice; the feature scenario runs twenty times (`RUNS`)
  with the relay running, as the scenario "The request takes the armed fault" does.
- **RISK-3** Consumers count reads they cannot see (a guard reads before a write), so `nth` is
  guessed. Accepted: `sent("query")` shows them, and the docs example arms right before the call.
- **RISK-4** An outside change: a future real-store test needs the same hook. Accepted as a no-go
  now; a `Store` wrapper can come later without changing this method's contract.

How the work succeeds: the issue's acceptance passes over `Collaboration.transition` and the
feature scenario passes twenty times in a row with no sleep. How it fails: a planted change that
does not lead to `Conflict`, a hook that fires twice, or a callback's read that counts. How it is
checked: the unit tests of task 1.1, the scenario of task 1.2, `make check-all`, and MWB2 unskipping
its scenario after the release (DEC-8).

## Delivery decisions

- **D-1** (lead, 2026-11-28) The builder reports of tasks 1.3 and 1.4 lack the test counts of their
  task gate (T1, a missing field; no full lane, no `tail` wait, no `uv sync`). The T1 re-run of the
  task gate is covered by the stage's `make check-all` on the same code, which runs every test the
  task gate selects.
- **D-2** (lead, 2026-11-28) The docs example of task 1.4 armed the hook after the `GET`, so it fired
  on the `PUT`'s own read: a different path from task 1.3's scenario, which it must show. The lead
  moved the arming before the `GET` (`lead-fixed: D-2`).
- **D-3** (lead, 2026-11-28) `_ReadHook` is a plain class, not a dataclass: the model guard test
  refuses `@dataclass` in the package (PD-1 holds otherwise).

Under the floor (review pass L2+L3, PR #485; no Critical finding, none fixed):

- R-1 Warning: no unit test that a caller's cancellation passes through the callback task (PD-3).
- R-2 Warning: no unit test for the error-matrix row "a sync callback raises `TypeError`" (DEC-4).
- R-3 Warning: the registration table's `nth=3` valid case asserts only after the loop, and mixes
  positive and negative paths in one function; the `nth=2` scenario test is exact.
- R-4 Warning: DEC-5's disarm-before-callback is pinned by the collaboration test of task 1.2, not
  in the unit tier.
- R-5 Suggestion: the collaboration `rules` fixture is a third copy (`PR-SSOT-DRY`).
- R-6 Suggestion: the Roadmap line of `tasks.md` was not ticked; closed as bookkeeping with the
  hand-over.
- R-7 Suggestion: `FakeStore.query`'s docstring does not mention the hook; the class and
  `after_read` docstrings do.

## Open Questions

- None. Q-1 to Q-3 were answered on 2026-11-28 (`inputs/qa.md`; DEC-1, DEC-7, DEC-8).
