> Derives from: EPIC `openfga-role-source` (`proposal.md`); design: `design.md`.

**Do not start: delivery waits for a consumer's request** (DEC-6).

Impact lines: GitNexus, index of `develop` at `92a191876`, 2026-12-23. Every new test file carries
the `rp-access` spec marker, then `make scenario-map`. New symbols have no impact line.

A test that proves a scenario of the delta names it in its marker (`spec("rp-access",
"<requirement>", "<scenario>")`): *holds more* in 1.4; *a grant change counts* and *a write while
unreachable* in 1.6, the latter also in 1.7; *switched on over existing tenants* in 1.8;
*unreachable* in 1.4 and 2.7; *the permission matrix* in 2.7.

## 1. A role source can be plugged in behind the policy

Value: with any `RoleSource`, requests and grant writers honour it; without one nothing changes.

- [ ] 1.1 Add the port, its error and an in-memory fake · D-1 · DEC-5 · small 40
  Files: `rdf_persistence/access/adapters/ports.py`, `rdf_persistence/core/domain/exceptions.py`, `tests/unit/access/fake_role_source.py`
  Steps: add `RoleSource` and `RoleSourceUnavailable(StoreUnavailable)`; a fake that holds tuples in a dict and can be told to fail.
  Done when: `make lint` and `make check-architecture` pass.
- [ ] 1.2 Confirm a caller's grants · D-3 · DEC-2 · small 40
  Files: `rdf_persistence/access/services/role_source.py`, `tests/unit/access/test_role_source.py`
  Steps: write the INV-1 and INV-3 property and the cases role grant, direct action, no grant; implement `confirmed`.
  Done when: the tests pass and no call is made without a grant.
- [ ] 1.3 Carry the source on the rules and the policy · D-2 · DEC-3 · small 30
  Files: `rdf_persistence/access/services/access.py`, `rdf_persistence/access/services/policy.py`, `tests/unit/access/test_role_source.py`
  Impact: `AccessRules.with_iris` LOW (2 direct).
  Steps: test that the source of `with_role_source` survives `with_iris` and `with_slot_rules`; implement.
  Done when: the test passes and a policy without a source reports `None`.
- [ ] 1.4 Confirm grants in the request check · D-3 · DEC-5 · small 10
  Files: `rdf_persistence/api/entrypoints/auth.py`, `tests/unit/api/test_role_source_gate.py`
  Impact: `Gate.check` CRITICAL (7 direct, 6 at depth 2: create, replace, move, delete aggregate over MCP, GraphQL `answer`, `permitted`). RISK-1, accepted by the owner.
  Steps: over HTTP with the fake: source holds more, grant removed, source fails (503), source fails at an event stream refresh; call `confirmed` in `check`.
  Keep: `load_caller_access` unchanged.
  Done when: the tests pass.
- [ ] 1.5 Confirm grants of another principal in collaboration · D-3 · DEC-2 · small 15
  Files: `rdf_persistence/api/entrypoints/kit_collaboration.py`, `tests/unit/api/test_role_source_gate.py`
  Impact: `KitCollaboration._collaboration` CRITICAL by processes (1 direct caller, 14 collaboration routes); additive, RISK-1.
  Steps: test that assigning a principal the source does not confirm is refused as for one with no grant; wrap `access_of`.
  Done when: the test passes.
- [ ] 1.6 Sync a tenant's grants from the access records · D-4 · DEC-1, DEC-4 · small 70
  Files: `rdf_persistence/tenancy/services/access_records.py`, `tests/unit/tenancy/test_role_sync.py`
  Impact: `AccessRecords.set_grants` UNKNOWN (receivers untyped); text search: `KitCollaboration.set_grants`, `Tenancy.set_grants`.
  Steps: tests for no role source (nothing read or logged), `set_grants` (INV-2), an unreachable source (False, one attempt), a refused write (True, logged), a refused write then success, a version that keeps moving, no record; a start-up pass that stops at an unreachable source and goes past a refused tenant; add `sync_roles`, `drop_roles`, `sync_all_roles` as D-4; call from `set_grants`.
  Done when: the tests pass and no sync failure reaches the caller.
- [ ] 1.7 Sync on tenant create, restore and delete · D-4 · DEC-4 · small 15
  Files: `rdf_persistence/tenancy/services/tenant_lifecycle.py`, `rdf_persistence/tenancy/services/tenant_restore.py`, `tests/unit/tenancy/test_role_sync.py`
  Impact: `finish_deletion` LOW (1 direct: `delete`; text search adds `Tenancy.finish_deletion`, the sweep); `create` UNKNOWN (text search: `Tenancy.create_tenant`); `restore` UNKNOWN (text search: `Tenancy.restore`).
  Steps: one INV-2 test per path; add the calls after the record write or removal.
  Done when: the tests pass, and with a failing source each write still succeeds.
- [ ] 1.8 Sync every tenant at start-up · D-4 · DEC-1 · small 5
  Files: `rdf_persistence/api/entrypoints/service_startup.py`, `tests/unit/api/test_role_source_gate.py`
  Impact: `_run_at_startup` LOW (1 direct).
  Steps: test the switched-on-over-existing-tenants and source-down-at-start-up cases; call `sync_all_roles` after `migrate_tenants`.
  Done when: both tests pass.
- [ ] 1.9 Register the pages this change owes · DEC-1 · small 0
  Files: `docs/pages-owed.toml`
  Steps: add rows (`path`, `gap`, `nav`, `change`) for the pages of 2.8 to 2.10 that have none; take `nav` from `nav.adoc`; leave a path another change registers.
  Done when: `make check-docs` passes.

## 2. An adopter can switch OpenFGA on

Value: the toy service decides the same with OpenFGA confirming roles.

