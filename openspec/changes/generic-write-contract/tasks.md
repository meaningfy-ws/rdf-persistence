EPIC: generic-write-contract (proposal.md), issues #538, #528. Decisions: DEC-1 to DEC-11 (proposal.md), PD-1 to PD-11 (design.md), decided by the owner on 2026-11-29 (DEC-7 changed) and 2026-11-30 (DEC-11) (inputs/qa.md, Owner's answers).

A task's `PD-n` is the bullet of that id under `design.md#decisions`; its error rows are in
`design.md#error-matrix`, its tests in `design.md#test-design`.

Every task: the failing test first, in the tier named; narrow checks `uv run pytest <file>` and
`make lint`; task gate `make test-changed check-quality`; commit body `Refs:
generic-write-contract <task> <PD>`. Builders never commit, never run `make generate`, `uv sync` or
the full lanes; the lead does. Stage 1 edits no model source. Stage 2's task 2.0 edits two
technical schemas (and perhaps `rdf_persistence_generation/lint.yaml`, a generator input): the lead
does it in its own worktree, runs `make generate` there, and briefs no builder before it is merged
into the stage branch. Two stages, one PR each (DEC-1).

## 0. Open decisions (R-0012: one todo per open issue, for the owner, before stage 1 starts)

- [x] 0.1 DEC-1: two stages, one PR each — accepted by the owner, 2026-11-29.
- [x] 0.2 DEC-2: `type` stays writable, the round trip is tested — accepted, 2026-11-29.
- [x] 0.3 DEC-3: `RpModel` drops its own `type`, refuses others — accepted, 2026-11-29.
- [x] 0.4 DEC-4: a per-class write transformer — accepted, 2026-11-29.
- [x] 0.5 DEC-5: `(old, body, principal, reader)` → derived slots overwrite — accepted, 2026-11-29.
- [x] 0.6 DEC-6: snapshot reads, no re-check at commit — accepted, 2026-11-29.
- [x] 0.7 DEC-7: changed by the owner, 2026-11-29: a JSON-LD body is framed to plain JSON before
  the transformer runs, instead of 415 (PD-5, PD-7, PD-8; tasks 2.2, 2.4–2.7).
- [x] 0.8 DEC-8: a transformer bug is a 500 — accepted, 2026-11-29.
- [x] 0.9 DEC-9: start-up refuses the tenant root and unwritten classes — accepted, 2026-11-29.
- [x] 0.10 DEC-10: no `type` in the served TypeScript, `kit.aggregates` non-public — accepted,
  2026-11-29.
- [x] 0.11 RISK-5: a replace without `type` re-typing a subclass served under its parent's path —
  filed by the lead as #540, out of this change.
- [x] 0.12 Scenarios, spec deltas and remaining risks (RISK-9 included) signed off by the owner,
  2026-11-30 (`evidence/signoff.md`); DEC-11 decided the same day.

## 1. Stage 1: a read body goes back (PR 1: #538)

- [x] 1.1 Round trip (PD-1). Entrypoints. Unit first, on the toy service and the fakes,
  `tests/unit/api/test_read_body_round_trip.py`: one parametrized test over the client-written
  classes enumerated from the kit (a class with no builder fails the test, naming it): GET, PUT of
  the same bytes with its `ETag` → 200, same triples; the tenant root; a batch `PUT` of the read
  body → 200; a body whose `type` names an unrelated class → 422 (negative). Expected green; a red
  class is fixed in `Documents._type_of` with `expand_iri` (PD-1) and reported to the lead. Accept:
  the tests pass; `test_documents.py` and `test_documents_strict.py` pass unchanged.
