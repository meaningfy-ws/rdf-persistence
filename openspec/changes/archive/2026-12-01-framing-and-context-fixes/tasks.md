> Derives from: EPIC `framing-and-context-fixes` (proposal.md), issues #640 and #612. Decisions: DEC-1 to DEC-12 (proposal.md), D-1 to D-8 (design.md); re-planned 2026-12-01 (DEC-3, DEC-9, D-5 withdrawn).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (the edited test file only, red first, then green) and
`make lint`; task gate `make lint check-quality`, in the background, after the edited test files
are green; commit body `Refs: framing-and-context-fixes <task> <D-n>`. Builders never commit,
never run by hand `make test-fast`, `make test`, `make test-changed`, `make check-all`,
`make test-seed` or `pytest --testmon`; wait for a long command through its completion notice,
never `tail --pid`, `tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs
`make generate` or `uv sync` in a shared worktree. Tests follow `develop/agents.adoc#brief`: no
real sleeps, one assert per idea, a positive and a negative case per guard. One stage, one PR.
DEC-1 to DEC-10, RISK-1 to RISK-6 and the scenarios were decided by the owner on 2026-12-01, as
recommended; the re-plan of the same day (inputs/qa.md Q-14 to Q-18) added DEC-11, DEC-12 (the
owner's choice against the recommendation), RISK-7 and D-8, and withdrew DEC-3, DEC-9, D-5 and
RISK-2. The scenarios are unchanged.

**`rp-manifest.json` inputs.** Task 1.5 edits
`rdf_persistence_generation/extensions/jsonld_context.py`, part of the generator package, which is
an input of **every** `rp-manifest.json` (for one, `rdf_persistence/api/entrypoints/generated/rp-manifest.json`):
until `make generate` runs, every pytest session in that worktree stops. The lead does 1.5 alone,
in its own worktree (`.worktrees/framing-and-context-fixes-context`, branched from the stage
branch), runs `make generate` there, and merges it into the stage branch only after 1.4 is
accepted. No other task edits a manifest input (no schema, `schema.py` or `schema_structure.py`
change).

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): each builder lists
its new test ids in its report; the lead adds the rows in 1.6, naming each new spec scenario.

## 0. Before the stage

- [x] 0.1 Branch `fix/framing-and-context-fixes` from `develop`; re-read the anchors of
  [inputs/code-facts.md](inputs/code-facts.md); `make reindex`; GitNexus impact on
  `Documents.frame`, `triples_of`, `Documents.expand_iri` and `ToolkitContextGenerator.visit_slot`
  (a HIGH or CRITICAL result goes to the owner). Accept: `pyproject.toml` still pins
  `pyld==3.3.0`; the call sites match code-facts.

## 1. Stage 1: framing that survives concurrency, and a context that keeps `@id`

Wave A: 1.1 (builder) ∥ 1.5 (lead, own worktree). Wave B: 1.2. Wave C: 1.3 ∥ 1.4. Wave D: merge
1.5, then 1.6.

