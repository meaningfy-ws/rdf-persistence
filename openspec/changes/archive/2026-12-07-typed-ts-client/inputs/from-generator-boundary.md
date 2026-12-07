# From `generator-boundary` (B10), delivered 2026-12-05

B10 is complete on `develop` (stages 1 to 3: #839, #847 and the stage-3 PR). The contract B7
plans on is `generator-boundary/design.md` "What B7 and B11 receive", as delivered:

- **Shapes** (`<python folder>/shapes.ttl`): per property `sh:path`, `sh:name`, `sh:description`,
  `sh:order`, the constraints, and the form hints: `sh:group` to a `sh:PropertyGroup`
  (`rdfs:label`, `sh:order` when the grouping slot has a `rank`), `shui:readOnly true` on derived
  and toolkit-filled slots, `shui:editor` / `shui:viewer` from `rp_editor` / `rp_viewer`. Terms:
  SHACL 1.2 UI Working Draft of 1 December 2026; the names are the generator model's enums
  `FormEditor` and `FormViewer` (`rdf_persistence_generation/model/rp_generation.yaml`, each
  term a value's `meaning`), shown on `reference/form-hints.adoc`.
  A group's IRI is `<default prefix namespace of the class's schema>groups/<group name>`.
- **Policy file** `<python folder>/<root>.roles.yaml` and **workflow files**
  `<python folder>/workflows/<name>.workflow.yaml`, generated from the root schema's `rp_policy`
  and `rp_workflows` by the `policy` step.
- A new generator part (a client template) lives in `rdf_persistence_generation/` and imports the
  library only across `library_interface.py`; adding a module to `READING` is a change the PR
  names (it becomes a manifest input).
- The editor and viewer names are LinkML enums, so a typed client can generate them like any other
  enum of the generator model.
