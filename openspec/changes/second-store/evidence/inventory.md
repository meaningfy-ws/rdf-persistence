# Inventory (task 1.1)

Read from the files at `1abeab66b`; no test run, no container started. Paths without a folder are
under `tests/integration/`; `pkg/` is `rdf_persistence/`.

## Findings for the lead

1. **One Fuseki-only case is missing from D-7 item 3.**
   `store/test_query_within_fuseki.py:90` (`test_the_union_graph_names_read_no_more_than_the_dataset`,
   both parameters) records Jena's `urn:x-arq:` names and expects `{"v1"}` (`:95`). Probe on
   `pyoxigraph` 0.5.13, in memory, same dataset arguments: both names answer nothing. Left on
   `store`, it fails under `oxigraph`. Proposed: `fuseki_store`.
2. **The relay's two queries have no asserting test** (not a DEC-15 form by name):
   `READ_PENDING` and `MARK_ACTIVITY` (`pkg/persistence/services/outbox.py:51`, `:77`). The
   service's relay task (`pkg/api/entrypoints/service_startup.py:49`) may run them inside the api
   tests, where a failure is only logged (`pkg/events/services/relay.py:174`).
3. `store/test_fuseki_smoke.py` uses no `store` (`:13`, `:18`, `:22` take `fuseki`): task 2.1 has
   nothing to change in it.
4. The `dataset` fixtures (`store/test_fuseki_store.py:33`, `store/test_query_within_fuseki.py:40`)
   request `store`. A case moved to `fuseki_store` needs its `dataset` on the same store.

## `QueryRefused` wordings (`pkg/persistence/adapters/sparql_protocol.py`)

- `:179` `f"the query ran past {timeout_seconds} s"`
- `:207` `f"the answer passed {max_bytes} bytes"`

## Fuseki test container: default graph

Not the union, by the files, so no container was started. `pkg/testkit/containers/compose.yaml:19-29`
passes no configuration or argument (only `shiro.ini`), `fuseki/Dockerfile:123-124` has an empty
`CMD`, and datasets are made as plain `tdb2` (`pkg/persistence/adapters/fuseki.py:21`, `:75`);
nothing sets `unionDefaultGraph`. This rests on TDB2's default being off.

## Database names against `[A-Za-z0-9][A-Za-z0-9._-]*`

**None outside the pattern.**

| Name | Made at | What bounds it |
|---|---|---|
| `{prefix}-system` | `pkg/iris/domain/layout.py:117`; created `pkg/tenancy/services/tenant_resources.py:75` | prefix `[a-z][a-z0-9]{0,19}` |
| `{prefix}-app` | `layout.py:122`; `tenant_resources.py:85` | same |
| `{prefix}-t-{id without hyphens}` | `pkg/iris/services/iri_policy.py:54`; created `pkg/tenancy/services/tenant_lifecycle.py:100`, `tenant_restore.py:115` | the access record, built before the create, accepts only `^[a-z][a-z0-9]{0,19}-t-[a-z0-9]{4,32}$` (`pkg/access/domain/generated/rp_tenancy.py:89`), whatever id policy the consumer sets |
| testkit: `conf-{hex}`, `-second`, `-dropped`, `-other`, `-copy` | `pkg/testkit/store_conformance.py:286`, `:53`, `:179`, `:137`, `:227` | fixed |
| testkit: `search-{hex}`, `fake` | `pkg/testkit/search_conformance.py:225`, `fakes.py:18` | fixed |

The one consumer-supplied part is the prefix: checked at `layout.py:47-50` and by the settings
schema (`pkg/model/technical/iris/rp_iris_services.yaml:137`). A consumer calling
`Store.create_dataset` or `testkit` `fakes.py:55` with its own name is outside the toolkit's names;
D-1's `ValueError` covers it.

## Tests that use `store`

### On `fuseki_store`

