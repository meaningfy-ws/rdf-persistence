<!-- Parents: backlog EPIC B11 of openspec/changes/archive/2026-12-04-toolkit-critical-review/
     (analysis/p8-synthesis.md, Backlog row 8, approved by the owner 2026-12-04); the review's
     DEC-17 (stories S1 to S8, analysis/p5-target.md); the owner's option B
     (analysis/p6-generate-or-configure.md, § Owner's decision; AGENTS.md principle 2, "forms" are
     configured behaviour); typed-ts-client DEC-6 (hooks left to B11); generator-boundary DEC-9,
     DEC-10 (the form hints and the contract left to B11); capabilities rp-service-api ("The
     contract is published"), rp-generation. Seeds: inputs/seed.md, inputs/recheck.md,
     inputs/generic-share.md. Questions: Q-B11-1 to Q-B11-6, answered (a) by the developer
     2026-12-05 (inputs/qa.md). -->

# EPIC: A generic React layer, and a real React attempt

**Golden-thread parents:** backlog EPIC **B11** of the toolkit critical review
(`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog,
row 8), answering F-P5-004 (high), F-P6-002 (high) and F-P6-004 (info, measured in
[inputs/generic-share.md](inputs/generic-share.md)); the review's DEC-17 (the vibe-coding scenario,
stories S1 to S8 walked on paper in `analysis/p5-target.md`); the owner's option B, which makes
forms and views configured behaviour read from SHACL UI hints by "one generic React layer"
(AGENTS.md principle 2); `typed-ts-client` DEC-6 (React hooks are B11's) and `generator-boundary`
DEC-9 and DEC-10 (the form hints, and the contract B11 plans on).

**Need served (D-12):** a consumer's front end gets list, detail and form screens for any aggregate
class from what its service already holds (the shapes, the context, the workflows and the typed
client), and adopts them page by page. The first consumer hand-writes such screens: about 7,100 of
its 22,500 app lines are generic list, detail and form code, of which 4,300 to 5,300 a generic layer
could absorb ([inputs/generic-share.md](inputs/generic-share.md)). Its change names this change id
when it adopts a page.

**The answers:** the developer answered Q-B11-1 to Q-B11-6 on 2026-12-05, option (a) each
([inputs/qa.md](inputs/qa.md)); each decision below cites its question as `(Q-B11-n (a))`.

## Appetite

**LARGE.** Several related capabilities: two new public routes in the library, a new generator key
that ships the layer, the layer itself (a shape reader, data hooks, list, detail, form, delete and
three panels for the toolkit's own per-aggregate features), and a real app on the test toy with one
browser journey per story, a new test lane and its docs. Three stages, one PR each.

## Why

Option B moved forms and views to the configured side: the model's shapes and hints say what a
screen shows, and generic code renders them. Nothing renders them yet. The shapes are not even
served (the only public schema route is the context), so a front end that wants them must bundle a
build artefact. The result is the imbalance the review measured: the toolkit generates the back end
and only types for the front end, where its first consumer writes most of its code (F-P6-002), and
every list, detail and form page is hand-written (F-P5-004). The measurement this EPIC owed
(F-P6-004) bounds the prize: about a third of that consumer's app is generic screens, and the
rest is bespoke and stays so. With B7's typed client and B10's hints delivered, the layer is now a
thin piece of generic code; what P6 asks of it is to be good enough that a vibe-coder's agent
prefers it to writing pages, and only a real app shows that.

## Solution outline

1. **The service publishes its behaviour data** (DEC-5, DEC-6). `GET /shapes.ttl` serves the
   shapes the service validates with, and `GET /workflows.json` the workflows and which class
   follows each, beside `GET /context.jsonld`. The layer reads them at run time, so a model change
   reaches the screens by restarting the service, with no front-end rebuild.
2. **A headless layer with plain defaults** (DEC-1, DEC-3, DEC-4). A shape reader turns the shapes
   and the context into one field list per class (key, title, help, order, group, kind,
   constraints, hints). Hooks over TanStack Query and B7's client read, list, create, replace and
   delete; react-hook-form holds the form state and checks the shape's constraints. Plain default
   components render a server-paged list, a grouped detail, a form, a delete dialog that names the
   referrers, and three panels for features every model shares: workflow moves and history, the
   discussion thread, live refresh. Buttons follow the `Allowed-Actions` and `Held-Roles` headers.
   Any field can be rendered by the consumer's own component, by key or by editor name.
3. **Shipped like the client** (DEC-2, DEC-12). `react-layer = true` on the entry that writes
   `rp_client.ts` makes `rp-generate` write the folder `rp_react/`, versioned with the wheel and
   checked by `--check`. Without the key nothing changes.
4. **A real attempt on the toy** (DEC-8, DEC-9, DEC-10, DEC-11). A small React app over the test
   toy's served service, written page by page from the public docs only, proves each story in a
   browser journey with an accessibility check; a story ledger says, step by step, what is proved
   in the app, what is proved elsewhere, and what waits for which later EPIC, with the page code
   each story still needed.

The PLAN: [`design.md`](design.md) and [`tasks.md`](tasks.md).

## Key decisions

- **DEC-1 Our own thin layer over mature libraries** (Q-B11-1 (a); P-0008). The shapes are
  parsed by `n3`, the form state and checks are react-hook-form's, data and cache TanStack Query's
  over B7's client; the toolkit writes only the mapping from shape to field and the plain
  components. *Rejected:* `@ulb-darmstadt/shacl-form` (mature and active, but RDF in and RDF out:
  it would bypass B7's typed JSON client, its web component cannot take a consumer's own field
  component, and its look is its own); `@rjsf/core` over a JSON Schema and uiSchema translated from
  the shapes (a second schema language and a translator to keep, for forms only); generated
  components per class (option A, which the owner did not choose).
- **DEC-2 Shipped by `rp-generate`, versioned with the wheel** (Q-B11-2 (a)). A per-entry
  key `react-layer` makes the TypeScript step write `rp_react/` beside `rp_client.ts`; it needs
  `typescript-client` on the same entry. The files are the same for every model (generic code,
  shipped by the generator as B7 ships its runtime, `typed-ts-client` DEC-2), so they name no
  class. *Rejected:* a private npm folder in this repository that a consumer copies (no version, no
  check); the layer only inside the example app (every consumer copies it); an npm package (B7
  rejected a registry for the same reasons).
- **DEC-3 Scope from the measurement** (Q-B11-6 (a); F-P6-004). The layer covers what
  absorbs the most generic lines: a server-paged list with filters, a detail, a form in a page or a
  dialog, a delete that names its referrers, and actions shown by what the service allows; plus
  three panels for toolkit features that are the same for every model and that stories S3 to S5
  need (moves and history, the discussion thread, live refresh). *Rejected:* list, detail and
  form only (the stories' collaboration steps would be hand-written in the app, and every consumer
  would write them again); bulk actions, column sorting, nested sub-object editing, assignee
  editing and export (rare in the measurement or app-specific: page code, counted in the ledger).
- **DEC-4 Headless first, plain defaults, never in the way.** Every component is built on a
  public hook a consumer can use with its own component kit; the defaults are plain semantic HTML
  with labels, `data-testid`s and `rp-` class names; a field renderer can be replaced by JSON key or
  by editor name; the layer takes no router, no style system and no global state beyond the
  TanStack Query client the app provides. *Rejected:* components for one component kit (a consumer
  with another kit could not adopt a page).
- **DEC-5 The service publishes the shapes and the workflows, public like the context** (Q-B11-4
  (a)). `GET /shapes.ttl` (`text/turtle`) and `GET /workflows.json` (a generated
  `ServedWorkflows` body), each without a token, as `GET /context.jsonld` is. *Rejected:* behind a
  token (the screens need them before any tenant is chosen, and the OpenAPI document already
  publishes every class and route); not served (DEC-6). A deployment that wants them closed passes
  `install_service(publish_behaviour=False)` (default true) and does without the layer.
- **DEC-6 Read at run time, never bundled.** The layer fetches the shapes, context and workflows
  once per app load. Story S8 ("the app picks up the new field") then needs a service restart and
  no front-end build. *Rejected:* importing the generated files into the app's bundle (a model
  change would need a front-end rebuild and redeploy, and the bundle could disagree with the
  service).
- **DEC-7 A named editor wins over the read-only hint** (B10 RISK-10). A property with both is
  rendered by its editor and is editable; the consumer named it on purpose. *Rejected:* read-only
  wins (the consumer's explicit annotation would be silently ignored).
- **DEC-8 The real attempt runs on the test toy** (Q-B11-3 (a)). The app lives in
  `tests/fixtures/library/web/` beside the toy's generated TypeScript, and is served with
  `tests/toy_service.py` over the fakes, as B7's run tests serve it. *Rejected:* a `web/` part for
  `examples/toy-library/` (its model has two classes and no file, comment or assignee; enriching it
  rewrites the first-hour tutorial that `docs-first-hour` is editing; the brief's
  `examples/toy-library/web/` does not exist, inputs/recheck.md); a new example application (a
  second model to keep, for stories the toy already serves). B17's tutorial shows the layer on the
  tutorial example once this is merged.
- **DEC-9 What "proved" means.** A story step is **proved in the app** when a browser journey of
  the story's feature passes in the `ui` lane, on every page it visits the accessibility check finds
  no `critical` or `serious` issue, and the ledger counts the page code the step needed beyond the
  layer; **proved elsewhere** when a named test outside the `ui` lane proves it (this change's own
  component tests included, or another change's); **waits** when its capability belongs to a later EPIC, named. A story
  is proved when each step is one of the three and every step the toolkit serves on `develop` is
  proved somewhere. The ledger is `evidence/story-ledger.md` (design D-12).
- **DEC-10 Browser tests from pytest** (Q-B11-5 (a); ui-testing UI-1 to UI-9).
  Playwright through `pytest-playwright`, the journeys as pytest-bdd features (as the 52 features
  here run), Chromium at 1280 by 720, retries 0, `axe-core` injected on each page; component tests
  with Vitest, Testing Library and jsdom, run by one pytest test in B7's `client` lane.
  `AGENTS.md` gains the line `UI tests: Playwright (Python)`. *Rejected:* Playwright Test in
  TypeScript (a second runner outside the queue, the markers and the scenario map); Cypress (the
  first consumer's tool, but a second runner too, and slower to start).
- **DEC-11 The app is written as a vibe-coder would.** The builders of the app's pages get only the
  public docs, the generated files and the layer's reference page, never the toolkit's source; each
  records what it had to look up or work around in `evidence/friction.md`. *Rejected:* builders
  who read the source (the attempt would prove what the toolkit's authors can do).
- **DEC-12 Opt-in, never forced.** Without `react-layer` no generated file changes; a consumer may
  use one hook, one component or none, beside its own pages. This change edits no consumer.
- **DEC-13 The shapes gain one hint: a reference's target class.** The shapes say a reference is an
  IRI and nothing more (no `sh:class` in the toy's shapes), so a picker could not know what to list.
  The SHACL step writes a non-validating `rp:references <class>` on each reference property, a new
  row of B10's `FORM_TERMS` (design D-3). *Rejected:* `sh:class` (validating: it would refuse writes
  whose target lives in another graph); reading the OpenAPI document as well (a second source).
- **DEC-14 Every slot a client does not set is read-only in the shapes.** Beside B10's derived and
  `toolkit_filled` slots, the same step marks read-only the `internal` slots and, on a class under a
  workflow, its state and assignee slots, which a write may not change (design D-3). *Rejected:*
  annotating them `toolkit_filled` (false for the state and assignees); leaving each application to
  meet the 403.

## Rabbit-holes

- **A general SHACL UI renderer.** Only the hints B10 and this change write and the datatypes and
  `sh:in` the toy uses; nested node shapes (owned parts) are shown read-only and kept on a
  replace, not edited.
- **Structured per-field server errors.** A refusal carries one `detail` string today
  (`problems.py:282`); the form checks the shape's constraints itself and shows the server's detail
  above the form. A structured problem is a todo, not this change.
- **The event stream in a browser.** `EventSource` cannot send a bearer token; the panel reads the
  stream with `fetch` and `eventsource-parser`. Resume and reconnection beyond one retry are not
  built.
- **Cross-origin set-ups.** The app and the service share an origin in the tests; a consumer on two
  origins needs CORS and `Access-Control-Expose-Headers` for `ETag`, `Location`, `Allowed-Actions`
  and `Held-Roles`, which the reference page says and the layer does not do.
- **Build order.** After B7 and B10 (and B5, B6, B8 before them); see Dependencies.

## No-gos

- No generated component per class, and no class name in the shipped files (option B).
- No sign-in, token storage or refresh: the app gives the token, as B7's client takes it.
- No bulk actions, column sorting, nested sub-object editing, assignee editor or export component.
- No change to the routes, bodies or problems the service already serves, beyond the two new routes.
- No npm package, no published registry entry.
- No edit to the first consumer, and no consumer term in package code, tests or pages.
- No MCP, search, selector or provenance work: S7 is B8's, full-text search B13's, anchors and the
  general provenance read B12's, the cross-document audit B9's.
- No styling system or theme in the defaults beyond plain HTML.

## Dependencies and position

Eighth in the backlog's order, after B8 (MCP), before B9. Merged on `develop` before each stage:

- **Stage 1:** B10 stage 3 (`generator-boundary`: the hints and `FORM_TERMS` on the shapes) and
  B7 stage 1 (`typed-ts-client`: the key `typescript-client`, `rp_client.ts`, `tests/client/` and
  the `client` lane); B6 stage 3 (`route_assembly.py`, where `add_context_route` moves).
- **Stage 2:** B7 stage 2 (the loopback server fixture of `tests/integration/client/conftest.py`)
  and B6 stage 5 (comments, assignees, files); B5 delivered (the assignee condition, the delete
  events).
- **Stage 3:** B3 (`faster-tests-and-ci-lanes`, the lanes a new job joins); B8 delivered (S7's
  proof elsewhere).

B17 (docs, rolling) writes the first React tutorial on this layer; B12 and B13 add the steps the
ledger marks as waiting.

---

## What Changes

- New public routes `GET /shapes.ttl` and `GET /workflows.json` in
  `rdf_persistence/api/entrypoints/route_assembly.py` (after B6); new generated classes
  `ServedWorkflows` and `ServedWorkflowClass` in
  `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`.
- `rdf_persistence_generation/model/rp_generation.yaml`: the per-entry key `react-layer`;
  `config.py`: its refusals; `extensions/typescript.py`: `REACT_MODULE`, the pins; `steps.py`: the
  TypeScript step writes `rp_react/` for an entry with the key; `extensions/shacl.py`: the
  `rp:references` hint, a new `FORM_TERMS` row (DEC-13), so every consumer's shapes change once.
- New `rdf_persistence_generation/templates/typescript/rp_react/` (the layer's TypeScript sources:
  `shapes.ts`, `resources.ts`, `fields.tsx`, `list.tsx`, `detail.tsx`, `form.tsx`, `panels.tsx`,
  `live.ts`, `index.ts`).
- The test toy: its domain entry sets `react-layer = true`; `web/src/domain/generated/rp_react/`
  (generated); a new app in `tests/fixtures/library/web/` (`package.json`, `package-lock.json`,
  `vite.config.ts`, `tsconfig.json`, `index.html`, `src/app/`, `src/layer-tests/`).
- New `tests/integration/ui/` (the journeys, one feature per story), `tests/loopback.py` (the
  loopback server, moved from B7's client conftest), `tests/integration/client/test_react_layer.py`
  (runs the component tests); `pytest-playwright` in the development group.
- `Makefile`: `web-deps`, `typecheck-web` (in `check-types`), `build-web`, `test-ui` (in
  `check-all`); CI: a job `ui`. `AGENTS.md`: the `UI tests:` line.
- Docs: new `reference/react-layer.adoc` and `howto/react-layer.adoc`; `questions.adoc`;
  `architecture/api.adoc` (the two routes, the path table's UI row); `develop/testing.adoc` (the
  `ui` lane); `howto/generate.adoc` (the key); CHANGELOG.
- Evidence: `evidence/story-ledger.md`, `evidence/friction.md`, `evidence/app-share.md`.

## Capabilities

### New Capabilities

- `rp-react-layer`: the generic layer: what it reads, what it renders, how a consumer overrides it,
  the rules it keeps (versions, allowed actions, refusals), and the stories it is proved on.

### Modified Capabilities

- `rp-service-api`: ADDED "The behaviour data is published" (the shapes and the workflows).
- `rp-generation`: ADDED "A TypeScript target may hold the React layer" and "A reference names its
  target class in the shapes".

## Impact

`rdf_persistence/api/entrypoints/route_assembly.py`, `openapi.py`;
`rdf_persistence/model/technical/api/rp_api_entrypoints.yaml` and what `make generate` writes from
it; `rdf_persistence_generation/{model/rp_generation.yaml, config.py, steps.py,
extensions/typescript.py, templates/typescript/rp_react/}` and every `rp-manifest.json` (the
templates are inputs); `tests/fixtures/library/{pyproject.toml, web/}`; `tests/integration/ui/`,
`tests/integration/client/`, `tests/loopback.py`, `tests/conftest.py`, `tests/unit/api/`,
`tests/generator/unit/`, `tests/unit/tooling/`; `pyproject.toml`, `uv.lock` (pytest-playwright,
dev only); `Makefile`; `.github/workflows/ci.yaml`; `AGENTS.md`; `tests/audit/scenario-map.csv`;
the docs above. A consumer is unchanged unless it sets the key; the two routes are added to every
service and to its OpenAPI document (one regeneration of a consumer's committed `paths.ts`).
