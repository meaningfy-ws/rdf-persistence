<!-- Parents: issue #590, the findings under the floor of uml-converter-restructure (#343; PRs #580,
     #585, #589; design D-7, D-10, D-11); the owner's DEC-2 of 2026-12-01 (the module splits and the
     cosmic-python layers). Code read on origin/develop at f3f2819b3. -->

# EPIC: settle the UML converter's follow-ups and give it a clean, layered structure

## Appetite

**LARGE.** Re-sized on 2026-12-01 from SMALL when the owner changed DEC-2: boundaries move between
owners (four layers, seven modules split into sub-packages) and every module of
`rdf_persistence_generation/uml/` migrates, with its importers and tests. Seven stages, one PR each
(DEC-5), and an eighth the owner added at the close (D-13). The output does not change.

## Why

`uml-converter-restructure` fixed every Critical its reviews found and listed the rest in #590.
Most are still in the code: an index rebuilt in a loop, constants with two homes, state nothing
reads, a `Context` that repeats `Classified`. Seven modules of `uml/` are also over 360 lines and
each mixes several concerns, up to 946 lines for the reader, so a change to one concern reads and
risks the others. The owner wants the converter to follow clean-code practice and the cosmic-python
architecture: a module per concern, packages for the large units, and layers whose direction a
contract enforces.

## Solution outline

1. **Structure items** (stage 1): #590's small fixes, and the guards made ready for sub-packages:
   the three AST guards read every module below `uml/`, and a size guard holds DEC-7's threshold.
2. **Layers** (stage 2): `uml/` gets `models/`, `adapters/`, `services/`, `entrypoints/` (DEC-8);
   every module that does not split moves into its layer unchanged; an import-linter `layers`
   contract joins the purity contract.
3. **Splits** (stages 3 to 6): the reader, the aggregate pass, then `classes` and `links`, then
   `conventions`, `workflows`, `convert` and `toolkit_slots` become cohesive submodules in their
   layer, one concern each; the size guard's allow-list empties.
4. **Indexes** (stage 7): `lay_out` builds its usage and label indexes once.
5. **Proof** at every stage: the characterisation goldens and `test_uml_golden.py` unchanged, the
   generator tests green, `make check-generated` changing only the manifests' inputs, both
   contracts green, GitNexus impact before each move.

Each #590 item and its fate: [`inputs/qa.md#triage`](inputs/qa.md#triage). The module map, the
splits, the anti-patterns, the error matrix and the tests: [`design.md`](design.md). The tasks:
[`tasks.md`](tasks.md).

## Key decisions

