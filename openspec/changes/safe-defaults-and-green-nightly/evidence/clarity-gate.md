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
