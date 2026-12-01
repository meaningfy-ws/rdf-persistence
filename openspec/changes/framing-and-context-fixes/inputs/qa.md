# Q&A record of framing-and-context-fixes (secondary; never deleted or groomed)

The planner ran as a subagent and could not ask the owner. Each question holds the options read
from the code and the probes, the answer the planner recommends, and its evidence; every answer is
a `DEC-` of `proposal.md` or a `RISK-` of `design.md`. The owner answered every question on
2026-12-01, as recommended (each "Owner's answer" line below).

## Round 1 (2026-12-01)

**Q-1 How do we stop the framing threads racing in pyld's caches (#640)?** pyld 3.3.0 keeps three
unlocked `LRUCache`s at module level; the toolkit calls it from worker threads.
- a. One process-wide lock around every pyld call.
- b. Patch pyld's three caches with a locked `LRUCache` subclass.
- c. Patch them with per-thread caches.
- d. Frame on the event loop, no threads.
- e. Wait for a pyld fix.
**Recommended: a.** It goes red 0/20 and costs 0.18 s against 0.15 s for 400 frames on 8 threads;
b is as safe but 5 to 7 times slower and binds us to pyld's private names, as c does; d blocks every
request while one frames; e: 3.3.0 is the latest release. Evidence: evidence/reproduction-640.md. → DEC-1.
Owner's answer (2026-12-01): as recommended, a.

**Q-2 Where does the lock live, and which calls take it?**
- a. In `persistence/services/jsonld.py`, as locked mirrors of every pyld call the library makes;
  an import contract forbids `pyld` everywhere else in `rdf_persistence`.
- b. Around `Documents.frame` only, as the issue's trace shows.
- c. In each caller.
**Recommended: a.** `triples_of` (writes, file loading) races too (20/20 red); one module is the
JSON-LD path already (PD-6) and the contract stops a new caller from bypassing it. Evidence:
inputs/code-facts.md. → DEC-2.
Owner's answer (2026-12-01): as recommended, a.

**Q-3 Two pyld calls run on the event loop (`expand_iri` for listing filters, `_unknown` on a
refused key). They share the caches, so they need the lock, and may wait for a frame.**
- a. They take the lock and wait; the wait is accepted.
- b. Move them to worker threads (the listing filter path becomes async).
- c. Leave them unlocked.
**Recommended: a.** Measured wait behind 8 framing workers: median 2.1 ms, max 19 ms; b changes a
synchronous filter path for milliseconds; c leaves the race open. → DEC-3, RISK-2.
Owner's answer (2026-12-01): as recommended, a.

**Q-4 How does the first test go red reliably, and stay green without flakes?**
- a. Shrink pyld's caches to 2 entries in the test (monkeypatch), start 8 threads on a barrier,
  100 calls each through the toolkit's seam; assert no call raised.
- b. A tiny `sys.setswitchinterval` with pyld's own cache sizes.
- c. Only an HTTP test of parallel listing pages.
**Recommended: a.** 20/20 red at `Documents.frame` and `triples_of` today, 0/20 with a lock; with
the lock the race cannot happen, so green is deterministic; b went red 4/10; c is kept as one
feature scenario on top. → DEC-4.
Owner's answer (2026-12-01): as recommended, a.