Every decision is **accepted by the owner** (2026-12-01, through the coordinator): DEC-1, DEC-3,
DEC-4 and DEC-6 in round 1; DEC-2 as the owner's changed answer; DEC-5 (revised) and DEC-7 to
DEC-10 in round 2, all as recommended, with the LARGE appetite
([`inputs/qa.md`](inputs/qa.md#the-owners-answers-to-round-2-2026-12-01-through-the-coordinator)).

- **DEC-1 Scope (owner: (b)).** The triage of `inputs/qa.md#triage`; with DEC-2, I-15 is in: 18
  items planned, 5 dropped (I-17 conditional, I-19 unobservable, I-20 rejected in D-10, I-22
  unreachable, I-23 tooling).
- **DEC-2 Split, to clean-code and cosmic-python standards (owner).** In the owner's words: "split,
  as they and other modules must follow the best practices of clean code; at that size they
  deserve modules of their own, with submodules and logic, and a proper clean Cosmic-Python
  architecture refactoring." Applied to every module of `uml/` by DEC-7 and DEC-8.
- **DEC-3 `Context` holds one `classified` (owner: (a)).**
- **DEC-4 No timing; the passes are counted (owner: (a)).**
- **DEC-5 Seven stages (revised).** Context: each module should move once, and the index edits
  should be reviewed alone. Options: (a) structure, layers, `qea`, `aggregates`, `classes` and
  `links`, the other four splits, indexes; (b) indexes before the splits; (c) flat splits first,
  layers last. **Recommended: (a).** Reason: each module moves once, into its final home; the
  reader goes first since its own goldens pin it; the index edits, the only ones that can change an
  order or a first match, stay last and alone; (c) moves seven modules twice.
- **DEC-6 The 11 map rows #590 names become `none` (kept as recommended).**
- **DEC-7 A module holds one concern and at most 300 lines.** Context: seven modules are 361 to 946
  lines; no gate limits a module's size (Xenon ranks complexity; ruff has no line rule). Options:
  (a) cohesion only; (b) one concern and at most 300 lines, enforced by a guard test whose
  allow-list empties as stages land; (c) the same at 400. **Recommended: (b).** Reason: at 300
  every module over the line mixes concerns and every module under it but `toolkit_slots` holds
  one; at 400, `links` (361, three concerns) would pass; a number without a test drifts back.
  Against `AP-OVER-FRAGMENTATION`, a new module holds a whole concern, not one helper.
- **DEC-8 `uml/` takes the four layers.** Context: the skill puts `models/`, `adapters/`,
  `services/`, `entrypoints/` inside each component; the purity contract already separates the
  passes from the reader, the writer and the command line. Options: (a) four layer packages and a
  `layers` contract; (b) concern sub-packages in a flat `uml/`; (c) the layers in a later change.
  **Recommended: (a).** Reason: it names the boundary the contract enforces and what the owner
  asked for; (b) keeps a flat package of about 30 modules; (c) moves every module twice.
- **DEC-9 Empty `__init__.py`, one import path per name.** Options: (a) every `__init__.py` empty,
  callers import from the defining submodule, a helper used by a sibling loses its underscore;
  (b) each package re-exports its public names. **Recommended: (a)**, except DEC-10. Reason: the
  restructure's no-shim rule; one home per name for GitNexus and `ast-grep`.
- **DEC-10 The public reader moves to `rdf_persistence_generation.uml.adapters.qea.read_qea`.**
  Context: the how-to `howto/uml-to-linkml.adoc` documents `uml.qea.read_qea`. Options: (a) the new
  path, exported by `adapters/qea/__init__.py`, the how-to updated and a `CHANGELOG.md` *Changed*
  entry; (b) `qea/` stays outside the layers; (c) an alias at the old path. **Recommended: (a).**
  Reason: version 0.22.0 announces a moved path in its changelog; (b) breaks the layer rule for
  one adapter; (c) is a shim.

## Rabbit-holes

- **The guards go blind.** The context-write, EA-terms and purity guards glob `uml/*.py`: a module
  moved into a sub-package would leave their sight silently. Stage 1 makes them recursive before
  anything moves ([design.md#error-matrix](design.md#error-matrix)).
- **Import cycles between new siblings.** A split can make two submodules need each other; the
  shared piece moves to the one the other imports ([design.md#anti-patterns](design.md#anti-patterns)).
- **The reader's order.** `qea`'s problems and records come out in the order its methods run;
  the split keeps one orchestrator calling them in that order.
- **GitNexus CRITICAL by count.** Moving modules rates CRITICAL by the number of moved symbols
  (restructure D-6); each stage shows the rating to the owner before its moves.
- **`make generate` in a shared worktree.** Every module of the generator is an input of all 28
  `rp-manifest.json` files ([tasks.md](tasks.md), preamble).

## No-gos

- No behaviour change: no problem, report line, schema, roles or workflow file changes; no golden
  is refreshed; `rp-uml2linkml`'s command and options stay.
- No change to `classes._check_clashes`, `_enumerations`, `connectors.wrong_direction` or
  `layout._references`' handling of a missing child (I-19, I-20, I-22).
- No test file moves or is renamed: tests change their imports only.
- **The rest of the generator and the library are out of scope.** `rdf_persistence_generation/`
  outside `uml/` (`pipeline.py`, `steps.py`, `extensions/`, `checks/` and the rest) and
  `rdf_persistence/` keep their structure; applying DEC-7 and DEC-8 to them is a later change
  ([tasks.md#open-issues-r-0012](tasks.md#open-issues-r-0012)).

---

## What Changes

As delivered (reconciled with the code before the last merge, rule P-0004):

| Stage | Tasks | PR | State |
|---|---|---|---|
| 1 Structure items and guards | 0.1, 1.1 to 1.4 | #618 | merged |
| 2 The four layers | 2.1 | #622 | merged |
| 3 The reader | 3.1 | #623 | merged |
| 4 The aggregate pass | 4.1 | #624 | merged |
| 5 Classes and links | 5.1, 5.2 | #625 | merged |
| 6 Conventions, workflows, convert, toolkit slots | 6.1 to 6.4 | #626 | merged |
| 7 Indexes | 7.1 | #627 | merged |
| 8 The toolkit port, the layer order (D-13) | 8.1 | #628 | merged |
| Close | 7.2 | #590 closed; follow-ups #629, #630 | done |

- Stage 1: #590's structure items ([design.md#pd-2](design.md#pd-2), [#pd-3](design.md#pd-3)),
  recursive guards, a module-size guard, 11 map rows re-levelled.
- Stage 2: `uml/models/`, `uml/adapters/`, `uml/entrypoints/`, `uml/services/`; 21 modules moved
  with only their imports changed (the 21st is `toolkit_slots`, D-5); an import-linter `layers`
  contract that also placed each module waiting for its split; the console script's target.
- Stages 3 to 6: eight modules split by concern, six into sub-packages (`adapters/qea/`,
  `services/aggregates/`, `services/classes/`, `services/links/`, `services/conventions/`,
  `services/workflows/`) and two into flat siblings (`services/convert.py` with
  `services/schemas.py`; `services/toolkit_slots.py` with `services/member_roles.py`); the how-to's
  reader path and a changelog entry. Every module of `uml/` is at most 300 lines (the largest, 253)
  and `OVERSIZED` is empty.
- Stage 7: the usage and label indexes, built once per `lay_out`; `split_toolkit` asks for each
  slot once.

**Where the delivery departs from the shape**, each a delivery decision in
[design.md](design.md#delivery-decisions):

- PD-7's cuts moved where they would have made a cycle or a one-helper module: a helper two
  siblings share lives in the leaf one of them imports (D-8, D-9); names only their own module
  uses keep the underscore (D-10); `lines` imports `notes`, `schemas` names `build_enums` and
  `build_classes` (D-11); the reader's `objects` and `boundaries` joined `class_rows` and
  `diagram_rows` (D-7).
- "No behaviour change" holds for the output (every golden byte-identical). Two internal
  differences no output shows: a clause of `_resolve_package` that could never match is gone
  (D-7), and a frozen-class `AttributeError` reads "Screened is frozen" (D-10).
- DEC-4's "the passes are counted" is met by reading the code, not by a test (D-12).
- The layer order PD-6 enforced let a service import an adapter (`adapters.toolkit`), which
  `AGENTS.md` principle 1 reads the other way (D-6); the owner chose to reorder now: stage 8 adds
  a toolkit port and the order entrypoints > adapters > services > models (D-13).
- Not delivered, for the follow-up #629 (and #630 for the rest of the generator and the
  library): contracts on the edges inside each split package, the how-to's `read_qea` arguments,
  the
  map's stale "covered code" notes, and a signatures test that skips instead of failing (the
  floors of design.md).

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

(none: `rp-uml-import` holds unchanged; the output is byte-identical)

## Impact

Every module of `rdf_persistence_generation/uml/`; `.importlinter`; `pyproject.toml`
(`rp-uml2linkml`'s target); the imports of the 33 test files that import `uml` (the guards and
`test_uml_module_size.py` besides);
`tests/audit/scenario-map.csv`; `docs/modules/ROOT/pages/howto/uml-to-linkml.adoc`;
`CHANGELOG.md`; the 28 regenerated `rp-manifest.json` files. No library code; no consumer change
but the reader's import path (DEC-10).
