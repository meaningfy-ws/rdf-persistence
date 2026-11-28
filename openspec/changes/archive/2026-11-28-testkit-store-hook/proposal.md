<!-- Parents: openspec/specs/rp-testkit ("A test can hold concurrent writes", "A fault test can keep
     the relay out"); FakeStore in rdf_persistence/testkit/fakes.py. Closes #413. Serves MWB2
     v2-06-cm-review D-8 / finding T-1 (D-12). Seeds and open questions: inputs/seed.md. -->

# EPIC: A test plants a change between a read and a write

**Golden-thread parent:** capability `rp-testkit` (its requirement "A test can hold concurrent
writes"). **Closes:** rdf-persistence#413. **Serves (D-12):** MWB2 change `v2-06-cm-review`, D-8
and finding T-1: the scenario "a member changed after the batch read it" is written and skipped
until this hook exists.

## Appetite

SMALL: one new method on `FakeStore`, the tests that pin it, one docs section. One stage, one PR.

## Why

A service that reads an aggregate and then writes it at the version it read must report
`Conflict` when the aggregate changed in between. Over the testkit a consumer cannot prove that:
bus observers run only after a commit, and `FakeStore.hold` makes concurrent calls meet but cannot
put a change *inside* one task's read-then-write. MWB2's batch move reports "changed meanwhile"
on a `Conflict`, and its scenario for it is skipped.

## Solution outline

`FakeStore.after_read(iri, callback, nth=1)` arms a one-shot hook. After the `nth` read of the
aggregate `iri` (counted from the registration), the fake awaits `callback` before the read's
result goes back to the caller. The callback changes the aggregate through the kit as another user
would; the caller then holds a stale version, and its write is refused with `Conflict` on every
run.

Outcome: MWB2 drops `@needs-testkit-hook` and its scenario runs; any consumer can prove its
version-conflict handling deterministically.

## Key decisions

- **DEC-1** (Q-1, developer 2026-11-28): The hook is read-specific: `FakeStore.after_read(iri, callback,
  *, nth=1) -> None`. A test names the aggregate, never SPARQL text. Rejected: a generic
  `after(operation, callback, nth, matching)` over the payload, which makes the consumer match the
  toolkit's query text; and the issue's name `on`, already the fault-injection method.
- **DEC-2**: The callback runs after the matched read has succeeded and before its result is
  returned, like `after_update`. A read that fails (a fault, a missing dataset) does not count and
  fires nothing. Rejected: before the read, which would let the caller read the new state.
- **DEC-3**: "A read of `iri`" is the exact query `Session.get_graph(iri)` sends for the
  aggregate's own graph. Every toolkit service reads an aggregate through `get_graph`, so the hook
  sees the consumer's read and the toolkit's own (`transition`, `replace`, the write guards).
  `nth` counts from the registration. Rejected: matching any query that names the graph, which
  counts listing and referrer queries too and makes `nth` unpredictable.
- **DEC-4**: The callback is async only (`Callable[[], Awaitable[None]]`), like `after_update`,
  since a planted change goes through the async kit. An exception it raises leaves the read as
  that exception. Rejected: accepting sync callbacks as well.
- **DEC-5**: No re-entrancy. A hook is disarmed before its callback is awaited, and the store
  calls a callback makes (in its task and the tasks it starts) neither count towards nor fire any
  hook. They still appear in `sent`, take armed faults and pass holds, as any call does.
- **DEC-6**: Registration is a plain method, not a context manager, so a sync BDD step can arm it
  and a later step's event loop runs it (MWB2 runs each step in its own `asyncio.run`). Rejected:
  `async with store.after_read(...)`, which cannot span two steps.
- **DEC-7** (Q-2, developer 2026-11-28): An unfired hook is not reported. The test's own assertion catches
  it: without the planted change the write succeeds. Rejected: a returned handle or an
  `assert_fired()`.
- **DEC-8** (Q-3, developer 2026-11-28): Public testkit API under semver (`feat(testkit)`),
  documented in `user-manual/test.adoc`. No release of its own: it ships in whichever release
  comes next. MWB2 unskips its scenario when it pins that release (D-12). Rejected: a dedicated
  release; bundling with `kit-api-gaps`.

## Rabbit-holes

- **Counting reads you did not write.** The toolkit reads an aggregate more often than a service
  author expects (a write guard reads before the write). `nth` is counted over all reads outside
  callbacks, so the docs show how to count them with `sent("query")`, and the example arms the hook
  right before the call under test.
- **The relay and observers.** A relay round or an observer running in another task may read the
  aggregate and use up a count. The docs say to arm inside `kit.relay.paused()` when that matters.
- **The callback's own path.** It must not block the event loop or nest `asyncio.run` (MWB2's sync
  `service.call` does): it uses an async client or the kit.

## No-gos

- No hook over a real store adapter, and no `Store` wrapper that would offer one. The conflict
  logic is proven over the fake; the containers tier proves the adapters.
- No ordered release for `hold`: a sequential service has no second call to order.
- No hook on writes, listings or other operations. `after_update` stays as it is.
- No hook on the tenant root's read (it reads the meta graph); `after_read` of the tenant IRI never
  fires.
- No change to the `Store` port, the session or any service.

---

## What Changes

- `FakeStore.after_read(iri, callback, *, nth=1)`: a new public method of the testkit's fake store.
- `user-manual/test.adoc`: a section "Plant a change between a read and a write", beside "Hold
  concurrent writes".

## Capabilities

### New Capabilities

### Modified Capabilities

- `rp-testkit`: a test can plant a change between a read and a write.

## Impact

`rdf_persistence/testkit/fakes.py` only, plus tests and docs. No dependency, port or wire change.
MWB2 removes its `@needs-testkit-hook` skip after it pins the release.
