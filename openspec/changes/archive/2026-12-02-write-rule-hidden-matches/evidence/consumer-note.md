# Note for the first consumer: write rules can now fail closed on hidden referrers

**Toolkit change:** `write-rule-hidden-matches` (rdf-persistence #652, PR #679), in the next
release after 0.24.0.
**Your change it serves:** `v2-06-coverage-and-checks`, OQ-1, options B and C (a server-side lock
of a shared fragment).

## What changed

A rule's reader has one new call: `await reader.any_hidden_referrer(cls, slot) -> bool`.
- It answers whether an aggregate of `cls` (or a derived class) that the writer may not read refers
  to the root being written or removed, through `slot`.
- It takes no value: the reader is bound to the root, so a rule cannot use it to probe hidden values.
- The answer is yes or no, never which aggregate and never a count.

To refuse while *any* aggregate refers to the root, a rule makes two calls:
1. `find(cls, **{slot: new.id})` returns the readable referrers, which the rule judges and may name.
2. `any_hidden_referrer(cls, slot)` refuses when a hidden one exists, without naming it.

## What you may need to do

- **Revisit OQ-1.** The reason recorded for setting the server-side lock aside, that a hidden
  referrer would let the write through, no longer holds.
- **A class of your own that implements `AggregateReader`** (rather than using the toolkit's reader
  or `FakeAggregateReader`) must add the method to pass type checking.
- **Unit tests on `FakeAggregateReader`:**
  - pass `root=` to use the new call;
  - the fake's `find` now matches derived classes as the real reader does, so a test that relied on
    exact-class matching now sees derived models too (CHANGELOG *Fixed*).
- **Limits to design around:**
  - a reference held by a part is not seen;
  - a referrer that the same unit of work changed earlier is missed;
  - a refusal tells the writer the class and slot your rule names.

Docs: `user-manual/access.adoc` ("Refuse while a hidden aggregate refers to the root"),
`user-manual/test.adoc`, `architecture/access-control.adoc`.
