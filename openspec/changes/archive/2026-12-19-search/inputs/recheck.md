<!-- SECONDARY INPUT: preserved, never groomed. -->

# Re-check of B13's findings on develop at `9e2de5aa6` (2026-12-05)

The review was pinned at `1431881bb`. Paths are under `rdf_persistence/` unless they start with
`tests/`, `docs/` or `openspec/`. Every row read by the planner.

| Finding | Result | Evidence today |
|---|---|---|
| F-P5-008 | still open | No search operation: `Catalogue` (`persistence/services/catalogue.py:58-90`) has `page`, `lookup`, `walk` only; no `search`, `text:query` or full-text call anywhere in `rdf_persistence/` (grep for `full.text`, `text:query`, `jena-text`, `def search`: no match outside generated text). The only text read is the lookup: `lookup_query.py:49-53`, `CONTAINS(LCASE(STR(?value)), LCASE($text))` over label and `rp_lookup` slots, the whole text as one substring. |
| F-P4-022 | still open | No vector or embedding code or dependency (grep `vector`, `embedding` in `rdf_persistence/`: no match; `pyproject.toml:32-49` has none). |
| F-P1A-019 | still open, changed in place | The lookup is still an unindexed SPARQL substring scan over the tenant registry (`lookup_query.py:33-55`); the path moved from `persistence/services/lookup_query.py:1-6` (same file, same lines). The contains filter of listings is unchanged. Measured once since the review: 52 to 161 ms median on 1,226 aggregates (`openspec/changes/archive/2026-12-03-catalogue-port/evidence/spike-timing.md`, rows e1 to e12); never measured on a larger tenant. The perf guard `tests/perf/store/test_catalogue_budgets.py:145` holds lookup at 1.5 times its first median. |

## What B13 builds on (state on `develop`)

- **The Catalogue port** (`persistence/services/catalogue.py:58`), one adapter `SparqlCatalogue`
  (`persistence/services/sparql_catalogue.py:94-124`), built per session at `session.py:667-669`
  (B4 moves it to `SessionScope.of(..., catalogue)` and makes it injectable, `split-the-session`
  design D-2, DEC-8).
- **Lookups** (`api/services/lookup.py:45-218`): scope by served path, rows from
  `schema_structure.lookup_slots` (`schema/services/schema_structure.py:929`) narrowed by
  `AccessRules.readable_slots`, the plan's `hidden_graphs` from `AccessRules.hidden_graphs`, then a
  second summary read for labels (`_labelled`, `:160`). Called by `ServiceKit.lookup`
  (`api/entrypoints/kit.py:756-780`), served by `add_lookup_route`
  (`api/entrypoints/catalogue_routes.py:227-262`). B5 moves the two access calls onto
  `AccessPolicy` and the kit call onto `kit.caller_session` (`enforcement-in-the-core` design,
  `:75-78`, `:219`); B6 moves `ServiceKit.lookup` to `kit_lookup.py` (`KitLookup`,
  `split-the-api-kit` design `:86`).
- **The marks** `rp_summary`, `rp_lookup` (`model/rp_core.yaml:422-435`), checked by
  `_mark_problems` (`rdf_persistence_generation/checks/hard.py:450-461`).

## A fact found during the re-check that changes the brief

The brief asks for a Fuseki jena-text adapter (P-0008). It cannot be built as the toolkit runs
Fuseki today:

- The toolkit creates one database per tenant at run time through the admin API, `POST /$/datasets`
  with `dbType=tdb2` (`persistence/adapters/fuseki.py:21`, `:71-77`).
- A jena-text dataset is declared by an assembler (`text:TextDataset`). Fuseki 5.5.0 removed
  uploading a configuration through the admin API (Apache Jena security advisory CVE-2025-50151:
  "This configuration file upload feature has been removed in Jena Fuseki 5.5.0",
  https://jena.apache.org/security/advisories.html, read 2026-12-05); the catalogue-port spike hit
  the refusal on 5.6.0 (`400 Service configuration from an upload file not supported`). The only
  other place for an assembler is `$FUSEKI_BASE/configuration/`, read at server start; the
  protocol page lists no reload operation (https://jena.apache.org/documentation/fuseki2/fuseki-server-protocol.html).
- So a text-indexed tenant database needs a Fuseki restart per new tenant, or a store other than
  Fuseki. Oxigraph has no full-text search (catalogue-port `inputs/research.md`); the GraphDB
  adapter (`second-store`) is low priority and not planned.

This turns the brief's "an adapter per store, the store's index first" into Q-B13-1.
