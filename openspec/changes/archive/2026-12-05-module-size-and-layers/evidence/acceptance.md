# Acceptance: module-size-and-layers

Appetite LARGE, so the demo is mandatory (`epic-delivery`, verification-validation). The EPIC has no
`@manual` scenarios; the demo ran the change's own feature file (`features/module_size_and_layers.feature`)
live, on `develop` at the merge of stage 3 (`d4be23577`), on 2026-12-05.

## What was shown

| Scenario of the feature file | Run | Result |
|---|---|---|
| an import between the layers of the library: an adapter imports a service | an import of `persistence.services.session` planted in `access/adapters/jwks.py` (scratch copy, the repository's own contracts) | exit 1, `adapters-of-themes-import-no-services-or-entrypoints` BROKEN, naming `rdf_persistence.access.adapters.jwks` |
| an entrypoint imports an adapter | `api/entrypoints/router.py` imports `access.adapters.jwks` | exit 1, `entrypoints-of-themes-import-no-adapters` BROKEN, naming the router |
| an entrypoint logs through telemetry | `api/entrypoints/router.py` imports `core.adapters.telemetry` | exit 0, nothing broken |
| an import waiting to be removed | `make check-architecture` on the real tree; the waiting pairs in `.importlinter` | 27 contracts kept, 0 broken; 0 adapter-to-service pairs left |
| the verifier built without its IRI policy | `JwksTokenVerifier('https://idp.test', 'aud', 'roles')` | `TypeError: … missing 1 required keyword-only argument: 'iris'` |
| a module over 300 lines; a listed module against its ceiling; a split package without its contract | `tests/unit/tooling/test_module_size.py`, `tests/generator/unit/test_uml_package_contracts.py` | green (12, 11 passed) |
| an entrypoint reaches an adapter through a service | `tests/unit/package/test_technical_split.py` (L4) | green |
| no behaviour changes for a caller | stage 3's `make check-all` (T3, unit 11382, feature 381, generator 2748), `make test-containers` (427), CI of #815 | all green; served OpenAPI, contexts and TypeScript byte-identical |

## Verdict

**Accepted** by the owner on 2026-12-05, after the demo above, with no finding.
