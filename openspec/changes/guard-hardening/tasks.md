> Derives from: EPIC `guard-hardening` (proposal.md), issues #533, #517, #516 (first item). Decisions: DEC-1 to DEC-5 (proposal.md), D-1 to D-6 (design.md).

Every task: the failing test first, in the tier named (a pin test is written first and must pass
before and after); narrow checks `uv run pytest <file>` and `make lint`; task gate
`make test-changed check-quality`. Builders never commit, never run `make generate`, `uv sync` or
the full lanes; the lead does. No model change and no `make generate`: no task edits a file under
an `rp-manifest.json` `inputs`. Commit trace: `Refs: guard-hardening <task> <D-n>`.

How it succeeds and fails, checked before the code (R-0003): each task's Accept names the test that
proves it; T2 must be red on `develop` before 1.1's code, T5 and T6's 413 case red before 1.2's
code, T7 red before 2.1's code; T1, T3, T4 and T6's existing tests pass on `develop` and keep
passing. A pin that is red stops the builder and goes to the lead (D-2: a false premise re-opens
the PLAN).

## 1. Stage 1: the nesting race and the cascade's own check (#517, #516 item 1)

Starts at once. 1.1 ∥ 1.2 (disjoint files), then 1.3.

- [x] 1.1 The nesting save relies on what it read (services; [D-1](design.md#d-1), DEC-2).
  Files: `rdf_persistence/collaboration/services/write_guards.py`
  (`_unlike_nested`, `_collected_or_stored`),
  `tests/unit/collaboration/test_collaboration_nesting_adversarial.py` (T1, T2),
  `tests/integration/store/test_collaboration.py` (T4: one parameter of the existing race test).
  Test first: T2 red; T1 green. Accept: T1 and T2 pass; every existing nesting test unchanged
  and green (RISK-3); T4 written, run by the lead in `make test-containers`.
- [x] 1.2 The cascade relies on its nested reads and refuses service-written members itself
  (services, entrypoints; [D-2](design.md#d-2), [D-3](design.md#d-3), DEC-2, DEC-3). Files:
  `rdf_persistence/collaboration/services/reference_collections.py`
  (`_require_nested_alike`, `delete_cascade`, the service-written check),
  `rdf_persistence/collaboration/services/collaboration.py` (docstring),
  `rdf_persistence/api/entrypoints/router.py` (`_remove_with_members`),
  `tests/unit/collaboration/test_collaboration_cascade.py` (T3, the pin of
  `_require_nested_alike`: green before and after; no race test is added for it),
  `tests/unit/collaboration/test_private_transaction_pieces.py` (the `_rely_on` entry, D-2 step 3),
  `tests/unit/api/test_cascade_delete_route.py` (T5, T6). Test first: T3 green; T5 and T6's 413
  case red.
  `tests/unit/api/cascade_shelves.py`'s `served(schema)` gains an optional `toolkit` keyword
  passed to `ToyService`, for T6's three-root service on the existing schema (no new generated
  schema: TC-28). Accept: T3, T5 and T6 pass; every existing cascade test, the nested one of
  `test_collaboration_nesting_adversarial.py` l.385 included, unchanged and green; the DEC-13 route tests and `test_more_members_than_one_commit_holds_is_refused_before_any_other_read`
  unchanged and green; `make check-architecture` passes (the new import is services → services).
- [x] 1.3 Docs, map, CHANGELOG (lead or docs builder; [D-5](design.md#d-5)), after 1.1 and 1.2.
  Files: `docs/modules/ROOT/pages/howto/reference-collections.adoc` (l.381, l.407),
  `docs/modules/ROOT/pages/architecture/data-flows.adoc` (l.686-689, `_rely_on`'s second caller),
  `CHANGELOG.md` (`### Changed` the cascade, `### Fixed` #517), `tests/audit/scenario-map.csv`.
  Accept: `make check-docs` (checker); one map row per new stage-1 spec scenario.

## 2. Stage 2: a hand-built context fails closed (#533)

DEC-4 option 1, accepted by the owner. Starts on a fresh branch off `develop` after stage 1 merges.

- [x] 2.1 The unwired absence guard (services; [D-4](design.md#d-4) option 1, DEC-4). Files:
  `rdf_persistence/persistence/services/session.py` (l.559, l.583-584, the docstring),
  `tests/unit/persistence/test_session_absence_guard.py`,
  `tests/unit/collaboration/test_write_guards.py` (T7). Test first: T7 red. Accept: T7 passes; the
  four hand-built contexts' tests unchanged and green; the lead re-reads GitNexus impact on
  `GuardContext` after `make reindex` (any symbol beyond the five construction sites goes to the
  developer).
- [x] 2.2 Docs and CHANGELOG (D-5), after 2.1. Files: `architecture/data-flows.adoc`
  (l.565-572, l.691-696), `CHANGELOG.md` (`### Fixed` #533), `tests/audit/scenario-map.csv`.
  Accept: `make check-docs`.

## Open items (R-0012)

- [x] TODO owner: confirm DEC-4. Done 2026-11-29: option 1 (fail closed); DEC-2 and DEC-3 decided
  the same day.
- [x] TODO owner: sign off the scenarios, spec deltas and risks. Done 2026-11-30
  (`evidence/signoff.md`), with the cascade as the second allowed caller of the private `_rely_on`.
- [x] TODO lead: comment on #517 with the finding, then close it with the stage-1 PR and T2's
  red-then-green evidence; tick #516's first box. Why: the race the issue describes sits in
  `_unlike_nested`, not in `_require_nested_alike`, which it names (that one is guarded by its
  removes, and is relied on too by the owner's choice, DEC-2); a reader of #517 must not be misled.
  Done 2026-11-30: commented, closed after #566; #516's first box ticked.
- [x] TODO lead: leave #516 open for its other items (No-gos). Why: DEC-1 takes only its first item.
  Done: #516 stays open.
- [ ] TODO lead, after stage 2: close #533 naming option 1 (fail closed). Why: the issue offered
  three options; its record should say which the owner took.

## Roadmap

- [x] 1.1 ∥ 1.2 · [x] 1.3 · [x] review (L2+L3, one pass) ∥ checker · [x] fix to the floor ·
  [x] `make check-all`, `make test-containers` (T4) · [x] PR stage 1 (#566, #569)
- [x] DEC-4 confirmed · [x] 2.1 · [x] 2.2 · [x] full review of the epic (D-10) ∥ checker ·
  [x] fix to the floor (FR-1..FR-3) · [ ] `make check-all`, `make test-containers` · [ ] PR stage 2

## Verification

Builders: `make test-changed check-quality`. The lead: `make check-all` on the rebased head and
`make test-containers` (T4 is an integration test; no adapter changes); the checker:
`make check-docs`; `openspec validate guard-hardening --strict`. The PLAN is gated
(`evidence/clarity-gate.md`).
