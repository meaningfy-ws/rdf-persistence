> Derives from: EPIC `model-extension` (proposal.md), backlog B12 of the toolkit critical review. Decisions: DEC-1 to DEC-12 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-11 ([design.md#decisions](design.md#decisions)). Q-23, Q-24, Q-B12-1 to Q-B12-3 answered by the developer, 2026-12-05, each (a) (inputs/qa.md). Clarity gate: evidence/clarity-gate.md.

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (the edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Commit body
`Refs: model-extension <task> <D-n>`. Builders never commit, never run by hand `make test-fast`,
`make test`, `make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for
a long command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a
`timeout` around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree.
Three stages, one PR each (MEDIUM); review set for MEDIUM per `epic-delivery`. Stages 2 and 3 are
in the deferred pool ([D-12](design.md#d-12)): only stage 1 is delivered now, and the EPIC stays open.

**`make generate` guard.** Tasks 1.1, 1.3, 1.4, 2.2, 2.3, 3.1 to 3.6 edit a LinkML schema or a file
listed under `inputs` of an `rp-manifest.json` (the generator package; after B10, the modules of
`library_interface.READING`, which `schema_structure.py` is): such a task stops every pytest session
until `make generate` runs; its builder works in its own worktree and runs `make generate` there
after each edit, and the regenerated files go into its commit. Those tasks run one after the other
within a stage, never two at once. Tasks 1.2, 1.5, 2.1 edit no input.

**Stage rule (no drift).** Every existing test stays green with its assertions unchanged, except
the rows of "Tests moved or rewritten". A schema without an anchor, an extension or a mapping
generates byte-identical Python, TypeScript, context and shapes, apart from the toolkit's own new
classes and slot (stage 1) and tags (stage 3).

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): every new test gets
its row; each ADDED scenario of `specs/` is named by at least one row. Builders list their new
test ids; the lead adds the rows at each stage's close.

**Feature files** (`bdd-gherkin`, written by the builder of the task named, from the spec
scenarios, business language): `tests/feature/anchored_comments.feature` (1.2),
`tests/feature/aggregate_history.feature` (2.3), `tests/feature/comment_extension.feature` (3.5).

**Tests moved or rewritten** (each still runs in CI in the lane named):

| Test | Change | Lane | Still proves |
|---|---|---|---|
| a mapper test asserting a compact IRI is stored as given, if one exists (task 1.5 finds it with `grep -n "ex:" tests/unit/persistence/test_mapper*.py`) | built with a mapper without `expand_iri`, assertion unchanged | unit | a bare mapper keeps today's behaviour |
| `tests/generator/unit/test_ext_asciidoc.py` cases whose expected page is a whole-text snapshot of a class with mappings (`Principal`) | expected text gains the mappings row (1.4) | generator | the reference page of a class |

No test is removed.

## 0. Before the stages

- [x] 0.1 EPIC and PLAN written, attacked and gated, logged in
  [evidence/clarity-gate.md](evidence/clarity-gate.md) (planner, 2026-12-05). Accept: gate at or
  above 8.8 (R-0005).
- [x] 0.1b The developer's answers to Q-23, Q-24, Q-B12-1 to -3 (each (a), 2026-12-05) recorded
  in `inputs/qa.md` and folded into the DECs (planner).
- [x] 0.2 Confirm on `develop`:
  B6 merged through stage 4 (the comment body's name and module, `GET {member}/comments`, the
  `ThreadPage` body), B10 stage 1 (`library_interface.READING`), B4 (where `Session.activities`
  and its SPARQL template live) and B5 (how `Discussion` checks `ANNOTATE` and how a library verb
  checks `READ`); fold each drift into [D-2](design.md#d-2), [D-3](design.md#d-3),
  [D-6](design.md#d-6), [D-9](design.md#d-9) (RISK-1, RISK-7). `make reindex`;
  GitNexus impact on `Mapper.__init__`, `Discussion.comment`, `most_specific`,
  `_require_commentable` (lead). Accept: facts hold or are folded in; a HIGH or CRITICAL impact goes
  to the developer. Done 2026-12-07 at `develop` `031cae35b` (lead): every fact holds or is folded
  into D-2, D-3, D-5, D-6, D-9 ("At 0.2" notes); the impact lines are in the stage's briefs.

## 1. Stage 1: W3C forms (anchor, file mappings, compact IRIs)

Wave A: 1.1, 1.5 (no shared file). Wave B: 1.2, 1.4. Wave C: 1.3, 1.7 (disjoint files). Wave D: 1.6.
Task 1.7 (#762, [D-13](design.md#d-13), [D-14](design.md#d-14)) joined the stage after the PLAN
gate; it follows 1.2 (`discussion.py`) and 1.5 (`unit_of_work.py`).

- [x] 1.1 The anchor model ([D-1](design.md#d-1), DEC-1, DEC-2). Layer: model (domain, generated).
  Files: `rdf_persistence/model/rp_discussion.yaml`; the regenerated toolkit outputs. Own worktree,
  `make generate`. Tests: new `tests/unit/collaboration/test_anchor_model.py` (unit). Test first:
  TC-1.1-1 red (no `Anchor`). Accept: table green; `rp-generate --check` clean; the schema lock
  records the additions at version 3 with no migration asked.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.1-1 | `Anchor(has_source="https://ex.org/b1")` | builds; `has_selector` is `None` |
  | TC-1.1-2 | `Anchor(has_source=…, has_selector={"type": "TextQuoteSelector", "exact_text": "a"})` validated | `has_selector` is a `TextQuoteSelector` |
  | TC-1.1-3 | `TextPositionSelector(start_position=-1, end_position=2)` | `ValidationError` |
  | TC-1.1-4 | `Anchor(has_selector=Selector())`; `{"type": "Selector"}` in `has_selector` (D-15) | refused (abstract), as `class-hierarchy-parts` DEC-1 types the slot |
  | TC-1.1-5 | a `Comment` with an anchor, `mapper.to_triples` then `from_graph` | equal model; the graph types the anchor `oa:SpecificResource` and the selector `oa:TextQuoteSelector` |
  | TC-1.1-6 | that graph (worked example 1) validated with pyshacl against the toolkit's generated `shapes.ttl` | conforms (the closed `Comment` shape admits `rp:anchor`; the selector's single type passes the `oa:Selector` range as the shapes check a subclass today) |

- [x] 1.2 Posting an anchored comment ([D-2](design.md#d-2), DEC-3), after 1.1. Layer: services.
  Files: `rdf_persistence/collaboration/services/discussion.py` (`comment`, new `_require_anchor`
  reading the caller's view `get_graph` once when an anchor is given (D-2, "At 0.2"), `_store`), `collaboration.py` (`comment(..., anchor=)`).
  Tests: `tests/unit/collaboration/test_collaboration_discussion.py`,
  `test_collaboration_discussion_adversarial.py` (unit); `tests/feature/anchored_comments.feature`
  with its test module (feature). Test first: TC-1.2-1 red. Accept: table green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.2-1 | comment on toy book `b1` with anchor source `b1`, property `dcterms:description`, quote `"a third"` | stored; `thread(b1)` returns it with the anchor |
  | TC-1.2-2 | anchor source a part IRI of `b1`'s graph, no property, no selector | stored |
  | TC-1.2-3 | anchor source another book `b2` | `InvalidBody` naming the source |
  | TC-1.2-4 | selector, no anchored property | `InvalidBody` "a selector needs the anchored property" |
  | TC-1.2-5 | anchored property `ex:none`, absent on `b1` | `InvalidBody` naming it |
  | TC-1.2-6 | position selector 5..2 | `InvalidBody` "start after end" |
  | TC-1.2-7 | quote `"  "` | `InvalidBody` "the quoted text is blank" |
  | TC-1.2-8 | an anchor with `reply_to` | `InvalidBody` "a reply is anchored by the comment it answers" |
  | TC-1.2-8b | anchor source the skolem IRI or blank-node label of a node in `b1`'s graph | `InvalidBody` naming the source |
  | TC-1.2-9 | TC-1.2-1, then `b1`'s description replaced | the comment and its quote unchanged |
  | TC-1.2-10 | a comment without anchor | as today; the graph has no `rp:anchor` |

- [x] 1.3 The comment route takes an anchor ([D-3](design.md#d-3)), after 1.2 and B6 stage 4.
  Layer: entrypoints, model (technical). Files: B6's comment body in
  `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml` (import `rp_discussion`, slot
  `anchor`), B6's comments route module (pass `anchor=`). Own worktree, `make generate`. Tests: B6's
  comment route test file (unit). Test first: TC-1.3-1 red. Accept: table green; the OpenAPI
  operation names the `Anchor` component. If B6 is not merged at stage start, this task moves to
  stage 2 (D-3).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.3-1 | `POST …/b1/comments` with worked example 1's body | 201; the answer's `anchor.has_selector.exact_text` is `"a third"` |
  | TC-1.3-2 | the same with `"has_selector": {"type": "Selector", …}` | 422 naming the abstract class |
  | TC-1.3-3 | TC-1.2-3's anchor | 422 |

- [x] 1.4 File mappings and their rendering ([D-4](design.md#d-4), DEC-4). Layer: model, generator.
  Files: `rdf_persistence/model/rp_files.yaml`, `rdf_persistence_generation/extensions/asciidoc.py`,
  the regenerated reference partials. Own worktree, `make generate`. Tests:
  `tests/generator/unit/test_ext_asciidoc.py` (generator). Test first: TC-1.4-1 red. Accept: table
  green; the stage rule (no Python, TypeScript, context or shape byte changes from the mappings).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.4-1 | the reference of `StoredFile` | a row "W3C mappings" with `close: ldp:NonRDFSource`, `close: dcat:Distribution` |
  | TC-1.4-2 | the reference of slot `byte_size` | `exact: dcat:byteSize` |
  | TC-1.4-3 | the reference of `Principal` | `exact: ODRL:Party` |
  | TC-1.4-4 | a class with no mappings | no "W3C mappings" row |
  | TC-1.4-5 | the generated `shapes.ttl`, context and Python of the toy schema before and after | byte-identical, but for the contexts' new prefix declarations (no term changes; D-15) |

- [x] 1.5 Compact IRIs expanded on write ([D-5](design.md#d-5), DEC-5). Layer: services. Files:
  `rdf_persistence/persistence/services/mapper.py` (`Mapper.__init__`, new `Mapper.expanded`,
  `UnitOfWork.commit` in `unit_of_work.py` (D-5, "At 0.2"), module docstring), `rdf_persistence/api/entrypoints/kit.py` (or B6's
  `kit_wiring.py`). Tests: `tests/unit/persistence/test_mapper_values.py`,
  `test_mapper_unit_of_work.py` (unit), a case in `tests/unit/api/test_service_kit.py` (unit). Test
  first: TC-1.5-1 red. Accept: table green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.5-1 | `Mapper.expanded` with `expand_iri` mapping `ex:` to `https://example.org/`; an IRI slot `ex:a` | the copy holds `https://example.org/a` |
  | TC-1.5-2 | the same, `zz:a` (undeclared); `urn:x:1`; `https://example.org/c` | unchanged |
  | TC-1.5-3 | the same, an enum slot | unchanged (`holds_iri_value` excludes it) |
  | TC-1.5-4 | the same, a multivalued reference slot `["ex:b2", "ex:b3"]` and an owned part's IRI slot | every value expanded; the root's and the part's `id` unchanged |
  | TC-1.5-5 | a mapper without `expand_iri` | `expanded(obj) is obj` |
  | TC-1.5-6 | the kit, toy schema: a book written with a CURIE reference; a collection whose member is `ex:b1` | stored full IRIs; the collection write guard accepts the member |
  | TC-1.5-7 | `UnitOfWork.add(book)`, then the caller sets another CURIE reference on `book`, then `commit` | both references stored expanded (the edit after `add` is kept) |

- [x] 1.7 A comment committed with its aggregate (#762, [D-14](design.md#d-14)), after 1.2 and 1.5.
  Layer: services. Files: `rdf_persistence/collaboration/services/discussion.py`,
  `collaboration.py` (`comment(..., transaction=)`), `rdf_persistence/persistence/services/transaction.py`
  (one read-only method: the triples collected for a root), `unit_of_work.py` (`commit(..., also=)`).
  Tests: new `tests/unit/collaboration/test_comment_in_transaction.py` (unit), a case in
  `tests/unit/persistence/test_mapper_unit_of_work.py` (unit), `tests/feature/anchored_comments.feature`
  gains the scenarios of "A comment may be committed with the aggregate it comments on" (feature).
  Test first: TC-1.7-1 red. Accept: table green; the docstrings name the `CREATE` judgement.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.7-1 | no guard: a `Session.transaction` adds toy book `b9`; `comment(b9, "x", transaction=tx)` in the block | after the block both are stored; `thread(b9)` holds the comment |
  | TC-1.7-2 | the same, the block raises after the comment | neither `b9` nor a comment stored |
  | TC-1.7-3 | a stored `b1`, `comment(b1, "x", transaction=tx)` | stored with the caller's commit; its activity is the transaction's command |
  | TC-1.7-4 | a target neither stored nor collected | `NotFound`; nothing collected |
  | TC-1.7-4b | a target the same transaction removes | `NotFound` (D-15) |
  | TC-1.7-5 | a transaction of another session; `command=` with `transaction=` | `ValueError` each |
  | TC-1.7-6 | a guarded caller with `ANNOTATE` on a stored `b1`, no `CREATE` | `Forbidden` at commit; no comment stored |
  | TC-1.7-7 | a guarded caller with both, a new `b9` and its comment | both stored |
  | TC-1.7-8 | an anchor whose source is a part of `b9`, `b9` collected in the transaction | the anchor check reads the collected triples; stored |
  | TC-1.7-9 | `UnitOfWork.add(b9)`; `commit(also=...)` commenting `b9` | both stored; `also` raising stores neither |
  | TC-1.7-10 | `commit(batches=True, also=...)` | `ValueError` |
  | TC-1.7-11 | (D-16 F-2) a stored `b1` commented in a transaction; another session removes `b1` before the block ends | `Conflict`; the removal stands; no comment stored |
  | TC-1.7-12 | (D-16 F-2) a stored `b1` the same transaction replaces, then commented | the comment is stored with the replacement |
  | TC-1.7-13 | (D-16 F-4) `b9` collected in the transaction; an anchor whose source is not in the collected triples | `InvalidBody`; nothing stored |

- [x] 1.6 Docs, stage 1 ([D-2](design.md#d-2), [D-4](design.md#d-4), [D-5](design.md#d-5), [D-14](design.md#d-14)). Layer:
  docs. Files (there is no `user-manual/` folder; the pages that answer each question, D-15):
  `howto/discussion.adoc` (anchors; a comment in the caller's commit),
  `howto/serve-collaboration-routes.adoc` (the anchor in the body), `howto/store-and-read.adoc`
  (compact IRIs, what is not expanded, and the SPARQL update for old data, RISK-3),
  `howto/files.adoc` (the mappings), `CHANGELOG.md`; no page added, so `questions.adoc` unchanged. Check: `make check-docs` (checker). Accept:
  green; no consumer term.

## 2. Stage 2: the history

**In the deferred pool** ([D-12](design.md#d-12), the owner 2026-12-06): not built now; read the
"At 0.2" note of [D-6](design.md#d-6) first when it is taken up.

Wave A: 2.1. Wave B: 2.2. Wave C: 2.3. Wave D: 2.4.

- [ ] 2.1 `Session.history` ([D-6](design.md#d-6)). Layer: services (persistence). Files: the
  module of `Session.activities` and of `READ_ACTIVITIES` (after B4). Tests:
  `tests/unit/persistence/test_session_activity_adversarial.py` (unit; the in-memory store),
  `tests/integration/` case on the containers' store (integration). Test first: TC-2.1-1 red.
  Accept: table green; `make test-containers` at stage close (lead).

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.1-1 | `b1` added, replaced twice; `history(b1, limit=10, offset=0)` | three activity graphs; selected count 3 |
  | TC-2.1-2 | the same, `limit=1, offset=1` | the first replace only (the inner order by start time); count 1 |
  | TC-2.1-3 | one commit that changed `b1` and `b2` | that activity, its graph holding both generations (narrowing is 2.2's) |
  | TC-2.1-4 | an activity with relay marks | the marks absent |
  | TC-2.1-5 | a comment posted on `b1` | not in `b1`'s history |
  | TC-2.1-6 | an IRI with a `>` in it | refused by `term` before any query (as today) |

- [ ] 2.2 `Collaboration.history` ([D-6](design.md#d-6)), after 2.1. Layer: services
  (collaboration). Files: `collaboration.py`, `aggregate_activities.py` (`_about` shared),
  `rdf_persistence/model/technical/collaboration/rp_collaboration_services.yaml` (`History`; own
  worktree, `make generate`). Tests:
  new `tests/unit/collaboration/test_collaboration_history.py` (unit). Test first: TC-2.2-1 red.
  Accept: table green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.2-1 | TC-2.1-1, a reader | `items` `[Add, Replace, Replace]`, oldest first, `was_associated_with` set; `next_offset` `None` |
  | TC-2.2-1b | five activities, `limit=2, offset=0`; then one of the first two refused by its class | `next_offset` 2; the page holds one item and `next_offset` is still 2 |
  | TC-2.2-2 | an `ApproveBook` transition of the toy | read as `ApproveBook` |
  | TC-2.2-3 | TC-2.1-3 | the activity holds only `b1`'s generation |
  | TC-2.2-4 | a caller without read on `b1` | the READ refusal as today's verbs raise it |
  | TC-2.2-5 | an IRI with no graph | `NotFound` |
  | TC-2.2-6 | `limit=0`; `limit=501`; `offset=-1` | `InvalidBody` |
  | TC-2.2-7 | an activity graph missing its required `started_at_time` | skipped; one `WARNING` naming it |
  | TC-2.2-8 | an activity typed with a class the schema lacks, and `prov:Activity` | read as `Activity` |

- [ ] 2.3 The history route ([D-6](design.md#d-6)), after 2.2 and B6 stage 4. Layer: entrypoints,
  model (technical). Files: `rp_api_entrypoints.yaml` (`HistoryPage`), B6's route module for the
  member families. Own worktree, `make generate`. Tests: the route test beside B6's comments test
  (unit); `tests/feature/aggregate_history.feature` with its test module (feature). Test first:
  TC-2.3-1 red. Accept: table green; the OpenAPI operation names `HistoryPage` and its refusals.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.3-1 | `GET …/b1/history` | 200, `items` oldest first, `limit` 50, `offset` 0, no `next_offset` |
  | TC-2.3-2 | `GET …/b1/history?limit=501` | 422 |
  | TC-2.3-3 | `GET …/gone/history` | 404 |
  | TC-2.3-4 | a caller the gate refuses `READ` | the gate's status as for `GET {member}` |
  | TC-2.3-5 | an item's keys through the generated context | `startedAtTime` expands to `prov:startedAtTime` |

- [ ] 2.4 Docs, stage 2 ([D-6](design.md#d-6)). Files: `user-manual/collaboration.adoc` (history), the API reference page.
  Check: `make check-docs`. Accept: green.

## 3. Stage 3: a declared extension of a toolkit class

**In the deferred pool** ([D-12](design.md#d-12), the owner 2026-12-06): not built now; read the
"At 0.2" note of [D-9](design.md#d-9) first when it is taken up. At the gate: the developer chose
Q-23 (a) over deferring, knowing no target link needs it today. Wave A: 3.1. Wave B: 3.2. Wave C: 3.3.
Wave D: 3.4. Wave E: 3.5. Wave F: 3.6. Wave G: 3.7.

- [ ] 3.1 The tags ([D-7](design.md#d-7), DEC-9). Layer: model. Files: `rp_core.yaml`
  (`RpAnnotation` `rp_extensible`, `rp_extends`), `rp_discussion.yaml` (`Comment`
  `rp_extensible: true`). Own worktree, `make generate`. Tests: the existing `RpAnnotation` test of
  `rp-metamodel` (unit). Test first: TC-3.1-1 red. Accept: green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.1-1 | `RpAnnotation.RP_EXTENDS`, `RP_EXTENSIBLE` | `"rp_extends"`, `"rp_extensible"`, each with a description |
  | TC-3.1-2 | the metamodel's classes with `rp_extensible` | exactly `Comment` |

- [ ] 3.2 The extension check ([D-7](design.md#d-7)), after 3.1. Layer: generator. Files: new
  `rdf_persistence_generation/checks/extension.py`, `checks/hard.py`, `checks/project_iris.py`
  (`_is_clash` exemption), `rdf_persistence/schema/services/schema_structure.py` (new
  `extension_of`, created here because this check, the SHACL step of 3.3 and the library of 3.4 all
  read it; its case TC-3.4-1 is written and made green in this task). Own worktree,
  `make generate`. Tests: new `tests/generator/unit/test_check_extension.py` (generator), small
  schemas in `tmp_path`. Test first: TC-3.2-1 red. Accept: table green; the toy and every example
  pass.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.2-1 | worked example 3's `ReviewComment` | no problem |
  | TC-3.2-2 | `rp_extends: Ghost` | E1 |
  | TC-3.2-3 | `rp_extends: Activity` (not extensible) | E2 |
  | TC-3.2-4 | `is_a: Described` | E3 |
  | TC-3.2-5 | `class_uri: ex:ReviewComment` | E4 |
  | TC-3.2-6 | own slot `severity` required; `slot_usage: {body_value: …}`; `rp_path: x` | E5, one problem each |
  | TC-3.2-7 | own slot with `slot_uri: oa:bodyValue` | E6 |
  | TC-3.2-8 | two extensions of `Comment` in two modules | E7 naming both |
  | TC-3.2-9 | `is_a: Comment`, `class_uri: oa:Annotation`, no `rp_extends` | E8 |
  | TC-3.2-10 | `project_iri_problems` on worked example 3's schema | no problem |
  | TC-3.2-11 | the same plus a third class with `class_uri: oa:Annotation` | a clash naming the three |

- [ ] 3.3 The extension's shape ([D-8](design.md#d-8)), after 3.2. Layer: generator. Files:
  `rdf_persistence_generation/extensions/shacl.py`. Own worktree, `make generate`. Tests:
  `tests/generator/unit/test_ext_shacl.py` (generator). Test first: TC-3.3-1 red. Accept: table
  green; the toy's shapes byte-identical (no extension there until 3.7).

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.3-1 | a schema with `ReviewComment` | one node shape with `sh:targetClass oa:Annotation`, closed, with `ex:severity` and `oa:bodyValue` |
  | TC-3.3-2 | that shape and a comment graph with `ex:severity` | conforms |
  | TC-3.3-3 | a schema without an extension | today's shapes, byte-identical |

- [ ] 3.4 The extension at run time ([D-9](design.md#d-9)), after 3.3. Layer: schema services,
  services. Files: `rdf_persistence_generation/library_interface.py`
  (`READING` unchanged if it lists the module; else the name), `schema/services/specificity.py`,
  `discussion.py`, `collaboration.py` (pass `models`; `comment(..., fields=)`). Own worktree,
  `make generate` (`schema_structure.py` is an input). Before editing: `ast-grep` every caller of
  `most_specific` and of `get_class(COMMENT)` / `Comment` in `rdf_persistence/`, listed in the
  report (RISK-4). Tests: new `tests/unit/collaboration/test_comment_extension.py` (unit), a case in
  the specificity tests and in `test_collaboration_referrers.py` (unit). Test first: TC-3.4-1 red.
  Accept: table green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.4-1 | `extension_of(view with ReviewComment, "Comment")`; without | `"ReviewComment"`; `"Comment"` |
  | TC-3.4-2 | `most_specific(view, ["Comment", "ReviewComment"])` | `"ReviewComment"` |
  | TC-3.4-3 | `comment(b1, "x", fields={"severity": "major"})` | stored; `thread` returns a `ReviewComment` with it |
  | TC-3.4-4 | a comment stored before the extension existed, read with it | a `ReviewComment` with `severity` `None` |
  | TC-3.4-5 | `fields={"body_value": "y"}`; `{"nope": 1}`; `{"severity": "bogus"}` | `InvalidBody` naming the key, the key, the value's location |
  | TC-3.4-6 | `fields={...}` on a schema without an extension | `InvalidBody` "the schema declares no extension of Comment" |
  | TC-3.4-7 | the referrers of `b1` holding an extended comment | one row, named `ReviewComment` |

- [ ] 3.5 The comment route carries `fields` ([D-9](design.md#d-9)), after 3.4. Layer:
  entrypoints, model (technical). Files: `rp_api_entrypoints.yaml` (B6's comment body `fields`),
  B6's comments route and its OpenAPI operation. Own worktree, `make generate`. Tests: B6's
  comments route test (unit); `tests/feature/comment_extension.feature` with its test module
  (feature). Test first: TC-3.5-1 red. Accept: table green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.5-1 | worked example 3's `POST` | 201 with `severity` |
  | TC-3.5-2 | `GET …/comments` | items carry `severity` |
  | TC-3.5-3 | the OpenAPI of a schema with the extension; without | `fields` refers to the extension's component; no `fields` documented |
  | TC-3.5-4 | `fields` with a toolkit key | 422 naming it |

- [ ] 3.6 The converter reports a toolkit link ([D-10](design.md#d-10), DEC-10). Layer: generator
  (UML). Files: `rdf_persistence_generation/model/rp_generation.yaml` (`ReportKind`),
  `uml/services/links/link_slots.py`. Own worktree, `make generate`. Tests:
  `tests/generator/unit/test_uml_toolkit.py` (generator). Test first: TC-3.6-1 red. Accept: table
  green; the golden conversion's files unchanged (`test_uml_golden.py`).

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.6-1 | a model drawing `oa:Annotation` → `Severity` as role `severity` | report line `toolkit-link-not-generated Comment.severity matches none`; exit 0 under `--check` if nothing else fails |
  | TC-3.6-2 | a drawn `oa:Annotation` role `oa:hasTarget` | `toolkit-link-not-generated Comment.hasTarget matches has_target` |
  | TC-3.6-3 | a model with no such link | no line of that kind |
  | TC-3.6-4 | a link held by a class left out by a not-generated stereotype | no line of that kind |

- [ ] 3.7 Docs and the toy, stage 3 ([D-7](design.md#d-7) to [D-10](design.md#d-10)). Files: new `docs/modules/ROOT/pages/howto/extend-a-toolkit-class.adoc`
  (with its question in `questions.adoc`), `howto/uml-to-linkml.adoc` (the report kind), a toy
  extension in `tests/fixtures/library/` only if a feature test of 3.5 needs it (else in
  `tmp_path` schemas). Check: `make check-docs`. Accept: green; no consumer term.

## 4. After merge

- [ ] 4.1 The lead closes the questions in `inputs/qa.md`, records any re-shape, and hands the
  change to `spec-stewardship` for the archive when stage 3 merges.

## Open issues

- [ ] A length cap on a selector's texts (`exact_text`, `prefix_text`, `suffix_text`) for the
  library path, if a consumer needs one; the route is bounded by `max_body_bytes` (D-16).
- [ ] Public names for `Transaction._require_open_of` and `_require_present`, which
  `collaboration/` calls (D-15, D-16).
- [ ] Split `collaboration/services/discussion.py` by concern (the anchor checks, the joined
  transaction, the thread reads) back under its size ceiling; it is at 444 lines after stage 1
  (D-17).
- [ ] Check `howto/store-and-read.adoc` whole against the code and move its `:page-checked:`;
  stage 1 checked only its own parts (D-18).
- [ ] At the next release: an upgrade note for RISK-2 and RISK-3 in
  `reference/upgrade-notes.adoc`, with the SPARQL `UPDATE` of `howto/store-and-read.adoc#compact-iris`
  (D-18).

- [ ] Other selectors (`oa:FragmentSelector`, XPath, CSS, range, SVG): only when a consumer names
  one (DEC-2).
- [ ] An extension drawn in EA: the converter writes the extension class instead of a report line
  (DEC-10); needs a drawing convention first.
- [ ] Further extensible toolkit classes: each with the reader that builds it named (DEC-9).
- [ ] `prov:wasRevisionOf` between an aggregate's versions (F-P4-009), and a history of a removed
  aggregate (B9's gated SPARQL) (DEC-6).
- [ ] A library-level term map so a mapper built outside the kit expands compact IRIs too (D-5).
- [ ] The history as JSON-LD (`Accept: application/ld+json`), framed: with B6's pages, if they
  gain it.
- [ ] Files as DCAT data (option (b) of Q-B12-2) if a consumer needs a DCAT catalogue.

## Roadmap

Stage 1 → stage 2 → stage 3, one PR each into `develop`; stages 2 and 3 wait in the deferred pool
(D-12). Stage 1 may start once B6 stage 4 and B10
stage 1 are on `develop`; without B6, task 1.3 moves to stage 2.

## Verification

Per stage, the lead: `make check-all` once before the PR and once after the fix pass;
`make test-containers` for stage 2 (a SPARQL template); `make check-docs` by the checker; the
scenario map rows; the developer signs the stage's scenarios off before its build.
