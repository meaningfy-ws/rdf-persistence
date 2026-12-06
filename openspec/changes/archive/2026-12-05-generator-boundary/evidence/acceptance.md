# Acceptance: generator-boundary

- **Delivered:** stage 1 (#839, the generator's line to the library), stage 2 (#847, roles and
  workflows from the model), stage 3 (#854, the EA drift check and form hints, with the
  end-of-epic review and its fix pass). Released: stages 1 and 2 in 0.32.0 and 0.33.0.
- **Owner's verdict, 2026-12-05:** "i accept your recommendations": the stage-3 PR text, its
  admin merge on local gates, the lead's delivery decisions (DD-18 to DD-20, the fix passes and
  the items under the floor, design.md), the 4.1 note to MWBv2's owner as drafted, and this
  archive.
- **Acceptance demo:** not run. Use cases changed (the EA converter's `--compare`, the hints in
  the shapes, roles and workflows in the schema), so a demo is the owner's to ask for; none was
  asked for in the close. Evidence instead: the TC tables of tasks.md held by tests, each spec
  scenario named by a test's marker (`make check-map` green), the last `make check-all` green on
  `c8be550a0` (handover.md).
- **Validation (a person):** the owner, on the reports above. The agents verified; no agent marks
  validation done.
