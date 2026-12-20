# Hand-over: split-the-themes, after stage 4a

## Done

- **Stage 1, the testkit** (tasks 1.1 to 1.4, PR #870): the face test
  (`tests/unit/testkit/test_testkit_faces.py`, helper `tests/face_helpers.py`); `testkit/fakes.py`
  and the three test-control tools split into faces and parts. DD-1 to DD-3.
- **Stage 2, the move PR** (tasks 2.1 to 2.4, PR #1072): `tenancy.py`, `tenant_dump.py`,
  `migration_runner.py`, `migrations.py` split behind their faces. DD-4, DD-5.
- **Stage 2, the bundle PR** (tasks 2.5 and 2.6, PR #1094, `feat!:`): `Tenancy` takes
  `invariants=SessionInvariants(...)` and `sessions=TenantSessionOptions(...)`; the eight
  access-record delegates are gone, callers on `tenancy.records`. DD-6, DD-7.
- **Stage 3, iris, schema, core, access** (tasks 3.1 to 3.4, PR #1097, branch
  `refactor/split-the-themes-3`): the faces' test (`tests/unit/iris/test_core_faces.py`); `iris.py`
  into `iri_policy`, `iri_templates`, `iri_minter`, `iri_reader`, `iri_checks` (face 189 lines);
  `schema_structure.py`, `schema.py`, `vocabulary.py` into `schema_annotations`, `schema_slots`,
  `schema_roots`, `schema_families`, `service_views`, `template_terms`; `sparql.py` into
  `sparql_patterns`, `sparql_check` (face 194); `access.py` into `caller_access`,
  `role_permissions`, `policy_file` extended (face 265). New contracts `iris-parts`,
  `sparql-parts`, `access-parts`. DD-8 (the `access.py` row re-drawn, gate 8/10 after two runs,
  gaps fixed without a third run), DD-9 (review and checker).
- **Stage 3 gates:** local `make check-all` PASS on `54d1d27dd` (one run); `make test-containers`
  not run (no adapter or store call moved). Review L2+L3 `critical=0 warning=0 note=6`, checker
  `pass`; all six Notes under the floor (DD-9).
- **Stage 4a, the move PR** (tasks 4.1 to 4.4, PR #1103, branch `refactor/split-the-themes-4a`):
  five modules out of `aggregate_validators.py`, five out of `write_guards.py` and
  `reference_collections.py`; the faces now 185, 197 and 148 lines; the faces' test
  `tests/unit/collaboration/test_rule_faces.py`. DD-10 (the rows re-drawn on `0ab9aa1f0`, gate 8.5
  after two runs), DD-11 (review L2+L3 `critical=0 warning=1 note=2`, checker `pass`; the warning,
  the `:page-checked:` dates, fixed; the notes under the floor).
- **Stage 4a gate:** local `make check-all` PASS on `f6b1d8fe1` (13266 passed, one run);
  `make test-containers` not run (no adapter or store call moved).

- **Stage 4a, the registry PR** (tasks 4.5 and 4.6, PR #1108, branch
  `refactor/split-the-themes-4b-registry`): `rule_keys.py` became `rule_registry.py` (`RuleKind`,
  `RuleRegistry`, `RootRuleRegistry`); the three registries are subtypes; `applies_to` and
  `model_class` on each; the face test widened by those members. DD-12 (review L2+L3
  `critical=0 warning=2 note=2`, all under the floor; checker `pass`).
- **Registry PR gate:** local `make check-all` PASS on `da8ba8002` (13277 passed; the first run on
  `830bee3b7` failed only `test_model_guard`, fixed once); `make test-containers` not run.

- **Stage 4b, the move PR** (tasks 5.1 to 5.4, branch `refactor/split-the-themes-4b`): the
  collaboration faces' test (`tests/unit/collaboration/test_collaboration_faces.py`); `workflows.py`
  and `assignments.py` into `workflow_states`, `workflow_guard`, `workflow_checks`,
  `assignee_release`; `discussion.py`, `collaboration.py`, `messagebus.py` into `comment_visibility`,
  `comment_checks`, `referrer_reads`, `bus_work`; faces 249, 287, 289, 291 and 254 lines; contracts
  `workflow-parts`, `bus-parts`; the five CEILINGS entries gone. The `discussion.py` row re-drawn
  first (gate 9.1). DD-13 (review L2+L3 `critical=0 warning=1 note=4`, checker `pass`; all under
  the floor).
- **Stage 4b gate:** local `make check-all` PASS on the PR head (see the PR body); `make
  test-containers` not run (no adapter or store call moved).

## Decided since the PLAN

DD-1 to DD-11 (design.md, Delivery decisions). What binds later stages:

- **Xenon's module average (B) can fail on extracted parts:** a small part with a few branchy
  functions trips it; stage 4a extracted `rule_runs` and `collection_guard` helpers to stay under.
- **A new test file needs the scenario map regenerated** (`check-map`); stage 4a's face test did.
- **`:page-checked:` dates move with changed claims:** a page whose claims the move changed
  (`architecture/data-flows.adoc`, `architecture/index.adoc`) gets the date set in the same PR; the
  review found it as the stage's one warning.

- **`tests/face_helpers.py`** is every stage's face helper (DD-3). A face test that already lists
  a module's functions is widened to the part modules when the module splits (stage 3 did it for
  the schema and sparql tuples); stage 4's face test is `tests/unit/collaboration/test_rule_faces.py`.
- **Every private name a sibling imports became public**, but the names a test patches or
  `HAND_WRITTEN` lists (DD-1, DD-2). Brief it explicitly.
- **A dropped delegate or a changed receiver is found by whole-lane runs, not by the builder's
  file-by-file runs** (stage 2b: five full runs). For a stage that drops or renames a public
  member, brief the builder to grep every receiver name and every stub that supplies the member.
  Stage 3 moved bodies only, and one full run was green.
- **A split that adds a layer** needs a `layout_table.py` row and a contract in `.importlinter`;
  stage 3 found the `layout_table.py` rows only through `test_theme_layout` (DD-9). Name both in the
  brief's Files line.
- **Task worktrees were not used in stage 3:** tasks 3.2 to 3.4 ran one after another in the stage
  worktree, each builder running `make generate` there (DD-8). The lead ran `uv sync --all-extras`
  and `make generate` once at the start; a fresh worktree cannot collect the suite without them.
- **Spec markers** of new tests name the requirement and, as third argument, a scenario of the
  change's spec delta (a made-up name fails `check-map`); patches of toolkit code carry an `# X1`
  to `# X5` marker.
- **CHANGELOG after a release:** check that *Unreleased* entries are not inside a released section
  after every rebase.
- **Carried, not blocking:** the two todos under task 1.4 of tasks.md; the floor notes of DD-3,
  DD-5, DD-7 and DD-9 (DD-7 W3: scope `B008` with ruff's `extend-immutable-calls`; W4: the
  `mcp-surface` and `collaboration-for-clients` PLANs repoint `tenancy.visible_tenants` and its
  kin to `tenancy.records` at their stage start; DD-9 N1 to N6: two helper pairs public without a
  sibling importer, docs and docstring path sweeps, a misplaced face-test case, the `aggregate_at`
  probe path; DD-11: the `kit_wiring.py` ceiling 306 to 308 for two import lines, the face test
  covers classes only); the full review (P-0005: L1, L2, L3 as passes, L4 and L5 as one), owed at the end of
  the epic or of a series of stages, not after each stage.
- **A shared machine's test queue** can hold a full run for many minutes; run it once in the
  background and wait for its notice.

## Open

None.

## Next

**Stage 4b, the provenance PR: task 5.5, then 5.6** (the provenance home decision, `iris/domain/layout.py` is a manifest
input, so the worktree runs `uv sync --all-extras` and `make generate` and the builder works there),
after the move PR of tasks 5.1 to 5.4 merged: check `gh pr list` first. Test first: the mint-site
test red. The provenance decision and task 5.5 still cite `discussion.py:445` and `:447`, now about `:441`, `:443` and
`:446`: re-check the line numbers. Carried: the DD-13 floor items (W1 docstring cuts of
`Collaboration`; N1 the CHANGELOG names each moved root name's new home, check it at 5.6 or 6.1) and
the DD-12 warnings W1 and W2.

## Prompt

Lead the provenance PR of stage 4b (tasks 5.5 and 5.6) of the change `split-the-themes` of
meaningfy-ws/rdf-persistence, per `epic-delivery`: read `openspec/changes/split-the-themes/handover.md`,
then tasks 5.5 and 5.6 in `tasks.md` and the provenance home decision in `design.md`. Check `gh pr list` that the 4b move PR
(`refactor/split-the-themes-4b`) is merged; work in a new worktree under `.worktrees/`, run
`uv sync --all-extras` and `make generate` there, test first, brief the builder with the guards of
AGENTS.md word for word, and stop at the PR's merge with the hand-over committed last.
