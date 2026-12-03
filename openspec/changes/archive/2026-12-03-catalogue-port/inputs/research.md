# Research: the facts the exploration took from memory

Checked by a researcher on 2026-12-01 (web, read-only). Secondary input; where this file and
`seeds/exploration.md` disagree, this file wins. Verdicts: CONFIRMED, PARTLY, REFUTED, UNKNOWN.

| Claim | Verdict | Source |
|---|---|---|
| jena-text (Lucene) is updated inside the dataset transaction: no lag after commit | PARTLY: JENA-1542 (3.8.0) lets a text index join the transaction; a dev-list message says Lucene prepare/commit runs during the database commit; the main docs are silent | issues.apache.org/jira/browse/JENA-1542 |
| jena-text indexes SPARQL Updates automatically | CONFIRMED: "the configured index will automatically be updated on every modification" | jena.apache.org/documentation/query/text-query.html |
| Existing data needs `textindexer` to build the index | CONFIRMED | same page |
| jena-text with Elasticsearch exists in Jena 5.x | REFUTED: `jena-text-es` retired in 4.0.0, last release 3.17.0 (2020) | Jena `archived-modules.md` |
| jena-text filters by user | No: per-graph indexing only, no per-user access control | text-query page |
| GraphDB connectors (Lucene, Solr, Elasticsearch) update inside the GraphDB transaction | UNKNOWN: docs say "always in sync" and "transparently", nothing on commit timing or failure | graphdb.ontotext.com/documentation/11.0/connectors.html |
| Oxigraph has no full-text search | CONFIRMED: issue #48 open since 2020, milestone 1.0 | github.com/oxigraph/oxigraph/issues/48 |
| EntryStore uses Solr, with read-principal fields, updated on write | UNKNOWN beyond Solr being used (ticket ENTRYSTORE-863); `github.com/entrystore/entrystore` answers 404 | metasolutions.atlassian.net ENTRYSTORE |
| mu-search returns documents or ids | UNKNOWN: the README says only that requests follow mu-cl-resources' JSON:API | mu-search README |
| mu-search updates copied values along property paths | PARTLY: the document "corresponding to the delta" is updated in every index; updates are queued and processed every minute by default; how a related resource finds the document is not shown | mu-search README |
| mu-search combined (eager) indexes must not overlap | CONFIRMED: "strongly adviced the indexes contain non-overlapping data", otherwise duplicates | mu-search README |
| mu-search latest release | v0.12.0 | github.com/mu-semtech/mu-search/releases |
| Elasticsearch `index.max_result_window` defaults to 10,000 | CONFIRMED | elastic.co index-modules |
| `refresh=wait_for` makes a write wait until searchable | CONFIRMED | elastic.co refresh-parameter |

## What it changes

- **mu-search has lag by design** (a queue processed every minute; by default an index is
  invalidated and rebuilt before the next search). It supports the EPIC's choice not to copy its
  update path (no lag allowed).
- **The EntryStore description stays unverified.** DEC-2's "as in EntryScape" rests on memory
  only; the principle (the index finds, the store answers) stands on its own reasons.
- **For EPIC B, if it opens:** jena-text is the most credible "no lag" candidate on Fuseki
  (Lucene only, transactional per JENA-1542, no per-user filter, so access stays in the port).
  The GraphDB connectors' commit behaviour needs a test before they are relied on: commit with
  the external engine stopped and see whether the commit fails or catches up later.
- **The Elasticsearch 10,000 window** confirms that deep `offset` does not carry over to an
  engine; the keyset cursor (DEC-6) does.
