> Derives from: EPIC `member-reads-for-jobs` (proposal.md), issues #527, #536, #529. Decisions: DEC-1 to DEC-6 (proposal.md), D-1 to D-4 (design.md).

Every task: the failing test first, in the tier named; narrow checks `uv run pytest <file>` and
`make lint`; task gate `make test-changed check-quality`; commit body
`Refs: member-reads-for-jobs <task> <D-n>`. Builders never commit, never run `make generate`,
`uv sync` or the full lanes; the lead does. No model change, no file under an `rp-manifest.json`
`inputs`. One stage. DEC-1 to DEC-6 were accepted by the owner on 2026-11-29.

## 1. Stage 1: a job reads members as its principal

Wave A: 1.1 ∥ 1.2 ∥ 1.3 (disjoint files). Wave B: 1.4. Wave C: 1.5.

- [x] 1.1 `Session.tenant`, `Collaboration.tenant` (services; [D-2](design.md#d-2), DEC-5). Files:
  `rdf_persistence/persistence/services/session.py`,
  `rdf_persistence/collaboration/services/collaboration.py`,
  `tests/unit/persistence/test_session_tenant.py` (new), `tests/unit/api/test_collaboration_tenant.py`
  (new). Test first: T3; T2 for `require` and `require_aggregate`. Accept: they pass; neither
  property has a setter; the session's own uses of `_tenant` unchanged (`git diff` shows two added
  properties only).
- [x] 1.2 `ServiceKit.require_principal` (entrypoints; [D-1](design.md#d-1), DEC-1 to DEC-3). Files:
  `rdf_persistence/api/entrypoints/kit.py` (the method and `collaboration`'s docstring),
  `tests/unit/api/test_kit_require_principal.py` (new; fixtures as `test_kit_require.py`). Test
  first: T1. Accept: T1 passes; the method calls `self.gate.check` and `self.gate.authorised` and
  builds no `CallerAccess` or `Authorised` itself. After 1.1 lands, the builder of 1.4 adds the
  `require_principal` row of T2.
- [x] 1.3 `testkit.prohibit` (testkit; [D-3](design.md#d-3), DEC-6). Files:
  `rdf_persistence/testkit/access.py` (new), `rdf_persistence/testkit/__init__.py` (`_LAZY_NAMES`,
  `__all__`, the `TYPE_CHECKING` block), `tests/unit/testkit/test_prohibit.py` (new),
  `tests/unit/testkit/test_testkit_lazy_import.py`. Test first: T4, T5. Accept: they pass; the module
  writes only through `kit.set_grants`; `make check-architecture` (in `check-quality`) green.
- [x] 1.4 The scenarios end to end (feature; [design.md#tests](design.md#tests), T6), after 1.1, 1.2,
  1.3. Files: `tests/feature/member_reads_for_jobs.feature` (copied from
  `features/member_reads_for_jobs.feature`), `tests/feature/test_member_reads_for_jobs.py` (new; the
  shelves and the rule from `tests/toy.py`, `poetry`), `tests/unit/api/test_collaboration_tenant.py`
  (the `require_principal` row of T2). Steps use `kit.require_principal`, `kit.collaboration` and
  `testkit.prohibit` only: no stub of the toolkit. Accept: every scenario passes; a red one with no
  production change to make stops the builder and goes to the lead.
- [x] 1.5 Docs, map, CHANGELOG (lead or docs builder; [D-4](design.md#d-4)), after 1.4. Files:
  `docs/modules/ROOT/pages/howto/reference-collections.adoc` (`[#from-a-job]`),
  `docs/modules/ROOT/pages/user-manual/access.adoc` (*What the check answers*),
  `docs/modules/ROOT/pages/user-manual/test.adoc` (*Hide one aggregate from one principal*),
  `CHANGELOG.md` (*Unreleased*), `tests/audit/scenario-map.csv` (one row per new spec scenario).
  Accept: `make check-docs` (checker); no consumer term in the pages.

## Roadmap

- [x] owner confirms DEC-1 to DEC-6 · [x] 1.1 ∥ 1.2 ∥ 1.3 · [x] 1.4 · [x] 1.5 · [x] review (SMALL:
  one pass) ∥ checker · [x] fix to the floor · [x] `make check-all` · [x] PR · [x] the issue todos
  below (the comments; the consumer trace waits for a release)

## Open issues

Each is a todo: what is to be done, and why.

- [x] **Owner confirms DEC-1 to DEC-6**, before the first brief: accepted by the owner on
  2026-11-29, as recommended. Why: the planner chose them without the owner; DEC-1 and DEC-2 set
  how a job proves its principal, a trust decision only the owner takes.
- [x] **#527** (commented when PR #547 opened, at the owner's word): when the PR merges, comment that its first acceptance is restated by DEC-4 (a
  hidden member the rule only selects is neither listed nor counted; the scenario counts a hidden
  *named* member), name `kit.require_principal`, and let the PR close it. Why: the issue as written
  expects a `hidden_count` the toolkit's truth (`rp-reference-collections`) forbids; the consumer's
  test would follow the issue.
- [x] **#536** (commented when PR #547 opened): when the PR merges, comment naming `rdf_persistence.testkit.prohibit` and that the
  members of a prohibited collection answer `Forbidden`, and let the PR close it. Why: the issue
  left that answer open ("refused or hidden").
- [x] **#529** (commented when PR #547 opened): when the PR merges, comment that the acceptance holds as
  `collaboration.tenant == checked.caller_access.tenant` (equal to `checked_target` only for
  `require`), and let the PR close it. Why: for `require_aggregate`, `checked_target` is the
  aggregate.
- [ ] **Consumer trace (D-12)**: tell the consumer's change `v2-05-target-and-fragments` the toolkit
  change id `member-reads-for-jobs` and the release that carries it. Why: the consumer's change must
  name the toolkit change it waits for, and drop its workaround for tasks 2.1, 2.4 and 3.4.

- [ ] **`make refresh-map` drops 17 rows on `develop`** (found in this delivery, not fixed here):
  run on `645d16b2`, it deletes rows of tests it no longer collects (e.g.
  `test_library_tests_stay_apart.py::test_tool_users_are_the_nine_files_of_the_design`, now
  `..._eleven_files_of_the_designs`, and 13 rows of `tests/generator/unit/test_uml_qea.py`). File
  an issue so a map-grooming change re-keys or drops them. Why: the map is out of step with the
  suite, and the next change that runs `refresh-map` would carry an unrelated diff.

## Verification

Builders: `make test-changed check-quality`. The lead: `make check-all` on the rebased head (no
adapter changes, so no `make test-containers`); the checker: `make check-docs`;
`openspec validate member-reads-for-jobs --strict`. The PLAN is gated (`evidence/clarity-gate.md`).
