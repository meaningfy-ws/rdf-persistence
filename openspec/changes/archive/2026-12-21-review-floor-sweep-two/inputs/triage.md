# Triage: the review-floor issues on `develop` (head `7c5d1b882`, 2026-12-18)

Planner's triage, provisional; the owner decides at the PLAN's sign-off and the lead edits the
issues. Every checkbox of #1057, #949, #692, #969, #1050 and #698 item 2 was checked against the
code and tests of this checkout. Nothing was run: each verdict is a read. Verdicts:

- **true**: still holds on this checkout; **in** (this change, stage given) or **out** (left in
  its issue, why given);
- **done**: already fixed, evidence given;
- **n/a**: no longer applies or has no action.

Files have moved since the issues were written (`split-the-api-kit`, `split-the-themes` stages 1
and 2, #914 and #920 to #924): where a path in an issue is stale, the row gives the current one.
Item ids of #1057 are the archived design's (`R-n`, `2026-12-09-robustness-at-run-time/design.md`,
the review findings); of #949 and #692 the issue's own, in its order.

## #1057 the floors of `robustness-at-run-time`

| Item | Verdict | Evidence |
|---|---|---|
| R-1 TC-1.4d `after_release >= 1` does not prove the shielded close | true, in (stage 2) | `tests/unit/tenancy/test_tenant_dump.py` `test_tc14d_a_cancelled_dump_waits_for_the_running_write_then_closes_the_archive`, `_Sink.after_release`; `_spy_tar_close` exists in the same file for the restore |
| R-2 TC-1.4c `match=END` also matches other messages | true, in (stage 2) | same file, `test_tc14c_a_sink_that_fails_leaves_an_archive_without_its_end_and_no_log`: `pytest.raises(InvalidBody, match=END)`; `END` is `"end"` in `tenancy/services/tenant_archive.py` |
| R-6 TC-1.2c connects to `127.0.0.1:1` in the unit tier | true, in (stage 2) | `tests/unit/core/test_http.py` `test_a_connection_that_cannot_be_opened_is_unavailable`; `tests/integration/network/` holds only `test_loading_network.py` |
| R-7 perf test patches without `# X2` | true, in (stage 2) | `tests/perf/test_write_costs.py` `install_timing_locks` (`patch.setattr` of `SPARQL_PARSER_LOCK`, `_PYLD`) and `validate_spy` (`monkeypatch.setattr(shacl, "validate_warm", ...)`); the marker is used in `tests/unit/schema/test_shacl.py` |
| R-8 TC-1.5f does not check the generator closes before the tar | true, in (stage 2) | `test_tc15f_a_failing_put_closes_the_blob_generator_and_the_tar_and_leaves_nothing`: `generator_closed` and `closes` are two lists, no order |
| R-9 TC-1.4b repeats the member order of TC-1.4a | true, in (stage 2) | `test_tc14b_a_dump_of_two_blobs_keeps_the_members_in_todays_order` beside `test_a_dump_holds_the_manifest_the_graphs_the_blobs_and_the_end_marker_in_that_order` |
| R-10 one stream `Then` asserts three things | true, in (stage 2) | `tests/feature/test_catalogue_stream.py` `_cut_stream` ("the stream holds the 200 lines of the first page and no line reports an error"), step of `catalogue_stream.feature` |
| R-12 docstring lost the space in `-- <command...>` | true, in (stage 2) | `test-control/rdf_persistence_test_control/run_queue.py` module docstring reads ``--<command...>`` |
| R-13 no text test of the release workflow's check steps | true, in (stage 2) | `.github/workflows/release.yaml` has the step "Both wheels carry the release version and run"; no test under `tests/` names `release.yaml` (`tests/unit/tooling/test_ci_workflows.py` covers `ci.yaml` only) |
| R-16 `howto/test.adoc` § test-control: three warnings | true, in (stage 2) | `docs/modules/ROOT/pages/howto/test.adoc` `#install-test-control`: no sentence says why types still come from `rdf_persistence.testkit.generated`; the GitHub Release `vX.Y.Z` is named, not linked; the release that ships the distribution is not named |
| R-17 problems 5 to 15 of the cold read, in older text | true, out | the issue names none of the eleven problems, and the archived design says the text predates the stage; no item can be checked or closed. Stays in #1057 |
| R-19 existence oracle through 404-before-422 | n/a | the archived design downgrades it: not reachable through a route (`Documents`' callers `may_modify` and `guard.decide` check first); DD-15 stands; no action |
| R-20 `_transformed` and `_replace_triples` take `tenant`, `principal`, `guard` beside `session` | true, in (stage 3) | `rdf_persistence/api/services/aggregates.py` `Aggregates._transformed` (nine parameters), `_replace_triples`. Assumed: the session holds all three, as the finding says; the builder checks |
| R-21 test name, row id and docstring still describe a lone class reading more than a family | true, in (stage 2) | `tests/unit/api/test_subclass_under_parent_path.py` `test_a_replace_opens_a_class_read_session_only_for_a_family`: both parameters expect 2 reads, ids `no-descendant-no-class-read`, `descendant-reads-the-stored-class` |
| R-22 `_planning_read`'s slot-rules and no-read branches untested | true, in (stage 2) | `Aggregates._planning_read`; `tests/unit/api/test_write_round_trips.py` `test_a_batch_opens_one_session_and_reads_each_replaced_aggregate_once` and `test_a_replace_of_a_lone_class_opens_one_session` name neither branch; no test of `tests/unit/api/` was found that sets a guard with slot rules in a batch (assumed: the builder greps again) |
| R-23 batch `_planning_read` fires on `transforms(cls)`, a 404-first order | true, in as a record (stage 2) | `Aggregates._planning_read` reads for `self.transforms(cls)`; narrowing it changes which refusal a batch answers first, so only the order is recorded (DEC-5) |
| R-24 TC-2.1f checks the 200 and one `vet_root` call, not the body | true, in (stage 2) | `tests/unit/api/test_write_round_trips.py` `test_a_replace_of_the_tenant_root_is_vetted_and_answered` |
| R-25 split the batch path out of `aggregates.py` | true, out | `rdf_persistence/api/services/aggregates.py` (563 lines, `tests/unit/tooling/test_module_size.py` ceiling). The design says "in a change of its own"; `split-the-themes` (4a), `file-routes-per-class` and `fine-grained-access` designs name the file (DEC-6) |
| R-26 docstring "a guard always has it"; `stored or` | true, in (stage 3) | `Aggregates._replace_triples` docstring; `rdf_persistence/persistence/services/session.py` `Session.completed`: `(stored or await self.stored_graph(iri))[0]`. The `is None` is the same edit as R-38a |
| R-27 two tests mapped to "an aggregate of another class" | true, in (stage 2) | `tests/audit/scenario-map.csv` rows of `test_a_replace_at_a_stale_version_conflicts_and_changes_nothing` and `test_a_replace_with_an_invalid_body_is_refused_as_the_aggregate_allows` (scenario "A generic write reads the aggregate once", "an aggregate of another class") |
| R-28 `api.adoc` step 12 wording | true, in (stage 2) | `docs/modules/ROOT/pages/architecture/api.adoc` (the lone-class check "unless a write transformer applies") against `_planning_read` |
| R-32 `tenant_dump` imports 13 underscore-named helpers of `tenant_archive` | true, in (stage 3) | `rdf_persistence/tenancy/services/tenant_dump.py` imports `_add`, `_blobs_async`, `_Budget`, `_close_reader`, `_close_writer`, `_Counted`, `_Head`, `_manifest`, `_member`, `_open_writer`, `_parsed`, `_readable`, `_Writer` from `tenant_archive` |
| R-34 `_Budget.charge` and `_Counted.read` build the same refusal text | true, in (stage 3) | `rdf_persistence/tenancy/services/tenant_archive.py`, both raise `InvalidBody("the archive holds more than {limit} bytes once decompressed, ...")` |
| R-35 root validator opens a second session and re-reads the root | true, out | `Aggregates.write_all` calls `Tenancy.vet_root` (`tenancy/services/tenant_roots.py`), which opens its own `_tenant_session`. Fixing it changes the read count of a write path, a design change, not a floor (DEC-6) |
| R-38a `Session.completed` `stored or` as `is None` | true, in (stage 3) | as R-26 |
| R-38b pin httpx's proxy detection in a test | true, in (stage 2) | `rdf_persistence/core/adapters/_http.py` reads `getproxies` (its docstring says httpx's source); `tests/unit/core/test_http.py` pins the effects (`test_an_environment_proxy_is_kept`, `test_a_no_proxy_host_without_a_proxy_is_retried`), no test pins that httpx reads `getproxies` |
| R-38c `_moved.INSTALL_LINE` names a tag a checkout may not have | true, out | `rdf_persistence/testkit/_moved.py` `INSTALL_LINE` uses `@v{__version__}`; what it should name instead is a decision on a message, not named in the issue (DEC-6) |

