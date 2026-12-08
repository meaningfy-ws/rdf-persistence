# Clarity gate of react-layer

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`, appetite LARGE. Acceptance at 8.8 or above (R-0005). At most
two runs; run 2 reads only the gaps run 1 listed.

Run 1 was a fresh read-only reviewer (P-0006: an attack on the PLAN against the code at
`9e2de5aa6` and the B5, B6, B7 and B10 plans, then the gate). Run 2 was the planner, on run 1's
gaps only, each checked in the code before the fold-in.

run 1, 2026-12-05, 7.9/10, fail (fresh reviewer)
run 2, 2026-12-05, 8.8/10, pass (planner; R-0005)
fresh reviewer (lead's), 2026-12-05, 8.6/10, fail under R-0005, no blocker; every item folded in
(below)
fresh re-score (same reviewer), 2026-12-05, 8.9/10, accepted under R-0005, no blocker open or
new; design.md at 19.3 KB judged acceptable for LARGE (the required tables). Residuals by the
lead: DEC-9 reworded ("a named test outside the `ui` lane"); inputs/qa.md was restructured by
the planner when the answers were folded in, content intact

## Scores

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 8.5 | 9 |
| Specificity | 0.20 | 8.5 | 9 |
| Consistency | 0.15 | 7 | 8.5 |
| Structure | 0.15 | 7.5 | 8 |
| Disambiguation | 0.15 | 7.5 | 9 |
| Reference clarity | 0.10 | 8 | 9 |
| **Weighted** | | **7.9** | **8.8** |

Minimums for LARGE met in run 1 (5 anti-patterns, 5 error rows, 3 worked examples): 12
anti-pattern rows, 27 error-matrix rows (30 in run 2), 3 worked examples. Structure stays at 8:
`design.md` is well over the LARGE byte budget (about 50 KB); the planner kept the per-file
signatures, the story table and the open questions in it because builders and the lead brief from
them, and records the size as the reason the score is not higher. Consistency stays at 8.5: stages
rest on B5, B6, B7 and B10, delivered as plans only; tasks 1.0, 2.0 and 3.0 re-read them (RISK-2).
Six decisions rest on Q-B11-1 to Q-B11-6, scored as assumed at option (a); the developer answered
(a) to each on 2026-12-05 (inputs/qa.md), so the score stands unchanged.

## Gaps of run 1 (the attack), folded in once

| # | Severity | Gap (checked by the planner) | Fold-in |
|---|---|---|---|
| G1 | blocker | `stage` refuses an output name holding a separator (`pipeline.py:96-100`), so `rp_react/<name>` could not be written | D-2: a second `stage(run, folder / REACT_MODULE, files)` with plain names (promotion is recursive, `pipeline.py:166`); TC-1.2-1 |
| G2 | blocker | `test_ext_typescript.py:37` globs `generated/*.ts` while the produced tree is walked recursively, so the toy's `rp_react/` would fail it | "Tests moved or rewritten": the glob gains `rp_react/*` in 1.4 |
| G3 | major | B10's read-only hint covers only derived and `toolkit_filled` slots; `workflow_status` and `assigned_to` (refused on a write, `workflows.py:307-317`) and the `internal` slots would be offered as inputs; worked example 1 claimed a read-only `contributor` | DEC-14 (proposal) and D-3: the SHACL step marks them read-only; 1.3 renamed, TC-1.3-5, TC-1.3-6, TC-1.4-10; worked example 1 corrected |
| G4 | major | B7's `tests/client/tsconfig.json` includes the toy's generated `**/*.ts`, so it would compile `rp_react/` without its dependencies | D-10 neighbours: an `exclude`; the `openapi-fetch` pin held equal across the two locks; TC-1.4-11, TC-1.4-12 |
| G5 | major | TC-3.1-1 needed the app 3.2 builds | TC-3.1-1 now tests the static serving with a stub; the shell check moved to TC-3.2-0 |
| G6 | major | 3.4's conditional workflow edit (a manifest input) ran beside 3.3 and 3.5 | moved to task 3.0, the lead, before wave D (RISK-9) |
| G7 | major | `check_docs.py` and four tooling tests walk `tests/` with no `node_modules` skip; `check_docs.py` reads no `.ts`/`.tsx` | D-10 neighbours, RISK-12, 1.4 files, TC-1.4-13 |
| G8 | major | no 401 row; a class with declined moves would show buttons to a missing route | error rows 15b, 15c; `moves_served` in `ServedWorkflowClass` (D-1), the provider's `onUnauthorised` (D-4); TC-1.1-7, TC-2.1-8, TC-2.6-8 |
| m1 | minor | `documents.served_class` resolves one member's class (`documents.py:166`) | D-1: the keys of `documents.aggregates` (`:160`) |
| m2 | minor | `Book.written_by` is single-valued | TC-1.3-3: task 1.0 names a multivalued reference, else a fixture schema |
| m3 | minor | `evidence/` was empty while 0.1 was ticked | this file |
| m4 | minor | 1.3 left the reference test unnamed | D-3 and 1.3: range is a class and `is_held` false (`schema_structure.py:808`) |
| m5 | minor | the referrers carry `referrer_label`, `referrer_class`, `referrer_id` | D-8 and TC-2.5-4 use them; the in-use and version 409s told apart by problem type (error rows 14, 15, 15a) |
| m6 | minor | under B5 the reviewer's `annotate` holds only for an assignee | TC-3.4-1 assigns first; RISK-9 says so |
| m7 | minor | `design.md` over the byte budget | kept (above); scored in Structure |

## The lead's fresh reviewer (8.6), folded in once

fresh reviewer (lead's), 2026-12-05, 8.6/10, fail under R-0005, no blocker; its 9 items, 2 minor
items and the size item folded in once, each checked in the code first; no re-gate (the brief).

| # | Item (checked) | Fold-in |
|---|---|---|
| F1 | the proposal's rabbit-hole named `sh:class`, which the toy's shapes lack | proposal Rabbit-holes: "the datatypes and `sh:in`" |
| F2 | `documents.aggregates` is keyed by `rp_path` (`documents.py:158-163`) | D-1 and task 1.1's spec: each value's `name` is the class name |
| F3 | B10's contract row still promises `sh:class` | task 1.3 corrects the row in its PR (B10's folder untouched now); RISK-13; an open-issues todo |
| F4 | S8 had only a component test, while DEC-9's "in the app" means a journey | D-12: S8 is "proved elsewhere (TC-2.3-7)"; the spec's journey requirement names S1 to S6 |
| F5 | the `/workflows.json` keys were not pinned | TC-1.1-8: exact key sets at every level |
| F6 | no way to close the public routes | `install_service(publish_behaviour=True)`: DEC-5, D-1, RISK-7, TC-1.1-9, an `rp-service-api` scenario |
| F7 | "a class under a workflow" was unnamed | D-3 and task 1.3: the `workflow` annotation on the class or an `is_a` ancestor (`books.yaml:52`, the rule of `Workflows.for_class`), not the mixin; TC-1.3-6 rewritten |
| F8 | the `ui` lane had no worker count, CI ceiling or durations row | task 3.1: `PYTEST_N=2`, `timeout-minutes: 20`, a row in `develop/index.adoc`; RISK-4 |
| F9 | the pin test compared only `openapi-fetch` across the two locks | TC-1.4-12: also `openapi-typescript` and `typescript` |
| m1 | TC-3.5-3 expected comments its journey never gave | TC-3.5-1 gives "please review" and "fine"; TC-3.5-3 expects them |
| m2 | TC-2.1-8 listed before TC-2.1-7 | reordered |
| S | `design.md` about 50 KB against a LARGE budget of 16 KB | the signatures, tables and messages moved word for word into the task specs of 1.1, 1.2, 1.4, 2.1 to 2.6, 3.1, 3.2; the open questions into `inputs/qa.md`; `design.md` is now 19.3 KB (from 50.1 KB), `tasks.md` 46.3 KB |

## Unexpected, reported to the lead

- B10's contract table lists `sh:class` among the shapes' constraints (`generator-boundary`
  design, "What B7 and B11 receive"); the toy's shapes hold none, and DEC-13 rejects adding it.
- B7's `tests/client/node_modules` meets the same tree walkers (G7); this change fixes them for
  both projects.

## Scenario sign-off

Signed off by the developer on 2026-12-06, in the stage-1 lead's session: all the scenarios of
`specs/rp-react-layer/spec.md` (14), `specs/rp-service-api/spec.md` (4) and
`specs/rp-generation/spec.md` (5), as written (answer "Sign off all"), after Q-B11-1 to Q-B11-6
were answered (tasks.md 0.2).
