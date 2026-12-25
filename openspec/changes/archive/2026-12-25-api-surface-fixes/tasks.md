> Derives from: EPIC `api-surface-fixes` (proposal.md), issues #1112 (F6), #1235 (F8) and #742. Decisions: DEC-1, DEC-2 (proposal.md), D-1 to D-3 (design.md).

One stage, one PR, branch `feature/api-surface-fixes` off `develop`.

## 1. The stage

- [x] 1.1 **api: the media type of an upload** — [D-1](design.md#d-1). Files:
  `rdf_persistence/api/services/multipart_stream.py`, `tests/unit/api/test_upload_parsing.py`, the
  `422` row of `howto/serve-collaboration-routes.adoc`. Success: TC-1 green.
- [x] 1.2 **access: an answer without keys** — [D-2](design.md#d-2). Files:
  `rdf_persistence/access/adapters/jwks.py`, `tests/unit/access/test_jwks.py`. Success: TC-2 green.
- [x] 1.3 **docs: what a unique key reveals** — [D-3](design.md#d-3). Files:
  `tests/feature/write_rule_hidden_referrers.feature` and its test module, `howto/access.adoc`,
  `openspec/roadmap.yaml`. Success: TC-3 green, `make check-docs` green.
- [x] 1.4 **review and gates**: one L2+L3 pass (TINY); `make check-all`; `make test-containers`,
  since an adapter changed; PR into `develop`, `Fixes #742`.
