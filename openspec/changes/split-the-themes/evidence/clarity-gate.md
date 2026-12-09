# Clarity gate of split-the-themes

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`, appetite VERY LARGE. Pass at 9/10 or above (the owner's
instruction, 2026-12-05). At most two runs; run 2 reads only the gaps run 1 listed. Who ran each:
P-0006, a fresh read-only reviewer who did not write the PLAN.

## The attack (before the gate)

A fresh read-only agent tried to break the PLAN against the code at `e15eea4bd` (2026-12-05). Its
18 findings, each checked against the code by the planner before folding:

| # | Severity | Finding | Fold-in |
|---|---|---|---|
| 1 | blocker | `test_log_calls.py:11`, `:60-73` refuses any module-level logger but `log = logging.getLogger(__name__)`; D-1.6's logger constants fail it | D-1.6: the face's `log` injected into parts; `test_log_calls.py` checks `self._log` calls (tasks.md "Loggers"); RISK-10 (B4, B6 prescribe the same constant) |
| 2 | major | `uuid4` is also called at `layout.py:69`, `session.py:1336`, `:1394` and three testkit modules; a `"urn:uuid:"` substring hits generated code and docstrings | D-12: the allow-list a table of kinds of id, `generated/` and `testkit/` excluded, constants only; D-8: `iris.activity_uuid(new_activity_id())` |
| 3 | major | stage 4a edits `kit.py:358`, `router.py`, `openapi.py` (B6 stages 2, 3) and `aggregates.py` (B14 stage 2) | waits added (D-5, proposal, README, tasks) |
| 4 | major | stage 4b edits `sse.py:32` (B6 stage 3) | wait added |
| 5 | major | after B10, `sparql.py`, `vocabulary.py`, `layout.py` are manifest inputs; tasks 3.4 and 5.5 lacked the own-worktree guard | D-13, tasks 3.4, 5.5 and the preamble; stage 4b waits for B10 |
| 6 | major | five planned EPICs (B8, B9, B11, B12, B13) edit the same modules | D-14: "in flight" read as in delivery; RISK-9 |
| 7 | major | `TenantRouting(get=records.get)` and records filling the routing cache form a cycle | D-3: `store_name_of`, `store_of` stay on the face; records get `remember`; worked example rewritten |
| 8 | major | the `Tenancy` face cannot fit 280 lines (31 public members) | D-3 estimate 290 to 340; A-1 to the owner (the public `records` part, CC-ISP) with a measured ceiling until the bundle PR |
| 9 | major | `select` and `reader` differ in signature between registries; tests call `WriteTransformers.select("Magazine")` | D-7: the base holds only what is shared; each subtype keeps its `select`, `reader`; `RootRuleRegistry`; no call site changes; TC-4.5c |
| 10 | minor | `rule_registry` needs `Reader` and `_ignore` above it | D-5: `ignore` moves to `aggregate_reader`; D-7: `rule_registry` above `aggregate_reader` |
| 11 | minor | `rule_runs`, `write_transformers` import their face | D-5: `rule_types.py` below them |
| 12 | minor | a part on its face's `|` row is independent of it | D-11: a row of its own directly below |
| 13 | major | the kit passes `schema_invariants(...)`, which carries `keys`; the `ValueError` would refuse it | D-9: equal keys accepted; TC-2.5f; the spec scenario |
| 14 | minor | B4's `CommitRules` holds the same four fields | RISK-8, an open issue |
| 15 | minor | `test_iris_policy.py:216` reads `iris._reserved` | D-10 row |
| 16 | minor | `tests/scene.py:91` assigns `_rules`; B5 may add a holder | D-10: named at stage start |
| 17 | minor | the allow-list named stage-3 modules; `commit_state.py` near 300 | D-12 names "the iris module holding `draw_id`"; D-8 names B4's fallback |
| 18 | minor | compiling the patterns at construction moves error timing | D-4: `cached_property` kept |

## Runs

run 1, 2026-12-05, 8.58/10, fail (fresh reviewer)
run 2, 2026-12-05, 9.23/10, pass (the same fresh reviewer, run 1's gaps only)

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 9 | 9.5 |
| Specificity | 0.20 | 9 | 9.5 |
| Consistency | 0.15 | 7.5 | 9 |
| Structure | 0.15 | 8.5 | 8.5 |
| Disambiguation | 0.15 | 8.5 | 9.5 |
| Reference clarity | 0.10 | 8.5 | 9 |

Run 2: gaps 1, 3, 4, 6, 7, 9, 11 to 16 closed; 2, 8, 10 partly closed; 5 open by choice (to the
owner). Item 12 still failed on six tasks without a `design.md#d-n` link. Two new minor gaps: N1
(the `__all__` scenario never applies to a library face, none defines `__all__`) and N2
(`ID_PREFIX`'s importer not repointed). After run 2 the planner closed N1 (the scenario says
review holds faces without `__all__`), N2 (the importer named in D-8 and task 5.5) and the six
links; not re-scored (the two-run limit).

