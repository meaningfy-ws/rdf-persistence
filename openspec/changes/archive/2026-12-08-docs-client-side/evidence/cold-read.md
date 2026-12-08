# Cold reads of stage 2 (task 2.5)

Scenarios M1 and M2 of [features/docs_client_side_manual.feature](../features/docs_client_side_manual.feature),
2026-12-08, each by a fresh agent. Pages built with `make build-docs` from a clone of
`docs/docs-client-side-2` under `temp/` (Antora refuses a worktree as a local content source).

## M2: the explanation names every generated artefact

Reader: a fresh read-only agent given `architecture/generate-and-configure.adoc`,
`rdf_persistence_generation/steps.py` and `rp-openapi`; it listed every file each step writes from
the code first, then read the table.

| Round | Page at | Result | Stuck points |
|---|---|---|---|
| 1 | `7c87f39cc` | fail, 3 | the migration draft the `lock` step writes (`lock_step.py:188-198`) had no row; the `rp_react/` row's xref led to a page that never names `react-layer`; the `rp_service.ts` row left out the only TypeScript entry, which writes it too (`steps.py:262`, `extensions/typescript.py:549`) |
| 2 | `b2795c3e1` | **pass** | none: the draft row (side "neither: a draft you finish by hand", read by `load_migration`, xref `howto/migrate.adoc#change`), `rp_service.ts` as the code writes it, `rp_react/` to `reference/rp-generate.adoc#keys` |

Note kept from round 1, not a stuck point: the OpenAPI document is `contract (code), through the
path types` (DD-7), since a converter, not a compiler, reads it; the cell says so.

## M1: a cold reader goes from the first API to a React page

Reader: a fresh agent given only the built `tutorials/first-api.html` and
`tutorials/first-react-app.html`, working in an empty folder, with Node 25.8.1 and npm, the
toolkit from the pinned tag `v0.40.0`. It did first-api parts 1 and 2, then every step of the
React tutorial, and checked the page with a headless Chromium (Playwright 1.55.0, a probe outside
the tutorial).

Probe, round 1 (`7c87f39cc`):

```text
GET 200 /api/libraries/<id>/books
before: []
POST 201 .../books ; GET 200 .../books
after add: ["Dune"]
GET 200 .../books
after reload: ["Dune"]
```

| Round | Pages at | Result | Stuck points |
|---|---|---|---|
| 1 | `7c87f39cc` | **pass** (books listed; an added book survives a reload) | wording only: (1) first-api step 4 does not say where the `annotations:` block goes; (2) "Node 22", exact or minimum; (3) "It prints nothing" for `npm run typecheck`, which prints npm's header; (4) step 0's "each start is empty" fails for a reader who ran all of first-api step 6 on the same service run |
| 2 | `fc7cda717` (the four passages, re-read by the same reader) | fail, 1 | (1), (2), (4) closed; (3) the rewrite said "expect those books in the first list", which is wrong: step 0 makes a new library and the page lists only it (the reader saw `before: []` on a running service). The lead's brief had caused it |
| 3 | `1d1176411` (the step 0 sentence rewritten) | **pass** | none: "those stay in that library, not in the new one below, so the page's list starts empty either way" is the reader's own wording of what it saw |
