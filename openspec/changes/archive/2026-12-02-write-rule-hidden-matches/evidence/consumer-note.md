The toolkit has an answer to TF-1, so the fragment lock (P-8, task 4.2) can fail closed when a CM is hidden.

**Toolkit change:** `write-rule-hidden-matches`, in rdf-persistence#652, delivered by rdf-persistence#679 on develop. It ships in the next release after 0.24.0.
**What it answers here:** `v2-06-coverage-and-checks` TF-1 (task 0.7), and the N-2 half of RISK-2.

## The new call

A rule's reader has one more method:

```python
await reader.any_hidden_referrer(cls, slot)  # -> bool
```

It answers whether an aggregate of `cls`, or of a class derived from it, refers to the root being written through `slot` while the writer may not read it.
- It answers yes or no, never which aggregate and never a count.
- It takes no value: the reader is bound to the root being written, so a rule cannot use it to probe hidden values.
- `find` is unchanged and still leaves hidden aggregates out.

## What it means for P-8 (task 4.2, not built yet)

P-8 can make one more call after step 2, so that N-2 no longer opens the lock without a sound:

1. `old` is `None`, or `fragment_changed` is false: pass, as now.
2. `reader.find(ConceptualMapping, has_target_ontology_fragment=new.id)`, as now.
3. **New:** `await reader.any_hidden_referrer(ConceptualMapping, "has_target_ontology_fragment")`. If it answers `True`, refuse with `fragment-locked` as well.
   - The refusal cannot name that CM (`locked_by` holds only the readable ones). The `detail` can say, for example, "used by CMs you may not read".
4. `reader.aggregate(iri)` and `locking_users`, as now.

Under A-2 the new call always answers `False`, because a fragment's writer reads every CM. It costs one query per changed fragment edit, and it keeps the lock closed if roles or per-aggregate access change later. The unit test that guards A-2 can stay.

In tests, `FakeAggregateReader(..., root=<fragment IRI>)` answers the same question from its `unreadable` models. Without `root=`, the call raises `RuntimeError`.

## Other things to check

- **`FakeAggregateReader.find` now matches derived classes**, as the real reader does (CHANGELOG *Fixed*). A test that relied on exact-class matching sees derived models too.
- **A class of your own that implements `AggregateReader`** must add the method to pass type checking.
- **Limits**, documented in the toolkit's `user-manual/access.adoc`, "Refuse while a hidden aggregate refers to the root":
  - a reference held by a part is not seen;
  - a referrer that the same unit of work changed earlier is missed;
  - a refusal tells the writer the class and slot the rule names.

Toolkit docs: `user-manual/access.adoc`, `user-manual/test.adoc` and `architecture/access-control.adoc`.
