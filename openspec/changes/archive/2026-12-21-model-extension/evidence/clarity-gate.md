# Clarity gate of model-extension

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`. Acceptance at 8.8 or above (R-0005). At most two runs; run 2
reads only the gaps run 1 listed. The attack (step 7 of `epic-planning`) ran in the same pass as
run 1, by the same fresh reviewer, which read the code, not the planner's conclusions.

run 1, 2026-12-05, 8.35/10, fail (fresh reviewer, read-only, code at `9e2de5aa6`)

| Criterion | Weight | Run 1 |
|---|---|---|
| Actionability | 0.25 | 8.5 |
| Specificity | 0.20 | 8.5 |
| Consistency | 0.15 | 8.0 |
| Structure | 0.15 | 9.0 |
| Disambiguation | 0.15 | 7.5 |
| Reference clarity | 0.10 | 8.5 |

## Run 1: items and fixes

Each blocking item verified in the code by the planner before folding it in.

| # | Item (kind) | Verified | Fix |
|---|---|---|---|
| C1 | A valid extension fails `rp-generate`'s project IRI check: two classes on `oa:Annotation` (blocker) | yes: `checks/project_iris.py:48-54`, `:70-75`, `_is_clash` `:94-97` | D-7 "The project IRI check": an exemption for a toolkit class and its declared extension only; task 3.2 edits `project_iris.py`; TC-3.2-10, -11; error-matrix row |
| C2 | Compact IRIs expanded in `_term` come after the checks that read the raw value (`not_aggregates`, the collection write guard, the validators) (blocker) | yes: `session.py:896-898`; callers before the mapper | D-5 rewritten: `Mapper.expanded` at the start of `UnitOfWork.commit` (`mapper.py:560`), by `holds_iri_value`; the verbs' string arguments and `id` not expanded, stated; DEC-5 and the `rp-aggregate-store` delta follow; TC-1.5-1 to -7; three error-matrix rows |
| C3 | The history's order is lost by the outer SPARQL query; a short page looks like the last (blocker) | yes: no order guarantee across a subquery; rows arrive per triple | D-6: the session returns graphs and the selected count; `Collaboration.history` sorts by `(moment_of, id)`; `History(items, next_offset)`, `HistoryPage.next_offset`; TC-2.1-1, -2, TC-2.2-1, -1b; the `rp-service-api` delta |
| C4 | No test checks an anchored comment against the generated closed shapes | n/a (a missing test) | TC-1.1-6 (pyshacl, worked example 1) |
| C5 | A blank-node subject could pass as an anchor source; an anchored part removed between read and write | yes: `get_graph` holds blank nodes | D-2 step 2 `URIRef` only; two error-matrix rows (the second accepted under DEC-3) |
| C6 | Which class mints an extended comment's IRI | n/a | D-9: minted from `Comment` as today (`discussion.py:292`) |
| C7 | D-10's condition caught stereotype and loaded-graph leave-outs; the class name was the drawn one | yes: `classification.py:42-45`, `:52-59` | D-10 conditions on `drawn_toolkit`, names the toolkit class, matches by `slot_by_uri`; TC-3.6-1, -2 renamed to `Comment.…`, TC-3.6-4; the `rp-uml-import` delta |
| N1 | Citations: `Principal`'s mappings, `hard.py:533`, `classification.py` | yes | corrected in D-4, D-7, D-10 |
| N2 | The history's warning said "as `_decode` does"; `_decode` logs nothing | yes: `aggregate_activities.py:42-51` | D-6 and D-11 say the warning is new |
| N3 | Docs tasks and 0.2 had no `design.md#d-n` anchor | yes | anchors added |
| N4 | Task 0.1 ticked with no evidence file | yes | this file |

run 2, 2026-12-05, 8.85/10, pass under R-0005 (a second fresh reviewer, reading only the rows
above against the code)

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 8.5 | 9.0 |
| Specificity | 0.20 | 8.5 | 9.0 |
| Consistency | 0.15 | 8.0 | 8.5 |
| Structure | 0.15 | 9.0 | 9.0 |
| Disambiguation | 0.15 | 7.5 | 8.5 |
| Reference clarity | 0.10 | 8.5 | 9.0 |

Run 2 found C1 partly closed and two contradictions the fixes made; all small, folded in without a
third run (R-0005):

