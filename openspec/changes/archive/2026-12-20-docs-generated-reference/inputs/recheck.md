<!-- SECONDARY INPUT: preserved, never groomed. -->

# Re-check of the findings against develop

The review was pinned at `1431881bb`; this re-check reads develop at `9e2de5aa6` (2026-12-05), after
B15's stage 3 (PR #801 merged; stage 4 in flight). Paths under `docs/modules/ROOT/`.

| Finding | Status | Evidence today |
|---|---|---|
| F-DOC-007 (F-P4-019) | still open, changed in place | B15 stage 3 moved the hand-written tables, unchanged, into reference pages: `pages/reference/rp-uml2linkml.adoc:9-30` (options), `pages/reference/settings.adoc:21-60` (groups and defaults) and `:70-100` (IRI policy fields), `pages/reference/http-api.adoc:40-70` (routes). Generated today, as at the pin: `partials/reference/{public-api,rp-generate-usage,problem-types}.adoc` (`docs/tools/reference.py:98-111`) and the class diagrams `partials/model/rp_*.mmd`. Still missing: per-symbol signatures, metamodel slot tables, the `[tool.rp-generate]` keys from their model (hand table in `pages/howto/generate.adoc:43-…`) |
| F-DOC-010 (F-P4-020) | still open | No `llms.txt` in the repository; Grep for `llms` in `pages/` finds nothing; agents are addressed only as contributors (`pages/develop/agents.adoc`) |
| F-DOC-016 | still open, page moved | `pages/reference/models.adoc` (moved from `architecture/models.adoc`, alias kept) includes 8 partials at l.47-96; `partials/model/rp_prefixes.mmd` exists and no page includes it; `check_docs.py` checks that includes resolve (`check_includes`, l.473) but not that a partial is used |

Dropped: none.

## Facts found on develop that shape the PLAN

| Fact | Where | Consequence |
|---|---|---|
| The docs site is built in CI but published nowhere: no Pages deploy, no homepage URL; the repository is public | `.github/workflows/docs.yaml` (build only); `gh repo view` | `llms.txt` cannot sit at a site root today; it lives in the repository (DEC-5) |
| Every page carries a `:description:` line | page headers | `llms.txt` takes its one-line summaries from them, no new text per page |
| `rp-generate` already writes AsciiDoc model reference fragments (`docs` key, `asciidoc.render`), one `<module>.adoc` per module | `rdf_persistence_generation/steps.py:283-298`, `extensions/asciidoc.py:386-404`; fragment format `pages/reference/rp-generate.adoc:50-98`; the toy uses it (`tests/fixtures/library/pyproject.toml:10`) | The metamodel tables are one config key away (DEC-2); the toolkit's own metamodel target sets `diagrams` but not `docs` (`pyproject.toml:117-123`) |
| The toy service's OpenAPI document is kept byte-equal to a golden file by TC-07 | `tests/fixtures/library/golden/openapi/openapi.json` (74 paths, 803 KB); `tests/unit/api/test_openapi_served.py:17-29`; `make refresh-served-golden` | The routes are read from the golden, no service started (D-5) |
| Operations carry a `summary` and tags, and an empty `description` except listings; the document does not state what the caller needs, but the code does: each route's gate dependency names its `Action` (`router.py:874-877,932,963,997,1032-1036`: `gate.tenant(Action.X)`, `gate.aggregate(rp_path, Action.X)`, `gate.tenant_creation()`) | golden, e.g. `GET /libraries/{t}/books/{aggregate_id}` "Read a Book", tag `books`; `router.py` | The `Needs:` sentence is built from the gate's own `Action` value, never typed by hand (D-5; corrected after the review gate of 2026-12-05) |
| Per-root differences in the golden: `DELETE …/{aggregate_id}` takes `cascade` only on `ReferenceCollection` classes; listings differ in filter parameters; `/context.jsonld` has no tag and is registered outside `route_options` (`router.py:1117`) | golden; `router.py:1117-1125` | Rows split per condition; untagged operations are kept as they are (D-5) |
| `rp-uml2linkml` has a `build_parser()` like `rp-generate` | `rdf_persistence_generation/uml/entrypoints/cli.py:50` | One options renderer serves both CLIs (D-3) |
| Settings are generated pydantic models; `ToolkitSettings` holds the groups | `rdf_persistence/api/entrypoints/generated/settings/rp_api_settings.py:59`; schemas `rdf_persistence/model/technical/*/rp_*_settings.yaml` (`ifabsent`, `minimum_value`, `maximum_value`, `description`) | Tables come from `model_fields` (DEC-3) |
| `[tool.rp-generate]` entries are the generated model `GenerationTarget` | `rdf_persistence_generation/model/rp_generation.yaml:20`; `docs` slot l.1176 with `cli_flag` | The keys table comes from that model (D-4) |
| The public surface is 183 names in `rdf_persistence.__all__` and 35 in `rdf_persistence.testkit.__all__` | `uv run python -c …` on `9e2de5aa6` | One generated page, grouped by theme (D-6) |
| `check-docs` already runs `reference.py --check`, in CI on every PR (`ci.yaml` job "spec, docs and generation", `make check-spec-docs`) and in `docs.yaml` | `Makefile:483-485`; `.github/workflows/ci.yaml:77` | "Stale-checked in CI" needs no new job: every new partial joins `render()` |
| CI and the setup action pin Python 3.12; `requires-python` is `>=3.12,<4.0` | `.github/actions/setup/action.yml:10`; `pyproject.toml:22` | Signature text could differ on a newer local Python (RISK-4) |
| `split-the-api-kit` stage 3 splits `openapi.py` into `route_docs.py`, `tenant_openapi.py`, `aggregate_openapi.py`, `openapi_components.py` | `openspec/changes/split-the-api-kit/design.md:113-117`, `tasks.md:142` | Stage 2 here edits the operation descriptions wherever they live then (RISK-2) |
