# Seeds: listing-curie-filter

Secondary input, never groomed. The EPIC (`../proposal.md`) is the shaped truth.

## The issue: rdf-persistence#473 (open, 2026-11-28)

> **Generic API: a listing filter on a workflow status does not accept the compact IRI the API answers**
>
> At v0.17.0 the generic API answers a workflow-governed aggregate's `workflow_status` in
> **compact** form when the workflow IRI sits in a prefix the schema declares (e.g.
> `mwb:conceptual-mapping/in_development`) and accepts that compact form on write. The listing
> filter `?workflow_status=<value>` matches only the **full** IRI: the compact form the API itself
> answered returns an empty list.
>
> A client that reads a status from one response and filters by it in the next gets nothing back.
>
> MWB2 (`mwb2-toolkit-v0-17`, stage 2): its `conceptual-mapping` workflow moved into its own `mwb:`
> namespace, so the two forms now differ. MWB2's tests filter with the full IRI for now; no
> workaround in code.
>
> Ask: a listing filter on an IRI-valued slot (at least `workflow_status`, ideally every IRI slot)
> accepts the same CURIE forms the API answers and accepts on write, expanding them with the
> schema's prefixes before matching, or the API answers full IRIs everywhere. Either way, one form
> round-trips.

## The lead's brief

Expected appetite TINY/SMALL. The lead leans to expanding on filter, which keeps responses stable.
Find where compaction on read and expansion on write happen and reuse that one function. Watch
for: an unknown prefix, a value that looks like a CURIE but is a full IRI with a scheme (`urn:`,
`http:`), the `contains` filter. Overlap: `collection-members-route` (another planner) also
touches the generic API routes; keep to filters only.

## What was read

- `AGENTS.md`, `openspec/config.yaml`, the `meaningfy` templates.
- `rdf_persistence/api/services/documents.py`: compaction on read is `Documents.frame`
  (`jsonld.frame` with the generated context); expansion on write is `Documents._triples` over a
  document carrying the same context (`triples_of`, pyld). Both use the generated
  `context.jsonld`. There is no CURIE function of our own: the JSON-LD context is the one rule.
- `rdf_persistence_generation/extensions/jsonld_context.py`: the context generator. A `uri` slot
  and a reference are `"@type": "@id"` terms; an enum is `"@type": "@vocab"` with its values as
  terms; a slot annotated `field_name: slot` may shadow a prefix (D-55). The context carries a
  top-level `@vocab` and no `@base`.
- `rdf_persistence/persistence/services/listing.py`: `list_request` keeps the value as sent;
  `Listings._filtered` types it with `typed_value`, which for an IRI slot only checks the
  `_SCHEME` shape, so `mwb:x` passes as the IRI `<mwb:x>` and matches nothing. Contains filters
  take string slots only (`holds_text` is false for IRI slots). Absent filters carry no value.
- `rdf_persistence/api/entrypoints/router.py` (`listing`), `kit.py` (`Listings(view)` shared with
  sessions), `tenancy.py` (an application `Listings`), `session.py` (`find` builds `Filter`s and
  calls `Listings.plan`), `collaboration/services/reference_collections.py` (membership rules call
  `Listings.plan`).
- `rdf_persistence/api/entrypoints/openapi.py`: `_filter` gives an equality filter the slot's
  property schema and a one-line description; `PATH_FILTER_DESCRIPTION`.
- `schema/services/schema_structure.py`: `holds_iri`, `holds_text`, `rdf_term`.
- `rp_workflow.yaml`: `workflow_status`, `slot_uri: ADMS:status`, `range: uri`.
- Living specs: `rp-service-api` (Listings are filtered and paged; contains; absent; through
  references; filter parameters inline), `rp-aggregate-store` (find through references).
- Archived: `2026-11-20-listing-contains-filter`, `2026-11-25-reference-filters`.
- `docs/modules/ROOT/pages/reference/http-api.adoc`, listing parameters table.
- The toy: `tests/fixtures/library/books.yaml` (prefixes `lib`, `schema`, `dcterms`, `bibo`, `rp`;
  `Book` is under the `review` workflow, `https://example.org/ns/library/workflows/review`, which
  sits in no declared prefix, so the toy answers full status IRIs today and cannot show the bug);
  `tests/unit/api/test_listing_routes*.py`; nine test lines in five files assert the full
  status IRI.
- MWB2 (read-only): `mwb2/services/review.py`, `tests/feature/test_conceptual_mapping.py`,
  `tests/feature/test_cm_editor.py` write and read full status IRIs; no listing filter by a CURIE
  in code yet.

## Open questions (sent as one round, answered provisionally)

See `qa.md`.