| # | Gap | Fix |
|---|---|---|
| R2-1 | D-6 gave `Collaboration.history` two return types | D-6: `-> History` |
| R2-2 | Task 3.2's exemption used `extension_of`, created only in 3.4; `_is_clash` has no view | `extension_of` created in task 3.2 (TC-3.4-1 written there); D-7: `project_iri_problems` works out the pairs from its views and passes `allowed_pairs` to `_is_clash` |
| R2-3 | Expanding at `add` dropped a caller's edits after `add` (models allow assignment) | D-5, DEC-5, the `rp-aggregate-store` delta: expansion at the start of `UnitOfWork.commit` (`mapper.py:560`), before every guard, validator and `to_triples`; TC-1.5-7 tests an edit after `add` |
| R2-4 | No test for a blank-node anchor source | TC-1.2-8b |
| R2-5 | How a bare role becomes the IRI D-10 matches | D-10: `_end_name`'s local part; a prefixed role expanded with the model's prefixes; `none` otherwise |
| R2-6 | `discussion.py:291` one line off | `:292` |

No gap is accepted as a `DEC-`; the PLAN proceeds at 8.85 under R-0005. The developer signs off
the spec scenarios at each stage's start (tasks.md § Verification).

## Re-check 2026-12-09 (stages 2 and 3)

