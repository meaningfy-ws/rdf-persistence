# From `generator-boundary` (B10), delivered 2026-12-05

B10 is complete on `develop` (stages 1 to 3: #839, #847 and the stage-3 PR). The contract B7
plans on is `generator-boundary/design.md` "What B7 and B11 receive", as delivered:

- **Shapes** (`<python folder>/shapes.ttl`): per property `sh:path`, `sh:name`, `sh:description`,
  `sh:order`, the constraints, and the form hints: `sh:group` to a `sh:PropertyGroup`
  (`rdfs:label`, `sh:order` when the grouping slot has a `rank`), `shui:readOnly true` on derived
  and toolkit-filled slots, `shui:editor` / `shui:viewer` from `rp_editor` / `rp_viewer`. Terms:
  SHACL 1.2 UI Working Draft of 1 December 2026; the table is
  `rdf_persistence_generation/form_terms.py` `FORM_TERMS`, shown on `reference/form-hints.adoc`.
  A group's IRI is `<default prefix namespace of the class's schema>groups/<group name>`.
- **Policy file** `<python folder>/<root>.roles.yaml` and **workflow files**
  `<python folder>/workflows/<name>.workflow.yaml`, generated from the root schema's `rp_policy`
  and `rp_workflows` by the `policy` step.
- A new generator part (a client template) lives in `rdf_persistence_generation/` and imports the
  library only across `library_interface.py`; adding a module to `READING` is a change the PR
  names (it becomes a manifest input).
- Open for B7 or B11 to decide: the editor and viewer names are free strings checked against the
  table (the hard rule `form_hints`); a LinkML enum for them is under the floor of B10's final
  review, to do when a typed client wants typed names.
