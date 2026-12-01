# api: summary listings, items without their framed body (identifier, label, type, chosen slots)

https://github.com/meaningfy-ws/rdf-persistence/issues/647 (opened 2026-12-01T12:44:07Z)



## Problem

A consumer that shows a list, a table or a tree needs a few slots per item, yet every listed item
comes back as its whole aggregate, framed by pyld one by one, on the one API process. The framing is
the main CPU cost of a listing, and it grows with the number of items shown, not with what the page
needs.

Measured in MWB2 (rdf-persistence v0.22.0, eForms demo project: 1,226 fields, 286 nodes, 1,064
ontology fragments, local stack):

- The source elements page listed every field and node of a version to draw its tree: 13 listing
  requests and 1,512 framed bodies before anything was shown.
- The fragments page listed all 1,064 fragments (11 listing pages) to show 25 rows of their class
  path, property path and filter: 8–10 s on an idle machine, 30–40 s while other views loaded.
- Under parallel listings some answered 500 (#640, the pyld cache race in the framing threads), so
  MWB2 now reads one page at a time, which makes each framed item cost more wall time.

MWB2 is cutting its reads to one tree level or one page at a time (change `mwb2-browsing-speed`),
but each level still frames full bodies that the tree never shows.

## Where (v0.22.0)

- `rdf_persistence/persistence/services/listing.py`: `_LISTING` (the CONSTRUCT of every triple of
  each listed graph, lines 96-102), `items_of` (line 590).
- `rdf_persistence/api/entrypoints/router.py`: `listing` (lines 224-240) calls `_item` (lines
  322-326) for each item, one after another.
- `rdf_persistence/api/services/documents.py`: `render` (line 728) runs `frame` (lines 791-796,
  `jsonld.from_rdf` then `jsonld.frame`) in a worker thread per item.

## Asked

1. **A summary listing**: the same route, filters, sort and paging, with a parameter (for example
   `fields=identifier,label,has_parent_node`) or a media type that returns per item its IRI, its type,
   its label and the named slots only (scalars and IRIs, no nested parts), without framing the
   whole body. A slot not listable in the class is refused as a filter is.
2. **An "any of these IRIs" filter**: `?id=<iri>&id=<iri>…` (any of), so a consumer can read the
   items of a page it already knows in one call; today repeated filters are ANDed and the
   identifier is not filterable. MWB2's element search reads up to 25 parent nodes one by one to
   name each match's node; this would make it one call.
3. **A word on `Session.graphs_with`**: MWB2 reads every fragment of a target version in one query
   with `graphs_with(mwb:hasTargetVersion, <version>)` from a service (no route). The architecture
   page lists it among the session's generic reads for the collaboration services
   (`docs/modules/ROOT/pages/architecture/index.adoc:232`). Is it public for consumers, and stable?

## Not asked

- No change to the full-body listing, its JSON-LD form or its framing.
- No workaround in MWB2: until this ships, MWB2 lists full bodies per level.

## Done when

A consumer lists 100 items with three named slots and the API frames no full body for them; the
listing by IRIs answers the asked items in IRI order, filtered by the caller's access as any listing.


Found by MWB2 (meaningfy-ws/mapping-workbench-v2) while planning the 2026-12-01 Web App feedback EPICs.


## Comments



