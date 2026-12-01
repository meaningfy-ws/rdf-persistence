# Investigate a search index over all entities of the knowledge graph

https://github.com/meaningfy-ws/mapping-workbench-v2/issues/224 (opened 2026-12-01T12:25:13Z)

## Question

Should MWB2 have one search over every entity in the knowledge graph (fields, nodes, business groups and terms, document classes, fragments, ontology terms, files, collections, CMs, packages), backed by a dedicated search index? If so, does it need an additional system, or not yet? This issue is an investigation; it ends in a recommendation and a decision, not in code.

## Why now

The browsing feedback of 2026-12-01 (#220, #221) keeps hitting search:
- The elements page loses its in-tree filter once the tree loads one level at a time; `mwb2-browsing-speed` plans a server search on identifier or label, shown as a flat list (developer's choice of 2026-12-01).
- `v2-04-business-terms` and `v2-04-document-classes` add pages that each need their own search.
- A mapper often knows only a code or a word (`BT-21-Lot`, "Buyer", an ePO class) and not which page holds it.

## What exists today

- **The toolkit's contains filter**: a listing accepts `slot~=text`, a case-insensitive contains on ONE slot of ONE class's listing (rdf-persistence#203; `rdf_persistence/persistence/services/listing.py:306` at v0.22.0). No OR across slots, no search across classes, no ranking, no text index behind it (cost not measured).
- **The store** is Fuseki (`infra/compose.yaml`), with no text index configured.
- **Access control**: the toolkit decides what a caller may read; the collaboration services count what a caller may not read and never name it. Any search must keep this.

## Options to weigh

1. **Not yet**: per-page server search with the toolkit's contains filter, as the current EPICs plan. No new system; no cross-entity search.
2. **Fuseki's own text index** (jena-text, Lucene inside Fuseki): no new service, but the dataset configuration changes and queries use `text:query`, so the toolkit would need to support it.
3. **A separate search engine** (e.g. OpenSearch, Meilisearch, Typesense, or PostgreSQL full-text, since PostgreSQL already runs for Zitadel and Hatchet), fed from the toolkit's events (the events relay). A new system to run, keep in sync and secure.

## Questions the investigation answers

- **Owner**: is search a need of any rdf-persistence consumer (then it belongs in the toolkit, as an issue or an EPIC there, per our rule to sort needs by owner) or of MWB2 only?
- **Scale and cost**: how many searchable entities a real project holds (the eForms demo: 1,226 fields, 286 nodes, 1,064 fragments, plus terms, files, CMs), and what the contains filter costs at that size on Fuseki (measure it).
- **Access control and tenancy**: how each option returns only what the caller may read, per tenant, without leaking counts or names.
- **Freshness**: how stale results may be after a write or an import.
- **What to search**: identifiers (`BT-…`, `ND-…`, CURIEs), labels, descriptions, languages; ranking; typo tolerance.
- **Operations**: what each option adds to `infra/compose.yaml`, backups, re-indexing on a model change, and the single-process rule of the toolkit.

## Done when

A short write-up in `docs/` or an OpenSpec explore note: the options compared on the questions above, with measurements for option 1 on the demo project, a recommendation, and the developer's decision. A follow-up issue or EPIC (here or in rdf-persistence) only if the decision is to build.

## Related

#220, #221; the planned changes `mwb2-browsing-speed`, `v2-04-business-terms`, `v2-04-document-classes`, `v2-03-resources-one-view`; rdf-persistence#203 (the contains filter), #640 (parallel listings race).


## Comments



