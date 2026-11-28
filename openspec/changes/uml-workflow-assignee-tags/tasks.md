EPIC: uml-workflow-assignee-tags (proposal.md, #471). Decisions: DEC-1 to DEC-7; design.md D-1 to D-5.

> Derives from: `proposal.md`. Appetite SMALL, one stage, one PR.
> Review per stage: the appetite's review set (`develop/agents.adoc`).

## 1. Read the tags, write the keys, PR 1, branch `feat/uml-workflow-assignee-tags`

- [x] 1.1 Developer and lead: the probe (DEC-6). The developer adds a `StateMachine` to MWB2's
  `MWB2/workflows`, moves the `mwb:conceptual-mapping` diagram under it, tags it
  `assignable = true` and one flow `clears_assignees = true`. The lead reads the `t_object`,
  `t_diagram`, `t_objectproperties` and `t_connectortag` rows of those elements, read-only, into
  `evidence/probe.md`. Accept: the rows match [D-1](design.md#d-1), or D-1 is revised first.
  Blocks 1.2 to 1.8: none starts before `evidence/probe.md` exists.
- [x] 1.2 Lead: [D-2](design.md#d-2) in `rp_generation.yaml`, then `make generate`. Accept:
  `make check-quality`; `UmlStatechart` has `machine_name` and `uml_tagged_values`.
- [ ] 1.3 Tests first: T1 to T9 (`design.md#tests`), the builder gaining
  `state_machine(name, package, parent=0)` and `statechart(..., parent=0)` in the probe's shape,
  and `ParentID INTEGER` in `DDL["t_diagram"]` ([D-1](design.md#d-1));
  T9's scenarios copied from `features/uml-workflow-assignee-tags.feature` into
  `tests/generator/feature/uml_import.feature`. RED: no machine read, no new tags.
- [x] 1.4 [D-4](design.md#d-4): `workflow_file_problem` public in
  `rdf_persistence/collaboration/services/workflows.py`. Accept: the `workflow-assignees` load
  tests green unchanged (T10).
- [ ] 1.5 [D-1](design.md#d-1) in `uml/qea.py`. Accept: T1 to T3.
- [ ] 1.6 [D-3](design.md#d-3) and D-4's call in `uml/workflows.py`. Accept: T4 to T9;
  `make test-changed check-quality`.
- [x] 1.7 [D-5](design.md#d-5): the conventions page, the how-to pointer, the PD-5 docstring.
  Accept: `make check-docs`.
- [ ] 1.8 Lead: `make refresh-surface` (the new public name), then the stage gate
  (`make check-all`), the review set, PR closing #471.

## Roadmap

- [x] 1.1 · [x] 1.2 · [ ] 1.3 · [x] 1.4 · [ ] 1.5 · [ ] 1.6 · [x] 1.7 · [ ] 1.8

## Verification

T1 to T10 green in `make check-all`; `openspec validate uml-workflow-assignee-tags --strict`; the
clarity gate in `evidence/clarity-gate.md`; MWB2's regenerated file carries both keys and loads.
