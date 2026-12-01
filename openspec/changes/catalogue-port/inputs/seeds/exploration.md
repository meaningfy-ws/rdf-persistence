# Seed: the search exploration of 2026-12-01

Secondary input, kept as evidence of how the EPIC was shaped. The developer and the planner
explored, in one session, whether the toolkit needs a search system (Lucene, Solr, Elasticsearch
or comparable) as the way into entities. Marks: **read** = read in the code, the specs or a fetched
page this session; **memory** = the planner's recollection, not checked.

## The developer's seeds, in their words

- "I do not plan having large amounts of data ATM in those apps but still search seems like an
  access point into quick access into the entities, to speed up the apps and user interactions."
- "I think some of the frameworks rely on search engine as an access point into URIs and entities?"
- Bulk means "all of type X, eventually filtered by some of their important/indexed properties".
- "Lag not really acceptable, we want super responsive."
- Consumer: "kind of, not a specific one yet"; then MWB2 #224 and #220 and rdf-persistence #647 were
  found (seeds beside this file).
- "Adopt the good ideas from semantic works and EntryScape."

## What the toolkit already has (read)

- `ListPlan`, generated (`persistence/services/generated/rp_persistence_services.py:91`): class
  and family, typed conditions, sort, page (`limit` 1–200, `offset`), and `hidden_graphs`. Built in
  `persistence/services/listing.py:534`, run by `Session.page` (`persistence/services/session.py:822`).
  Access is already part of the plan.
- `on_commit`, awaited after every commit, its failure never undoing the commit (PD-10,
  `session.py:1915`).
- `rp-events`: outbox in the commit, relay, at least once, in order per aggregate, the generated JSON
  of the activity with tenant and class.
- `rp-tenancy`: one database per tenant.
- `access-control.adoc:140`: a listing needs `read` on the tenant and leaves out what a `read`
  Prohibition hides before counting; `:208`: hidden things are counted, never named; rule-based
  members are neither listed nor counted (a count would leak values).

## Other systems

- **EntryScape / EntryStore** (memory): entries with their own metadata graph, contexts like
  tenants, per-entry ACLs; Solr is the access path for nearly every list and picker; ACL fields
  in the index filter each query; the index is updated on write. GET by IRI goes to the store.
  Not covered by the background study (only RDForms is).
- **semantic.works mu-search** (read, README cut at 40K of 71K characters): Elasticsearch;
  hand-written `config.json` with types, `rdf_type` and property paths (`^` for inverse), nested
  objects; one index per type *per authorization group*, chosen at query time from the caller's
  allowed groups; eager indexing groups may be combined; updates from delta-notifier, real updates
  only with `automatic_index_updates`; indexes deleted on restart unless `persist_indexes`; PDF
  and Word content through Tika. Not covered by the background study's semantic.works page.
- Wikibase (Elasticsearch, CirrusSearch), metaphactory (GraphDB connectors), Skosmos (jena-text),
  DBpedia Lookup, the W3C Reconciliation API: search as the label → IRI entry point (memory).
- Store-native text search: GraphDB (Lucene and connectors), Fuseki jena-text, Stardog, Virtuoso
  `bif:contains`, QLever; Oxigraph has none (memory). GraphDB connectors and jena-text are
  believed to update inside the store's transaction (memory, to verify before EPIC B).

## Where the exploration landed

- The index finds, the store answers: GET by IRI always from the store.
- One read-side port (the Catalogue) runs a `ListPlan`; SPARQL is its first adapter. An index
  adapter may come later (EPIC B, `search-index`), updated in the write path (`on_commit`),
  repaired by the relay, and bypassed for SPARQL while it is behind, so that no lag is served.
- Ideas taken: index per tenant (mu-search's split by group, at the tenant level); rights fixed by
  the backend, never by the caller; property paths copied into the document; a generated index
  mapping from LinkML annotations; the index can be thrown away and rebuilt.
- Not taken: asynchronous-only updates; deltas of quads; semantic.works compatibility (DEC-18 of
  the background study).
- Measurements (#220): framing full bodies is the main cost, about 4–6.6 ms per item; query and
  framing were never timed apart.
