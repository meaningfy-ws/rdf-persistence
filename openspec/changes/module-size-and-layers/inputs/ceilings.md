# Ceilings and call sites (secondary, measured facts)

Measured by the planner on 2026-12-01 at `6561fd18a` with the probes in
[`../evidence/probes/`](../evidence/probes/), run with the main checkout's
`.venv/bin/python -I <probe> <worktree>`.

## The ceiling list of stage 1 (DEC-3, design.md#d-3)

`probe_sizes.py`: lines (`splitlines()`) of every hand-written module over 300. Task 1.1 writes
these 37 as `CEILINGS`, then corrects any that moved on the stage's `develop`: G4's failure
message prints each module's measured lines (`counted()`), so no probe is needed at delivery. The
exempt root is listed last.

| Module | Ceiling |
|---|---|
| `rdf_persistence/access/services/access.py` | 411 |
| `rdf_persistence/api/entrypoints/kit.py` | 927 |
| `rdf_persistence/api/entrypoints/openapi.py` | 900 |
| `rdf_persistence/api/entrypoints/problems.py` | 350 |
| `rdf_persistence/api/entrypoints/router.py` | 947 |
| `rdf_persistence/api/services/aggregates.py` | 446 |
| `rdf_persistence/api/services/documents.py` | 902 |
| `rdf_persistence/collaboration/services/aggregate_validators.py` | 738 |
| `rdf_persistence/collaboration/services/assignments.py` | 324 |
| `rdf_persistence/collaboration/services/collaboration.py` | 323 |
| `rdf_persistence/collaboration/services/discussion.py` | 314 |
| `rdf_persistence/collaboration/services/reference_collections.py` | 547 |
| `rdf_persistence/collaboration/services/workflows.py` | 454 |
| `rdf_persistence/collaboration/services/write_guards.py` | 462 |
| `rdf_persistence/core/domain/sparql.py` | 454 |
| `rdf_persistence/iris/services/iris.py` | 785 |
| `rdf_persistence/messaging/services/messagebus.py` | 327 |
| `rdf_persistence/migrations/services/migrations.py` | 543 |
| `rdf_persistence/persistence/services/listing.py` | 608 |
| `rdf_persistence/persistence/services/mapper.py` | 662 |
| `rdf_persistence/persistence/services/session.py` | 2188 |
| `rdf_persistence/schema/services/schema_structure.py` | 782 |
| `rdf_persistence/schema/services/vocabulary.py` | 305 |
| `rdf_persistence/tenancy/services/migration_runner.py` | 338 |
| `rdf_persistence/tenancy/services/tenancy.py` | 1047 |
| `rdf_persistence/tenancy/services/tenant_dump.py` | 467 |
| `rdf_persistence/testkit/changed_tests.py` | 402 |
| `rdf_persistence/testkit/fakes.py` | 714 |
| `rdf_persistence/testkit/run_queue.py` | 425 |
| `rdf_persistence/testkit/selection_data.py` | 409 |
| `rdf_persistence_generation/checks/boundary.py` | 387 |
| `rdf_persistence_generation/checks/hard.py` | 492 |
| `rdf_persistence_generation/extensions/asciidoc.py` | 409 |
| `rdf_persistence_generation/extensions/pydantic_split.py` | 734 |
| `rdf_persistence_generation/extensions/typescript.py` | 510 |
| `rdf_persistence_generation/lock.py` | 321 |
| `rdf_persistence_generation/steps.py` | 304 |
| `rdf_persistence/__init__.py` (exempt, DEC-4) | 514 |

## The waiting list of stage 2 (design.md#d-8)

The 20 adapter-to-service import pairs of [survey §2.2](survey.md#22-the-librarys-direction-against-the-owners-rule).
`themes-layered` checks each theme as a container, so only the **9 pairs inside one theme** can
break it; the forbidden contract `adapters-of-themes-import-no-services-or-entrypoints` matches
across themes and needs **all 20**. Paths below are relative to `rdf_persistence.`.

| Adapter | Imports | Same theme |
|---|---|---|
| `access.adapters.jwks` | `access.services.generated.rp_access_services` | yes |
| `access.adapters.jwks` | `access.services.generated.settings.rp_access_settings` | yes |
| `access.adapters.jwks` | `access.services.tokens` | yes |
| `access.adapters.jwks` | `core.services.generated.rp_core_services` | no |
| `access.adapters.jwks` | `iris.services.iris` | no |
| `access.adapters.zitadel` | `access.services.generated.rp_access_services` | yes |
| `access.adapters.zitadel` | `access.services.generated.settings.rp_access_settings` | yes |
| `access.adapters.zitadel` | `core.services.generated.rp_core_services` | no |
| `access.adapters.zitadel` | `core.services.telemetry` | no |
| `core.adapters._http` | `core.services.generated.rp_core_services` | yes |
| `events.adapters.redis_events` | `events.services.events` | yes |
| `events.adapters.redis_events` | `events.services.generated.rp_events_services` | yes |
| `events.adapters.redis_events` | `events.services.generated.settings.rp_events_settings` | yes |
| `events.adapters.redis_events` | `core.services.generated.rp_core_services` | no |
| `events.adapters.redis_events` | `core.services.telemetry` | no |
| `files.adapters.s3` | `core.services.generated.rp_core_services` | no |
| `files.adapters.s3` | `core.services.telemetry` | no |
| `persistence.adapters.fuseki` | `core.services.generated.rp_core_services` | no |
| `persistence.adapters.sparql_protocol` | `core.services.generated.rp_core_services` | no |
| `persistence.adapters.sparql_protocol` | `core.services.telemetry` | no |

## `JwksTokenVerifier` constructions without `iris` (task 3.3, DEC-11)

`probe_verifier_calls.py` (Python, `ast`) and a grep of `docs/**/*.adoc`. A call marked
`**kwargs` passes keywords through a helper: the helper's callers or the helper itself gain
`iris`, whichever keeps the test's intent.

**Python (29):** `tests/e2e/world.py:81`;
`tests/feature/test_technical_models.py:512 (**kwargs), 556, 591`;
`tests/feature/test_token_algorithms.py:73 (**kwargs), 88`;
`tests/generator/e2e/test_generated_library_served.py:68`;
`tests/integration/identity/test_zitadel.py:28, 89`;
`tests/unit/access/test_jwks.py:47 (**kwargs), 73, 197, 209, 221, 257, 349, 362, 366, 376 (**kwargs), 456, 477, 576, 704`;
`tests/unit/access/test_token_verifier.py:33, 98`; `tests/unit/api/test_library_app.py:29`;
`tests/unit/package/test_removed_keywords_adversarial.py:91, 92 (**kwargs)`;
`docs/modules/ROOT/examples/getting-started/library_app.py:47` (run by
`tests/unit/api/test_library_app.py`).

**AsciiDoc (5 calls in 4 pages):** `docs/modules/ROOT/pages/tutorials/toy-service.adoc:280`,
`user-manual/serve.adoc:134, 176`, `user-manual/test.adoc:85`, `howto/settings.adoc:102`.

**Stay as they are:** `user-manual/iri-policy.adoc:45, 103` (already pass `iris`);
`howto/settings.adoc:246` (a table of keyword names); `adr/adr-004-signing-algorithms.adoc:32`
(an accepted ADR records its time, and names `jwks=` only).
