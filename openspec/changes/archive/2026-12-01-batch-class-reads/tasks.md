> Derives from: EPIC `batch-class-reads` (proposal.md, #594). Decisions: DEC-1 to DEC-3, design.md PD-1 to PD-5.

Every code task: the failing test first (TC-1 is a guard of today's counts and passes at once,
design D-1); builders run only the test files they edit and `make lint`, then the task gate
`make test-changed check-quality` once, in the background; the lead runs `make check-all` once
and `make test-perf` for TC-2 (Fuseki). No file of this change is a generator input: no
`make generate`.

## 1. Measure — branch `feat/batch-class-reads`, one PR

- [x] 1.1 **unit: the batch read guard** — [PD-1](design.md#pd-1), [TC-1](design.md#test-plan). Files:
  `tests/unit/api/subclass_issue.py` (`batch_graph_reads`), `tests/unit/api/test_subclass_under_parent_path.py`
  (one parametrised test, N = 1 and 10, routes `magazines` and `books`). Accept: the test passes
  and pins the observed counts; D-1 records them against H-1.
- [x] 1.2 **perf: the Fuseki measurement** — [PD-2](design.md#pd-2), [TC-2](design.md#test-plan), after 1.1. Files:
  `tests/perf/store/test_batch_class_reads_cost.py` (new), `tests/perf/store/conftest.py` (the
  `toolkit` fixture and the toy service, if not importable). Accept: `make test-perf` (lead) runs
  it; the medians at N = 1, 10, 100 and the ratio go to `evidence/measurement.md`.
- [x] 1.3 **lead: the decision** — [PD-3](design.md#pd-3), DEC-1, DEC-2 (proposal.md#key-decisions). Ratio ≤ 1.25:
  strike 2.1 to 2.3 with the measurement as the reason, go to 3.1. Ratio > 1.35: do 2.x. In
  between: one more run, then the owner. Accept: the outcome and its numbers in D-2.
  **Outcome:** ratio 1.11 at N = 100 (design D-2): DEC-1 (a), no code change.

## 2. Build option (b) — only if 1.3 says so

**Struck by 1.3:** the measured ratio is 1.11, under DEC-2's 1.25
([evidence/measurement.md](evidence/measurement.md)); the N extra reads do not matter enough to
build (b).

- [x] ~~2.1~~ (struck) **unit: `Session.root_types`** — [PD-4](design.md#pd-4) step 1, [TC-3](design.md#test-plan). Files:
  `rdf_persistence/persistence/services/session.py`, `tests/unit/persistence/test_session_root_types.py`
  (new). Accept: TC-3 red before, green after.
- [x] ~~2.2~~ (struck) **unit: `write_all` reads the classes once** — [PD-4](design.md#pd-4) steps 2 to 4,
  DEC-3, [error matrix](design.md#error-matrix), TC-1, TC-4, TC-5 (design.md#test-plan), after 2.1. Files: `rdf_persistence/api/services/aggregates.py` (`write_all`, `_plan`),
  the TC-1 test (expected count changed first, red), TC-4 rows in the same file. Accept: TC-1 and
  TC-4 red before, green after; `test_write_all.py` and T8 unchanged and green.
- [x] ~~2.3~~ (struck) **docs** — [PD-4](design.md#pd-4) step 1; the session's generic reads in `docs/modules/ROOT/pages/architecture/index.adoc`
  name `root_types`. Accept: `make check-docs`.

## 3. Lead

- [x] 3.1 [PD-5](design.md#pd-5): `make check-all`; one review pass (SMALL); PR into `develop` closing #594; archive the
  change with the PR (`--skip-specs`, PD-5).

## Open issues (R-0012)

- [x] #594 — closed by hand after PR #609 (ratio 1.11, re-run 1.08).
- [ ] #614 — the review findings under the floor (design D-7): the perf test's bound against
  PD-3's band, the N = 10 ratio, the duplicate table file.

## Parallel work: `toy-service-without-workarounds`

It may be built at the same time. It edits `rdf_persistence/api/entrypoints/router.py`,
`openapi.py`, `rp_api_entrypoints.yaml` (then `make generate`), `rdf_persistence/testkit/tokens.py`,
`testkit/__init__.py`, `tests/toy_service.py`, `tests/fixtures/public-surface.json`,
`tests/unit/api/test_openapi.py`, new route and testkit tests, and four docs pages
(`howto/workflow.adoc`, `reference/http-api.adoc`, `user-manual/test.adoc`, the tutorial). This
change edits none of them: its files are listed in 1.1 to 2.3, and `architecture/index.adoc` is
not in the other's list. **No overlap; no rebase order.** Two cautions: its `make generate` stops
every pytest session in a shared worktree, so the two changes build in separate worktrees; and
1.2 constructs `ToyService` with its defaults, which its new `signing_key` keyword (with a
default) leaves working, so whichever merges second rebases on `develop` and reruns 1.1 and 1.2.

## Roadmap

- [x] 1.1 · [x] 1.2 · [x] 1.3 · (~~2.1 · 2.2 · 2.3~~, struck by 1.3) · [x] 3.1

## Hand-over (stage 1, PR #609)

Done: 1.1 to 1.3; 2.x struck (ratio 1.11 at N = 100, design D-2); `make check-all` green. Next:
merge #609, archive this change in its own PR (`--skip-specs`, PD-5), close #594 by hand naming
#609 and the ratio, and file the follow-up issue for the findings under the floor (design D-7).
`toy-service-without-workarounds` merged first: rebased, TC-1 and TC-2 re-run green (ratio 1.08,
design D-2, D-8).

## Verification

TC-1 in the unit lane, TC-2 by `make test-perf`, TC-3 to TC-5 if built; `make check-all`;
`openspec validate batch-class-reads --strict`.
