# Clarity gate log

run 0 (planner self-check), 2026-12-01, 8.9/10

The lead runs the real gate with a fresh reviewer afterwards.

## Run 0 scores (`design.md` + `tasks.md`)

| Criterion | Weight | Score | Note |
|---|---|---|---|
| Actionability | 0.25 | 9 | every task names files, the failing test first and its acceptance |
| Specificity | 0.20 | 9 | 300 lines, 37 ceilings (measured at the stage start, D-3), 20 pairs by kind, 13/4/3 per task, the six contract orders |
| Consistency | 0.15 | 8.5 | DEC-n decided once in the proposal; design restates a few as context lines |
| Structure | 0.15 | 9 | tables for contracts, moves, errors, tests, rewritten tests, follow-ups |
| Disambiguation | 0.15 | 9 | 7 anti-patterns, 17 error rows, 4 worked examples (LARGE minimums 5/5/3); attack A1 to A14 folded in |
| Reference clarity | 0.10 | 8.5 | deep links to `design.md#d-n`, the survey's sections and the code lines |

Weighted: 2.25 + 1.80 + 1.275 + 1.35 + 1.35 + 0.85 = 8.875, read as 8.9.

## Gaps folded in (R-0005, no re-run)

- Tasks 1.5 and 2.3 had no `design.md` anchor: both now cite `design.md#test-design` and DEC-6.

## Gaps left for the real gate

- The proposal's *Impact* says "about 40 modules" for stage 3's importers; the exact list is
  produced by task 3.1's `ast-grep` run, not by the PLAN.
- The concern counts of the survey are estimates from top-level definitions (marked as such);
  they bind no task here, only the follow-ups' own module maps.
- RISK-7 (served output derived from a package path) cannot be closed without `make generate`;
  task 3.1's acceptance holds it.

## Independent gate

- run 1, 2026-12-01, 8.5/10, fail

Reviewer: independent, scored before reading this file. Checked on `6561fd18a` with throw-away
probes in `temp/` (`gate_count.py`, `gate_jwks.py`, `gate_stage1.ini`, `gate_stage2.ini`,
`gate_stage3_sim.ini`, run through `lint-imports` 2.11).

| Criterion | Weight | Score | Note |
|---|---|---|---|
| Actionability | 0.25 | 9 | every task names files, test first, acceptance |
| Specificity | 0.20 | 9 | counts verified: 42 over 300, 38 hand-written, 20 import lines in 7 adapters, split 13/4/3 |
| Consistency | 0.15 | 8 | import-linter version cited as 2.6 against the 2.11 pin; "every importer" against file lists that miss non-import references |
| Structure | 0.15 | 9 | tables throughout |
| Disambiguation | 0.15 | 6.5 | the indirect-import case of contract 4/4 and the entrypoints' telemetry import are missing: task 3.1 and 3.2 cannot go green as written |
| Reference clarity | 0.10 | 9 | deep links; pyproject:53 and the test names checked |

Weighted: 2.25 + 1.80 + 1.20 + 1.35 + 0.975 + 0.90 = 8.475, read as 8.5.

Verified true: stage 1's six contracts are KEPT on today's tree; stage 2's contracts (new
`themes-layered` order, the adapters forbidden contract, services-no-entrypoints) with exactly the
20 pairs are KEPT; an unmatched ignore raises `MissingImport` by default in 2.11
(`application/contract_utils.py:37-92`, `contracts/layers.py:129`, `contracts/forbidden.py:48`);
a `.**` wildcard ignore parses and matches; all five schemas carry `python_package`, and
`generated_folder` follows it (`schema.py:70-81`).

Gaps:

- **A** (`design.md#d-8`, `tasks.md` 3.1) Contract 4/4 is `forbidden`, and `allow_indirect_imports`
  defaults to false (`importlinter/contracts/forbidden.py:47`). Once services import
  `adapters.generated` (3.1) or `core.adapters.telemetry` (3.2), every chain entrypoint → service →
  adapter breaks 4/4; the wildcard ignore removes direct edges only. Simulated on today's tree
  (`temp/gate_stage3_sim.ini`): BROKEN through `api.entrypoints.auth` → `access.services.access`,
  `kit` → `collaboration.services.*`, `service` → `access.services.identity`/`tokens`, and more.
  Fix: D-8 sets `allow_indirect_imports = true` on 4/4 (stage 2 or 3.1), with a planted test
  "entrypoint → service → adapter keeps 4/4".
