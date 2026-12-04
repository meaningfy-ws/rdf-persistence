# Re-check of the findings (secondary; never deleted or groomed)

RISK-1 of the review: the findings were made at `1431881bb`; this re-check reads `develop` at
`a6768f990` (2026-12-04), in the worktree of this change, with Read, grep, `git log` and `gh run`.

Summary: 5 findings answered (their merged duplicates counted with them). **3 still true, 2
changed, 0 already fixed.** Nothing is dropped from scope; the remedy for F-P7-010 is narrowed.

| Finding (merged) | Verdict | Evidence now |
|---|---|---|
| F-P5-009 (F-P1B-005, F-P3-005): any caller with a valid token creates a tenant | still true | `rdf_persistence/api/entrypoints/router.py:878-879` (`create` takes `as_caller` only, no action), `:913` (the `POST` route); `rdf_persistence/tenancy/services/tenancy.py:443` (`create`), `:487` (only the consumer's root validators can refuse). `openspec/specs/rp-access/spec.md` has no requirement on creation; `rp-service-api` "A consumer enforces its own rules on tenant writes" (`spec.md:170-176`) is the only hook. `rdf_persistence/api/entrypoints/kit.py:673-675`: `restore_tenant` tells the consumer to "apply the consumer's own rule on who may create a tenant", which does not exist. |
| F-P1A-002: `open_session` defaults switch invariants off | still true | `rdf_persistence/persistence/services/session.py:2175-2215` (same lines: `keys=()`, `guards=None`, `removals=None`, `dependence=()`, `dependent_records=()`); `tenancy.py:132-155` (the same defaults on `Tenancy`), `:189` (only `keys` derived from the schema), `:203-235` (`_session`). The service kit wires the rest by hand: `kit.py:287`, `:292-319`. The user manual teaches the open door: `docs/modules/ROOT/pages/user-manual/store-and-read.adoc:72-75`, `:320-323`, `:536-541`. New fact: `.importlinter:51-61` puts `tenancy` below `collaboration`, so `Tenancy` cannot build `ReferencedRemovals` (collaboration) itself; a schema-driven factory must sit in `collaboration` or above. |
| F-P2-001: nightly generator lane red; no generator lane on PRs | changed | The nightly of 2026-12-04 (`gh run` 47249061271, develop `a6768f990`) is **green**: generator job `2720 passed, 1 xfailed in 1146.69s`, against `1682.44s` and `1666.55s` in the two red runs. The failing test is unchanged (`tests/generator/unit/test_lock_step.py:477-496`); between the last red and the green run only `rdf_persistence/schema/services/schema_structure.py` changed (+29/-5, the field naming rule, not `is_lang_range` at `:205-217` on the reported stack). So the failure is a timing failure on the runner that comes and goes, not fixed. The lane is still nightly only: `.github/workflows/ci.yaml:1-27`, `rp-developer-checks` scenario "a PR runs no unit or generator tests"; per-test cap 120 s, `pytest.ini:19-21`; job cap 30 min, `.github/workflows/nightly.yaml:117`. |
| F-P2-002 (F-P3-007, F-P7-014): testing page says the nightly leaves slow tests out | still true | `docs/modules/ROOT/pages/develop/testing.adoc:108-109` ("It leaves the slow tests out too") contradicts `:34-35` ("the `slow` tests included"); `Makefile:288-290` (`test-generator` selects no `not slow`); `test_lock_step.py:477` (`@pytest.mark.slow`). |
| F-P7-010: nightly TypeScript-step timeout | changed (remedy) | The remedy S7 "reuse one bootstrapped generation" is already in place: session-scoped `bootstrapped_template`, `test_lock_step.py:90-98`, since `eb7519445` (2026-11-16, before the review's commit). The failing test still runs the generator CLI four times by design (`:483`, `:486`, `:490`, `:495`), so S7 as written saves nothing for it. What is left: an explicit timeout for whole-pipeline tests, and the hot spot the stack suggests (`SchemaView.__hash__` under `is_lang_range`, unverified). This is why Q-17 recommends one timed run first. |

## Overlaps with changes in flight

- `fine-grained-access` (low priority, not planned) adds requirements to `rp-access` on
  properties; no overlap with tenant creation. Both add to the same spec file; whichever archives
  second rebases its delta.
- `module-size-and-layers` touches `rp-developer-checks` and runs some checks in
  `make test-generator` (its `design.md:157-159`): a path-filtered PR lane will also run them.
- B3 "Faster tests and CI lanes" owns Q-13 (runner minutes for shards), S3 (the durations file)
  and the PR feature-lane shards. This change shards only the generator lane, in 3 shards unless Q-13 says otherwise (RISK-4).
- B4 "Split the session" and B5 "Enforcement in the core" will move session and access set-up;
  this change adds one factory and one rule they can absorb, nothing they must undo.

## Spec drift seen, outside scope

`rp-developer-checks` "A test cannot hang the checks" says the unit-test job stops after 60
minutes; `nightly.yaml:36` gives each unit shard 30. The MODIFIED delta of this change states the
caps as they are and as they will be; the 60-minute line is corrected there.
