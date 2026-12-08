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
  `rdf_persistence/api/entrypoints/route_assembly.py`, mounted by `build_router` and
  `install_service(publish_behaviour=True)` (`service.py`) and described by `openapi.py` and
  `openapi_components.py`; new generated classes `ServedWorkflows` and `ServedWorkflowClass` in
  `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`; `Workflows.definitions` and
  `Workflows.followed` in `rdf_persistence/collaboration/services/workflows.py`.
- `rdf_persistence_generation/model/rp_generation.yaml`: the per-entry key `react-layer`;
  `config.py`: its refusals; `extensions/typescript.py`: `REACT_MODULE`, the pins; `steps.py`: the
  TypeScript step writes `rp_react/` for an entry with the key; `form_terms.py` (`REFERENCES`) and
  `extensions/form_hints.py`: the `rp:references` hint and the wider read-only hint (DEC-13,
  DEC-14, DD-2), so every consumer's shapes change once; `components.py`: a toolkit-written
  class's component lists its optional bookkeeping slots, read-only (DD-13).
- New `rdf_persistence_generation/templates/typescript/rp_react/` (the layer's TypeScript sources:
  `shapes.ts`, `provider.tsx`, `hooks.ts`, `routes.ts`, `behaviour.ts`, `layer.ts`, `common.ts`,
  `fields.tsx`, `list.tsx`, `detail.tsx`, `form.tsx`, `panels.tsx`, `live.ts`, `index.ts`).
- Access, found by the attempt (DD-12 B): the route gate (`api/entrypoints/auth.py`), the comment
  (`collaboration/services/discussion.py`) and the transaction routes (`kit_access.py`,
  `transaction_routes.py`) decide with the caller's relations to the aggregate, through
  `CallerGuard.decide` (`access/services/guard.py`); `ServiceKit.authorise_related` (`kit.py`), an
  async variant of `authorise`.
- The test toy: its domain entry sets `react-layer = true` (`tests/fixtures/library/pyproject.toml`);
  `library.yaml` gains the `reviewer` relation role and an assignable review workflow (DD-9);
  `web/src/domain/generated/rp_react/` (generated); a new app in `tests/fixtures/library/web/`
  (`package.json`, `package-lock.json`, `vite.config.ts`, `tsconfig.json`, `index.html`,
  `src/app/`, `src/layer-tests/`, `src/types/misuse.ts`).
