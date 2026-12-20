<!-- SECONDARY INPUT: preserved, never groomed. -->

# Seeds (secondary, never groomed)

Shaped 2026-12-05 by a planner of the lead's shaping session, from the approved backlog of the
archived review `openspec/changes/archive/2026-12-04-toolkit-critical-review/` (`R/`).

## The seed

Backlog row B16 "Docs: generated reference and docs for agents" (`R/analysis/p8-synthesis.md:106`):
MEDIUM, "reference half hand-written; no docs for agents", risk none, depends on B15 (the tree
fixed), MWBv2 cost none.

Findings: F-DOC-007 (same work as F-P4-019), F-DOC-010 (same work as F-P4-020), F-DOC-016.
Gaps of the docs restructure (`p8-synthesis.md` § Docs restructure, § 4): G4 (`rp-uml2linkml`
reference, generated), G5 (per-symbol signatures, metamodel tables), G12 (`llms.txt` and raw pages).
§ 5 row 2 scopes the EPIC: HTTP reference from OpenAPI; settings, `rp-uml2linkml`, metamodel tables,
signatures; `check-docs` flags an unused partial; `llms.txt`.

The lead's brief (2026-12-05) adds: generate the Python API, CLI, HTTP (from the served OpenAPI),
settings (from the generated settings models) and model reference; reuse first (P-0008); each
generated page checked by `make check-docs` and stale-checked in CI; `llms.txt` and raw pages for
adopters' agents (peers: Directus, TerminusDB, FastAPI, Supabase); define what an adopter's agent
reads first; work within B15's tree and freshness tags and say which B15 pages are replaced;
generic only.

B15's hand-off (`openspec/changes/docs-first-hour/tasks.md` "Open issues"; its DEC-5, DEC-6):
replace the hand-written text of `reference/{http-api,settings,rp-uml2linkml,rp-generate}.adoc`,
the `rp_prefixes` include, the rewrite of `reference/index.adoc`; and from its stage 3 review:
the `[tool.rp-generate]` keys table left in `howto/generate.adoc`, the `rp-generate` usage included
on two pages.

## What was read

`AGENTS.md`; the shaping brief for B3 to B5 (applied to this EPIC); `R/analysis/p8-synthesis.md`
(row B16, § Docs restructure, Appendix A rows 31, 43, 121 and the P4 rows); `R/analysis/docs-inventory.md`
(F-DOC-007, 010, 016); `R/analysis/p4-landscape.md` (F-P4-019, 020);
`openspec/changes/docs-first-hour/` (proposal, design D-11 to D-15 and stage 3 review, tasks §4 and
Open issues, page-map, handover); `docs/tools/reference.py`, `docs/tools/check_docs.py` (outline),
`Makefile` docs block, `.github/workflows/{ci,docs}.yaml`, `docs/antora*.yml`, `docs/package.json`,
`docs/modules/ROOT/nav.adoc`, the reference pages, `tests/dump_openapi.py`,
`tests/unit/api/test_openapi_served.py`, the toy's served OpenAPI golden, `rdf_persistence_generation/`
`{steps.py,extensions/asciidoc.py,uml/entrypoints/cli.py}`, `pyproject.toml` (`[[tool.rp-generate]]`),
the settings schemas, `openspec/specs/rp-developer-checks/spec.md`; in-flight changes that touch the
same files (`split-the-api-kit`, `module-size-and-layers`, `typed-ts-client`).
