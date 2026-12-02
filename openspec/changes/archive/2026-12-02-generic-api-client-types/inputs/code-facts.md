# Code facts of generic-api-client-types (secondary)

Read by the planner on `develop` at `6561fd18a` (2026-12-01), before `collections-of-route` merged.
Line numbers move when that change lands: the builder re-reads each anchor after task 0.1.

## The create and replace bodies (#613)

| Fact | Where |
|---|---|
| The create and replace of a served root declare `request=_body(self._schema, documents=True)`: the class's own component (or `anyOf` of its family's components), the same schema the read answers | `rdf_persistence/api/entrypoints/openapi.py` l.604-618 (`AggregateOpenApi.create`), l.664-680 (`replace`), l.559-563 (`self._schema`) |
| The component of a class keeps `required` from `gen-json-schema` less the hidden slots; the identifier is shown `readOnly: true` and stays required (toy `Book`: `required: [id, label]`; `Chapter`, a part: `required: [id]`) | `rdf_persistence_generation/components.py` l.135-163 (`_shown_properties`, `_trimmed`); `tests/fixtures/library/golden/openapi/openapi.json` |
| A create body that names the root's IRI is refused: "the service assigns the IRI of a new object" (422); a replace body may omit it (a blank root is renamed to the path's IRI) or must equal the path | `rdf_persistence/api/services/documents.py` l.684-698 (`_root`) |
| A create body that names a part's IRI is refused; a blank part with a type gets a minted IRI | `rdf_persistence/api/services/aggregates.py` l.224-225; `documents.py` l.610-616 |
| `install_openapi` reads the generated components file at start and keeps the classes `component_roots` names and what they refer to; a name absent from the file raises `KeyError` | `openapi.py` l.725-752, l.864-898; `rdf_persistence/api/services/components.py` (`component_schemas`) |
| The TypeScript interface of a class lists every non-internal induced slot; a field is optional unless `required` or the identifier; an owned or inlined class range is the nested interface, any other class range is `string`; a served root with concrete descendants gets `<Root>Family` | `rdf_persistence_generation/extensions/typescript.py` l.97-107, l.126-142, l.171-194 |
| Write transformers are registered at `install_service`; the registry knows the client-written served classes (`written`) and `select(name)` gives the rules that apply to a class (its own and its ancestors') | `rdf_persistence/api/entrypoints/kit.py` l.330-352; `rdf_persistence/collaboration/services/aggregate_validators.py` l.546-596 |
| `rp_dependent_on` is a class annotation whose value names a slot; the hard check matches it with `SLOT_NAME_PATTERN` | `rdf_persistence/model/rp_core.yaml` l.369; `rdf_persistence_generation/checks/hard.py` l.85-88, l.228-230 |
| The UML converter turns any class tagged value named like a toolkit annotation whose description starts "Class annotation" into that annotation, value checked by the hard check: "a new annotation needs no change here" | `rdf_persistence_generation/uml/adapters/toolkit.py` l.38-43; `rdf_persistence_generation/uml/services/tags.py` l.1-5, l.59-70 |
| Every root and owned class mixes in `Described`: `label` (`skos:prefLabel`, string) is required unless the class is `rp_unlabelled` | `rdf_persistence/model/rp_annotations.yaml` l.21-51; `openspec/specs/rp-metamodel/spec.md` l.20; `schema_structure.py` l.535-552 |

| Unchanged by this change, so not in the error matrix: a transformer that returns no value for a required derived slot gives 422 by the shapes; a create body with `id` gives 422 | `rdf_persistence/api/services/aggregates.py` l.144-152; `documents.py` l.694-695 |

## Shared with `collections-of-route` (design.md D-9)

`router.py`, `openapi.py`, `rp_collaboration_services.yaml`, `tests/unit/api/test_openapi.py`, the
goldens and everything `make generate` writes, `docs/modules/ROOT/pages/reference/http-api.adoc`,
`CHANGELOG.md`, `tests/audit/scenario-map.csv`.

## The referrers route (#633)

| Fact | Where |
|---|---|
| `DocumentApi.referrers`: `page_request` (any parameter but `limit`/`offset` is `400`), `_require_stored` in one session, then `collaboration.referrers(iri)`, the page cut from the full list, `ReferrerPage` by `model_response` (`exclude_none=True`) | `rdf_persistence/api/entrypoints/router.py` l.98-100, l.289-315; `responses.py` l.23-40 |
| `Collaboration.referrers` lists only the referrers the caller may read (`readable_referrers`: a comment by its thread, any other by `read`), counts the others in `hidden_count` | `rdf_persistence/collaboration/services/collaboration.py` l.117-160 |
| `Referrer` has `referrer`, `referrer_class`, `referrer_slot`, `referrer_rp_path`, `referrer_id`; `ReferrerPage.referrers` ranges over it; `InUseProblem.referrers` too | `rdf_persistence/model/technical/collaboration/rp_collaboration_services.yaml` l.23-41; `rp_api_entrypoints.yaml` l.88-134 |
| `Session.root_values(iri, predicates)` reads one aggregate's root in one query; `Session.heads(iris)` reads many IRIs in one query, none for no IRIs | `rdf_persistence/persistence/services/session.py` l.152, l.850-905 |
| The listings' `limit` is 1 to 200 | `rdf_persistence/model/technical/persistence/rp_persistence_services.yaml` l.196-199 |

## The members page (#497)

| Fact | Where |
|---|---|
| The members operation declares each item as `{id: string}` (required), whatever the collection class | `openapi.py` l.624-640 |
| The route renders each member as its own class (`rendered_class`), JSON or JSON-LD | `router.py` l.247-287 |

## The consumer (read only, `mapping-workbench-v2` at `691ba1c6`)

| Fact | Where |
|---|---|
| The Web App types its API bodies with the TypeScript `rp-generate` writes from its LinkML (`src/domain/generated/*.ts`), not from the OpenAPI document; no `openapi-typescript` in `package.json` | `frontend/src/domain/generated/`, `frontend/package.json` |
| The CM create sends a hand-written `CmContent` with the content slots only, because the generated `ConceptualMapping` requires `id` and `label` | `frontend/src/services/conceptual-mappings.ts` l.11-44 |
| The CM label is derived by a write transformer (MWB2 #185); MA-4 (c) asks upstream for a derived-slot marker, conditional on A-5 (the create body still requiring `label`) | `openspec/changes/mwb2-toolkit-v0-22/evidence/model-assessment.md` l.166-192 |
| The delete pre-check reads the referrers route once, then lists each referrer class that occurs only to name its holders ("the route gives no label") | `frontend/src/services/collection-holders.ts` l.64-96 |
| An `in-use` refusal names its referrers by one generic GET each (`port.label`) | `frontend/src/services/collections.ts` l.237, `scope.ts` l.67, `resources.ts` l.150; `frontend/src/adapters/api/http.ts` l.76-79 |
| The members route is read for IRIs only: `readAll<{ id: string }>` mapped to `m.id`; the port answers `Listed<string>` | `frontend/src/adapters/api/collections.ts` l.49-57; `frontend/src/services/collections.ts` l.70 |
