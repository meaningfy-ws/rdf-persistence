<!-- Parents: rdf-persistence #652 (a write rule cannot tell that AggregateReader.find hid
     matches). Consumer need (D-12): the first consumer's `v2-06-coverage-and-checks` (TF-1; OQ-1
     options B and C, a server-side lock of a shared fragment), not blocking it today.
     Requirements: `rp-service-api` "A consumer rule finds the aggregates that hold a value";
     `rp-testkit` "A rule is unit-tested with the testkit's reader"; `rp-access` "Access is decided
     per tenant and per aggregate". Architecture: `architecture/access-control.adoc` ("Hidden things
     are counted, never named"). Builds on: archive/2026-11-28-consumer-write-rules (`find`, the fake
     reader). Reconciled with: `catalogue-port` DEC-8 (no hidden count on text reads).
     Seeds: inputs/seed.md. Questions: inputs/qa.md (Q-1 to Q-13). Leak analysis and code facts:
     inputs/leak-analysis.md. -->

# EPIC: write-rule-hidden-matches

## Appetite

SMALL. One stage, one PR. One new call on the reader a consumer rule receives, built on
`Session.find` as `find` is, in a new small module; the three readers bound to the root they guard;
the testkit's fake and its conformance cases; docs. No model, schema, store, query template or
access-rule change, no `make generate`.

## Why

A consumer rule that must refuse a write while *any* other aggregate refers to the root cannot do
so: `reader.find` silently leaves out what the writer may not read, so a hidden referrer lets the
write through (#652). That is a write accepted that the consumer meant to refuse, a fail-open
security gap. The first consumer weighed a server-side lock of a shared fragment and set it aside
partly for this reason (leak-analysis §4).

## Solution outline

- **One question, bound to the root.** The reader answers
  `await reader.any_hidden_referrer(cls, slot)`: whether an aggregate of `cls` that the writer may
  not read refers to the root the rule guards through `slot`. It takes no value, so the caller
  chooses nothing that is asked and cannot probe hidden values (inputs/leak-analysis.md §3).
- **The rule fails closed with two calls.** `find(cls, **{slot: new.id})` for the readable
  referrers it judges one by one, then `any_hidden_referrer(cls, slot)` to refuse when one is
  hidden. `find` itself does not change.
- **The testkit answers it too.** `FakeAggregateReader(..., root=)` answers from its seeded
  unreadable models; conformance cases hold it to the real reader.
- **The leak is written down.** access-control.adoc's hidden-things table gains the call and what a
  refusal tells.

The PLAN: [`design.md`](design.md) and [`tasks.md`](tasks.md).

## Key decisions

Every decision: proposed by the planner and **decided by the owner on 2026-12-01, as recommended**
(DEC-3 knowingly: a refusal tells the writer the class and slot of a hidden referrer). Options and
evidence: `inputs/qa.md`, the question named.

- **DEC-1** (Q-1, Q-10) A new reader call `any_hidden_referrer(cls, slot) -> bool`, bound to the
  root being written or removed; no value is passed. Evidence: leak-analysis §3 (only a question
  about the root itself keeps the caller from choosing what is asked). *Rejected:* a hidden count on
  `find` (breaks every rule; probes text as catalogue-port DEC-8 says); a `count` by any equality
  (dictionary probe of body values); IRI values only (probes hidden references); docs only (the gap
  stays).
- **DEC-2** (Q-2) A yes/no, not a number. Evidence: failing closed needs "any"; `referrers` gives a
  number but never narrowed. *Rejected:* a count by class and slot.
- **DEC-3** (Q-3) Narrowed by class and slot, both required. **Trade-off:** this tells the writer
  more than `referrers` does, whose hidden count ignores narrowing so that the class and slot of a
  hidden referrer stay unknown (access-control.adoc l.214); a refusal here says "a hidden aggregate
  of class C refers to your root by slot s". It is allowed because the consumer's code fixes C and
  s and the writer cannot vary them; the class matches `cls` and its descendants. Evidence:
  access-control.adoc l.221-223 already accepts a comparable class leak. *Rejected:* class only;
  no narrowing (any hidden comment would refuse the write).
- **DEC-4** (Q-4) For aggregate and delete validators, roots removed earlier in the unit of work
  are left out; a hidden root re-pointed *away* earlier is judged as stored (fails closed). Any
  referrer the same unit of work changed earlier and that stands on the root (moved there, or edited
  while there) is missed (RISK-7: only that writer can do it, and it may read what it wrote). A write transformer judges every referrer as
  stored (its context is empty). Evidence: `GuardContext` (`session.py` l.562-590);
  `aggregate_validators.py` l.591; `modify` implies `read` (access-control.adoc l.165).
  *Rejected:* `find`'s rule of leaving out collected roots.
- **DEC-5** (Q-5) Every reader has the call: aggregate validators, delete validators and write
  transformers, each bound to its root. Evidence: one `_Reader`, call sites that know the root
  (leak-analysis §1). *Rejected:* validators only.
- **DEC-6** (Q-6) No absence guard until the commit; one query, read as committed, as `find`.
  Evidence: a rule runs on this side only (user-manual/access.adoc l.404-407). *Rejected:*
  `rely_on_absent` on a no.
- **DEC-7** (Q-7) Land before `catalogue-port` and before `module-size-and-layers`; catalogue-port
  rebases its access-control.adoc row; if `module-size-and-layers` merges first anyway, this diff
  raises `fakes.py`'s ceiling as its DEC-3 requires (tasks 0.1). Evidence: catalogue-port `tasks.md` 2.3 (port parity of
  `Session.find`); its spec deltas name other requirements. *Rejected:* after catalogue-port.
