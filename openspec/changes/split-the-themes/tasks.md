> Derives from: EPIC `split-the-themes` (proposal.md); `module-size-and-layers` DEC-7 (F4 #819, F5 #820, F6 #821, F7 #822). Decisions: DEC-1 to DEC-17 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-14 ([design.md#decisions](design.md#decisions)). Answers: [inputs/qa.md](inputs/qa.md). Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Builders never commit, never run by
hand `make test-fast` (it runs only as `make test-changed`'s fallback), `make test`,
`make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for a long
command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout`
around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree. A task that
edits a file listed under `inputs` of an `rp-manifest.json` (the generator package and the
library modules of `library_interface.READING`: `schema/services/schema.py`,
`schema_structure.py`, `vocabulary.py`, `core/services/artifacts.py`, `core/domain/sparql.py`,
`iris/domain/layout.py`, `persistence/services/list_parameters.py`; D-13) stops every pytest
session until `make generate` runs: its brief says so, and its builder works in its own worktree
and runs `make generate` there. Tasks 3.3, 3.4 and 5.5 carry this guard. Commit body
`Refs: split-the-themes <task> <D-n>`. Review set
for VERY LARGE per `epic-delivery`; the checker per stage.

**Moves.** A move task moves the symbols of the D rows it names, by symbol (Serena), as D-1 and
D-10 allow (DEC-4, DEC-15). Its "test first" is the edited test files' imports from the new
module, red with `ImportError` before the move, green after; and the stage's face test, green
before and after. The moves of one face run one after another (each edits the face); moves of
different faces run in parallel on disjoint files. Each move task also edits the structure pins
of D-10 and the contracts of D-11 for its modules, and its accept line includes: each new module
at most 300 lines (`test_module_size.py`, its `CEILINGS` entry removed when the face reaches 300),
`make check-architecture` green, the face test green, `make lint check-quality` green.

**Loggers** (D-1.6). Met on `43228c953`: `tests/unit/package/test_log_calls.py` already checks
calls on `self._log` in the one style (`INJECTED_LOGGER`, with a planted `self._log.info(f"...")`
case, `:151`). The tasks that move a logging body (2.2, 2.3, 5.2) inject the face's `log` and
edit that test no further.

**Tests moved or rewritten.** None moved, renamed or removed. Edited only as D-10 allows; each
still runs in its lane as today (`tests/unit/**` unit, `tests/feature/**` feature,
`tests/integration/**` in `make test-containers`, `tests/generator/**` the generator lane) and
proves what it proved.

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): builders list their
new test ids; the lead adds the rows in the stage's close task; each ADDED or MODIFIED scenario of
`specs/` is named by at least one row by the stage that proves it.

**Each stage starts** (lead, D-14): every wait merged, each named with its merge commit in the
brief; branch `refactor/split-the-themes-<stage>` from `develop`; `make reindex-graph` (after the
coordinator grants the slot; AGENTS.md); GitNexus impact
on the symbols the stage moves (HIGH or CRITICAL pre-approved for the move PR under DEC-14; a
redesign PR's go to the owner); the map re-read and the test pins grepped; drift → back to the
planner (D-14). **Each stage ends** (lead, its close task): the CHANGELOG *Unreleased* *Changed*
entry lists the stage's moved deep paths, old → new; scenario-map rows; `make check-all` (and
`make test-containers` where an adapter or a store call moved); the review set and the checker;
GitNexus `detect_changes` before the last commit; PR into `develop` (`refactor:` for a move PR,
`feat!:` for D-9's, `refactor:` for D-7's and D-8's).

## 0. Before the first stage

- [x] 0.1 The owner's four rounds folded into proposal.md, design.md and this file (planner,
  2026-12-05). Accept: no open question; the gate at or above 9 by a fresh reviewer.
- [x] 0.2 `themes-follow-features/inputs/seed.md` and its backlog row in
  `openspec/changes/README.md` (planner, this PR; DEC-6).

## 1. Stage 1: the testkit (D-2). Waits: B4 merged; B14 stage 3 merged.

- [x] 1.1 The faces' test ([D-12](design.md#d-12)). Tier unit. Files:
  `tests/unit/testkit/test_testkit_faces.py` (new): a helper `face_of(obj)` in
  `tests/face_helpers.py` (new, beside `tests/dump_helpers.py`; every stage's face test imports
  it), and the literals of `FakeStore`, `FakeFileStore`, `FakeIdentity`,
  `FakeAggregateReader`, `InMemoryEventBus`, `fake_session`, `run_queue.main`, `workers`, and the
  `__all__` of `selection_data` and `changed_tests` with each name's kind. Test first: `face_of` on
  a planted class with one extra keyword, red naming the member.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.1a | the faces on the stage's `develop` | pass |
  | TC-1.1b | a planted copy of `FakeStore` with `query(self, text, extra=None)` | fails naming `query` |
  | TC-1.1c | a planted `__all__` missing `swap` | fails naming `swap` |
  | TC-1.1d | `face_of` on a callable default `clock=utc_now` | recorded as `utc_now`, not an address |

  Accept: green on `develop` before any move.
- [x] 1.2 `fakes.py` ([D-2](design.md#d-2) rows `fake_instruments` to `fakes`), after 1.1. Files: the five modules
  (new); `fakes.py`; `testkit/__init__.py:13-21`; the importers of D-10 (`test_fake_identity.py:10`,
  `sparql_threads.py:26`, `test_mapper_unit_of_work.py:18`, `test_listing_query.py:38`); the patch
  target `test_fakes.py:257`; `layout_table.py`; `.importlinter` `testkit-fakes-parts`. Accept: the
  general accept line; about 55 files importing `FAKE_*` from `fakes` unchanged.
- [x] 1.3 The three tools ([D-2](design.md#d-2) rows `queue_rule` to `changed_tests`), after 1.1,
  parallel to 1.2.
  Files: the six modules (new) under `test-control/rdf_persistence_test_control/`; the three
  faces (`selection_data`, `changed_tests` list their moved `__all__` names, DEC-16); the test
  edits of D-10 (`test_changed_tests.py:14-33`, `test_selection_data.py:21-28`,
  `test_run_queue.py:143`, `:258`); `HAND_WRITTEN` (`Demand`, `_Admission`, `_Plan`);
  `test_test_control_imports.py` `ALLOWED`; `test_module_size.py` `PACKAGES` gains
  `test-control/rdf_persistence_test_control` (DEC-9) and `CEILINGS` names the three at their new
  path until each face is measured; `.importlinter` `root_packages` gains
  `rdf_persistence_test_control` and `test-control-parts`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.3a | a 301-line module planted in the test-control package (the guard's g1 parametrised over it) | fails naming it (the MODIFIED scenario of `rp-developer-checks`) |
  | TC-1.3b | `test_changed_tests.py` `PUBLIC_NAMES` | green: each face's `__all__` unchanged |
  | TC-1.3c | `test_selection_data.py:289` (patch of `_delete_seed_files` on the face) | green |

  Accept: the general accept line; `CEILINGS` holds none of the four testkit modules.
- [x] 1.4 Close stage 1 (lead): as "Each stage ends".
  - [ ] Todo: move B4's `tests/unit/persistence/test_session_face.py` onto `tests/face_helpers.py`.
    Why: two copies of `face_of` exist until then.
  - [ ] Todo: `selection_files.seed_commit` and `changed_git.seed_commit` share a name with different
    meanings (the commit the seed vouches for vs. the seed's commit file). Why: rename one in a later
    change, not in a move PR (DEC-4).

## 2. Stage 2: tenancy and migrations (D-3, D-9). Waits: all met on `43228c953` (B4 #849; B14 stage 1 #831; B5 stage 2 #883; B6 #943). D-14's in-delivery rule: #922 (`session_scope.py`, task 2.5) and #923 (`migrations.py`, task 2.3).

- [x] 2.1 The faces' test ([D-12](design.md#d-12)). Files: `tests/unit/tenancy/test_tenancy_faces.py` (new): the literals
  of `Tenancy`, the `tenant_dump`, `migration_runner` and `migrations` module functions. Accept:
  green on `develop`.
- [x] 2.2 `tenancy.py` ([D-3](design.md#d-3), the tenancy rows), after 2.1. Files: the eight modules (new);
  `tenancy.py`; importers of `DEFAULT_STORE`, `store_name_in`, `MAX_TENANT_CLASH_DRAWS` (D-10);
  `tests/scene.py:110`; `.importlinter` `tenancy-parts`, `tenancy-without-the-runner`; `layout_table.py`.
  `store_wiring.py` and `tenant_move.py` are not edited.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.2a | `test_tenancy_stores.py:369`, `:386`, `test_tenant_dump.py:1295` (logger) | green, logger `rdf_persistence.tenancy.services.tenancy` (the face's `log`, injected) |
  | TC-2.2b | `tests/unit/tenancy/`, `tests/unit/api/test_tenancy_double.py` | green, expected values unchanged |
  | TC-2.2c | `tests/unit/events/test_relay.py:355`, `:448`, `:478` (instance patches of `tenancy.tenants`) | green: the relay calls the face |

  Accept: the general accept line. If `tenancy.py` measures over 300, its `CEILINGS` entry is
  lowered to the measured size, and task 2.5 carries DEC-17.
- [x] 2.3 `tenant_dump.py`, `migration_runner.py`, `migrations.py` ([D-3](design.md#d-3), their
  rows), after 2.1,
  parallel to 2.2 (disjoint files). Files: the five modules (new: `dump_checks`,
  `database_migration`, `migration_stamps`, `grant_operations`, `migration_chains`, which became
  `step_operations` as built, DD-4); the three
  faces (`tenant_archive.py` not edited, D-3); importers of the chain and stamp names (D-10);
  `HEAVY`; `test_term_models.py:270`; `.importlinter` `tenant-dump-parts`, `runner-parts`,
  `migrations-parts`. Accept: the general accept line; `test_migration_files.py:233` and
  `test_tenant_dump.py:616`, `:722`, `:1021` (logger `…tenant_dump`) green.
- [x] 2.4 Close the move PR (lead): as "Each stage ends".
- [x] 2.5 The bundle ([D-9](design.md#d-9)), after 2.4 merges, its own PR. Tier unit. Files:
  `persistence/services/session_scope.py` (gains `SessionInvariants`);
  `collaboration/services/schema_sessions.py`; `tenant_sessions.py` (`TenantSessionOptions`);
  `tenancy.py` (the signature); `rdf_persistence/__init__.py` (the root name, the lazy map
  `:347`, the `TYPE_CHECKING` import `:195`); `public-surface.json`, `NAMES`; `HAND_WRITTEN`; the
  five construction sites that pass a session keyword and the four `**kwargs` forwarders D-9
  lists by line (`kit_wiring.py:211` among them); `howto/store-and-read.adoc:598`; `CHANGELOG.md` (`feat!` and
  the migration note); `tests/unit/tenancy/test_tenancy_bundle.py` (new). Test first: the bundle
  test red (no `invariants` keyword).

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.5a | a `Tenancy` built with `invariants=SessionInvariants(removals=x, dependent_records=d, dependence=l)` and `sessions=TenantSessionOptions(clock=c, listings=s, guards=g, on_commit=o, limits=m)`; a recording `open_session` | its keyword arguments equal the literal recorded in this task's first commit from the old constructor with the same eight keywords |
  | TC-2.5b | `Tenancy(..., clock=c)` | `TypeError` naming `clock` |
  | TC-2.5c | `invariants=SessionInvariants(keys=(k,))`, `k` not a key of the schema | `ValueError`, D-9's message |
  | TC-2.5f | `invariants=schema_invariants(view, limits)` (keys the schema's own, as the kit builds them) | accepted; the sessions check those keys |
  | TC-2.5d | a `Tenancy` with default invariants over a schema with a unique key | the session it opens checks that key (keys derived from the mapper) |
  | TC-2.5e | `from rdf_persistence import SessionInvariants, TenantSessionOptions` | both import; `SessionInvariants.__module__` is `...persistence.services.session_scope` |

  If task 2.2 measured the face over 300 (DEC-17, D-3's A-1), this task also makes
  `tenancy.records` public and drops its eight public delegates (D-3's A-1), their callers repointed (the builder
  lists them with `ast-grep`), the CHANGELOG migration note covering both, and the face leaves
  `CEILINGS`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.5g | (DEC-17 only) `tenancy.records.visible_tenants(principal)` | today's `tenancy.visible_tenants(principal)` result; `tenancy.visible_tenants` gone (`AttributeError`) |

  Accept: green; the face test changes only by `Tenancy.__init__`'s parameters (and DEC-17's
  `records`); `make docs-reference`
  regenerates `python-api.adoc`; GitNexus impacts to the owner (DEC-14).
  - [x] Todo (DD-4, decided by the owner, 2026-12-09, option (a); done, DD-6): the `Tenancy` face measures 461
    after task 2.2; DEC-17's eight delegates are about 35 lines, so 2.5 as written leaves it near
    425, not under 300. Why: A-1 assumed a face of 290 to 340. Decision: move the constructor's
    part-building into one function in a sibling wiring module beside `store_wiring.py`, with
    public imports unchanged, so the face reaches 300 with DEC-17's delegates dropped. 2.5 does
    this, not the move PR; its builder re-draws the D-9 row and lists the new module in the
    files above.
- [x] 2.6 Close the bundle PR (lead): as "Each stage ends", `feat!:`.

## 3. Stage 3: iris, schema, core, access (D-4, D-13). Waits: met on `43228c953`: B4 #849; B10 #854; B5 #886. Open: the refactors #914, #920, #921, #922, #923, #924, all merged before stage 3 starts (owner decision, 2026-12-09; design.md Context). In delivery on 2026-12-09 (D-14): `fix/reference-classes` edits `commit_state.py`, a qualifier site of task 3.3. Drift to re-draw at the start: the `access.py` face (D-4).

- [x] 3.1 The faces' test ([D-12](design.md#d-12)). Files: `tests/unit/iris/test_core_faces.py` (new): `Iris`, `AccessRules`,
  and the public functions of `schema_structure`, `schema`, `vocabulary`, `sparql`. Accept: green
  on `develop`.
- [x] 3.2 `iris.py` ([D-4](design.md#d-4), the iris rows), after 3.1. Files: the five modules (new); `iris.py`;
  importers of `IdSource`, `draw_id`, `check_iri_policy`, `effective_policy`, `policy_differences`,
  `iri_template_variables` (D-10); the patch target `test_iris_application_adversarial.py:250-353`;
  `public-surface.json` (`IdSource`); `iris._reserved` (`test_iris_policy.py:250`); `setup.cfg:21`;
  `.importlinter` `iris-parts`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.2a | `tests/unit/iris/`, `tests/feature/test_iri_policy.py` | green, expected values unchanged |
  | TC-3.2b | `iris.x = 1` on a built `Iris` | refused as today (`__setattr__` stays on the face) |
  | TC-3.2c | `make check-docs` (`reference.py --check`) | `Iris`' public members unchanged in `python-api.adoc` |

  Accept: the general accept line.
- [x] 3.3 `schema_structure.py`, `schema.py`, `vocabulary.py` ([D-4](design.md#d-4), their rows;
  [D-13](design.md#d-13)), after 3.1,
  in its own worktree with `make generate`. Files: the six modules (new); the three faces; the
  importers in the library, the generator and the tests (D-10; the readers' list, re-made with
  `ast-grep`); `checks/boundary.py`, `checks/hard.py`, `listing.py` import `AGGREGATE_ROOT` from
  `schema`; B10's `READING` (each new `schema_*` module the generator imports); `.importlinter`
  `schema-structure-parts`, `works-without-the-generate-extra` and its pin
  `test_technical_split.py:590`; `.github/workflows/generator.yaml:18-24`; the `v.<factory>`
  qualifiers (D-10, about twenty sites in `persistence/services/` and `migrations.py`, plus those
  #921 and #923 add; the `commit_state.py` qualifier edit follows D-8's size rule);
  `public-surface.json` (`service_view`). The manifests regenerated.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.3a | `make generate` then `rp-generate --check` | no stale input; the targets unchanged but their manifests' input lists |
  | TC-3.3b | B10's `test_library_interface` | green: every generator import of a `schema_*` part listed |
  | TC-3.3c | `tests/unit/schema/`, `tests/generator/` | green, expected values unchanged |

  Accept: the general accept line.
- [x] 3.4 `sparql.py`, `access.py` ([D-4](design.md#d-4), their rows), after 3.1, parallel to 3.2 and 3.3, in its
  own worktree with `make generate` (`sparql.py` is a manifest input after B10, D-13).
  Files: the four new modules (`sparql_patterns`, `sparql_check`, `caller_access`,
  `role_permissions`, as D-4's re-drawn `access.py` row names them) and B5's `policy_file.py`
  extended; the two faces (`access.py` about 290 lines, all 15 public methods kept; 4 become
  one-line delegates to `RolePermissions`: `defines`, `grantable`, `hidden_graphs` (to `hidden`),
  `prohibited_targets`); importers
  (D-10), no shim (DEC-4), each found by the builder's `ast-grep` and checked against this list:
  - `sparql_patterns` and `sparql_check` users, as D-4's sparql rows.
  - `load_role_definitions` moves to `policy_file`: 37 test files, 38 import statements, import it
    from `rdf_persistence.access.services.access` (36 files with one one-line import each, the
    multi-line one in `tests/unit/tenancy/test_iri_policy_tenancy.py:14`, and a second one-line
    import in `tests/unit/access/test_access_roles.py:104` beside its first at `:12`;
    `tests/scene.py`, `tests/toy_mcp.py` among them); the ones that import it from the root `rdf_persistence` do not change;
    `rdf_persistence/__init__.py:146-150` and `:322`; none in the generator.
  - `load_caller_access` moves to `caller_access`: `api/entrypoints/kit_collaboration.py:19`
    (a use at `:186`), `api/entrypoints/auth.py:16`, `tests/unit/tenancy/test_iri_policy_tenancy.py:14`,
    `tests/unit/access/test_access_loading.py:7`, `tests/integration/tenancy/test_access_loading.py:8`;
    `rdf_persistence/__init__.py:146-150` and `:321`.
  - `_access_mapper` becomes `access_mapper` in `caller_access`: `tests/migration_helpers.py:16`,
    `:57`; `tests/integration/store/test_migration_requests.py:21`, `:425`;
    `tests/feature/test_application_data.py:19`, `:314`; `tests/unit/tenancy/test_application_session.py:16`,
    `:399`, `:464`; `tests/unit/tenancy/test_migrate_dataset.py:13`, `:491`.
  - Private reaches that go: `AccessRules._iris` and `AccessRules._permits` move into
    `RolePermissions` (`rules._permissions._iris`, `rules._permissions._permits`):
    `tests/unit/api/test_iri_policy_wiring.py:87`, `:115`, `:116`, `:117`;
    `tests/unit/api/test_iri_policy_adversarial.py:368`, `:376`, `:377`, `:378`, `:379`.
  - `ACTIONS` stays on the face: `api/entrypoints/route_docs.py:32`,
    `tests/unit/api/test_allowed_actions_adversarial.py:11` unchanged.
  - Unchanged, by the delegates: `AccessRules.hidden_graphs` (`access/services/policy.py:248`,
    `tests/unit/access/test_access_hidden.py:37`, `test_session_find.py:236`),
    `AccessRules.prohibited_targets` (`access/services/guard.py:183`, `test_access_hidden.py:72`),
    `AccessRules` itself (`tests/unit/testkit/test_public_imports.py:36`, `rdf_persistence_generation/behaviour_documents.py:16`).
  - Stubs and patch targets: none (no subclass, `spec=`, `monkeypatch` or `patch` of
    `AccessRules` or of `access.services.access`; grepped on `aec6f2e76`, the builder re-greps).
  - `docs/modules/ROOT/pages/architecture/api.adoc:401` names `access.py` for `load_caller_access`
    (`caller_access.py`); the generated reference pages (`partials/reference/`) follow `make docs`.

  `LOADERS` unchanged (it lists `access` and `policy_file`, D-13); `READING` unchanged;
  `tests/fixtures/public-surface.json` (`:184`, `:185`: the value is the full dotted module, as
  `AccessPolicy`'s row: `rdf_persistence.access.services.caller_access` and
  `rdf_persistence.access.services.policy_file`); `.importlinter`: add the two contracts
  D-10 names (neither exists yet), `sparql-parts` (layers `sparql_patterns | sparql_check` over
  `sparql`, D-4) and `access-parts` (layers `rdf_persistence.access.services.access` over
  `rdf_persistence.access.services.role_permissions`; `caller_access` and `policy_file` are
  imported by no face, so they sit in no layer), and leave `collaboration-layers`' access row
  (`:306`, `rdf_persistence.access.services.access`) as it is, since the face keeps its path;
  `tests/unit/tooling/test_module_size.py`: the
  `access.py` `CEILINGS` entry (476) goes. Accept: the general accept line;
  `tests/unit/testkit/test_public_imports.py` green (`AccessRules` on the face); g4 green with the
  face at 300 lines or under, else the task stops and goes back to the planner (D-4, DEC-10).
  Before the brief: D-4's re-drawn `access.py` row, re-gated (D-14).
- [x] 3.5 Close stage 3 (lead): as "Each stage ends", plus `make generate` once on the stage branch.

## 4. Stage 4a: the commit-side rules (D-5, D-7). Waits: met on `43228c953`: B4 #849; B5 #886; B6 stages 2–3 #906, #916. Open: B14 stage 2 (`aggregates.py`; delivered on its branch `feat/robustness-at-run-time-2`, no PR yet; the stage waits for its merge). `fix/reference-classes` is merged (#1068): `write_guards.py` 461 → 535, `reference_collections.py` 562. The D-5 rows of both modules were re-drawn on `0ab9aa1f0` and re-gated (DD-10).

- [x] 4.1 The faces' test ([D-12](design.md#d-12)). Files: `tests/unit/collaboration/test_rule_faces.py` (new):
  `AggregateValidators`, `DeleteValidators`, `WriteTransformers`, `WriteGuards`,
  `ReferenceCollections`. Accept: green on `develop`.
- [x] 4.2 `aggregate_validators.py` ([D-5](design.md#d-5), its rows), after 4.1. Files: the five modules (new,
  `rule_types` among them); the face; `public-surface.json` (the rule types' module rows);
  `rdf_persistence/__init__.py` lazy map (`:342-345`) and its `TYPE_CHECKING` imports
  (`:178-185`: the four rule types, `aggregate_rules`, `delete_rules`); the library importers of D-5
  (`write_guards.py:19`, `kit.py:47`, `kit_wiring.py:38`, `kit_arguments.py:13`, `service.py:30`,
  `api/services/aggregates.py:18`, `testkit/reader_conformance.py:14`); the test importers of D-10 (the
  `find_checks` names from `find_checks`); `.importlinter` `collaboration-rule-parts`;
  `layout_table.py`. Accept: the general accept line.
- [x] 4.3 `write_guards.py`, `reference_collections.py` ([D-5](design.md#d-5), their rows), after 4.2 (the guards
  import `rule_runs`). Files: the five modules (new: `collection_guard`, `nesting_walk`,
  `collection_shape`, `collection_reads`, `collection_cascade`); the two faces (each keeps its
  part attributes: `WriteGuards._walk`, `._guard`; `ReferenceCollections._reads`, `._cascade`,
  `._session`, `._policy`, `._caller`, `._access`); the importers of `collection_classes`
  (`aggregate_routes.py:32`, `route_assembly.py:31`, `reach_queries.py:16`,
  `openapi_components.py:39`) and `schema/services/specificity.py:8` (a docstring naming
  `reference_collections.collection_class`);
  `test_collaboration_collections.py:643` (`_collections._require_room` becomes
  `_collections._cascade.require_room`, D-10), `test_collaboration_nesting_adversarial.py:12`
  (imports `walk_from` from `nesting_walk` and renames its 26 uses of `_walk_from`, no alias);
  `test_private_transaction_pieces.py:24`, `:29` (the `_require_match` and `_rely_on` entries name
  `collection_cascade.py`, where `delete_cascade` is); `ruff.toml:78` (the
  `reference_collections.py` entry stays, the face keeps its nine-argument constructor; lines for
  `collection_reads.py` and `collection_cascade.py` are added);
  the test importers of `collection_class`, `collection_classes`, `member_class_iris` from
  `reference_collections` (`tests/unit/api/test_most_specific_callers.py:16`,
  `tests/unit/collaboration/test_collection_class.py:11`, `test_write_guards.py:34`: now from
  `collection_shape`, no shim); `tests/unit/tooling/test_trusted_blocks.py:23` (the list names
  the module that calls `trusted`: `collection_reads`; `:25` stays, the face keeps
  `in_system_reach`); `tests/unit/tooling/test_module_size.py:34,36` (the two `CEILINGS` entries
  go); `tests/unit/layout_table.py:249,257` (rows for the five new modules);
  `tests/unit/package/test_theme_contracts.py:731-737` (the pinned `collaboration-rule-parts` list,
  to the composed order); `.importlinter`: `collaboration-rule-parts` (`:501`) gains the five new
  modules and `collection_check`, `collection_rules`, each part on a row below the lower of its
  importers (`lint-imports` is the check), and the `collaboration-layers` rows (`:313-321`) are
  updated the same way.
  `collection_check.py`, `collection_rules.py` and `HAND_WRITTEN` are not edited (D-10).

  | ID | Input | Expected |
  |---|---|---|
  | TC-4.3a | `test_aggregate_validators.py:794` (patch of `write_guards.root_types`) | green |
  | TC-4.3b | `tests/unit/collaboration/test_collaboration_collections.py`, `test_collaboration_nesting*.py`, `test_write_guards.py` | green, expected values unchanged |
  | TC-4.3c | the pin tests this task edits: `test_trusted_blocks.py`, `test_private_transaction_pieces.py`, `test_module_size.py`, the layout test, `test_theme_contracts.py` | green |

  Accept: the general accept line.
- [x] 4.4 Close the move PR (lead).
- [x] 4.5 The keyed registry ([D-7](design.md#d-7)), after 4.4 merges, its own PR. Tier unit.
  Files: `rule_keys.py` → `rule_registry.py` (`RuleKind`, `RuleRegistry`, `RootRuleRegistry`);
  the three registries as subtypes; the face test (`applies_to`, `model_class` added);
  `.importlinter` (`rule_registry` above `aggregate_reader`);
  `tests/unit/collaboration/test_rule_registry.py` (new). No call site changes. Test first:
  `RuleRegistry` red (no module).

  | ID | Input | Expected |
  |---|---|---|
  | TC-4.5a | each `RuleKind` over one mapping of three keys on an `is_a` chain | the selected rules and order equal the literal recorded in this task's first commit from today's classes |
  | TC-4.5b | a key naming a mixin, for each kind | `"<key>: a mixin"`, as today |
  | TC-4.5c | `WriteTransformers(...).select("Magazine")` (`test_write_transformers.py:98`, `:100`) | today's result; `mypy` green (no override with another signature) |
  | TC-4.5d | `tests/unit/collaboration/test_aggregate_validators.py`, `test_write_transformers.py`, `test_hidden_referrers.py` | green, expected values unchanged |
  | TC-4.5e | `make check-architecture` | green: `rule_registry` imports `aggregate_reader`, nothing above |

  Accept: green; GitNexus impacts to the owner (DEC-14).
- [x] 4.6 Close the registry PR (lead).

## 5. Stage 4b: collaboration and the bus (D-6, D-8). Waits: all met on `43228c953` (B4 #849; B5 #886; B6 stage 3 #916; B10 #854). Task 5.5 also waits for #914 (OQ-1 (a), owner 2026-12-09): met, #1060. In delivery on 2026-12-09 (D-14): `fix/reference-classes` edits `commit_state.py` and `transaction.py` (task 5.5, D-12). Drift re-drawn at the start on `ea2ce418a`: the `discussion.py` face (D-6), re-gated.

- [x] 5.1 The faces' test ([D-12](design.md#d-12)). Files: `tests/unit/collaboration/test_collaboration_faces.py` (new):
  `Workflows`, `Assignments`, `Discussion`, `Collaboration`, `MessageBus`, `load_workflow`,
  `command`. Accept: green on `develop`.
- [x] 5.2 `workflows.py`, `assignments.py` ([D-6](design.md#d-6), their rows), after 5.1. Files: the four modules
  (new: `workflow_states`, `workflow_guard`, `workflow_checks`, `assignee_release`); the two faces;
  `rdf_persistence/__init__.py` lazy map (`state_iri`, `state_name`, `:366-367`) and its
  `TYPE_CHECKING` import (`:202`); `test_lazy_exports.py:92-98` (`:98` reads `workflows.state_iri`);
  the importers of the five state functions, each import line split so the state functions come
  from `workflow_states` and the other names (`Workflows`, `load_workflow`) stay on `workflows`
  (`assignments.py:33`, `transitions.py:33`, `test_workflows.py:11`, and `state_iri` only:
  `test_kit_api_gaps.py:33`, `test_collaboration.py:23` (integration), `feature/test_messages.py:29`,
  `test_aggregate_validators_api.py:17`, `collaboration_data.py:21`, `test_aggregate_validators.py:36`,
  `test_collaboration_workflow_adversarial.py:34`, `test_write_guards.py:36`, `messagebus_helpers.py:19`);
  `test_collaboration_faces.py` (5.1's: the `workflows` module rows for the moved functions,
  `Object` and the six messages go; no re-export, D-1); `test_module_size.py:31,34` (the
  `assignments.py` and `workflows.py` `CEILINGS` entries go); `layout_table.py` (`created=` of
  `collaboration/services`: the four new modules); `public-surface.json` (`state_iri`,
  `state_name`: `workflow_states`); `.importlinter` `workflow-parts` (new, D-11: `workflows > workflow_guard | workflow_checks >
  workflow_states`) and `collaboration-layers` (each new module on a row of its own, D-11: the
  `workflows` module stays in its `|` row at `:335`; `workflow_guard | workflow_checks` share one
  row directly below that row, `workflow_states` the row below them, both above `access`, since
  `assignments` and `transitions` import `workflow_states`; `assignee_release` a row of its own
  directly below the `transitions | assignments | …` row, above `aggregate_activities`). Not edited:
  `test_private_transaction_pieces.py:58-64` (`release_unreadable` stays defined in
  `assignments.py`, its only caller `kit_collaboration.py:96`), `library_interface.LOADERS`, the
  generator's three imports (`behaviour_documents.py:19`, `statechart.py:14`), the importers of
  `Workflows` and `load_workflow`. `log` stays on the `assignments.py` face and is passed to
  `AssigneeRelease` (D-1.6).

  | ID | Input | Expected |
  |---|---|---|
  | TC-5.2a | the tests of `test_assignee_release_service.py` that call `warned` (`:157-158`, the release logged by `step`), and `test_collaboration_faces.py:200` (the `log` pin, 5.1's) | both green with no new assertion: the part logs through the injected `log`, whose name stays `rdf_persistence.collaboration.services.assignments` |
  | TC-5.2b | `test_private_transaction_pieces.py:58-64` | green: `release_unreadable` defined in `assignments.py`, called by the kit's collaboration part (`kit_collaboration.py:96`) |

  Accept: the general accept line.
- [x] 5.3 `discussion.py`, `collaboration.py`, `messagebus.py` ([D-6](design.md#d-6), their rows),
  after 5.1,
  parallel to 5.2. Files: the three modules (new: `comment_visibility`, `comment_checks`,
  `referrer_reads`, `bus_work`); the three faces; `Work`'s thirteen import lines, each moved to
  `bus_work` (`__init__.py:220` and twelve others: `testkit/messages.py:7`, `test_receive.py:20`,
  `test_core_enforcement.py:27`, `feature/test_messages.py:35`, `test_observability.py:23`,
  `test_protected_slots_write.py:21`, `test_checked_bus.py:20`, `test_messagebus_wiring.py:23`,
  `messagebus_helpers.py:23`, `test_messagebus.py:18`, `test_messagebus_adversarial.py:27`,
  `tests/unit/testkit/test_messages.py:9`, whose `_name` stays imported from `messagebus`) and lazy
  map (`__init__.py:371`); `test_discussion_visible.py:9` and `aggregate_activities.py:13`
  (`visible` at `:9` and `moment_of` at `:13` now come from `comment_visibility`); `test_referrer_location.py:51,62`
  (`Collaboration._listed` becomes `ReferrerReads.listed`; its two tests stay green as the pin of that part); `test_collaboration_faces.py` (5.1's:
  the `discussion` module rows `visible`, `moment_of` go; no re-export, D-1);
  `test_module_size.py:32,33,35-36` (the three `CEILINGS` entries go, and the comment at `:35`
  with the `messagebus.py` one); `layout_table.py`
  (`created=`: `comment_visibility`, `comment_checks`, `referrer_reads` under
  `collaboration/services`, `bus_work` under `messaging/services`); `public-surface.json` (`Work`:
  `bus_work`); `.importlinter` `bus-parts` (new), `collaboration-layers` (rows: `bus_work` between
  `messagebus` and `collaboration`; `referrer_reads` a row of its own directly below `collaboration` (above the `transitions | …` row);
  `comment_visibility | comment_checks` one `|` row directly below `discussion`'s row (`:335`),
  above `collection_cascade`: D-6's orders). Not edited: `binding.py`; `test_private_transaction_pieces.py:25`
  and `test_trusted_blocks.py:22,106,129` (`_join` and `_store` stay on the `discussion.py` face);
  the importers of `COMMENT` (`route_assembly.py:31`, `openapi_components.py:38`), `decode_typed`
  (`prefixes.py:20`) and `dependent_records` (about twenty, all stay). The route modules that pass
  `Collaboration.readable_referrers` keep a delegate. The `discussion.py` row is the one re-drawn on
  `ea2ce418a` (D-6's drift, D-14). Accept: the general accept line;
  `test_messagebus.py:461` green; each of the three faces at most 300 lines.
- [x] 5.4 Close the move PR (lead).
- [x] 5.5 The provenance home ([D-8](design.md#d-8)), after 5.4 merges, its own PR, in its own
  worktree with `make generate` (`iris/domain/layout.py` is a manifest input after B10). Tier
  unit. Files: `iris/domain/layout.py` (`URN_UUID`); `provenance/services/activity_ids.py`,
  `activity_reads.py` (new); `provenance.py`; `persistence/services/decoding.py`;
  `collaboration/services/aggregate_activities.py` (removed); `stored_triples.py:90`;
  `iris` part holding `_PROVISIONAL_PREFIX`; `discussion.py`, `messagebus.py`,
  `file_removal.py:53`, B4's `commit_state.py` (`placed_activity` `:283`; D-8's size rule); the
  importers of D-8
  (`tests/integration/store/test_activity_cost.py:26` among them);
  `layout_table.py`; `.importlinter` (`collaboration-layers` loses `aggregate_activities`);
  `tests/unit/provenance/test_activity_mint.py` (new). Test first: the mint-site test red, naming
  today's extra sites.

  | ID | Input | Expected |
  |---|---|---|
  | TC-5.5a | the mint-site test on the tree | pass after the change; before, on `43228c953`, it names the `uuid4` calls outside its table, `commit_state.py:291` and `provenance.py:36`, and the `urn:uuid:` literals `provenance.py:31`, `iris.py:106`, `stored_triples.py:90` |
  | TC-5.5b | a planted `uuid.uuid4()` in a collaboration module | fails naming module and line |
  | TC-5.5c | a planted `"urn:uuid:"` literal outside `layout.py` | fails naming it |
  | TC-5.5d | `make check-architecture` | green: provenance imports neither persistence nor collaboration |
  | TC-5.5e | `tests/unit/persistence/test_decode_activity.py`, `tests/unit/events/`, `tests/unit/messaging/` | green, expected values unchanged |
  | TC-5.5f | a commit serving a command with id `urn:uuid:` + U; a commit serving none, under the default policy | the first activity's IRI is `urn:uuid:` + U; the second's is the policy's activity template filled with a UUIDv4 in canonical form (the rp-messages scenario "ids are unchanged") |

  Accept: green; GitNexus impacts to the owner (DEC-14).
- [x] 5.6 Close the provenance PR (lead).

## 6. After the last stage

- [x] 6.1 Docs ([D-10](design.md#d-10)'s moved names; lead or a writer, after every stage merged): `architecture/index.adoc`,
  `data-flows.adoc`, `generation.adoc`, `howto/iri-policy.adoc`, `howto/prefix-registry.adoc`,
  `howto/store-and-read.adoc` name the module that now holds each symbol they cite; `:page-checked:`
  moved. Accept: `make check-docs` (checker); for each moved name of the CHANGELOG lists,
  `grep -rn "<old module path>.<name>\|<old file>.*<name>" docs/modules/` returns nothing (the
  checker runs it from the lists and reports each hit).
- [x] 6.2 (code part done; the issues and the consumer's owner stay open) ([D-12](design.md#d-12), guard and contracts) `test_module_size.py`'s `CEILINGS` holds no module of this change (the ADDED scenario
  "the size guard after the split"). Close issues #819 to #822 through the owner; tell the first
  consumer's owner the moved paths and the `Tenancy` break (D-12 of the repository; nothing sent
  without consent).

## Open issues

- [ ] **#863, a `catalogue` through `Tenancy`** (portfolio review, 2026-12-18): decide at task 2.5's
  start whether the bundle carries an optional `catalogue` on `Tenancy` and `open_schema_session`.
  Why: 2.5 already breaks `Tenancy`'s constructor (DEC-12), so the consumer changes that call
  once, not twice. The review's recommendation: carry it, default unchanged.
- [ ] **#1054, `tenancy.py`** (portfolio review, 2026-12-18): the same work as #820. After #1072
  the module is 461 lines (it was 1,047). Close #1054 with #820 when its ceiling leaves `CEILINGS`.
- [ ] **`themes-follow-features`**: shape it after stages 4a and 4b (DEC-6); its seed is in this PR.
- [ ] **`toolkit_records`**: `mint_iri` and `decode_typed` are shared by `discussion`,
  `transitions`, `prefixes`; a module of their own when the theme move settles their home.
- [ ] **`CommitRules` from `SessionInvariants`** (RISK-8): build B4's `CommitRules` from one
  `SessionInvariants`, so one type holds the four fields.
- [ ] **B14's shims at the old testkit paths**: removed in B14's next release; stage 1's maps
  name the new paths.
- [x] **B10's `__getattr__` shim in `schema_structure.py`**: removed in 0.35.0 by
  `consumer-upgrade-fixes` task 1.3 (D-4, #869).
- [x] **Re-draw the `access.py` row at stage 3's start** (planner, D-4's drift). Why: on
  `43228c953` the face keeps about 310 lines with every public body, over 300, and D-1's
  fallback does not apply; `collaboration-for-clients` and `fine-grained-access` still plan edits
  of `access.py`, so the row is drawn on the code stage 3 starts from, then re-gated (D-14).
  Re-drawn on `aec6f2e76`: D-1's rule holds, the face about 290; D-4 and task 3.4 carry it.
- [x] **Re-draw the `discussion.py` row at stage 4b's start** (planner, D-6's drift). Why:
  `model-extension` stage 1 added about 140 lines; with `comment_visibility` out the face keeps
  about 400; `model-extension` stages 2 and 3 and `collaboration-for-clients` still plan edits.
  Re-drawn on `ea2ce418a`: a `comment_checks` part (113 lines), the face about 296; D-1's rule
  and the ceiling hold, no `CEILINGS` fallback; D-6 and tasks 5.2 and 5.3 carry it.
- [x] **Re-draw the `write_guards.py` rows at stage 4a's start** (planner, D-5's drift). Why:
  `fix/reference-classes` grows the module 461 → 533 (+15.6 %, past D-14's line). Done, DD-10.
- [x] **OQ-1 for the owner** (design.md, Open Questions): does task 5.5 wait for #914? Answered
  (a) on 2026-12-09: it waits; met, #914 merged in #1060.
- [ ] **Stale `ALLOWED` rows in `tests/unit/package/test_removed_keywords_adversarial.py:60-61`**:
  they name `tenant_dump._Counted` and `_Budget`, which live in `tenant_archive.py` since B14
  DD-7. Why: the rows exempt nothing (private names are skipped anyway); remove them in a small
  fix outside a move PR (DEC-4).
- [ ] **Re-check the line numbers at each stage's start** (D-14). Why: the 2026-12-09 re-check
  updated the rows it touched; other `:NNN` references are still `e15eea4bd`'s.

## Roadmap

- [x] 0.1 · [x] 0.2 · stage 1 (#870): [x] 1.1 · [x] 1.2 ∥ [x] 1.3 · [x] 1.4 · stage 2: [x] 2.1 ·
  [x] 2.2 ∥ [x] 2.3 · [x] 2.4 · [ ] 2.5 · [ ] 2.6 · stage 3: [ ] 3.1 · [ ] 3.2 ∥ [ ] 3.3 ∥
  [ ] 3.4 · [ ] 3.5 · stage 4a: [ ] 4.1 · [ ] 4.2 · [ ] 4.3 · [ ] 4.4 · [x] 4.5 · [x] 4.6 ·
  stage 4b: [x] 5.1 · [x] 5.2 ∥ [x] 5.3 · [x] 5.4 · [ ] 5.5 · [ ] 5.6 · [ ] 6.1 · [ ] 6.2

The stages run in the order their waits clear (DEC-8), not in their numbers.

## Verification

Each ADDED or MODIFIED scenario of `specs/` maps to a test in `tests/audit/scenario-map.csv`;
`make check-all` green at each PR; the face tests unchanged but for D-7's added members, D-9's
constructor and DEC-17's `records` if taken; `openspec validate split-the-themes --strict` green.
