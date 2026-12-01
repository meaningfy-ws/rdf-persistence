# Code facts of framing-and-context-fixes (secondary; read on develop at `6561fd18a`, v0.23.0)

Anchors the PLAN relies on; task 0.1 re-reads them on the stage branch.

## pyld call sites in the library (`grep -rln pyld rdf_persistence`)

| Where | pyld call | Thread |
|---|---|---|
| `rdf_persistence/api/services/documents.py` `Documents.frame` (l.791-796) | `jsonld.from_rdf`, `jsonld.frame` | worker: `render` (l.750), `framed_body` (l.337) |
| `rdf_persistence/api/services/documents.py` `Documents._unknown` (l.557) | `jsonld.expand` | event loop (parse of a plain JSON body, error path) |
| `rdf_persistence/api/services/documents.py` `Documents.expand_iri` (l.806-811) | `jsonld.expand` | event loop: once per listing filter value (`persistence/services/listing.py` l.424), and once per node with an `id` in `_without_ids` (l.342-354), which `framed_body` runs on the loop after the frame (l.337-340) |
| `rdf_persistence/persistence/services/jsonld.py` `triples_of` (l.59-80) | `jsonld.expand`, `jsonld.to_rdf` | worker: `Documents._triples` (l.309), `persistence/services/loading.py` `_parse` (l.70) |
| `rdf_persistence/persistence/services/loading.py` | none (comment only, l.45) | |

Outside the library: `rdf_persistence_generation/testkit/strategies.py` (test data, never in a
server thread) and tests. pyld is pinned `pyld==3.3.0` (`pyproject.toml` l.36); cachetools 7.2.8.

## Layers

`api.services.documents` already imports `persistence.services.jsonld` (l.58-70), so the mirrors
add no new layer edge. `.importlinter` already holds a "only through the wrappers" contract to copy
(`sparql-parser-only-through-the-wrappers`, l.285-300); contracts are tested on a scratch package
in `tests/unit/tooling/test_import_contracts.py` with `tests/import_contracts.py`.

## The context generator

- `rdf_persistence_generation/extensions/jsonld_context.py`: `_term_of` (l.53-60, D-55),
  `ToolkitContextGenerator.visit_slot` (l.67-80), `end_schema` (l.97-101, forces `type`),
  `_term_name` (l.156-159), `render_context` (l.167-176, merged schema).
- Tests: `tests/generator/unit/test_ext_jsonld_context.py` (the D-55 term test l.269-276 is the
  pattern: a tiny schema in `tmp_path`, `render_context`); `tests/generator/integration/test_generated_artefacts.py`.
- The generator package is an input of every `rp-manifest.json`
  (`rdf_persistence/api/entrypoints/generated/rp-manifest.json` lists
  `rdf_persistence_generation/extensions/jsonld_context.py`).
- Slots aliased `id`: `operation_id` (`rp_api_entrypoints.yaml` l.315-320), `result_id`
  (l.364-369), `sse_id` (`rp_testkit.yaml` l.418-422), `zitadel_id` (`rp_access_adapters.yaml`
  l.649-655). Identifier `id`: `rp_core.yaml` l.173-178.
- The generator materialises each slot_usage as a slot `<Class>_<slot>` in `self.schema.slots`
  (129 of the 283 slots visited for the API schema; `temp/probe_612_usage.py`): identifier copies
  `CommitMarker_id`, `PendingLoad_id`, `Workflow_id` (term `id`), and `WriteResult_result_id`, a
  non-identifier copy with the term `id` for which the stock writes nothing.
- `tests/fixtures/library/services/library_problems.yaml` l.12 imports `rp_api_entrypoints`, so
  the toy services context is generated from the API schema too.
- Python reads `operation.id` (`router.py` l.591-592); `WriteOperation`, `WriteResult` are public
  (`rdf_persistence/__init__.py` l.151-152).
