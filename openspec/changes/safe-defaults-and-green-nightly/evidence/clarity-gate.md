# Clarity gate of safe-defaults-and-green-nightly

The PLAN pair (`design.md` + `tasks.md`), scored by the planner with the full 13-item checklist and
the 6-criterion rubric of `clarity-gate`. Acceptance at 8.8 or above (R-0005). At most two runs;
run 2 reads only the gaps run 1 listed.

run 1, 2026-12-04, 8.68/10, fail (below 8.8)
run 2, 2026-12-04, 9.00/10, pass

## Scores

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 8.5 | 9 |
| Specificity | 0.20 | 8.5 | 9 |
| Consistency | 0.15 | 9 | 9 |
| Structure | 0.15 | 9 | 9 |
| Disambiguation | 0.15 | 9 | 9 |
| Reference clarity | 0.10 | 8 | 9 |
| **Weighted** | | **8.68** | **9.00** |

Minimums for SMALL met in run 1: 6 anti-pattern rows (3 needed), 14 error-matrix rows (3), 2 worked
examples (1). Checklist items 1, 5 and 12 failed in run 1; all 13 pass in run 2.

## Gaps of run 1, folded in once

| # | Gap | Fold-in |
|---|---|---|
| G1 | D-2: `open_schema_session(..., **rest)` contradicted "no `**kwargs`" | the full signature listed, no `**kwargs` |
| G2 | D-2 and 1.6: the public API entry was conditional ("if it is generated") | `rdf_persistence/__init__.py`, `test_public_api.py`, `make docs-reference` named |
| G3 | D-3 and 1.1: "an idle machine" | no other test run; load averages before and after recorded |
| G4 | D-4: "rounded up to 30 s", candidates found "by grep", a test under 40 s unhandled | next multiple of 30 s; `ast-grep` on `main([...])` more than once or a subprocess; under 40 s no mark; over 600 reported |
| G5 | D-5: how shard coverage reaches the combine job | artifact names, `include-hidden-files`, `pattern` and `merge-multiple`, as `nightly.yaml:61-75` |
| G6 | D-6 and 1.7: "the access page that covers tenant grants", "its tutorial page" | `user-manual/tenants.adoc` "Create a tenant", `tutorials/toy-service.adoc` |
| G7 | 1.4: "the seven rows ... that do not need HTTP" (five do) | five rows named, plus `["*", "founder"]`, `global_roles=None`, a case mismatch |
| G8 | 1.5: "`actionlint` or `gh workflow view`" (not installed; a choice) and "about a third" | a `yaml.safe_load` tooling test; 25 % to 42 % of the tests in shard 1 |
| G9 | tasks cited D-n and DEC-n without anchors (item 12) | `design.md#d-n` links on every task; explicit `### D-n` headings; DEC-n linked to `proposal.md#key-decisions` |

No gap accepted as a `DEC-`; none open.

## Fresh reviewer (2026-12-04)

Full gate (13 items, 6 criteria), after an attack on `proposal.md`, `design.md`, `tasks.md` and the
three `specs/` deltas, with the code claims checked in this worktree at `68e2c6045`. Minimums for
SMALL are met (6 anti-patterns, 14 error rows, 2 worked examples). Items 1, 3 and 5 fail on the
findings below.

### Attack findings

| # | Where | Finding (checked in the code) | What the fix needs |
|---|---|---|---|
| R1 | D-2 last bullet; spec `rp-aggregate-store` "the kit and the factory agree" | `Tenancy.__init__` has no `keys` argument (`tenancy.py:132-155`); it derives `aggregate_keys(mapper.view)` itself into the private `_keys` (`tenancy.py:189`). The kit cannot hand it the bundle's `keys` without changing `Tenancy`'s signature, a no-go, and the scenario "Tenancy holds the keys ... of the bundle" can only be checked through a private attribute. | Say the kit passes the bundle's `removals`, `dependent_records` and `dependence`, and `keys` stay derived inside `Tenancy` by the same `aggregate_keys`; rewrite the scenario to observable behaviour (a duplicate ISBN and a referenced author refused through the kit and through `open_schema_session`, same error). |
| R2 | D-1 first bullet; task 1.3 test | A multivalued slot with no `ifabsent` is generated as `Optional[list[str]] = None` (for example `rp_core_services.py:59`), not `[]`; `ifabsent: string()` would give `['']` (`pydantic_split.py:560-570`). The 1.3 test `tenant_creator_roles == []` stays red. | Test `is None`; `require_tenant_creator` passes `settings.tenant_creator_roles or ()`; one error-matrix row for `None`. |
| R3 | D-3, D-4 timing commands | `pytest.ini` sets `timeout = 120`, `timeout_method = signal`: the profiled run (cProfile overhead) of a test that already passed 120 s, or any candidate over 120 s, is killed and leaves no measurement. `python -m cProfile` is a bare `python` (AGENTS). | Add `--timeout=0` to both commands; write `uv run python -m cProfile ...`. |
| R4 | D-5 bullet "`test_lanes.py` ... must pass it unchanged"; task 1.5 | `test_lanes.py` checks only the targets in `LANES`, `PARALLEL_LANES`, `LANES_WITHOUT_CONTAINERS` and `QUEUED_LANES` (lines 19-44, 168, 238). A new `test-generator-ci` is checked by none: quarantine, queue prefix, `$(PARALLEL)`, the e2e ignore and the line budget go unguarded. | 1.5 adds `test-generator-ci` to those lists (as `test-unit-ci` is) and lists `test_lanes.py` among its files. |
| R5 | D-2 public API bullet; task 1.6 files | Two new names in `__all__` break `tests/unit/package/test_public_surface.py` (`NAMES = 180`, `tests/fixtures/public-surface.json`), and `make refresh-surface` is reserved for a deliberate move (`Makefile:147`). Neither is in 1.6. Whether `SessionInvariants`, the return type of a public function, is public is not said. | List both files, say how the rows are added (by hand, `NAMES` raised by the names added, diff reviewed), decide `SessionInvariants`. |
| R6 | D-2 `schema_invariants` | `ReferencedRemovals(view, limits)` requires a `LimitSettings` (`referenced_removals.py:26`); `limits=None` is unspecified. "That field's empty value" is named only for `removals`. | `limits or LimitSettings()`; empty values `keys=()`, `removals=None`, `dependent_records=()`, `dependence=()`. |
| R7 | RISK-1, error-matrix row "restore route forgets"; D-6, 1.7 | Both promise a note in "the access page" (`user-manual/access.adoc`), which no task edits. `user-manual/serve.adoc:124-130` shows a `ServiceSettings` that, after the change, serves a service where nobody can create a tenant; not in 1.7. The environment form of the setting (`settings_from_env`, a JSON list) is documented nowhere. | Add `access.adoc` and `serve.adoc` to D-6 and 1.7 (or drop the access-page promise), and one line on the environment variable. |
| R8 | spec `rp-developer-checks` "A test cannot hang"; proposal What Changes | The MODIFIED text silently drops the old "unit-test job ... 60 minutes" exception. True of the workflows today (no 60-minute job), but unannounced. | One line in What Changes saying the stale exception goes. |
| R9 | D-4 tooling test | A `timeout` mark can stand on a class or as module `pytestmark`; the text reads as functions only. | Say the test reads function, class and module marks. |

