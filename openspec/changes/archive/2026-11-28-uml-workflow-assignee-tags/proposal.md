<!-- Parents: capability rp-uml-import (requirement "Workflows drawn as state machines convert to
     workflow files", PD-5 of 2026-11-21-uml-roles-and-workflows) and rp-workflow (the file keys
     `assignable` and `clears_assignees` of 2026-11-28-workflow-assignees, DEC-3, DEC-5). Closes
     issue #471. Serves MWB2's `v2-06-cm-assignees` (blocked by #471): the consumer's change names
     this change id (D-12). Seeds: inputs/seed.md; Q&A: inputs/qa.md. -->

# EPIC: The converter reads `assignable` and `clears_assignees` from a drawn workflow

## Appetite

**SMALL**: one capability (`rp-uml2linkml`'s workflow rule, PD-5) touched in a few places: the
`.qea` reader, the generator's `UmlStatechart`, `uml/workflows.py`, one library function made
public, and the conventions page. One stage, one PR.

## Why

0.17.0 lets a workflow file say `assignable: true` and a transition `clears_assignees: true`, but
the converter writes the workflow file from the drawn Statechart and knows neither key. A
consumer that draws its workflow in EA can only hand-edit a generated file, which the next
conversion overwrites. MWB2's conceptual-mapping assignees (`v2-06-cm-assignees`) wait on this.

## Solution outline

A workflow drawn in EA can carry both settings, and the file the converter writes has them:

- **The workflow.** EA keeps no tagged value on a diagram, so the workflow's own settings sit on a
  `StateMachine` element that owns the Statechart diagram (DEC-1). Its tag `assignable` gives the
  file's `assignable`. A diagram with no owning machine converts as today, not assignable.
- **The transition.** A StateFlow may carry `clears_assignees` beside `roles` and
  `comment_required`.
- **The file.** Each key is written only when `true`, as `comment_required` is today (DEC-2).
- **The check.** A bad tag name or value, and a clearing transition on a workflow that is not
  assignable, are convention problems: `--check` lists them and a run fails on them (DEC-3, DEC-4).
- **The docs.** The UML conventions page and PD-5 (in `uml/workflows.py`) list both tags and the
  machine.

Success: MWB2 draws the machine, tags it and its approve flow, runs `rp-uml2linkml`, and gets
`assignable: true` and `clears_assignees: true` in `conceptual-mapping.workflow.yaml`, which the
service loads. Failure shows as a `--check` line naming the element, never as a file silently
missing a key.

## Key decisions

- **DEC-1** (Q-1): the workflow-level tags sit on an EA `StateMachine` element that
  owns the Statechart diagram (the diagram's parent in EA's browser); the reader reads that
  element's tagged values for the diagram. Reason: the issue names it, it is the UML home of a
  machine's properties, and EA has no diagram tags. Rejected: a tag on the Initial node (a
  workflow property on a pseudostate); the diagram's notes (free text, not a tag).
- **DEC-2**: the tag names and values are the file's keys: `assignable` on the machine,
  `clears_assignees` on a StateFlow, each `true` or `false` written exactly so, `false` when absent
  and then left out of the file. Reason: one vocabulary across EA, the file and the docs, as
  `comment_required` already does. Rejected: other names (`rp_assignable`), or writing `false`.
- **DEC-3**: an unknown tag name, a tag given twice, or a value other than `true`/`false` is a
  convention problem naming the element: `workflow_definition` for the machine's tags (naming the
  diagram and the machine), `workflow_transition` for a flow's. `--check` reports it and exit 1.
  Reason: the issue's ask, and the converter refuses rather than ignores. Rejected: ignoring an
  unknown tag on the machine.
- **DEC-4** (Q-2): a clearing transition on a workflow that is not assignable is
  caught at conversion by the library's own file rule, made a public function
  (`workflow_file_problem`) that `load_workflow` and the converter both call. Reason: one source
  for the rule, and `--check` sees it. Rejected: copying the rule into the converter; leaving it to
  the staged load at write time, which `--check` never reaches.
- **DEC-5** (Q-3): a `StateMachine` in the converted packages that owns no read
  Statechart, owns two, or is itself inside another element is `no_rule`; a state whose EA parent
  is the machine is not a substate. Reason: never ignore a misdrawn machine; MWB2 may move its
  states under the machine. Rejected: ignoring such a machine.
- **DEC-6** (Q-4): before code, the developer draws the machine in MWB2's model and
  the lead reads its rows (read-only) into `evidence/probe.md`; the fixtures copy that shape.
  Reason: no `.qea` in reach shows how EA stores it (RISK-1). Rejected: building on the assumption.
