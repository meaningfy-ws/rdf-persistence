> Derives from: EPIC `write-rule-hidden-matches` (proposal.md), issue #652. Decisions: DEC-1 to DEC-9 (proposal.md), D-1 to D-5 (design.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (the edited test file only, red first, then green) and
`make lint`; task gate `make lint check-quality`, once per task, in the background, after its edited
test files are green; no `make test-changed`, no `make test-seed` (P-0049). Commit body
`Refs: write-rule-hidden-matches <task> <D-n>`. One stage, one PR. Tests follow
`develop/agents.adoc#brief`: models not dicts, tests in tier folders, no real sleeps, one assert
per idea, a positive and a negative case per guard.

From AGENTS.md, word for word:

**Guards for builders** (the machine is shared; the heavy lanes share the machine's core slots,
[`develop/testing.adoc#test-control`](docs/modules/ROOT/pages/develop/testing.adoc)): never run
by hand `make test-fast` (it runs only as `make test-changed`'s fallback), `make test`,
`make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for a long command through its
completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout` around a wait; only
the lead runs `make generate` or `uv sync` in a shared worktree. A task that edits a file listed
under `inputs` of an `rp-manifest.json` (the generator package, `rdf_persistence/schema/services/`
`schema.py` and `schema_structure.py`) stops every pytest session until `make generate` runs: its
brief says so, and its builder works in its own worktree and runs `make generate` there.

**`rp-manifest.json` inputs.** No task edits one: no schema, no generator file, no `schema.py` or
`schema_structure.py`. No `make generate` in this change.

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): every new test gets
its row, and each new spec scenario is named by at least one row. A builder lists its new test ids
in its report; the lead adds the rows in 1.5.

## 0. Before the stage

- [x] 0.1 Lead: branch `feat/write-rule-hidden-matches` from `develop`; re-read the anchors of
  [inputs/leak-analysis.md](inputs/leak-analysis.md) §1 on it; `make reindex`; GitNexus impact on
  `_Reader`, `AggregateReader`, `AggregateValidators.reader`, `DeleteValidators.reader`,
  `WriteTransformers.reader`, `FakeAggregateReader`, `Seeded`. A HIGH or CRITICAL goes to the owner
  before 1.1. If `catalogue-port` stage 2 has merged first, check that `Session.find` still ignores
  access (RISK-2) and say so in the PR (DEC-7). Check whether `module-size-and-layers` has merged
  first: if so, its module ceilings apply, and the builder of 1.2 raises `fakes.py`'s ceiling in
  this diff by the lines it adds, as that change's DEC-3 requires (today 714,
  `module-size-and-layers/inputs/ceilings.md` l.43), and 1.1 places the new modules where its
  layer moves put `collaboration/services`. Accept: the impact results and both checks are in the
  stage notes.

## 1. Stage 1: the hidden-referrer question

Wave A: 1.1. Wave B: 1.2 and 1.3 (different files). Wave C: 1.4. Wave D: 1.5.

