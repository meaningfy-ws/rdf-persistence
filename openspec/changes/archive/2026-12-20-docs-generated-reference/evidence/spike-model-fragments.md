# Spike: model fragments for the metamodel (task 1.1, D-2)

Verdict: **yes**. The `docs` writer accepts the metamodel; no fallback is needed.

Evidence (worktree at `077afeea7`, 2026-12-05):

- `docs = "docs/modules/ROOT/partials/model"` added to the metamodel `[[tool.rp-generate]]`
  entry; `make generate` ran clean (`generated 25 target(s), no problems`, 65 s).
- Ten fragments written, `rp_<module>.adoc`, one per module of `rp.yaml`'s imports:
  core 16 anchors, provenance 7, access 7, workflow 5, files 4, discussion 4, tenancy 4,
  collections 3, annotations 2 (enums and mixins only), prefixes 1. Total 53.
- Anchors `rp_<Name>`: 53 found, 0 duplicates across all ten fragments. Every `<<rp_X,...>>`
  cross-reference in the fragments resolves to one of the 53 anchors.
- Fragments have no title and their class sections are `==`, so `leveloffset=+2` under each
  `=== rp_<module>` lands them at level 4 (`====`).
- `rp-manifest.json` gains 40 lines (the ten new outputs); `make check-generated` fails only
  because the new files are uncommitted.
