# Clarity gate of gated-sparql-graphql

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`, appetite MEDIUM. Acceptance at 8.8 or above (R-0005, the
developer's rule in force; the skill's and `AGENTS.md`'s bar is 9). At most two runs; run 2 reads
only the gaps run 1 listed.

Run 1 was a fresh read-only reviewer (P-0006: an attack on the PLAN against the code at
`9e2de5aa6` and rdflib 7.6's algebra source, then the gate). Run 2 was the planner, on run 1's gaps
only, each load-bearing one checked in the code before the fold-in.

run 1, 2026-12-05, 7.6/10, fail
run 2, 2026-12-05, 9.0/10, pass (planner)

## Scores

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 7 | 9 |
| Specificity | 0.20 | 8 | 9.5 |
| Consistency | 0.15 | 7 | 8.5 |
| Structure | 0.15 | 9 | 9 |
| Disambiguation | 0.15 | 7 | 9 |
| Reference clarity | 0.10 | 8 | 9 |
| **Weighted** | | **7.6** | **9.0** |

Consistency stays at 8.5: B5, B6 and B8 are plans, so `kit.policy`, `visible_graphs`,
`problem_of` and B8's read calls are taken from their plans and re-read at task 0.3 (RISK-5); eight
questions were answered by the developer after run 2, option (a) each, the options the PLAN was
scored on: no re-score needed. Run 2's score is the
planner's own, on its own fold-in: the lead may want a fresh re-score before stage 1, as for B8.

## Gaps of run 1 (the attack), folded in once

| # | Severity | Gap (checked in the code) | Fold-in |
|---|---|---|---|
| G1 | blocker | The dataset took every registered aggregate graph; comments and threads are registered aggregates (`discussion.py:312-314`) REST shows only to their audience (`discussion.py:93-102`) and to readers of their target (`collaboration.py:281-289`) | D-4: the type join to served classes, as `MATCHING`; DEC-3; anti-pattern; error row; TC-1.5-12, TC-1.7-2; spec scenario |
| G2 | blocker | A zero-length path (`?`, `*`) binds every node, internal literals included, without naming a predicate | D-2 row 9; DEC-4; anti-pattern; error row; TC-1.3-18, -19; spec example |
| G3 | major | GraphQL cost unbounded by aliased root fields | `max_root_fields` (D-1, D-8); error row; TC-2.4-13; spec example |
| G4 | major | The depth rule could loop on a fragment cycle | D-8: visited fragments, stop at `max_depth + 1`; error row; TC-2.4-14 |
| G5 | major | A body broken off after a 200 was unhandled | D-3: `StoreUnavailable`, never a partial answer; error row; TC-1.1-9b |
| G6 | major | Task 1.1 edited the `Store` protocol before its other implementations (pyright red) | 1.1 adds only the adapter's method; 1.4 edits the protocol with the wrappers and the fake |
| G7 | major | Refused predicates narrower than what REST hides: `render` drops every statement about the graph IRI (`documents.py:768`), i.e. `BOOKKEEPING_PREDICATES` and `SESSION_FILLED_PREDICATES` (`vocabulary.py:109-111`, `:135`) | D-2: both added; TC-1.5-11; TC-1.7-2 checks stored minus rendered predicates per class; spec example |
| G8 | minor | TC-1.1-9's workload too small to time out | a four-way self-join over 2000 triples |
| G9 | minor | Row 1 named parse errors only; `translateQuery` raises plain `Exception` | row 1: anything `prepare_query` raises; TC-1.3-20 |
| G10 | minor | D-9 tested the `GraphQLError`, not its `original_error` | D-9 |
| G11 | minor | The database name from `Iris.resource_name`; REST uses `access.database_name` (`file_removal.py:58`) | D-4: `answer` takes `access` |
| G12 | minor | The threshold differs from `AGENTS.md`; the evidence file was missing | this file states R-0005 and the bar of 9 |
| G13 | minor | TC-1.1-12 only recorded | made pass or fail on the chosen `max_graphs`; the cap of the `timeout` parameter recorded in TC-1.1-9 |
| G14 | minor | A page without `limit` unstated | D-8; TC-2.4-15 |
| G15 | minor | The path attributes the walk reads unnamed | D-2 names them (`rdflib/paths.py`) |

Added by the planner while folding in: RISK-6's condition and TC-1.7-4 (the provenance graph
shows a whole-tenant reader only the activities the event stream would deliver; a comment's
activity is the case to check).

No gap accepted as a `DEC-`.

## Fresh reviewer (lead's), 2026-12-05, 8.6/10, fail; folded in once

fresh reviewer, 2026-12-05, 8.6/10, fail; its blocker and 6 gaps folded in by the planner, each
checked in the code first
fresh re-score, 2026-12-05, 9.1/10, pass; its three small gaps folded in by the planner (below)

| # | Severity | Gap (checked in the code) | Fold-in |
|---|---|---|---|
| B-1 | blocker | G7's fold-in refused `SESSION_FILLED_PREDICATES`, which holds `was_associated_with` (`prov:wasAssociatedWith`, `model/rp_provenance.yaml:104-107`) and the activity times (`vocabulary.py:121-127`), so S6's audit query would answer 400; `BOOKKEEPING_PREDICATES` are `dcterms` terms (`model/rp_annotations.yaml:55-76`) a consumer's slots may use | D-2: refused = internal slots and relay plumbing only, the reason stated (statements about a graph IRI are representation, not access; RISK-6 widened); proposal DEC-4 and the spec no longer name them; TC-1.5-11 inverted; TC-1.3-22; TC-1.7-2 accepts statements about the graph IRI; TC-1.7-5 runs the S6 query end to end; error rows. G7 of run 1 is reversed by this row |
| 1 | major | Introspection nests without end (`__Type.fields → __Field.type → __Type`) and the depth rule skipped it | D-8: `INTROSPECTION_DEPTH = 15` for `__` subtrees; error row; TC-2.4-8, -8b |
| 2 | major | Ten root pages could read 10 × `PAGE` aggregates before `max_aggregates` trips | D-8: each page's `limit` lowered to the reads left, none left → refused before any store query; error row; TC-2.4-6b |
| 3 | major | The semaphore came after the parse, so parses were unbounded | D-4 step 1: the semaphore first; TC-1.5-9b |
| 4 | minor | Task 1.1's test database not made the toolkit's way | 1.1 data through `FusekiStore.create_dataset` (`fuseki.py:21`, `:71`, `tdb2`) |
| 5 | minor | The tasks preamble said eight rows of D-2 | nine |
| 6 | minor | A variable predicate in a `CONSTRUCT` template would be refused by row 5 | D-2: the template is not walked; the short form stays refused; TC-1.3-21 |

## Gaps of the fresh re-score (9.1), folded in once

| # | Severity | Gap | Fold-in |
|---|---|---|---|
| R-1 | minor | TC-2.4-8b's refusal at 16 levels not explicit | TC-2.4-8b: nested to exactly 16, refused |
| R-2 | minor | The fragment walk stopped at `max_depth + 1`, below the introspection cap | D-8: stops at `max(max_depth, INTROSPECTION_DEPTH) + 1` |
| R-3 | minor | RISK-6's fallback dropped only the provenance graph; `dcterms:creator`/`contributor` on graph IRIs would still name users | RISK-6 fallback refuses them too; TC-1.7-4 compares them with the stream's activities |