- [x] 1.1 The question in the real reader (services; [D-1](design.md#d-1) to
  [D-4](design.md#d-4), DEC-1 to DEC-5). Files: `rdf_persistence/collaboration/services/find_checks.py`
  (new: the helpers D-1 lists, moved unchanged), `rdf_persistence/collaboration/services/hidden_referrers.py`
  (new, imports `find_checks` only from this package), `rdf_persistence/collaboration/services/aggregate_validators.py`
  (imports both; the protocol method with its docstring, `_Reader`'s `root` and delegation, `root`
  on the three `reader` methods), `rdf_persistence/testkit/fakes.py` (its import only, to
  `find_checks`), `rdf_persistence/collaboration/services/write_guards.py` (pass `iri` in
  `prepare_remove` and `_run_aggregate_validators`), `rdf_persistence/api/services/aggregates.py`
  (pass `iri` to `transformers.reader`), `tests/unit/collaboration/test_hidden_referrers.py` (new).
  Test first: T1, T2, T3, T3b, T7 ([inputs/test-design.md](inputs/test-design.md)). Accept: they pass;
  `uv run pytest tests/unit/collaboration/test_aggregate_validators.py
  tests/unit/collaboration/test_find_adversarial.py` passes unchanged (they import the helpers
  from `aggregate_validators`, which re-exports them as `import name as name`, D-1); `make lint`
  green (no `F401`); `make check-architecture` green (no cycle);
  `hidden_referrers.py` under 60 lines, `find_checks.py` under 100.
- [x] 1.2 The fake and the conformance cases (testkit; DEC-8, DEC-9, T5, T6), after 1.1. Files:
  `rdf_persistence/testkit/fakes.py` (`root=`, the method, `find` and the method matching `cls`
  and its descendants by `isinstance`, the docstring), `rdf_persistence/testkit/reader_conformance.py`
  (`Seeded`'s optional `referred`, `derived_iri`, `hidden_derived_iri`, `other_slot`,
  `other_value`, `other_ref_slot`; `Bind`, `RootCase`, `ROOT_CASES`; the derived `find` case in
  `CASES`; skips as [inputs/test-design.md](inputs/test-design.md) §T6 says),
  `tests/unit/testkit/test_fake_reader.py`, `tests/unit/testkit/test_reader_conformance.py`
  (`fake_reader(root)` and `real_reader(root)`; the toy seeds of §T6: `referred=shelf_iri(2)` on the
  unreadable book, two `SpecialIssue`s of the toy library's `books.yaml` l.96-103). Test first: T5,
  T6; the derived `find` case is red on today's fake (`fakes.py` l.632 `type(model) is cls`).
  Accept: they pass on the fake and the real reader; `tests/unit/collaboration/test_find_adversarial.py`
  (another `Seeded`, none of the new fields) passes unchanged.
- [x] 1.3 The feature (feature; DEC-1, DEC-3, T4), after 1.1. Files:
  `tests/feature/write_rule_hidden_referrers.feature` (copied from
  [features/](features/write_rule_hidden_referrers.feature)),
  `tests/feature/test_write_rule_hidden_referrers.py` (new): a `ToyService` with a write rule and a
  delete rule on `Shelf` (`find(Book, shelf=new.id)` or `any_hidden_referrer(Book, "shelf")`
  refuses), the held-isbn rule for the last scenario, `tests/scene.py`'s `ban_reading` (it bans
  `ada`, so the feature's Bob is the scene's `ada`, banned after the books are stored). Test first:
  the scenarios, red before 1.1 (no such method). Accept: every scenario passes; the refusals'
  bodies hold no IRI of `b2`.
- [x] 1.4 Docs (docs; D-5, DEC-3, DEC-9, RISK-1, RISK-6, RISK-7). Files:
  `docs/modules/ROOT/pages/user-manual/access.adoc`: l.428 "A model of a derived class is found by
  its own class only." becomes "A model of a class derived from `cls` is found too." (one line,
  DEC-9); a subsection after [#find], "Refuse while a hidden aggregate refers to the root", with the
  two-call rule, why `find` stays blind, that derived classes count, that a reference held by a part
  is not seen, and that any referrer the same unit of work changed earlier (moved onto the root, or
  edited while on it) is missed (RISK-7). `docs/modules/ROOT/pages/user-manual/test.adoc`: the fake's `root=` and its derived-class
  matching. `docs/modules/ROOT/pages/architecture/access-control.adoc`: a row of the hidden-things
  table for a write rule's `any_hidden_referrer` (neither listed nor counted; answers yes or no), and
  beside the paragraph of what is accepted, RISK-1 and RISK-6. `CHANGELOG.md` *Unreleased*: *Added*
  and *Fixed* (D-5). Accept: the new row says why this call may narrow by class and slot while the
  `referrers` count may not (l.214): the consumer's code fixes the class and slot, and the writer
  cannot vary them; the checker runs `make check-docs` green; no consumer term.
- [x] 1.5 Gate and PR (lead). Scenario-map rows for T1 to T7 and T3b; `make check-all` once, in the
  background; `make reindex` and GitNexus `detect_changes` before the last commit; PR into
  `develop` naming #652 and `catalogue-port` (DEC-7). Accept: green; the PR body has Why, What,
  how tested, Trace.

## Open items (R-0012)

- [x] (1.4): `user-manual/access.adoc` l.428 wrongly says `find` matches a derived class's
  model "by its own class only" (the real `find` matches the family, `listing.py` l.536); fixed in
  1.4 as one line (DEC-9).
- [x] (owner): DEC-1 to DEC-9 and the scenarios decided by the owner on 2026-12-01, as
  recommended (`evidence/signoff.md`).
- [x] (lead, after merge): commented on #652 with the call and the two-call rule on 2026-12-02;
  the consumer note (`evidence/consumer-note.md`) was sent on 2026-12-02 as
  meaningfy-ws/mapping-workbench-v2#253. It points P-8, the fragment lock of
  `v2-06-coverage-and-checks` (task 4.2, not yet built), at the new call, which closes its N-2.
- [x] (lead): told the `catalogue-port` session on 2026-12-02 (its access-control.adoc row rebases
  on this one; T1 and T4 guard `Session.find`'s port parity, RISK-2).
- [x] (owner): the review findings under the floor (design.md D-11: W1 to W4, S6 to S9, S11) are
  filed as one follow-up issue, #692, by the owner's choice on 2026-12-02. W1 comes first: it
  guards RISK-2 before `catalogue-port`'s port lands.

## Roadmap

- [x] 0.1 · [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.5

## Verification

`openspec validate write-rule-hidden-matches --strict`; T1 to T7 green; `make check-all` and
`make check-docs` green at 1.5; the clarity gate by a fresh reviewer (`evidence/clarity-gate.md`).