Totals #1057 (27 rows): 22 true and in, 4 true and out (R-17, R-25, R-35, R-38c), 1 n/a (R-19),
0 done.

## #949 the API kit's tests and tooling

| Item | Verdict | Evidence |
|---|---|---|
| 1 fold the face helper's own copy into `tests/face_helpers.py` | true, in (stage 2) | `tests/unit/persistence/test_session_face.py` defines its own `face_of` and `differences`, imports nothing from `tests/face_helpers.py` (which has `face_of` and `differences`) |
| 2 positive control in `test_router_hardening.py` | true, in (stage 2) | `tests/unit/api/test_router_hardening.py` `test_a_body_of_too_many_objects_is_a_413_before_it_is_typed_or_expanded`: `reached == []` with two spies, no plain-body case that records `["typed", "expanded"]` |
| 3a stale pointer `TYPE_KEYS` in `components.py` | true, out | `rdf_persistence_generation/components.py` comment names `services.documents.TYPE_KEYS`; the name is now `api/services/document_scope.py` `TYPE_KEYS`. A comment in a generator input changes the manifest, so it needs `make generate`, and the file is one `generator-layers` splits (DEC-6) |
| 3b stale patch of `documents.validate_warm` in `test_write_costs.py` | done | `tests/perf/test_write_costs.py` `validate_spy` patches `shacl.validate_warm`, which exists in `schema/services/shacl.py`, with a comment saying #838 moved it |
| 4 parts test misses a cached kit attribute and a private read through an alias | true, in (stage 2) | `tests/unit/api/test_api_parts.py` `test_the_planted_cases`: planted cases cover `kit._x`-style reads and imports only; none for a cached `self._x = kit.y` or an alias |
| 5 `.importlinter` comment above `kit-parts` says two ignored edges, lists seven | true, in (stage 2) | `.importlinter` contract `kit-parts`: "the two ignored edges", `ignore_imports` has seven `kit_* -> kit` lines |
| 6a bad-query case for `GET …/comments` | true, in (stage 2) | `rdf_persistence/api/entrypoints/thread_routes.py` (the route and its doc "only limit and offset are taken"); `tests/unit/api/test_comment_routes_adversarial.py` and `test_assignee_comments.py` hold no bad-query case |
| 6b type guard so `declined_routes="comments"` names the mistake | true, in (stage 3) | `rdf_persistence/api/entrypoints/route_assembly.py` `checked_families`: `frozenset(declined_routes)` of a bare string splits it into characters; the `ValueError` then names `c`. Only the message changes (DEC-7) |
| 7 stable blank-node order in generated `shapes.ttl` | true, out | `rdf_persistence_generation/extensions/shacl.py` `generator.serialize()`, no ordering; it changes generated files (`make generate`) and a module `generator-layers` splits (DEC-6) |
| 8 `predicate(LABEL)` once per `DocumentApi` | true, out (trigger) | `rdf_persistence/api/entrypoints/reach_api.py` `ReachApi.__init__`; `DocumentApi` builds `ReachApi(self)` per request. The issue says "if a profile shows it": no profile does; `performance-assessment` is where one would |

