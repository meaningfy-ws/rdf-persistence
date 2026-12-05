# Seeds (secondary, never groomed)

Copied verbatim on 2026-12-01 by the planner from the lead's export of the GitHub issues
(`temp/issues/630.md`, `temp/issues/629.md` in the main checkout), body and comments.

---

## #630 Apply the module-size and layer rules to the rest of the generator and the library

created 2026-12-01T05:51:57Z

`uml-converter-followups` (#590) applied two rules to `rdf_persistence_generation/uml/`:

- **One concern, at most 300 lines per module** (its DEC-7), held by a size guard (`tests/generator/unit/test_uml_module_size.py`) whose allow-list emptied stage by stage.
- **The four cosmic-python layers** (`models/`, `adapters/`, `services/`, `entrypoints/`) with an import-linter `layers` contract (its DEC-8, D-13), the services reaching adapters only through ports.

That change kept the rest out of scope (its No-gos). This issue asks whether, and how, to apply the same rules to:

1. `rdf_persistence_generation/` outside `uml/` (`pipeline.py`, `steps.py`, `extensions/`, `checks/` and the rest);
2. `rdf_persistence/`, which already has layers per theme but no module-size rule.

A shaping session decides the scope, the threshold and the order (a survey of the modules over 300 lines and of the layer edges first), and turns it into one or more OpenSpec changes. The converter's guard, the stage-by-stage allow-list and the "a helper two siblings share goes into the leaf one of them imports" rule (D-8) are the patterns to reuse.

---
comment by costezki at 2026-12-01T09:12:27Z:
Added scope (owner's rule, 2026-12-01): **only services import adapters; an adapter never imports a service or an entrypoint.** The UML converter now holds it (`uml-layers`: entrypoints > services > adapters > models, pinned by a test; change `uml-layers-direction`). The library does not yet: its `themes-layered` contract in `.importlinter` reads `entrypoints | adapters > services > domain`, and the same direction is written in the `rp-package-boundaries` spec, `architecture/index.adoc` (around line 523), `develop/index.adoc` (line 41) and `questions.adoc` (line 38). AGENTS.md principle 1 now states the rule and names this gap. Aligning the library means moving its ports out of `services/` (or changing which side defines them) so that no adapter imports a service, then reordering the contract and the spec.

---

## #629 UML converter: settle the review findings left under the floor by uml-converter-followups

created 2026-12-01T05:51:55Z

The OpenSpec change `uml-converter-followups` (#590) gave the UML converter four cosmic-python layers and modules of at most 300 lines with one concern each. Its reviews left the findings below under the floor: none is a defect in the output, and the 16 characterisation goldens hold. Each is recorded in the archived change's `design.md` (*Delivery decisions*, the stage floors and the full review) under the id given here.

**Guards and contracts**
- No import-linter contract holds the edges inside the split packages (`adapters/qea`, `services/aggregates`, `classes`, `links`, `conventions`, `workflows`); a reversed edge would only fail at import if it made a cycle (S3-W1, S4-W3, S5-S3).
- `test_uml_pass_signatures.py` skips, rather than fails, when a listed pass is missing, so a future move can hide a pass from it (S6-W1).
- No test pins the `layers` list of `uml-layers` (S2-S3), and the packaging test checks only the `rp-generate` console script, not `rp-uml2linkml` (L45-S5).
- DEC-4's "passes are counted" is met by reading the code; no test counts the index builds or `slot_by_uri` calls (D-12).

**Structure**
- `models/dump.py` imports `yaml` in the innermost layer (L3-W1).
- Two public `Findings` classes in `services` (`context.Findings`, `aggregates.findings.Findings`) with similar methods (L45-W1).
- Two different "first usage" orders in `services/shared_slots.py` (L45-W2).
- 154 raw QEA column names across `adapters/qea/` (L45-W3).
- Flat slot modules in `services/` (`slots`, `shared_slots`, `toolkit_slots`, `member_roles`) could form a package (L3-S1).
- `ends()` returns the private `_End`; `is_own_graph` could live in `models/` (S4-S1, S4-S2).
- Small efficiency items: `shared_edges`' `min` per `_settle` loop, the package-path index built four times per layout, `lineage` as a positional tuple, a toolkit slot looked up up to four times per usage (L45-S1 to L45-S4).

**Docs and traceability**
- `howto/uml-to-linkml.adoc` names `read_qea` but not its `package` and `excluded` arguments, nor that it returns the problems as a list (stage 3 cold read).
- About 200 rows of `tests/audit/scenario-map.csv` name pre-move paths in their "covered code" note (S2-R4, S3-S1, S5-S4, S6-S3).
- Stale docstrings: `services/tags.py` (`classes.build_class`), `services/workflows/statechart.py` (the old module docstring), `services/conventions/drawings.py` (passes `PASSES` does not list) (S5-S1, S6-S1, S6-S2); PD-7's names that DEC-9 made public (S5-S2); the test design lists S1 to S6 only (L2-S7).