- **DEC-7**: a model that draws no `StateMachine` and neither new tag converts byte for byte as
  before (the requirement "A model without roles or workflows converts as before" extends to it).

## Rabbit-holes

- Reading EA's composite states, submachines, regions or entry points while touching the machine:
  the converter still refuses them.
- Making the machine the workflow's name or IRI: the diagram stays the source of both (PD-5 step 1).
- Re-deciding the library's rule for a clearing edge: it is #426's (DEC-5 there); this change only
  reports it earlier.
- Ordering: this change ships in a toolkit release before MWB2's `v2-06-cm-assignees` is shaped.

## No-gos

- No other workflow-level tag (no `assign_roles`, no labels, no descriptions).
- No tags on a State or on the Initial node; a tag there stays unread, as today.
- No tagged values read from a diagram's notes or style.
- No change to the workflow file format, `load_workflow`'s behaviour or the service.
- No edit of MWB2's model or files; MWB2 draws and regenerates in its own change.
- No support for a Statechart owned by a class or other non-machine element beyond today's.

---

## What Changes

- `rp-uml2linkml` reads `assignable` from the `StateMachine` owning a Statechart diagram and
  `clears_assignees` from each StateFlow, and writes them into the workflow file when `true`.
- A `StateMachine` element in the converted packages is read, not refused, when it owns exactly
  one read Statechart; a state under it is not a substate.
- A bad tag, a misdrawn machine, or a clearing flow on a workflow that is not assignable is a
  convention problem `--check` reports.
- The library's workflow file rule becomes the public function `workflow_file_problem` (new public
  name, no behaviour change).
- The UML conventions page and the PD-5 docstring list the machine and both tags.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-uml-import`: a drawn workflow carries `assignable` and `clears_assignees`.

## Impact

- Code: `rdf_persistence_generation/uml/qea.py`, `uml/workflows.py`,
  `rdf_persistence_generation/model/rp_generation.yaml` (and its generated module),
  `rdf_persistence/collaboration/services/workflows.py` (one rename to public).
- Tests: `tests/generator/uml_qea.py` (builder), `tests/generator/unit/test_uml_qea.py`,
  `uml_workflow_rows.py`, `test_uml_workflows.py`, `tests/generator/feature/uml_import.feature`.
- Docs: `reference/uml-conventions.adoc`, `howto/workflow.adoc` (one pointer).
- Public API: one new name; minor version.
- Consumer: MWB2 adds a `StateMachine` to `MWB2/workflows`, moves the diagram under it, tags it.

## Reconciliation (as delivered)

Delivered in one PR, one stage (SMALL). The probe ran first (`evidence/probe.md`): EA stores the
machine as D-1 assumed. Challenged by one L2+L3 review pass (8 findings, none Critical, all under
the floor, D-12). Acceptance: `evidence/acceptance.md`.

| Shape item | Final state | Where |
|---|---|---|
| DEC-1 the machine owns the diagram and carries `assignable` | delivered | 44538384, 602d84dc |
| DEC-2 tag names and values are the file's keys; written only when true | delivered | 602d84dc |
| DEC-3 a bad tag is a convention problem naming the element | delivered, D-3's messages | 602d84dc |
| DEC-4 one source for the clearing rule (`workflow_file_problem`) | delivered | 9f7dab67, 602d84dc |
| DEC-5 a misdrawn machine is `no_rule`; a state under it is no substate | delivered | 44538384 |
| DEC-6 the probe before code | delivered, on a copy of MWB2's model drawn by the developer | 01a3a82c |
| DEC-7 no machine converts byte for byte as before | delivered; the existing file-text tests unchanged and green | 602d84dc |
| Docs (D-5) | delivered | 6a392b7a |

**Differences from the shape, with the reason:**

- **What Changes, the generator model:** besides `rp_generation.yaml`, `make generate` refreshed
  every package's `rp-manifest.json`, because `uml/qea.py` and `uml/workflows.py` are inputs of
  the generation; no generated code changed beyond `UmlStatechart`.
- **Impact, public API:** `workflow_file_problem` is a public function of its module; the
  public-surface file tracks package exports only, so `make refresh-surface` recorded no change
  (D-8).
- **Impact, consumer:** the probe drew the states left in the package, not moved under the
  machine; both shapes are supported and tested (T2).
- **Not delivered here:** MWB2's own model change, in its change `v2-06-cm-assignees`, after the
  release.
- **Under the floor, open:** review W1 to S8 (`design.md`, D-12).