| Test | Why |
|---|---|
| `store/test_fuseki_store.py`: `test_create_list_and_drop_a_dataset` `:40`, `test_creating_an_existing_dataset_is_a_conflict` `:48`, `test_dropping_a_missing_dataset_is_not_found` `:53`, `test_update_then_ask` `:58`, `test_select_returns_rdflib_terms` `:69`, `test_construct_returns_a_graph` `:77`, `test_put_graph_replaces_the_named_graph_and_only_it` `:85`, `test_a_graph_iri_with_reserved_characters_is_one_graph` `:103`, `test_a_malformed_query_is_bad_query` `:113`, `test_a_dropped_dataset_is_gone` `:119` | the `FusekiStore` adapter's own file (D-7 item 3). `test_an_unreachable_store_is_unavailable` `:132` builds its own and takes no `store` |
| `tenancy/test_tenant_stores.py`: `test_tc36_each_book_is_on_its_own_server_only` `:81`, `test_tc37_a_sweep_drops_the_orphan_on_the_second_server_and_keeps_its_tenant` `:102` | need a second server (`fuseki_b`) |
| `store/test_query_within_fuseki.py`: `test_a_query_past_its_timeout_is_refused_and_stops` `:128` | `store.request` (`:149`), Fuseki's 503 body, the query stops |
| same: `test_service_to_an_unreachable_host_is_attempted_by_the_store` `:194` | `store.request` (`:199`), Fuseki attempts `SERVICE` |
| same: `test_the_union_graph_names_read_no_more_than_the_dataset` `:90` | finding 1 (proposed, not in D-7) |

Also Fuseki only, without `store`: `test_an_answer_that_breaks_off_is_never_passed_on`
(`test_query_within_fuseki.py:166`, `FusekiStore` on a mock transport).

### On both (every other test reaching `store`)

- Stay on `store` in `test_query_within_fuseki.py`: `:84`, `:98`, `:103`, `:115`, `:120`, and
  `test_a_list_of_graphs_is_answered_within_the_timeout` `:181` (its docstring records Fuseki
  timings, its assertions hold for any store).
- Through `tests/integration/conftest.py:28`, all tests of: `api/test_aggregates_with.py`,
  `test_kit_lookup.py`, `test_listing.py`, `test_negotiation.py`, `test_prefix_routes_fuseki.py`,
  `test_router.py`; `store/test_activity_cost.py`, `test_activity_iri_policy.py`,
  `test_client_query_attacks.py`, `test_client_query_differential.py`, `test_collaboration.py`,
  `test_dependent_aggregates.py`, `test_history.py`, `test_loading.py`, `test_mapper.py`,
  `test_migration_requests.py`, `test_referenced_removal.py`, `test_store_conformance.py`;
  `tenancy/test_access_loading.py`, `test_application_data.py`, `test_iri_policy_guard.py`,
  `test_sweep.py`, `test_tenancy.py`, `test_tenant_dump.py`, `test_tenant_sweep.py`.
- Through a local `store` fixture today, onto the shared one (D-7 item 2), all tests of:
  `store/test_catalogue.py`, `test_catalogue_lookup.py`, `test_catalogue_search.py`,
  `test_listing_queries_fuseki.py`, `test_session.py`, `test_transaction.py`,
  `test_unique_keys.py`.

## DEC-15 forms and the test that runs each

**No form is without a test.** One test is named per form.

| Form | Query | Test |
|---|---|---|
| outbox property path `(a\|b)` | `outbox.py:41` | `store/test_history.py:50` `test_history_holds_the_three_activities_and_counts_them` |
| outbox sub-select | `outbox.py:40` | `store/test_history.py:57` `test_history_pages_in_start_order` |
| outbox date comparison `?at >= $since` | `outbox.py:65` | `store/test_activity_iri_policy.py:128` `test_relayed_since_the_placed_iri_returns_the_later_activity` |
| sweep `NOT EXISTS` | `pkg/tenancy/services/tenant_sweep.py:47`, `:57` | `tenancy/test_tenant_sweep.py:88` `test_the_sweep_gives_the_worked_examples_outcome_on_real_stores` |
| migration `STRUUID` | `pkg/migrations/services/step_operations.py:45` | `store/test_migration_requests.py:227` `test_the_token_of_each_graph_is_renewed_and_differs_from_the_other` |
| listing `COALESCE` | `pkg/persistence/services/listing_query.py:98` | `store/test_listing_queries_fuseki.py:181` `test_sorting_by_modified_puts_a_changed_book_first_and_the_others_by_creation` |
| search language filter | `pkg/persistence/services/search_query.py:55` | `store/test_catalogue_search.py:44` `test_fuseki_conforms_on_language` |
| `NOW()` | `pkg/persistence/services/write_request.py:46` (also `outbox.py:80`, finding 2) | `store/test_history.py:64` `test_history_leaves_out_the_relay_marks` (asserts the mark the commit wrote) |

## `pkg/__init__.py` (task 3.1)

Under no `inputs` of any `rp-manifest.json` (all manifests under `pkg/`,
`rdf_persistence_generation/` and `tests/` checked) and not in `READING`
(`rdf_persistence_generation/library_interface.py:23-35`). Editing it makes no generated file stale.
