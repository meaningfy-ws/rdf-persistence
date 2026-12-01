# Follow-up changes (secondary; the planner's estimates, DEC-7's order)

After this change; each is its own EPIC, shaped from [survey §1](survey.md#1-modules-over-300-lines-outside-uml),
using the converter's patterns (a module map, a split per concern, the leaf rule D-8 of
`uml-converter-followups`, the ceiling list emptying stage by stage).

| # | Change (working id) | Modules (lines) | Appetite |
|---|---|---|---|
| F1 | `split-persistence` | `session` 2188, `mapper` 662, `listing` 608 | LARGE |
| F2 | `split-api` | `router` 947, `kit` 927, `documents` 902, `openapi` 900, `aggregates` 446, `problems` 350 | LARGE |
| F3 | `generator-layers-and-size` | 7 modules (3,157) and four layers for the generator outside `uml/` | LARGE |
| F4 | `split-collaboration` | 7 collaboration modules and `messagebus` (3,489) | LARGE |
| F5 | `split-tenancy` | `tenancy` 1047, `tenant_dump` 467, `migration_runner` 338, `migrations` 543 | MEDIUM |
| F6 | `split-iris-schema-core-access` | `iris` 785, `schema_structure` 782 (an `rp-manifest.json` input), `vocabulary` 305, `sparql` 454, `access` 411 | MEDIUM |
| F7 | `split-testkit` | `fakes` 714, `run_queue` 425, `selection_data` 409, `changed_tests` 402 | MEDIUM |