- **DEC-8** (Q-11) `FakeAggregateReader` takes `root=`; without it the call raises `RuntimeError`,
  as a real reader built without a root. *Rejected:* a fake-only third argument.
- **DEC-9** (Q-13) The fake's `find` and its new call match `cls` and its descendants, as the real
  reader does (`listing.py` l.536 `targets=self._family(cls)`; the fake today: `type(model) is cls`,
  `fakes.py` l.632), and `user-manual/access.adoc` l.428 ("found by its own class only", wrong) is
  corrected. *Rejected:* recording the divergence as a fake limit (a rule tested on the fake would
  fail open on derived referrers in production).

## Rabbit-holes

- **Do not make `find` hidden-aware.** Every variant that takes a value is an oracle on what the
  writer may not read (leak-analysis §3, catalogue-port DEC-8).
- **Do not count by `Collaboration.referrers`' rows.** Those include parts' links and comments,
  named by another path (`referrer_naming.py`); the call reuses `Session.find`, so it matches
  exactly what `find(cls, **{slot: root})` matches.
- **Do not re-run rules when a referrer changes.** That is the documented one-sided nature of rules
  (DEC-6), not this gap.

## No-gos

- No change to what `find`, `classes_of` or `aggregate` answer.
- No hidden count or flag on any call that takes a caller-chosen value, a `Contains` or a slot path.
- No number of hidden referrers (DEC-2), no IRI, class or slot of a hidden one in any answer.
- No absence guard at the commit (DEC-6), no re-run of rules on a referrer's change.
- No change to `Collaboration.referrers` or the HTTP referrers route.
- No consumer-specific term in the package, tests or docs.

---

## What Changes

- `AggregateReader` gains `any_hidden_referrer(cls, slot)`; the real reader answers it for the root
  it was built for. A class of a consumer that implements the protocol itself must add the method
  (typing only; CHANGELOG *Added* with that sentence).
- `AggregateValidators.reader`, `DeleteValidators.reader` and `WriteTransformers.reader` take the
  root's IRI as a keyword `root`; the toolkit's call sites pass it.
- `FakeAggregateReader` takes `root=`, and its `find` matches derived classes (a fix, DEC-9);
  `reader_conformance` gains `ROOT_CASES` and `Seeded` optional fields.
- The `find` value checks move to `collaboration/services/find_checks.py` (D-1), still importable
  from `aggregate_validators`.
- Docs: user-manual/access.adoc, user-manual/test.adoc, architecture/access-control.adoc.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-service-api`: a consumer rule learns that a hidden aggregate refers to the root it guards.
- `rp-testkit`: the fake reader answers the same question.
- `rp-access`: what a write rule may learn of hidden aggregates.

## Impact

`rdf_persistence/collaboration/services/aggregate_validators.py`, two new modules
`rdf_persistence/collaboration/services/hidden_referrers.py` and `find_checks.py`, `collaboration/services/write_guards.py`,
`api/services/aggregates.py` (one argument), `testkit/fakes.py`, `testkit/reader_conformance.py`;
tests in `tests/unit/collaboration/`, `tests/unit/testkit/`, `tests/feature/`; the three docs pages;
`CHANGELOG.md`; `tests/audit/scenario-map.csv`.

**As delivered** (PR #679, P-0004): everything above, as planned. The delivery added the following:
- `tests/unit/layout_table.py` (rows for the two new modules);
- `tests/unit/collaboration/reading_helpers.py` (helpers moved out of a test module, which tests
  may not import);
- `tests/unit/collaboration/test_hidden_referrers_adversarial.py` (two tester probes, D-9).

`aggregate_validators` re-exports three helpers rather than four (D-10). Nothing the shape promised
was left out. The review findings under the floor are listed in design.md D-11.
