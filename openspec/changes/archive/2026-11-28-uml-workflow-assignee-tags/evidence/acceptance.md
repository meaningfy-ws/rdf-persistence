# Acceptance: uml-workflow-assignee-tags

Offered to the developer, not yet demonstrated (2026-11-28, the lead). The change extends a use
case (drawing a workflow in EA), so a demo is on offer: run `rp-uml2linkml` on MWB2's model with
the machine drawn and show `assignable: true` and `clears_assignees: true` in
`conceptual-mapping.workflow.yaml`, and a `--check` line for a bad tag. The behaviour is covered by
the signed-off scenarios (T9) and the unit tests T1 to T8. The demo on MWB2's real model happens
in MWB2's `v2-06-cm-assignees`, once this change is released.