A fresh reviewer, read-only, code at `43228c953` (worktree `docs/recheck-themes-and-model-extension`),
the PLAN as it stands with the uncommitted revision of 2026-12-09. Scope: what stages 2 and 3 need
to be built; stage 1 (#972) not scored. O-1 and O-2 are open owner decisions, each stated with
options and a recommendation: not a defect in themselves.

run 3, 2026-12-09, 8.75/10, **fail** (below 9, and below R-0005's 8.8)

| Criterion | Weight | Run 3 | Why not higher |
|---|---|---|---|
| Actionability | 0.25 | 9.0 | the files of tasks 2.2 and 3.4 change with O-1's answer and the PLAN does not say how (F-3); task 3.7 leaves the toy extension to the builder (F-4) |
| Specificity | 0.20 | 8.5 | one wrong count (F-2); an integration test with no file (F-5); an elided argument in D-10 (F-8) |
| Consistency | 0.15 | 8.5 | the changes index contradicts D-19 (F-1); D-6, D-7, D-9 keep superseded text above their "At" notes (F-9) |
| Structure | 0.15 | 9.0 | tables and waves throughout; minimums met (6 anti-patterns, 27 error rows, 3 worked examples for MEDIUM) |
| Disambiguation | 0.15 | 8.5 | no test for the transition's comment read as the extension (F-6); the history's inner pattern given two ways (F-10) |
| Reference clarity | 0.10 | 9.0 | every task carries a `design.md#d-n` anchor; issue numbers called "merged" (F-7) |

Score: 0.25 × 9.0 + 0.20 × 8.5 + 0.15 × 8.5 + 0.15 × 9.0 + 0.15 × 8.5 + 0.10 × 9.0 = 8.75.

The paths, symbols and line numbers the PLAN names are almost all exact (30 of 31 spot-checks
hold); the gaps are of decision and coverage, each a short edit.

### Checklist

| # | Item | Result |
|---|---|---|
| 1 | Actionable | partly: F-3, F-4 |
| 2 | Current | partly: F-1, F-9 |
| 3 | Single source | partly: F-9 (each decision has two texts, the second superseding) |
| 4 | Decision, not wish | holds (O-1, O-2 are marked owner questions) |
| 5 | Prompt-ready | partly: a brief for 2.2, 3.4, 3.5, 3.7 must guess F-3, F-4 |
| 6 | No future state | holds |
| 7 | No fluff | holds |
| 8 | Type identified | holds |
| 9 | Anti-patterns placed | holds (design.md § Anti-patterns) |
| 10 | Test cases placed | holds; F-6 a missing row |
| 11 | Error handling placed | holds (design.md § Error matrix) |
| 12 | Deep links | holds; F-7 a wording slip |
| 13 | No duplication | holds |

### Findings, ranked

| # | Where | What is wrong | Fix |
|---|---|---|---|
| F-1 | `openspec/changes/README.md:300` | The B12 row still reads "stages 2 and 3 in the deferred pool (owner 2026-12-06, design D-12)"; D-19 (`design.md:739-761`) brings them back with an order. The orientation index contradicts the PLAN. | Update the row: stage 1 delivered (#972); stages 2 and 3 back on the owner's priority 2026-12-09 (D-19), stage 2 now, stage 3 after `split-the-themes` stage 3. |
| F-2 | `tasks.md:340`, `design.md:382-383` | "`most_specific` has 12 call sites in 9 modules (besides its own module)" does not reproduce: on `43228c953` there are 8 direct calls in 8 modules outside `specificity.py` (`aggregate_validators.py:273`, `part_class.py:48`, `reach_queries.py:58`, `part_types.py:40`, `part_settling.py:155`, `reference_collections.py:77`, `document_classes.py:129`, `referrer_naming.py:67`), plus `specificity.py:80` itself; `document_classes._most_specific` fans out to two more call sites (`:84`, `:107`). | State the count and list the eight modules, so the RISK-4 check of task 3.4 has a fixed list to compare against. |
| F-3 | `tasks.md:204-227`, `:333-346`; `design.md:554-559` | O-1 (a), the recommendation, puts the history's decoding and sorting in `aggregate_activities.py` and the `fields` check in "a new collaboration module beside `discussion.py`". Tasks 2.2 and 3.4 do not name that module, its test file or its place in the `.importlinter` `collaboration-layers` contract (`.importlinter:296-305`), and 2.2's "`aggregate_activities.py` (… shared)" does not say whether it is edited or only imported. | Under each of 2.2 and 3.4 add one line "If O-1 is (a): files …; if (b) or (c): …", naming the new module (for example `comment_fields.py`), its layer in `collaboration-layers`, its unit test file; say in 2.2 whether `aggregate_activities.py` gains code or is only imported. |
| F-4 | `tasks.md:388-391`, `:357-364`, `:16-22` | Task 3.7 adds a toy extension "only if a feature test of 3.5 needs it", but 3.5 (earlier wave) already owns `comment_extension.feature`, which posts over HTTP and so needs a served schema with an extension. Where that schema lives is left to two builders, and if the toy gains it, 3.7 edits a LinkML schema without being in the `make generate` guard list (`tasks.md:16`). TC-3.3-3 and the stage rule depend on the answer. | Decide: either 3.5's feature test builds its schema in `tmp_path` (name the fixture), or task 3.5 adds the toy extension in `tests/fixtures/library/` and joins the guard list; drop the conditional from 3.7. |
| F-5 | `tasks.md:208-209` | Task 2.1's integration test is "`tests/integration/` case on the containers' store", no file. | Name it: a case in `tests/integration/store/test_collaboration.py` (it already reads activities) or a new `tests/integration/store/test_history.py`. |
| F-6 | `design.md:378-381`; `tasks.md:347-355` | D-9's note says a transition's comment (`transitions.py:220`, built as `Comment`) reads back as the extension with its own slots empty. No TC covers it. | Add TC-3.4-8: a transition with a comment on a schema with `ReviewComment`; `thread` returns a `ReviewComment`, `severity` `None`. |
| F-7 | `tasks.md:276-277`; `design.md:748-749` | "#914, #920, #921, #922, #923, #924 merged (open)": these are issues (all open), not PRs. | Say "closed (open today)", or name the PRs once they exist. |
| F-8 | `design.md:411-413` | "`ctx.resolve(end.end_role, …)`'s name" elides the second argument (`name_of(ctx, end.holder_id)`, `link_slots.py:99`) and leaves open what an unknown prefix in the role does: `Context.resolve` (`uml/services/context.py:200-201`) records a problem for it, which may fail `--check` against TC-3.6-1's "exit 0". | Name the argument and the outcome for an unknown prefix (line `none`, no problem; or the existing problem), and add a TC-3.6 row for it. |
| F-9 | `design.md:189`, `:201-202`, `:272-273`, `:323-334` | D-6, D-7 and D-9 keep their first text (`session.py:961`, `self._rules.require`, `hard.py:533`, `schema_structure.extension_of`, `models[...]`, `_store builds self._comment`) above one or two "At" notes that supersede it (`design.md:8-10`). Navigable, but a brief writer merges three layers and may copy a dead path. | Fold each "At 2026-12-09" note into its decision's body and keep the history in one "Was:" line, or strike the superseded clauses. |
| F-10 | `design.md:191-192`, `:238-240` | The history's inner pattern is given as the path `rp:generation|rp:invalidation` and as "`_OF_ENTITY` with `$invalidation` added": one template, or the shared `_OF_ENTITY` fragment widened? Widening the shared fragment would change `READ_ACTIVITIES`. | Say `READ_HISTORY` has its own pattern `?activity ($generation|$invalidation) ?of_part . ?of_part $p_entity $entity` and `_OF_ENTITY` is unchanged. |

### Waits checked

| Wait (tasks.md) | Source | Result |
|---|---|---|
| Stage 2: B4 #826, #837, #844, #849 | `gh pr view` | merged 2026-12-05, all four |
| B5 #838, #845, #883, #886 | `gh pr view` | merged 2026-12-05 / 06 |
| B6 stage 4 #936, stage 5 #943 | `gh pr view` | merged 2026-12-07 |
| B10 stage 1 #839 | `gh pr view` | merged 2026-12-05 |
| `fine-grained-access` stage 1 #930 | `gh pr view` | merged 2026-12-07 |
| Stage 1 of this change #972 | `gh pr view` | merged 2026-12-08 |
| `class-hierarchy-parts` archived 2026-12-04 | `openspec/changes/archive/` | `2026-12-04-class-hierarchy-parts` present |
| Stage 3: `split-the-themes` stage 3 open; #914, #920 to #924 before it | `gh issue view`; `split-the-themes/design.md:48`, `:189` | all six issues open; the order is in that change's design |
| `collaboration-for-clients` stage 2 a rebase | `collaboration-for-clients/tasks.md`; README W9-3 | in delivery, not archived: a rebase, as stated |
| B12 status in the index | `openspec/changes/README.md:300` | stale (F-1) |

### Spot-checks (code at `43228c953`)

| Claim (PLAN) | Check | Result |
|---|---|---|
| `session.py` 680, `collaboration.py` 367, `discussion.py` 462, `hard.py` 678, each at its ceiling | `wc -l`; `test_module_size.py:33`, `:34`, `:46`, `:54` | hold |
| `aggregate_openapi.py` 295, `document_api.py` 298 (limit 300) | `wc -l`; `LIMIT` `test_module_size.py:22` | hold |
| `schema_structure.py` 686, ceiling 702; `aggregate_activities.py` 90; `project_iris.py` 126; `shacl.py` 157; `link_slots.py` 210 | `wc -l`; `test_module_size.py:48` | hold |
| `READ_ACTIVITIES` `outbox.py:23`, `_OF_ENTITY` `:66`, `Outbox.activities` `:97`; `Session.activities` `:308` | Grep | hold |
| `v.HAS_GENERATION`, `HAS_INVALIDATION`, `ENTITY`, `RELAY_PLUMBING` at `vocabulary.py:133`, `:134`, `:144`, `:163`; `outbox.py` imports `fill`, `term`, `term_list` | Grep | hold |
| sort key `aggregate_activities.py:39`, `_decode` `:43`, `_about` `:55`; `moment_of` `discussion.py:146`; READ check `discussion.py:292` | Grep | hold |
| `discussion.py` `_model` `:407`, mint `:418`, `_join` `:428`, `_store` `:439`, `_decode` `:459`, `judged` `:298`, `_referring` `:321` | Grep | hold |
| `Collaboration.__init__` takes `models` `:57`, passes it to `ReferenceCollections` only (`Discussion(` `:82` without it); `GeneratedModels.named` `mapper.py:93` | Grep | hold |
| `referrers` mounted `aggregate_routes.py:154`; `_require_stored` `document_api.py:186`; `CommentRequest` `:306`, `ThreadPage` `:323` of `rp_api_entrypoints.yaml`; `TOOLKIT_BODIES` `route_doc_constants.py:44`; `route-parts` holds `thread_routes` (`.importlinter:554-564`) | Grep | hold |
| `ThreadApi.comment` `thread_routes.py:101`, rebuilt answer `:128-137`, `comment_docs` `:60`; `transitions.py:220`, `route_assembly.py:197`, `openapi_components.py:92` | Grep, Read | hold |
| `most_specific` 12 call sites in 9 modules | Grep, word match, multi-line calls read | **does not hold** (F-2) |
| `RpAnnotation` `rp_core.yaml:312`, generated `rp_core.py:48`; `METAMODEL_DIR` `technical_checks.py:23` | Grep | hold |
| `_class_problems` `hard.py:539`, `toolkit_filled_problems` call `:545`, `hard_problems` `:618` calls it `:631` | Grep | hold |
| `project_iris.py` `_own_schemas` `:70`, `_is_clash` `:88`, `project_iri_problems` `:100` | Grep | hold |
| `shacl.py` `_build_ignored_properties` `:79`, `as_graph` `:142` adds form hints | Grep | hold |
| `_end_usage` `link_slots.py:111`, holder `:119`, `_end_name` call `:120`, `None` `:121-122`; `_end_name` `:95-99` returns `None` without a holder | Read | hold |
| `drawn_toolkit` filled `classification.py:56` (in `_use_drawn_toolkit_class` `:52`) and `:103`; `ReportKind` `rp_generation.yaml:2933` | Grep | hold |
| `READING` lists `schema_structure` at `library_interface.py:23`; `specificity.py:30` imports `family` from it; `specificity.py`, `outbox.py`, `session.py` not in `READING` (so 2.1 and 3.4 need no `make generate`) | Read | hold |
| `collaboration-layers` lets `collaboration` import `aggregate_activities` | `.importlinter:296-305` | holds |
| test files named exist: `test_session_activity_adversarial.py`, `core/test_annotations.py` (an `RpAnnotation` test), `test_ext_shacl.py`, `test_uml_toolkit.py`, `test_uml_golden.py`, `test_specificity.py`, `test_collaboration_referrers.py`, `test_thread_routes.py`, `tests/generator/unit/test_library_interface.py`; `rp_collaboration_services.yaml` | `ls` | hold |
| `split-the-themes` stage 3 puts `family` in `schema_families.py` | `split-the-themes/design.md:213` | holds |

### Verdict

Not ready: 8.75, below 9 and below R-0005's 8.8. F-1 to F-6 are the ones a brief would trip on;
F-7 to F-10 are small. With F-1 to F-6 folded in, a re-score of those rows only should reach 9.
O-1 and O-2 still need the owner's answers before stage 2's briefs, as `tasks.md:200` says.

## Re-check 2026-12-09, second run (stages 2 and 3)

A second fresh reviewer, read-only, code at `43228c953` (worktree
`docs/recheck-themes-and-model-extension`), the PLAN as it stands with its uncommitted edits
(`design.md` 757 lines, `tasks.md` 476, `proposal.md` 245). Scope: stages 2 and 3 only; stage 1
(#972) not scored. O-1 and O-2 are open owner decisions with options and a recommendation, and
tasks 2.2 and 3.4 are written under O-1 (a) as a marked working assumption with the (b)/(c)
variant beside it: allowed, not scored as defects.

run 4, 2026-12-09, 8.88/10, **fail** (below 9; at or above R-0005's 8.8, so the owner may accept
it, the gate does not on its own)

The first re-check's F-1 to F-10 are all folded in: the B12 row (`README.md:305`), the eight
`most_specific` calls (`design.md:321-327`), the O-1 (a) and (b)/(c) file variants under 2.2 and
3.4, the toy's `ReviewComment` in 3.4 and the guard list, `tests/integration/store/test_history.py`,
TC-3.4-8, "issues closed", `resolve_name` with its arguments and TC-3.6-5, the "Was" lines, and
`READ_HISTORY`'s own pattern. What remains are new gaps found by reading the history route and
the dumps against the code.

| Criterion | Weight | Run 4 | Why not higher |
|---|---|---|---|
| Actionability | 0.25 | 9.0 | a builder of 2.3 must choose between the PLAN's paging rule and B6's (G-1); the dump of a subclass is asserted, not designed (G-4) |
| Specificity | 0.20 | 8.5 | one test rests on a slot the model does not require (G-2); one wrong key (G-3); 500 and 422 contradict the code they cite (G-1) |
| Consistency | 0.15 | 8.5 | "as B6's pages" against `page_request` (G-1); O-2's deadline given two ways (G-6); a misfiled line in the EPIC (G-7) |
| Structure | 0.15 | 9.5 | tables, waves and the O-1 variants laid out per task; minimums met for MEDIUM (6 anti-patterns, 27 error rows, 3 worked examples) |
| Disambiguation | 0.15 | 8.5 | the history route's place in two import contracts half-stated (G-5); how a subclass reaches a JSON answer left open (G-4) |
| Reference clarity | 0.10 | 9.5 | every task carries its `design.md#d-n`; paths and lines exact (19 of 23 spot-checks hold, the four misses are G-1 to G-4) |

Score: 0.25 × 9.0 + 0.20 × 8.5 + 0.15 × 8.5 + 0.15 × 9.5 + 0.15 × 8.5 + 0.10 × 9.5 = 8.875.

### Checklist

| # | Item | Result |
|---|---|---|
| 1 | Actionable | partly: G-1, G-4 |
| 2 | Current | holds (the "Was" lines keep the history out of the bodies) |
| 3 | Single source | partly: G-6 |
| 4 | Decision, not wish | holds (O-1, O-2 marked owner questions; O-1 (a) a marked working assumption) |
| 5 | Prompt-ready | partly: briefs for 2.2, 2.3, 3.5 would carry G-1 to G-5 |
| 6 | No future state | holds |
| 7 | No fluff | holds |
| 8 | Type identified | holds |
| 9 | Anti-patterns placed | holds (`design.md` § Anti-patterns) |
| 10 | Test cases placed | partly: TC-2.2-7 and TC-2.3-5 cannot pass as written (G-2, G-3) |
| 11 | Error handling placed | holds; one row wrong (G-1) |
| 12 | Deep links | holds |
| 13 | No duplication | holds |

### Findings, ranked

| # | Where | What is wrong | Fix |
|---|---|---|---|
| G-1 | `design.md:231-233` (D-6 Route), `:414` (D-11), `:489` (error matrix), `:519` (RISK-5); `tasks.md:248`, `:267` (TC-2.2-6, TC-2.3-2) | The route's `limit` is "1 to 500 … as B6's pages" and `limit=501` answers 422. B6's pages do not work so: `ThreadApi.thread` parses with `page_request` (`thread_routes.py:89`; `persistence/services/list_request.py:105`), whose cap is `PAGE`, read from `ListRequest.limit` `maximum_value: 200` (`rp_persistence_services.yaml:347`), default 50 (`:107`), and refuses with `BadQuery`, which answers **400** (`api/entrypoints/problems.py:59`), not 422. A builder reusing `page_request` makes TC-2.3-2 and TC-2.2-6's 501 wrong; one writing a new parse duplicates B6's. | Decide one: (a, recommended) the route parses with `page_request(…, HISTORY_REFUSAL)` as the thread does: `limit` 1 to 200, default 50, 400 `BadQuery` on the route; `Collaboration.history` checks the same 1 to 200 with `InvalidBody` (422) for library callers. Then edit D-6, D-11 ("at most 200, as B6's pages"), RISK-5, the error-matrix row (route 400, library 422), TC-2.2-6 (`limit=201`) and TC-2.3-2 (`limit=201` → 400). Or (b) keep 500 and say the route has its own parse and why it departs from B6. |
| G-2 | `tasks.md:249` (TC-2.2-7); `design.md:491` | "an activity graph missing its **required** `started_at_time`: skipped". `started_at_time` is optional on `Activity` (`rp_provenance.yaml` `Activity`, no `slot_usage`; generated `provenance/domain/generated/rp_provenance.py:54`, `_Optional[datetime] = None`), and D-6 itself sorts `moment_of(None)` first. The graph decodes, so the test cannot go red for the reason it names. | Use a graph the class does refuse: a generation of `b1` missing its required `at_time` (or `entity_version`), both `required: true` on `Generation` (`rp_provenance.yaml:50-59`); or a `prov:startedAtTime` that is not an `xsd:dateTime`. Keep "skipped; one `WARNING` naming it". |
| G-3 | `tasks.md:270` (TC-2.3-5) | "`startedAtTime` expands to `prov:startedAtTime`". D-6 (`design.md:241-242`) says the keys are the slots' JSON names, and the generated context's key is `started_at_time` (`core/domain/generated/context.jsonld:405-407`); `model_response` dumps by the field name (`api/entrypoints/responses.py:38`, `serialize_by_alias` with no alias). No item carries `startedAtTime`. | Read "an item's `started_at_time` key, through the generated context, expands to `prov:startedAtTime`". |
| G-4 | `design.md:232-233` (D-6, "each dumped as its own class"), `:220-221` (`History`), `:366-367` (D-9, `GET {member}/comments` dumps the extension's keys); `tasks.md:244`, `:395` (TC-2.2-2, TC-3.5-2) | The answer must carry a subclass's own slots (`ApproveBook`'s, `ReviewComment`'s `severity`), but no slot range is given for `History.items` or `HistoryPage.items`/`next_offset`, and no mechanism: `model_response` is `model.model_dump_json(exclude_none=True)` (`responses.py:38`); pydantic 2 dumps a field by its declared type, and `RpModel`'s `_dump_member_type` (`core/domain/base.py:53-60`) keeps a subclass only in a generated union field. `ThreadPage.comments` ranges `Comment` (`rp_api_entrypoints.yaml:323-341`) in the toolkit's own module, which cannot name the consumer's `ReviewComment`, so TC-3.5-2 can fail with the PLAN followed to the letter. No `SerializeAsAny` or `serialize_as_any` exists in the code. | In D-6 give `History` and `HistoryPage` their slots (for example `items` `range: Activity`, `multivalued`, `inlined_as_list`, `next_offset` `range: integer`, optional; or the existing `items` `range: Any` of `rp_persistence_services.yaml:330-334`), and state how a subclass is dumped: each item `model_dump(mode="json", exclude_none=True)` into an `Any` list, or `model_dump_json(serialize_as_any=True)` in the route. Say the same for the thread page in D-9, and add a TC that a subclass's own slot appears (TC-2.3-1 or a new TC-2.3-6 on `ApproveBook`). |
| G-5 | `design.md:238-239` (D-6); `tasks.md:257-258` (task 2.3) | `history_routes` "joins the `route-parts` layer of `thread_routes`". That layer sits under `document_api` (`.importlinter:558-565`), and `thread_routes` reaches `DocumentApi._require_stored` (D-6's 404) only through an `ignore_imports` line (`.importlinter:570`) and a `TYPE_CHECKING` import (`thread_routes.py:41`). The route module also belongs in `toolkit-route-modules` (`.importlinter:611-625`), which forbids a route module a direct library-service import (it reaches `Collaboration.history` through `kit.collaboration(checked)`, as `thread_routes.py:90` does). | Task 2.3's `.importlinter` line: `history_routes` in the layer of `thread_routes`; an `ignore_imports` line `history_routes -> document_api`, as `:570`; `history_routes` added to `toolkit-route-modules` `source_modules`. D-6 says the route calls `kit.collaboration(checked)` and `self._documents._require_stored`, as `ThreadApi.thread`. |
| G-6 | `tasks.md:202-203` (stage 2 Waits) against `:432-434` (O-2) | Waits: "Before the briefs: the owner's answers to O-1 and O-2"; O-2: "Answer before task 2.3's brief". | Keep one: O-2 before task 2.3's brief (it changes only 2.3); say so in the Waits line. |
| G-7 | `proposal.md:195-197` | The `discussion.py` bullet lists "`Collaboration.comment` and new `Collaboration.history`", which live in `collaboration.py` (and, under O-1 (a), `aggregate_activities.py`). | Move them to a `collaboration/services/collaboration.py` bullet; name `aggregate_activities.py` and `history_routes.py` there or point to D-6. |
| G-8 | `tasks.md:366-368` | 3.4's tests name `test_comment_extension.py` twice (the list and "TC-3.4-8 in …"); under O-1 (a) TC-3.4-5 and -6 are in `test_comment_fields.py` (`:356`), under (b)/(c) in `test_comment_extension.py` (`:359`), so the list reads as if both. | One sentence: "TC-3.4-1 to -4, -7, -8 in `test_comment_extension.py`; -5, -6 as the O-1 branch says; -2 also in `test_specificity.py`, -7 also in `test_collaboration_referrers.py`". |

### Waits checked

| Wait (tasks.md) | Source | Result |
|---|---|---|
| Stage 2: B4 #826, #837, #844, #849; B5 #838, #845, #883, #886 | `gh pr view` | all MERGED |
| B6 stage 4 #936, stage 5 #943; B10 stage 1 #839; `fine-grained-access` stage 1 #930; this change's stage 1 #972 | `gh pr view` | all MERGED |
| Stage 3: #914, #920, #921, #922, #923, #924 closed before `split-the-themes` stage 3 | `gh issue view` | all six OPEN, as `tasks.md:287` says |
| B12 row of the changes index | `openspec/changes/README.md:305` | matches D-19: stage 1 delivered, 2 and 3 back, stage 2 waits on O-1 and O-2, stage 3 after `split-the-themes` stage 3 |

### Spot-checks (code at `43228c953`)

| Claim (PLAN) | Check | Result |
|---|---|---|
| `session.py` 680, `collaboration.py` 367, `discussion.py` 462, `hard.py` 678, at their ceilings | `wc -l`; `test_module_size.py:33`, `:34`, `:46`, `:54` | hold |
| `aggregate_activities.py` 90, `aggregate_openapi.py` 295, `document_api.py` 298, `schema_structure.py` 686, `project_iris.py` 126, `shacl.py` 157, `link_slots.py` 210 | `wc -l` | hold |
| `READ_ACTIVITIES` `outbox.py:23`, `_OF_ENTITY` `:66`, `Outbox.activities` `:97`; `Session.activities` `:308`, a delegate to `self._outbox` | Grep, Read | hold |
| `HAS_GENERATION` `:133`, `HAS_INVALIDATION` `:134`, `ENTITY` `:144`, `RELAY_PLUMBING` `:163` (`schema/services/vocabulary.py`) | Grep | hold |
| sort key `aggregate_activities.py:39`, `_decode` `:43`, `_about` `:55`; `moment_of` `discussion.py:146`; READ check `discussion.py:292`; `Collaboration` holds `_policy` (`collaboration.py:66`) | Grep | hold |
| `Discussion` `_model` `:407`, mint `:418`, `_decode` `:459` through `decode_typed` `:462`; `judged` `:298`, `_referring` `:321` | Grep | hold |
| `Collaboration.__init__` takes `models` `:57`; `GeneratedModels.named` `mapper.py:93` | Grep | hold |
| `CommentRequest` `:306`, `ThreadPage` `:323` (`rp_api_entrypoints.yaml`); `TOOLKIT_BODIES` `route_doc_constants.py:44`; `referrers` `aggregate_routes.py:154`; `_require_stored` `document_api.py:186` | Grep | hold |
| `ThreadApi.comment` `thread_routes.py:101`, rebuilt answer `:128-137`, `comment_docs` `:60`; `transitions.py:220` `Comment(`; `route_assembly.py:197`; `openapi_components.py:92` | Grep, Read | hold |
| O-2: `declined_routes` and `_FAMILY_SEGMENTS` in `route_assembly.py` | Grep (`:158`, `:218`) | hold |
| `most_specific`: 8 direct calls in 8 modules outside `specificity.py`, plus `:80`; `document_classes` `:84`, `:107` | Grep | hold |
| `RpAnnotation` `rp_core.yaml:312`, generated `rp_core.py:48`; `METAMODEL_DIR` `technical_checks.py:23` | Grep | hold |
| `_class_problems` `hard.py:539`, `toolkit_filled_problems` `:545`, `hard_problems` `:618` calling it `:631` | Grep | hold |
| `_own_schemas` `project_iris.py:70`, `_is_clash` `:88`, `project_iri_problems` `:100`; `shacl.py` `_build_ignored_properties` `:79`, `as_graph` `:142` | Grep | hold |
| `_end_usage` `link_slots.py:111`, holder `:119`, `None` `:121-122`; `_end_name` `:95-99`; `resolve_name` `naming.py:97`; `name_of` `dependent_parts.py:15`; `Context.resolve` `context.py:200`; `slot_by_uri` on the toolkit (`uml/adapters/toolkit.py:80`) | Grep | hold |
| `drawn_toolkit` filled `classification.py:56` and `:103`; `ReportKind` `rp_generation.yaml:2933` | Grep | hold |
| `collaboration-layers` at `.importlinter:296`: `collaboration` above `aggregate_activities` above `discussion | … | referrer_naming` above `access` | Read | holds (the contract runs to about `:310`, not `:305`; harmless) |
| `route-parts` holds `thread_routes` with an ignored edge to `document_api` | Read `.importlinter:554-575` | holds; the history module's edge is unstated (G-5) |
| "page size 50, at most 500 (as B6's pages)", 422 on `limit=501` | `list_request.py:38`, `:105`; `rp_persistence_services.yaml:347`; `problems.py:59` | **does not hold** (G-1) |
| `started_at_time` required on an activity (TC-2.2-7) | `rp_provenance.yaml` `Activity`; `rp_provenance.py:54` | **does not hold** (G-2) |
| item key `startedAtTime` (TC-2.3-5) | `core/domain/generated/context.jsonld:405-407` | **does not hold** (G-3) |
| a subclass dumped as itself in a page (D-6, D-9) | `responses.py:38`; `base.py:53-60`; Grep `serialize_as_any` | no mechanism in the code or the PLAN (G-4) |
| test files named as existing: `test_session_activity_adversarial.py`, `core/test_annotations.py`, `schema/test_specificity.py`, `api/test_thread_routes.py`, `test_ext_shacl.py`, `test_uml_toolkit.py`, `test_uml_golden.py`, `test_collaboration_referrers.py`, `test_library_interface.py`, `tests/fixtures/library/library.yaml`, `tests/integration/store/` | `ls`, `find` | hold |
| `History`'s module `model/technical/collaboration/rp_collaboration_services.yaml` exists | `ls` | holds |

### Verdict

Not ready: 8.88, below 9; at or above R-0005's 8.8, so the owner may accept it with G-1 to G-4
recorded, but the gate does not pass it. G-1 to G-4 are the ones a builder of 2.2, 2.3 or 3.5
would trip on (a test that cannot pass, or a choice the PLAN leaves to them); G-5 to G-8 are short
edits. With G-1 to G-5 folded in, a re-score of Specificity, Consistency and Disambiguation should
reach 9.

## Lead's acceptance 2026-12-09

Accepted at 8.88 under R-0005 (owner's rule: accept from 8.8, fold the small gaps in, no
re-run). G-1 to G-8 of the second run, and F-2 to F-10 of the first, are folded into `design.md`,
`tasks.md` and `proposal.md`; F-1 into `openspec/changes/README.md`. The lead checked the folds'
load-bearing facts against the code (`page_request` caps at 200 and answers 400; `ShelveBooks`
has `shelf_note`; pydantic 2.14.2 has `serialize_as_any`). Open for the owner: O-1 and O-2.
