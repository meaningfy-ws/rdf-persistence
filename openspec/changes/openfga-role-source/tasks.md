> Derives from: EPIC `openfga-role-source` (`proposal.md`); design: `design.md`.

Impact lines: GitNexus, index of `develop` at `92a191876`, 2026-12-23. Every new test carries the
`rp-access` spec marker, then `make scenario-map`. New symbols have no impact line.

## 1. A role source can be plugged in behind the policy

Value: with any `RoleSource`, requests and grant writers honour it; without one nothing changes.

- [ ] 1.1 Add the port and the confirm function · D-1, D-3 · DEC-2 · small 60
  Files: `rdf_persistence/access/adapters/ports.py`, `rdf_persistence/access/services/role_source.py`, `tests/unit/access/test_role_source.py`
  Steps: write the INV-1 and INV-3 property test with an in-memory fake source; add the Protocol and `confirmed`.
  Done when: the property holds and no call is made for a caller with no grant.
- [ ] 1.2 Carry the source on the rules and the policy · D-2 · DEC-3 · small 30
  Files: `rdf_persistence/access/services/access.py`, `rdf_persistence/access/services/policy.py`, `tests/unit/access/test_role_source.py`
  Impact: `AccessRules.with_iris` LOW (2 direct).
  Steps: test that `with_role_source` declares the role names and survives `with_iris` and `with_slot_rules`; implement.
  Done when: the test passes and a policy without a source reports `None`.
- [ ] 1.3 Confirm grants in the request check · D-3 · DEC-5 · small 30
  Files: `rdf_persistence/api/entrypoints/auth.py`, `rdf_persistence/core/domain/exceptions.py`, `tests/unit/api/test_role_source_gate.py`
  Impact: `Gate.check` CRITICAL (7 direct, 6 at depth 2: create, replace, move, delete aggregate over MCP, GraphQL `answer`, `permitted`). Accepted as RISK-1; goes to the developer in the closing round.
  Steps: test the source-holds-more, grant-removed and source-fails scenarios over HTTP with the fake; add `RoleSourceUnavailable(StoreUnavailable)`; call `confirmed` in `check`.
  Keep: `load_caller_access` unchanged.
  Done when: the three scenarios pass, a failing source answers 503.
- [ ] 1.4 Confirm grants of another principal in collaboration · D-3 · DEC-2 · small 20
  Files: `rdf_persistence/api/entrypoints/kit_collaboration.py`, `tests/unit/api/test_role_source_gate.py`
  Steps: test that assigning a principal the source does not confirm is refused as for one with no grant; wrap `access_of`.
  Done when: the test passes.
- [ ] 1.5 Sync a tenant's grants from the access records · D-4 · DEC-1, DEC-4 · small 70
  Files: `rdf_persistence/tenancy/services/access_records.py`, `tests/unit/tenancy/test_role_sync.py`
  Impact: `AccessRecords.set_grants` UNKNOWN (receivers untyped); text search: `KitCollaboration.set_grants`, `Tenancy.set_grants`.
  Steps: tests for `set_grants` (INV-2), a failing sync, a moved version, an undefined role; add `sync_roles`, `drop_roles`, `sync_all_roles`; call from `set_grants`.
  Done when: the tests pass and no sync failure reaches the caller.
- [ ] 1.6 Sync on tenant create, restore and delete · D-4 · DEC-4 · small 15
  Files: `rdf_persistence/tenancy/services/tenant_lifecycle.py`, `rdf_persistence/tenancy/services/tenant_restore.py`, `tests/unit/tenancy/test_role_sync.py`
  Impact: `finish_deletion` LOW (1 direct: `delete`; text search adds `Tenancy.finish_deletion`, the sweep); `create` UNKNOWN (text search: `Tenancy.create_tenant`); `restore` UNKNOWN (text search: `Tenancy.restore`).
  Steps: one INV-2 test per path; add the calls after the record write or removal.
  Done when: the three tests pass, with a failing source each write still succeeds.
- [ ] 1.7 Sync every tenant at start-up · D-4 · DEC-1 · small 10
  Files: `rdf_persistence/api/entrypoints/service_startup.py`, `tests/unit/api/test_role_source_gate.py`
  Impact: `_run_at_startup` LOW (1 direct).
  Steps: test the switched-on-over-existing-tenants and source-down-at-start-up cases; call `sync_all_roles` after `migrate_tenants`.
  Done when: both tests pass.