- [x] 1.2 `RpModel` (PD-2), in parallel with 1.1. Domain. Unit first, `tests/unit/core/test_rp_model.py`:
  a class validates a dict with `type` equal to its name, and the model has no `type`; a `type`
  naming another class (and a subclass's name) → `ValidationError` naming it; a class with a field
  aliased `type` keeps it (a `Problem`); a part's `type` is checked by the part's class; the input
  dict still holds `type` after validation; a toy `Book` read body (from a JSON fixture of a GET
  answer) validates as `Book`. Then `_read_type`. Accept: the tests pass; the existing tests of
  `test_rp_model.py` and `tests/unit/testkit/` (model shape) pass unchanged.
- [x] 1.3 Features, after 1.1 and 1.2: copy `features/read_body_round_trip.feature` verbatim to
  `tests/feature/`, steps in `tests/feature/test_read_body_round_trip.py`. Accept: every scenario
  passes and names its spec scenario.
- [x] 1.4 Docs (PD-3), in parallel with 1.1–1.3. Accept: `make check-docs` passes.
- [ ] 1.5 Lead: `make check-all`, the MEDIUM review set, the fix pass, the PR into `develop`.

## 2. Stage 2: write transformers (PR 2: #528)

- [ ] 2.0 Models (PD-10). Lead, own worktree: `BodyMediaType`, `WriteOperation.content_type`,
  `PlannedWrite.planned_media_type`, then `make generate`. Builder, unit first,
  `tests/unit/api/test_write_batch.py`: an operation without `content_type` reads as `None`;
  `application/json` and `application/ld+json` are taken; `text/turtle` fails validation; the JSON
  name is `content_type`. Lead: `make refresh-snapshot`, `make refresh-surface`,
  `make refresh-served-golden`, reading each diff (RISK-8). Accept: the tests pass;
  `make check-generated` clean.

- [ ] 2.1 Registry (PD-4). Services. Unit first, `tests/unit/collaboration/test_write_transformers.py`
  on the toy view: a key that is no root or parent, the tenant root `Library`, a service-written
  class (`Scan`) → `ValueError` naming it; a non-callable → `TypeError`; `select` gives a parent's
  rule before the class's; `applies_to` for the class, a parent and a child; `run_write_transformers`
  table: `None`, a mapping (merged, a later rule sees it), sync and async, `InvalidBody` and
  `RuleRefusal` pass, `KeyError` → `RuntimeError` naming the rule, a list result → `TypeError`, a key
  `nope`/`id`/`type`/an internal slot → `RuntimeError` naming rule and key, the caller's body and old
  model unchanged. Then the code. Accept: the tests pass; `test_aggregate_validators.py` unchanged.
- [ ] 2.2 `Documents` (PD-5), in parallel with 2.1. Services. Unit first, `tests/unit/api/test_documents.py`:
  `plain_body` refuses a list and a non-JSON body (422) and an over-large one (413); `body_class` of
  a body without `type` → the route class, with a subclass name → the subclass, with an unrelated
  one → 422; `field_names(Book)` holds `label`, `written_by`, `chapters`, not the internal slots.
  `framed_body` (DEC-7), positive: a JSON-LD create body of a book with a chapter (blank node) →
  the plain JSON a JSON read gives (`type` "Book", the chapter typed "Chapter", `written_by` an IRI
  string), with no root `id` and no chapter `id`; a JSON-LD replace body naming `…/c1` → the
  chapter keeps `"id": "…/c1"` and the root keeps its `id`; a language-string slot keeps its value
  object. Negative: a JSON-LD body with a stray node, a remote `@context`, an unrelated `@type`, an
  internal slot → each the 422 `parse` gives today; parsing the framed body as JSON gives the same
  triples as the JSON-LD body, part IRIs aside (graphs compared up to the minted IRIs). Then
  `framed_body` and the private helper `_settled` shares. Accept: the tests pass, the existing ones
  (including `test_documents_strict.py`) unchanged.
- [ ] 2.3 Wiring (PD-6), after 2.1. Entrypoints. Unit first, `tests/unit/api/test_write_transformers_route.py`:
  `ToyService(write_transformers={"Library": [f]})` and `{"Scan": [f]}` refuse to start, naming the
  key; `{"Book": [f]}` starts. Then `ServiceKit`, `install_service`, `ToyService`, the export.
  Lead: `make refresh-surface`, reads the diff (only `WriteTransformer`). Accept: the tests pass;
  `test_public_api.py` passes.
- [ ] 2.4 `Aggregates` (PD-7), after 2.2 and 2.3. Services. Unit first, in
  `tests/unit/api/test_write_transformers_route.py`, fixture = design.md's transformer example: one
  test per spec scenario of "A consumer derives slots on the generic writes", the three JSON-LD ones
  included (a recording transformer asserts the body it was given, or that it was not called); plus
  the rows of the error matrix not covered by a scenario (a `RuleRefusal`, a stored root that does
  not decode, a replace of a missing book → 404 with the transformer not called, a JSON-LD body to a
  class without a transformer stored as today and not framed); and in `tests/unit/api/test_write_all.py`:
  two creates in one batch each derived, a transformer refusal in the second operation → 422 with
  `Operation-Index: 1`, nothing stored. Then `_transformed` and the calls in `create`, `replace`,
  `_plan`.
  Accept: the tests pass; every existing test of `tests/unit/api/` (the generic create and replace, `test_transactions_route.py`,
  `test_write_all.py`, `test_aggregate_validators_api.py`) passes unchanged.
- [ ] 2.4b Batch JSON-LD (PD-11), after 2.0 and 2.4. Services and entrypoints. Unit first,
  `tests/unit/api/test_transactions_route.py`: one test per spec scenario of "A batch operation
  carries a JSON-LD body" except the contract one; positive: a JSON-LD create of an author (no
  transformer) stores the same triples as the same body sent to `POST …/authors` as JSON-LD (graphs
  compared up to the minted IRI); a JSON-LD create of a book under the example transformer is
  derived (spec scenario in "A consumer derives slots"); negative: a JSON-LD body with a stray node
  as operation 1 → 422 with `Operation-Index: 1`, nothing written; a `DELETE` with `content_type` →
  422 with its index; `content_type` JSON-LD on a body without `@context` → 422 with its index.
  Then `_written_class`, `TenantApi._plan` and `Aggregates._plan`. Accept: the tests pass; the
  existing tests of `test_transactions_route.py` and `test_write_all.py` pass unchanged.