- **B** (`proposal.md` DEC-10, DEC-12; `tasks.md` 3.2) `api/entrypoints/kit.py:68` and
  `api/entrypoints/problems.py:33` import `core.services.telemetry`; after DEC-10 they import
  `core.adapters.telemetry`, a hand-written adapter module that DEC-12's `adapters.generated`
  exception does not cover, so 4/4 breaks directly. Telemetry imports `opentelemetry`, so it cannot
  go to `domain`. Fix: an owner decision with options (a named 4/4 exception for
  `core.adapters.telemetry`; entrypoints reach telemetry through a service; AGENTS.md's "an
  entrypoint acting as the composition root" allowance in place of DEC-12), then record it in
  DEC-12 and 3.2.
- **C** (`tasks.md` 3.3) The verifier's call sites without `iris` are more than the task lists: 29
  Python sites (some through `**kwargs`) and 7 doc sites, among them
  `docs/modules/ROOT/examples/getting-started/library_app.py:47` (run by
  `tests/unit/api/test_library_app.py`), `howto/settings.adoc:102`, `user-manual/test.adoc:85`,
  `tests/e2e/world.py:81`, `tests/integration/identity/test_zitadel.py:28,89`,
  `tests/generator/e2e/test_generated_library_served.py:68`. Fix: list every file in 3.3 (and say
  whether `adr/adr-004-signing-algorithms.adoc:32` stays).
- **D** (`tasks.md` 3.1) Non-import references to the moved packages are outside "imports only":
  `docs/modules/ROOT/pages/architecture/generation.adoc:340,349,350,353,354,384` (the target table)
  and `tests/unit/testkit/test_shape_snapshot.py:46,50` (package constants). Fix: add both to 3.1's
  files.
- **E** (`design.md#d-8`) Cites "import-linter 2.6's `contracts/layers.py`, `forbidden.py`"; the
  lock pins 2.11. Unmatched means "not in the whole graph", so the cross-theme pairs in
  `themes-layered` (checked per container) are inert there. Fix: cite 2.11 and
  `application/contract_utils.py`; say which pairs each contract actually needs.
- **F** (`design.md#d-3`, `tasks.md` 1.1) The ceilings come from `temp/probe_sizes.py`, a
  gitignored file in the planning worktree only. Fix: print the measured lines from the guard's own
  `counted()` (G4's failure message), or commit the probe under the change's `evidence/`.
- **G** (`specs/rp-package-boundaries/spec.md`, `features/module_size_and_layers.feature`) No
  scenario for an entrypoint reaching an adapter through a service (passes under the owner's
  order) nor for an entrypoint using telemetry. Fix: add both rows once A and B are decided.

Accepted gaps: none (owner decides).

- run 2, 2026-12-01, 8.7/10, fail (the gaps of run 1 only)

Reviewer: independent, run 2, limited to run 1's gaps plus defects they exposed. Checked on
`6561fd18a`. Simulation: a throw-away copy of both packages in `temp/gate2_sim/` with stage 3's
end state applied (the five generated packages moved per D-11, `telemetry.py` to `core/adapters/`,
`events/adapters/ports.py` and `access/adapters/ports.py` with `Receive`, `EpochClock`,
`PrincipalIris`, `jwks` without its `iris.services` import, every importer rewritten), linted by
`lint-imports` 2.11 against the real `.importlinter` with D-8's stage-3 contracts
(`themes-layered` in the new order, the adapters contract, services-no-entrypoints, 4/4 with
`allow_indirect_imports = true` and both ignores), the waiting list empty: **18 kept, 0 broken**,
every contract, not only 4/4 (the two contracts sourced in `tests` left out; their files import no
moved module). No unmatched-ignore error. Controls: a planted `api.entrypoints.problems →
access.adapters.jwks` breaks 4/4; a planted `files.adapters.s3 → access.services.tokens` breaks the
adapters contract and `themes-ordered`. `probe_verifier_calls.py` finds the 29 Python calls;
`docs/**/*.adoc` holds the 5 listed calls. `openspec validate module-size-and-layers --strict`:
valid.

| Criterion | Weight | Score | Note |
|---|---|---|---|
| Actionability | 0.25 | 9 | 3.2 conditional on DEC-13, said so; 3.1's file list still misses tests that go red (H) |
| Specificity | 0.20 | 9 | 29/5 calls, 9/20 pairs, 13/4/3 split verified |
| Consistency | 0.15 | 8 | a truth scenario of `rp-generation` contradicted without a delta (I); DEC-8 "lowest" against D-10 "highest"; "every layer logs through" telemetry against 1/4 (K) |
| Structure | 0.15 | 8.5 | tables throughout; `design.md` 25,595 bytes against LARGE's 16,384 (J) |
| Disambiguation | 0.15 | 8.5 | A, B, G closed and simulated; AGENTS.md's composition-root clause left undecided (L) |
| Reference clarity | 0.10 | 9 | every anchor checked resolves (`ceilings.md` ×3, `attack.md`, survey §2.2, §2.4, seed #629) |

Weighted: 2.25 + 1.80 + 1.20 + 1.275 + 1.275 + 0.90 = 8.70.

Run 1's gaps:

- **A** closed: D-8 and 3.1 set `allow_indirect_imports = true` on 4/4; L4 has the indirect case;
  the full simulation keeps every contract.
- **B** closed: DEC-13 states options (a) to (c) with a recommendation; D-8, D-12, 3.2 carry (a)
  and say 3.2 is rewritten if the owner picks (b) or (c).
- **C** closed: `inputs/ceilings.md` lists 29 Python and 5 AsciiDoc calls and what stays (ADR,
  keyword table, `iri-policy.adoc`); counts verified.
- **D** partly open, see H: the two named files are in 3.1, others are not.
- **E** closed: D-8 cites 2.11 and `application/contract_utils.py:37-92`; 20 pairs on the adapters
  contract, 9 on `themes-layered`.
- **F** closed: `evidence/probes/probe_sizes.py` kept; D-3 lets G4's message print measured lines.
- **G** closed: spec scenarios "an entrypoint reaches an adapter through a service" and "an
  entrypoint logs through telemetry"; feature rows at lines 92, 96.

New gaps:

- **H** (`tasks.md` 3.1, 3.2) Non-import references to the moved packages that will go red and are
  in no task: `tests/generator/unit/test_hard_check.py:1388-1405` (TC-38, `TOOLKIT_PACKAGES`
  expects each schema's `python_package`), `tests/generator/unit/test_boundary_check.py:829-833`
  (TC-73 asserts the `access.services.generated` row is in `pyproject.toml`),
  `tests/unit/api/test_components_folder.py:13,15` (TC-54, served folders end in
  `services/generated`), `tests/unit/layout_table.py:288,289,362` (`PLACED` rows for
  `HttpSettings`, `LogContext`, `EventEnvelope` in `services`). Fix: add them to 3.1 (3.2 for the
  telemetry row) with the new expected values, and say in 3.1 that TC-54's folder moves.
- **I** (`openspec/specs/rp-generation/spec.md:316-319`) Scenario "a setting used by an adapter
  and by the service kit" says `HttpSettings` is in `rdf_persistence.core.services.generated` "and
  no entrypoint imports an adapters package"; stage 3 makes both false and the change has no
  `rp-generation` delta. Fix: add `specs/rp-generation/spec.md` (MODIFIED) to the change, landed
  in 3.1.
- **J** (`design.md`) 25,595 bytes, over LARGE's 16,384 (and VERY LARGE's 24,576). Fix: move the
  rewritten-tests table and the error rows that restate tasks to `inputs/`, or trim restated
  context lines, to ≤ 16,384.
- **K** (`proposal.md` DEC-8; `specs/rp-package-boundaries/spec.md:12`) DEC-8 says "the lowest
  layer every user may import (the spec's own placement rule)", D-10 and the delta say "highest".
  The delta says telemetry is the module "which every layer logs through", but 1/4 forbids the
  domain any adapter. Fix: DEC-8 reads "highest"; the delta reads "which services, adapters and
  entrypoints log through".
- **L** (`tasks.md` 2.2; `AGENTS.md` principle 1) Principle 1 lets "an entrypoint acting as the
  composition root" import adapters; the delta and 4/4 forbid any entrypoint an adapter module but
  the two exceptions. 2.2 rewrites principle 1 without saying whether that clause stays, goes, or
  is scoped to consumers. Fix: an owner decision (keep the clause for consumers' composition roots
  only, which the library has none of, per DEC-12; or drop it), written into 2.2's acceptance.

Accepted gaps: none (owner decides).

- run 3, 2026-12-01, 8.8/10, pass (the gaps of run 2 only)

Reviewer: independent, run 3, limited to run 2's gaps plus defects their fixes exposed. Checked
on `6561fd18a` by reading the code; no probe, no make target, no test. `openspec validate
module-size-and-layers --strict`: valid. `design.md` 12,945 bytes.

| Criterion | Weight | Score | Note |
|---|---|---|---|
| Actionability | 0.25 | 8.5 | 3.1 as written stops at `make generate`: two schemas import the renamed ones (M) |
| Specificity | 0.20 | 9 | 3.1's four test files and values match the code; three `PLACED` rows and two snapshot lines missing (O) |
| Consistency | 0.15 | 9 | "highest" in DEC-8, D-10 and both deltas; DEC-14 (b) the same in proposal, 2.2, D-8 (4/4 untouched) and the boundaries delta |
| Structure | 0.15 | 9 | `design.md` under LARGE's 16,384; fact lists in `inputs/` |
| Disambiguation | 0.15 | 8.5 | a renamed schema's `name:` field is not said (P) |
| Reference clarity | 0.10 | 9 | plan-detail anchors resolve; line numbers checked |

Weighted: 2.125 + 1.80 + 1.35 + 1.35 + 1.275 + 0.90 = 8.80.

Run 2's gaps:

- **H** partly open, see O: `test_hard_check.py:1388-1405`, `test_boundary_check.py:803,829-833`,
  `test_components_folder.py:13,15`, `layout_table.py:288,289,362` are in 3.1 with new values that
  match the code (`served_folders()` follows `generated_folder(schema)`, so TC-54's folders move).
- **I** closed: `specs/rp-generation/spec.md` MODIFIED copies the whole requirement; the
  `HttpSettings` scenario reads `core.adapters.generated` and the two entrypoint exceptions; a new
  served-group scenario; no other truth scenario names a moved package (line 534 is a generic
  `pkg.` example). The rename claim holds: the rule says `rp_<theme>_<layer>.yaml`, and
  `layout_table.Placed.new` derives `rp_<theme>_<layer>`, so `rp_core_services` in
  `core.adapters.generated` would break both. `schema.py` (`ACCESS_SCHEMA`, `EVENTS_SCHEMA`) is in
  3.1, and the preamble carries the manifest note (lead alone, own worktree, `make generate`
  before any builder).
- **J** closed: 12,945 bytes.
- **K** closed: DEC-8 and D-10 read "highest"; the delta reads "services, adapters and
  entrypoints log through (a domain module imports neither)".
- **L** closed: DEC-14 (b) recommended with options; 2.2 writes it into principle 1 with a
  fallback for (a) or (c); 4/4 and both deltas agree (they bind the package, not consumers).

New gaps:

- **M** (`tasks.md` 3.1, `inputs/plan-detail.md` D-11) The renames break two LinkML imports in
  no task: `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml:24`
  (`../access/rp_access_services`) and `rp_api_settings.yaml:19` (`../core/rp_core_services`);
  `make generate` fails. Fix: add both to 3.1's files with `../access/rp_access_callers` and
  `../core/rp_core_adapters`.
- **N** (`tasks.md` 3.1) Pages and docstrings naming the renamed schemas outside the listed range:
  `docs/modules/ROOT/pages/architecture/generation.adoc:364-365,396` (3.1 says 340 to 384),
  `docs/modules/ROOT/pages/user-manual/generate.adoc:142-143`,
  `tests/generator/unit/test_hard_check.py:1253-1255`. Fix: add them to plan-detail's list.
- **O** (`inputs/plan-detail.md` D-11 table) `layout_table.py` rows checked by
  `test_theme_layout.py:137` (`placed_problems`) that go red: 341-346 (the four access classes;
  "any row" is vague: layer `adapters`, `tail="callers.rp_access_callers"`), 347-353
  (`JwksSettings`, layer `adapters`), 363-369 (`EventSettings`, layer `adapters`);
  `test_shape_snapshot.py:45,49` (the schema file names) beside 46,50, and its `ACCESS_PACKAGE`
  becomes `access.adapters.generated.callers`, not `adapters.generated`. Fix: list each with its
  value.
- **P** (`design.md#d-11`) "their `id` and prefix kept" leaves each schema's `name:` (line 2)
  unsaid. Fix: say `name:` follows the new file name.

M to P are file-list gaps the lead's own gates catch at once; fold them in before 3.1's brief
(R-0005), no re-run needed.

Accepted gaps: none; score accepted by the owner on 2026-12-01 (8.8 passes, R-0005).
