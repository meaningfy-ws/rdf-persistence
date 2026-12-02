<!-- Parents: issues #613 (a derived slot and the minted id stay required in the create body) and
     #633 (name each referrer by its label on request); #497 (typed members) weighed and left out
     (DEC-9). Requirements: `rp-service-api` "A consumer derives slots on the generic writes",
     "The router serves an aggregate's referrers", "The contract is published"; `rp-generation`
     "TypeScript targets get the service's types". Builds on: archive/2026-11-30-generic-write-contract
     (DEC-5, DEC-9, DEC-10: transformers, start-up checks, the TypeScript left as the model),
     archive/2026-11-29-generic-api-collection-routes (the referrers route). Rebases on the in-flight
     `collections-of-route` (DEC-11). Consumer need (D-12): the first consumer's CM create
     (MWB2 #185, model assessment MA-4 (c), A-5) and its collection delete pre-check (MWB2 #204, #213);
     inputs/code-facts.md, *The consumer*. Seeds: inputs/seed.md. Questions: inputs/qa.md. -->

# EPIC: generic-api-client-types

## Appetite

MEDIUM, two stages, one PR each. Stage 1 adds an opt-in label to the referrers route: one optional
slot on `Referrer`, one session read, one query parameter. Stage 2 adds one class annotation to the
metamodel, a write form of each client-written class to the generated components and TypeScript,
and points the create and replace bodies of the OpenAPI document at it. No store, port, migration,
SHACL or Python model change; no change to what a write accepts or stores.

## Why

The generic API's contract tells a client more than it must send and less than it needs to show.
A create body of a class whose label a write transformer derives still requires that label, and
every create body requires `id`, which the service mints and refuses when sent (#613): a client
typed from the generated TypeScript or the OpenAPI document must send a throw-away label, and the
first consumer keeps a hand-written body type to avoid it. The referrers route names each referrer
by IRI and class only (#633): a client that shows holders to a person reads one listing per
referrer class, or one document per referrer, just to name them.

## Solution outline

- **The model says which slots a write derives.** A class annotation `rp_derived` names the slots
  the consumer's write transformer fills; SHACL and the Python class are unchanged, so a `Session`
  write still needs them.
- **Each client-written class gets a write form.** The generator writes `<Class>Write` beside each
  client-written served class (and each owned class it holds), in the OpenAPI components and the
  TypeScript: the same slots, with `id` and the derived slots optional. The create and replace
  bodies of the OpenAPI document name it; reads keep the class.
- **A derived slot with no transformer stops the start.** The service refuses to start when a
  client-written class has derived slots and no write transformer applies to it.
- **Referrers come with labels on request.** `GET …/{id}/referrers?with=label` gives each listed
  referrer its `referrer_label`, read in one query for the page; without it the answer is
  unchanged.
- **Typed members stay out** (DEC-9). Not here: labels on the `in-use` problem or the collections
  route (No-gos).

The PLAN: [`design.md`](design.md) (D-1 to D-9, the error matrix, the risks) and [`tasks.md`](tasks.md).

## Key decisions

Each decision was proposed by the planner and **decided by the owner on 2026-12-01, as
recommended**. Options and evidence: `inputs/qa.md`, the question named; code anchors:
`inputs/code-facts.md`.

- **DEC-1** (Q-1) #613 and #633 in, #497 out; two stages, the referrer label first (smaller,
  no generator change). Evidence: the consumer's needs (code-facts, *The consumer*). *Rejected:*
  all three; #613 alone.
- **DEC-2** (Q-2) The toolkit learns the derived slots from the model: a class annotation
  `rp_derived`, its value the slot names separated by one space, carried by subclasses (as
  `rp_dependent_on`, mixins not). Evidence: the generated TypeScript, which the consumer's client
  uses, is written before any service runs; a class tagged value converts from UML with no
  converter change (`tags.py` l.1-5); `label` comes from the `Described` mixin, so no attribute of
  the consumer's class can carry a slot marker. *Rejected:* declared with the transformer at
  `install_service` (reaches the served OpenAPI only, never the TypeScript); both, cross-checked
  (two sources of one fact).
- **DEC-3** (Q-3, Q-13) The generator writes a component `<Class>Write` and a TypeScript interface
  `<Class>Write` for every concrete class of a client-written served root's family, and for every
  class of the consumer's own schemas those hold through owned or inlined slots: the class's slots, with the identifier and the
  `rp_derived` slots not required, nested owned classes as their `<Class>Write`. One form for create
  and replace. The create and replace bodies of the OpenAPI document name it (`anyOf` for a
  family); every answer keeps the class. A schema class named like a write form fails generation.
  Evidence: a create refuses a named root or part IRI (`documents.py` l.684-698), so `id` is never
  the client's to send on a create. *Rejected:* dropping `required` from the class's own component
  (reads would lose it); a create form and a replace form (no client sends `id` on a replace
  either; the path names it).
- **DEC-4** (Q-4) Start-up refuses a client-written served class with derived slots to which no
  write transformer applies (`ValueError`, naming the class and the slots), as DEC-9 of
  generic-write-contract refuses a transformer that would never run. *Rejected:* a warning in the
  log (the published contract would say "optional" while every such create answers 422); no check.
- **DEC-5** (Q-5) The opt-in is `with=label`, given at most once; any other `with` value is
  `400 bad-query`. *Rejected:* `labels=true` (a new boolean per future field); always (a query per
  page every client pays).
- **DEC-6** (Q-6) A referrer's label is the value its root states for the `label` slot
  (`skos:prefLabel`) in its own graph: the lexically first when there are several, absent when
  there is none (a class with no `label` slot, as the toolkit's `Comment`, or the referrer deleted
  since). The toolkit invents no
  fallback; the client shows the IRI. *Rejected:* a fallback to the IRI or class (the client
  already has both); a label read through each class's own model (one decode per referrer).
- **DEC-7** (Q-7) The route reads the labels of the page's referrers only, after the page is cut,
  in one query through a new `Session.root_texts`; at most 200 IRIs (the `limit` bound). The
  service `Collaboration.referrers` is unchanged. *Rejected:* `Collaboration.referrers(labelled=True)`
  labelling the whole list (a query whose size grows with every referrer, on every page).
- **DEC-8** (Q-8) Only a referrer the page lists is labelled: it already passed the `read` filter
  that decides the listing (a comment by its thread); a hidden referrer is counted, never labelled.
  No new access check. *Rejected:* a second `may_read` check per label (it would drop a comment the
  thread shows).
- **DEC-9** (Q-9) #497 stays out: the consumer reads member pages for IRIs only and types its
  client from the generated TypeScript, not the OpenAPI document. The issue keeps its trigger.
  *Rejected:* typing the items now.
- **DEC-10** (Q-10) No label on the `in-use` problem or on the `…/collections` route here.
  *Rejected:* both now (no request yet; triggers in No-gos).
- **DEC-11** (Q-11) Built after `collections-of-route` merges, rebased on it; nothing it does is
  planned here. *Rejected:* building in parallel (both edit `router.py`, `openapi.py`,
  `rp_collaboration_services.yaml` and the goldens).
- **DEC-12** (Q-14, Q-15) A family gets `<Root>WriteFamily` in TypeScript, as `<Root>Family`; the
  write interfaces carry no `type`, as the read ones (DEC-10 of generic-write-contract); the write
  components list `type`, as the class components do. *Rejected:* `type` in the write interfaces.

- **DEC-13** (Q-16) Stage 2 is a breaking release: a consumer that upgrades without `make generate`
  fails to start (RISK-1). A minor bump while 0.x (0.24.0 or the next), under *BREAKING* in the
  CHANGELOG with a one-line migration note ("run `make generate`"), `BREAKING CHANGE:` in the
  commit; no compatibility window. Evidence: 0.18, 0.20, 0.21 and 0.22 shipped breaking changes as
  minor bumps (`CHANGELOG.md`); a pin bump regenerates anyway. *Rejected:* 1.0.0 (a stability
  promise the toolkit has not made); a window falling back to the class's component when the write
  form is missing (code kept for one release to save one command).
- **DEC-14** (Q-17) The published body schemas change from `<Class>` to `<Class>Write`, with no
  alias. Every `<Class>` component stays (the answers use it), and a `<Class>` value fits
  `<Class>Write` (same slots, fewer required), so a client typed from the OpenAPI document keeps
  compiling. *Rejected:* aliases (two names of one body, kept forever).

## Rabbit-holes

- **The write form is not a second model.** It exists in the components file and the TypeScript
  only; no Python class, frame or shape is generated for it, and the parse reads every body as
  today.
- **The transformer contract is unchanged.** A transformer that returns no value for a derived
  required slot still makes the write 422 by the shapes; the annotation promises nothing at runtime
  beyond DEC-4.
- **Labels are read per page, not per list.** The route must not call a labelled variant of the
  service or read a label per referrer.
- **The `with` parameter is the referrers route's.** `page_request` stays as it is; the route takes
  `with` off before calling it, as `member_query` takes `deep` off.
- **Build order.** After `collections-of-route` (DEC-11, design.md D-9).

## No-gos

- No change to SHACL, the Python models, the frames, what a write accepts or stores, or the
  transformer signature.
- No write form for the tenant root, a service-written root or a batch operation's body (a JSON
  string). Trigger: a client that types those bodies asks.
- No UML converter change; an EA "derived" attribute flag is not read. Trigger: a consumer whose
  derived slot is its own attribute, not a mixin's.
- Typed member pages (#497). Trigger, from the issue: a consumer types member items in its client.
- A label on the `in-use` problem's referrers or on the `…/collections` route. Trigger: a client
  that reads one per referrer today asks (the first consumer's `in-use` dialog reads one document
  per referrer).
- `Accept-Language` or a language choice for labels; any field other than `label` under `with`.
- No consumer terms in the toolkit, its tests or its docs.

---

## What Changes

- `rp_core.yaml`: the `RpAnnotation` value `rp_derived` (new). `schema_structure.py`: `derived_slots`.
- The hard check: `rp_derived` names slots of the class, on a client-written root or an ancestor of
  one.
- The components step and the TypeScript step: `<Class>Write` (and `<Root>WriteFamily`).
- `openapi.py`: the create and replace bodies name the write forms; `component_roots` lists them;
  the referrers operation takes `with`.
- `kit.py`: the start-up refusal of DEC-4.
- `rp_collaboration_services.yaml`: `Referrer.referrer_label` (new, optional).
- `Session.root_texts` (new); the referrers route reads labels on `with=label`.
- `make generate` and the goldens; docs (`reference/http-api.adoc`, `howto/reverse-references.adoc`,
  `user-manual/model.adoc`, `user-manual/serve.adoc`); CHANGELOG.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-service-api`: MODIFIED "The router serves an aggregate's referrers" (`with=label`) and "A
  route serves its class's subclasses as themselves" (bodies `anyOf` the write forms); ADDED "A
  create or replace body asks only what the client sends".
- `rp-generation`: ADDED "A class names the slots its writes derive".

## Impact

`rdf_persistence/model/rp_core.yaml`, `rdf_persistence/model/technical/collaboration/
rp_collaboration_services.yaml`, `rdf_persistence/schema/services/schema_structure.py` (all
`rp-manifest` inputs) and what `make generate` writes from them; `rdf_persistence_generation/`
(`checks/hard.py`, `components.py`, `extensions/typescript.py`); `rdf_persistence/api/entrypoints/
{router,openapi,kit}.py`; `rdf_persistence/persistence/services/session.py`; the toy's components,
OpenAPI and TypeScript goldens, `tests/fixtures/public-surface.json`, `tests/fixtures/model-shape.yaml`;
tests under `tests/unit/{api,persistence}`, `tests/generator/unit`, `tests/feature`;
`tests/audit/scenario-map.csv`; the docs above; `CHANGELOG.md`. A consumer regenerates on upgrade:
a components file without the write forms stops its start (RISK-1).

## As delivered

| Shaped | Delivered | PR |
|---|---|---|
| Referrers labelled on request (#633): `referrer_label`, `Session.root_texts`, `with=label` | As shaped; the referrers refusal names `with` (D-13) | #659 |
| `rp_derived` and `derived_slots` (DEC-2) | As shaped, with `write_form` (the suffix's one source), `write_set`, `client_written_roots` and `is_held` in `schema_structure.py` (D-5, D-6, D-23) | stage 2 |
| The hard check on `rp_derived` | Also allowed on any class of a client-written root's family (D-19); a new rule `write_form` refuses a class or served type named like a write form or write family (D-5, RISK-2) | stage 2 |
| `<Class>Write` and `<Root>WriteFamily` in the components and TypeScript (DEC-3, DEC-12) | As shaped; every client-written class of the target's folder gets one (RISK-6, D-20) | stage 2 |
| The bodies name the write forms; the start refusal (DEC-3, DEC-4) | As shaped; BREAKING, no alias (DEC-13) | stage 2 |
| Docs and CHANGELOG | Also `architecture/index.adoc` (`root_texts`), `architecture/generation.adoc` and `reference/uml-conventions.adoc` (`rp_derived`) | both |
| Tests | Also `tests/generator/feature/` for the two generation scenarios (D-21); `jsonschema` in the dev group | stage 2 |

Not delivered: nothing the shape promised. Out, as decided: typed members (#497, DEC-9).
