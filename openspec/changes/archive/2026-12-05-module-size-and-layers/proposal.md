# EPIC: The module-size guard everywhere, and the library's layers in the owner's direction

## Appetite

LARGE. Three stages, three PRs: a guard that now spans both packages, the converter's missing
guards (#629), and the library's layer direction reversed so that no adapter imports a service.
Boundaries move between layers and generated models migrate; no module is split here. The splits
of the 38 oversized modules are later changes, one per area, in the order of DEC-7.

## Why

`uml-converter-followups` gave the converter two rules: a module holds one concern and at most 300
lines, and the layers import in one direction. The rest of the repository holds neither. 38
hand-written modules are over 300 lines, the largest 2,188 (`persistence/services/session.py`,
36 commits in two months), and nothing stops them growing
([`inputs/survey.md`](inputs/survey.md#1-modules-over-300-lines-outside-uml)). The library's
`themes-layered` contract still reads `entrypoints | adapters > services > domain`, the reverse
of the owner's rule (#630 comment, AGENTS.md principle 1): 20 import lines in 7 adapters reach
into services ([survey §2.2](inputs/survey.md#22-the-librarys-direction-against-the-owners-rule)).
Splitting everything at once is HUGE; stopping the growth and fixing the direction now is not.

**Golden-thread parents:** #630 (the rules for the rest of the generator and the library, and the
owner's comment of 2026-12-01 on the direction); #629 (its guard items only, DEC-5); the archived
`uml-converter-followups` (DEC-7, DEC-8, D-8) and `uml-layers-direction`. No consumer need: the
first consumer is touched only by DEC-11, and its bootstrap already passes the argument.

## Solution outline

1. **Guards** (stage 1). One size guard reads every module of both packages: at most 300 lines,
   generated modules excluded, the package root's name table exempt, the 37 others listed with a
   ceiling they may not pass (DEC-2 to DEC-4). It replaces the converter's own guard. The
   converter's six split packages get a `layers` contract each, its signature test fails on a
   missing pass, and the packaging test checks the `rp-uml2linkml` script (DEC-5).
2. **The direction, declared** (stage 2). The library's contracts take the order
   `entrypoints > services > adapters > domain`; today's adapter-to-service imports are named as
   ignored imports, so no new one can appear; the spec, the docs and the agent files say the new
   order (DEC-6, DEC-12).
3. **The direction, held** (stage 3). The 20 imports go: the technical models adapters use move to
   `adapters/generated` (DEC-8), the two port aliases to `adapters/ports.py` (DEC-9), telemetry to
   `core/adapters/` (DEC-10), and the JWKS verifier takes its IRI policy as a required argument
   (DEC-11). The ignore list empties.
4. **Proof** at every stage: every existing test passes with only its imports changed (and the
   verifier's calls, DEC-11); the public names and `public-surface.json`'s names stay; the
   converter's goldens are untouched.

The design, the error matrix and the tests: [`design.md`](design.md). The tasks:
[`tasks.md`](tasks.md). The follow-up changes: [design.md#follow-ups](design.md#follow-ups).

## Key decisions

Every decision below was **decided by the owner on 2026-12-01, as recommended**
([evidence/signoff.md](evidence/signoff.md)); the options each rejects stay rejected. The
questions and options behind each: [`inputs/qa.md`](inputs/qa.md).

- **DEC-1 Guard everywhere now, direction now, splits later.** This change: the guard with a
  shrinking list, #629's guards, the library's direction in two stages. Rejected: every split here
  (HUGE); the generator only (leaves the owner's direction); new code only (nothing improves).
  Evidence: survey §1.4 (38 modules, 22,172 lines) against the converter's 8 modules in 8 stages.
- **DEC-2 300 lines.** One number for the repository, measured as the converter's guard does
  (`splitlines()`). Rejected: 400 (a three-concern module passes, DEC-7 of
  `uml-converter-followups`); statements. Evidence: `tests/generator/unit/test_uml_module_size.py`.
- **DEC-3 A ceiling per listed module.** A listed module may not grow past its lines at the stage
  start; a change that must grow it raises the ceiling in its own diff. A listed module at 300 or
  under fails as stale. Rejected: a plain list (growth unseen); ceiling equal to lines (noise).
  Evidence: survey §1.2, churn.
- **DEC-4 What is counted.** Every `*.py` of both packages, both testkits included; a path with a
  `generated` segment is excluded; `rdf_persistence/__init__.py` is exempt, with its reason (one
  concern, the public-name table). Rejected: listing the root table (the list would never
  empty); runtime layers only. Evidence: survey §1.2, §1.3.
- **DEC-5 #629: the guard items only.** In: sibling-order contracts for `adapters/qea`,
  `services/aggregates`, `classes`, `links`, `conventions`, `workflows`; the signature test fails
  instead of skipping; the packaging test checks `rp-uml2linkml`. The pin on `uml-layers`' list
  (S2-S3) is already held by `test_uml_passes_pure.py::test_only_services_import_adapters_never_the_reverse`
  (added by `uml-layers-direction`): nothing to do but say so on #629.
  Left to the review-floor sweep: the counting test (D-12 of the archived change), every
  Structure item (`models/dump.py`'s `yaml` included), every Docs and traceability item.
  Evidence: [`inputs/seed.md`](inputs/seed.md#629-uml-converter-settle-the-review-findings-left-under-the-floor-by-uml-converter-followups),
  survey §2.4.
- **DEC-6 Two spec deltas.** `rp-developer-checks` gains "A module holds at most 300 lines";
  `rp-package-boundaries` modifies "Layers import downward only". Rejected: the size rule as a
  design decision only (later changes would not find it). Evidence: the archived change kept it in
  its design (S5), and #630 needed a survey to find it.
- **DEC-7 The splits follow in this order**, each its own change: persistence; api; the generator
  with its layers; collaboration and messaging; tenancy and migrations; iris, schema, core and
  access; the testkit. Rejected: the generator first; by size alone. Evidence: churn (survey §1).
- **DEC-8 A technical model an adapter uses moves to `<theme>/adapters/generated`**, the highest
  layer every user may import under the new order (the placement rule, worded "highest" by both
  deltas, design D-10); three schemas are renamed to fit `rp-generation`'s naming rule (design
  D-11). Rejected: a
  fifth `models/` layer (a new folder in the generator's layer rules, which consumers' targets
  meet); plain values (cannot return `VerifiedCaller`). Evidence: survey §2.2; `pyproject.toml`
  `[tool.rp-generate]`; `rdf_persistence_generation/checks/boundary.py` `LAYER_FOLDERS`.
- **DEC-9 Only the port aliases an adapter names move**, `Receive` and `EpochClock`, to
  `<theme>/adapters/ports.py`; the Protocols stay in `services/`, since a Protocol makes no
  import edge. Rejected: every port to `adapters/`; each adapter spelling the type.
- **DEC-10 `core/services/telemetry.py` moves whole to `core/adapters/telemetry.py`.** Rejected:
  moving `log_extra` alone (one-function module, `AP-OVER-FRAGMENTATION`). Evidence: 23
  importers, 75 lines, one concern.
- **DEC-11 `JwksTokenVerifier` takes `iris` as a required keyword**, typed by a Protocol in
  `access/adapters/ports.py` (`principal` and `effective_policy.principal_template`, what the
  verifier and `api/entrypoints/service.py:_require_same_principals` read); the 29 Python and 5
  AsciiDoc constructions in this repository that omit it pass `DEFAULT_IRIS`
  ([inputs/ceilings.md](inputs/ceilings.md#jwkstokenverifier-constructions-without-iris-task-33-dec-11)); a *Changed*
  entry. Rejected: a copied default template; the edge kept as an exception. Evidence: the first
  consumer always passes `iris=Iris(settings)` (its `bootstrap.py`, `tests/fakes.py`).
- **DEC-12 Entrypoints still import no adapter code directly**, but may import an adapters
  layer's generated technical models (data, not adapters), and may reach an adapter through a
  service (the contract allows indirect imports, as the owner's order implies). Rejected: the rule
  kept whole (DEC-8 could not place `VerifiedCaller`); the rule dropped (no composition root in
  the library). Evidence: survey §2.2 (`router`, `kit`, `sse`, `auth`, `problems`); the gate's
  run 1 ([evidence/clarity-gate.md](evidence/clarity-gate.md)).
- **DEC-13 Entrypoints import telemetry under a named exception.** `api/entrypoints/kit.py:68`
  and `problems.py:33` import `log_extra` and `error_type`; after DEC-10 that is
  `core.adapters.telemetry`, adapter code. Options: (a) **recommended** a named exception in the
  entrypoints contract for `core.adapters.telemetry` only; (b) the entrypoints reach telemetry
  through a service (a service re-exporting two functions, a shim in all but name, or the
  entrypoints' log calls moved into services, a behaviour-bearing refactor); (c) AGENTS.md
  principle 1's "entrypoint acting as the composition root" allowance, so every entrypoint may
  import every adapter. Reason for (a): logging is cross-cutting and has no port; one named
  module keeps every other adapter out of the entrypoints, which (c) does not, and needs no new
  indirection, which (b) does. Evidence: `rdf_persistence/api/entrypoints/kit.py:68`,
  `problems.py:33`; [inputs/qa.md](inputs/qa.md) Q16.
- **DEC-14 The composition-root clause of AGENTS.md principle 1 holds for consumers only.** The
  clause lets "an entrypoint acting as the composition root" import adapters. Options: (a) keep it
  for the toolkit too, so a toolkit entrypoint may import adapters and 4/4 goes; (b)
  **recommended** keep it for consumers only: the toolkit's own entrypoints never import adapter
  code (but DEC-12's and DEC-13's two exceptions), and a consumer's composition root wires the
  adapters, as the first consumer's `bootstrap.py` does; (c) drop it, so no entrypoint anywhere
  imports adapters. Reason for (b): it states what is true on both sides; (a) opens every adapter
  to `api/entrypoints` in a library that has no composition root; (c) forbids what every consumer
  must do to wire `FusekiStore` or `JwksTokenVerifier`. Task 2.2 rewrites principle 1 to say (b);
  4/4 stays as design D-8 has it. Evidence: AGENTS.md principle 1; the consumer's `bootstrap.py`
  (survey §2.2); [inputs/qa.md](inputs/qa.md) Q17.

- **DEC-15 The three schema renames are BREAKING for a consumer schema that imports them by path,
  with a migration line.** `rp-generation` lets a consumer schema import a technical module by its
  path (`rdf_persistence/model/technical/<theme>/<module>`); design D-11 renames
  `rp_core_services`, `rp_access_services` and `rp_events_services`. Options: (a)
  **recommended** rename, and mark it BREAKING in the CHANGELOG with one migration line per
  schema (old import → new import); (b) keep a stub schema at each old path that imports the new
  one, for one release; (c) do not rename, and narrow the naming rule so a retargeted schema may
  keep its name. Reason for (a): the first consumer imports none of the three (a grep of its
  YAML finds none), a stub is a shim the restructure's no-shim rule refuses, and (c) leaves a
  `rp_core_services.py` in an adapters package against the rule `layout_table.Placed` and the
  spec both follow. Evidence: `openspec/specs/rp-generation/spec.md` scenario "the schemas a
  consumer imports"; [inputs/plan-detail.md](inputs/plan-detail.md#d-11-the-technical-schemas-of-stage-3).
  Decided by the owner on 2026-12-01, as recommended: (a).

## Rabbit-holes

- **Splitting while guarding.** No module is split here, however tempting `session.py` is; the
  list shrinks only in the follow-up changes (DEC-7).
- **Moving every port.** Only what makes an edge moves (DEC-9); the cosmic-python placement of
  abstractions is a later question.
- **The ignore list growing.** It starts with today's adapter-to-service imports and only
  shrinks; a stale-pair test fails when a listed import is gone.
- **`make generate` in a shared worktree.** Stage 3 edits technical schemas, inputs of
  `rp-manifest.json`; the lead edits and regenerates alone ([tasks.md](tasks.md), preamble).
- **Parallel changes.** A change merged between stages can grow a listed module or add an edge:
  each stage re-measures on its own `develop` (RISK-1).

## No-gos

- No module is split, and no module of the generator outside `uml/` moves into layers: those are
  the follow-up changes (DEC-7).
- No behaviour change: no request, response, stored triple, generated artefact's content, log
  field or public name changes. The one API change is DEC-11's required keyword.
- No shim at a moved deep path; no re-export from a layer's `__init__.py`.
- No new layer name (DEC-8); the generator's folder rules are untouched.
- No test file moves or is renamed but `test_uml_module_size.py`, which the new guard replaces;
  tests change their imports and, for DEC-11, their verifier calls.
- No #629 item outside DEC-5's four.
- Test code is not counted by the size guard.

---

## What Changes

- A repository-wide module-size guard with a ceiling list and one exemption; the converter's own
  guard removed.
- Six import-linter `layers` contracts inside the converter's split packages; the signature test
  fails on a missing pass; the packaging test checks `rp-uml2linkml`; a pin test on
  `themes-layered`'s list.
- `.importlinter`: `themes-layered` reads `(entrypoints) > (services) > (adapters) > (domain)`;
  `layers-across-themes` 2/4 and 3/4 become one contract "adapters import no services or
  entrypoints"; 4/4 checks direct imports only and lets an entrypoint import `adapters.generated`
  and `core.adapters.telemetry` (DEC-12, DEC-13).
- Technical models `HttpSettings`, `LogContext`, `VerifiedCaller`, `AccountSummary`,
  `JwksSettings`, `DirectorySettings`, `EventEnvelope`, `EventSettings` generated into
  `adapters/generated` of their theme; `telemetry` in `core/adapters/`; `Receive`, `EpochClock`
  in `adapters/ports.py`. Their deep paths change; their top-level names do not.
- **BREAKING** (minor, 0.x): `JwksTokenVerifier(..., iris=...)` is required (DEC-11); the
  technical schemas `rp_core_services.yaml`, `rp_access_services.yaml`, `rp_events_services.yaml`
  are renamed `rp_core_adapters.yaml`, `rp_access_callers.yaml`, `rp_events_adapters.yaml`, so a
  consumer schema importing one by path changes its import (DEC-15).
- Docs and agent files state the new order.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-package-boundaries`: "Layers import downward only" takes the owner's order (DEC-6).
- `rp-developer-checks`: gains "A module holds at most 300 lines" (DEC-6).
- `rp-generation`: "Technical models are generated apart from domain models" places a shared
  technical model in the highest layer every user may import, names a group sub-package, and
  moves `HttpSettings` to `core.adapters.generated` (DEC-8, design D-10, D-11).

## Impact

`.importlinter`; `tests/unit/tooling/` (new guard), `tests/unit/package/test_theme_contracts.py`,
`tests/unit/package/test_packaging.py`, `tests/generator/unit/test_uml_pass_signatures.py`,
`tests/generator/unit/test_uml_module_size.py` (removed); the technical schemas of `core`,
`access`, `events` under `rdf_persistence/model/technical/` and their `[tool.rp-generate]` rows;
the regenerated `generated/` packages and manifests; 7 adapter modules and the importers of the
moved names (about 40 modules and their tests, imports only); `rdf_persistence/__init__.py`'s
lazy table; `docs/modules/ROOT/pages/architecture/index.adoc`, `develop/index.adoc`,
`questions.adoc`, the two pages that construct `JwksTokenVerifier`; `AGENTS.md`;
`openspec/config.yaml`; `CHANGELOG.md`; `tests/audit/scenario-map.csv`; `public-surface.json`
and the model-shape snapshot if they record the moved modules. The consumer: its two
`JwksTokenVerifier` calls already pass `iris`.

## As delivered (P-0004, 2026-12-05)

| Stage | What the shape promised | Delivered | PR |
|---|---|---|---|
| 1, guards | the size guard over both packages with 37 ceilings; six converter `layers` contracts; the signature and packaging tests | as promised, with 39 ceilings: `develop` had grown two new modules past 300 (DD-4) | #757 |
| 2, the direction declared | the owner's order in the contracts, the 20 imports as an exact waiting list, the specs, docs and agent files | as promised; two feature scenarios that stated the old rule were rewritten to the signed-off delta (DD-11) | #795 |
| 3, the direction held | the 20 imports removed, the list empty, `iris` required, the three schemas renamed | as promised; served output byte-identical (RISK-7 did not occur) | #815 |

Where the build differs from the text above, and why:

- **Ports.** Beside `Receive` and `EpochClock`, `access/adapters/ports.py` holds `PrincipalPolicy` and
  `PrincipalIris`, the structural port `JwksTokenVerifier` takes (design D-12); `TokenVerifier.iris`
  returns a `PrincipalIris`, so no adapter imports the `Iris` service.
- **Callers of the verifier.** 25 Python calls and 4 AsciiDoc calls (in `howto/serve.adoc`, `test.adoc`
  and `settings.adoc`), not "two pages". Two example apps written after the PLAN
  (`examples/first-api`, `examples/toy-library`) pass `iris=DEFAULT_IRIS`, by the owner's decision
  (DD-20, DD-21).
- **Telemetry** had 24 importers, not 23 (DD-20).
- **`public-surface.json`** keeps every name; it records `Receive` at its new module (DD-21).
- **Guards.** The waiting list's own check (L5) left with the list; L6 pins that neither layer
  contract ignores an import (DD-22).
- **Spec deltas.** True of the code: `make check-architecture` holds the order with no exception but
  DEC-12 and DEC-13, and every scenario of the three deltas has a row in `tests/audit/scenario-map.csv`.
- **Not delivered, by design:** the splits of the listed modules and the generator's layers are the
  follow-ups F1 to F7 (DEC-7); the upgrade-notes section of the breaking entries comes with the
  release that carries them (DD-24).
