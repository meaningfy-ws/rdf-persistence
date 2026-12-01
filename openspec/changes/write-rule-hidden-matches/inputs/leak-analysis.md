# Leak analysis and code facts of write-rule-hidden-matches (secondary; never deleted or groomed)

Read on `develop` at `b57109fbb` (v0.22.0 line), 2026-12-01, by the planner.

## 1. What the code does today

| Fact | Where |
|---|---|
| `_Reader.find` calls `Session.find(cls, **equals)` (no access), then keeps an IRI only if `_visible(iri)` (an aggregate IRI of the tenant and `session.may_read(iri)`), not removed and not collected earlier in the transaction | `rdf_persistence/collaboration/services/aggregate_validators.py` l.401-415 |
| `find` accepts a `Contains` value (case-insensitive substring); only its type check skips it | same file l.119-124; `Session.find` docstring, `persistence/services/session.py` l.1113-1155 |
| `Session.find` ignores Prohibitions ("a hidden duplicate is still a duplicate") | `session.py` l.1125 |
| `may_read` is `None` for a write with no caller (bus handler, `on_commit`, own unit of work): the reader then sees everything | `session.py` l.641-694; `user-manual/access.adoc` l.365-368 |
| One `_Reader` class serves aggregate validators, delete validators and write transformers; each registry's `reader(...)` builds it; the call sites know the root IRI | `aggregate_validators.py` l.220, 309, 589; `collaboration/services/write_guards.py` l.180, 211; `api/services/aggregates.py` l.149 |
| `AggregateReader` is a `Protocol` with `classes_of`, `aggregate`, `find` | `aggregate_validators.py` l.127-161 |
| `FakeAggregateReader(aggregates, *, roots, unreadable=())`; the conformance suite `reader_conformance.CASES` runs on it and on the real reader with one `Seeded` | `testkit/fakes.py` l.582-656; `testkit/reader_conformance.py`; `tests/unit/testkit/test_reader_conformance.py` |
| `GuardContext.removed` (roots removed earlier), `.collected` (roots added or replaced earlier), `.rely_on_absent` (an absence guard checked at commit) | `persistence/services/session.py` l.562-590 |
| `Collaboration.referrers` counts every hidden referrer once, and its count ignores the class and slot narrowing "so narrowing cannot show the class or slot of one" | `collaboration/services/collaboration.py` l.117-146, 308-327; test `tests/unit/collaboration/test_collaboration_referrers_adversarial.py` (`…does_not_narrow_the_hidden_count`) |
| A collection's rule matches are neither listed nor counted when hidden: the rule is written by whoever may modify the collection, "so a count of its hidden matches would tell that caller, slot value by slot value, what it may not read" | `docs/modules/ROOT/pages/architecture/access-control.adoc` l.208-226 |
| Accepted there already: whoever may modify a collection can learn the class of a hidden aggregate whose IRI it holds | same, l.221-223 |
| `aggregate_validators.py` is 738 lines; `module-size-and-layers` (row 35, merges last) splits it in three | `openspec/changes/module-size-and-layers/inputs/survey.md` l.51 |

## 2. Who controls what in a write rule

- The **consumer's developer** writes the rule: the class, the slot, the refusal and its message.
- The **caller** (the writer) controls the body: every slot value of `new`, except `id` on a replace
  (the path's IRI, which it may modify) and on a create (minted by the IRI policy for an HTTP
  create; `rp-iri-policy` "Only IRIs the policy would mint are accepted").
- The caller observes one bit per write: accepted or refused (and the rule's message).

## 3. Does catalogue-port's leak (its DEC-8) apply here?

catalogue-port refuses a hidden count on lookup and summaries because the **caller** chooses the
text: a count of hidden matches of `label CONTAINS "a"`, then `"ab"`, … reveals a protected value
letter by letter (`catalogue-port/proposal.md` DEC-8; `design.md` l.497).

A write rule is consumer code, but a value it passes to `find` usually comes from the body, which
the caller chooses. If the refusal depended on hidden matches of such a filter, the write would be
the same oracle, one bit per attempt:

| Filter a rule might use | Caller controls | What a hidden-aware refusal would reveal |
|---|---|---|
| `find(B, label=Contains(text=new.note))` | the text | a hidden value, letter by letter (catalogue-port's leak exactly) |
| `find(B, identifier=new.identifier)` (a uniqueness check, as the first consumer's `_holder` in `mwb2/services/source_rules.py` l.81-95) | the value | whether a hidden aggregate holds a guessed value (dictionary probe) |
| `find(B, ref=new.other)` with an IRI from the body | the IRI | which aggregates hidden ones refer to (reference probe) |
| `find(B, ref=new.id)` on a replace or delete | nothing: `id` is the root the caller writes | that some hidden B refers to the root it writes, by that slot |

Only the last row keeps the caller from choosing what is asked. It reveals no more than
`referrers` already does for any aggregate the caller may read (its `hidden_count`), plus the class
and slot, which the consumer's code chose and which a refusal message names anyway. So the leak of
DEC-8 does not apply **if** the hidden-aware question is bound to the root being written; it does
apply to any variant that takes a value.

## 4. The first consumer's rule today (evidence only)

The rule of #652 is not written in the first consumer today. `v2-06-coverage-and-checks`
(`design.md` OQ-1, `evidence/revision-1.md` R1-5) names it as option B or C of OQ-1, and
recommends option A (a confirmation in the Web App) partly because "their lock misses the CMs the
writer may not read (`find` sees only readable ones)". The consumer's other `find` use,
`_holder` (`mwb2/services/source_rules.py` l.81-95), is a uniqueness check on body values, which
must stay blind to hidden aggregates (row 2 above).
