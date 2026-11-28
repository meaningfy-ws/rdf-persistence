EPIC: listing-curie-filter (proposal.md, issue #473). Decisions: proposal DEC-1 to DEC-7; design.md PD-1 to PD-5.

> Derives from: EPIC `listing-curie-filter`. PD-n are in `design.md#decisions`, TC-n in
> `design.md#test-cases`, RISK-n in `design.md#risks--trade-offs`.

Every task: the failing test named first, in its tier; task gate `make test-changed
check-quality`; commit body `Refs: listing-curie-filter <task> <PD>`. Builders never commit; the
lead does, and only the lead runs `make generate` and the golden refreshes. One stage (SMALL);
tasks 1.2 and 1.3 may run in parallel, the others in order.

## 1. Stage 1: compact IRIs in listing filters

- [x] 1.1 Toy prefix (PD-5, DEC-6), lead. Add the `review` prefix to
  `tests/fixtures/library/books.yaml`; `make generate`; update the assertions that compare a JSON
  response's status with the full IRI, the ten lines `design.md#risks--trade-offs` RISK-1 names in
  `tests/unit/api/test_router.py`, `tests/integration/api/test_router.py` and
  `tests/unit/api/test_workflow_routes_adversarial.py` (the constants `DRAFT`, `ACCEPTED`,
  `REVIEW` stay full IRIs; request bodies and in-process comparisons do not change). Then write TC-3's compact row: it fails (empty list). Accept: the suite is green
  except TC-3.
- [x] 1.2 `Documents.expand_iri` (PD-1), unit, `api/services`: TC-1 first, failing. Accept: TC-1
  passes for every prefix of the toy context and the four unchanged values.
- [x] 1.3 `Listings.plan(..., expand_iri=)` (PD-2), unit, `persistence/services`: TC-2 first,
  failing. Accept: TC-2 passes; existing listing, `find` and membership tests unchanged.
- [x] 1.4 Router wiring (PD-3), unit: depends on 1.2 and 1.3. TC-3, TC-3b and TC-4 pass. Accept: the
  `listing` method's one `plan` call is the only router edit.
- [x] 1.5 OpenAPI note (PD-4, DEC-7), unit: TC-5 first, failing; the lead runs `make
  refresh-served-golden` and checks the diff holds only the new sentence on IRI filters.
- [x] 1.6 Docs and trace: the `<slot>=<value>` row of `reference/http-api.adoc` says a reference
  or IRI slot takes a full or compact IRI (one sentence, DEC-5's rule); where
  `howto/workflow.adoc` or `user-manual/serve.adoc` show a toy book's status in a response, show
  it as `review:<state>`; map each spec scenario to
  its test in `tests/audit/scenario-map.csv`; `make check-docs`.
- [x] 1.7 Stage gates, lead: `make check-all`; `openspec validate listing-curie-filter --strict`.
  (D-8: the generator lane of `make check-all` and `make test-containers` skipped on the
  developer's word.)

## Roadmap

- [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.5 · [x] 1.6 · [x] 1.7

## Verification

TC-1 to TC-5 green, every spec scenario mapped to its test, `make check-all` and `openspec
validate listing-curie-filter --strict` pass.
