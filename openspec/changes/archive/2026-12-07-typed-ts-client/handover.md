# Hand-over: typed-ts-client, after stage 2b (archive)

## Done

Every task of the change is done. Stage 2b is the PR of `feat/typed-ts-client-2b`, merged after
this note. It covers tasks 2.0, 2.3 (2.3a, 2.3b), 2.6, 2.4b and 2.5. Stage 2a was #925 (tasks
2.0a, 2.1, 2.2, 2.4a, 2.5a); stage 1 was #911.

- **What 2b ships:**
  - the typed client proved on B6's families against the loopback toy: comments, assignees
    (DD-14), files (upload, content read and replace, delete) and tenant dump and restore;
  - full listings paged by cursor (task 2.6, DD-11): the body page is a keyset page in
    `sparql_catalogue.py`, one `cursor_page` in `cursor.py` serves both listings, `pages` walks any
    listing; specs `rp-service-api` and `rp-catalogue` MODIFIED;
  - A-1 fixed: a keyset page counted graphs, not roots, and ended a walk early on a root held by
    two typed graphs (the summary listing had it too);
  - the how-to's upload and tenant copy, its `tsconfig` and token; `ApiError`'s constructor in the
    reference page;
  - the 2a under-the-floor items: `loopback.py`, `run/toy.ts`, one subprocess helper.
- **Gate:** `make check-all` green on `39742f786`, rebased onto `develop` `3582178be`: unit 12379
  passed, feature 460, generator 2910, client 6. `make test-containers` 448 passed in 638 s. The
  first two runs failed on the 300-line module ceiling (`sparql_catalogue.py`, 360 lines after
  2.6), fixed by moving the keyset query into `keyset_query.py` with its layout row.
- **GitNexus:** `detect_changes` against `3582178be` rated the stage HIGH: 107 symbols, 10
  affected flows, all of them the listing flows (`http_list_request`, `stream_listing`) that task
  2.6 changes on purpose under its spec deltas. This went to the owner with the PR text. Every
  impact at planning was LOW; `ToyService` (CRITICAL) was not
  edited, so nothing went to the owner.
- **Clarity gate:** task 2.6 scored 9.0/10; six gaps fixed after.
- **Review:** L1, L2, L3, L4+L5 on 2.3a and 2.6, then L2+L3 on 2.3b and 2.4b, plus an adversarial
  pass on 2.6. No Critical. R2b-1 to R2b-14 and A-1 fixed; the rest under the floor.
- **Checker:** every item met; the gate item closed by the run above.

## Decided in stage 2b

- DD-14: `assignees.test.ts` widens `paths` by the `PUT …/assignees` operation.
- DD-15: builders use absolute paths; 2b ran ahead of B6 stage 5 on its branch's golden.
- D1 (a): the `rp-catalogue` delta; D2 (a): the walk's order (lead, task 2.6).
- D-3's `ApiError` row amended to the shipped constructor.

All are in design.md: "Stage 2b start", "Task 2.6", "Task 2.6 adversarial pass", "Stage 2b
review".

## Open, outside the change

- The generated TypeScript imports siblings without a suffix: a `NodeNext` consumer cannot compile
  it (TS2835); the how-to names `Bundler`. Generator follow-up.
- `sparql_catalogue._counted_roots` reads its count with a bare `next(...)`.
- `Catalogue.construct`, `listing_query`, `items_of`, `total_of` and `Session.page` have no
  library caller after 2.6.
- Search (DD-2, TC-2.3-7 struck) goes to the `search` change.
- G-12: `test_test_control_shims.py::…[run_queue-args0]` fails under load.
- Readable call names, React hooks (B11, DEC-6), a `rp-openapi` mode running openapi-typescript:
  only on demand (tasks.md "Open issues").

## Next

Archive the change (`spec-stewardship`): sync the deltas of `rp-typescript-client`,
`rp-service-api` and `rp-catalogue` into `openspec/specs/`. `listing-queries` (#771, #879, #881)
and B11 stage 2 can start on the merged client.

## Prompt

Archive openspec/changes/typed-ts-client with spec-stewardship: every task is ticked and stage 2b
is merged; sync its spec deltas into openspec/specs and move the change to the archive.
