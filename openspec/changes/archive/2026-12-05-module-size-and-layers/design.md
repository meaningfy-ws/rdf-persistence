# Design: module-size-and-layers

> Derives from: EPIC `module-size-and-layers` ([proposal.md](proposal.md)), issues #630 and #629.
> Decisions DEC-1 to DEC-15 are the EPIC's; this file adds D-1 to D-14. Fact lists:
> [inputs/plan-detail.md](inputs/plan-detail.md), [inputs/ceilings.md](inputs/ceilings.md).

## Context

[inputs/survey.md](inputs/survey.md): 38 hand-written modules are over 300 lines; the converter's
size guard covers `uml/` only; 20 import lines in 7 adapters reach into services; the converter's
six split packages have no sibling contract. import-linter 2.11 (`uv.lock`).

## Goals / Non-Goals

**Goals:** a size guard over both packages and the converter's remaining guards (stage 1); the
contracts, specs and docs in the owner's order (stage 2); no adapter importing a service or an
entrypoint (stage 3). **Non-Goals:** any split or the generator's layers ([#follow-ups](#follow-ups));
#629's other items (DEC-5); moving Protocols that make no edge (DEC-9).

## Decisions

- <a id="d-1"></a>**D-1 One guard, in the library's unit lane.** `tests/unit/tooling/test_module_size.py`
  reads both packages by path (no import, so `test_library_tests_stay_apart.py` holds) and replaces
  `tests/generator/unit/test_uml_module_size.py` (its three tests become G1, G3, G4). Lane:
  `make test-unit`.
- <a id="d-2"></a>**D-2 Its shape.** `LIMIT = 300`; `CEILINGS: Final[Mapping[str, int]]` (POSIX path
  → ceiling, sorted); `EXEMPT: Final[Mapping[str, str]]` (path → reason, one entry:
  `rdf_persistence/__init__.py`, DEC-4); `counted(root) -> dict[str, int]` over every `*.py` of
  both packages, skipping a path with a `generated` part; `size_problems(lines, ceilings, exempt)
  -> list[str]`, one sentence per breach, sorted. Lines are `len(text.splitlines())`.
- <a id="d-3"></a>**D-3 Ceilings from the record, then measured.** Task 1.1 writes the 37 of
  [ceilings.md](inputs/ceilings.md#the-ceiling-list-of-stage-1-dec-3-designmdd-3); G4's failure
  message prints each module's measured lines, which replace a ceiling that moved (RISK-1, noted
  in the PR body). Probe: [evidence/probes/probe_sizes.py](evidence/probes/probe_sizes.py).
