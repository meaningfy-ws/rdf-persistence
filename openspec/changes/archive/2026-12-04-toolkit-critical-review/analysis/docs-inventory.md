# Docs inventory

Task 3.4, member M4. Pass question: what do the toolkit's docs hold today, page by page, so that
the docs-rewrite EPIC can restructure them to Diátaxis (DEC-15) against the P4 benchmark
([p4-landscape.md](p4-landscape.md#docs-benchmark-dec-15))?

Pin: `1431881bb` (DEC-8). The worktree's `HEAD` is `f944e3c24`. Between the two, only
`docs/rules/` and this change's files differ, so code and docs read at `HEAD` are the pin's.

## Summary

**Scope.** All 89 files under `docs/modules/ROOT/pages/` are listed, one row each. Three kinds of
file were excluded because they are not pages:

- `nav.adoc`: navigation. `make check-docs` already checks that every page is in it.
- the 12 partials under `partials/`: 9 Mermaid diagrams generated from the models, and 3
  generated reference tables. They are counted as the content of the pages that include them.
- the example under `examples/getting-started/`: code, included by the getting-started tutorial.

**Counts.** Of the 89 pages, 34 are the background study under `background/soa/`, moved in from
the old repository at `43dc152` and marked "Background, not a commitment". The other 55 are the
product docs.

| Quadrant | Product pages (55) | Background (34) | All |
|---|---|---|---|
| tutorial | 2 | 0 | 2 |
| how-to | 16 | 0 | 16 |
| reference | 6 | 2 | 8 |
| explanation | 10 | 32 | 42 |
| mixed | 17 | 0 | 17 |
| index (navigation only, no quadrant) | 4 | 0 | 4 |

| Audience | Pages |
|---|---|
| adopter | 42 |
| contributor | 43: 9 product pages (the 6 ADR pages, `architecture/open-decisions.adoc`, `develop/generator.adoc`, `develop/index.adoc`) and the 34 background pages |
| agent | 2 (`develop/agents.adoc`, `develop/testing.adoc`) |
| all | 2 (`index.adoc`, `questions.adoc`) |

**Stale pages.**

- I checked 1,911 backticked code names on the 55 product pages against the code, the Makefile
  and `pyproject.toml` (scratch script `temp/M4/codecheck.py`).
- Every name that belongs to the toolkit still exists at the pin. Of the 78 names that matched
  nothing, all are external names (OpenTelemetry, Serena tools, git and uv flags), code the reader
  writes, or the reader's own Make target. I confirmed each by its context. One external name
  could not be checked: `StreamClaimUnsupportedError` in `howto/event-driven.adoc` comes from the
  `events` extra, which is not installed here.
- The one stale page is `tutorials/getting-started.adoc`. It installs the release `v0.7.0`, while
  the current release is `0.27.0`, and its test never runs that pinned tag (F-DOC-003).
- The `:page-revised:` marker is on 14 pages, all dated 2026-11-10. Each of them has been edited
  2 to 61 times since that date, so the marker no longer says the page was reviewed as it stands
  (F-DOC-008).

**Missing quadrants and genres.**

- **Tutorials.** There are only two. Neither serves the API from a LinkML model in the first hour.
  The second one needs Enterprise Architect.
- **The client side.** No page, in any quadrant, shows a front end (React or plain TypeScript)
  using the generated TypeScript types or the HTTP API.
- **Reference.** No reference has signatures. The HTTP reference is written by hand, although the
  service generates an OpenAPI document. There is no settings reference and no reference for
  `rp-uml2linkml` (F-DOC-005 to F-DOC-007).
- **Docs for agents.** There is no adopter-facing docs for agents (`llms.txt`, a docs MCP server),
  which the P4 benchmark found on Directus, Supabase and TerminusDB (F-DOC-010).

**The first-hour gap.** What an adopter does today:

1. `index.adoc` ("see it work") sends them to `tutorials/getting-started.adoc`, about 10 minutes.
   They write a one-class LinkML model, run `rp-generate`, then store and read one book in memory
   from a Python script.
2. "Where to go next" sends them to the user manual, whose steps run 1 to 14 over 13 pages. The
   API is served only at step 12 (`serve.adoc`).
3. The one tutorial that serves HTTP (`toy-service.adoc`) needs Enterprise Architect to draw the
   model.

The benchmark ends its first hour with something running:

- Django: a polls app.
- FastAPI: an HTTP endpoint in "First Steps".
- Hasura: a local GraphQL API in a few CLI commands.

The toolkit's first hour ends with an object printed in a terminal. There is no API, no client and
no front end, and the version installed is 20 releases old (F-DOC-003, F-DOC-004).

**Broken cross-references.**

- **The known anchor resolves.** `#how-long-the-checks-take` is not missing. The section
  `== How long the checks take` is at `develop/index.adoc:106`. The site builds section ids with
  `idprefix: ''` and `idseparator: '-'` (`docs/antora-playbook.yml:29-30`), so the id is exactly
  `how-long-the-checks-take`. The heading has been there since `f0a219577` (2026-11-06) and is
  present at the pin. The finding is logged and marked `refuted` (F-DOC-001).
- **No other broken link inside the docs.** A scratch check of every `xref:` and `<<…>>` in the
  pages found none (`temp/M4/xrefs.py`). It expands partials and uses the site's id rules; its 31
  raw hits were all title-based in-page links that resolve, or `<<…>>` text inside listings.
- **Broken links outside the docs.** Archived OpenSpec changes link into the docs at four
  distinct targets, six occurrences in all, that do not exist (F-DOC-002).

## Inventory

How to read the columns:

- **Quadrant**: the Diátaxis genre the page mostly follows. `mixed` names the genres it combines.
- **Code described**: the package or symbol the page documents. I confirmed it exists at the pin
  by Grep on `rdf_persistence/`, `rdf_persistence_generation/` and the Makefile, plus the
  per-page name check above.
- **Stale**: whether the page names code, options or commands that no longer exist at the pin.
  Every row reads `no` unless it says otherwise.
- **Audience**: `adopter` (builds an application), `contributor` (changes the toolkit), `agent`
  (an agent working on the toolkit), or `all`.
- **In Q**: whether the page is linked from `questions.adoc`.
- **Background rows**: the code column reads `n/a`, because these pages describe external tools.
  They are historical by design, not checked against code.

| Path | Title | Quadrant | Revised | Code described | Stale | Audience | In Q |
|---|---|---|---|---|---|---|---|
| `adr/adr-001-sparql-client.adoc` | ADR-001: The toolkit's own async SPARQL client | explanation (decision record) | none | `persistence/adapters/fuseki.py` (`FusekiStore`, httpx client) | no | contributor | yes |
| `adr/adr-002-jwks-cache.adoc` | ADR-002: Our own JWKS cache over PyJWT | explanation (decision record) | none | `access` token verifier | no | contributor | yes |
| `adr/adr-003-fastapi-not-connexion.adoc` | ADR-003: FastAPI with a spec generated from LinkML, not connexion | explanation (decision record) | none | `api/entrypoints/openapi.py` | no | contributor | yes |
| `adr/adr-004-signing-algorithms.adoc` | ADR-004: Signing algorithms and clock leeway of the token verifier | explanation (decision record) | none | `access` token verifier settings | no | contributor | yes |
| `adr/adr-005-representations.adoc` | ADR-005: Seven representations for one aggregate | explanation (decision record) | none | `api/entrypoints/router.py` media types | no | contributor | yes |
| `adr/index.adoc` | Architecture decision records | index | none | none | no | contributor | yes |
| `architecture/access-control.adoc` | Access control and identity | explanation | none | `rdf_persistence.access` (ODRL subset, check, identity) | no | adopter | yes |
| `architecture/api.adoc` | A lightweight API over a triple store | explanation | none | `rdf_persistence.api` (generic router), `persistence` | no | adopter | yes |
| `architecture/commits.adoc` | How commits and conflicts work | explanation | none | `persistence/services/mapper.py` (`UnitOfWork`, version token, `Conflict`) | no | adopter | yes |
| `architecture/data-flows.adoc` | Where data lives and what each operation does | mixed (explanation, reference) | 2026-11-10 | `collaboration`, `api`, `tenancy`, `persistence` | no | adopter | yes |
| `architecture/generation.adoc` | Model to code: the generation workflow | mixed (explanation, decision log, how-to) | none | `rdf_persistence_generation` (`rp-generate`, extensions), `testkit` guards | no (`make generate-models` is the reader's own target) | adopter | yes |
| `architecture/index.adoc` | Architecture overview | mixed (explanation, reference: public API theme map) | none | all themes; `MessageBus`, `bootstrap` | no | adopter | yes |
| `architecture/models.adoc` | Models | reference (generated diagrams) | none | `rdf_persistence/model/`, `rdf_persistence_generation/model/` (partials `rp_*.mmd`) | no | adopter | yes |
| `architecture/open-decisions.adoc` | Decision log of 2026-11-05 | explanation (decision log) | none | API, access, metamodel, generators | historical | contributor | yes |
| `background/soa/angles/authz.adoc` | Identity and authorization (L3) | explanation | none | n/a | n/a | contributor | no |
| `background/soa/angles/codegen.adoc` | Modelling and code generation (L0) | explanation | none | n/a | n/a | contributor | no |
| `background/soa/angles/ddd.adoc` | DDD boundaries and transactions | explanation | none | n/a | n/a | contributor | no |
| `background/soa/angles/dx.adoc` | Developer experience benchmarks | explanation | none | n/a | n/a | contributor | no |
| `background/soa/angles/evolution.adoc` | Evolution, testing and operations | explanation | none | n/a | n/a | contributor | no |
| `background/soa/angles/jsclient.adoc` | JavaScript client and UI | explanation | none | n/a | n/a | contributor | no |
| `background/soa/angles/lpg.adoc` | Labelled property graphs | explanation | none | n/a | n/a | contributor | no |
| `background/soa/angles/service.adoc` | Data-management service and API (L4) | explanation | none | n/a | n/a | contributor | no |
| `background/soa/angles/stores.adoc` | Stores and change events | explanation | none | n/a | n/a | contributor | no |
| `background/soa/architecture-analysis.adoc` | Architecture analysis | explanation | none | n/a | n/a | contributor | no |
| `background/soa/building-blocks.adoc` | Building-block map | explanation | none | n/a | n/a | contributor | no |
| `background/soa/build-vs-reuse.adoc` | Build versus reuse | explanation | none | n/a | n/a | contributor | no |
| `background/soa/catalogue.adoc` | Tool catalogue: purpose, origin and fit | reference | none | n/a | n/a | contributor | no |
| `background/soa/decisions.adoc` | Developer decisions and their consequences | explanation | none | n/a | n/a | contributor | no |
| `background/soa/design-implications.adoc` | Design implications for rdf-persistence | explanation | none | n/a | n/a | contributor | no |
| `background/soa/feature-taxonomy.adoc` | Feature taxonomy | reference | none | n/a | n/a | contributor | no |
| `background/soa/index.adoc` | State of the art: integrated findings | explanation | none | n/a | n/a | contributor | no |
| `background/soa/integration.adoc` | Integration paths | explanation | none | n/a | n/a | contributor | no |
| `background/soa/libraries/ldkit.adoc` | LDkit | explanation | none | n/a | n/a | contributor | no |
| `background/soa/libraries/neomodel.adoc` | neomodel | explanation | none | n/a | n/a | contributor | no |
| `background/soa/libraries/oldman.adoc` | OldMan | explanation | none | n/a | n/a | contributor | no |
| `background/soa/libraries/owlready2.adoc` | Owlready2 | explanation | none | n/a | n/a | contributor | no |
| `background/soa/libraries/prez.adoc` | Prez | explanation | none | n/a | n/a | contributor | no |
| `background/soa/libraries/pydantic-rdf.adoc` | pydantic-rdf | explanation | none | n/a | n/a | contributor | no |
| `background/soa/libraries/rdfmapper.adoc` | rdfmapper | explanation | none | n/a | n/a | contributor | no |
| `background/soa/libraries/rdfproxy.adoc` | rdfproxy | explanation | none | n/a | n/a | contributor | no |
| `background/soa/libraries/semantic-works.adoc` | semantic.works | explanation | none | n/a | n/a | contributor | no |
| `background/soa/libraries/sparqlmodel.adoc` | sparqlmodel | explanation | none | n/a | n/a | contributor | no |
| `background/soa/libraries/surf.adoc` | SuRF | explanation | none | n/a | n/a | contributor | no |
| `background/soa/libraries/triplemodel.adoc` | triplemodel | explanation | none | n/a | n/a | contributor | no |
| `background/soa/method.adoc` | Method | explanation | none | n/a | n/a | contributor | no |
| `background/soa/risks.adoc` | Risks and licences | explanation | none | n/a | n/a | contributor | no |
| `background/soa/variants.adoc` | Architecture variants | explanation | none | n/a | n/a | contributor | no |
| `background/soa/walkthrough.adoc` | A walk through the state of the art | explanation | none | n/a | n/a | contributor | no |
| `develop/agents.adoc` | Working with agents | mixed (how-to, reference: gates, tools) | none | Make targets, `testkit` test control | no | agent | yes |
| `develop/generator.adoc` | Working on the generator | how-to | none | `rdf_persistence_generation/checks`, `extensions`, toolkit schemas | no | contributor | yes |
| `develop/index.adoc` | Working on the library | mixed (reference: layout, Make targets; how-to: release; a measurement log) | none | package layout, Makefile, `core/domain/base.py` (`RpModel`) | no | contributor | yes |
| `develop/testing.adoc` | Testing checklist | reference (rules) | none | `testkit` (`run_queue`, `selection_data`, `memory`), test lanes | no | agent | yes |
| `howto/application-data.adoc` | Keep data that belongs to no tenant | how-to | none | application database (`iris/domain/layout.py`, `schema_structure.py`), kit calls | no | adopter | yes |
| `howto/discussion.adoc` | Comment on a resource without editing it | how-to | none | `collaboration` comments, `annotate` action (`rp_access`) | no | adopter | yes |
| `howto/dump-restore.adoc` | Back up or copy a tenant | mixed (how-to, reference: archive format) | none | `tenancy/services/tenancy.py` (dump, restore), `api/entrypoints/kit.py` | no | adopter | yes |
| `howto/event-driven.adoc` | React to changes with commands and observers | how-to | none | `messaging/services/messagebus.py` (`bootstrap`), `events/adapters/redis_events.py`, `testkit` `RecordingObserver` | no (`StreamClaimUnsupportedError` external, unverified) | adopter | yes |
| `howto/index.adoc` | How-to guides | index | none | none | no | adopter | yes |
| `howto/migrate.adoc` | Change a schema that has stored data | mixed (how-to, reference: rules, file format; explanation) | none | `rp-generate` migrations, `tenancy/services/migration_runner.py` | no | adopter | yes |
| `howto/observability.adoc` | See what the toolkit is doing | mixed (how-to, reference: spans, attributes) | none | `core/services/telemetry.py` (`traced`, `log_extra`); FastAPI 0.162 `telemetry` | no | adopter | yes |
| `howto/prefix-registry.adoc` | Keep a tenant's prefixes | how-to | none | prefix registry module (`rdf_persistence/model`), its routes | no | adopter | yes |
| `howto/reference-collections.adoc` | Group resources you do not own | how-to | none | `collaboration/services/reference_collections.py` (`collections_of`) | no | adopter | yes |
| `howto/reverse-references.adoc` | Find who points at a resource | how-to | none | `Collaboration.referrers`, referrers route | no | adopter | yes |
| `howto/settings.adoc` | Configure the toolkit's deployment values | mixed (how-to, reference: groups and defaults, upgrade map) | none | generated settings groups (`LimitSettings`, `ServiceSettings`, …), `api/entrypoints/environment.py` (`settings_from_env`) | no | adopter | yes |
| `howto/summaries-lookup-and-streams.adoc` | List summaries, look up by text and stream a listing | how-to | none | `api/entrypoints/catalogue_routes.py`, `persistence/services/catalogue.py`, `kit.aggregates` | no | adopter | yes |
| `howto/tenant-stores.adoc` | Put tenants on several stores | how-to | none | store wiring in `api/entrypoints/service.py`, `tenancy` | no | adopter | yes |
| `howto/uml-to-linkml.adoc` | Generate the model from UML | how-to | none | `rdf_persistence_generation/uml` (`rp-uml2linkml`) | no | adopter | yes |
| `howto/workflow.adoc` | Give a resource a workflow | how-to | none | `collaboration/services/workflows.py`, `transitions.py`, `Collaboration.transition` | no | adopter | yes |
| `index.adoc` | RDF Persistence | index | none | none | no | all | no (it is the start page) |
| `questions.adoc` | Common questions | mixed (FAQ over all quadrants) | none | all | no | all | n/a (it is the list) |
| `reference/http-api.adoc` | The HTTP API | reference (hand-written; problem table generated) | none | `api/entrypoints/router.py`, `problems.py`, SSE | no | adopter | yes |
| `reference/index.adoc` | Reference | reference (generated partials) | none | `rdf_persistence.__all__`, `testkit.__all__`, `rp-generate` parser | no | adopter | yes |
| `reference/uml-conventions.adoc` | UML conventions | reference | none | `rdf_persistence_generation/uml` conventions | no | adopter | yes |
| `requirements/capabilities.adoc` | Capabilities | reference | none | `openspec/specs` capabilities | no | adopter | yes |
| `requirements/use-cases.adoc` | Use cases | explanation | none | none (actors, goals) | no | adopter | yes |
| `tutorials/getting-started.adoc` | Getting started | tutorial | none | `examples/getting-started/` (`Mapper`, `UnitOfWork`, `kit.tenancy`, `rp-generate`) | **yes**: installs `v0.7.0`, current `0.27.0` (F-DOC-003) | adopter | yes |
| `tutorials/toy-service.adoc` | From a UML model to a running service | tutorial | none | `rp-uml2linkml`, `rp-generate`, `install_service`, testkit fakes | no | adopter | yes |
| `user-manual/access.adoc` | Control access | mixed (how-to, reference: what the check answers) | 2026-11-10 | `rdf_persistence.access`, write rules, `testkit` | no | adopter | yes |
| `user-manual/change-model.adoc` | Change the model | mixed (how-to, release notes) | 2026-11-10 | `rp-generate`, generator testkit | no | adopter | yes |
| `user-manual/files.adoc` | Keep files | how-to | 2026-11-10 | `files/services/files.py`, `files/adapters/s3.py`, loaded graphs | no | adopter | yes |
| `user-manual/generate.adoc` | Generate the code | mixed (how-to, reference: options, exit codes, fragment format) | 2026-11-10 | `rp-generate` (`rdf_persistence_generation/cli.py`) | no | adopter | yes |
| `user-manual/generated-classes.adoc` | Use the generated classes and guard them | how-to | 2026-11-10 | generated classes, `testkit` guards | no | adopter | yes |
| `user-manual/index.adoc` | User manual: build an application | index | 2026-11-10 | none | no | adopter | yes |
| `user-manual/install.adoc` | Install and lay out the application | how-to | 2026-11-10 | `pyproject.toml` extras (`generate`) | no | adopter | yes |
| `user-manual/iri-policy.adoc` | Configure the IRI policy | mixed (how-to, reference: fields) | 2026-11-10 | `IriPolicy` (`iris/services/generated`) | no | adopter | yes |
| `user-manual/model.adoc` | Write the model | mixed (how-to, reference: schema rules) | 2026-11-10 | metamodel `rdf_persistence/model`, generator checks | no | adopter | yes |
| `user-manual/serve.adoc` | Serve the application | mixed (how-to, reference: routes, what `install_service` does) | 2026-11-10 | `api/entrypoints/service.py` (`install_service`), `ServiceSettings` | no | adopter | yes |
| `user-manual/store-and-read.adoc` | Store and read aggregates | mixed (how-to, release note "Changed in 0.3.0") | 2026-11-10 | `Mapper`, `UnitOfWork`, `Session`, `kit` | no | adopter | yes |
| `user-manual/tenants.adoc` | Create tenants | how-to | 2026-11-10 | `rdf_persistence.tenancy`, `kit.tenancy` | no | adopter | yes |
| `user-manual/test.adoc` | Test the service | how-to | 2026-11-10 | `rdf_persistence.testkit` (fakes, faults, containers) | no | adopter | yes |

Row check: 89 rows, one per file found by `find docs/modules/ROOT/pages -type f` (89).

## Generated reference pages

| Content | Status | Evidence |
|---|---|---|
| Public Python API: names in `rdf_persistence.__all__` and `testkit.__all__`, kind and first docstring sentence | generated (`make docs-reference`, checked by `make check-docs`) | `docs/tools/reference.py:1-6`; `partials/reference/public-api.adoc`, included at `reference/index.adoc:35` |
| `rp-generate` command-line options | generated from the argparse parser | `docs/tools/reference.py:59-64`; included at `reference/index.adoc:28` and `user-manual/generate.adoc:422` |
| HTTP problem types | generated | `docs/tools/reference.py:80`; included at `reference/http-api.adoc:331` |
| Class diagrams of the toolkit's models (9 generated, 8 shown) | generated (Mermaid) | `partials/model/rp_*.mmd`, included at `architecture/models.adoc:46-95`; `rp_prefixes.mmd` not included (F-DOC-016) |
| HTTP routes, headers, bodies, event stream | hand-written, although the service generates an OpenAPI document (`tests/dump_openapi.py`) | `reference/http-api.adoc` |
| Settings groups and their defaults | hand-written table, although the settings are generated LinkML groups | `howto/settings.adoc` (62 table lines) |
| `rp-uml2linkml` options and exit codes | hand-written | `howto/uml-to-linkml.adoc`; `pyproject.toml:53` |
| Make targets | hand-written table | `develop/index.adoc` "Make targets" |
| Spans and attributes the toolkit writes | hand-written | `howto/observability.adoc` sections 6 and 7 |
| Per-symbol API reference with signatures and parameters | missing | only the first sentence per name (`reference.py:38`) |
| Rendered OpenAPI document of the generated service | missing | no page includes it |
| Class and slot tables of the toolkit's own metamodel | missing; `rp-generate` writes such fragments for applications (`user-manual/generate.adoc:208-247`) but the toolkit does not use them for itself | `architecture/models.adoc` has diagrams only |
| TypeScript types and client reference | missing | no page |

## Findings

| Id | Claim | Evidence | Severity | Recommendation | MWBv2 cost | Status |
|---|---|---|---|---|---|---|
| F-DOC-001 | The anchor `#how-long-the-checks-take`, linked six times, is defined nowhere | Linked from `docs/modules/ROOT/pages/questions.adoc:530`, `develop/agents.adoc:41,166,229`, `develop/testing.adoc:181,314`. Refuted: the section `== How long the checks take` is at `develop/index.adoc:106` at `1431881bb`, and `docs/antora-playbook.yml:29-30` sets `idprefix: ''` and `idseparator: '-'`, so its id is `how-long-the-checks-take`; added in `f0a219577` (2026-11-06) | info | none | none | refuted: the anchor resolves |
| F-DOC-002 | Links into the docs from archived OpenSpec changes point at four distinct targets, across six occurrences, that are anchors or pages that do not exist | `openspec/changes/archive/2026-11-28-workflow-assignees/tasks.md:27,40,45` (`agents.adoc#_the_gates`, `access.adoc#_grant_and_prohibit`: default `_` ids, not the site's); `…/2026-11-28-model-reference-docs/tasks.md:59`; `…/2026-11-10-tenant-root-loads/tasks.md:64` (`howto/adopt.adoc`, page gone; the content is now `user-manual/files.adoc` "Sweep a live tenant"); `…/2026-11-28-aggregate-composition/inputs/consumer-model-rules.md:30` (`develop/rdf-persistence.adoc`, a consumer page); scratch link check `temp/M4/xrefs.py` | low | none: archives are records; the docs pages themselves have no broken link | none | open |
| F-DOC-003 | The getting-started tutorial installs release `v0.7.0` (2026-11-19) while the current release is `0.27.0`, and its test runs the example against the current code, never against the pinned tag | `docs/modules/ROOT/examples/getting-started/pyproject.toml:12`; `VERSION`; `tests/generator/integration/test_getting_started_example.py:24-45`; `git tag` | high | Move the pin to the current release in the release steps, or test the example against the tag it names | none | open |
| F-DOC-004 | The adopter's first hour ends with one object printed from an in-memory Python script; serving the API comes at user-manual step 12 or in a tutorial that needs Enterprise Architect, whereas Django, FastAPI and Hasura end their first hour with something running over HTTP | `index.adoc:16`; `tutorials/getting-started.adoc:150-187`; `user-manual/index.adoc`; `tutorials/toy-service.adoc:17`; P4 docs benchmark ([p4-landscape.md](p4-landscape.md), B1, B3, B7) | high | Write a LinkML-first tutorial that ends, within an hour, with the generated service running and called over HTTP, and a second step to a front end | none | open |
| F-DOC-005 | No page shows a client application: no React or TypeScript example uses the generated TypeScript types or the HTTP API, although the index promises TypeScript types | `index.adoc:6`; Grep for `React` (only the verb) and `TypeScript` across `pages/` | high | Add a tutorial and a how-to for a TypeScript/React client on the generated types and the HTTP API | none | open |
| F-DOC-006 | 17 of the 55 product pages mix genres, 7 of the 13 user-manual pages among them, and release notes sit inside how-to pages | inventory table; `user-manual/store-and-read.adoc:788` ("Changed in 0.3.0"); `user-manual/change-model.adoc:47-53` (upgrade notes); `howto/settings.adoc` §4 (old keywords) | medium | Split the reference parts (options, fields, rules, routes, formats) out of the manual and how-tos, and move upgrade notes to a changelog or upgrade page | none | open |
| F-DOC-007 | Four reference contents are generated (public API names, `rp-generate` options, problem types, model diagrams); routes, settings, `rp-uml2linkml` options, Make targets and spans are hand-written from sources that are machine-readable; per-symbol signatures, the OpenAPI document, the metamodel's slot tables and a TypeScript reference are missing | "Generated reference pages" table above; `docs/tools/reference.py`; `tests/dump_openapi.py`; `user-manual/generate.adoc:208-247` | medium | Generate the routes (from OpenAPI), the settings table, the `rp-uml2linkml` usage and the metamodel tables, as FastAPI generates its reference | none | open |
| F-DOC-008 | `:page-revised:` is on 14 pages, all dated 2026-11-10, and each has been edited 2 to 61 times since, so it no longer marks a page reviewed as it stands | `grep -rl ':page-revised:' docs/`; `git log --since=2026-11-11 -- <page>`: `data-flows.adoc` 61, `user-manual/test.adoc` 28, `access.adoc` 27, `generate.adoc` 20, `store-and-read.adoc` 20; rule at `develop/agents.adoc:232-236` | medium | Show "edited since the developer's review" next to the marker, or re-review those pages in the docs EPIC | none | open |
| F-DOC-009 | 34 of the 89 pages (38 %) are the moved background study; none is linked from `questions.adoc`, yet they sit in the navigation beside the product docs | `background/soa/` (34 files); `nav.adoc:61-63`; banner "Background, not a commitment" on each | low | Move the study to an archive section, or out of the product site, in the docs restructure | none | open |
| F-DOC-010 | The docs address agents only as contributors (`develop/agents.adoc`, `develop/testing.adoc`); there is no adopter-facing material for agents, such as `llms.txt` or a docs MCP server, which P4 found on Directus, Supabase and TerminusDB | Grep for `llms.txt` and `MCP` in `pages/` (none outside `background/`); [p4-landscape.md](p4-landscape.md) F-P4-020 | medium | Publish `llms.txt` and agent-readable pages for adopters | none | open |
| F-DOC-011 | A running measurement log (dated rows per EPIC, about 75 lines) sits inside the contributor reference page `develop/index.adoc` | `develop/index.adoc:106-181` | low | Keep the current numbers in the page and move the history to the archived changes | none | open |
| F-DOC-012 | The decision history sits inside explanation pages: a dated revision section in `generation.adoc` and a whole "Decision log of 2026-11-05" page, beside the ADRs | `architecture/generation.adoc:120`; `architecture/open-decisions.adoc` | low | Turn the still-valid decisions into ADRs and keep the explanation pages on the current design | none | open |
| F-DOC-013 | The toolkit names that the product pages cite all exist at the pin: of 1,911 backticked code names, the 78 not found are external, written by the reader, or the reader's own Make target | `temp/M4/codecheck.py` over `pages/` excluding `background/`, against `rdf_persistence/`, `rdf_persistence_generation/`, `tests/`, `examples/`, `Makefile`, `pyproject.toml`; contexts read for each miss | info | none | none | open |
| F-DOC-014 | Every product page except the start page is linked from `questions.adoc`, so the FAQ is a complete index of the product docs | `questions.adoc` xref targets against the page list | info | none | none | open |
| F-DOC-015 | Both tutorials need a model path that a semi-skilled adopter may lack: the first stops before serving, and the second needs Enterprise Architect, a commercial Windows tool; no tutorial serves a LinkML-first model (DEC-18 names both paths) | `tutorials/toy-service.adoc:4,17`; `tutorials/getting-started.adoc:4-7` | medium | merged into F-DOC-004 | none | merged into F-DOC-004 |
| F-DOC-016 | `architecture/models.adoc` includes 8 of the 9 generated class-diagram partials; `rp_prefixes.mmd` is generated but never shown | `docs/modules/ROOT/partials/model/rp_prefixes.mmd`; `architecture/models.adoc:46-95` includes `rp_core`, `rp_provenance`, `rp_access`, `rp_tenancy`, `rp_files`, `rp_collections`, `rp_discussion`, `rp_workflow` only; Grep for `rp_prefixes.mmd` finds no include | low | Include `rp_prefixes.mmd` in `models.adoc`, and have `check-docs` flag a partial that no page includes | none | open |