- [ ] 2.5 Router and OpenAPI unchanged (PD-8), after 2.4. A regression test, in
  `tests/unit/api/test_openapi.py`: on a toy service with a `Book` transformer, the create and
  replace bodies of `books` still list `application/json` and `application/ld+json`. No production
  change is expected; a red test is a finding for the lead. Also: the `WriteBatch` component's
  operation shows `content_type` with its two values (DEC-11). Accept: the tests pass;
  `test_contract.py` and `test_openapi_served.py` pass with the goldens 2.0 refreshed.
- [ ] 2.6 Integration on Fuseki, after 2.4, `tests/integration/api/test_router.py`: a book created
  without `label` under the example transformer, once as JSON and once as JSON-LD, is stored with the
  derived label, and the two books' graphs are equal up to their IRIs. Accept: `make test-containers`
  passes it.
- [ ] 2.7 Features, after 2.4b and 2.5: copy `features/write_transformers.feature` and
  `features/batch_json_ld.feature` verbatim to `tests/feature/`, steps in
  `tests/feature/test_write_transformers.py` and `tests/feature/test_batch_json_ld.py`. Accept: every
  scenario passes.
- [ ] 2.8 Docs (PD-9), in parallel with 2.4–2.7. Also D-5 S1-4: in
  `docs/modules/ROOT/partials/reference/public-api.adoc` (line ~132) and
  `user-manual/generated-classes.adoc` (line ~56), say `RpModel` refuses unknown fields except a
  read body's own `type`. Accept: `make check-docs` passes.
- [ ] 2.9 Lead: `make check-all`, `make test-containers`, the MEDIUM review set (the adversarial
  tester on 2.2, 2.4 and 2.4b: RISK-1, RISK-9, DEC-8, DEC-11), the fix pass, the PR; acceptance by the developer; archive after
  the last PR.

## Roadmap

0.12 (owner) → (1.1 ∥ 1.2) → (1.3 ∥ 1.4) → 1.5 → 2.0 → (2.1 ∥ 2.2) → 2.3 → 2.4 → 2.4b → 2.5 → (2.6 ∥ 2.7 ∥ 2.8) → 2.9

## Verification

Per stage: `make check-all` passes (stage 2 also `make test-containers`); every scenario of the
stage's spec requirements has a passing test; `openspec validate generic-write-contract --strict`
passes; the served goldens change only as RISK-8 says (stage 1: not at all); the PR's CI is green.

## Tests moved or rewritten

None (design.md, *Test design*).
