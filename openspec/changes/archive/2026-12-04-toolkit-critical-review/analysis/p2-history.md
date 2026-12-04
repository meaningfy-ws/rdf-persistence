# P2 history: intent, decisions, dropped scope, drift

Pass P2 (task 3.2, member M3). Question: what was intended, decided, dropped; where did the code
drift? Read at `1431881bb` (code identical in the worktree), 2026-12-03.

Method: all 123 archived changes under `openspec/changes/archive/` (2026-11-05 to 2026-12-03),
in date order, in 11 batches: `proposal.md` and `tasks.md` in full, `design.md` for its decision
entries. The parents `soa-python-rdf-orm` (DEC-1 to DEC-39) and `toolkit-v1-foundation`
(PD-1 to PD-28) had their own batch. Batches were read by read-only readers; each returned one note
line per change and code-checked claims; M3 re-checked every load-bearing claim below against the
code (Read, `awk` line ranges, `grep`, `gh run view --log-failed`). Notes: `temp/M3/p2-notes.md`.
GitNexus was not used: the worktree's index was not yet listed.

Paths: `A/` = `openspec/changes/archive/`; code paths are relative to the repository root.

## 1. Summary

The toolkit was built in one month by about 120 small changes on top of two planning parents. The
parents' big decisions still hold in the code: LinkML as the single source, one named graph per
aggregate, version as metadata, an in-process bus plus outbox, async only, library + generator +
service kit. What moved is how the work is checked and how decisions are kept.

Top findings:

1. **The nightly generator lane is red since 2026-12-02 on one test that runs past the 120 s
   timeout**, and the generator tests no longer run on PRs (reversal of generator-package DEC-9).
   The test is marked `slow`, and the nightly lane runs slow generator tests although
   `testing.adoc` says the nightly leaves slow tests out (F-P2-001, F-P2-002).
2. **The PR gate was decided at "about 3 minutes"; it now takes 16.8 min**, because the feature
   lane grew from 1:51 to 16.8 min (F-P2-003).
3. **Two parent decisions were dropped without a record**: DEC-21 (commit policy `strict` with
   `warn`/`allow` settings; the docs still state it) and DEC-37 (typed metamodel `Person_` over one
   runtime `Field`) (F-P2-004, F-P2-005).
4. **Decisions are hard to trace**: decision ids restart in every change, the code cites bare
   `PD-n`, and at least five changes reversed an earlier change's decision or no-go without the
   later one naming it (F-P2-006, F-P2-007).
5. **Merges without the full gate were routine** (admin merges, skipped generator lane), and at
   least ten archived changes carry unticked or wrongly ticked tasks (F-P2-008, F-P2-009).

Unexpected: the test-control tooling went through three reversals in three weeks (pytest-testmon
rejected then adopted; `make test-changed` the task gate then forbidden to builders); the toy
tutorial still carries the two workarounds the change `toy-service-without-workarounds` was named
for; `session.py` was cut to 2,171 lines on 2026-11-30 and has regrown to 2,235.

Limits: specs deltas were not read; issues and PRs on GitHub were not read beyond the nightly run
logs; "dropped" means stated in a change and not found in the code by the searches named.

## 2. Timeline of themes

