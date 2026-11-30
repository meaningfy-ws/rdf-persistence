# Clarity gate of guard-hardening

PLAN = `design.md` + `tasks.md`, with the spec deltas and `features/guard_hardening.feature`.
Appetite SMALL. Owner rule R-0005: ≥ 8.8 is accepted; small gaps are folded in.

- run 1 (fresh reviewer), 2026-11-29, 8.6/10, fail
  Rubric: actionability 8.5, specificity 8.5, consistency 8, structure 9.5, disambiguation 8,
  reference clarity 9.5. Checked and sound: the race is in `_unlike_nested` (drops the version,
  `write_guards.py` l.459), not in the cascade (removes at head versions, l.274-277); `get_graph`
  and `heads` read the same version triple; T2 can be red with `FakeStore.after_read`; the move
  after `_require_room`/`_require_deletable` is sound and T6's 413 case is red today; five
  `GuardContext` constructions; every line reference.
  Gaps, each folded in:
  1. T6's fixture could not be built (a Book shelf cannot name a service-written Author) → a shelf
     of four authors made with `stored_author`.
  2. The rp-service-api scenario's "no head read" was not asserted → T6 asserts no `HEADS` query
     in `shelves.scene.service.store.sent("query")`.
  3. T3 did not say how to plant L2's change past the guard → a guard-less `fake_session`
     `replace_graph` inside `before(store, "update", …)`, built with `collections_put`/`tree`.
  4. The window between `heads` and `root_values` in the cascade was untreated → error-matrix row
     (`StoredDataInvalid`, as today); the spec delta says "after the cascade's check".
  5. T4 needed its own branch → branch and asserts written.
  6. "cached map" → `functools.cached_property`.
  7. A-3 wording in `evidence/attack.md`.
- run 2 (the same reviewer, run 1's gaps only), 2026-11-29, 9.4/10, pass
  Rubric: actionability 9.5, specificity 9.5, consistency 9, structure 9.5, disambiguation 9.5,
  reference clarity 9.5. All seven gaps closed. One nit folded in: the rp-service-api scenario
  title and the feature comment say "all of them service-written".

Accepted gaps (`DEC-` ids): none.

After the gate, 2026-11-29: the owner accepted DEC-3 and DEC-4 and changed DEC-2 (the cascade's
`_require_nested_alike` relies on its reads too: design.md D-2, task 1.2). Not re-gated, by the
owner's instruction.
