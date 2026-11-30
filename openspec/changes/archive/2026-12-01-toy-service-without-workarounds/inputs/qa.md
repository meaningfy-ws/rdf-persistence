# Q&A record of toy-service-without-workarounds (secondary; never deleted or groomed)

The planner ran as a subagent and could not ask the owner. Each question holds the options read
from the code, the answer the planner recommends, and its evidence; every answer is a `DEC-` of
`proposal.md`. The owner's answers follow round 1; round 2 holds the question they raised. A different answer re-opens the PLAN, not
the EPIC, unless it is marked as a re-shape. Code facts read on `develop` at `6d5187e5` (v0.20.0).

## Round 1 (2026-11-30)

**Q-1 What is the route's shape?** (#552 suggests `POST .../{id}/transitions/{name}`)
- a. `POST /{tenant_segment}/{t}/{rp_path}/{id}/transitions`, JSON body `{"target_state": <state
  name>, "comment": <optional>}` (new slots of the API schema: reusing `to_state` would import
  `rp_workflow` into the API's technical schema).
- b. `POST .../{id}/transitions/{to}`, an optional body `{"comment"}`.
- c. `POST .../{id}/moves` (the tutorial's own route).
**Recommended: a.** A workflow file names no transition (an edge is `from_state`, `to_state`,
`transition_roles`, `comment_required`, `howto/workflow.adoc` l.33-51), so `{name}` would be the
target state; `Collaboration.transition(iri, to, *, if_version, comment)` takes the state as data.
One body model (generated, PD-24) carries both fields; the same path can later answer the history
with `GET` (DEC-9). → DEC-1.

**Q-2 Which access check opens the route?** (#552: "the same access check as the other writes")
- a. `read` on the aggregate (`gate.aggregate(rp_path, Action.READ)`), then
  `Collaboration.transition` checks the rest.
- b. `modify` on the aggregate, as the generic replace.
**Recommended: a.** `rp-workflow` "Only defined and permitted transitions happen": the roles on
the edge decide, and a reviewer who may not edit still moves (`howto/workflow.adoc` l.210, l.261).
"The same check" holds as the same mechanism (`Gate.aggregate`: 404 when nothing is visible, 403
when visible but not readable). → DEC-2.

**Q-3 What does a successful move answer?**
- a. `200` with the aggregate's document as a read answers it, and its `ETag`.
- b. `204` with the new `ETag` only.
- c. `200` with `{"version": ...}`.
**Recommended: a.** As the generic replace answers (`DocumentApi.replace`, `router.py`
l.352-374): the client sees the new state and the next `If-Match` in one answer. → DEC-3.

**Q-4 Does a transition go through the write transformers of `generic-write-contract` stage 2?**
- a. No: the route calls `Collaboration.transition` only; no transformer, no aggregate validator.
- b. Yes: the class's transformers derive slots on the moved aggregate.
- c. A new per-class hook for moves.
**Recommended: a.** A move carries no body slots, only a state and a comment; `generic-write-
contract`'s No-gos already say "No transformer on a unit of work, a message handler, a transition";
`Collaboration.transition` runs no consumer rule today (`transitions.py` l.73-123, l.167-211), so
the route does what an in-process call does. c is a no-go with a trigger. → DEC-4.

**Q-5 Which classes get the route?**
- a. Every served root whose class is under a workflow (`kit.workflows.for_class`), service-written
  roots included.
- b. Client-written roots only.
**Recommended: a.** `rp-service-api` "Some roots are written only through a session" withholds the
create, replace and delete of a body; a move writes no body, and the workflow file's roles decide
who moves. With b, a service-written root under a workflow keeps needing a route of its own. → DEC-5.

**Q-6 Through which API does a test signer take its key from a file?** (#553)
- a. `rdf_persistence.testkit.file_key(path, algorithm=RS256) -> SigningKey`, passed as
  `TokenSigner(key=file_key(path))`.
- b. A classmethod `TokenSigner.from_file(path, **kwargs)`.
- c. A keyword `TokenSigner(key_file=path)`.
**Recommended: a.** It reuses the `key` keyword `rp-testkit` already states ("A test signer can
start from a given key"), sits beside `new_key` and `shared_key`, and leaves `rotate` and the
constructor unchanged. c gives two ways to pass a key and a precedence to define. → DEC-6.

**Q-7 What is the key file, and how is it written once?**
- a. An unencrypted PKCS#8 PEM private key; created when absent, atomically (a temporary file in
  the same folder, then `os.link`), mode `0600`; an existing file is loaded and never rewritten; a
  file that is no private key, or a key that does not fit `algorithm`, is a `ValueError`.
- b. A private JWK in JSON.
- c. As a, but a broken file is replaced by a fresh key.
**Recommended: a.** `cryptography` reads and writes PEM natively, `openssl` can inspect it; c would
silently invalidate the other process's tokens. → DEC-7.

**Q-8 How is the tutorial's change checked?**
- a. A feature test replays the tutorial's step-6 story over `tests/toy_service.py` through the
  generic route and a shared key file; an `@manual` acceptance run of steps 5 to 7.
- b. The tutorial's code moves to `docs/modules/ROOT/examples/toy-service/`, included by the page
  and run by a test.
- c. The checker reads the page.
**Recommended: a.** The tutorial's model comes from EA (steps 1 to 4), so b needs the fixture model
wired under the examples, a larger change than the appetite; c proves nothing runs. → DEC-8.

**Q-9 Is the history of moves served over HTTP too?**
- a. Not in this change. b. `GET .../{id}/transitions` now.
**Recommended: a.** Neither issue nor the tutorial needs it. A no-go with its trigger. → DEC-9.

## The owner's answers (2026-11-30, through the coordinator)

- Q-1 to Q-8: **as recommended** (DEC-1 to DEC-8 accepted). DEC-5 keeps no opt-out, with the
  CHANGELOG notice.
- Q-9: **changed** to b. "Add the history route now, `GET …/{id}/transitions`, on the same path";
  access recommended `read`, as for the document; it returns the transitions the toolkit already
  records; paged if a members-page-style pattern exists; a generated response model; problem
  types; tests. Planner's reading: the records are `Transition` activities in the tenant's
  provenance graph, listed by `Collaboration.transitions` (`collaboration.py` l.234-239,
  `transitions.py` l.125-141: `read` required, `NotFound` for an aggregate not stored, oldest
  first); the paging pattern is the referrers route's (`router.py` l.277-303: `page_request`,
  `ReferrerPage`, JSON only). → DEC-9 (changed).

## Round 2: raised by the owner's answer to Q-9 (2026-11-30)

**Q-10 What model does the history answer?**
- a. `TransitionPage {transitions: [Transition], total, limit, offset}` in `rp_api_entrypoints.yaml`,
  importing `rp_workflow` (the API schema already imports the domain modules `rp_core`, `rp_access`,
  `rp_tenancy`), as `ReferrerPage` is built (l.114-135); JSON only.
- b. The generic `Page` (`rp_persistence_services.yaml` l.28-45) with untyped `items`.
- c. A bare JSON list of `Transition`, unpaged.
**Recommended: a.** The OpenAPI document and the served TypeScript then say what a move holds; the
referrers route already pages a list built in memory the same way. → DEC-10.
**Owner's answer (2026-11-30): a.** The owner also accepted RISK-6 (readers see the full history;
a role-filtered history stays out of scope) and RISK-1 to RISK-5 as written.

**Risk question (R-0002)**, answered by the planner from the context: see `design.md` RISK-1 to
RISK-5 (stage 2's overlapping edits; a consumer's own transition route bypassed; a key file
committed or reused; a second process racing the first write; the tutorial drifting from the code).

## Re-scope (the owner's decision, 2026-11-30, through the coordinator)

- **Decision.** This change ships the transition routes (#552) and `file_key` (#553) only. The
  rewrite of `tutorials/toy-service.adoc` without its two workarounds moves to a follow-up epic,
  **#597** ("A tested examples/toy-library that the toy-service tutorial includes"), which builds
  a tested `examples/toy-library/` the tutorial will include, so the tutorial is not rewritten
  twice. The change id is kept.
- **Removed from the PLAN:** the tutorial's rewrite (D-5's tutorial bullet, task 1.6's tutorial
  file), the feature test as a replay of the tutorial's story and its `@manual` scenario, the
  manual acceptance run (the former task 1.7). No version-pin task for the tutorial existed in the
  PLAN, so none was removed.
- **Kept:** the routes' and `file_key`'s own tests (T1 to T5, T7); the feature scenarios of the
  move, the history and the shared key, re-worded to run on the test toy (`tests/toy_service.py`)
  as the feature-tier proof of the route behaviours (T6).
- **DEC-8 superseded** (not deleted): its feature test replayed the tutorial and its manual run
  followed the tutorial; with the tutorial out of this change they check nothing here, and #597
  takes the option DEC-8 rejected (Q-8 b, tested example files the page includes).
- **Added with the re-scope (owner's note):** `replace-keeps-its-class` has merged (v0.22.0): the
  generic router serves a parent's stored subclasses. A move on a parent's route must work for a
  stored subclass under a workflow, the stored class deciding the workflow: design.md T8 and a
  scenario of the move requirement. It raised one question, put to the owner in design.md, *Open
  Questions* (a served parent under no workflow whose subclass names one).
  **Owner's answer (2026-11-30): keep as planned.** The routes stay registered on the route
  class's workflow; the case is a No-go of the EPIC (trigger: a consumer stores a subclass under a
  workflow behind a parent with none).
- **No clarity-gate re-run** (R-0005): the cut only removes scope; noted in
  `evidence/clarity-gate.md`.