| Dates | Theme | Changes (examples) | What it left in the code |
|---|---|---|---|
| 11-03 to 11-06 | Planning: state of the art, v1 architecture | soa-python-rdf-orm, toolkit-v1-foundation | DEC-1..39, PD-1..28; toy library fixture |
| 11-08 to 11-10 | First consumer (MWBv2) adoption; IRI policy; test lanes | iri-policy, mwb2-adoption-fixes, mwb2-file-resources, test-lanes, live-tenant-sweep | `Iris` policy, `Record-ETag`, `Allowed-Actions`, tenant sweep |
| 11-13 to 11-16 | Platform capabilities | atomic-commit, tenant-dump-restore, app-level-data, collaboration-and-reference-collections, cross-aggregate-unique-keys, message-bus, schema-migrations, aggregate-events, tenant-stores, release-pipeline | `Transaction`, dump/restore, application database, collaboration theme, unique keys, bus, migrations, Redis relay and SSE, named stores |
| 11-17 to 11-20 | Structure and hardening | manual-revision-notes, otel-observability, technical-models, generator-package, thematic-structure, domain-model-per-theme | theme packages, `rdf_persistence_generation/`, OTel, settings models, seven RDF formats |
| 11-21 to 11-25 | Write rules and the UML converter | aggregate-validators, delete-refuses-referenced, aggregate-guards, uml-to-linkml, uml-roles-and-workflows, consumer-gap-fixes, grant-roles, reference-filters | write guards, validators, `in-use` refusals, `rp-uml2linkml` |
| 11-25 to 11-29 | Test control and CI cost | agent-test-control, test-control-testkit, test-memory-followups, ci-minimal-gate, test-queue-core-slots, test-time-cuts | run queue, seed, planner in `testkit`; PR gate without unit and generator lanes |
| 11-27 to 12-02 | Generic API and client types | typescript-toolkit-modules, collection-members-route, consumer-write-rules, workflow-assignees, generic-api-collection-routes, generic-write-contract, replace-keeps-its-class, collections-of-route, generic-api-client-types, workflow-route-control | members, collections, referrers, batch and workflow routes; `<Class>Write` forms; TypeScript types (the client closed unbuilt) |
| 11-24 to 12-01 | Review floors and converter restructure | review-floors, floor-behaviour-fixes, guard-hardening, uml-converter-restructure, uml-converter-followups, uml-layers-direction, session-and-converter-structure | converter in four layers, `Cascade` out of `session.py` |
| 12-02 to 12-03 | Read paths and generation across targets | catalogue-port, tenant-prefix-registry, generation-across-targets, generator-consumer-schemas | `Catalogue` port, NDJSON stream, prefix registry, `--reset-lock` |

## 3. Decisions that still shape the code

| Decision | Source | Code that shows it |
|---|---|---|
| LinkML is the model master; every model artefact generated | SOA DEC-19; TK PD-24 | 28 `rp-manifest.json`; `rdf_persistence/model/*.yaml`; `rdf_persistence_generation/` |
| One named graph per aggregate, graph IRI `<root>/graph` | SOA DEC-20, DEC-29 | `rdf_persistence/iris/domain/layout.py:28,54` |
| Version is mapper metadata; a new random UUID per commit | SOA DEC-22; TK PD-5 | `rdf_persistence/model/rp_core.yaml:179-186`; `session.py:1615,1673` |
| Async only; sync libraries in worker threads | SOA DEC-38 | `session.py:2175` `open_session`; `files/adapters/s3.py:108` |
| Library + generator + service kit; library never imports the generator | SOA DEC-32; generator-package DEC-3 | `.importlinter:157-163`; P0 metric 4 (zero edges) |
| Several aggregates of one tenant commit atomically, 500-root limit | atomic-commit DEC-1, DEC-4 | `session.py:1363,1400`; `mapper.py:156-176` (`LimitSettings.max_roots`) |
| Themes, each with its own layers | thematic-structure DEC-1, DEC-6 | `.importlinter:25-46` |
| IRIs come from a LinkML `IriPolicy` | iri-policy PD-3 | `iris/services/iris.py:203,777` |
| Events: the activity record is the outbox; one relay to Redis via FastStream | aggregate-events DEC-5, DEC-6, DEC-10 | `events/adapters/redis_events.py:41`; `pyproject.toml:69-70` |
| Schema migrations run at start-up and are mandatory | schema-migrations DEC-6, DEC-9 | `api/entrypoints/service.py:63`; `tenancy/services/migration_runner.py:76,117` |
| Access is an own ODRL subset, not SHACL rules or a borrowed engine | architecture D-4 superseding SOA DEC-8, DEC-26, DEC-33 | `access/services/access.py:177`; `model/rp_access.yaml:5,24` |
| PR gate is static checks + feature tests; unit and generator lanes nightly | ci-minimal-gate DEC-1 to DEC-3 | `.github/workflows/ci.yaml:5-9,19-27`; `nightly.yaml:114-126` |
| PyLD only through one module, with a process lock | manual-revision-notes DEC-6; framing-and-context-fixes DEC-2 | `.importlinter:302-303`; `persistence/services/jsonld.py:66` |
| Complexity cap 10 per block, and the UML converter's modules ≤ 300 lines | align-project-setup; uml-converter-followups DEC-7 | `ruff.toml:37-38`; `tests/generator/unit/test_uml_module_size.py:14-15` |
| Test tooling (queue, seed, planner) ships in `rdf_persistence.testkit` | test-control-testkit DEC-5 | `Makefile:63-66,312`; `testkit/run_queue.py`, `selection_data.py`, `changed_tests.py` |

