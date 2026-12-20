# Hand-over: split-the-themes, after stage 3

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
- **Gates:** local `make check-all` PASS on `54d1d27dd` (one run); `make test-containers` not run
  (no adapter or store call moved). Review L2+L3 `critical=0 warning=0 note=6`, checker `pass`;
  all six Notes under the floor (DD-9).

## Decided since the PLAN

DD-1 to DD-9 (design.md, Delivery decisions). What binds later stages:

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
  probe path); the full review (P-0005: L1, L2, L3 as passes, L4 and L5 as one), owed at the end of
  the epic or of a series of stages, not after each stage.
- **A shared machine's test queue** can hold a full run for many minutes; run it once in the
  background and wait for its notice.

## Open

None.

## Next

**Stage 4a, the move PR: the commit-side rules** (start at task 4.1, through task 4.4), one
session, branch `refactor/split-the-themes-4a`. The task 4.5 (the keyed registry) is its own PR
after 4.4 merges, a later session. The waits are met on `develop`: B14 stage 2 is merged (its
change archived by #1064) and `fix/reference-classes` is merged (#1068). Start from this note:
confirm with `gh pr list` that no stage 4a PR is open or merged, re-read the stage's rows in
design.md, re-draw the `write_guards.py` rows at the stage's start (tasks.md § Open issues;
`fix/reference-classes` grew the module 461 to 533, past the drift line) and have them re-gated
(two runs at most) before the 4.3 brief, then brief. Do `uv sync --all-extras` and
`make generate` in the worktree first. Tasks 4.2 and 4.3 edit library modules the generator may
read: check the `READING` list, and run `make generate` where a manifest input changes.

## Prompt

Lead stage 4a, the move PR (tasks 4.1 to 4.4), of the change `split-the-themes` of
meaningfy-ws/rdf-persistence, per `epic-delivery`: read `openspec/changes/split-the-themes/handover.md`,
then the stage's tasks in `tasks.md` and the rows in `design.md`. Work in a new worktree under
`.worktrees/`; check `gh pr list` first, then confirm the waits, brief the builders with the guards of
AGENTS.md word for word, and stop at the stage's merge with the hand-over committed last.
