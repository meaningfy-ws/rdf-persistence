> Derives from: EPIC `write-rule-hidden-matches` (proposal.md), issue #652. Decisions DEC-1 to
> DEC-9 (proposal.md). Code facts and leak analysis: [inputs/leak-analysis.md](inputs/leak-analysis.md);
> test detail: [inputs/test-design.md](inputs/test-design.md).

## Context

`_Reader.find` asks `Session.find` (no access) and keeps only `_visible` IRIs, so a rule cannot
fail closed (#652). The new call asks the same query with the guarded root as the value and reports
whether a dropped IRI was hidden, never which. `Session.find` matches `cls` and its descendants
(`listing.py` l.536, `targets=self._family(cls)`); the fake matches the exact class only.

## Decisions

- <a id="d-1"></a>**D-1 Two small modules, no cycle.** `find_items`, `refuse_values_not_of_the_slot`,
  `checked_find_values`, `_item_type`, `_adapter`, `SLOT_PATH_MARK` move unchanged
  (`aggregate_validators.py` l.45-124, ~80 lines) to `collaboration/services/find_checks.py` (new).
  `hidden_referrers.py` (new, < 60 lines, `async def any_hidden_referrer(session, context, root, cls, slot) -> bool`)
  imports `find_checks`; `aggregate_validators.py` re-exports the four names two tests import from
  it as `from …find_checks import find_items as find_items` (likewise `refuse_values_not_of_the_slot`,
  `checked_find_values`, `_adapter`), so ruff `F401` passes; `testkit/fakes.py` imports `find_checks`.
  Neither new module imports `aggregate_validators`. `aggregate_validators.py` shrinks by ~50 lines net.
- <a id="d-2"></a>**D-2 Bound at construction.** `reader(..., root: str | None = None)` on the three
  registries; `_Reader` keeps it. `None` makes the call raise
  `RuntimeError("this reader guards no root")`. Call sites: `write_guards.py` passes `iri` (write and
  delete), `aggregates.py` passes `iri` (transformers).
- <a id="d-3"></a>**D-3 The checks are `find`'s**: `find_items(cls, {slot: root})`,
  `refuse_values_not_of_the_slot` (an int slot is `BadQuery`), then `Session.find` (non-root
  `ValueError`, unknown slot `BadQuery`).
- <a id="d-4"></a>**D-4 Hidden means** an aggregate IRI of the tenant whose `may_read(iri)` is false
  and not in `context.removed`. No short-cut for `may_read is None`: the query runs, so the
  refusals are `find`'s in every write, and the loop answers `False` (nothing is hidden). A transformer's
  context is empty (`aggregate_validators.py` l.591) and it runs at plan time, before any step of a
  batch (`aggregates.py` l.371-393): it judges every referrer as stored (DEC-4).
- <a id="d-5"></a>**D-5 CHANGELOG**: *Added* the call, `root=`, the `Seeded` fields, one sentence for
  implementers of `AggregateReader`; *Fixed* the fake's `find` matches derived classes (DEC-9).

## Algorithm / approach

```
any_hidden_referrer(cls, slot):
  root is None            -> RuntimeError
  find_items + type check -> ValueError / BadQuery / TypeError, no query
  for iri in await session.find(cls, **{slot: root}):     # cls and its descendants
      if iri in removed or session.not_aggregates([iri]): continue
      if may_read is not None and not may_read(iri): return True
  return False
```

Read-only, idempotent: one paged query, no cache entry, no `rely_on` (DEC-6).

**Worked example.** Shelf `s1`; books `b1` (readable) and `b2` (hidden from Bob), both
`shelf=s1`; `b3` hidden, `shelf=s2`. Bob replaces `s1`: `find(Book, shelf=s1)` → `[b1]`;
`any_hidden_referrer(Book, "shelf")` → `True` (`b2`); Ada (reads all) → `False`; Bob's unit of work
removing `b2` first → `False`. For `s2`, Bob → `True` (`b3`); by `isbn` → `False`.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| A hidden flag or count on `find` | A separate call with no value | Value probing (leak-analysis §3) |
| Take the root as an argument | Bind it in `reader(root=)` | The caller would choose the IRI |
| Count via `referrer_rows` | Reuse `Session.find` | Same match as `find` |
| Return IRIs or a number | `bool` | DEC-2 |
| Import `aggregate_validators` from the new module | `find_checks.py` | Import cycle (D-1) |

## Error matrix

| Failure mode | Detected by | Handling | Test |
|---|---|---|---|
| Dotted slot; slot not taking a `str` | `find_items`; type check | `BadQuery`, no query | T2 |
| Slot unknown; `cls` no root with a path | `Session.find` | `BadQuery`; `ValueError` | T2 |
| Reader built with no root | `root is None` | `RuntimeError`; the runner wraps it naming the rule (500) | T3, T3b |
| No caller | `may_read is None` | `False` after the query; an unknown slot still `BadQuery` | T2 |
| Hidden referrer removed earlier (validators) | `context.removed` | not counted | T1 |
| Hidden referrer re-pointed away earlier | not excluded | counted as stored (fail closed, RISK-3) | T1 |
| Readable referrer on the root changed earlier in the same unit of work (pointed to it, or kept on it) | store read as committed; `find` drops collected | missed by both calls (RISK-7) | T1 (pins the miss) |
| Transformer in a batch | empty context | every referrer as stored | T7 |
| Hidden referrer of a class derived from `cls` | `Session.find` family | counted (fail closed) | T1, T6 |
| Reference held by a part | slot of the class itself | not seen (docs, 1.4) | none |
| No listings; store down | `Session.find`; store | `RuntimeError` 500; 503 / 404, as `find` | existing |
| Referrer added by another writer before the commit | not guarded | write lands (RISK-4) | none |

## Risks / Trade-offs

- <a id="risk-1"></a>**RISK-1** A refusal tells the writer that a hidden aggregate of a class the
  consumer named refers to its root by a named slot: more than `referrers`' un-narrowed count.
  Certain, low. Accepted (DEC-3); access-control.adoc says why (1.4).
- <a id="risk-2"></a>**RISK-2** If `catalogue-port`'s port filters `Session.find` by access, the call
  answers `False` always. Low, high. Mitigated: T1 and T4 go red.
- <a id="risk-3"></a>**RISK-3** A hidden root re-pointed away earlier still refuses. Very low
  (`modify` implies `read`), low. Accepted.
- <a id="risk-4"></a>**RISK-4** A referrer created by another writer before the commit is missed.
  Low; as today's one-sided rules. Accepted (DEC-6).
- <a id="risk-5"></a>**RISK-5** A consumer's own `AggregateReader` fails its type check. Low, low.
  Mitigated by D-5.
- <a id="risk-6"></a>**RISK-6** Only for library code that calls `add_graph` with an IRI it names
  (HTTP creates mint the IRI, `aggregates.py` l.219, l.375): a refusal tells that a hidden aggregate
  refers to that free IRI (dangling). Low, low. Accepted; documented with RISK-1.
- <a id="risk-7"></a>**RISK-7** A unit of work that changes any referrer of the root (points it
  there, or edits one already there), then writes the root, passes the rule: `find` drops collected
  roots and the new call skips readable ones. Only that writer can do it, it may read what it wrote,
  and it could order the steps the other way. Low, low. Accepted; documented (1.4).
- <a id="risk-8"></a>**RISK-8** Fixing the fake's `find` (DEC-9) changes a consumer test that relied
  on exact-class matching. Low, low (the fake was wrong). CHANGELOG *Fixed*.

## Test design

| Id | Tier, file | Proves |
|---|---|---|
| T1–T3, T3b, T7 | unit, `tests/unit/collaboration/test_hidden_referrers.py` (new) | the call's answers, refusals, unbound reader, the runner's wrapping, the three bindings |
| T4 | feature, `tests/feature/test_write_rule_hidden_referrers.py` (new) | #652's reproduction over HTTP; the value probe stays blind |
| T5 | unit, `tests/unit/testkit/test_fake_reader.py` | the fake's call and derived-class `find` |
| T6 | unit, `tests/unit/testkit/test_reader_conformance.py` | fake and real agree (`ROOT_CASES`, a `Bind` factory) |

Detail per case: [inputs/test-design.md](inputs/test-design.md). No test moves
or is rewritten; existing `find` tests run unchanged, except the fake's, which gain derived cases.

## Delivery decisions

Recorded by the lead on 2026-12-01 (R-0007); the owner may overrule any.

- **D-6 Stage notes (task 0.1).** Branch `feat/any-hidden-referrer` (the owner's name, not
  `feat/write-rule-hidden-matches`) from `develop` `dda336f8c`. The anchors of leak-analysis §1 hold
  (`_Reader.find` l.401, `reader` l.220/309/589, `write_guards.py` l.180/211, `aggregates.py` l.149,
  `fakes.py` l.632, `listing.py` l.536). `module-size-and-layers` has not merged (no ceiling to
  raise); `catalogue-port` has merged its PLAN only, so `Session.find` still ignores access (RISK-2).
  GitNexus impact, none HIGH or CRITICAL: `AggregateReader` and `_Reader` MEDIUM (6 direct, 17 in
  all); `AggregateReader.find` MEDIUM (13 direct); `FakeAggregateReader` LOW (3);
  `run_aggregate_validators`, `run_delete_validators` LOW; the `reader` methods, `Seeded` and
  `run_write_transformers` unresolved by the index, checked by text: `root` is an optional keyword,
  so every existing caller stays valid.
- **D-7 Adversarial tester after 1.1** (the owner's request; the stage-loop condition sets none at
  SMALL): 1.1 adds an access-control boundary, so a tester runs on 1.1's diff right after its
  commit. Its findings are decided with the review's, under the floor.
- **D-8 Sign-off record.** `evidence/signoff.md` came with PR #672, which merged during the stage;
  the branch is rebased onto it, and #672 changed no substance of this PLAN.
- **D-9 The sort of the tester's tests** (step 4; no finding). Kept, each alone covering a branch or
  a decision: a hidden referrer of another tenant does not count (D-4), the call is read-only and
  asks the store once (DEC-6). Deleted: a multi-valued match and paging past the first page
  (`Session.find`'s classes, tested at its tier), a removed hidden referrer beside another one
  (T1's class), a falsy and a failing `may_read` (no error-matrix row; `may_read` returns a bool),
  seven refusal cases (T2's classes).
- **D-10 As built.** `aggregate_validators` re-exports `find_items`, `checked_find_values` and
  `_adapter`; `refuse_values_not_of_the_slot` is imported for its own use, so every name the tests
  import from it still resolves (D-1 named four re-exports).
- **D-11 Review (L2+L3, one pass): no Critical finding, so no fix pass.** Under the floor, one line
  each, kept as follow-ups:
  - W1 `test_hidden_referrers.py` l.84: the "another class" row cannot catch a port that drops the
    class family (RISK-2's area); add a hidden `SpecialIssue` asked as `(Book, "description")`.
  - W2 `reader_conformance.py` l.70, l.243: `Seeded.hidden_derived_iri` is read by no case; check it
    before running the derived case, or drop the field.
  - W3 `test_fake_reader.py` l.99: the book is built with `model_copy(update=…)`; use
    `dune(..., shelf=…)`.
  - W4 `test_write_rule_hidden_referrers.py` l.229-231: the isbn step asserts only "not refused by
    the rule"; assert 201 too.
  - W5 PR body placeholders: filled by the lead (gate report, `detect_changes`, results).
  - S6 a readable derived referrer repeats the "only readable" class (P-0048).
  - S7 the scenario "the fake finds a derived class" is better mapped to T6's
    `find_on_a_root_includes_a_derived_class` too.
  - S8 T2 checks only the exception type; add the message `match`.
  - S9 `access-control.adoc` l.208: the lead sentence "no IRI, no class, no slot" needs "except
    `any_hidden_referrer`, below".
  - S10 `tasks.md` l.104's open item ticked by the lead (the l.428 fix is in 1.4).
  - S11 the re-export shim in `aggregate_validators` could go once two tests import `find_checks`
    (argues against D-1; `module-size-and-layers` may do it).
  - Unexpected (L5): `hidden_referrers._is_hidden` repeats `_Reader._visible`'s check.
