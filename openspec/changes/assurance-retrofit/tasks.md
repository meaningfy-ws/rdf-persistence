> Derives from: [`proposal.md`](proposal.md) (EPIC `assurance-retrofit`), DEC-1 to DEC-16.

Generated files (`uv.lock`, `tests/audit/scenario-map.csv`) do not count against a task's three
files; a task that adds a `spec` marker runs `make scenario-map`. No task edits a generator input.
`impact` lines come from an index 606 commits behind HEAD.

## 1. Tier and the commit invariant

- [x] 1.1 Declare the tier with its two overrides · DEC-1 · DEC-10 · small 0
  Files: `quality-profile.toml`
  Steps: `archetype = "library"`, `tier = "critical"`; override `contracts` to `advisory` (reason:
  until this change's contracts land) and `port-contract-tests` to `off` (reason: the check reads
  `abc.ABC` ports only, ours are Protocols; a local test replaces it), each with its `decision`.
  Done when: `python3 -I -c "import tomllib; tomllib.load(open('quality-profile.toml','rb'))"` passes.
- [x] 1.2 Add `icontract` as a runtime dependency · DEC-3 · small 1
  Files: `pyproject.toml`
  Steps: add `icontract==2.7.3` to `dependencies`; the lead runs `uv sync`.
  Done when: `make check-architecture check-quality` pass.
- [x] 1.3 Require of each collected change the guard of the version read · INV-1 · DEC-11 · small 20
  Files: `rdf_persistence/persistence/services/commit_state.py`, `tests/unit/persistence/test_inv_1_commit.py`
  Steps: test first: `Ledger.collect` with a guard of another version raises `ViolationError`
  naming INV-1; then move the body to `_keep` and add the precondition on `collect` (DEC-15).
  Keep: every existing commit test.
  Impact: `Ledger.collect` LOW, 2 direct (`collect_write`, `Transaction._collect_removal`).
  Done when: the test passes and `uv run pytest tests/unit/persistence` is green.
- [x] 1.4 Prove that a batch with a stale or taken root changes nothing · INV-1 · DEC-4 · small 0
  Files: `tests/unit/persistence/test_inv_1_commit.py`
  Steps: a property over batches of add, replace and remove on `FakeStore` with at most one stale
  or taken root (`Conflict`, store unchanged; with none, all applied); a test that changes a
  cascaded part between discovery and commit (`hold_write`).
  Done when: both tests fail while `request_text` joins no guard (the collect condition does not
  see that) and pass once restored.

## 2. The access invariants

- [x] 2.1 Ensure denial wins and nothing unpermitted passes `require` · INV-2 · DEC-12 · small 35
  Files: `rdf_persistence/access/services/access.py`, `tests/unit/access/test_inv_2_denial.py`
  Steps: test first: a property over drawn grants, prohibitions and global roles; then two
  postconditions on `require`, its body moved to `_require` (DEC-15).
  Impact: `AccessRules.require` HIGH, 2 direct, 42 in all, 22 untyped call sites not counted;
  flows `transition`, `comment`, `delete_cascade`, list and guard.
  Done when: with the prohibition raise removed the test fails naming INV-2.
- [x] 2.2 Ensure the same of application data and tenant creation · INV-2 · DEC-11 · DEC-15 · small 25
  Files: `rdf_persistence/access/services/access.py`, `tests/unit/access/test_inv_2_denial.py`
  Steps: test first; postconditions on `require_application` and `require_tenant_creation`,
  bodies moved as in 2.1.
  Impact: `require_application` LOW, 1 direct, 8 in all; `require_tenant_creation` LOW.
  Done when: each test fails with its raise removed.
