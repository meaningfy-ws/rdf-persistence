# Seeds: session-and-converter-structure

Secondary input, preserved, never groomed. Copied verbatim on 2026-11-28 by the planner.

## Issue #453 (source: `temp/issues/453.md`, read 2026-11-28)

# #453 Follow-ups of aggregate-composition and dependent-aggregates: the end-of-epic review's floor
The end-of-epic full review (P-0005) of the changes `aggregate-composition` (PRs #448, #449, #451) and `dependent-aggregates` (PRs #446, #450, #452) found no Critical defect that is not fixed. These findings fell under the floor; each is one line in `design.md` D-17 (aggregate-composition) and D-13 (dependent-aggregates). Nothing is broken; they make the next change harder.

**Session (`rdf_persistence/persistence/services/session.py`)**
- Move the cascade, the whole checks and the late-part guards (`_cascade`, `_discover`, `_veiled`, `_named`, `_check_wholes`, `_late_part_guards`, `_note_unlated`, `_refuse_*`, and the state `_parts`, `_wholes`, `_unlated`, `_cascaded`) into a `Cascade` collaborator beside `services/dependence.py`. The file has 2278 lines.
- `_refuse_late_parts` / `_refuse_gone_wholes` ask one question per root after a refusal; one ASK would do.
- `Session.__init__` takes `dependents` and `dependence` (one letter apart); bundle or rename. Kit, Tenancy and the fake repeat the forwarding.

**One rule, two homes**
- The concrete-descendants walk and the pointer lookup exist in `rdf_persistence_generation/checks/dependence.py` and in `schema/services/schema_structure.py`; the check should call the library's.
- `is_whole` rebuilds every dependence link per class while the OpenAPI document is built (quadratic); compute the links once per view.

**Converter (`rdf_persistence_generation/uml/`)**
- Split `_Pass` in `aggregates.py` (about 40 methods): screening, reach, owned ends, root comparison.
- Cache `part_ids` and the ancestors once after screening.
- One home for `DIRECTED`, `BIDIRECTIONAL`, `ARROW`, `DOMAIN`, `MODULE_KIND`; `conventions.py` should not import reader constants from `qea.py`.
- A test pinning the order of `convert._adopt`; `check_reach` to reuse `wholes_of`; `_hidden` to reuse the connector rows already read; `Usage.order` read by position.
- Dependence handling spread over `links.py`, `aggregates.py`, `classes.py` and `context.py` (`Context.dependent_on` as a side channel); `_dependence_end` returns free strings and both decides and records.
- `cycle_through` walks every simple path (exponential on a crafted model) and `walk` recurses (a chain over about 1000 classes ends in `RecursionError`); both on paths only a broken or huge model reaches.

**Tests**
- The batch-mode rows of the dependent cascade (a `CommitTooLarge` from a later batch; a `NotFound` in a batch whose whole an earlier one removed) have no test.

Refs: aggregate-composition D-13 D-15 D-17; dependent-aggregates D-7 D-11 D-13; #343


## Issue #343 (source: `gh issue view 343 --comments`, read 2026-11-28)

### Title

uml converter: the deferred restructure of #229

### Body

The structural half of #229, deferred by `converter-hardening` DEC-1
(SMALL appetite; the import-graph half is rewritten by
generator-module-cycles, #208/#206). `converter-hardening` closes #229
with its robustness and test items; these remain:

- One owner for package paths, exclusion, admission and the
  association-class test: the reader (`qea.py`) emits each package's
  path and exclusion once, instead of `qea.py` and `modules.py`,
  `classes.py`, `links.py` each owning them (D-22 W-2).
- Converter passes return values the next pass takes as arguments,
  instead of filling `Context` in an order nothing enforces.
- `Usage` (`slots.py`) and `Composed` (`mixins.py`): generate them, or
  record why not (D-24).
- Split `slots.py` (multiplicity, shapes, XSD typing, shared-slot homes,
  toolkit-slot reuse); move the import-graph code out of `convert.py`
  (coordinate with generator-module-cycles); the boundary geometry out
  of `qea.py`.
- Shared helpers (`annotation`, `description_of`) imported across peer
  passes; the "no note" rule written three times; an import contract
  stating the converter passes are pure.
- Indexes for the repeated scans on a large model (S-3).

Refs: converter-hardening DEC-1, #229

### Comments

- costezki: Three items of this issue are taken by the change `aggregate-composition` (#437, DEC-13), which rewrites their code anyway:

1. The boundary geometry leaves `qea.py`: that change stops reading boundary geometry.
2. Its new passes (composition tree, root derivation, conventions) take their inputs as arguments and return their results, instead of filling `Context`.
3. The "no note" rule gets one home in its conventions pass.

The rest stays open here: one owner for package paths, exclusion and admission; the existing passes returning values; splitting `slots.py`; generating `Usage` and `Composed`; indexes; the import contract.
- costezki: The change `aggregate-composition` stage 1 (PR #448, merged) delivered the three items it took (DEC-13): boundary geometry left `qea.py`; the new passes in `uml/aggregates.py` take arguments and return generated records; compositions have one home. The rest of this issue stays open.

## The lead's brief (2026-11-28, summarised by the planner)

- Appetite expected MEDIUM, behaviour-preserving refactor, two stages likely: stage 1 the
  persistence `Session`, stage 2 the UML converter in `rdf_persistence_generation/uml/`.
- Planned now, delivered last: after `generic-api-collection-routes` (its stage 2 adds a batch
  write through the unit of work), `floor-behaviour-fixes` (adds an absence guard to the commit)
  and `assignee-release-hardening`, which touch neighbouring code.
- Characterisation tests first wherever a seam moves; behaviour unchanged, proven by the existing
  suite plus the new characterisation tests.
- Proposed shape: a `Cascade` collaborator beside `services/dependence.py`; one query instead of
  one per root in `_refuse_late_parts` / `_refuse_gone_wholes` (decide); bundle or rename
  `dependents`/`dependence`; the generator's dependence check calls the library's walk; `is_whole`
  computes the links once per view; the converter items of #453; `cycle_through` and `walk`
  iterative or bounded (decide: fix or no-go with reason); the two batch-mode test rows; fold in
  #343 where it fits, else record why not.
- Precedents: `aggregate-composition` D-13, D-15, D-17; `dependent-aggregates` D-7, D-11, D-13;
  `converter-hardening` DEC-1.