Totals #949 (10 rows for 8 checkboxes; items 3 and 6 are split in two): 6 true and in (1, 2, 4,
5, 6a, 6b), 3 true and out (3a, 7, 8), 1 done (3b), 0 n/a.

## #692 the hidden-referrer tests and docs

| Item | Verdict | Evidence |
|---|---|---|
| W1 hidden `SpecialIssue`, ask `(Book, "description")`, expect `False` | done | `tests/unit/collaboration/test_hidden_referrers.py` row "another class" (`ISSUE` is a `SpecialIssue`; `(Book, "description", S1, {ISSUE}, set(), {}, False)`) |
| W2 a case needs `hidden_derived_iri` or it skips | done | `rdf_persistence/testkit/reader_conformance.py` the case returns early `or seeded.hidden_derived_iri is None` |
| W3 derived-class test built with `model_copy` | done | `tests/unit/testkit/test_fake_reader.py` `test_find_and_any_hidden_referrer_match_a_derived_class` builds `SpecialIssue(...)` directly; the one `model_copy` left belongs to the multivalued-slot test |
| W4 isbn-probe step asserts the 201 too | done | `tests/feature/test_write_rule_hidden_referrers.py` `_not_isbn_refusal` asserts 409 and `problems/key-conflict`, so a crashing rule cannot pass (the comment says so) |
| S6 drop the "readable derived class refers" row | done | `test_hidden_referrers.py` holds no such row; only "a hidden derived class refers" |
| S7 map the testkit scenario "the fake finds a derived class" to T6 | done | `tests/audit/scenario-map.csv` rows for `test_find_and_any_hidden_referrer_match_a_derived_class` and `test_the_reader_keeps_the_contract` under that scenario |
| S8 T2 asserts the message | done | `test_hidden_referrers.py` `test_the_call_refuses_what_find_refuses_before_any_query` rows carry `"published of Book"` and are matched with `match=message` |
| S9 qualify the lead sentence of `access-control.adoc` | done | `docs/modules/ROOT/pages/architecture/access-control.adoc` "no IRI, no class, no slot, except" |
| S11 point the two tests at `find_checks`; drop the re-export shim | true, in (stage 3) | `rdf_persistence/collaboration/services/aggregate_validators.py` imports `find_items as find_items` and others from `find_checks`; `tests/unit/collaboration/test_find_adversarial.py` imports `checked_find_values`, `find_items`, `refuse_values_not_of_the_slot` from `aggregate_validators` |

