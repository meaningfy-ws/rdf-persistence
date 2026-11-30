<!-- Parents: issues #560 (refresh-map drops rows of other changes), #558 (no fix-spec-links target
     for the archive step), #557 (follow-ups from value-class-mapping's review floor); requirements
     `rp-developer-checks` (the docs checks) and `rp-aggregate-store` "A value maps to and from a
     graph" (whose tests #557 tightens). No consumer need (D-12): toolkit-internal delivery tooling. -->

# EPIC: delivery-tooling-fixes

## Appetite

MEDIUM (re-shaped from SMALL on 2026-11-30, below). Two stages, one PR each. Stage 1: the map
and spec-link checks, the link fixer, the mapper's read-state refactor and the value tests. Stage
2: every unmapped test mapped, its correctness checked, then the map check made strict. No model
change, no `make generate`, no behaviour change of the mapper, no file under an `rp-manifest.json`
`inputs`. Golden-thread parents: the issues and requirements named above. Seeds:
`inputs/seed.md`; questions and the root-cause investigation: `inputs/qa.md`.

**Re-shape, 2026-11-30.** Shaped SMALL, one stage. The owner's decisions changed the bet: DEC-3
maps the ~990 unmapped tests now (a mapping stage of its own), DEC-4 adds the link fixer, DEC-6
refactors the mapper's read walk. The problem and the parents are unchanged; the scope grew by the
owner's choice, so the appetite moved to MEDIUM and the PLAN to two stages.

## Why

Three small frictions that each cost the last deliveries a manual step.