Checklist items 10 (test cases placed) and 12 (deep links) failed; 11 passed. About 35
references spot-checked against the code, almost all exact. Minimums for VERY LARGE met: 12
anti-pattern rows, 26 error-matrix rows, 4 worked examples.

### Gaps of run 1, folded in

| # | Severity | Gap | Fold-in |
|---|---|---|---|
| 1 | major | the rp-messages spec allowed fewer kinds of UUID than D-12's table | the spec lists every kind and the exclusions |
| 2 | major | "a moved name at its old deep path" claimed an `ImportError` that a face's own import prevents | the scenario is "a face does not list a moved name"; D-12's face test checks `__all__` |
| 3 | major | `check_no_cycle` takes `_CollectionCheck`, mapped above it | `CollectionCheck` to `nesting_walk.py`; `HAND_WRITTEN` row |
| 4 | major | A-1 undecided | the owner's Q-19: DEC-17 (`tenancy.records`); TC-2.5g |
| 5 | minor | design.md 56 KB against a 24 KB budget | not folded: the maps stay in design.md (the precedent PLAN overran 2x); accepted by the owner, 2026-12-05 ([signoff.md](signoff.md)) |
| 6 | minor | `ensure_application_database`, `_routed_session` unmapped; renames unmarked | D-3 note |
| 7 | minor | "15 parameters" | 14 |
| 8 | minor | `_PROVISIONAL_PREFIX`, `ID_PREFIX` left to the builder | decided in D-8 |
| 9 | minor | no test for "ids are unchanged" | TC-5.5f |
| 10 | minor | tasks lacked `design.md#d-n` links | added |
| 11 | minor | stale lines (`.importlinter:156`, `:269`, `fake_session :532`) | corrected |
| 12 | minor | DEC-7 and D-1 fallbacks differed | DEC-7: first sentence |
| 13 | minor | D-1.4 named a `TYPE_CHECKING` exception D-11 lacks | D-1.4: none |
| 14 | minor | `comment_visibility` under 60 lines after D-8 | kept: a concept tests import on their own (D-1.3) |
| 15 | minor | "three rounds" | four rounds and the gate's question |
| 16 | minor | 6.1's Grep had no pattern | the pattern given |

## Re-check 2026-12-09 (stages 2 to 4b)

A fresh reviewer, `meaningfy-building:clarity-gate` (full gate), on the PLAN as revised on
2026-12-09 (uncommitted on `docs/recheck-themes-and-model-extension`), read against `develop` at
`43228c953` (`HEAD` of the worktree) and against the open branches on `origin`. Scope: design.md
and tasks.md for stages 2, 3, 4a and 4b; proposal.md as the EPIC. Accepted by design and not
counted as gaps: D-14's re-draw at stage start (the `access.py` and `discussion.py` faces);
`e15eea4bd` line numbers in rows the re-check did not touch; OQ-1 with its options and
recommendation.

### Score

