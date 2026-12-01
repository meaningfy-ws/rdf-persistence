# Seeds of framing-and-context-fixes (secondary; never deleted or groomed)

Captured on 2026-12-01 from the planning brief and the two issues below, copied verbatim from
`temp/issues/640.md` and `temp/issues/612.md` of the main checkout (GitHub issues of
meaningfy-ws/rdf-persistence). The brief asks for one SMALL change, one stage, landing before
release 0.23.1.

## Issue #640 (created 2026-12-01T09:29:02Z)

# #640 api: concurrent listings answer 500 when pyld's shared cache races in the framing threads

## Summary

`Documents.render` frames each item in a worker thread (`anyio.to_thread.run_sync(self.frame, …)`, `rdf_persistence/api/services/documents.py:750`, v0.22.0; the same at `:614` in v0.20.0). `frame` calls `pyld.jsonld.frame` (`:795`), and pyld keeps its inverse contexts in a module-level `cachetools.LRUCache` (`pyld/jsonld.py:164`, `_inverse_context_cache`; pyld 3.3.0). `cachetools` caches are not thread-safe. When several listings render at once, one thread evicts an entry another thread is reading, and the request fails:

```
rdf_persistence/api/entrypoints/router.py:759 listing
  → router.py:238 listing → router.py:325 _item
  → api/services/documents.py:750 render → (worker thread) documents.py:795 frame
  → pyld/jsonld.py:232 frame … :5181 _compact_iri → :6246 _get_inverse_context
  → cachetools/__init__.py:324 popitem → :108 __missing__
KeyError: '17a6e38e-ed62-11f1-a43d-32f081a4c937'
```

The generic listing answers 500.

## Seen in

MWB2 on v0.22.0, local stack. The Web App's source-elements page reads one version's 1,226 fields as parallel pages of 100 (`GET …/fields?has_source_version=…&limit=100&offset=…`). Two of those pages answered 500 with the trace above, and the page then showed nothing. The failure is intermittent: the same 12 pages re-fired in parallel answered 200 every time. The cause is in v0.20.0 too, since the framing has run in a worker thread since then and pyld did not move.

## Expected

Concurrent reads never fail on the framing cache. One of:
- serialise the calls into pyld (a lock around `jsonld.frame`/`compact`);
- give pyld a thread-safe cache, or one per thread;
- frame on the event loop for small items.

The toolkit's choice. A test that frames many items from several threads at once would show it, red first.

## Evidence

The API log of the MWB2 stack, 2026-12-01 (two `KeyError` traces on `GET /api/v1/projects/{t}/fields`). Found while trying out the `mwb2-toolkit-v0-22` upgrade (mapping-workbench-v2).

## Issue #612 (created 2026-11-30T23:48:55Z)

# #612 generator: the batch result's `id` alias remaps `id` away from `@id` in every consumer JSON-LD context

## Summary

`WriteResult.result_id` has `alias: id` (`rdf_persistence/model/technical/api/rp_api_entrypoints.yaml:332–337`, v0.22.0). Every JSON-LD context generated from a schema that imports the API schema now maps the term `id` to `rp:resultId` instead of `@id`. The toolkit's own `api/entrypoints/generated/context.jsonld` shows it too. The change is not in the 0.21.0 or 0.22.0 release notes.

## Seen in

MWB2, upgrading v0.20.0 → v0.22.0 (`mwb2-toolkit-v0-22`, task 1.3): `mwb2/services/generated/problems/context.jsonld` changed from `"id": "@id"` to `"id": {"@id": "rp:resultId"}` after `make generate`, with no MWB2 model change. MWB2 reads no JSON-LD through that context today, so nothing breaks there. A consumer that frames or expands JSON-LD with such a context would read `id` as a property, not as the node's IRI.

## Expected

A consumer context keeps `"id": "@id"`. One option is a slot name or alias for the batch result that does not reuse `id`. Another is to keep the alias and scope it to `WriteResult` with a type-scoped context.

## Evidence

`openspec/changes/mwb2-toolkit-v0-22/evidence/stage-1-diff.md` (F-1) in mapping-workbench-v2.
