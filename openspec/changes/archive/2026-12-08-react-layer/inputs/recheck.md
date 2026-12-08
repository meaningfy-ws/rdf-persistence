<!-- SECONDARY INPUT: preserved, never groomed. -->

# Re-check of B11's findings on develop (9e2de5aa6, 2026-12-05)

The review was pinned at `1431881bb`. Read by the planner; no test, `make` target, npm install or
re-index run (delivery sessions share the machine). B7 and B10 are on `develop` as plans only.

| Finding | State | Evidence today | Note |
|---|---|---|---|
| F-P6-002 | open | the TypeScript step writes types only (`rdf_persistence_generation/templates/typescript/module.ts.jinja`); no client and no UI code under `rdf_persistence_generation/`; the only `package.json` is `docs/package.json` | B7 plans the client; nothing plans the UI side but this change |
| F-P5-004 | open | no UI artefact is generated; the shapes carry `sh:name`, `sh:description`, `sh:order` (`tests/fixtures/library/domain/generated/shapes.ttl:1140-1301`) and no group or hint; B10 DEC-9 plans the hints | **the shapes are not served**: the only public schema route is `GET /context.jsonld` (`rdf_persistence/api/entrypoints/router.py:1117-1131`); the shapes are read from the generated folder for validation only (`api/services/shacl.py:78-93`) |
| F-P6-004 | measured here | `inputs/generic-share.md` (the first consumer's front end, read-only) | generic list, detail and form code is 31.6 % of its app code; 19 to 24 % absorbable |

## Facts that shape the plan, found in the re-check

- **The toy is `tests/fixtures/library/`, not `examples/toy-library/`.** B7 calls the test toy "the
  toy" (`typed-ts-client/design.md` D-5, D-7): `tests/fixtures/library/web/src/domain/generated/`
  holds its TypeScript (18 modules, `rp_service.ts`), `tests/toy_service.py` serves it over the fakes,
  and B7's run tests start it on loopback. **`examples/toy-library/web/` does not exist**: the
  tutorial example (`examples/toy-library/`) has no TypeScript target, and its model holds two
  classes, `Book` and `Library` (`models/library_catalogue.yaml:37-68`), included by tag in the
  first-hour pages that the in-flight `docs-first-hour` edits.
- **The test toy has what the stories need**: a workflow class with assignees (`Book`, filters
  `workflow_status` and `assigned_to` on its listing), a file class (`Scan`), comments (B6), language
  strings (`Book.titles`, `{"@value", "@language"}[]`, `books.ts:18`), enums (`genre`), dates
  (`published`), references (`sequel_of`, `written_by`, `shelf`) and owned parts (chapters).
- **Reads say what the caller may do.** Every read answers `Allowed-Actions` (`read, modify,
  delete`) and `Held-Roles` (`negotiation.py:25-26`; `rp-service-api` "Reads tell the caller what it
  may do"): edit, delete and move buttons can follow them with no new route.
- **A refused delete names its referrers** (`InUseProblem`, `rp_service.ts:551`), so a delete
  dialog needs no extra call to list them.
- **The listing takes what a generic list needs**: `limit`, `offset`, `cursor`, `fields`, `sort`,
  one filter per slot and a `~` contains filter per text slot (`label~`), in the golden document
  (`tests/fixtures/library/golden/openapi/openapi.json`, `GET /libraries/{t}/books`).
- **A validation refusal is one string.** `validation_detail` (`problems.py:282`) writes one
  `field: message` per error into `detail`; no structured per-field list exists.
- **The workflow definitions are not served.** `GET {member}/transitions` is the move history
  (`router.py:972-977`); the class-to-workflow map lives in `Workflows.for_class`
  (`collaboration/services/workflows.py:226`).
- **The event stream needs a bearer token** (`sse.py`, `GET …/rp-events` gated by `read`); a
  browser `EventSource` cannot send one, so a fetch-based reader is needed.
- **JSON keys come from the context.** `sh:name` is the title ("Publication date"), not the key; the
  context maps each key to its IRI, and in the toy no two keys share an IRI (204 IRIs, 0 shared;
  computed from `context.jsonld`).
- **Node shapes are named by the class**: `lib:Book a sh:NodeShape ... sh:targetClass bibo:Book`
  (`shapes.ttl:53-60`), every inherited property flattened into `sh:property` (18 on `Book`).
- **The UI test tool is unnamed.** `AGENTS.md` has no `UI tests:` line and the repository has no
  `playwright.config.*` or `cypress.config.*` (ui-testing, "Which tool": ask the developer).
  Features run through pytest-bdd (`pyproject.toml:91`, 52 `.feature` files under `tests/`).

## Libraries checked (npm and PyPI registries, 2026-12-05)

| Package | Latest | Released | Licence | Note |
|---|---|---|---|---|
| `@ulb-darmstadt/shacl-form` | 4.0.1 | 2026-11-12 | MIT | a web component; RDF in, RDF out; peers n3, jsonld, shacl-engine, leaflet |
| `@hydrofoil/shaperone-wc` | 0.8.1 | 2024-04-29 | MIT | stale since 2024 |
| `@rjsf/core` | 6.11.1 | 2026-11-05 | Apache-2.0 | JSON Schema forms |
| `react-hook-form` | 7.92.0 | 2026-11-11 | MIT | no dependency |
| `@tanstack/react-query` | 5.108.4 | 2026-11-23 | MIT | |
| `openapi-react-query` | 0.5.4 | 2026-02-11 | MIT | 0.x; over openapi-fetch |
| `n3` | 2.13.12 | 2026-10-10 | MIT | Turtle parser |
| `eventsource-parser` | 4.1.3 | 2026-10-25 | MIT | no dependency |
| `react` | 19.3.1 | 2026-10-14 | MIT | |
| `vite` / `@vitejs/plugin-react` | 8.4.1 / 6.3.1 | 2026-12-02 | MIT | |
| `vitest`, `@testing-library/react`, `jsdom` | 5.1.2, 16.3.3, 31.0.1 | 2026 | MIT | |
| `axe-core` | 4.14.1 | 2026-11-16 | MPL-2.0 | |
| `pytest-playwright` / `playwright` (PyPI) | 0.10.0 / 1.65.3 | 2026 | Apache-2.0 | |