- New `tests/integration/ui/` (the journeys, one feature per story S1 to S6, the axe check),
  `tests/loopback.py` (the loopback server, which B7's client conftest now wraps),
  `tests/integration/client/test_react_layer.py` (runs the component tests),
  `tests/feature/test_replace_keeps_read_only.py` (DD-8), `tests/unit/api/test_behaviour_routes.py`,
  `tests/unit/api/test_assignee_comments.py`, `tests/unit/tooling/test_story_ledger.py`;
  `pytest-playwright` in the development group, the `ui` marker in `pytest.ini`.
- `Makefile`: `web-deps`, `typecheck-web` (in `check-types`), `react-copy`, `build-web`,
  `ui-browsers`, `test-ui` (in `check-all`); CI: a job `ui`. `AGENTS.md`: the `UI tests:` line.
- Docs: new `reference/react-layer.adoc` and `howto/react-layer.adoc` (code by tag from the app,
  through `examples/react-app`); `questions.adoc`; `nav.adoc`; `architecture/api.adoc` (the two
  routes); `architecture/generation.adoc`; `develop/testing.adoc` (the `ui` lane);
  `howto/generate.adoc` (the key); `reference/form-hints.adoc` (the two hint rows, the contract
  row); `reference/http-api.adoc` (the public routes); `reference/typescript.adoc` (`rp_react/`);
  CHANGELOG.
- Evidence: `evidence/story-ledger.md`, `evidence/friction.md`, `evidence/app-share.md`.


## Capabilities

### New Capabilities

- `rp-react-layer`: the generic layer: what it reads, what it renders, how a consumer overrides it,
  the rules it keeps (versions, allowed actions, refusals), and the stories it is proved on.

### Modified Capabilities

- `rp-service-api`: ADDED "The behaviour data is published" (the shapes and the workflows);
  MODIFIED "A write body is a bounded JSON object that sets no internal slot" (a replace that
  leaves out the slots a client does not write keeps their stored values, DD-8; owner, at the
  archive).
- `rp-generation`: ADDED "A TypeScript target may hold the React layer" and "A reference names its
  target class in the shapes"; MODIFIED "The components follow the LinkML types" (a
  toolkit-written class's bookkeeping slots are shown read-only and not required, DD-13).


## Impact

`rdf_persistence/api/entrypoints/{route_assembly.py, service.py, openapi.py,
openapi_components.py, auth.py, kit.py, kit_access.py, transaction_routes.py}`;
`rdf_persistence/access/services/guard.py`; `rdf_persistence/collaboration/services/{workflows.py,
discussion.py}`; `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml` and what
`make generate` writes from it; `rdf_persistence_generation/{model/rp_generation.yaml, config.py,
steps.py, form_terms.py, components.py, extensions/typescript.py, extensions/form_hints.py,
templates/typescript/rp_react/}` and every `rp-manifest.json` (the templates are inputs);
`tests/fixtures/library/{pyproject.toml, library.yaml, web/}` and the toy's generated roles and
workflow; `tests/integration/ui/`, `tests/integration/client/`, `tests/loopback.py`,
`tests/conftest.py`, `tests/feature/`, `tests/unit/api/`, `tests/unit/access/`,
`tests/unit/collaboration/`, `tests/generator/unit/`, `tests/unit/tooling/`, `tests/client/tsconfig.json`;
`pyproject.toml`, `pytest.ini`, `uv.lock` (pytest-playwright, dev only); `Makefile`;
`.github/workflows/ci.yaml`; `AGENTS.md`; `tests/audit/scenario-map.csv`; the docs above;
CHANGELOG. A consumer is unchanged unless it sets the key, with three exceptions every consumer
sees: the two routes are added to every service and to its OpenAPI document (one regeneration of a
consumer's committed `paths.ts`); its shapes gain the `rp:references` and read-only hints (no
change to validation); and a toolkit-written class's component, such as `Comment`, lists its
bookkeeping slots read-only (DD-13). A role that carries a relation now holds at the route gate,
the comment and the transaction routes for the aggregate's assignees, as `rp-access` "A role may
hold only for the aggregate's assignees" already said (DD-12 B): access widens only that far.

## Reconciliation (final)

| Shaped | Delivered | PR |
|---|---|---|
| Two public routes `shapes.ttl` and `workflows.json`, the generated `ServedWorkflows`, `publish_behaviour` (DEC-5, D-1) | as shaped; with `publish_behaviour=False` the OpenAPI document describes neither (DD-4 F1) | #959 |
| Read at run time, never bundled (DEC-6) | as shaped | #959, #974 |
| The key `react-layer`, refused without `typescript-client`, `rp_react` reserved, opt-in (DEC-2, DEC-12, D-2) | as shaped, with an adversarial tester on the TOML entries (DD-3) | #959 |
| Two shape hints as `FORM_TERMS` rows in the SHACL step: `rp:references` and the wider read-only hint (DEC-13, DEC-14, D-3) | as shaped in behaviour; written in `form_terms.py` (`REFERENCES`) and `extensions/form_hints.py`, since B10 delivered no `FORM_TERMS` table (DD-2); B10's contract row corrected on `reference/form-hints.adoc` (RISK-13) | #959 |
| The shape reader `shapes.ts` over `n3` (DEC-1, D-3) | as shaped; `readField` split and the parse error wrapped in `ShapeError` in stage 2 (DD-4) | #959, #974 |
| Data hooks and the provider over TanStack Query and B7's client (DEC-1, DEC-4, D-4) | as shaped in behaviour; built as `resources.tsx`, then split into `provider.tsx`, `hooks.ts`, `routes.ts`, `behaviour.ts`, `layer.ts` and `common.ts` (DD-7 L3 W4, DD-11); `index.ts` names the public API only (DD-7 L3 W1); 401 handling (DD-6); query keys carry the path parameters, and the behaviour files sit outside the live refresh's invalidation (DD-14 C1, C2) | #974, #1003 |
| Fields, overridable by key or editor; a named editor beats read-only (DEC-4, DEC-7, D-5) | as shaped; the editor and viewer tables of DD-6 | #974 |
| The form: the whole body read sent back, with the version read (D-6) | changed: the edit body leaves out the read-only keys (DD-8), proved by `test_replace_keeps_read_only.py` and, at the archive, a MODIFIED `rp-service-api` requirement; an open form keeps the body and version it read through a refetch (DD-12 C) | #974, #1003 |
| The server-paged, filtered list, its state where the app puts it (DEC-3, D-7) | as shaped; one value per filter, no sort control (DD-5); URL helpers per DD-6 | #974 |
| The detail and the delete that names the referrers (DEC-3, D-8) | as shaped but for labels: a reference and a referrer show their id, since the service serves no label (DD-5, DD-10); a referrer the service cannot locate shows its IRI, with no button (DD-5); a file's content is not offered (DD-12, page code in the app) | #974 |
| Three panels: moves and history, the discussion, live refresh (DEC-3, D-9) | as shaped but for the discussion: a comment shows its text only, since the service serves no author or time (DD-5); fixed in stage 3 from the attempt: a state served as a CURIE (DD-12 A), a move's comment read from the thread (DD-12 D), an optional comment box on every move (DD-12 E) | #974, #1003 |
| Browser tests from pytest, component tests in the `client` lane (DEC-10, D-10) | as shaped: Vitest from stage 1, the `ui` lane (pytest-playwright, pytest-bdd, Chromium 1280 by 720, axe, retries 0) in stage 3; `test-ui` is a parallel lane with two workers (DD-10) | #959, #974, #1003 |
| The real attempt on the test toy (DEC-8, D-11) | as shaped; the toy itself gains a `reviewer` relation role and an assignable review workflow (owner, DD-9), and 34 tests were updated to it (DD-13) | #1003, #1005 |
| Builders who read only the public docs, the generated files and the layer's reference page (DEC-11) | changed: the reference page came after the app, so the builders read the generated `rp_react/` through `index.ts`'s exports, and logged their friction (DD-11) | #1003 |
| The story ledger: each step proved in the app, elsewhere, or waiting (DEC-9, D-12) | as shaped for S1 to S6 and S8; S7 moved to "waits" for B8 (DD-1), then to "proved elsewhere" by B8's `mcp_surface.feature` at the archive | #1003, the archive |
| Docs: reference and how-to, the routes, the key, the lane, the hint rows (D-13) | as shaped; `reference/http-api.adoc` names the public routes (DD-4 F3); `publish_behaviour` corrected in the reference (DD-14 C4) | #959, #1003 |
| Not shaped: an assignee's comment and write refused at the route gate (DD-12 B) | the gate, the comment and the transaction routes decide with the caller's relations through `CallerGuard.decide`; an async `authorise_related` beside the synchronous `ServiceKit.authorise` | #1003 |
| Not shaped: the 201 of a comment carries `created` and `creator`, which the `Comment` schema closed out (DD-13) | a toolkit-written class's component lists its optional bookkeeping slots, read-only and not required: a MODIFIED `rp-generation` requirement, with a CHANGELOG entry (DD-14 C5) | #1003 |
| Not shaped: the toy's Assignees page lost its version (DD-14 C3) | the page sends the version read with the assignees (#1003); Save no longer stays disabled when the user types before the reads land (#1005, recorded in no DD) | #1003, #1005 |

Shaped and not delivered: a comment's author and time in the discussion panel (D-9; the service
serves neither, DD-5; #978 for the service, #1008 for the panel); a reference's and a referrer's
label (D-8; DD-5, DD-10; #1009); a journey over a second model version for S8 (D-12's todo;
dropped by the owner, 2026-12-08: S8 is proved elsewhere and DEC-8 rejected a second toy model);
the layer's reference page as the app builders' source (DEC-11; written after the app, DD-11).
Left as follow-ups, outside B11, in [`tasks.md`](tasks.md) § Open issues: #1006 to #1023 and #978
(structured problems, the stray-file check, comment audience and references, labels, the
synchronous `authorise`, a file's content in the detail, a typed-client hook and the query keys,
per-test scenario names, the gate's relation read for `read`, invalidation breadth, the picker's
debounce, the live retry, the copied refusal and Reload, small robustness items, the stand-alone
how-to and the tutorial, one reader of relations, a state's label, the viewer warning and the
no-move panel text).