- [ ] 1.8 Register the pages this change owes · small 0
  Files: `docs/pages-owed.toml`
  Steps: add rows (`path`, `gap`, `nav`, `change`) for the pages of 2.6 and 2.7 that have none; take `nav` from `nav.adoc`; a path another change already registers is left.
  Done when: `make check-docs` passes.

## 2. An adopter can switch OpenFGA on

Value: the toy service decides the same with OpenFGA confirming roles.

- [ ] 2.1 Spike OpenFGA and record the facts · D-5 · RISK-2
  Files: `openspec/changes/openfga-role-source/evidence/openfga-spike.md` (throwaway code in `temp/`)
  Steps: against a real server answer: image digest and SDK version; batch check signature and limits; higher consistency; relation name and id rules; write limit and duplicate behaviour; finding stores by name; writing and pinning a model.
  Done when: each question has an observed answer; D-5 is corrected where an answer differs.
- [ ] 2.2 Add the OpenFGA settings · D-5 · small 25
  Files: `rdf_persistence/model/technical/access/rp_access_settings.yaml`, `rdf_persistence/model/technical/api/rp_api_settings.yaml`, `tests/unit/api/test_openfga_settings.py`
  Steps: test the defaults and that the token is not printed; add the class and the group; `make generate` in the builder's own worktree.
  Done when: the test and `make check-generation` pass.
- [ ] 2.3 Add the extra and the test container · D-5 · small 30
  Files: `pyproject.toml`, `rdf_persistence/testkit/containers/compose.yaml`, `rdf_persistence/testkit/containers/fixtures.py`
  Steps: extra `openfga` (also in `testkit`), pinned `openfga-sdk`; service pinned by digest; fixture `openfga` on the `redis` pattern.
  Done when: a fixture-using smoke test reaches the server.
- [ ] 2.4 Implement the adapter · D-5 · DEC-2, DEC-5
  Files: `rdf_persistence/access/adapters/openfga.py`, `tests/integration/access/test_openfga.py`
  Steps: tests for sync (add, remove, replay, concurrent), confirm, drop, unreachable, missing store, a role name it cannot name; implement.
  Done when: the tests pass under `make test-containers` and `make check-architecture` passes.
- [ ] 2.5 Prove the service under OpenFGA · D-5 · DEC-2 · small 0
  Files: `tests/integration/access/test_openfga_parity.py`, `tests/integration/api/test_openfga_service.py`
  Steps: every cell of `tests/unit/access/test_access_matrix.py` under both sources; over HTTP: grant removed and added, new tenant's creator, start-up backfill, OpenFGA stopped → 503.
  Done when: all pass.
- [ ] 2.6 Document switching OpenFGA on · RISK-5, RISK-6
  Files: `docs/modules/ROOT/pages/howto/access.adoc`
  Steps: wiring example, settings, behaviour on failure and its repair, the limits of RISK-5 and RISK-6; also that a frozen slot freezes its link, not the content of a part whose class has no rule.
  Done when: `make check-docs` passes and `:page-checked:` is moved.
- [ ] 2.7 Update the architecture record · DEC-1 to DEC-5
  Files: `docs/modules/ROOT/pages/architecture/access-control.adoc`, `docs/modules/ROOT/pages/adr/adr-009-access-engine.adoc`, `docs/modules/ROOT/pages/questions.adoc`
  Steps: replace "deferred" and "not built" with what is built; `rg -i openfga docs/modules` leaves no stale claim; `make docs-reference` if the reference changed.
  Done when: `make check-docs` passes.

## Roadmap

- [ ] 1.1 · [ ] 1.2 · [ ] 1.3 · [ ] 1.4 · [ ] 1.5 · [ ] 1.6 · [ ] 1.7 · [ ] 1.8
- [ ] 2.1 · [ ] 2.2 · [ ] 2.3 · [ ] 2.4 · [ ] 2.5 · [ ] 2.6 · [ ] 2.7

## Verification

`openspec validate openfga-role-source --strict`, `make check-all`, `make test-containers`, clarity
gate ≥ 9/10.
