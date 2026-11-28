<!-- Parents: issue #473 (inputs/seed.md); openspec/specs/rp-service-api (Listings are filtered
     and paged; A listing filters through references); the representations' framing with the
     generated context (PD-12). Serves: MWB2 mwb2-toolkit-v0-17 stage 2, task 2.6 (D-12): its
     conceptual-mapping status lives in the `mwb:` namespace and is answered compact. Seeds:
     inputs/seed.md. Q&A: inputs/qa.md. -->

# EPIC: A listing filter reads a compact IRI as the API answers it

## Appetite

**SMALL.** One rule added to the equality filter of the HTTP listing, reusing the generated
JSON-LD context as it is; no new concept, no model change.

## Why

The generic API answers an IRI in compact form (`mwb:conceptual-mapping/in_development`) when it
sits in a prefix the schema declares, and accepts that form on write. Its listing filter matches
only the full IRI, so a client that filters by a status it has just read gets an empty list
(issue #473). MWB2 hits it now that its workflow has its own namespace.

## Solution outline

A listing's equality filter on a slot that holds IRIs reads its value the way a JSON body reads a
value of that slot: with the generated context. `GET /books?workflow_status=review:draft` then
lists the books in that state, as `…/workflows/review/draft` does. Responses do not change. A
value that is not a compact IRI under a declared prefix is matched as written, as today.

## Key decisions

- **DEC-1:** Expand on filter; responses keep their compact form. Reason: no client that reads
  responses changes, and one form (the one answered) round-trips. Rejected: answering full IRIs
  everywhere, which changes every read response and every stored client value.
- **DEC-2:** The expansion is the generated JSON-LD context applied by pyld, the same context and
  processor that compact on read and expand on write, exposed as one function of `Documents`.
  Reason: the filter and the representations agree by construction, including a prefix a slot
  term shadows (D-55) and JSON-LD 1.1's prefix rule. Rejected: the schema's prefixes through
  `SchemaView.expand_curie`, a second rule that can drift from the context.
- **DEC-3:** It applies to every equality filter whose slot holds IRIs (`holds_iri`, not an
  enum): `uri` slots such as `workflow_status`, references to aggregates, the last slot of a path
  filter, and each value of a repeated filter. Not to contains filters (string slots only), absent
  filters (no value), sort keys or enum slots.
- **DEC-4 (Q-2):** Only the HTTP listing expands. `Session.find`, membership rules
  and the application listings plan as today. Reason: the compact form is the HTTP API's wire
  form; in-process callers hold full IRIs from the generated models. Rejected: expanding in every
  caller of `Listings.plan`.
- **DEC-5 (Q-3):** A value that is not a compact IRI under a declared prefix is
  matched as written: a full `http:` or `https:` IRI, a `urn:`, an undeclared prefix (`foo:bar`).
  An undeclared prefix answers 200 with what matches, usually nothing. Reason: such a value is a
  valid absolute IRI and a write stores it as written. Rejected: 400 for an unknown prefix, which
  cannot be told from an IRI scheme.
- **DEC-6 (Q-1):** The toy schema declares a prefix over its review workflow's
  states, so the toy answers a compact status as MWB2's service does, and the bug is shown red
  through the real route.
- **DEC-7 (Q-4):** The OpenAPI description of an equality filter on an IRI slot says
  it takes a compact IRI with the schema's prefixes. The parameter schemas do not change.

## Rabbit-holes

- Writing our own CURIE parser. The context already holds the rule; DEC-2 forbids a second one.
- Expanding inside `typed_value` for every caller: it would change `Session.find` and membership
  rules, which DEC-4 keeps out.
- Making the mapper expand CURIEs on in-process writes. A separate flaw if it is one; not this
  change.

## No-gos

- No change to any response, representation or the generated context.
- No change to `Session.find`, membership rules, the application listings or the tenant listing.
- No CURIE support in contains filters, sort keys or `absent`.
- No error for an unknown prefix.
- No route other than the aggregate listing; nothing in `collection-members-route`'s scope.

---

## What Changes

- The HTTP listing expands the value of an equality filter on an IRI slot with the generated
  context before matching.
- The OpenAPI document says so in the description of those filters.
- The toy schema declares a prefix over its review workflow's states (a test fixture change).
- `reference/http-api.adoc` documents it.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-service-api`: a listing's equality filter on an IRI slot accepts the compact IRI the API
  answers.

## Impact

`api/services/documents.py` (one function), `persistence/services/listing.py` (`Listings.plan`
takes an optional expander), `api/entrypoints/router.py` (the listing passes it),
`api/entrypoints/openapi.py` (descriptions), the toy schema and its generated files, the OpenAPI
golden, `reference/http-api.adoc`. MWB2 may then filter by the status it reads; its full-IRI
filters keep working.

## As delivered

One stage, 2026-11-28. What Changes and Capabilities hold as shaped; the spec delta is true of the
code. Differences from the shape, each recorded in `design.md` (Delivery decisions):

- **Impact, beyond the list above:** `tests/unit/activity_helpers.py` reads a framed state back
  with `Documents.expand_iri` (D-5: the toy's prefix also compacts `from_state_iri` and
  `to_state_iri`); `howto/workflow.adoc` shows the toy status as `review:draft`;
  `tests/audit/scenario-map.csv` maps the eight scenarios. `user-manual/serve.adoc` shows no toy
  status and did not change.
- **PD-1 corrected (D-4):** `expand_iri` passes `base: None`; pyld 3.3 otherwise resolves a bare
  word against its example base, and `draft` would not answer 400.
- **TC-3 (D-7):** the shelf's preset books are drafts too, so the status filter is checked to
  list the new draft among them.
- **Gates (D-8):** the generator lane and the container tests were skipped on the developer's
  word.
- **Follow-up (D-9):** the review's W1, W2 and S1 were fixed after the merge, so the listing and
  the OpenAPI note share one IRI-slot rule, the how-to names the compact form, and every scenario
  is proven at the level the spec states it.
- Nothing the shape promised was left out.