- [ ] 2.1 Spike OpenFGA and record the facts · D-5 · RISK-2
  Files: `openspec/changes/openfga-role-source/evidence/openfga-spike.md` (throwaway code in `temp/`)
  Steps: against a real server answer: image digest and SDK version; batch check signature and cap; higher consistency; store name and id rules; write limit and conflict behaviour; reading all tuples; finding stores by name and whether their ids are ordered by creation time; writing the model; a check with no model id; how the SDK tells unreachable, timeout and server errors from a refused or conflicting write and an unknown store; its retry defaults (turned off if they stretch one `timeout`); the health endpoint.
  Done when: each question has an observed answer; D-5 is corrected where an answer differs.
- [ ] 2.2 Add the OpenFGA settings · D-5 · small 30
  Files: `rdf_persistence/model/technical/access/rp_access_settings.yaml`, `rdf_persistence/model/technical/api/rp_api_settings.yaml`, `tests/unit/api/test_openfga_settings.py`
  Steps: test the defaults of D-5 and that the token is not printed; add the class and the group; `make generate` in the builder's own worktree.
  Done when: the test and `make check-generation` pass.
- [ ] 2.3 Add the test container · D-5 · small 30
  Files: `rdf_persistence/testkit/containers/compose.yaml`, `rdf_persistence/testkit/containers/fixtures.py`, `rdf_persistence/testkit/markers.py`
  Steps: service pinned by digest; fixture `openfga` and its marker on the `redis` pattern, ready when its HTTP health check answers.
  Done when: `docker compose up openfga` answers the health check and `make lint` passes.
- [ ] 2.4 Adapter: stores, model and sync · D-5 · DEC-1
  Files: `pyproject.toml`, `rdf_persistence/access/adapters/openfga.py`, `tests/integration/adapters/test_openfga.py`
  Steps: extra `openfga` (also in `testkit`) with `openfga-sdk` pinned; tests for add, remove, replay, two instances creating and syncing one tenant at once, two prefixes, drop, no url; implement the constructor, `sync`, `drop`, `aclose`.
  Done when: the tests pass under `make test-containers`.
- [ ] 2.5 Adapter: confirm and unavailability · D-5 · DEC-2, DEC-5
  Files: `rdf_persistence/access/adapters/openfga.py`, `tests/integration/adapters/test_openfga.py`
  Steps: tests for more grants than one batch, a second instance that never synced, a missing store, an unreachable and a hanging server; implement `confirmed`.
  Done when: the tests pass and `make check-architecture` passes.
- [ ] 2.6 Let the toy service switch it on · D-2 · DEC-3 · small 25
  Files: `rdf_persistence/__init__.py`, `examples/toy-library/app.py`, `examples/toy-library/pyproject.toml`, `examples/toy-library/uv.lock` (generated)
  Steps: export `load_policy` and `RoleSourceUnavailable`; give the example the `settings` and `openfga` extras; only when `RP_OPENFGA__URL` is in the environment it imports and calls `settings_from_env(ToolkitSettings)`, builds the policy with `OpenFgaRoleSource` from `rdf_persistence.access.adapters.openfga` and closes it in the app's lifespan; unset, it passes the roles file as today; `make docs-reference`.
  Done when: the example's existing tests pass with the variable unset and `make check-docs` passes; reading through OpenFGA is proved by 2.7.
- [ ] 2.7 Prove the service under OpenFGA · D-5 · DEC-2 · small 0
  Files: `tests/integration/api/test_openfga_parity.py`, `tests/integration/api/test_openfga_service.py`
  Steps: every cell of `tests/unit/access/test_access_matrix.py` under both sources; over HTTP, the toy service with `RP_OPENFGA__URL` set reads a book: grant removed and added, new tenant's creator, start-up backfill, OpenFGA stopped → 503.
  Done when: all pass.
- [ ] 2.8 Document switching OpenFGA on · D-5 · RISK-5, RISK-6
  Files: `docs/modules/ROOT/pages/howto/access.adoc`
  Steps: wiring, settings, one prefix per deployment, behaviour on failure and its repair, the limits of RISK-5 and RISK-6; also that a frozen slot freezes its link, not the content of a part whose class has no rule.
  Done when: `make check-docs` passes and `:page-checked:` is moved.
- [ ] 2.9 Update the access architecture and its ADR · DEC-1, DEC-2
  Files: `docs/modules/ROOT/pages/architecture/access-control.adoc`, `docs/modules/ROOT/pages/adr/adr-009-access-engine.adoc`, `docs/modules/ROOT/pages/adr/index.adoc`
  Steps: replace "deferred" and "not built" with what is built.
  Done when: `make check-docs` passes.
- [ ] 2.10 Update the remaining mentions · DEC-1, DEC-6
  Files: `docs/modules/ROOT/pages/questions.adoc`, `docs/modules/ROOT/pages/architecture/index.adoc`, `docs/modules/ROOT/pages/architecture/open-decisions.adoc`
  Steps: `rg -i openfga docs/modules` and correct each stale claim; a page with none is left.
  Done when: no stale claim is left and `make check-docs` passes.

## Roadmap

- [ ] 1.1 · [ ] 1.2 · [ ] 1.3 · [ ] 1.4 · [ ] 1.5 · [ ] 1.6 · [ ] 1.7 · [ ] 1.8 · [ ] 1.9
- [ ] 2.1 · [ ] 2.2 · [ ] 2.3 · [ ] 2.4 · [ ] 2.5 · [ ] 2.6 · [ ] 2.7 · [ ] 2.8 · [ ] 2.9 · [ ] 2.10

## Verification

`openspec validate openfga-role-source --strict`, `make check-all`, `make test-containers`, `make
check-map CHANGE=openfga-role-source`; clarity gate as logged in `evidence/clarity-gate.md`.