- [x] 1.1 The race, red (delivered: red 19 runs in 20, accepted by the owner, evidence/reproduction-640.md; tests; [D-2](design.md#d-2), DEC-4). Files: `tests/pyld_race.py` (new),
  `tests/unit/api/test_documents_threads.py` (new, T2: the toy `Documents` and stored book of
  `tests/unit/api/test_documents.py`). No production change. T2 covers `Documents.frame` only;
  T1 and the `framed_body` case are dropped (owner, 2026-12-01: red 1 and 2 runs in 10; T3 and T5
  cover them). `race` runs 8 × 50 calls, a fresh `Documents` per test (re-plan Q-16). Accept: T2
  fails on unchanged code 10 runs in 10 with `KeyError`, `RuntimeError` or `StopIteration`
  from `cachetools` in the returned list (the report quotes one); the tiny-cache fixture is
  undone by `monkeypatch`; it runs under 5 s.
- [x] 1.2 The lock and the term map (services; [D-1](design.md#d-1), [D-8](design.md#d-8),
  DEC-1, DEC-2, DEC-11, DEC-12; re-planned 2026-12-01), after 1.1. Files:
  `rdf_persistence/persistence/services/jsonld.py` (the lock, the four mirrors, `TermMap`,
  `term_map`), `rdf_persistence/api/services/documents.py` (the import; the `TermMap` built in the
  constructor; `expand_iri` and `_unknown` look it up; `framed_body` unchanged),
  `tests/unit/persistence/test_jsonld_threads.py` (new, T3), `tests/unit/persistence/test_jsonld_terms.py`
  (new, T10). Test first: T3 (red: no mirror; `expand_iri` calls pyld) and T10 (red: no
  `TermMap`). Accept: T2, T3, T10 pass; `grep -rn "from pyld\|import pyld" rdf_persistence` lists
  `persistence/services/jsonld.py` only; `tests/unit/persistence/test_jsonld.py`,
  `test_jsonld_adversarial.py` and `tests/unit/api/test_documents.py` pass unchanged.
- [x] 1.3 The import contract (architecture; [D-6](design.md#d-6), DEC-2), after 1.2. Files:
  `.importlinter` (`pyld-only-through-the-jsonld-module` as D-6 states it),
  `tests/unit/tooling/test_import_contracts.py`
  (T4, positive and negative). Accept: T4 passes; `make check-architecture` green.
- [x] 1.4 Concurrent reads end to end (feature; [design.md#tests](design.md#tests) T5,
  [D-2](design.md#d-2), DEC-4), after 1.2. Files:
  `tests/feature/concurrent_reads.feature` (copied from
  [features/concurrent_reads.feature](features/concurrent_reads.feature)),
  `tests/feature/test_concurrent_reads.py` (new; the toy service through `httpx.AsyncClient` on
  the ASGI app, requests sent together with `asyncio.gather`, the tiny-cache fixture of 1.1).
  Accept: every scenario passes; a red one with no production change to make stops the builder
  and goes to the lead.
- [x] 1.5 The identifier keeps its term (generator; [D-3](design.md#d-3), [D-4](design.md#d-4),
  DEC-5, DEC-6). Lead alone, own worktree (manifest note above). Files:
  `rdf_persistence_generation/extensions/jsonld_context.py`,
  `tests/generator/feature/context_identifier_term.feature` (copied from
  [features/context_identifier_term.feature](features/context_identifier_term.feature)),
  `tests/generator/feature/test_context_identifier_term.py` (new; pytest-bdd
  `scenarios("context_identifier_term.feature")` with its own steps writing a tiny schema to
  `tmp_path` and calling `render_context`, as `test_dependent_aggregates_generation.py` binds its
  feature: these scenarios are T6 to T8),
  `tests/generator/integration/test_generated_artefacts.py` (T9). Then `make generate`;
  `make refresh-golden` only if an extension golden moved. Accept: T6 to T9 pass; `git diff --stat`
  of the generated tree shows only what D-4 lists (the API and the toy services `context.jsonld`,
  the manifests' hashes); `make check-quality` green.
- [x] 1.6 Docs, CHANGELOG, map (lead; [D-7](design.md#d-7), DEC-7, DEC-10), after the merge of
  1.5. Files: `CHANGELOG.md` (*Unreleased* → *Fixed*: #640, naming 0.20.0 to 0.23.0; #612,
  naming 0.21.0 and 0.22.0, 0.23.0 by import order; a consumer regenerates to get the fixed
  context), `docs/modules/ROOT/pages/architecture/api.adoc` and
  `docs/modules/ROOT/pages/architecture/generation.adoc` (what D-7 lists),
  `tests/audit/scenario-map.csv` (a row per new test, T6 to T8 by scenario name). Accept: `make check-docs` and
  `make check-map` green; no consumer term in the pages.

## Roadmap

- [x] owner confirms DEC-1 to DEC-10, RISK-1 to RISK-6 and the scenarios · [x] 0.1 · [x] re-plan (gated 9.0) · [x] 1.1 ·
  [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.5 · [x] 1.6 · [x] review (SMALL: one pass) ∥ checker ·
  [x] fix to the floor · [x] `make check-all` (twice) · [x] PR #660, archive #661 · [ ] release
  (the owner's: the entries sit under *Unreleased*; release-please #638 proposes 0.24.0, not
  0.23.1) · [x] the issue todos (but the consumer trace)

## Open issues

Each is a todo: what is to be done, and why.

- [x] **Owner confirms DEC-1 to DEC-10 and RISK-1 to RISK-6**: decided by the owner on
  2026-12-01, as recommended (DEC-10: the supported import path). Why: the planner proposed them
  without the owner.
- [x] **Owner signs off the scenarios** of `features/*.feature` and the spec deltas: signed off on
  2026-12-01 ([evidence/signoff.md](evidence/signoff.md)). Why: they are what the stage must prove.
- [x] **The 0.21.0 batch write has no CHANGELOG entry at all** (evidence/root-cause-612.md). Why:
  out of DEC-7's scope; the owner decides whether the 0.23.1 notes mention it or an issue is
  filed. Done: the owner chose the notes; one *Unreleased* entry names it (2026-12-01).
- [x] **Term collisions between non-identifier slots** (`rp_path` of the two batch slots). Why: a
  Rabbit-hole of this EPIC; file an issue if the owner wants a general rule. Done: #663.
- [x] **#640 and #612**: commented on both (2026-12-01); they close when develop reaches `main`
  (`Closes` acts only on the default branch). Was: when the PR merges, comment with the fix (DEC-1, DEC-5), the release
  (0.23.1) and that a consumer regenerates its context; let the PR close both. Why: the reporter
  waits on them.
- [x] **pyld 3.3.0 cannot process the API and toy services contexts** (done: #664) (`invalid scoped
  context` on the `content_type` terms, `context.jsonld` l.373-379; found by the re-plan gate).
  No `Documents` loads them today, so nothing fails; a consumer whose `Documents` context imports
  the API schema would now fail at start (RISK-8). Why: a generated artefact pyld rejects is a
  generator bug; the owner decides whether to file an issue.
- [ ] **Consumer trace (D-12)**: tell the first consumer's upgrade change the toolkit change id
  `framing-and-context-fixes` and the release 0.23.1. Why: its upgrade hit both issues.

## Verification

Builders: their test files, `make lint check-quality`. The lead: `make check-all` on the merged
head (no adapter change, so no `make test-containers`); the checker: `make check-docs`,
`make check-map`; `openspec validate framing-and-context-fixes --strict`. Success: T2 red
before 1.2 and green after; T3 to T10 green; the generated diff as D-4 lists. Failure shows as a
green T2 on unchanged code (the reproduction did not hold: the builder stops and reports),
a T5 500, or a generated diff beyond D-4's: more than two added terms in each of the API and toy
services contexts, or any other generated file besides the manifests' hashes and the rows
package D-9 regenerates.
