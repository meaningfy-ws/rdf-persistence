# From `generator-boundary` (B10), delivered 2026-12-05

B10 stage 3 (your task 1.0's precondition) is complete on `develop` (#839, #847 and the stage-3
PR). The contract B11 plans on is `generator-boundary/design.md` "What B7 and B11 receive", as
delivered:

- **Groups.** A slot whose `slot_group` names a grouping slot gets `sh:group <G>`; `<G>` is
  `<default prefix namespace of the class's schema>groups/<group name>`, a `sh:PropertyGroup` with
  `rdfs:label` (the grouping slot's title, else its name) and `sh:order` only when it has a `rank`.
  A group name that is not a URL segment fails generation (hard rule `form_hints`). The toolkit's
  own schemas use no slot group, so your TC-1.4-3 needs a fixture shape with groups.
- **Read-only.** `shui:readOnly true` on a slot in `derived_slots(view, class)` or annotated
  `toolkit_filled: true`; today the toolkit's shapes carry it on those properties only. Your
  tasks.md (lines ~143-145) widens the read-only rule (`is_internal`, workflow state and assignee
  slots) and amends B10's contract row: that is B11's change, made in B11's PR.
- **Editor and viewer.** `shui:editor` / `shui:viewer` only where the slot carries `rp_editor` /
  `rp_viewer`; nothing is inferred from a range (DEC-9). Names and terms: the generator model's
  enums `FormEditor` and `FormViewer` (each term a value's `meaning`), page
  `reference/form-hints.adoc` (SHACL 1.2 UI Working Draft of 1 December 2026). Your design and
  tasks name `FORM_TERMS`, which no longer exists: read those enums instead.
- **Policy and workflow files** are generated into the Python folder from `rp_policy` and
  `rp_workflows` (B10 stage 2).