| Criterion | Weight | Score | Why |
|---|---|---|---|
| Actionability | 0.25 | 9.0 | every row names symbols, sources and sizes; the three re-draws are stated rules, not gaps |
| Specificity | 0.20 | 8.5 | D-9's site count and lines claimed as of `43228c953` are not; A-1's "eleven delegates"; the `commit_state.py` "300" rule (G1 to G3) |
| Consistency | 0.15 | 8.5 | `fix/reference-classes`' reach understated; the Roadmap contradicts the task ticks; the `AGGREGATE_ROOT` row (G1, G4, G6) |
| Structure | 0.15 | 9.5 | tables for maps, waits, pins, errors and tests; a predictable task shape |
| Disambiguation | 0.15 | 8.5 | the `commit_state.py` limit rule has two readings once `fix/reference-classes` merges; keep or drop the `AGGREGATE_ROOT` re-export (G1, G4) |
| Reference clarity | 0.10 | 9.0 | every task links its D; a few Files lists miss a line the move must edit (G8) |

**Total 8.8 / 10 (8.825). Not a pass** (the gate needs 9; from 8.8 only the owner may accept).
G1 is a premise that will turn false before stages 3 and 4b start, which a 9 cannot hide.
Folding in G1 to G4 should bring the PLAN to at least 9; G5 to G10 are small edits.