## 4. Dropped or deferred scope: candidate `historical only` rows

Capability names follow the themes; ids are numbered from 90 so they cannot clash with P1 rows,
and M5 renumbers on merge. "Code" is what the search found at the pin.

| Id | Statement | Intended by | Code at the pin |
|---|---|---|---|
| FR-api-90 | A client reads aggregates through a GraphQL API | SOA proposal.md:141; TK proposal.md:111 | none found (open change `graphql-read-api` exists, not read) |
| FR-access-90 | Access is decided per property or per triple, not only per aggregate graph | SOA DEC-15, proposal.md:104; TK proposal.md:111 | none found (searched "triple-level", "property-level", "field-level") |
| FR-access-91 | Graph-level decisions come from an external engine (OpenFGA, pycasbin, GraphDB FGAC) | SOA proposal.md:139, DEC-26 | none; superseded by the own ODRL evaluator |
| FR-persistence-90 | A deployment uses a second store type (Oxigraph) besides Fuseki | TK proposal.md:112; manual-revision-notes DEC-8 (pyoxigraph `FakeStore`) | none: `persistence/adapters/fuseki.py:28` only; `testkit/fakes.py:234` on rdflib (open change `second-store`, not read) |
| FR-persistence-91 | A developer chooses the commit policy `strict`, `warn` or `allow` per deployment | SOA DEC-21, proposal.md:120 | none (`grep commit_policy`); see F-P2-004 |
| FR-modelling-90 | Typed query fields per class (`Person_.name`) over one runtime `Field` | SOA DEC-37, proposal.md:175 | none (no `class Field`, no `class X_`); see F-P2-005 |
| FR-api-91 | A form is generated from a class's shapes | SOA DEC-36; TK proposal.md:113 | none found (searched shacl-form, rdforms) |
| FR-api-92 | A user logs in and exchanges a token through the service | TK proposal.md:115 | none found under `rdf_persistence/api` |
| FR-sdk-90 | A generated TypeScript client calls the API | A/2026-11-27-typescript-client/proposal.md:7-10 | closed unbuilt; only types are generated |
| FR-operations-90 | The package is published on PyPI | A/2026-11-13-release-pipeline/proposal.md:88 | none: `.github/workflows/release.yaml:3` "PyPI is a later change" |
| FR-tenancy-90 | A tenant is restored over an existing tenant, or across IRI policies | A/2026-11-13-tenant-dump-restore/proposal.md:117-140 | none: only the rewrite in `tenancy/services/tenant_move.py:22,49` |
| FR-tenancy-91 | A tenant moves to another store and keeps its IRIs | A/2026-11-16-tenant-stores/proposal.md:84; A/2026-11-13-tenant-dump-restore/proposal.md:134 | none found |
| FR-tenancy-92 | The application database has routes, grants, a sweep and a dump | A/2026-11-14-app-level-data/proposal.md:92-99,156-158 | none: no `/app` route in `api/entrypoints/router.py` |
| FR-migrations-90 | A migration can be reversed (down-migration), and shared databases are backed up first | A/2026-11-15-schema-migrations/proposal.md:73-80,195 | none found |
| FR-events-90 | Several relays share the outbox with a lease; RabbitMQ as a broker; tenant-level events | A/2026-11-16-aggregate-events/proposal.md:151-154 | none: `events/services/relay.py` has no lease |
| FR-collaboration-90 | Layer-2 commands `Upload`, `AddMember`, `RemoveMember`, `Grant`, `Revoke`, `Prohibit`; a per-principal purge; a history route | A/2026-11-15-message-bus/proposal.md:201-208 | none found (`grep "class.*(Upload|Grant)"`) |
| FR-collaboration-91 | Snapshots and diffs of collections, notifications, comment editing, a workflow editor | A/2026-11-14-collaboration-and-reference-collections/proposal.md:152-173,247-262 | none found |
| FR-collaboration-92 | A referenced aggregate's delete cascades, sets null or detaches (besides `refuse`) | A/2026-11-21-delete-refuses-referenced/proposal.md:88-89 | none found; only `refuse` |
| FR-persistence-92 | A listing filters by full text through a store index | A/2026-11-20-listing-contains-filter/proposal.md:34-35 | none found |
| FR-tenancy-93 | Policy migration, cross-deployment attach and per-tenant IRI policies | A/2026-11-08-iri-policy/proposal.md:94-101 | unverified beyond the shim search |
| FR-observability-90 | The library emits metrics | A/2026-11-17-otel-observability/proposal.md:131 (no-go) | unverified |
| FR-collaboration-93 | A grant change releases assignees only on roots whose access changed | A/2026-11-28-workflow-assignees/proposal.md:133-136 | none: `api/entrypoints/kit.py:822` scans every aggregate |
| FR-api-93 | One batch both unlinks members and deletes them atomically | A/2026-11-29-generic-api-collection-routes/proposal.md:156 | none |
| FR-persistence-93 | A string slot refuses to read an IRI value | A/2026-12-01-spec-grooming-guarded-behaviour/tasks.md:23 (#656) | none: `persistence/services/mapper.py:375-395` |
| FR-testkit-90 | `fake_session` takes a `database` | A/2026-12-01-collections-of-route/tasks.md:110 (#645) | none: `testkit/fakes.py:533-546` |
| FR-api-94 | The catalogue's NDJSON lines escape U+2028, U+2029, U+0085 | A/2026-12-03-catalogue-port/tasks.md:212 (7.9) | none: `api/entrypoints/catalogue_routes.py:153` |
| FR-collaboration-94 | A referrer stored with two types is listed once | A/2026-12-02-review-floor-sweep/proposal.md:117 (#691) | none: `collaboration/services/referrer_naming.py:51-66` |

## 5. Drift: what a change said against what the code does

| # | Change said | Code does | Kind |
|---|---|---|---|
| D1 | Commit policy `strict` by default, `warn`/`allow` configurable (A/2026-11-05-soa-python-rdf-orm/proposal.md:120; still in `docs/modules/ROOT/pages/background/soa/decisions.adoc:49-51`) | several aggregates commit in one `Transaction` (`session.py:1363,1400`); no policy setting; atomic-commit never cites DEC-21 (`grep -c DEC-21` = 0) | silent reversal |
| D2 | Typed metamodel `Person_` per class over one runtime `Field`, and domain packages that are generator output only (SOA proposal.md:173-179) | the typed metamodel is absent; generator-only domain packages appear to hold | half dropped, not recorded |
| D3 | PR gate "about 3 minutes of wall clock"; feature lane 1:51 (A/2026-11-28-ci-minimal-gate/proposal.md:17-31) | feature job 16.8 min (`gh run view 47197226926`, 2026-12-03; P0 metric 8) | measured drift |
| D4 | `test-generator` runs on every PR, "a library change can break it" (A/2026-11-18-generator-package/proposal.md:115-119) | nightly only (`.github/workflows/ci.yaml:5-9`; `nightly.yaml:114-126`) | reversal by ci-minimal-gate DEC-2 |
| D5 | The nightly "leaves the slow tests out too" (`docs/modules/ROOT/pages/develop/testing.adoc:107-108`) | `test-generator` selects `(unit or feature or integration)` with no `not slow` (`Makefile:287-289`); the failing test is `@pytest.mark.slow` (`tests/generator/unit/test_lock_step.py:477`) | docs against Makefile |
| D6 | pytest-testmon rejected, and a no-go (A/2026-11-09-test-lanes/proposal.md:58-60,93) | `pytest-testmon==2.4.0` (`pyproject.toml:100`); `make test-seed` uses it | reversal by agent-test-control |
| D7 | `make test-changed` is the builder's per-task gate (test-lanes DEC-5; agent-test-control DEC-5/6) | AGENTS.md: task gate `make lint check-quality`, "no `make test-changed`" (P-0049) | reversal by rule |
| D8 | The testkit's only new public API is memory release (A/2026-11-25-agent-test-control/proposal.md:91-96) | queue, seed and planner moved into the shipped testkit (`Makefile:63-66,312`; 1,236 lines, P0 F-P0-013) | widening by test-control-testkit |
| D9 | Layers `entrypoints \| adapters > services > domain` (TK PD-1); converter order reversed within a day (uml-converter-followups D-13, then uml-layers-direction) | AGENTS.md states `entrypoints → services → adapters → domain`; the library contract still reads the old order (`.importlinter:25-26`); alignment waits on #630 | open conflict |
| D10 | The reader gives classes only; "no query API on the reader" (A/2026-11-21-aggregate-validators/proposal.md:70; A/2026-11-24-aggregate-guards/proposal.md:79) | `find` and `any_hidden_referrer` on the reader (`collaboration/services/aggregate_validators.py:68-101,351-361`) | reversal by later changes (consumer-write-rules, write-rule-hidden-matches) |
| D11 | Workflow move routes: "no opt-out", a switch is a no-go (A/2026-12-01-toy-service-without-workarounds/proposal.md:97,154) | `install_service(..., declined_moves=...)` (`api/entrypoints/service.py:77,239`) | reversal by workflow-route-control |
| D12 | The tutorial is rewritten without workarounds (toy-service-without-workarounds proposal.md:20-30, moved to #597) | `docs/modules/ROOT/pages/tutorials/toy-service.adoc:279` hand-built `TokenSigner(roles_claim=...)`; `:343` hand-written `@app.post(".../moves")` | deferred, still open |
| D13 | `session.py` restructured; "no other split beyond the cascade" (A/2026-11-30-session-and-converter-structure/proposal.md:17,53-56,117) | 2,361 → 2,171 lines at that change, 2,235 now (`git show ea17cd864^`; `wc -l`) | regrowth |
| D14 | `Session` reads many aggregates through the `Catalogue` port (A/2026-12-03-catalogue-port DEC-2; task 7.7 open) | `Session.catalogue` is typed and built as the concrete `SparqlCatalogue` (`session.py:99,665-669`) though its docstring says "the port" | partial |
| D15 | One release for catalogue-port (DEC-11, proposal.md:106) | 0.26.0 and 0.27.0 cut mid-change (proposal.md:186) | recorded |
| D16 | Version source: pyproject, `VERSION` deleted (A/2026-11-13-release-pipeline/proposal.md:102) | `VERSION` is the source (`release-please-config.json`; align-project-setup DEC-3) | reversal, three days later |
| D17 | Images pinned by digest (TK design.md:663-665, PD-16) | `image: redis:8` (`rdf_persistence/testkit/containers/compose.yaml:60`) | drift |
| D18 | Three `[[tool.rp-generate]]` entries (TK design.md:472, PD-18) | 25 entries (`pyproject.toml:115` ff.) | growth |
| D19 | One "most specific class" rule (A/2026-12-02-review-floor-sweep DEC-9; #694 to remove the second) | a second rule remains: `_most_specific` (`collaboration/services/aggregate_validators.py:270-272`) beside `schema/services/specificity.py:24` | deferred |
| D20 | Malformed prefix body stays 400 (A/2026-12-02-tenant-prefix-registry/proposal.md:66) | delivered as 422 (proposal.md:165-166), "for the owner to validate". Not drift: catalogue-port's lookup matches the identifier exactly while labels and marked slots still match by contains, a refinement of DEC-5 by the developer's answer Q-13 (D-14), built in #731 (A/2026-12-03-catalogue-port/proposal.md:190) | prefix: recorded, awaiting owner |
| D21 | Archived paths: `rdf_persistence/{domain,services,adapters}`, `uml/qea.py`, `uml/slots.py`, `tests/queue.py` and many more | moved by thematic-structure, the UML restructures and test-control-testkit | stale text (expected after moves) |

## 6. Findings

| Id | Claim | Evidence | Severity | Recommendation | MWBv2 cost | Status |
|---|---|---|---|---|---|---|
| F-P2-001 | The nightly generator lane fails since 2026-12-02 on one test that exceeds the 120 s per-test timeout, and generator tests no longer run on PRs, so a generator regression is seen only nightly | `gh run view 46978161565 --log-failed` and `47017650365`: `FAILED tests/generator/unit/test_lock_step.py::test_a_reset_is_accepted_recorded_kept_by_a_plain_run_and_dropped_at_a_new_version - Timeout (>120.0s)`, 1 failed, 2707 passed; `pytest.ini:19-21`; test added by A/2026-12-02-generation-across-targets; PR gate without the lane: `.github/workflows/ci.yaml:5-9` against A/2026-11-18-generator-package/proposal.md:115-119 | high | P7 decides the generator lane's place (per PR, path-filtered, or nightly with an owner) and the timeout of whole-pipeline tests | low: a red lane delays toolkit releases the consumer waits for | open |
| F-P2-002 | The testing page says the nightly leaves slow tests out, but the generator lane runs them, which is how the slow test above reaches the 120 s limit | `docs/modules/ROOT/pages/develop/testing.adoc:104-108`; `Makefile:287-289` (no `not slow`); `tests/generator/unit/test_lock_step.py:477` `@pytest.mark.slow` | medium | DOC and P7 make the page and the lane say the same thing | none | open |
| F-P2-003 | The PR gate was decided at about 3 minutes and now takes 16.8 min, because the feature lane grew about nine-fold in a week | A/2026-11-28-ci-minimal-gate/proposal.md:19-31 (feature 1:51, gate "about 3 minutes"); `gh run view 47197226926` (2026-12-03, head `f944e3c24`): Feature tests 16.8 min; P0 F-P0-010 | medium | P7 measures the feature lane per scenario before the gate is changed | none | open |
| F-P2-004 | Parent decision DEC-21 (commit policy `strict`, with `warn`/`allow` settings) was reversed without a record, and the docs still state it | A/2026-11-05-soa-python-rdf-orm/proposal.md:120-121; `docs/modules/ROOT/pages/background/soa/decisions.adoc:49-51`; `session.py:1363,1400`; no `commit_policy` in `rdf_persistence` (grep); `grep -c DEC-21 A/2026-11-13-atomic-commit/proposal.md` = 0; `A/2026-11-17-manual-revision-notes/inputs/analysis.md:418`, dated 2026-11-17, still lists "DEC-21: strict commit" as in force four days after atomic-commit (V2, `verification/stage-B.md`) | medium | mark DEC-21 superseded by atomic-commit on the decisions page | none | open |
| F-P2-005 | Parent decision DEC-37 has two halves: "no hand-written domain classes" appears to hold (domain packages are generator output), but the typed metamodel `Person_` over one runtime `Field` was never built and no change records dropping it | A/2026-11-05-soa-python-rdf-orm/proposal.md:173-179; `A/2026-11-17-manual-revision-notes/inputs/analysis.md:420` reads DEC-37 as the first half only; no `class Field` or `class <Name>_` in `rdf_persistence` (grep) | medium | P5/P6 decide whether typed query fields are still wanted; record the outcome either way | medium: it would change how the consumer writes queries, if built | open |
| F-P2-006 | Decision ids are not unique: each change restarts DEC-n and PD-n, TK reuses DEC-1..6 for other decisions than SOA, and the code cites bare ids | A/2026-11-06-toolkit-v1-foundation/proposal.md:72-93 against A/2026-11-05-soa-python-rdf-orm/proposal.md:29-49; `session.py:1794` "(PD-2, PD-3)" means atomic-commit's PDs, not TK's | medium | cite decisions as `<change-id> DEC-n` in code and docs | none | open |
| F-P2-007 | At least eleven decisions or no-gos were reversed by a later change, most without the later change naming what it reverses | section 5 D1, D4, D6, D7, D10, D11, D16; plus tenant-dump-restore DEC-7 by schema-migrations, technical-models DEC-4 by target-kind-from-the-model, thematic-structure DEC-2 by domain-model-per-theme, uml-to-linkml D-5/D-12 by generator-module-cycles and langstring-support (batch notes `temp/M3/p2-notes.md`) | medium | a change that reverses a decision names it and marks it superseded | none | open |
| F-P2-008 | Merges without the full gate were routine: admin merges without CI and the generator lane skipped on the developer's word | A/2026-11-28-kit-api-gaps/design.md:188-195 (D-9); A/2026-11-28-listing-curie-filter/design.md:181-187 (D-8); A/2026-11-28-typescript-toolkit-reconcile/tasks.md:10; A/2026-11-28-workflow-assignees/design.md:344 (D-14); A/2026-11-28-consumer-write-rules/design.md:539-542 (D-25) | medium | P7 weighs a gate the shared machine can finish, so skipping stops being the norm | none | open |
| F-P2-009 | Archived changes are unreliable as a record of done: at least ten carry unticked tasks or roadmaps for merged work, and one ticks a task it says was not done | unticked: A/2026-11-21-nested-collections/tasks.md:55; A/2026-11-21-uml-to-linkml/tasks.md:50; A/2026-11-28-consumer-write-rules/tasks.md:61; A/2026-11-28-uml-workflow-assignee-tags/tasks.md:29; A/2026-11-28-write-rules-followups/tasks.md:32-33; A/2026-11-28-openapi-refusal-problems/tasks.md:22; A/2026-11-30-generic-write-contract/tasks.md:131; A/2026-12-02-review-floor-sweep/tasks.md:197-200; A/2026-11-25-generator-module-cycles/tasks.md:149-150; A/2026-11-30-test-and-cache-hygiene/tasks.md:14; ticked but not done: A/2026-11-30-family-filters-follow-ups/tasks.md:20-22 | low | archiving checks that every box is ticked or struck with a reason | none | open |
| F-P2-010 | Test-control tooling was reversed three times in three weeks, and the result now ships in the library wheel | D6, D7, D8 in section 5; `pyproject.toml:100`; `Makefile:63-66,312`; P0 F-P0-013 | medium | P7 and P1A decide whether the queue, seed and planner belong in `rdf_persistence.testkit` | low: consumers carry tooling they may not use (unverified) | open |
| F-P2-011 | The layer direction is stated two ways: AGENTS.md and the converter put services above adapters, the library contract still puts adapters above services | AGENTS.md principle 1; `.importlinter:25-26` (themes-layered) against `.importlinter:168-177` (uml-layers); A/2026-12-01-uml-layers-direction proposal.md:17,29-31 (#630) | medium | settle #630 before any layer refactor | none | open |
| F-P2-012 | The tutorial still carries the two workarounds the change was named for: the owner's recorded re-scope moved the tutorial rewrite to #597, which is still open | A/2026-12-01-toy-service-without-workarounds/proposal.md:1-3,20-30; `docs/modules/ROOT/pages/tutorials/toy-service.adoc:279,343` (open change `toy-library-example` exists, not read) | medium | DOC checks the tutorial against the routes that now exist | none | open |
| F-P2-013 | `session.py` was restructured once, only for the cascade by its own no-go, and has regrown since | A/2026-11-30-session-and-converter-structure/proposal.md:17,117; 2,361 → 2,171 → 2,235 lines (`git show ea17cd864^`, `wc -l`); P0 F-P0-001 | medium | P7 weighs the next split with P0's hotspot data | medium: `Session` is the consumer's main entry (unverified) | open |
| F-P2-014 | Many capabilities the parents and later changes intended are neither built nor declared now (27 candidate rows in section 4) | section 4 table, each row with its change and search | info | M5 adds the rows as `historical only` | none | open |
| F-P2-015 | The catalogue port is half-closed: `Session` holds the concrete class, and NDJSON lines do not escape line separators | A/2026-12-03-catalogue-port/tasks.md:207,212 (7.7, 7.9 open); `session.py:665-669`; `api/entrypoints/catalogue_routes.py:153` | low | finish 7.7 and 7.9 or strike them with a reason | low: a JS consumer splitting on U+2028 would misread a line (unverified) | open |
| F-P2-016 | Two "most specific class" rules remain after the change that made one | A/2026-12-02-review-floor-sweep DEC-9, proposal.md:211 (#694); `collaboration/services/aggregate_validators.py:270-272`; `schema/services/specificity.py:24` | low | merge into `specificity.most_specific` | none | open |
| F-P2-017 | The test-container image for Redis floats on a tag although the plan pinned images by digest | TK design.md:663-665 (PD-16); `rdf_persistence/testkit/containers/compose.yaml:60` `image: redis:8` | low | pin by digest | none | open |
| F-P2-018 | One delivered behaviour differs from its decision and waits for the owner: a malformed prefix body is 422, not 400. (The catalogue lookup's exact match is not in this finding: it applies to the identifier only, came from the developer's answer Q-13 (D-14), and labels and marked slots still match by contains.) | A/2026-12-02-tenant-prefix-registry/proposal.md:66,165-166; A/2026-12-03-catalogue-port/proposal.md:190 | low | the owner confirms or reverts the 422 | low: a status code visible to the consumer | open |
| F-P2-019 | The generator lane doubled in a week (14:32 on 2026-11-27 to 27-29 min on 2026-12-02), with toy growth and more TypeScript targets named as causes | A/2026-11-28-ci-minimal-gate/proposal.md:19-21; A/2026-11-25-consumer-friction/design.md D-7, D-9; A/2026-11-28-consumer-write-rules/design.md:443-461; P0 metric 8 | medium | P7 profiles the generator lane per test file | none | open |