The scenario map (`tests/audit/scenario-map.csv`) drifts from the suite unseen. A change that
renames a test inside its file, or removes it, leaves the row behind; nothing compares the map
with the collected tests, so the drift surfaces only when a later change runs `make refresh-map`
and finds 17 deletions it did not cause (#560, put back by hand in #547). The same run fails on
about 990 tests that never had a row, so its exit status says nothing about the change at hand.

The archive step of skillery's `spec-stewardship` runs `make fix-spec-links`, which this
repository lacks (#558); and nothing would tell us if an archive broke a relative link.

The review of `value-class-mapping` left seven findings under the floor (#557): the refusal tests
do not prove what the scenarios promise, three error-matrix rows have no test, the user manual's
snippet silently drops a book's earlier loaded graphs, and two methods carry a lint exception.

## Solution outline

- **The map is checked against the suite and the specs.** `make check-map` collects the suite and
  fails on a stale row, an unmapped test, a name the specs do not hold, or a row whose level and
  confidence disagree; `make check-all` runs it (DEC-1).
- **The map is groomed, then completed.** The 17 stale rows are re-keyed or dropped (DEC-2); every
  unmapped test is mapped by one rule, and the mapping is checked to be right by a blind second
  mapping of 30 rows per chunk (DEC-3, DEC-8, DEC-9). Then `check-map` is strict.
- **Spec links are checked and fixed.** `make check-docs` fails on a broken relative link in
  `openspec/specs/`; `make fix-spec-links` repairs the `../` depth an archive leaves (DEC-4).
- **The value-mapping tests prove the scenarios, and the read walk carries one state object**
  (DEC-5 to DEC-7).

The PLAN: [`design.md`](design.md) (DEC-1 to DEC-9, D-1 to D-6, error matrix, risks, tests) and
[`tasks.md`](tasks.md).

## Key decisions

Options and reasons in `design.md`. DEC-1 to DEC-9 accepted by the owner on 2026-11-30 (DEC-8
and DEC-9 came with the re-shape).

- **DEC-1** `make check-map` runs in `make check-all`.
- **DEC-2** Re-key the 4 renamed rows, drop the 13 removed, map the replacing test where a scenario
  would be left with none.
- **DEC-3** Map all the unmapped tests now; `check-map` strict (differs from the recommendation).
- **DEC-4** `make fix-spec-links` and the `check-docs` link check; no skillery issue (differs).
- **DEC-5** The equal-literals row is proven with the toy's `Book.authors`.
- **DEC-6** The read state becomes one object; the two `noqa` go (differs).
- **DEC-7** The docs snippet passes the registered loaded graphs plus the new one.
- **DEC-8** The mapping is judged right by the strict check and a blind re-map of 30 rows per
  chunk (27 of 30 to pass); no owner's sample (differs).
- **DEC-9** A test that serves no scenario is level `none` with one of four reasons.

## Rabbit-holes

- Re-grooming the 5447 existing rows: only the 17 stale and 2 unknown-name rows are touched; the
  rest are checked for form by `check-map`, not re-judged.
- Detecting a function renamed inside its file automatically: `check-map` makes the author re-key
  it while the rename is fresh.
- A static (no-collection) map check: pytest-bdd scenarios have no `def` (`inputs/qa.md`).
- Writing spec requirements for the `no requirement yet` tests: listed for the owner, not written.
- Widening the read-state refactor to `_write` or the public `Mapper` API.

## No-gos

- `check-map` in the builders' task gate or CI (DEC-1). Trigger: a stage merges with a bad map
  because its lead skipped `check-all`.
- Dropping, merging or changing a test to make it easier to map.
- A fixer that guesses among several targets (D-5).
- Any change to what the mapper reads or writes; any change to `Mapper`'s public signatures.
- Changing the value fixture schema (DEC-5).

---

## What Changes

- `make check-map` (new): fails on a stale, unmapped, unknown-name or inconsistent map row; part
  of `make check-all`; strict from stage 2.
- `make fix-spec-links` (new): repairs the `../` depth of relative links in `openspec/specs/`.
- `make check-docs`: fails on a broken relative link in `openspec/specs/`.
- `tests/audit/scenario-map.csv`: the 17 stale rows re-keyed or dropped, 1061 rows added (the
  suite had grown from about 990 by stage 2), six of them corrected by the epic review.
- `Mapper._read` and `_value` take one read-state object, a frozen `_Walk` listed in the model
  guard's `HAND_WRITTEN` (private; no behaviour change; D-10).
- `tests/unit/persistence/test_mapper_values.py`: tighter refusals, three new error rows, T6 split.
- Docs: `user-manual/files.adoc`, `develop/index.adoc`, `develop/agents.adoc`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-developer-checks`: three ADDED requirements, "The scenario map is in step with the suite and
  the specs", "Every test is mapped to what it serves" and "Relative links in the living specs
  resolve".

## Impact

`tests/audit/refresh_map.py`, `tests/audit/scenario-map.csv`, `Makefile`,
`docs/tools/check_docs.py`, `rdf_persistence/persistence/services/mapper.py`; tests
`tests/unit/tooling/test_refresh_map.py`, `tests/unit/tooling/test_check_docs.py`,
`tests/unit/persistence/test_mapper_values.py`, `tests/unit/persistence/test_mapper_read_walk.py`
(new), `tests/unit/testkit/test_model_guard.py` (one `HAND_WRITTEN` entry, D-10); docs
`develop/index.adoc`, `develop/agents.adoc`, `user-manual/files.adoc`; `CHANGELOG.md`. No model
change, no `make generate`, no adapter change.

## Reconciliation (P-0004)

What the shape promised, as delivered. Stage 1: PR #578; stage 2: PR #581; archive: PR #582.
Everything promised was built; nothing was dropped. Each difference is in
[`deviations.md`](deviations.md), its decision in `design.md`.

| Shape element | Delivered | PR | Differs |
|---|---|---|---|
| Appetite MEDIUM, two stages, one PR each | Two stages, one PR each, plus the archive PR | #578, #581, #582 | No |
| `check-map` in `check-all` (DEC-1, D-1) | As D-1, plus a level and confidence check | #578 | Yes: DV-2 |
| The 17 stale rows (DEC-2) | 4 re-keyed, 13 dropped, no scenario left without a row; 2 scenario names fixed | #578 | No |
| Map every unmapped test (DEC-3, D-2) | 1061 rows, not about 990; 6 corrected by the review | #581 | Yes: DV-3 |
| Mapping checked right (DEC-8, D-3) | Blind re-map per chunk; A passed, C after one re-map, B decided by the lead | #581 | Yes: DV-4 |
| A test serving nothing (DEC-9) | 15 `none` rows with a fixed reason; no `no requirement yet` left | #581 | No |
| `check-map` strict (task 2.5) | Strict; brief checklist asks each task for its rows | #581 | No |
| Spec-link check and `fix-spec-links` (DEC-4, D-4, D-5) | As planned, plus "inside the repository" | #578, #581 | Yes: DV-5 |
| Value tests prove the scenarios (DEC-5, #557 W1-W3, S4) | T5 to T8 as planned | #578 | No |
| Read state as one object (DEC-6, D-6) | `_Walk`, frozen, listed as hand-written in the model guard | #578 | Yes: DV-1 |
| Docs snippet keeps the loaded graphs (DEC-7, S5, C1) | As planned | #578 | No |
| #560 done (T9) | `make refresh-map` exits 0 and changes no row on develop | #581 | No |
| No-gos (no test dropped or changed to fit the map, no mapper behaviour change, no public signature change, no fixture change, `check-map` out of CI) | Held | all | No |
| Rabbit-holes (no re-grooming of the 5447 rows, no static check, no spec text for `no requirement yet`, no wider refactor) | Held; 28 earlier `low` rows left as they are | all | DV-2 |
| Delivery as planned (stages in fresh sessions, the owner on escalations) | One unattended session for both stages and the close | all | Yes: DV-6 |
