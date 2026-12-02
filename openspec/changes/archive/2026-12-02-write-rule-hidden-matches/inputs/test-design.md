# Test design of write-rule-hidden-matches (detail of design.md, beyond its byte budget)

Each test one assert per idea; a positive and a negative case per guard.

| Id | Scenario (spec) | Tier, file | Proves |
|---|---|---|---|
| T1 | rp-service-api: hidden refers; only readable; another slot or class; removed earlier; a hidden root re-pointed away earlier still counts; a readable referrer changed earlier in the unit of work (moved onto the root, or renamed while on it) is missed (RISK-7, pinned, one case each); a hidden `SpecialIssue` (derived from `Magazine`) whose `description` holds the root counts for `any_hidden_referrer(Magazine, "description")` | unit, `tests/unit/collaboration/test_hidden_referrers.py` (new): the real reader over a `FakeStore` session with listings and a `may_read`, built as `reading_session` / `reader_of` in `test_aggregate_validators.py` | each case one assert |
| T2 | rp-service-api: a slot that cannot hold the root (`published`, a date; the toy `Book` has no integer slot, `books.py` l.61-81), a dotted slot, an unknown slot, a non-root (`Chapter`); no caller answers `False`; no caller with an unknown slot raises `BadQuery` | unit, same file | the refusal; no query for the dotted and date cases (`counting_queries`, as that file's T-6) |
| T3 | a reader built with no root | unit, same file | `RuntimeError("this reader guards no root")` |
| T3b | the 500 path: a rule calling the call on a reader built without `root`, run through `run_aggregate_validators` and `run_delete_validators` | unit, same file | `RuntimeError` naming the rule, chained to the reader's (the runner's existing wrapping, which the routes answer 500) |
| T4 | rp-service-api: hidden refers (write), delete rule; rp-access: a value probe stays blind | feature, `tests/feature/test_write_rule_hidden_referrers.py` + `.feature` (new): toy service over HTTP, the feature's Bob is the scene's `ada`, banned from `b2` by `tests/scene.py` `ban_reading` | 422 on replace, 409 `refused` on delete, shelf unchanged, no `b2` IRI in a body; the isbn create not refused by the rule |
| T5 | rp-testkit: fake refuses; fake not bound; fake `find` and the call match a derived class | unit, `tests/unit/testkit/test_fake_reader.py` | `True` and a `calls` entry; `RuntimeError`; a seeded `SpecialIssue` found by `find(Magazine, label=…)` |
| T6 | rp-testkit: fake and real agree | unit, `tests/unit/testkit/test_reader_conformance.py` | see below |
| T7 | rp-access: the question is about the guarded root; DEC-5 | unit, `tests/unit/collaboration/test_hidden_referrers.py` | the protocol method's parameters are `(cls, slot)` (`inspect.signature`); each of the three registries' `reader(root=…)` answers for that root (one case each); a transformer's reader counts a hidden referrer even when a delete of it is planned in the same batch |

## T6: conformance with a root to bind

The existing `CASES` take one pre-built reader. The new cases need readers bound to different
roots, so they are a separate tuple with a factory:

- `Bind = Callable[[str], AbstractAsyncContextManager[AggregateReader]]`: a reader bound to `root`.
  `RootCase = Callable[[Bind, Seeded], Awaitable[None]]`; `ROOT_CASES: tuple[RootCase, ...]`.
- `Seeded` gains optional keywords (default `None`; each case calls `pytest.skip` when one it needs
  is `None`, so `test_find_adversarial.py`'s `Seeded` keeps working):
  - `referred`: an IRI that `unreadable` holds on `iri_slot` (and `readable` does not). `iri_value`
    stays held by `readable` only. The toy: `referred=shelf_iri(2)`.
  - `derived_iri`: a readable aggregate of a class derived from `other`, holding `other_slot` at
    `other_value`, as `other_iri` does. The toy: a `SpecialIssue` (`books.yaml` l.96-103, derived from
    `Magazine`, served by its parent's path), `other_slot="label"`, `other_value="Wired"`.
  - `hidden_derived_iri`: an unreadable aggregate of that derived class whose `other_ref_slot` holds
    `referred`. The toy: a second `SpecialIssue`, labelled otherwise (not `other_value`),
    `other_ref_slot="description"` (a `str` slot).
- Cases:
  1. bound to `referred`: `any_hidden_referrer(root, iri_slot)` is `True`;
  2. bound to `iri_value`: the same call is `False` (only `readable` holds it);
  3. bound to `referred`, the other slot `text_slot` (`isbn`): `False`;
  4. bound to `referred`: `any_hidden_referrer(other, other_ref_slot)` is `True` (derived, hidden);
  5. `find(other, **{other_slot: other_value})` (plain `CASES`) is `[other_iri, derived_iri]` sorted:
     red on today's fake (`type(model) is cls`, `fakes.py` l.632), green after DEC-9.
- `test_reader_conformance.py`: `fake_reader(root)` and `real_reader(root)` take the root; the real
  one passes `root=` to `AggregateValidators(...).reader`; `may_read` refuses `unreadable` and
  `hidden_derived_iri`; the fake gets both in `unreadable`. It runs `CASES` with a reader bound to
  `referred` and `ROOT_CASES` with the factories.
