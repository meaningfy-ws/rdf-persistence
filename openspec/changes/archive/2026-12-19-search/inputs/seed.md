<!-- SECONDARY INPUT: preserved, never groomed. -->

# Seed of search (backlog B13)

The seed is backlog row 11, **B13 Search**, of the toolkit critical review, approved by the owner
on 2026-12-04: `openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`,
§ Backlog.

| Field | Value (as P8 states it) |
|---|---|
| Order | 11 ("B12, B13, B14 as capacity allows") |
| Appetite | MEDIUM |
| Why | story S5 needs words in text; lookup is an unindexed substring match |
| Findings | F-P5-008 (with F-P4-022), F-P1A-019 |
| Risk | low: lookups keep working |
| Depends on | B5 (search runs under the policy) |
| Open questions | Q-22: how far search goes: (a) text index port now, vector later (recommended, P5); (b) text only; (c) both now |

The finding texts:

- **F-P5-008** (`analysis/p5-target.md`, Findings; story S5 "Author: sees status change live,
  searches by text", step "Search documents by words in their text", target concept
  `SearchIndex`): "No full-text or vector search: lookup is `contains` over labels and marked
  slots". Recommendation: "Add a search index port (text first, vector later) queried through
  views under the policy".
- **F-P4-022** (`analysis/p4-landscape.md`): "Supabase pairs vector storage with similarity search
  (HNSW, metadata filters) for AI and RAG use". Recommendation: consider whether semantic search
  is a target concept for LLM exposure.
- **F-P1A-019** (`analysis/p1-code-library.md`): "Lookup and contains filters are unindexed SPARQL
  substring matches over the tenant registry; cost grows with the tenant". Recommendation:
  "measure lookup on a large tenant; an index adapter behind `Catalogue` when needed".

The archived `catalogue-port` change (2026-12-03) is the parent of the read side: its DEC-2 ("the
index finds, the store answers"; the Catalogue is where a search index can come later), DEC-5
(lookup semantics; "typo tolerance and relevance scores: an engine's job, EPIC B"), DEC-8 (no
hidden count), DEC-10 (EPIC B `search-index`, a store-native text index first, if DEC-9 is
missed), its spike (`evidence/spike-timing.md`: lookup 52 to 161 ms median on 1,226 aggregates;
jena-text skipped because Fuseki 5.6.0 refused an uploaded assembler) and `inputs/research.md`
(jena-text is transactional, no per-user filter; Oxigraph has no full-text search).

The lead's personal brief added, for this change (2026-12-05):

- Read today's lookup (`rdf_persistence/api/services/lookup.py`, the catalogue and listing code),
  the archived `catalogue-port` change and P4/P5 on search.
- Plan a search port with an adapter per store the toolkit supports (Fuseki jena-text or the
  store's own full-text; an in-memory fake for tests), reusing the store's index before building
  one (P-0008); what is indexed is derived from the model (option B: data, not code). Results
  pass B5's policy before paging (no count leaks), and the port is the contract B8 (MCP) and B9
  can call.
- Index freshness on writes, tenant isolation and multilingual text are decisions to make.
- Generic only.
