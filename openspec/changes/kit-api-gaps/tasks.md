> Derives from: EPIC `kit-api-gaps` (proposal.md, DEC-1 to DEC-6); design.md PD-1 to PD-5.

One stage, one PR off `develop` (DEC-6). Tests first in each task. Builders run the narrow checks
and `make test-changed check-quality`; the lead runs `make check-all` (no adapter changes, so no
`make test-containers`) and the checker `make check-docs`. The feature file
`features/kit_api_gaps.feature` is copied to `tests/feature/` in task 4.1.

## 1. Stage 1, group A: a kit without identity (#410, DEC-1, PD-1, PD-2)

- [ ] 1.1 Add `IdentityNotWired` to `core/domain/exceptions.py` and its `INTERNAL_ERROR` row to
  `ERROR_KINDS`; unit test in `tests/unit/api/` that a route raising it answers 500
  `internal-error`. Layer: domain, entrypoints. Satisfies rp-identity "A kit may be built without
  an identity", scenario "an identity operation on a kit without one".
- [ ] 1.2 Add `NoIdentity` to `access/services/identity.py`; unit test in `tests/unit/access/`
  that each of its six methods raises `IdentityNotWired` naming the method. Layer: services.
- [ ] 1.3 Make `identity` optional in `ServiceKit` and `install_service` (default `NoIdentity()`),
  docstrings updated; export `NoIdentity` and `IdentityNotWired`. Unit test: a kit built without
  `identity` has a `NoIdentity`; feature scenario "a worker kit commits as a member". Depends on 1.2.

## 2. Stage 1, group B: authorise a further aggregate (#414, DEC-2, DEC-3, PD-3)

- [ ] 2.1 Add `ServiceKit.authorise`; unit tests in `tests/unit/api/` for every row of the worked
  cases table in design.md (`Authorised` on another aggregate, on the tenant, from an aggregate
  `Authorised`; `Forbidden` for a Prohibition and for a missing permission; `NotFound` outside the
  tenant and for nothing visible; `ValueError` for an application `Authorised`). Layer:
  entrypoints. Satisfies rp-service-api "A consumer authorises a further aggregate by IRI".
- [ ] 2.2 Feature scenarios "authorise a further aggregate of the tenant" (the outline) and "an
  aggregate of another tenant is not found" through the toy service. Depends on 2.1.

## 3. Stage 1, group C: a kit takes a pre-built Workflows (#477, DEC-4, DEC-5, PD-4, PD-5)

- [ ] 3.1 Add `Workflows.require_consistent(view, rules)`; unit tests in
  `tests/unit/collaboration/` for each `Workflows` row of the error matrix (including a class
  under another class IRI) and for a consistent one built over a `load_schema` view (passes); no
  file is read. Layer: services.
- [ ] 3.2 Let `ServiceKit` and `install_service` take `workflows: Sequence[Path] | Workflows`,
  keeping the given object as `kit.workflows`; unit test that `kit.workflows is given` and that a
  mismatch stops construction; the kit's `Raises:` names the new `InvalidWorkflow` case. Export
  `service_view`. Satisfies rp-workflow "A service takes
  workflows already loaded". Depends on 3.1.
- [ ] 3.3 Feature scenarios "a rule and the kit share one set of workflows" through the toy
  service (a rule refusing the edit of an aggregate in a given state) and "workflows loaded for
  another schema stop the service" (a `Workflows` over `tests/fixtures/library/partial.yaml`,
  which has no `Book`). Depends on 3.2.

## 4. Stage 1, group D: features and docs

- [ ] 4.1 Copy `features/kit_api_gaps.feature` to `tests/feature/`, with its step definitions in
  `tests/feature/test_kit_api_gaps.py` (the steps of 1.3, 2.2, 3.3).
- [ ] 4.2 Docs, `make check-docs` by the checker:
  - `howto/settings.adoc`: a new section "A kit without identity", beside the existing
    `identity=identity` example (line 128), saying which kits may omit it (a worker that manages
    no accounts) and what `IdentityNotWired` means.
  - `architecture/access-control.adoc`: line 8 names `kit.authorise` next to `kit.require` and
    `kit.require_aggregate`.
  - `user-manual/store-and-read.adoc`: after the `require_aggregate` example (around line 477), a
    paragraph and snippet "Acting on further aggregates in one request" with `kit.authorise`.
  - `howto/workflow.adoc`: a new section "A rule that needs a workflow", with the `_kit_rules`
    snippet of design.md (one `Workflows` over `service_view`, passed as `workflows=`).
  - `questions.adoc`: "How do I build a kit for a background worker?" pointing to the settings
    section.

## Roadmap

- [ ] 1.1 · [ ] 1.2 · [ ] 1.3 · [ ] 2.1 · [ ] 2.2 · [ ] 3.1 · [ ] 3.2 · [ ] 3.3 · [ ] 4.1 · [ ] 4.2

Groups A, B and C are independent and may go to three builders; D follows them.

## Verification

Every scenario of the spec deltas has a test (unit or feature); `make check-all` green;
`openspec validate kit-api-gaps --strict` passes; clarity gate logged in `evidence/clarity-gate.md`.
No existing test changes, so every current lane keeps proving what it proves.
