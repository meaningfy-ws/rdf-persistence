<!-- Parents: issues #560 (refresh-map drops rows of other changes), #558 (no fix-spec-links target
     for the archive step), #557 (follow-ups from value-class-mapping's review floor); requirements
     `rp-developer-checks` (the docs checks) and `rp-aggregate-store` "A value maps to and from a
     graph" (whose tests #557 tightens). No consumer need (D-12): toolkit-internal delivery tooling. -->

# EPIC: delivery-tooling-fixes

## Appetite

SMALL. One stage, one PR. It touches one audit script (`tests/audit/refresh_map.py`), one docs
check (`docs/tools/check_docs.py`), the Makefile, one test file of the mapper, the scenario map and
two docs pages; it reuses the collection, rename and rewrite logic of `refresh_map` as they are.
No model change, no `make generate`, no production behaviour change, no file under an
`rp-manifest.json` `inputs`. Golden-thread parents: the issues and requirements named above.
Seeds: `inputs/seed.md`; questions and the root-cause investigation: `inputs/qa.md`.

## Why

Three small frictions that each cost the last deliveries a manual step.

The scenario map (`tests/audit/scenario-map.csv`) drifts from the suite unseen. A change that
renames a test inside its file, or removes it, leaves the row behind; nothing compares the map
with the collected tests, so the drift surfaces only when a later change runs `make refresh-map`
and finds 17 deletions it did not cause (#560, put back by hand in #547). The same run fails on
about 990 tests that never had a row, so its exit status says nothing about the change at hand.

The archive step of skillery's `spec-stewardship` runs `make fix-spec-links`, which this
repository lacks (#558). The specs here hold no relative link at all, so a fixer would fix
nothing; what is missing is the guard that would tell us if one ever broke.

The review of `value-class-mapping` left seven findings under the floor (#557): the refusal tests
do not prove what the scenarios promise (the root IRI, the call to use), three error-matrix rows
have no test, and the user manual's snippet silently drops a book's earlier loaded graphs.

## Solution outline

- **The map is checked against the suite.** `make check-map` collects the suite and fails, naming
  each row whose test is no longer collected; it writes nothing. `make check-all` runs it, so
  every stage's gate catches the drift of the stage that caused it (DEC-1).
- **The map is groomed once.** The 4 renamed rows are re-keyed and the 13 removed ones dropped,
  keeping every (requirement, scenario) pair mapped (DEC-2).
- **`refresh-map` speaks about the change at hand.** It lists, and fails on, only the unmapped tests
  of the files changed against `BASE`; the backlog is printed as a count (DEC-3).
- **Relative links in the living specs are checked, not fixed.** `make check-docs` fails on a
  relative link in `openspec/specs/` that does not resolve; skillery is asked to make its archive
  step conditional (DEC-4).
- **The value-mapping tests prove the scenarios.** The refusals match the IRI and the advice, the
  three untested rows get tests, the written graph is compared whole, and the docs snippet keeps
  earlier loads (DEC-5 to DEC-7).

The PLAN: [`design.md`](design.md) (DEC-1 to DEC-7, D-1 to D-4, error matrix, risks, tests) and
[`tasks.md`](tasks.md).

## Key decisions

Proposed by the planner (owner away), each with its options and reason in `design.md`; the PLAN is
built on the recommended option. Status: **proposed — owner to confirm**.

- **DEC-1** `make check-map` runs in `make check-all`, not in the builders' task gate or CI.
- **DEC-2** Re-key the 4 renamed rows, drop the 13 removed, map a successor where a pair would go
  unmapped.
- **DEC-3** The unmapped backlog is known: `refresh-map` fails only on unmapped tests of changed files.
- **DEC-4** A link check in `check-docs` and a skillery issue, no `fix-spec-links` target.
- **DEC-5** The equal-literals row is proven on the shared write path with the toy's `Book.authors`.
- **DEC-6** The two `# noqa: PLR0913` stay, their reason recorded here and cited in the comments.
- **DEC-7** The docs snippet passes the registered loaded graphs plus the new one.

## Rabbit-holes

- Mapping the ~990 unmapped tests: a grooming effort of its own (`test-suite-care`), not this
  stage (DEC-3).
- Detecting a function renamed inside its file and re-keying it automatically: guessing a rename
  from two names is unreliable; `check-map` makes the author re-key it while the rename is fresh.
- A static (no-collection) map check: pytest-bdd scenarios have no `def`; only collection knows
  their ids (`inputs/qa.md`).
- Refactoring `Mapper._read` / `_value` to shed a parameter touches the aggregate path (DEC-6).

## No-gos

- A `fix-spec-links` target (DEC-4). Trigger: a spec in `openspec/specs/` gains a relative link and
  an archive breaks it.
- `check-map` in the builders' task gate or CI (DEC-1). Trigger: a stage merges with a stale row
  because its lead skipped `check-all`.
- Mapping the unmapped backlog (DEC-3).
- Any change to what the mapper does; #557 is tests, a comment and docs.
- Changing the value fixture schema (DEC-5).

---

## What Changes

- `make check-map` (new): fails on a scenario-map row whose test is not collected; part of
  `make check-all`.
- `make refresh-map`: lists, and exits 1 on, only the unmapped tests of files changed against
  `BASE`; prints the count of the others.
- `make check-docs`: fails on a relative link in `openspec/specs/` that does not resolve.
- `tests/audit/scenario-map.csv`: 17 stale rows re-keyed or dropped; rows for the new mapper tests.
- `tests/unit/persistence/test_mapper_values.py`: tighter refusals, three new error rows, T6 split.
- Docs: `user-manual/files.adoc` (snippet, one line), `develop/index.adoc` (the two targets).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-developer-checks`: three ADDED requirements, "The scenario map names only collected tests",
  "Refreshing the map reports the unmapped tests of the change" and "Relative links in the living
  specs resolve".

## Impact

`tests/audit/refresh_map.py`, `tests/audit/scenario-map.csv`, `Makefile`,
`docs/tools/check_docs.py`; tests `tests/unit/tooling/test_refresh_map.py`,
`tests/unit/tooling/test_check_docs.py`, `tests/unit/persistence/test_mapper_values.py`;
`rdf_persistence/persistence/services/mapper.py` (two comments only); docs
`develop/index.adoc`, `user-manual/files.adoc`; `CHANGELOG.md`. No model change, no
`make generate`, no adapter change.