Not a checkbox: the reviewer's note that `hidden_referrers._is_hidden` repeats `_Reader._visible`
is "a reuse question"; not taken (YAGNI).

Totals #692 (9): 1 true and in, 8 done, 0 n/a. The issue can close at the merge of stage 3.

## #969 the garbage collector and the depth-5000 parse test

| Item | Verdict | Evidence |
|---|---|---|
| `gc.collect()` then `gc.disable()` around the deep parse, re-enabled in a `finally` | true, in (stage 1) | `tests/unit/migrations/test_migration_files_adversarial.py` `test_deeply_nested_braces_are_loaded_or_refused_never_a_crash` (parametrised 20, 400, 5000): no `gc` use in the file |

Totals #969 (1): 1 true and in.

## #1050 fold the outbox's relay keyword sets into a term model

| Item | Verdict | Evidence |
|---|---|---|
| a `RelayTerms` model, a factory, `fill_terms` at the sites, a layout-table row and a golden in `test_term_models.py` | true, out | `rdf_persistence/persistence/services/outbox.py` repeats `generation=term(v.HAS_GENERATION)`, `invalidation=...`, `plumbing=term_list(v.RELAY_PLUMBING)` in `activities`, `pending_activities`, `relayed_since`. The factory would sit in `schema/services/vocabulary.py`, a generator input (`make generate`); `split-the-themes` D-4 moves the factories (`registry_terms`, `key_held_terms`, ...) to a new `schema/services/template_terms.py` in its task 3.3, not yet done (`template_terms.py` does not exist) (DEC-3) |

Totals #1050 (1): 1 true and out.

## #698 item 2 (item 1 is `generator-layers`')

| Item | Verdict | Evidence |
|---|---|---|
| `"with"` and `["label"]` repeated in the OpenAPI builder | true, in (stage 3), at a new path | the repeat is `rdf_persistence/api/entrypoints/aggregate_openapi.py` (`"with"`, `enum=["label"]`; `openapi.py` no longer holds it); the constants are `WITH` and `WITH_LABEL` in `rdf_persistence/api/entrypoints/reach_queries.py`, which imports `DEEP` from `route_doc_constants.py`. Fix: define both beside `DEEP` in `route_doc_constants.py`, import them in `reach_queries.py` and `aggregate_openapi.py` |

Totals #698 item 2 (1): 1 true and in.

## Totals

| Issue | Rows | True, in | True, out | Done | N/a |
|---|---|---|---|---|---|
| #1057 | 27 | 22 | 4 | 0 | 1 |
| #949 | 10 | 6 | 3 | 1 | 0 |
| #692 | 9 | 1 | 0 | 8 | 0 |
| #969 | 1 | 1 | 0 | 0 | 0 |
| #1050 | 1 | 0 | 1 | 0 | 0 |
| #698 item 2 | 1 | 1 | 0 | 0 | 0 |
| All | 49 | 31 | 8 | 9 | 1 |

By stage: stage 1 holds 1 (#969). Stage 2 holds 22: 17 from #1057 (R-1, R-2, R-6, R-7, R-8, R-9,
R-10, R-12, R-13, R-16, R-21, R-22, R-23, R-24, R-27, R-28, R-38b) and 5 from #949 (items 1, 2, 4,
5, 6a). Stage 3 holds 8: 5 from #1057 (R-20, R-26, R-32, R-34, R-38a), #949 6b, #692 S11 and
#698 item 2. Sum 1 + 22 + 8 = 31, the "true, in" column.

## Per-issue proposal for the lead (not done by the planner)

- #969: close at the merge of stage 1.
- #692: close at the merge of stage 3 (S11 is the last open box).
- #1057: tick the boxes done; the remaining items are R-17, R-25, R-35, R-38c and R-19 (n/a).
  Leave the issue open with that list, or split it; the owner decides.
- #949: tick the boxes done; leaves 3a, 7 (hand to `generator-layers`) and 8 (trigger). Leave open.
- #698: tick item 2; item 1 stays for `generator-layers`.
- #1050: stays open, for the refactor after `split-the-themes` stage 3.
