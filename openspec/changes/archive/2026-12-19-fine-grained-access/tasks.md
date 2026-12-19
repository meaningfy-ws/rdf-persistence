> Derives from: EPIC `fine-grained-access` (proposal.md), re-shaped 2026-12-05 onto backlog B5 (`enforcement-in-the-core`). Decisions: DEC-1 to DEC-12 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-9 ([design.md#decisions](design.md#decisions)). Owner's answers: [inputs/qa-2026-12-05.md](inputs/qa-2026-12-05.md); the rest the lead's choices, overrulable. Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (the edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Commit body
`Refs: fine-grained-access <task> <D-n>`. Builders never commit, never run by hand
`make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or `pytest
--testmon`; wait for a long command through its completion notice, never `tail --pid`, `tail -f …
| grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or `uv sync` in a
shared worktree. Three stages, one PR each (LARGE); review set per `epic-delivery` and P-0005, with
the security lens reading [D-4's table](design.md#d-4) and [D-6](design.md#d-6) against the code at
stages 1 and 2.

**`rp-manifest.json` inputs.** Task 1.1 edits `rdf_persistence/model/rp_access.yaml`; task 3.3 edits
`rdf_persistence/model/technical/api/rp_api_settings.yaml`. Each builder works in its own worktree
and runs `make generate` there after each edit; the regenerated code goes into its commit. Task 2.2
edits `rp_persistence_services.yaml` (`CommitChange.triples`, design.md DD-8) the same way. No
other task edits an input.

**Stage rule (security first).** No stage leaves a surface less guarded: every existing access test
(`tests/unit/access/`, `tests/unit/api/`, the feature files on grants and hidden aggregates,
`tests/e2e/test_library_policy.py`, the 90-cell `test_access_matrix.py`) stays green with its
assertions unchanged at the end of each stage. A test that turns red is a finding for the lead,
never an assertion to edit.

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): every new test gets
its row; each ADDED scenario of `specs/` is named by at least one row. Builders list their new test
ids; the lead adds the rows at each stage's close.

**Tests moved or rewritten.** None. `test_access_matrix.py` stays as it is (unit lane, the record
source); 3.5 adds an integration test that runs the same 90 cells with the OpenFGA source.

## 0. Before the stages

- [x] 0.1 EPIC re-shaped, PLAN derived, attacked and gated (planner, 2026-12-05). Accept: gate ≥ 9,
  or from 8.8 by the owner's standing rule R-0005 with the gaps folded in, logged in
  [evidence/clarity-gate.md](evidence/clarity-gate.md).
- [x] 0.2 Preconditions (lead). B5's stage 2 is on `develop` (owner, Q-R4): `AccessPolicy`,
  `CallerGuard`, `ScopeGuard`, `CommitChange`, `GuardedCatalogue`, `kit.caller_session`, the policy
  file. Branch `feat/fine-grained-access-1` from `develop`; `make reindex` (ask the coordinator for
  the slot); re-read B4's and B5's delivered names and fold any drift into D-3 to D-6 (RISK-1);
  GitNexus impact on `AccessPolicy.readable_slots`, `Session.get_graph`, `CallerGuard.require_commit`,
  `Aggregates.replace`; list every internal caller of `Session.get_graph` (validators, write rules,
  collaboration, the write transformers' `old` and the stored reads at `aggregates.py:99`,
  `:140-143`, `:276`, `:403`) for 1.3 (RISK-2), and every read method of the `Session` façade
  against [D-4's table](design.md#d-4). Accept: facts hold or are folded in; a HIGH or CRITICAL
  impact goes to the owner.

## 1. Stage 1: slot rules and filtered reads

Wave A: 1.1. Wave B: 1.2. Wave C: 1.3, then the tester on its diff (DD-9). Wave D: 1.4 (after
1.3, DD-7). Wave E: 1.5. Wave F: 1.6. Files and seams as delivered: design.md DD-1 to DD-7, which
override the file lists below where they differ.

- [x] 1.1 Slot rules in the policy file ([D-1](design.md#d-1), DEC-3, DEC-7). Layer: domain model
  (generated), access services. Files: `rdf_persistence/model/rp_access.yaml` (`SlotRule`,
  `PolicyDocument.slots`) and its regenerated code; `rdf_persistence/access/services/policy_file.py`;
  `tests/fixtures/library/library.slots.policy.yaml` (new, [D-9](design.md#d-9)). Own worktree,
  `make generate`. Tests: `tests/unit/access/test_policy_file.py` (new cases). Test first: TC-1.1-1
  red. Accept: table green; B5's policy-file tests green unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.1-1 | D-1's example file | two `SlotRule`s decoded |
  | TC-1.1-2 | a rule with both role lists empty | `InvalidRoleDefinition` naming the file |
  | TC-1.1-3 | `(Book, published)` twice | `InvalidRoleDefinition` naming `Book.published` |
  | TC-1.1-4 | `reader_roles: [curator]`, `curator` undefined | `InvalidRoleDefinition` naming `curator` |
  | TC-1.1-5 | today's list file | `slots == []` |

- [x] 1.2 Rules resolved and the policy's answers ([D-2](design.md#d-2), [D-3](design.md#d-3),
  DEC-6, DEC-7, DEC-8), after 1.1. Layer: access services. Files: new
  `rdf_persistence/access/services/slot_rules.py`; `policy.py` (`hidden_predicates`,
  `frozen_predicates`, `readable_slots` filled, `target_iri`). Tests:
  `tests/unit/access/test_slot_rules.py`, `tests/unit/access/test_policy_slots.py` (new, unit, the
  toy library's schema view). Test first: TC-1.2-5 red. Accept: tables green; B5's policy tests
  green unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.2-1 | rule on `Note.text` | entries for `Note` and `MarginNote` (descendant) |
  | TC-1.2-2 | rule on `Book.isbn` (unique key) | `InvalidRoleDefinition` naming `Book.isbn` |
  | TC-1.2-3 | rule on `Book.id`; on `Book.colour` (absent); on `Bok` | `InvalidRoleDefinition` each |
  | TC-1.2-4 | rules on `Note.text` and `MarginNote.text` with different roles | `InvalidRoleDefinition` |
  | TC-1.2-5 | reader, `hidden_predicates(Book)` | `{published}` IRI |
  | TC-1.2-6 | cataloguer: hidden / frozen on `Book` | `{}` / `{published}` |
  | TC-1.2-7 | librarian: hidden / frozen | `{}` / `{}` |
  | TC-1.2-8 | reader with `editor` (aggregate role) granted on b1: `hidden_predicates(Chapter, target_iri=b1)` / without target | `{notes}` / `{notes}` |
  | TC-1.2-9 | `cataloguer` (aggregate role) granted on b1, no tenant role: `hidden(Book, target_iri=b1)` / without target | `{}` / `{published}` (D-3: listings use tenant roles) |
  | TC-1.2-10 | agent A (ceiling `[read]`) for librarian: hidden / frozen | `{}` / `{published}` |
  | TC-1.2-11 | `readable_slots(reader, Book)`; no `slots` in the file | every `Book` JSON name but `published`; `None` |
  | TC-1.2-12 | a direct-action grant `modify` on b1 (no role): `hidden_predicates(Book, target_iri=b1)` | `{published}` (D-1: no role, no slot) |
  | TC-1.2-13 | rule on a slot with `ifabsent` (test schema built in the test from the toy view) | `InvalidRoleDefinition` |

- [x] 1.3 Reads filtered at the guard ([D-4](design.md#d-4), DEC-6, DEC-8), after 1.2, and only
  after B6 stage 3 and #862 merge and the branch is rebased on them (DD-3, owner). Layer:
  persistence and access services. Files: `persistence/services/scope_guard.py` (`visible`,
  `refuses_predicate`); `access/services/guard.py`; `persistence/services/session.py` (the façade's
  `get_graph`, new `stored_graph`, DD-2); every internal caller DD-3 lists (collaboration, `api/`,
  `mapper.py`) moved to `stored_graph`; the `with_slot_rules(view)` call in
  `api/entrypoints/kit_wiring.py` (DD-10). Tests:
  `tests/unit/access/test_guard_visible.py` (new, unit, in-memory graphs),
  `tests/unit/persistence/test_session_visible.py` (new, unit, the in-memory store). Test first:
  TC-1.3-1 red. Accept: tables green; `tests/unit/persistence/` green unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.3-1 | reader, `visible(b1, graph)` | no `published` triple |
  | TC-1.3-2 | reader, chapter with notes n1 | no `notes` link, no triple with subject n1 |
  | TC-1.3-3 | librarian | graph unchanged |
  | TC-1.3-4 | no `slots` in the policy | the same `Graph` object returned |
  | TC-1.3-5 | trusted block; unguarded session | everything |
  | TC-1.3-6 | a write rule reading b1 in the reader's session | sees `published` (internal read) |
  | TC-1.3-7 | `get_graph` version triple for reader and librarian | equal (DEC-12) |

- [x] 1.4 Listings, rules and referrers ([D-4](design.md#d-4), DD-4 to DD-6), after 1.3 (DD-7:
  both edit `scope_guard.py` and `guard.py`). Layer: persistence services (B5's
  `GuardedCatalogue`), collaboration services. Files: `persistence/services/scope_guard.py`
  (`GuardedCatalogue._hiding` refusal; `construct`, `page`, `walk` results through `visible`, which
  covers the façade's `page`, `find`, `find_graphs`); `persistence/services/aggregate_reads.py`
  (`referrer_rows`, `root_values`, `root_texts`); `collaboration/services/write_guards.py`
  (`_check_collection`, rule write refusal, DD-5). Not `referrers.py`, `lookup_query.py`,
  `sparql_catalogue.py`, `listing.py` or `api/`. Tests:
  `tests/unit/persistence/test_guarded_catalogue_slots.py`,
  `tests/unit/collaboration/test_referrer_slots.py`,
  `tests/unit/collaboration/test_membership_rule_slots.py` (new, unit). Test first: TC-1.4-1 red.
  Accept: tables green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.4-1 | reader, filter `published = 2020` | `BadQuery("the slot published cannot be used to filter or sort this listing")` |
  | TC-1.4-2 | reader, sort `-published` | `BadQuery` |
  | TC-1.4-3 | reader, filter via `sequel_of` on `published` | `BadQuery` |
  | TC-1.4-4 | librarian, the same three | planned and run |
  | TC-1.4-5 | reader, a referrer through a hidden slot | left out |
  | TC-1.4-6 | reader, a referrer whose label slot is hidden (`root_texts`) | listed with no label |
  | TC-1.4-7 | rule on `MarginNote.text` only; reader filters the `Note` listing on `text` | `BadQuery` (family, conservative) |
  | TC-1.4-8 | librarian writes a membership rule `published = 2020` | `InvalidBody` |
  | TC-1.4-9 | a stored rule on `published` (written before the policy), run by `find` for a reader | `BadQuery` |

- [x] 1.5 Feature tests through two surfaces ([D-4](design.md#d-4), spec "Protected properties are
  hidden"). Layer: feature tests. Files: `tests/feature/protected_slots_read.feature` (new; the
  feature folder is flat, not `access/`),
  its steps, the slot policy fixture. Every scenario runs through REST (the test client) and through
  `kit.caller_session` directly. Accept: the spec's read scenarios green; for the reader, the body of
  every read path (GET JSON, JSON-LD, Turtle; full listing; summaries; lookup; referrers; members)
  holds no `published` value of b1 (RISK-3).
- [x] 1.6 Close stage 1 (lead): scenario-map rows; `make check-all`; review set; PR into `develop`
  (`feat: hide protected slots on every read`), GitNexus `detect_changes` before the last commit.
  Accept: the stage rule holds.

## 2. Stage 2: writes

Wave A: 2.1 ∥ 2.2. Wave B: 2.3. Wave C: 2.4.

- [x] 2.1 The replace keeps hidden values ([D-5](design.md#d-5), DEC-9). Layer: persistence services,
  API-kit services. Files: `persistence/services/session.py` (`completed`);
  `api/services/aggregates.py` (`replace`, `write_all`: session first, then parse, `completed`,
  validate the completed graph, stage; a validation failure after `completed` added triples gives
  `InvalidBody` without detail). Tests: `tests/unit/persistence/test_session_completed.py`,
  `tests/unit/api/test_aggregates_completed.py` (new, unit). Test first: TC-2.1-1 red. Accept:
  table green; the REST replace and write-all tests green unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.1-1 | reader with `editor` on b1, body without `notes` | result holds the stored notes and n1's triples |
  | TC-2.1-2 | the same caller, body with `notes` | `Forbidden` |
  | TC-2.1-3 | the same caller, the chapter sent without its id (re-minted) | `Forbidden` (step 3) |
  | TC-2.1-4 | outsider, body with `notes` | `NotFound` (step 1 before step 4) |
  | TC-2.1-5 | a body for a new IRI, caller with tenant `modify` | body unchanged |
  | TC-2.1-6 | unguarded session | body unchanged |
  | TC-2.1-7 | `Aggregates.replace` for the editor of b1 (spy on `validate`) | `validate` receives the completed graph, with n1's triples |
  | TC-2.1-8 | the same, completed graph made invalid by the body | `InvalidBody` with no slot named |

- [x] 2.2 The commit check on slots ([D-6](design.md#d-6), DEC-9). Layer: persistence and access
  services. Files (DD-8: `CommitChange` is generated, so this task edits a generation input, own
  worktree, `make generate`): `persistence/services/scope_guard.py` (`CommitChange.triples`), B4's
  `commit_request.py` (fills it from `Ledger.collected`), `access/services/guard.py`
  (`require_commit`, `stored` wired by the kit). Tests: `tests/unit/access/test_guard_commit_slots.py`
  (new, unit). Test first: TC-2.2-1 red. Accept: table green; B5's guard tests green unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.2-1 | cataloguer, REPLACED b1 with `published` changed | `Forbidden` |
  | TC-2.2-2 | cataloguer, REPLACED b1 with `published` unchanged | passes |
  | TC-2.2-3 | cataloguer, CREATED with `published` | `Forbidden` |
  | TC-2.2-4 | reader with `editor` on b1, REPLACED dropping `notes` | `Forbidden` (backstop) |
  | TC-2.2-7 | the same, REPLACED with the chapter re-minted (old subject gone, notes on a new one) | `Forbidden` (union of subjects) |
  | TC-2.2-8 | librarian, REPLACED changing `notes` | passes |
  | TC-2.2-5 | librarian, REMOVED b1 | passes (aggregate `delete`) |
  | TC-2.2-6 | no class with rules in the change | no stored read (spy store: zero queries) |

- [x] 2.3 Feature tests, timing, docs ([D-5](design.md#d-5), [D-6](design.md#d-6),
  [D-8](design.md#d-8)), after 2.1 and 2.2. Layer: feature tests, docs. Files:
  `tests/feature/protected_slots_write.feature` (new, beside the read feature) and its steps, through REST and
  `kit.caller_session`; a message-bus handler case (worked example row "a handler for the
  editor of b1"); `evidence/read-cost.md` (RISK-4: 200 books, GET and full listing, policy with and
  without `slots`, median of 20); `howto/access.adoc` (the page `user-manual/access.adoc` names), `architecture/access-control.adoc`,
  B5's how-to (D-8), each `:page-checked:` moved. Accept: the spec's write scenarios green; the cost
  at or below +20 % (else the lead stops and asks); `make check-docs` green.
- [x] 2.4 Close stage 2 (lead): as 1.6 (`feat: keep hidden slots on writes and refuse frozen
  ones`).

## 3. Stage 3: OpenFGA as a role source

**Cut 2026-12-19 by owner decision** ("apply the recommended cuts and order changes"): never
started, so this change ends at stage 2. The tasks below are kept word for word, without their
checkboxes, for the seed `openspec/changes/openfga-role-source/inputs/seed.md`, which also holds
the requirement that left the delta.

Wave A: 3.1. Wave B: 3.2. Wave C: 3.3. Wave D: 3.5. Wave E: 3.4. Wave F: 3.6.

- 3.1 Spike (lead or one builder, no production code): with `openfga/openfga` in a container,
  check `openfga-sdk`'s async client for `BatchCheck`, `ListObjects`, `Read` (paged, whole store),
  `Write` and delete, `ListStores` by name, `CreateStore`, `DeleteStore`,
  `ReadAuthorizationModels`; the strongest read consistency option; the id form of
  [D-7](design.md#d-7) and the server's id length limit; the `ListObjects` maximum and deadline.
  Accept: findings and the pinned SDK and image versions recorded as a delivery decision in
  `design.md`; a mismatch with D-7 re-plans 3.2 to 3.5 before their briefs (RISK-8).
- 3.2 The `RoleSource` port ([D-7](design.md#d-7), DEC-10). Layer: access services. Files: new
  `access/services/role_source.py` (`RoleSource`, `RecordRoleSource`); `core/domain/exceptions.py`
  (`AccessEngineUnavailable`); `api/entrypoints/problems.py` (503, no detail); the kit's access
  loading (B5's `Gate.tenant_access`) asks the source; `tenancy/services/tenancy.py`: `set_grants`
  calls `revoke_absent` before its write and `rebuild` after it, `create` calls `rebuild` after the
  creator's grant, tenant deletion calls `drop`. Tests: `tests/unit/access/test_role_source.py`,
  `tests/unit/tenancy/test_grant_sync.py` (new, unit, a recording fake source). Test first:
  TC-3.2-2 red. Accept: table green; `test_access_matrix.py` and the tenancy tests green unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.2-1 | record source | `CallerAccess.grants` unchanged |
  | TC-3.2-2 | fake source returning a librarian grant for a reader | the reader's `decide(b1, MODIFY)` passes |
  | TC-3.2-3 | fake source, Prohibition of `read` on b1 in the record | still `Forbidden` |
  | TC-3.2-4 | `set_grants` removing a grant, fake fails in `revoke_absent` | `AccessEngineUnavailable`; record unchanged |
  | TC-3.2-5 | `set_grants` adding a grant, fake fails in `rebuild` | `AccessEngineUnavailable`; record stored |
  | TC-3.2-6 | `set_grants` with a stale version | `revoke_absent` called, then `Conflict`; no `rebuild` |
  | TC-3.2-7 | `Tenancy.create` | `rebuild` called once, after the creator's grant is stored |
  | TC-3.2-8 | tenant deletion | `drop` called |
  | TC-3.2-9 | `AccessEngineUnavailable` through REST | 503, empty detail |

- 3.3 The OpenFGA adapter and settings ([D-7](design.md#d-7), DEC-10, DEC-11), after 3.2.
  Layer: adapter, technical model (generated). Files: new `access/adapters/openfga.py`
  (`OpenFgaRoleSource`: the model derived from the roles, the ids, the store per tenant, `grants`,
  `revoke_absent`, `rebuild` with its version re-check, `drop`); `rp_api_settings.yaml` and its
  regenerated code; `pyproject.toml` (`openfga-sdk`, pinned per 3.1; lead runs `uv sync`); the kit
  picks the source from `access_role_source`. Own worktree, `make generate`. Tests:
  `tests/unit/access/test_openfga_model.py` (new, unit, pure functions: no client). Accept: table
  green; `make check-architecture` green (the adapter imports no service).

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.3-1 | D-1's roles | model: `tenant` has `role_librarian`, `role_cataloguer`, `role_reader` and `act_<a>` for the 5 actions; `aggregate` has `role_editor`, `role_cataloguer` and the 5 `act_<a>` |
  | TC-3.3-2 | a role grant and a direct-action grant, on the tenant and on b1 | the 4 tuples of D-7, and back to the same 4 `Grant`s |
  | TC-3.3-3 | IRIs with `:`, `#`, `/`, `?` | ids free of `:` and `#`, round trip equal |
  | TC-3.3-4 | an IRI whose id exceeds the limit recorded by 3.1 | `AccessEngineUnavailable` |
  | TC-3.3-5 | tenant IRI | store name `rp-<sha256 hex>` |
  | TC-3.3-6 | `ListObjects` answer of exactly the maximum (fake answer) | the grants returned, `rp.access.truncated` logged |

- 3.4 `ServiceKit.resync_roles()` ([D-7](design.md#d-7)), after 3.5. Layer: entrypoints. Files:
  `api/entrypoints/kit.py`; tests in its own file `tests/integration/access/test_openfga_resync.py`
  (new, the 3.5 fixture). Accept: after tuples are deleted by hand from a tenant's store, one call
  restores the matrix's answers.
- 3.5 Parity and sync against a real OpenFGA ([D-7](design.md#d-7), spec "An alternative role
  source agrees"), after 3.3. Layer: integration. Files: `testkit/containers/compose.yaml`
  (`openfga`, pinned image), `testkit/containers/fixtures.py` (`openfga` fixture, the `redis`
  pattern), `tests/integration/access/test_openfga_parity.py` (new). Accept: the 90 cells of the
  matrix give equal answers with both sources (grants synced by `rebuild` from the matrix's
  records, direct-action grants included); a grant added and one removed through `set_grants`
  count at the next decision; two concurrent `set_grants` end with the store equal to the last
  stored record; a new tenant's creator holds its role at once; a deleted tenant's store is gone;
  OpenFGA stopped → 503 on the next request; `make test-containers` green.
- 3.6 Docs and close (lead): `user-manual/access.adoc` (the role source, one store per tenant,
  settings, `resync_roles`, the limits of RISK-6), `architecture/access-control.adoc` (OpenFGA built: the
  role-source split); scenario-map rows; `make check-all` and `make test-containers`; review set; PR
  (`feat: let OpenFGA supply the caller's roles`).

## 4. After merge

- [x] 4.1 `openspec/changes/README.md`: row 14 updated (re-shaped, depends on B5 stage 2) at this
  PR's merge by the coordinator; at the EPIC's end, archive through `spec-stewardship`. Archived
  2026-12-19 after the cut of stage 3.

## Open issues

- [ ] **#752, a root class's writes limited to a role** (portfolio review, 2026-12-18): check it
  the slot rules of stages 1 and 2 answer it in part. `howto/access.adoc` § Protect a slot: a
  protected required slot means "only a modifier can create the aggregate", so one `slots` entry
  with `modifier_roles` limits who creates a class. They do not limit a change to the class's
  other slots unless each is named, and they say nothing of delete. So a class-level rule on the
  same policy is still missing: a small change of its own when the consumer asks again, not part
  of stage 3 (read from the how-to, not tested).
- [ ] **#742, a key conflict discloses a hidden holder** (portfolio review, 2026-12-18): a
  question for the owner. Either `rp-access` says a tenant-scoped unique key is an accepted
  disclosure, or the scenario changes. No code until the owner answers.
- [ ] Triple-level access: needs a way to name statements (RDF-star, reification); only when a
  consumer asks (DEC-8).
- [ ] Roles that flow through relationships in OpenFGA (seed Q-7): the reason OpenFGA was kept;
  its own EPIC when a story needs it.
- [ ] Per-property SPARQL: `gated-sparql-graphql` refuses while `readable_slots` restricts a class;
  revisit after stage 1.
- [ ] A per-view version (ETag): only if the accepted leak (DEC-12) becomes a requirement.
- [ ] Listings by aggregate-level roles (D-3 uses tenant roles): revisit if a consumer grants slot
  readers per aggregate.
- [ ] Generation bootstraps from the library (found in 1.1): adding a class to `rp_access.yaml`
  and importing it in `policy_file.py` in one change makes `rp-generate` fail on the import (the
  generator imports `access.services.access` → `policy_file`), so the builder stubbed the name for
  one run. Worth a generator issue so a schema class and its first use can land together.
- [x] (fixed, e4d876468, DD-14 F-2) `Transaction._keep_pointer` (`transaction.py`, found in 1.4) reads `root_values` with the
  caller's guard: a protected pointer slot reads empty, so "a part keeps its whole" would not fire.
  Fix pass: an unfiltered read there, or `SlotRules.of` refusing a pointer slot.
- [ ] `visible` judges typed subjects only (tester, 1.3a): an untyped subject keeps every
  predicate, since slot rules bind classes. Under the floor; the writer always types parts.
  Stage 2's tester found the same on writes (DD-29): `completed` and the commit check do not judge
  an untyped subject. Close all three together if a handler is found that writes untyped parts.
- [ ] A stale version with a frozen value changed meanwhile answers 403, not the 409 the Error
  matrix names (DD-29): the commit's slot check runs before the store's version check. To do:
  compare the stored version first, or let the slot check stand aside when it differs.
- [ ] Fold `refuses_predicate` into `refused_slot` (DD-15, DD-20): waits for a stage that may edit
  `tests/unit/access/` assertions.
- [ ] Security N1 (DD-29): a frozen slot freezes its link, not the content of a part whose class
  has no rule; state it in `howto/access.adoc` with stage 3's docs.
- [ ] Module ceilings raised in stage 1 (`test_module_size.py`): `session.py` 625 → 652 for
  `stored_graph`, `reference_collections.py` 544 → 561, `write_guards.py` 456 → 461. A real
  split of `Session` is a follow-up; it is already past the 600 a split usually starts at.

## Roadmap

[x] 0.1 · [x] 0.2 · [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.5 · [x] 1.6 · [x] 2.1 ∥ [x] 2.2 · [x] 2.3 · [x] 2.4 · stage 3 cut (2026-12-19) · [x] 4.1

## Verification

- Every ADDED scenario of `specs/rp-access/spec.md` named by a row of `tests/audit/scenario-map.csv`.
- `make check-all` green at each stage's close; `make test-containers` at stage 3.
- The stage rule held: no existing access assertion edited.
