# Acceptance report: review-floor-sweep-two

## In short

Five older issues held review findings that "work today but read or prove less than they should":
missing tests, a few repeated or awkward bits of code, and one unhelpful error message. This change
did the 14 items the owner kept: 6 tests and 8 small refactors, in one stage and one pull request
(PR). The behaviour of the library does not change, with one exception: giving `declined_routes` a
bare string now fails with a message that names the mistake. Issue #692 is closed. The other four
issues stay open for the items that were cut ("fix on touch").

## What was done

- **Stage 1**, tasks 1.1 to 1.14: [PR #1166](https://github.com/meaningfy-ws/rdf-persistence/pull/1166),
  merged. The 6 tests first (1.1 to 1.6), then the 8 refactors (1.7 to 1.13), then the close of the
  stage (1.14). Task 1.13 needed no edit: the re-exports it meant to remove had already gone upstream (D-15).
- **This close PR**: the report only.

## How it was done

Tests first, so that each refactor of the write path, the tenant dump and the shim had a guard
before it was touched. Each task ran its own narrow checks; the lead ran `make check-all` once on the
stage's head and one review pass (correctness and design) read the diff.

## Decisions to vet

- **D-14**: the new `declined_routes` message is the short `declined_routes is the string 'x', not names`, so
  `route_assembly.py` stays at its 300-line ceiling; the longer hint of D-8 is dropped. Consequence: a
  less helpful text. Recommendation: accept; undo is cheap if you want the hint.
- **D-16**: `session.py` stays at 698 lines, the real ceiling in `test_module_size.py`; the PLAN named 680 by mistake.
  Recommendation: accept.
- **D-17**: the one review warning (comment rewrites and line collapses that fit the ceilings) was accepted as no
  behaviour change; two info items are left under the floor (possibly stale `ALLOWED` rows in
  `test_removed_keywords_adversarial.py`; loose substring asserts in the release test). Recommendation: accept.
- **D-18**: one CHANGELOG line for the new message, as the design recommended. Recommendation: accept.

## Demo and assessment

No demo: the change has no behaviour a person can see, apart from one error text. The criteria are the
PLAN's *Verification* list plus the proposal's No-gos. The lead checked each on the close branch (the
merged `develop` plus this report).

| # | Criterion | Evidence | Result |
|---|---|---|---|
| 1 | Every task's narrow and task gates green | 14 of 14 tasks ticked in `tasks.md`; builders' reports accepted in PR #1166 | Pass |
| 2 | `make check-all` green at 1.14 | PR #1166 body: PASS on the head `f673448`; earlier run on `e0c1045`: 13745 passed, 1 skipped, 1 xfailed, coverage 96.61%. Not re-run at the close (no code change); the close's own re-run of the 8 touched test files: all green | Pass |
| 3 | R-8 seen red with the planted fault | Re-done at the close: replacing `aclosing(blobs_async(...))` in `tenant_dump.restore` by a plain generator makes `test_tc15f_a_failing_put_closes_the_blob_generator_and_the_tar_and_leaves_nothing` fail on `assert order == ["generator", "tar"]`; reverted, green again, tree clean. The builder's own red run is not recorded in a file | Pass |
| 4 | No change to a generated file, an `rp-manifest.json` input, the OpenAPI document or `tests/fixtures/public-surface.json` | Stage diff (15 files) holds none of them; `test_openapi.py` ran in `make check-all` (not re-run here: the close environment lacks `openapi_spec_validator`) | Pass |
| 5 | `openspec validate review-floor-sweep-two --strict` | "Change 'review-floor-sweep-two' is valid" | Pass |
| 6 | `"with"` appears once as a literal across the three files (task 1.7) | One match, `route_doc_constants.py:38` | Pass |
| 7 | `tenant_dump.py` imports no underscored name from `tenant_archive` (1.10) | No underscored name in its import block | Pass |
| 8 | No importer of the removed `aggregate_validators` re-exports (1.13) | The two tests import from `find_checks`; no importer of the old path found | Pass |
| 9 | File ceilings kept: `aggregates.py` ≤ 563, `session.py` ≤ 698, `route_assembly.py` ≤ 300 | 548, 698, 300 lines | Pass |
| 10 | Scenario map rows for the new tests (1.14) | 4 rows added in `tests/audit/scenario-map.csv`, including `rp-release` "a release carries its wheel" | Pass |
| 11 | Review set: one pass, 0 Critical | PR #1166 *Results*: correctness + design, critical=0 warning=1 info=3 | Pass |
| 12 | #692 closed | Issue #692 is CLOSED (2026-12-21) | Pass |
| 13 | #1057, #949, #698 ticked with left-over items named; note on `split-the-themes` task 4.2 (1.14) | Not checked at the close: the issue bodies and that note were edited outside the repository and were not read | Not verified |

Verdict of the lead: all criteria that can be read from the repository pass; criterion 13 is open (see below).

## Measurements

No measure defined. The only counts are the PLAN's: 14 items done (6 tests, 8 refactors; one needed no edit); 16 cut items and #969 and #1050 stay outside.

## Left open

- Criterion 13: the owner or the next session confirms the tick marks on #1057, #949 and #698 and the note on `split-the-themes` task 4.2.
- Under the floor (D-17): possibly stale `ALLOWED` rows; loose substring asserts in the release test.
- Cut items stay on their issues as "fix on touch"; #969 (a fix of its own) and #1050 (after `split-the-themes` stage 3) stay open.
- The stage's `make check-all` ran under a heavy shared machine (17 minutes); `make test-containers` was not run because no adapter changed.

## Your answer

Reply `accept review-floor-sweep-two` or `reject review-floor-sweep-two: <what is wrong>`.