Checklist: 1 Actionable pass; 2 Current **partial** (G1, G5, G7, G10); 3 Single source
**partial** (G6); 4 Decision, not wish pass (OQ-1 is an owner question with a recommendation);
5 Prompt-ready **partial** (D-9's site list, G2); 6 No future state pass; 7 No fluff pass;
8 Type identified pass; 9 Anti-patterns placed pass (12 rows); 10 Test cases placed pass (TC
tables per task, 20 scenarios in `specs/`, no manual check); 11 Error handling placed pass (26
rows); 12 Deep links pass; 13 No duplication pass. VERY LARGE minimums met (12 anti-patterns,
26 error rows, 4 worked examples).

### Gaps, ranked, each fixable

| # | Severity | Where | What is wrong | Fix |
|---|---|---|---|---|
| G1 | major | design.md:565-567 (D-14), tasks.md:218 (stage 4a header); design.md:54, :392-395 (D-8); tasks.md:193-195 (3.3), :295-296 (5.5) | `fix/reference-classes` (in delivery, 7 commits ahead of `develop`) is said to edit only `reference_collections.py` and `write_guards.py`. On `origin` it also edits `persistence/services/commit_state.py` (300 → 318, a new `CEILINGS` entry, "+16 the checks guards defer to the commit, #1034; +2 …, #932"), `transaction.py` (322 → 344; D-12's mint-site table cites `transaction.py:130`, `:185`), `guard_port.py`, `commit_request.py` and `api/services/aggregates.py` (a D-5 importer); and it grows `write_guards.py` 461 → 533 (+15.6 %, past D-14's 15 % drift line) and `reference_collections.py` 561 → 565. Once it merges, task 3.3's "`commit_state.py` measures 300, so its qualifier edit must keep it at or under 300" and D-8's "if the edit takes it over 300, B4's fallback" no longer have one reading: the module is already over 300 with a ceiling. | Name every file of the branch in D-14 and in the stage 3, 4a and 4b headers it reaches (3 and 4b through `commit_state.py`, `transaction.py`). Restate the rule once (D-8) and point to it from 3.3 and 5.5: "an edit of `commit_state.py` may not take it over its measured size or `CEILINGS` entry; if it does, B4's fallback (`commit_intake.py`) or #914's split applies". Add `write_guards.py` to the faces re-drawn at stage start (as `access.py`, `discussion.py`), since its drift is known today. |
| G2 | minor | design.md:441-445 (D-9, touched today), tasks.md:139-140 (2.5) | "counted on `43228c953`" but the lines are older: the sites are `test_tenancy.py:108` (`clock`), `:346` (`clock`, `guards`), `:912` (`clock` and `**`), `test_messagebus_adversarial.py:968` (`on_commit`), not `:105`, `:321`, `:833`, `:897`. "only nine pass a session keyword (the kit's seven; …)" counts five call sites and seven keywords; task 2.5 then reads "the nine construction sites and four `**kwargs` forwarders" (thirteen). | List the five sites with a session keyword (`kit_wiring.py:211` with seven keywords, the four test sites above) and the four `**kwargs` forwarders by path and line (`test_session_dependence_wiring.py:50`, `test_set_grants_roles.py:35`, `test_validators_adversarial.py:59`, `test_tenancy.py:912`); task 2.5 points to that list. |
| G3 | minor | design.md:159-163 (A-1); proposal.md DEC-17 | "drops those eleven delegates" lists `read`, `records`, `has_record`, which are private on `Tenancy` today (`_read` `:742`, `_records` `:760`, `_has_record` `:726`; no caller outside). The face has eight public delegates of `AccessRecords`, so A-1's size estimate and TC-2.5g's scope rest on a wrong count. | "drops its eight public delegates (`get`, `tenant_of`, `access_records`, `set_grants`, `tenants`, `visible_tenants`, `caller_access`, `database_names`); `tenancy.records` exposes `AccessRecords`' eleven public methods". |
| G4 | minor | design.md:214 (D-4, `schema_structure.py` face) | The face row keeps "the `AGGREGATE_ROOT` re-export its importers use (`:38`)" and in the same cell repoints those importers (`checks/boundary.py:11`, `checks/hard.py:40`, `listing.py:35`) to `schema`. The face itself does not use it (its one use, `:298`, moves to `schema_roots`). Keeping it is a re-export DEC-4 and the no-gos forbid; dropping it is what the repoint implies. | "the `AGGREGATE_ROOT` re-export (`:38`) goes (no shim, DEC-4): its three importers import it from `schema`". |
| G5 | minor | design.md:42-43 (Context) | `docs/tools/reference.py:224` and "`vars(cls)`" are stale: `listed_members` (`:231-240`) walks the MRO and lists the members of a class and of its private toolkit bases. The conclusion holds, but it also means D-7's `RuleRegistry` and `RootRuleRegistry` members are listed under each registry if the registries are in `python-api.adoc`. | Cite `reference.py:231-240` (`listed_members`) and add one line to D-7 on what `python-api.adoc` shows after the registry PR. |
| G6 | minor | tasks.md:357-358 (Roadmap) | Stage 1 shows `[ ] 1.1 · [ ] 1.2 ∥ [ ] 1.3 · [ ] 1.4`, while the list ticks 1.1 to 1.4 (#870). | Tick them in the Roadmap. |
| G7 | minor | design.md:567 (D-14) | "`feat/file-routes-per-class-1` (so far only generated manifests)": the branch (11 commits ahead) edits `rdf_persistence_generation/checks/boundary.py` and `checks/hard.py` (task 3.3 edits their `AGGREGATE_ROOT` import), `model/rp_core.yaml`, the OpenAPI golden and about 20 test files. It touches no module of stages 2 to 4b. | "edits the generator's checks (`boundary.py`, `hard.py`, which task 3.3 also edits) and no module of stages 2 to 4b". |
| G8 | minor | tasks.md:225 (4.2), :269-270 (5.2), :138 (2.5) | The Files lists name the lazy-map rows but not the `TYPE_CHECKING` imports of the same names in `rdf_persistence/__init__.py`: `:178-185` (the four rule types, `aggregate_rules`, `delete_rules`), `:199` (`state_iri`, `state_name`), `:195` (`SessionInvariants`). Task 4.2 also cites `:342`, `:345` for four rows `:342-345`. | Add the `__init__.py` import lines to each task's Files and write `:342-345`. |
| G9 | note | tasks.md:209 (3.4) | "`load_role_definitions` in 58 test files": 57 mention it, and about 20 import it from the root `rdf_persistence`, which does not change. | "its deep importers (the builder's `ast-grep` list)". |
| G10 | note | design.md:26, :259-260; tasks.md:218 | B14 stage 2 "merging": `feat/robustness-at-run-time-2` (14 commits ahead, last "hand over the robustness-at-run-time stage 2 close") has no pull request on 2026-12-09. | "delivered on its branch, no PR yet"; stage 4a waits for its merge either way. |

Also seen, below a gap: D-5's `rule_keys` row names `checked_roots`, `iri`, `chain`, `gather`,
`check_callable`, `check_key` without "(was `_…`)", while the same row marks `named_types`,
`model_class`, `select`; D-3's note (renames by D-1.5) covers D-3 only.

### Spot-checks (on `43228c953` unless named)

| # | Claim | Result |
|---|---|---|
| 1 | The eighteen modules of stages 2 to 4b hold 9,012 lines; each D-row size | exact: `tenancy.py` 1,058, `tenant_dump.py` 340, `migration_runner.py` 338, `migrations.py` 543, `iris.py` 800, `schema_structure.py` 686, `schema.py` 335, `vocabulary.py` 305, `sparql.py` 454, `access.py` 476, `aggregate_validators.py` 691, `write_guards.py` 461, `reference_collections.py` 561, `workflows.py` 462, `assignments.py` 372, `discussion.py` 462, `collaboration.py` 367, `messagebus.py` 301; sum 9,012 |
| 2 | Each of the eighteen has a `CEILINGS` entry; `PACKAGES` holds the test-control package | true (`test_module_size.py:17-21`, `:24-60`); `aggregate_validators.py` 694, `assignments.py` 378, `schema_structure.py` 702 sit above their size |
| 3 | `commit_state.py` 300; `tenant_archive.py` 287; `store_wiring.py` 47; `tenant_move.py` 87; `policy_file.py` 151; `collection_check.py` 26; `collection_rules.py` 40; `binding.py` 41; `aggregate_activities.py` 90 | exact; but see G1 for `commit_state.py` on `fix/reference-classes` (318) |
| 4 | `.importlinter`: `works-without-the-generate-extra` `:139` (sources `:145-159`), `collaboration-layers` `:296-324`, `testkit-fakes-parts` `:371`, `test-control-parts` `:385`, `tenancy-without-the-runner` `:394`; none of the new parts contracts exists | true |
| 5 | `themes-ordered`: iris below provenance below persistence (D-8, DEC-11) | true (`.importlinter:51-63`) |
| 6 | `tenancy.py`: `_session` `:205` with `guard` `:216`, `keys` `:191`, `_records` `:760`, `store_name_of` `:398`, `store_of` `:409`, `_routed_session` `:266`, `ensure_application_database` `:448`, `_moved` `:1039`, `_nquads` `:1048`, `_log_step` `:1053`, `DEFAULT_STORE` `:104`, `MAX_TENANT_CLASH_DRAWS` `:102`, `set_grants` `:863`, `caller_access` `:940` | exact |
| 7 | `Tenancy` has 20 constructor parameters (8 session keywords) and 31 public members; the new signature has 14 | true (`:134-157`; AST count 31) |
| 8 | 52 construction sites, 51 in 30 test files; the kit's at `kit_wiring.py:211`, invariants at `:207`; `SessionInvariants` at `schema_sessions.py:36` with field types from `core` and `referrers.py` | counts true; site lines stale (G2) |
| 9 | `Iris` `:204-788`, `_PROVISIONAL_PREFIX` `:106`, `draw_id` `:163`, `_id_of` `:285`/`:286`, `_new_id` `:538`, `account_of` `:663`, `_reads_reserved` `:677`, `activity_uuid` `:702`, `tenant_of_access` `:766`, `DEFAULT_IRIS` `:792` | exact (`_id_of` off by one) |
| 10 | TC-5.5a's list of sites outside the mint table: `uuid4` at `commit_state.py:291`, `provenance.py:36`; literals at `provenance.py:31`, `iris.py:106`, `stored_triples.py:90` | exact and complete (`testkit/` excluded; other hits are docstrings) |
| 11 | D-8's mint callers `discussion.py:445`, `:447`, `aggregate_activities.py:67`, `file_removal.py:53`; `ID_PREFIX` importer `test_activity_cost.py:26`; `is_canonical_uuid` `layout.py:102`; `from_graph` `mapper.py:320`; `activities` `session.py:308`; `decoding.py` importers | exact |
| 12 | D-10's nineteen `v.<factory>` qualifier sites and `test_term_models.py:70-75` | exact and complete in `rdf_persistence/` |
| 13 | `access.py`: `CONSTRUCT_CALLER_ACCESS` `:56`, `_IMPLY_READ` `:72`, `load_role_definitions` `:76`, `_level` `:88`, `_access_mapper` `:99`, `AccessRules` `:150`, `_scope` `:415`, `_relation_actions` `:440`, `_granted` `:473`; `_access_mapper` in five test files | exact |
| 14 | `aggregate_validators.py`: `AggregateReader` Protocol `:55`, `Decode` `:109`, `AggregateValidators` `:121`, `DeleteValidators` `:213`, `_Reader` `:303`, `root_types` `:410`, `WriteTransformer` `:490`, `WriteTransformers` `:500`, `_check_served` `:567`, `_checked_roots` `:647`, `_check_key` `:681`; the `find_checks` re-exports `:23-31`; the seven library importers | exact |
| 15 | Pins: `test_tenancy_stores.py:369`, `:386`, `test_tenant_dump.py:616`, `:722`, `:1021`, `:1295`, `test_messagebus.py:461`, `test_migration_files.py:233`, `test_aggregate_validators.py:798`, `scene.py:110`, `test_collaboration_collections.py:642`, `test_iris_policy.py:250`, `test_iris_application_adversarial.py:258`, `test_private_transaction_pieces.py:24`, `:58`, `test_term_models.py:270`, `test_lazy_exports.py:25`, `test_technical_split.py:590`, `HAND_WRITTEN` `:78`, `:102`, `INJECTED_LOGGER` `:15` | exact; `test_relay.py` patches are at `:364`, `:458`, `:491`, not `:355`, `:448`, `:478` (an untouched row, `e15eea4bd`, accepted) |
| 16 | `library_interface.py:21-29` `READING`, `:36-41` `LOADERS`; `lock_step.py:16`; `behaviour_documents.py:16-17`, `:19`; `statechart.py:14`; `rp_schema_templates.yaml:35`; `setup.cfg:21`; `generator.yaml:18-24`; `ruff.toml:77`; `store-and-read.adoc:598` | exact |
| 17 | `AGGREGATE_ROOT` re-export at `schema_structure.py:38`, importers `boundary.py`, `hard.py`, `listing.py` | true; the face does not use it (G4) |
| 18 | `reference.py:224` lists `vars(cls)` | stale (G5) |
| 19 | The readable-referrers routes `transaction_routes.py:94`, `file_routes.py:177`, `document_api.py:283`, `kit_writes.py:76`; `release_unreadable` at `kit_collaboration.py:96`; lazy map `__init__.py:320-321`, `:342-345`, `:351-352`, `:356` | exact |
| 20 | D-14's list of planned changes naming a stage module in their `tasks.md` | complete against every open change's `tasks.md`; `react-layer` archived |

### Waits checked

| Wait | Source | Result |
|---|---|---|
| B4 #849, B14 stage 1 #831, B14 stage 3 #841, B5 #883, #886, B6 #906, #916, #943, B10 #854, stage 1 #870 | `gh pr view` | all merged, 2026-12-05 to 2026-12-07 |
| B4, B5, B6, B10 archived | `openspec/changes/archive/` | `2026-12-05-split-the-session`, `2026-12-06-enforcement-in-the-core`, `2026-12-07-split-the-api-kit`, `2026-12-05-generator-boundary` present |
| #914, #920, #921, #922, #923, #924 before stage 3 | `gh issue view`; `openspec/changes/README.md:287-289` | all six open; the README states the owner's order; tasks.md:167 and design.md:48-58 agree |
| B14 stage 2 before stage 4a | `origin/feat/robustness-at-run-time-2`; README:311 | not merged, no PR (G10); the README row agrees it is a wait |
| In delivery: `fix/reference-classes`, `feat/file-routes-per-class-1` | `git diff origin/develop...origin/<branch>` | both open; their reach is understated (G1, G7) |
| Stage 4b waits all met | as above | true; task 5.5 holds on OQ-1 only |
| README row for `split-the-themes` | README:311 | agrees with the stage order of the PLAN |

### Not done

No make target, no test and no GitNexus call were run (the brief). Line numbers in rows the
re-check did not touch were sampled, not all checked. The branches were read by diff, not run.

## Lead's acceptance 2026-12-09

Accepted at 8.8 (8.825) under R-0005 (owner's rule: accept from 8.8, fold the small gaps in, no
re-run). G1 to G10 are folded into `design.md`, `tasks.md`, `proposal.md` and `handover.md`. The
lead checked the load-bearing sizes against the code (`tenancy.py` 1,058, `iris.py` 800,
`commit_state.py` 300, `tenant_archive.py` 287, `policy_file.py` 151; `placed_activity` at
`commit_state.py:283`). Open for the owner: OQ-1 (does task 5.5 wait for #914).