- [x] 2.3 Ensure an agent passes a decision only when the policy lists it · INV-3 · DEC-12 · small 35
  Files: `rdf_persistence/access/services/policy.py`,
  `rdf_persistence/access/services/agent_ceilings.py`, `tests/unit/access/test_inv_3_agent.py`
  Steps: test first: a property over drawn ceilings, users and actions; add
  `AgentCeilings.ceiling_of`; then the postcondition on `decide`, `decide_verb` and
  `decide_application`, and its `modify` form on `decide_tenant_creation`, bodies moved (DEC-15);
  on `decide_verb` also INV-2's `_no_prohibition_applies`, with a test that a move whose action
  is prohibited is refused (it fails with `decide_verb`'s `prohibits` raise removed).
  Impact: `decide` CRITICAL, 14 direct, 60 in all; `decide_verb` LOW, 2; `decide_application`
  LOW, 3; `decide_tenant_creation` LOW, 1.
  Done when: with `within_ceiling` removed from the body of `decide` the test fails naming INV-3.
- [x] 2.4 Prove that assigning, taking and dropping obey both invariants · INV-2 · INV-3 · DEC-11 · small 0
  Files: `tests/unit/access/test_inv_3_agent.py`
  Steps: through `assign` and `change_self`: an unlisted agent and a read-only ceiling over a user
  who may do it, and a user with `modify` prohibited.
  Done when: the test fails with `within_ceiling` removed from `_require_authority`, and with the
  `prohibits` raise removed from the verb (`collaboration/services/assignments.py`).

## 3. The restore invariant

- [x] 3.1 Ensure a moved dump holds only the new tenant's graphs · INV-4 · DEC-11 · small 20
  Files: `rdf_persistence/tenancy/services/tenant_restore.py`, `tests/unit/tenancy/test_inv_4_restore.py`
  Steps: test first: a property over dumps with drawn graphs (default graph included): refused
  with `InvalidBody`, or every graph minted; then the postcondition on `_moved`.
  Impact: `_moved` UNKNOWN (one caller by text search: `restore`, through a worker thread).
  Done when: with the `check_graphs` call removed the test fails naming INV-4.
- [x] 3.2 Prove that a failed restore leaves no tenant · INV-4 · DEC-9 · small 0
  Files: `tests/unit/tenancy/test_inv_4_restore.py`
  Steps: fail `create_dataset`, `create_bucket`, `import_quads`, `put`, both list calls and the
  record write in turn on the fakes; no access record, and before the record write no database.
  Done when: the test fails with the cleanup `drop_made` removed.

## 4. Ports and the test profile

- [x] 4.1 Add the scoped-read cases to the store suite · DEC-4 · small 40
  Files: `rdf_persistence/testkit/store_conformance.py`, `rdf_persistence/testkit/fake_store.py`
  Steps: cases for empty `graphs`, only the named graphs read, and `QueryRefused` past
  `max_bytes`; change the fake only where a case fails on it.
  Impact: additive entries of `CASES`; run by the fake (unit), Fuseki and Oxigraph (integration).
  Done when: `uv run pytest tests/unit/testkit/test_fake_store.py` and `make test-containers` pass.
- [x] 4.2 Test that every implementation of a port runs its suite · DEC-10 · small 0
  Files: `tests/unit/testkit/test_suite_coverage.py`
  Steps: the table and the exclusions of the design; discovery by public method names; for each
  row, the named module's AST names the class, imports the suite and either calls its runner or
  parametrizes over its cases.
  Done when: the test fails with any one row removed, and with a row pointing at a module that
  does not run the suite.
- [x] 4.3 Register the `tester` Hypothesis profile · DEC-4 · small 0
  Files: `tests/conftest.py`
  Steps: `tester`: `max_examples=1000`, no deadline, the same suppressed health checks.
  Done when: `HYPOTHESIS_PROFILE=tester uv run pytest tests/unit/persistence/test_inv_1_commit.py
  tests/unit/access/test_inv_2_denial.py tests/unit/access/test_inv_3_agent.py
  tests/unit/tenancy/test_inv_4_restore.py` passes.

- [x] 4.4 Add the streamed blob cases to the file-store suite · DEC-4 · small 25
  Files: `rdf_persistence/testkit/file_store_conformance.py`
  Steps: `write_from` then `read_into` gives the same bytes; `read_into` of a missing blob is
  `NotFound`.
  Impact: additive entries of `CASES`; run by the fake (unit) and S3 (integration).
  Done when: `uv run pytest tests/unit/testkit/test_fake_file_store.py` and `make test-containers`
  pass.

## 5. Mutation

- [x] 5.1 Widen the mutation selection to the three service layers · DEC-5 · small 10
  Files: `setup.cfg`, `Makefile`, `docs/modules/ROOT/pages/develop/index.adoc`
  Steps: add the three folders and their unit tests; correct the target's help and the docs row
  and move the page's `:page-checked:`.
  Done when: `uv run mutmut run` finishes and reports counts; `make check-docs` passes.
- [x] 5.2 Try `fermut` on the changed lines and choose · DEC-8 · small 0
  Files: `openspec/changes/assurance-retrofit/evidence/fermut-trial.md`
  Steps: `uv run --with fermut==0.10.0 fermut run --no-cache --no-history --no-coverage --no-fail
  rdf_persistence/access --tests tests/unit/access --diff-only <merge base>`; `mutmut` on the same
  functions; record counts, both survivor lists and the verdict by the design's rule.
  Done when: the file names the tool chosen, both mutant counts and both survivor lists.
- [x] 5.3 Only if 5.2 chooses `fermut`: add the changed-lines run · DEC-8 · small 0 · not chosen
  Files: `tests/mutate_changed.py`, `Makefile`
  Steps: copy `assets/templates/tests/mutate_changed.py` of the `project-setup` skill
  (`meaningfy-building` 5.1.0 plugin), set `<<PACKAGE>>` to `rdf_persistence`, run it against `tests/changed.py`'s helpers, with
  the `ci` Hypothesis profile; `make mutate-changed BASE= HEAD=`, in no gate. Otherwise tick with
  "not chosen".
  Done when: the target prints survivors and counts, or the task records "not chosen".
- [x] 5.4 Kill or list every survivor of the access services · DEC-5 · small 0
  Files: `tests/unit/access/test_access_mutants.py`, `tests/audit/equivalent-mutants.md`
  Done when: each survivor of `uv run mutmut run "rdf_persistence.access.services.*"` has a test
  that kills it or a line there saying why none should.
- [ ] 5.5 Kill or list every survivor of the persistence services · DEC-5 · small 0
  Files: `tests/unit/persistence/test_persistence_mutants.py`, `tests/audit/equivalent-mutants.md`
  Done when: the same for `rdf_persistence.persistence.*`.
- [x] 5.6 Kill or list every survivor of the tenancy services · DEC-5 · small 0
  Files: `tests/unit/tenancy/test_tenancy_mutants.py`, `tests/audit/equivalent-mutants.md`
  Done when: the same for `rdf_persistence.tenancy.*`.
- [x] 5.7 Remove the `contracts` override and run the demo · DEC-1 · small 0
  Files: `quality-profile.toml`, `openspec/changes/assurance-retrofit/evidence/demo.md`
  Steps: delete the override; on a scratch branch remove the denial-wins raise, run the INV-2
  test, record the failure; delete the branch.
  Done when: `demo.md` holds the failure naming INV-2.

## Roadmap

One stage, one pull request into `develop`, in order 1 to 5. Stage 1 holds the dependency every
later contract needs. Stage 5 is the riskiest (RISK-3) and merges with no other.

## Verification

Per task the narrow and task gates of `AGENTS.md`; per stage `make check-all` once, and
`make test-containers` for stage 4. `openspec validate assurance-retrofit --strict`.