- <a id="d-4"></a>**D-4 Six sibling contracts in the converter** (DEC-5), listed in
  [plan-detail.md](inputs/plan-detail.md#d-4-the-converters-sibling-contracts).
  `tests/generator/unit/test_uml_package_contracts.py` fails when a package below a layer of `uml/`
  with two or more modules is the container of no `layers` contract.
- <a id="d-5"></a>**D-5 The contract helpers take a root package.** `write_package`,
  `scratch_config`, `lint_contracts` in `tests/import_contracts.py` gain `root_package: str =
  ROOT_PACKAGE`; current calls are unchanged.
- <a id="d-6"></a>**D-6 The signature test fails on a missing pass.** `_find` calls
  `pytest.fail(f"{module}.{name} is listed but not found: move the entry with the pass")`.
- <a id="d-7"></a>**D-7 The packaging test names both scripts**: the line
  `rp-uml2linkml = rdf_persistence_generation.uml.entrypoints.cli:main` (pyproject line 53).
- <a id="d-8"></a>**D-8 The contracts.**
  - Stage 2: `themes-layered` becomes `(entrypoints) / (services) / (adapters) / (domain)`,
    exhaustive. 2/4 and 3/4 give way to `adapters-of-themes-import-no-services-or-entrypoints`
    (sources `rdf_persistence.*.adapters`; forbidden `*.services`, `*.entrypoints`) and
    `services-of-themes-import-no-entrypoints`. `CONTRACT_SERVICES` becomes `CONTRACT_ADAPTERS`.
  - **The waiting list** ([ceilings.md](inputs/ceilings.md#the-waiting-list-of-stage-2-designmdd-8)):
    all 20 pairs on the adapters contract; the 9 same-theme pairs on `themes-layered`, which checks
    each theme as a container (the 11 cross-theme pairs would be inert there). Exact pairs only.
    An ignore matching no import raises `MissingImport` (`unmatched_ignore_imports_alerting`
    defaults to `error`; import-linter 2.11 `application/contract_utils.py:37-92`), so each
    stage-3 task deletes a pair in the edit that removes its import.
  - Scratch runs: `scratch_config` empties `ignore_imports` of every contract it copies.
  - Stage 3, 4/4 (`entrypoints-of-themes-import-no-adapters`): `allow_indirect_imports = true`
    (task 3.1), since a forbidden contract checks chains by default (2.11 `contracts/forbidden.py:47`)
    and entrypoint → service → adapter chains appear once services import the adapters layer;
    `ignore_imports` `rdf_persistence.*.entrypoints.** -> rdf_persistence.*.adapters.generated.**`
    (3.1, DEC-12) and `rdf_persistence.*.entrypoints.** -> rdf_persistence.core.adapters.telemetry`
    (3.2, DEC-13), each landing with its first matching import. The gate's run 2 simulated this end
    state: 18 contracts kept, 0 broken ([evidence/clarity-gate.md](evidence/clarity-gate.md)).
- <a id="d-9"></a>**D-9 Two pins.** `test_theme_contracts.py` pins `themes-layered`'s list, and a
  stale-pair test checks each waiting pair is a live import (`ast`) from an adapter to a service.
- <a id="d-10"></a>**D-10 "Highest", not "lowest".** A shared technical model sits in the highest
  layer every user may import (users {services} → `services`; {services, adapters} → `adapters`).
  Both deltas (`rp-package-boundaries`, `rp-generation`) and DEC-8 say so.
- <a id="d-11"></a>**D-11 Stage 3's schemas** (DEC-8): five technical schemas move to the adapters
  layer, three renamed to fit `rp-generation`'s naming rule (`rp_core_adapters`,
  `rp_access_callers`, `rp_events_adapters`), each `name:` following its file, `id` and prefix
  kept; `schema.py`'s `ACCESS_SCHEMA` and `EVENTS_SCHEMA` and the two `api` schemas' imports
  follow (DEC-15). Table, and every test and page that names the old
  packages with its new value: [plan-detail.md](inputs/plan-detail.md#d-11-the-technical-schemas-of-stage-3).
- <a id="d-12"></a>**D-12 The hand-written moves.** `core/services/telemetry.py` →
  `core/adapters/telemetry.py` unchanged (DEC-10; `kit.py:68` and `problems.py:33` import it under
  DEC-13). `Receive` → `events/adapters/ports.py`; `EpochClock`, `PrincipalIris` →
  `access/adapters/ports.py` ([Protocol](inputs/plan-detail.md#d-12-the-ports-module-of-access)).
  `JwksTokenVerifier` takes `iris: PrincipalIris` keyword-only, no default (DEC-11).
- <a id="d-13"></a>**D-13 The public surface.** Top-level names stay the same objects;
  `make refresh-surface` and `make refresh-snapshot` (stage 3, lead) change only module paths; the
  served OpenAPI, JSON-LD contexts and TypeScript do not change.
- <a id="d-14"></a>**D-14 Stage order.** Stage 2 after stage 1 merges; stage 3 after stage 2.

## Algorithm / approach

Worked examples in full: [plan-detail.md#worked-examples](inputs/plan-detail.md#worked-examples).

1. `session.py` at its ceiling 2188 grows by 3: G4 names it, "2191 lines, over its ceiling 2188".
2. `conventions/names.py` imports `notes`: no cycle, but `uml-conventions-order` is BROKEN.
3. After stage 2, a new `s3.py` → `files.services.files` breaks `themes-layered` and the adapters
   contract; the listed `s3.py` → `core.services.telemetry` does not.

No runtime behaviour changes, so nothing is retried; each step is a file edit the gates re-check.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Split a listed module "while there" | its follow-up change (DEC-7) | the stage stays behaviour-preserving |
| Raise a ceiling to pass the guard in this change | measure once (D-3) | the list is the follow-ups' baseline |
| Add a pair to the waiting list | remove the edge | the list only shrinks |
| Re-export a moved name at its old path | update the importer | no shims |
| Move a Protocol no adapter imports | leave it (DEC-9) | no edge |
| Hand-edit `generated/` | the schema, then `make generate` (lead) | principle 2 |
| Wildcards in the waiting list | one exact pair per line | a wildcard admits new edges |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A listed module grew before the stage, or a new one passed 300 | G4 on the rebased head | its measured lines become its ceiling; PR body (RISK-1) |
| An ignore matches no import | `MissingImport` in `make check-architecture` | stage 2: fix the pair from the list; stage 3: delete it with its import (D-8) |
| An entrypoint reaches an adapter through a service | 4/4 BROKEN | `allow_indirect_imports = true` (D-8); L4 |
| An entrypoint imports telemetry | 4/4 BROKEN | the DEC-13 exception; L4 |
| A scratch lint errors on copied ignores | planted tests error | `scratch_config` empties them (D-8) |
| A moved schema changes a class URI or served output | `make check-generated`, the served golden | stop; restore prefix or package; owner (RISK-7) |
| A longer import path re-wraps a line in a listed module | G4 | raise that ceiling by those lines in the same edit (DEC-3) |
| A test or page names an old package | its narrow run; `make check-docs` | the new value of [plan-detail.md](inputs/plan-detail.md#d-11-the-tests-and-pages-that-name-the-moved-packages-not-imports) |
| An importer of a moved name is missed | `ModuleNotFoundError` | update it; never a shim |
| mypy rejects `Iris` as `PrincipalIris` | `make check-quality` | adjust the Protocol, never `cast` |
| A manifest conflicts on rebase | `git rebase` | take `develop`'s, `make generate` |

## Risks / Trade-offs

- <a id="risk-1"></a>**RISK-1** (likely, low) open changes (`collections-of-route`, `second-store`)
  grow a listed module or add an edge between stages: D-3; a new edge fails at once after stage 2.
- <a id="risk-2"></a>**RISK-2** (unlikely, medium) a consumer imports a moved deep path, or one of
  the three renamed technical schemas by its path (which `rp-generation` supports): top-level
  names stay; the *Changed* entry lists each move, and its BREAKING line gives the old and new
  schema paths (DEC-15). The first consumer imports none of the three (grep of its YAML).
- <a id="risk-3"></a>**RISK-3** (unlikely, medium) the waiting list hides a new edge: exact pairs,
  D-9, the planted tests.
- <a id="risk-4"></a>**RISK-4** (certain, low, accepted) a feature growing a listed module raises a
  number in its diff (DEC-3).
- <a id="risk-5"></a>**RISK-5** (likely, low) stage 3 is a large mechanical diff: one task per kind,
  the lead regenerates alone first, GitNexus impact before the moves.
- <a id="risk-6"></a>**RISK-6** (unlikely, low) a consumer builds the verifier without `iris`: a
  `TypeError` names it; the *Changed* entry says so.
- <a id="risk-7"></a>**RISK-7** (unlikely, high) a moved schema changes served output through its
  package path; only `make generate` shows it: task 3.1's goldens stop the task, and the fallback
  keeps that schema in `services/generated` with its pair waiting for a follow-up.

## Test design

Each guard has a positive case (the real tree passes) and a negative one (a `tmp_path` tree or a
planted import fails, named).

| Id | Proves | File (lane) |
|---|---|---|
| G1 | 301 lines, not listed, is named; 300 is not | `tests/unit/tooling/test_module_size.py` (`make test-unit`) |
| G2 | a listed module over its ceiling is named; at it, not | same |
| G3 | a listed module at or under 300, or gone, and a gone exempt path, are named stale | same |
| G4 | the real tree has no problem | same |
| G5 | `generated/` modules are not counted; the exempt root is not named | same |
| C1 | every split package of `uml/` has a `layers` contract; an uncovered `tmp_path` package is named | `tests/generator/unit/test_uml_package_contracts.py` (`make test-generator`) |
| C2 | per package, a planted edge against the order breaks its contract | same |
| C3 | a missing listed pass fails, named | `test_uml_pass_signatures.py` (`make test-generator`) |
| C4 | the wheel names `rp-uml2linkml` | `tests/unit/package/test_packaging.py` (`make test-unit`, slow) |
| L1 | `themes-layered`'s list is pinned; a swapped list is named | `test_theme_contracts.py` (`make test-unit`) |
| L2 | an adapter importing a service or an entrypoint breaks the adapters contract | same |
| L3 | a service importing an adapter or a wire model keeps every contract | same |
| L4 | stage 3: an entrypoint importing adapter code breaks 4/4; `adapters.generated`, telemetry, or an adapter reached through a service keep it | `test_technical_split.py` (`make test-unit`) |
| L5 | each waiting pair is live and adapter-to-service; a dead or service-sourced pair is named | `test_theme_contracts.py` |
| L6 | stage 3: the waiting list is empty | same |
| S1 | no behaviour change | `make check-all`; `make test-containers` in stage 3 |

Tests rewritten or removed, with the lane that still runs them and what they still prove:
[plan-detail.md#tests-the-plan-rewrites-or-removes](inputs/plan-detail.md#tests-the-plan-rewrites-or-removes).
`tests/audit/scenario-map.csv` loses `test_uml_module_size.py`'s three rows and gains one per new
test and new or modified scenario.

## Follow-ups

<a id="follow-ups"></a>F1 to F7 in DEC-7's order: [inputs/follow-ups.md](inputs/follow-ups.md).

## Delivery decisions

Stage 1 (lead, 2026-12-03; R-0007):

- **DD-1** Wave A was briefed while `make reindex` was still running (the owner asked for maximum
  parallelism); impact ran afterwards. Stage 1 edits only test modules and `.importlinter`, whose
  importers all sit in `tests/`, inside the owner's pre-approval.
- **DD-2** The four wave-A builders share one worktree on disjoint files, so each ran its edited
  test files and `make lint` only (stage-loop step 2); the stage's tests run once in the lead's
  `make check-all`. Serena was activated on the worktree before the briefs.
- **DD-3** No adversarial tester: the PLAN has no `## Invariants` row naming one and stage 1 adds
  guards, not behaviour (`tester: no`).
- **DD-4** `develop` drifted since the record (RISK-1): G4 measured 19 listed modules larger and
  two new modules over 300 (`api/entrypoints/service.py` 315, `schema/services/schema.py` 335).
  Per D-3 and the error matrix, each takes its measured lines as its ceiling: `CEILINGS` holds 39
  entries, not 37 (the record's 37 plus the 2 new; commit `02ab03ee4`'s body says 38 by mistake,
  corrected here and in the PR body, checker finding K-1). The full old → new list is in the PR
  body.
- **DD-5** Two ceilings of the record sat above their module's measured lines
  (`aggregate_validators.py` 738 → 694, `pydantic_split.py` 734 → 733); the lead set them to the
  measured value, so every ceiling is a measurement (D-3). `rdf_persistence/__init__.py` measures
  527, not the 514 of the scenario text; it is exempt, and the scenario's number is only an
  example, so the text stays.
- **DD-6** The L2+L3 reviewer and the checker started on `7501030e7..6f9ec92d8` while the lead's
  `make check-all` ran on the same head (the owner asked for maximum parallelism); each got the
  gate result by message. The PR opens only after the owner's yes, so they read the diff range,
  not a PR.
- **DD-7** Each stage's review is one `code-reviewer` pass grouping L2 and L3, per the owner's
  rule P-0005 (`docs/rules/`) and `develop/agents.adoc#challenge`; the LARGE set of
  `epic-delivery` (L1+L2, L3+L4+L5) runs once, at the end of stage 3. The skill's review set does
  not list the L2+L3 group, so this record authorises it for the reviewer.

Stage 1 findings (review L2+L3: 4; checker: 2; none Critical, so none is fixed in this stage):

- K-1 (checker) `CEILINGS` holds 39, not 38: the record is corrected in DD-4 and the PR body;
  the commit body of `02ab03ee4` keeps 38 (no rewrite of a commit message).
- Under the floor, K-2 (checker, Suggestion): the `develop/index.adoc` sentence does not say the
  generated modules and the exempt package root are outside `CEILINGS`.
- Under the floor, R-1 (L2 Warning): `tests/import_contracts.py`'s docstring names two users of
  the helpers; `test_uml_package_contracts.py` is a third. Stage 2 rewrites that file (2.1).
- Under the floor, R-2 (L2 Warning): no test checks that an `EXEMPT` entry carries a non-blank
  reason (the spec's "reason written beside"); today's one entry has it.
- Under the floor, R-3 (L2 Suggestion): C3 has no case for a listed module that is gone
  (`_find`'s `ModuleNotFoundError` branch).
- Under the floor, R-4 (L2 Suggestion): C2's scratch tree writes no root `__init__.py`; the
  broken cases still prove the scratch tree was linted.
- Noted: `.test_durations` keeps the old packaging test id until its next refresh.
- **DD-8** `make check-all` on `6f9ec92d8`: every check green but one generated case,
  `test_contract.py::test_every_json_body_is_valid_against_its_schema[POST /libraries/{t}/reviews]`
  (schemathesis found two invalidations of one entity answered with a skolem `id`). It is the
  open defect #729 / #736, in code this stage does not touch; it passed alone on one re-run.
  No second `check-all`: the rebase onto `a35f82a45` brought only another change's spine files
  (P-0049).

Stage 2 (lead, 2026-12-04; R-0007):

- **DD-9** 2.1 was briefed while `make reindex` ran (as DD-1): it edits `.importlinter` and test
  modules only, whose importers all sit in `tests/` (six files import `tests/import_contracts.py`),
  inside the owner's pre-approval. Impact ran once the index was ready. A grep of the stage head
  found exactly the 20 waiting pairs (20 import lines in 7 adapters, none into an entrypoint), so
  the list of `inputs/ceilings.md` stands unchanged. Serena was activated on the worktree.
- **DD-10** No adversarial tester (`tester: no`): the PLAN has no `## Invariants` row naming one,
  and stage 2 declares contracts and words, no behaviour.
- **DD-11** Three test files the PLAN did not name break under D-8 and are brought into 2.1:
  `tests/unit/tooling/test_import_contracts.py` (the scratch key names the old 2/4 contract; the
  jsonld case lost its `ignore_imports` to the emptying `scratch_config`), and
  `tests/feature/technical_models.feature` with `tests/feature/test_technical_models.py`, whose
  scenarios "A service may not import an adapter" and "… a wire model" state the old rule. The
  signed-off delta (`specs/rp-package-boundaries`, "a service imports an adapter", "a service
  imports a wire model") already says both pass, so the two scenarios are rewritten to it: this
  carries out a signed-off scenario and changes no decision (no PLAN change, P-0019). The waiting
  pairs carry one block comment per list citing this change, not a comment per line.
- **DD-12** 2.2's builder found the old order in `CONTRIBUTING.md:37`, a page the task did not
  list; the lead rewrote that sentence to the owner's order (light chore, three lines). 2.2 adds the
  row `toolkit-v1-foundation` PD-1 to the Superseded decisions table of `architecture/index.adoc`
  and drops the note that deferred it (P-0056). 2.3 maps the four scenarios stage 2 tests (an
  adapter imports a service or an entrypoint; a service imports an adapter or a wire model); the
  five that need stage 3's L4 (an entrypoint imports an adapter, imports a technical model of an
  adapters layer, reaches an adapter through a service, logs through telemetry; a technical model
  used by a service and an adapter) and the `rp-generation` delta are mapped with L4 in 3.1 to 3.4
  (corrected after review finding R-3).
- **DD-13** `make check-all` ran once, on `2128b1c40`: exit 0 in 3275 s (unit 11257 passed, feature
  373, generator 2746; the #729 / #736 case did not fail this time). Before the push, `develop` had
  gained `safe-defaults-and-green-nightly` stages 1 and 2 and `docs-first-hour` stage 2; the rebase
  onto `e9d227672` was clean. It touched none of this stage's files nor the inputs of its tests, so
  per P-0049 the lead ran only what the merged work could break: `make check-architecture`
  (27 kept, 0 broken, with the new collaboration services), `check-map`, `check-docs`,
  `check-bindings`, all green; the adapters still hold exactly the 20 waiting import lines. No
  second `check-all`. GitNexus: `scratch_config` HIGH, all 12 dependents in `tests/` (pre-approved);
  `detect_changes` low, no flow affected.

Stage 2 findings (review L2+L3: 8, none labelled Critical; checker: pass, 3). The lead re-labels
two to Critical and fixes three, each a light chore (`lead-fixed`):

- **R-1 → Critical, fixed** (L2 Warning). `architecture/index.adoc:678-680`, the contract table,
  said services import no adapters and adapters may import services: the reverse of D-8, on the
  page whose words are 2.2's job. Re-label reason: the stage's own deliverable states the wrong rule.
  Now it lists 2/4 and 3/4 as D-8 has them.
- **R-3 → Critical, fixed** (L2 Warning). The map row of
  `test_an_adapter_or_entrypoint_reaching_across_a_layer…` named "an entrypoint imports an
  adapter", but its entrypoint case plants `access.adapters.generated`, which that requirement
  lets an entrypoint import from stage 3 on. Re-label reason: a false traceability record. The row
  now names its adapter-through-a-helper case ("an adapter imports a service"), and DD-12 is
  corrected; the entrypoint scenario is mapped with L4 in stage 3.
- **K-3, fixed** (checker). `openspec/config.yaml` did not name the two exceptions that 2.2's
  accept line asks every listed page to name; it now does.
- Under the floor, R-2 (L2 Warning): `test_theme_contracts.py:252` and the feature scenario "A
  service may import an adapter" plant a cross-theme edge (`persistence/services` →
  `access.adapters`) that `themes-ordered` forbids; the scratch lints only the layer contracts, so
  "passes" holds there, and the spec's same-theme case is not planted. For stage 3 (L4 edits the
  same files).
- Under the floor, R-4 (L2 Warning): the planted adapter cases assert the contract key, not that
  the report names both modules, as the spec's "fails and names both modules" says.
- Under the floor, R-5 (L2 Warning): only `themes-layered`'s 9 pairs are pinned; a new cross-theme
  pair added with its import to the adapters contract's list passes every test (D-9 allows it;
  RISK-3). L6 empties the list in stage 3.
- Under the floor, R-6 (L2 Suggestion): the pages name the two entrypoint exceptions in the present
  tense; 4/4 forbids the first until 3.1, and telemetry still sits in services.
- Under the floor, R-7 (L2 Suggestion): the dead-pair message does not say "drop it from the
  waiting list", as the change's feature line 104 does.
- Under the floor, R-8 (L2 Suggestion): TC-10 now repeats L2's adapter-to-service case.
- Under the floor, K-1 (checker Suggestion): ragged line wrapping in `CONTRIBUTING.md:37-39`,
  `AGENTS.md` principle 1 and `questions.adoc:39`.
- Under the floor, K-2 (checker Suggestion): the pages do not give the waiting list's size (20).
- T3: `make check-all` on `1f0834c97` (the fix pass), exit 0 in 3678 s (unit 11311 passed, feature
  380, generator 2746). A second rebase, onto `750b8c51e` (0.29.0, the archive of
  `safe-defaults-and-green-nightly`, a `class-hierarchy-parts` fix), is checked as in DD-13.
- **DD-14** CI's "Check and build the docs" failed on the first push of the note: the new
  Superseded-table row quoted `entrypoints | adapters`, and its `|` split the cell ("dropping cells
  from incomplete row"). `make check-docs` does not run the Antora build, and Antora cannot build
  from a git worktree (its content source must be a repository), so the lead escaped the pipe
  (`\|`) and CI's build is the check. The fix sits before the note, which is re-committed last.
- Under the floor, the cold read (checker): the exceptions read as jargon for a newcomer, and
  stage-3 history sits inside a standing principle; one plain sentence each, once stage 3 lands.

Stage 3 (lead, 2026-12-05; R-0007):

- **DD-15** A grep of the stage head found exactly the 20 waiting import lines of
  `inputs/ceilings.md`, so the list stands. Serena was activated on the worktree. 3.1 started while
  `make reindex` ran (as DD-1, DD-9): every importer of the five generated modules sits in
  `rdf_persistence/` or `tests/` (grep), inside the owner's pre-approval; impact ran once the index
  was ready.
- **DD-16** `make generate` could not run on the edited tree: the generator imports library services
  (`extensions/asciidoc.py` → `access.services.access`), which already imported the new paths. The
  lead copied the five old generated modules to their new paths, ran `make generate`, which wrote
  them afresh (`make check-generated`: fresh), and removed the old `services/generated` packages.
  Every moved generated file is byte-identical (Python, contexts, shapes, OpenAPI components);
  `rp_service.ts` is unchanged; only `rp_api_entrypoints.py` and `rp_api_settings.py` change their
  imports. RISK-7 did not occur.
- **DD-17** Three corrections to plan-detail.md's list. `layout_table.py`'s `VerifiedCaller` row keeps
  group `"service"`, since a group names the module the class came from before the themes
  (`GROUP_MODULES`); the tail `callers.rp_access_callers` places it (the PLAN's `"callers"` group is a
  `KeyError`). `tests/unit/api/test_served_components.py`, not listed, pins the served folders and
  takes the new two. `user-manual/generate.adoc` is now `howto/generate.adoc`. `make refresh-surface`
  also rewrote three `schema_sessions` entries that no change of this stage touches; the lead
  reverted them, and the committed baseline passes `test_public_surface.py` (the snapshot keeps the
  old paths, so the move changes no line of it). `make refresh-snapshot` changed nothing.
- **DD-18** The scratch copy keeps 4/4's own `ignore_imports` (`SCRATCH_OVERRIDES` in
  `tests/import_contracts.py`, with `unmatched_ignore_imports_alerting = none`, since a scratch tree
  may lack the module an ignore names): they are the rule (DEC-12, DEC-13), not waiting pairs, and L4
  plants against them. L4's breaking case is now "an entrypoint imports `access.adapters.jwks`";
  `entrypoint-direct` and "through a service" are the cases that keep every contract.
- **DD-19** Four pages beyond 3.1's list still placed a technical model in the "lowest" layer (D-10
  says highest) and the settings in `services`: `develop/index.adoc:30`, `reference/models.adoc:108`,
  `architecture/index.adoc:582-588` and `generation.adoc:337`. The move makes them wrong, so 3.1
  rewrites them. The three renamed schemas' `title` follows the new name, and the two settings
  schemas' descriptions say "beside the served callers" or "envelope".
- **DD-20** (owner, 2026-12-05) GitNexus rates `JwksTokenVerifier` and `log_extra` CRITICAL. Every
  importer of the moved names is in the pre-approved folders except `examples/first-api/app.py` and
  `examples/toy-library/app.py` (added by `docs-first-hour` after the PLAN), which build the verifier
  without `iris`. The owner chose: 3.3 adds `iris=DEFAULT_IRIS` to both. 0.29.0 accepts it, so
  `check-example-release` holds. 3.2 found 24 telemetry importers, not 23
  (`api/entrypoints/catalogue_routes.py` is new since the PLAN).
- **DD-21** 3.3 changed 25 Python and 4 AsciiDoc constructions, not 29 and 5, plus the two examples
  of DD-20. `docs/modules/ROOT/examples/getting-started/library_app.py` no longer exists (its page
  includes `examples/first-api/app.py`), `tests/library_app.py` receives a verifier rather than
  building one, and two helper calls take `iris` in the helper. `TokenVerifier.iris` returns
  `PrincipalIris` (the error matrix's "adjust the Protocol"). `Receive` is a public name with no layout
  row, so the lead ran `make refresh-surface` and kept only its line in `public-surface.json`; the
  three `schema_sessions` lines it also rewrote stay as committed (DD-17).
- **DD-22** 3.4 removes L5 (`test_a_waiting_pair_is_…`, `test_every_waiting_pair_…`) with the list it
  checked; L6 (`test_no_layer_contract_keeps_a_waiting_list`) takes its place, and L1 pins only the
  order. The pages that spoke of the waiting list or of telemetry moving "in stage 3" (`AGENTS.md`
  principle 1, `architecture/index.adoc`, `develop/index.adoc`, `openspec/config.yaml`,
  `.importlinter`'s header) state the present, and gloss the two exceptions in plain words, which
  settles the stage-2 cold read and R-6. The map gains the five L4 scenarios DD-12 deferred and the
  `rp-generation` delta's three, which had no row.
- **DD-23** The full LARGE review set (L1, L2, L3, L4+L5) and the checker ran on `e366f68cd..2f2190a95`
  while the lead's gates ran (as DD-6). `make check-all` on `2f2190a95`: exit 2 in 1325 s, one unit
  failure (below, S-1); `make test-containers`: exit 0 in 567 s, 427 passed.

Stage 3 findings (L1: 0; L2: 4; L3: 2; L4+L5: 2; checker: fail, 4; the gate: 1). The lead re-labels
three to Critical and fixes four in one pass, each a light chore (`lead-fixed`):

- **S-1, Critical, fixed** (the gate). `test_theme_layout.py::test_the_tree_matches_the_layout_rows`:
  the two new `ports.py` modules had no row in `LAYOUT`; 3.3's brief did not name the layout test.
  They are `created` rows (no pre-theme path).
- **L2-1 = K-1 → Critical, fixed** (Warning). `architecture/index.adoc:452`, the Superseded row of this
  stage's own decision, still said a waiting list holds the old edges "until stage 3". Re-label reason:
  the page states the reverse of the stage's result. The sentence goes.
- **L2-2 → Critical, fixed** (Warning). A map row's note said the entrypoint case "waits for stage 3".
  Re-label reason: a false traceability record (as stage 2's R-3). It now points at the L4 rows.
- **L2-3 = L3-2 → Critical, fixed** (Warning, Suggestion). The scenario "an entrypoint logs through
  telemetry" says any other `core/adapters` module fails; no test planted one, so widening the ignore
  to `core.adapters.**` would pass. Re-label reason: half a signed-off scenario untested while the map
  claims it. L4 gains `entrypoint-to-a-core-adapter-not-telemetry` (`core.adapters._http`, 4/4 breaks)
  and its map row.
- Under the floor, L2-4 (Suggestion): "a technical model used by a service and an adapter" is mapped
  to the generic planted test (medium); no literal case builds a model in `core/services/generated`.
- Under the floor, L3-1 (Suggestion): "port" here means what an adapter needs, declared beside it
  (D-12), not the cosmic-python consumer-owned port; worth one sentence when the ADR is next touched.
- Under the floor, L4-1 (Suggestion): the three renamed schemas keep their `id` (`…-services`): D-11
  keeps `id` and prefix so no URI changes.
- Under the floor, L5-1 (Suggestion): `tests/import_contracts.py` parses `.importlinter` in two places
  (`_option`, `scratch_config`).
- Under the floor, K-2 to K-4 (Suggestions): the Superseded row's escaped pipe is right; `.test_durations`
  keeps old ids until its refresh; a direct import test of the renamed schema paths is optional.
- **DD-24** The rebase onto `9ab466576` (`docs-first-hour` stage 4, #811) conflicted only in
  `CHANGELOG.md` (both kept, BREAKING first). It touched no `rp-manifest.json` input, so no
  `make generate`. Develop's `questions.adoc` still said telemetry moves "in stage 3"; the lead
  restated it (`225c1f498`). Every page this stage edits carries develop's new `:page-checked:
  2026-12-05`. The breaking entries get their `reference/upgrade-notes.adoc` section with the
  release, which writes that page per version. `make check-architecture` (27 kept, 0 broken) and
  `make check-docs` passed on the rebased tree. This rebase and `225c1f498` were made in this
  worktree by another session, not by this stage's lead; the lead read both, kept them, and re-ran
  `check-architecture`, `check-docs`, `check-map` and develop's new `test_check_docs.py` (92 passed),
  all green. `develop` brought only docs and the docs checker, so no second `check-all` (P-0049).
- **DD-25** After the PR opened, `develop` released 0.30.0 (#816 and the docs-only #812 to #814).
  The lead rebased onto `fbb81a6ac`: `CHANGELOG.md` conflicted, and this stage's entries now sit
  under a new *[Unreleased]* above *[0.30.0]*. `make check-architecture`, `check-map` and
  `check-quality` (version 0.30.0 in sync, generated code fresh) passed; `develop` touched no
  source this stage changes, so no third `check-all` (P-0049).

## Open Questions

None. DEC-1 to DEC-15 were decided by the owner on 2026-12-01, as recommended
([inputs/qa.md](inputs/qa.md), [evidence/signoff.md](evidence/signoff.md)).