Claims verified true: `router.py:878-879`, `kit.py:309-315`, the `.importlinter` theme order
(collaboration reaches persistence, schema, its own `referenced_removals` and `discussion`),
`__init__.py:312,516`, the `nightly.yaml` shard and combine pattern, `pytest-split` 0.11 installed,
every `rp-manifest.json` input inside D-5's globs, the toy schema's `isbn_key`, refusing `Author`
and discussion import, `testing.adoc:109`, the test id of F-P7-010, every HTTP test fixture derived
from `tests/toy.py` `SETTINGS` (`library_settings` copies it).

### Scores

| Criterion | Weight | Score |
|---|---|---|
| Actionability | 0.25 | 8.5 |
| Specificity | 0.20 | 8.5 |
| Consistency | 0.15 | 8 |
| Structure | 0.15 | 9 |
| Disambiguation | 0.15 | 8.5 |
| Reference clarity | 0.10 | 9 |
| **Weighted** | | **8.55** |

### Verdict

**Fail (8.55, below 8.8).** R1 to R5 would stop or mislead a builder (a red test that cannot turn
green, a timing run that kills itself, unguarded or unlisted files). Each fix is a line or two;
with R1 to R6 folded in, the PLAN reaches 9. A re-check reads only those rows.

Question for the owner (R-0014), on R1: the kit cannot pass the bundle's keys to `Tenancy` without
changing its signature. (a) **recommended**: keep the no-go; `Tenancy` keeps deriving keys with
the same function, the kit passes the other three, and the scenario proves agreement by
behaviour; no caller changes. (b) add an optional `keys` argument to `Tenancy` (default: derived,
as today), which softens the no-go on `Tenancy`'s signature but lets `without={"keys"}` reach the
kit.

## Fresh reviewer, run 2 (2026-12-04)

Read only R1 to R9 in the unstaged diff of `proposal.md`, `design.md`, `tasks.md` and
`specs/rp-aggregate-store`. Each is folded in:

| # | Fold-in | Checked |
|---|---|---|
| R1 | LD-1 in D-2 (option (a)); spec text and scenario by behaviour; 1.6 puts that scenario in `tests/feature/` | `KeyConflict` exists (`core/domain/exceptions.py:43`) |
| R2 | `None` means empty; `or ()`; error row; 1.3 and 1.4 tests | as generated (`rp_core_services.py:59`) |
| R3 | `--timeout=0` on every timing command; `uv run python -m cProfile` | |
| R4 | `test-generator-ci` in `LANES`, `PARALLEL_LANES`, `LANES_WITHOUT_CONTAINERS`, not in the unit-only checks | `QUEUED_LANES` is built from `PARALLEL_LANES` (`test_lanes.py:238`) |
| R5 | three public names, `SessionInvariants` with its reason; surface rows by hand, `NAMES` + 3, no refresh | |
| R6 | `limits or LimitSettings()`; the four empty values | |
| R7 | `access.adoc`, `serve.adoc:124-130`, `RP_TENANT_CREATOR_ROLES` in D-6, 1.7 and 1.3 | prefix `RP_` (`environment.py:19`) |
| R8 | one line in What Changes | |
| R9 | function, class and module marks; tests in 1.2 | `testing.adoc#slow` anchor exists |

| Criterion | Weight | Score |
|---|---|---|
| Actionability | 0.25 | 9 |
| Specificity | 0.20 | 9 |
| Consistency | 0.15 | 9 |
| Structure | 0.15 | 9 |
| Disambiguation | 0.15 | 9 |
| Reference clarity | 0.10 | 9 |
| **Weighted** | | **9.00** |

**Verdict: pass (9.00).** Small point left, not blocking: a few edited lines of `tasks.md` (1.2, 1.3,
1.5, 1.7) now run past the ~100-column wrap of the rest; rewrap when next touched.

Folded in by the planner (2026-12-04): R1 to R9. R1 as option (a), decided by the lead per the
owner's Q-B1-3 ("breaks no caller"), recorded as LD-1 in `design.md#d-2`.
