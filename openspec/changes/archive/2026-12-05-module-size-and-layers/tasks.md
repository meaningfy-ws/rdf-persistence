> Derives from: EPIC `module-size-and-layers` (proposal.md), issues #630 and #629. Decisions: DEC-1 to DEC-15 (proposal.md), D-1 to D-14 (design.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names
(a pure move is proved by the existing tests passing with only their imports changed); narrow
checks `uv run pytest <file>` (red first, then green) and `make lint`; task gate
`make lint check-quality` once the edited test files are green (P-0049: no `make test-changed`, no
`make test-seed`); commit body `Refs: module-size-and-layers <task> <D-n>`. One stage, one PR.

**Builder guards (paste word for word into every brief):** never run by hand `make test-fast`,
`make test`, `make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for
a long command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a
`timeout` around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree.
Builders never commit. Edit in place (Edit or Serena), never `sed -i` or a heredoc rewrite.

**`rp-manifest.json` inputs.** Stages 1 and 2 edit no manifest input (no generator module, no
technical schema, neither `schema.py` nor `schema_structure.py`). Stage 3's task 3.1 edits five
technical schemas under `rdf_persistence/model/technical/{core,access,events}/`, their
`[tool.rp-generate]` rows and `rdf_persistence/schema/services/schema.py` (an input of every
manifest): until `make generate`
runs, every pytest session in that worktree stops. The lead does 3.1 alone, in the stage's own
worktree, runs `make generate`, `make refresh-surface` and `make refresh-snapshot` there, and
commits before any builder starts.

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): every new test gets
its row, each new or modified spec scenario is named by at least one row, a removed test's rows
go. A builder lists its new and removed test ids in its report; the lead edits the map in the
stage's last task.

**GitNexus.** At each stage start the lead runs `make reindex` and GitNexus impact on the symbols
the stage moves; a HIGH or CRITICAL rating goes to the owner unless every importer is inside
`rdf_persistence/`, `rdf_persistence_generation/` or `tests/` (pre-approved by the owner on
2026-12-01, for this change only, as `uml-converter-followups` D-4). `detect_changes` before the stage's
last commit.

## 0. Before the change

- [x] 0.1 The owner confirms DEC-1 to DEC-15 and signs off the scenarios: done on 2026-12-01,
  as recommended ([evidence/signoff.md](evidence/signoff.md); each answer in `inputs/qa.md`).

## 1. Stage 1: the guards

Branch `refactor/module-size-and-layers` from `develop`. Wave A: 1.1 ∥ 1.2 ∥ 1.3 ∥ 1.4 (no shared
file but `scenario-map.csv`, which only the lead edits). Wave B: 1.5.

- [x] 1.1 The size guard (tooling; [D-1](design.md#d-1) to [D-3](design.md#d-3), DEC-2 to DEC-4).
  Files: `tests/unit/tooling/test_module_size.py` (new); `tests/generator/unit/test_uml_module_size.py`
  (removed). The 37 ceilings come from [inputs/ceilings.md](inputs/ceilings.md#the-ceiling-list-of-stage-1-dec-3-designmdd-3);
  a ceiling G4 finds moved on the branch head is replaced by the measured lines G4 prints. Test first: G1, G2, G3, G5 on
  `tmp_path` trees (red: the module does not exist), then G4 on the real tree. Accept: G1 to G5
  pass; `CEILINGS` holds 37 entries whose paths match the survey's §1 rows but the exempt root
  (any other difference is in the report); no entry below `uml/`; the file is at most 300 lines.
- [x] 1.2 The converter's sibling contracts (tooling; [D-4](design.md#d-4), [D-5](design.md#d-5),
  DEC-5). Files: `.importlinter` (six contracts after `uml-passes-are-pure`, each with a comment
  citing this change), `tests/import_contracts.py` (`root_package` keyword),
  `tests/generator/unit/test_uml_package_contracts.py` (new). Test first: C1 (red: no contract
  names `adapters.qea`), C2 (red: the contracts are absent). Accept: C1, C2 pass;
  `make check-architecture` green; every existing caller of the helpers unchanged and
  `tests/unit/tooling/test_import_contracts.py` green.
- [x] 1.3 The signature test fails on a missing pass (tooling; [D-6](design.md#d-6)). File:
  `tests/generator/unit/test_uml_pass_signatures.py`. Test first: C3, a case that lists a missing
  pass and expects `pytest.fail` (red: it skips). Accept: C3 passes; every listed pass is found
  (no skip in the file's run).
- [x] 1.4 The packaging test names `rp-uml2linkml` (tooling; [D-7](design.md#d-7)). File:
  `tests/unit/package/test_packaging.py`. The test pins a fact that already holds, so it is green
  on arrival; its negative case is shown by the builder once, by running it with the expected line
  misspelt (red), and reported. Accept: C4 passes on the real wheel.
- [x] 1.5 Map, docs, #629 (lead; [design.md#test-design](design.md#test-design), DEC-6). Files: `tests/audit/scenario-map.csv` (three rows out, a row per
  new test, the six scenarios of "A module holds at most 300 lines" named),
  `docs/modules/ROOT/pages/develop/index.adoc` (one sentence: modules at most 300 lines, the
  ceiling list in `tests/unit/tooling/test_module_size.py`, and how to raise a ceiling).
  Accept: `make check-map`, `make check-docs` green; then the stage loop: review (one L2+L3 pass)
  ∥ checker, fix to the floor, `make check-all`, PR.

## 2. Stage 2: the library's direction, declared

Branch `refactor/module-size-and-layers-stage-2` from `develop` after stage 1 merged. Wave A: 2.1.
Wave B: 2.2 ∥ 2.3.

- [x] 2.1 The contracts in the owner's order, with the waiting list (tooling;
  [D-8](design.md#d-8), [D-9](design.md#d-9), DEC-6, DEC-12). Files: `.importlinter`,
  `tests/import_contracts.py` (constants; `scratch_config` empties `ignore_imports`),
  `tests/unit/package/test_theme_contracts.py`, `tests/unit/package/test_technical_split.py`
  (TC-10 rewritten; the `entrypoint-direct` case unchanged until 3.1). Test first: L1 (red:
  today's list), L2 and L3 (red: today's direction), L5 (red: no list). Accept: L1, L2, L3, L5
  pass; the rewritten tests of [design.md#test-design](design.md#test-design) pass in their new
  form; `make check-architecture` green with the waiting list of
  [inputs/ceilings.md](inputs/ceilings.md#the-waiting-list-of-stage-2-designmdd-8) (all 20 pairs on
  the adapters contract, the 9 same-theme pairs on `themes-layered`); 4/4 is untouched (D-8).
- [x] 2.2 The words (docs; DEC-6, [D-10](design.md#d-10)). Files:
  `docs/modules/ROOT/pages/architecture/index.adoc` (around line 523),
  `docs/modules/ROOT/pages/develop/index.adoc` (line 41), `docs/modules/ROOT/pages/questions.adoc`
  (line 38), `AGENTS.md` principle 1, `openspec/config.yaml` (`context:`, the layer order).
  Principle 1 says, per DEC-14 (b): the direction `entrypoints → services → adapters → domain`;
  only services import adapters; an adapter never imports a service or an entrypoint; the
  toolkit's own entrypoints import no adapter code but an adapters layer's generated models and
  `core.adapters.telemetry`; a consumer's composition root wires the adapters; the gap sentence
  and "to be aligned by #630" go, and the waiting list is named until stage 3 empties it. Test first:
  none (prose); `make check-docs` is the check. Accept: no page says `entrypoints | adapters`;
  each names `entrypoints > services > adapters > domain` and the two exceptions;
  `make check-docs`, `make check-bindings` green.
- [x] 2.3 Map (lead; [design.md#test-design](design.md#test-design), DEC-6). File: `tests/audit/scenario-map.csv` (a row per new test; every scenario of
  the modified requirement named). Accept: `make check-map` green; then the stage loop as 1.5.

## 3. Stage 3: the library's direction, held

Branch `refactor/module-size-and-layers-stage-3` from `develop` after stage 2 merged. Wave A: 3.1
(lead, alone). Wave B: 3.2. Wave C: 3.3 (it shares `redis_events.py` with 3.2). Wave D: 3.4.

- [x] 3.1 The technical models move down (model; [D-11](design.md#d-11), [D-13](design.md#d-13),
  DEC-8, DEC-12). Lead. Files: the five schemas of
  [D-11](inputs/plan-detail.md#d-11-the-technical-schemas-of-stage-3) (three renamed, each
  `python_package` annotation), their `[tool.rp-generate]` rows in `pyproject.toml`,
  `rdf_persistence/schema/services/schema.py` (`ACCESS_SCHEMA`, `EVENTS_SCHEMA`: an
  `rp-manifest.json` input), `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml:24` and
  `rp_api_settings.yaml:19` (their imports pointed at the new schema names; each renamed schema's
  `name:` follows its file), every importer of the five generated modules (Serena or `ast-grep`,
  imports only), every test and page of
  [plan-detail.md's list](inputs/plan-detail.md#d-11-the-tests-and-pages-that-name-the-moved-packages-not-imports)
  with its new value (`test_hard_check.py:1253-1255,1388-1405`, `test_boundary_check.py:803,829-833`,
  `test_components_folder.py:13,15`, whose served folders of `access` and `events` move,
  `layout_table.py:288,289,341-353,362-369`, `test_shape_snapshot.py:45,46,49,50`,
  `generation.adoc:364-365,396`, `howto/generate.adoc:146-147`), `rdf_persistence/__init__.py`'s
  lazy table, `.importlinter` (the 13 waiting pairs whose target is a moved model go, from both
  contracts that list them; 4/4 gains `allow_indirect_imports = true` and its
  `adapters.generated` ignore, D-8), `tests/unit/package/test_technical_split.py` (L4: the
  `entrypoint-direct` case now keeps 4/4; new planted cases: an entrypoint importing
  `access.adapters.jwks` breaks 4/4; an entrypoint importing a service that imports an adapter
  keeps it), `docs/modules/ROOT/pages/architecture/generation.adoc` lines 340 to 384 and
  `tests/unit/testkit/test_shape_snapshot.py:46,50` (in the same list). The `rp-generation`
  delta's scenarios hold from this task on. Then `make generate`,
  `make refresh-surface`, `make refresh-snapshot`. Test first: L4 (red: 4/4 breaks on
  `adapters.generated` and on the indirect chain). Accept: L4 and L5 green;
  `make check-generated` shows only moved files and manifests; the served OpenAPI golden,
  contexts and TypeScript unchanged; `public-surface.json` and the shape snapshot change only
  module paths; `make check-architecture` green (no unmatched ignore); the affected unit files
  green.
- [x] 3.2 Telemetry moves to `core/adapters/` (adapters; [D-8](design.md#d-8),
  [D-12](design.md#d-12), DEC-10, DEC-13). Files: `rdf_persistence/core/services/telemetry.py` →
  `rdf_persistence/core/adapters/telemetry.py` (content unchanged), its 23 importers and their
  tests (imports only; `api/entrypoints/kit.py` and `problems.py` included), `.importlinter` (the
  waiting list's 4 pairs with target `core.services.telemetry` go; 4/4 gains the telemetry
  ignore), `tests/unit/package/test_technical_split.py` (L4's telemetry case). Test first: L4's
  telemetry case (red: 4/4 breaks on `core.adapters.telemetry`); L5 red for the 4 pairs. Accept:
  no module imports `core.services.telemetry`; L4, L5 green; `make check-architecture` green; the
  test files of the 23 importers green.
- [x] 3.3 Ports and the verifier's policy (adapters; [D-12](design.md#d-12), DEC-9, DEC-11).
  Files: `rdf_persistence/events/adapters/ports.py`, `rdf_persistence/access/adapters/ports.py`
  (new), `rdf_persistence/events/services/events.py`, `rdf_persistence/access/services/tokens.py`,
  `rdf_persistence/events/adapters/redis_events.py`, `rdf_persistence/access/adapters/jwks.py`, the
  29 Python and 5 AsciiDoc constructions of `JwksTokenVerifier` that omit `iris`, each listed in
  [inputs/ceilings.md](inputs/ceilings.md#jwkstokenverifier-constructions-without-iris-task-33-dec-11)
  (among them `docs/modules/ROOT/examples/getting-started/library_app.py:47`; the ADR and the
  keyword table stay, as that list says), the last 3 waiting pairs (`jwks` → `tokens`, `jwks` → `iris`, `redis_events` → `events`). Test first: in `tests/unit/access/test_jwks.py`, that
  `JwksTokenVerifier(issuer, audience, roles_claim)` without `iris` raises `TypeError` naming
  `iris` (red: it defaults); L5 red for the pairs. Accept: those pass; `make check-quality` (mypy)
  green with no `cast`; every verifier test passes with `iris=DEFAULT_IRIS` added and nothing else
  changed.
- [x] 3.4 The list is empty; the record (lead or tooling builder; DEC-1). Files: `.importlinter`
  (the two `ignore_imports` blocks and their comment go), `tests/unit/package/test_theme_contracts.py`
  (L6), `CHANGELOG.md` (*Unreleased*: *Changed* lists each moved module old → new, and
  `JwksTokenVerifier`'s required `iris`, marked BREAKING, and the three renamed schemas, marked
  BREAKING with one migration line each, old import → new import, DEC-15),
  `tests/audit/scenario-map.csv`.
  Test first: L6 (red while a pair remains). Accept: L6 green; `make check-architecture`,
  `make check-map` green; then the stage loop as 1.5, plus `make test-containers` (adapters
  changed).

## Roadmap

- [x] 0.1 · [x] 1.1 ∥ 1.2 ∥ 1.3 ∥ 1.4 · [x] 1.5 · [x] stage-1 review ∥ checker · [x] fix ·
  [x] `make check-all` · [x] PR 1 (#757) · [x] 2.1 · [x] 2.2 ∥ 2.3 · [x] stage-2 review ∥ checker ·
  [x] fix · [x] `make check-all` · [x] PR 2 (#795) · [x] 3.1 · [x] 3.2 · [x] 3.3 · [x] 3.4 ·
  [ ] stage-3 review (the full LARGE set) ∥ checker · [ ] fix · [ ] `make check-all`,
  `make test-containers` · [ ] PR 3 · [ ] the issue todos below

## Open issues

Each is a todo: what is to be done, and why.

- [x] **Owner confirms DEC-1 to DEC-15 and RISK-1 to RISK-7** (task 0.1): accepted on
  2026-12-01, as recommended.
- [x] **Owner signs off the scenarios** of `features/module_size_and_layers.feature` and the
  three spec deltas: signed off on 2026-12-01.
- [x] **Owner confirms the GitNexus pre-approval** (preamble): HIGH or CRITICAL pre-approved on
  2026-12-01 for in-repository importers, for this change only.
- [x] **#629** (posted after stage 1): when stage 1 merges, comment which items this change closed (the six contracts,
  the signature test, the packaging test), that the `uml-layers` pin already existed
  (`test_uml_passes_pure.py::test_only_services_import_adapters_never_the_reverse`), and that the
  rest goes to the review-floor sweep. Why: DEC-5 splits the issue.
- [ ] **Review-floor sweep**: the lead checks that its change takes #629's counting test, Structure
  and Docs items (`models/dump.py` included). Why: DEC-5 leaves them there; unclaimed, they are lost.
  Checked 2026-12-05: `review-floor-sweep` (archived 2026-12-02) explicitly left #629 out (its
  proposal, No-gos), so these converter items (`uml/`) are unclaimed; #629 stays open and holds them.
  To do: give them a change of their own (SMALL, the converter), or fold them into the next change
  that edits `uml/`.
- [x] **Follow-up issues F1 to F7** ([design.md#follow-ups](design.md#follow-ups)): open one issue
  each, in DEC-7's order (confirmed by the owner on 2026-12-01). Why: #630 asks for "one or more
  OpenSpec changes"; this change installs the list they empty. Done 2026-12-05: F1 and F2 are the
  planned changes `split-the-session` (B4) and `split-the-api-kit` (B6); F3 to F7 are #818 to #822.
  #695 and #698, which the backlog had folded here, were commented to F3 (#818) and B6.
- [ ] **Consumer trace (D-12)**: tell the first consumer's maintainers the release that carries
  stage 3: `JwksTokenVerifier`'s `iris` is required (they already pass it) and the moved deep
  paths. Why: RISK-2, RISK-6. The note is drafted (2026-12-05); the owner chooses its channel and
  sends it with the release that carries stage 3 (the first after 0.30.0).
- [ ] **skillery-feedback (optional)**: cosmic-python places abstractions in `adapters/`, this
  repository keeps Protocols in `services/` (DEC-9; already noted as S8-S4 of
  `uml-converter-followups`). Why: the skill and the repository disagree.
- [x] **#630**: when stage 3 merges, comment the follow-up issue numbers and let the PR close it.
  Done 2026-12-05: commented and closed by the lead (the PR referenced it without closing it).
- [x] **`tenant-prefix-registry`'s structure debt** (carried by `split-the-api-kit`, B6, whose
  PLAN names `prefix_routes.py`, `read_model` and `declares_prefixes`) (its full review, under the floor; archived
  `2026-12-02-tenant-prefix-registry`, `design.md` DD-12, DD-13): when `router.py` and `openapi.py`
  are split, move `read_model` out of `router.py` so `api/entrypoints/prefix_routes.py` imports it at
  the top (today a local import hides a cycle); make public, or move into the split's route-docs
  module, the eight private `openapi.py` helpers `prefix_routes.py` imports (`_ref`, `_media`,
  `_problem`, `_success`, `_body`, `_AUTHENTICATED`, `_IN_A_TENANT`, `_WRITES`); and give the
  "schema has `PrefixDeclaration`" test one home (`declares_prefixes(view)` in
  `collaboration/services/prefixes.py`) for its three callers. Why: these are the files this change
  splits; fixed before, they would move twice.

## Verification

Builders: their edited test files and `make lint check-quality`. The lead, per stage: `make
check-all` on the rebased head (stage 3 also `make test-containers`); the checker:
`make check-docs`, `make check-map`; `openspec validate module-size-and-layers --strict`.
Success: G1 to G5, C1 to C4, L1 to L6 green, every other test unchanged but for imports and the
verifier calls, the goldens untouched. Failure shows as a red guard on the real tree, a BROKEN
contract, an unmatched ignore, or a generated diff beyond moved files. The PLAN is gated
(`evidence/clarity-gate.md`).