**Q-5 How does the identifier keep `"id": "@id"` in a generated context (#612)?**
- a. Generator rule: a non-identifier slot whose term equals the identifier's term takes its slot
  name as term (`result_id`, `operation_id`).
- b. Annotate the two batch slots `field_name: slot` (D-55): same context, but the Python
  attributes become `WriteOperation.operation_id` and `WriteResult.result_id` (public names).
- c. Rename the alias: the batch route's JSON changes.
- d. A type-scoped context for `WriteOperation` and `WriteResult` (the issue's second option).
- e. Force `"id": "@id"` in `end_schema`, as for `type`: the two slots lose their terms.
**Recommended: a.** It fixes every schema, a consumer's included, whatever the import order, with
no change of a Python, JSON, OpenAPI or TypeScript name, so 0.23.1 stays a patch. Evidence:
evidence/root-cause-612.md. → DEC-5.
Owner's answer (2026-12-01): as recommended, a.

**Q-6 Should generation refuse an alias `id` that is not the identifier?**
- a. No hard rule; refuse only what a cannot resolve: a non-identifier slot *named* like the
  identifier's term (its fallback is the same term).
- b. A hard rule refusing every non-identifier slot whose term is the identifier's.
- c. Neither.
**Recommended: a.** b forces Q-5's b on the toolkit and on any consumer with such an alias; c lets
an unresolvable schema shadow `@id` silently. Schemas without an identifier (`rp_testkit`,
`rp_access_adapters`) keep their `id` property. → DEC-6.
Owner's answer (2026-12-01): as recommended, a.

**Q-7 What does the CHANGELOG say?**
- a. Two *Fixed* entries under *Unreleased* (0.23.1), each naming the affected releases (#640:
  0.20.0 to 0.23.0; #612: 0.21.0, 0.22.0, and 0.23.0 by import order only); released sections untouched.
- b. a, and a "Known issue" line added to the 0.21.0 and 0.22.0 sections.
- c. a, and the missing 0.21.0 entry for the batch write itself.
**Recommended: a.** Keep a Changelog never rewrites a release; the fixed entry tells a reader of
0.23.1 which versions to avoid. c is a separate gap (todo in tasks.md). → DEC-7.
Owner's answer (2026-12-01): as recommended, a.

**Q-8 Risk: what outside this work could change and break it?**
- a. A pyld upgrade renames its private caches: the library is unaffected (it uses public calls);
  the race test fails loudly on its existence check. Mitigation: that check.
- b. A consumer runs a free-threaded Python: the lock then removes real parallelism. Accept: the
  project targets the GIL build; re-open on a measured need.
- c. A consumer schema already relies on `id` meaning `resultId`: none known (the first consumer
  reads no JSON-LD through it). Accept.
**Recommended: mitigate a, accept b and c.** → RISK-3, RISK-4, RISK-5.
Owner's answer (2026-12-01): as recommended, mitigate a, accept b and c.

**Q-9 Risk: who is hurt, how badly, and what do we accept?**
- a. A burst of reads queues on the lock: each request waits for the frames ahead of it. Accept:
  the GIL already serialised them; the probe shows +25 % wall time (0.181 s against 0.145 s unlocked).
- b. The event loop waits for one in-flight pyld call (Q-3). Accept, measured ms.
- c. A consumer regenerates and sees two new terms in its context: no action needed. Accept.
**Recommended: accept a, b and c,** each a RISK with its measure. → RISK-1, RISK-2, RISK-5.
Owner's answer (2026-12-01): as recommended, accept a, b and c.

**Q-10 Release: does this go out as 0.23.1?**
- a. Yes, a patch: no public name, wire format or schema changes.
- b. 0.24.0, with other work.
**Recommended: a.** The brief targets 0.23.1 and both fixes are compatible. → DEC-8.
Owner's answer (2026-12-01): as recommended, a.

## Round 2 (test-scenario interview, 2026-12-01)

Understood so far: one lock in the JSON-LD module, one import contract, one generator term rule;
a patch release.

**Q-11 What must the EPIC prove?**
- a. T1/T2: 8 threads × 100 calls of `triples_of` and of `Documents.frame` with 2-entry caches
  raise nothing (red today); T3: every library pyld call holds the lock; T4: the import contract
  refuses `pyld` outside the module and accepts it inside; T5: concurrent JSON and JSON-LD listing
  pages and JSON-LD creates all answer 2xx over HTTP; T6 to T8: the identifier keeps `@id` in
  both import orders, a slot named like it is refused, a schema without identifier keeps its `id`
  property; T9: every committed context with an identifier maps its term to `"@id"`.
- b. a, plus a performance test of the lock under load in `tests/perf`.
**Recommended: a.** The probe already measured the cost; b adds a slow lane for a number that a
re-opening would measure anyway. → design.md, Tests.
Owner's answer (2026-12-01): as recommended, a.

Added after the independent gate's run 1 (same round, 2026-12-01):

**Q-12 `framed_body` strips minted ids on the event loop, calling `expand_iri` once per node with
an `id` (`documents.py` l.337-354); with the lock, the loop could wait once per node.**
- a. Do the frame, the language strip and the id strip in one worker-thread call.
- b. Keep the strip on the loop; accept a wait per node (each bounded by one frame).
**Recommended: a.** The waits then fall on a worker, the loop keeps only per-request calls; no
behaviour changes. Not re-measured: the probe's per-call wait (median 2.1 ms) stands. → DEC-9, D-5.
Owner's answer (2026-12-01): as recommended, a.

**Q-13 A consumer's own code calling pyld in the same process still races the toolkit's locked
calls.**
- a. Document the toolkit's locked `expand`, `to_rdf`, `from_rdf`, `frame` in
  `rdf_persistence.persistence.services.jsonld` as the path for any pyld call in the process, and
  make importing that module for them a supported path (kept stable); no new public export.
- a'. The same page, documentation only, with no support promise for the module path.
- b. Export the mirrors from `rdf_persistence` (public surface grows).
- c. Say nothing.
**Recommended: a.** The first consumer imports no pyld; a consumer told to use the module needs it
to stay put, and the four signatures are pyld's own; a' is cheaper but leaves the advice unsafe
to follow; b stays open.
→ DEC-10, RISK-6.
Owner's answer (2026-12-01): as recommended, a (the supported import path).
