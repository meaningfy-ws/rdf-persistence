> Derives from: EPIC `api-defects-seen` (proposal.md), issues #1256, #1257 and #1258. Decisions: DEC-1, DEC-2 (proposal.md), D-1 to D-3 (design.md).

One stage, one PR, branch `feature/api-defects-seen` off `develop`.

## 1. The stage

- [x] 1.1 **api: a media type that ends in a space** — [D-1](design.md#d-1). Files:
  `rdf_persistence/api/services/multipart_stream.py`, `tests/unit/api/test_upload_parsing.py`.
  Success: TC-1 green.
- [x] 1.2 **access: a key set that cannot be read** — [D-2](design.md#d-2). Files:
  `rdf_persistence/access/adapters/jwks.py`, `tests/unit/access/test_jwks.py`. Success: TC-2 green.
- [x] 1.3 **api: the consumer's own models in the document** — [D-3](design.md#d-3). Files:
  `rdf_persistence/api/entrypoints/own_models.py`, `openapi.py`, `tests/unit/api/test_openapi.py`,
  `tests/unit/layout_table.py`, `howto/serve.adoc`, `howto/access.adoc`,
  `reference/upgrade-notes.adoc`. Success: TC-3 and TC-4 green.
- [x] 1.4 **review and gates**: one pre-PR review; `make check-all`; `make test-containers`, since
  an adapter changed; PR into `develop`, `Fixes` #1256, #1257 and #1258.
