# Design: docs-client-side

Derives from EPIC `docs-client-side` ([proposal.md](proposal.md)). Page tables and outlines:
[page-list.md](page-list.md). Paths of pages are under `docs/modules/ROOT/pages/`.

## Context

F-DOC-005 is open ([inputs/recheck.md](inputs/recheck.md)); G2 and G8 have no owner.

## Decisions

### D-1

**Register** (DEC-2). `docs/pages-owed.toml`, one `[[page]]` table per page with four string keys:
`path` (under `pages/`, ends `.adoc`), `gap` (a G-id or `-`), `nav` (a `nav.adoc` section title),
`change` (an OpenSpec change id). First rows: [page-list.md#the-registers-first-rows-task-12](page-list.md#the-registers-first-rows-task-12).
Read with `tomllib` (`check_docs.py` runs as `python3 -I`, standard library only).

### D-2

**Rule** `check_pages_owed()` in `docs/tools/check_docs.py`, added to `main()`'s list. Per row:

| # | Fails when | Message (`FAIL` prefix by `main`) |
|---|---|---|
| 0 | a key missing or not a string, `path` not `.adoc`, `gap` not matching `^(G\d+\|-)$`, or a `path` twice | `docs/pages-owed.toml: page <n>: <what>` |
| 1 | no `openspec/changes/<change>/` and no `openspec/changes/archive/<YYYY-MM-DD>-<change>/` (exact match, regex `^\d{4}-\d{2}-\d{2}-<change>$`) | `docs/pages-owed.toml: <path> names no change <change>` |
| 2 | the change has no active folder, an archive folder, and `pages/<path>` is missing (an active folder wins over an archived one of the same id) | `<change> is archived but owes <path>` |
| 3 | `pages/<path>` exists, `nav.adoc` lists it (`check_nav`'s regex `xref:([\w./\-]+\.adoc)`), and one of its lines is not under the nearest preceding title line (regex `^\.(\S.*)$`, group 1 the title); a line before any title counts as section `(top)`; a page not in the nav is left to `check_nav` | `<path>: in nav under <found>, register says <nav>` |

A missing register file is one failure: `docs/pages-owed.toml: missing`.

### D-3

**Written rule** (DEC-1, DEC-6), new section `[#pages-owed]` of `develop/agents.adoc`, linked from
the epic-session bullet of "Where the work lands": a change an adopter will use lists its pages in
its proposal's *What Changes* and adds their register rows in its first stage's PR; the stage that
ships the feature ships its page; the stage checker reads the rows of that change; a row moves with
its page in the same PR. A question in `questions.adoc` points to the section.

### D-4

**Example** (DEC-3, DEC-5). `examples/first-api/pyproject.toml` gains, inside `[tool.rp-generate]`
after `# end::generate[]`, a region `tag::typescript` with `typescript = "web/src/generated"` and
`typescript-client = true` (B7 D-2). New `examples/first-api/web/`: `package.json` (pins as
`tests/client/package.json` of B7 for `openapi-fetch`, `openapi-typescript`, `typescript`; plus
`react`, `react-dom`, `vite`, `@vitejs/plugin-react`, `@types/react`, `@types/react-dom`; scripts
`gen` = `cd .. && uv run rp-openapi app:app --out web/openapi.json && cd web && openapi-typescript
openapi.json -o src/api/paths.ts` (B7 steps 2 and 3, from the project folder: `app.py` reads
relative paths), `typecheck` = `tsc --noEmit`, `dev` = `vite`), `package-lock.json`, `tsconfig.json`, `vite.config.ts`
(proxy `/api` to `http://127.0.0.1:8000`, prefix stripped), `index.html`, `src/main.tsx`, `src/api.ts`
(`createRpClient`, base `/api`, bearer from `import.meta.env.VITE_RP_TOKEN`), `src/Books.tsx`
(the books of the library path `import.meta.env.VITE_RP_LIBRARY`: list with `pages`, create with
`orThrow`). `check_docs.py` `code_files()` also skips `node_modules` (it walks `examples/`). `.gitignore` adds `web/node_modules/`,
`web/src/generated/`, `web/openapi.json`, `web/src/api/`.
`docs/tools/check_example.py` gains step `web`, after `generate and check`, only when
`web/package.json` exists: `npm ci`, `npm run gen`, `npm run typecheck` in `web/`, in both modes;
a failure shows the tail of stdout and stderr (`tsc` reports on stdout). `npm` is looked up
(`shutil.which`) before any step: absent, `check-example: web: npm not found`. The temporary copy
ignores `node_modules` beside `.venv`. CI jobs `example` and `example-release`
gain `actions/setup-node` (Node 22).

### D-5

**G2 page**, outline [page-list.md#outline-of-g2-tutorialsfirst-react-appadoc-task-23](page-list.md#outline-of-g2-tutorialsfirst-react-appadoc-task-23).
Every file shown by `include::`, shell lines literal (B15 D-20). No alias.

### D-6

**G8 page** (DEC-4), outline [page-list.md#outline-of-g8-architecturegenerate-and-configureadoc-task-24](page-list.md#outline-of-g8-architecturegenerate-and-configureadoc-task-24).
Rows read from `rdf_persistence_generation/steps.py` and B7's `rp-openapi` at writing time; no row
for an artefact not on `develop`.

## Approach

**Example 1, B7 archives.** `openspec archive typed-ts-client` moves the folder to
`archive/2027-01-10-typed-ts-client/`. Had task 2.4 been skipped, `make check-docs` on the archive
PR prints `FAIL typed-ts-client is archived but owes howto/typescript-client.adoc`; it cannot merge
without the page.

### Anti-patterns

| Do not | Instead | Why |
|---|---|---|
| register a page for a change not on `develop` | the change registers it in its own first stage | rule 1 fails on an unknown id |
| add a placeholder page to satisfy the rule | ship the page with the feature | an empty page is F-DOC-005 again |
| copy client code into the tutorial | `include::` the example by tag | copies drift; the typecheck covers only the example |

## Error matrix

| Failure | Detected by | Response | Fallback |
|---|---|---|---|
| change archived without its page | rule 2 | write the page, or move the row to the change that will (with a reason in its proposal) | none |
| row names a mistyped or cut change | rule 1 | fix the id, or reassign the row | delete the row with a line in the PR body |
| page under another nav section | rule 3 | move the xref or the row's `nav` | none |
| page renamed in delivery | rule 2 at archive | the row moves in the same PR (D-3) | none |
| a nav section renamed by a later docs change | rule 3 on that PR | the PR updates the rows' `nav` | none |
| an owning plan (B6, B7, B8, B10) puts its page elsewhere in the nav | rule 3 on its PR | its lead follows the row, or moves the row with a reason | none |
| client API change breaks the tutorial | `web` step, PR job `example` | fix example and page together | revert |
| pinned release lacks `typescript-client` | nightly `example-release` fails at `generate` | stage 2 waits for the release holding B7 (tasks.md § 2) | none |
| npm registry down | `npm ci` in `web` | re-run the job | none |
| a stage-2 prerequisite late (B7 or B10 stage 3) | the lead at stage start | ship the ready page alone; the other in a stage 3 | none |

## Risks / Trade-offs

| Id | Risk | Likely, impact | Response |
|---|---|---|---|
| RISK-1 | B15 stage 4 and B16 edit `check_docs.py` and its tests at the same time | likely, low | stage 1 after B15 merges; rebase on B16 |
| RISK-2 | a code EPIC archived before stage 1 lands without its page | possible, low | stage 1 fails at once, naming it; the lead writes the page or files a todo |
| RISK-3 | B7's client API differs from what D-4 names | possible, medium | task 2.0 re-reads B7's merged D-3 |
| RISK-4 | the rule fires late (at archive, not per stage) | certain, low | accepted; the checker reads rows per stage |
| RISK-5 | Node slows the example job | likely, low | accepted |

## Tests

Tier `unit`, `tests/unit/tooling/`.

| Id | Test | Proves |
|---|---|---|
| T1 | `test_check_docs.py`: one parametrised table, rules 0 to 3, each a passing and a failing row, plus `2026-01-01-ab` not matching change `b` | spec "cannot be archived without its pages" |
| T2 | `test_check_example.py`: `web` runs its three commands when `web/package.json` exists, is skipped when not, fails naming `npm not found` | spec "typechecks" |
| M1, M2 | [features/docs_client_side_manual.feature](features/docs_client_side_manual.feature) | cold read of G2, G8 table against the steps |

## Open Questions

None: B17-Q1 to B17-Q5 answered (a) by the developer, 2026-12-05 ([inputs/qa.md](inputs/qa.md)).

## Delivery decisions

- **DD-1 (stage 1, the lead).** The builder of 1.1 writes T1's rows in
  `tests/audit/scenario-map.csv`, since the brief checklist (`develop/agents.adoc#brief`) puts a
  new test's row in the task that adds it and `make check-all` runs the strict `make check-map`;
  task 1.5 is the lead's check of those rows.
- **DD-2 (stage 1, the lead).** The builder of 1.1 wrote `check_pages_owed` before T1, so the red
  run with `AttributeError` was not seen. Accepted without a re-run: every T1 case asserts the
  exact list of failures, nine of the fifteen expect a named failure, and a missing function fails
  all of them; the stage checker reads T1 against D-2.
- **DD-3 (stage 1, the lead, task 1.5).** The scenario map holds one row per test id, and T1 is
  one parametrised test serving the requirement's four scenarios, so T1 has one `requirement` row
  whose evidence names the four scenarios, not four rows (`make check-map` green). *Amended in
  stage 2 (task 2.6):* the map holds several rows per test id (T2 has two), and
  `make check-map CHANGE=docs-client-side` needs a `scenario` row per ADDED scenario, which the plain
  `make check-map` of `check-all` does not ask; it failed on T1's four scenarios. The map is
  generated from the tests' `spec` markers, so T1 now carries one scenario marker per scenario
  beside its requirement marker, and `make scenario-map` writes the four rows.
- **DD-4 (stage 1 reconciliation, the lead, P-0004).** The requirement's last sentence is narrowed
  to what D-2 already set and the code does: a failure names its row or page, and a failure about a
  change names the change. Rule 0 names the row (`page <n>`), rule 3 the page and both sections;
  rules 1 and 2 name page and change. The four scenarios, signed off in 0.2, are unchanged.
- **DD-5 (stage 2, task 2.0, the lead, RISK-3).** Re-read against B7's archived D-2 to D-4
  (`archive/2026-12-07-typed-ts-client`), its shipped `howto/typescript-client.adoc`, and B10's
  "What B7 and B11 receive" table. One drift: `rp_client.ts` imports `Problem` from `./rp_service`,
  so D-4's `tag::typescript` region holds three keys: `typescript`, `toolkit-typescript = true`,
  `typescript-client = true`, as B7's how-to shows the entry. (Amended after M2: with one entry
  that writes TypeScript, `rp_service.ts` is written without `toolkit-typescript` too,
  `steps.py:262`, `extensions/typescript.py:549`; the key is redundant there and kept to match the
  how-to.) Consequences B7 ships and
  D-4 did not spell out: `rp_client.ts` is imported by path (`index.ts` does not export it);
  `createRpClient`'s `token` is a function (`() => import.meta.env.VITE_RP_TOKEN`); relative imports
  carry the `.js` suffix and `tsconfig.json` uses `moduleResolution` `Bundler` (plus `jsx`
  `react-jsx` and `src/**/*.tsx` for the React files). No drift: `createRpClient`, `pages`,
  `orThrow` as D-4 names them; pins `openapi-fetch` 0.17.0, `openapi-typescript` 7.13.0,
  `typescript` 5.9.3 (`tests/client/package.json`); `rp-openapi <module>:<attribute> --out <file>`,
  and `app.py` builds over fakes, so `app:app` imports without stores. D-6's rows match B10's table
  (shapes with form hints, `<root>.roles.yaml`, `workflows/<name>.workflow.yaml`, context and
  frames, TypeScript types) plus B7's `rp_client.ts` and the OpenAPI document.
- **DD-6 (stage 2, the lead).** D-4's `node_modules` skip in `check_docs.py` `code_files()` is
  already on `develop` (`NODE_DIR`, commit `d3ba1c931`, which skips it for the test fixtures).
  Task 2.1 changes no code there; it adds TC-2.1-6's `examples/x/web/` rows to the existing table of
  `test_check_docs.py`. Task 2.4 (docs only, no symbol) starts before the stage's reindex slot,
  since it reads no impact line and shares no file with 2.1 (P-0024).
- **DD-7 (stage 2, task 2.4, the lead).** D-6's table has one row per file a step of `steps.py`
  or `rp-openapi` writes, and some are on neither side of AGENTS.md principle 2, which sorts the
  model's contracts and behaviour: `schema.lock.json` and `rp-manifest.json` (records),
  `*.mmd` and the generated `.adoc` (documentation). Their Side reads "neither: a record" or
  "neither: documentation", which the page defines. The OpenAPI document is `contract (code)`:
  nothing reads it at start-up, and its one reader, `openapi-typescript`, turns it into the path
  types the compiler reads. The page also has rows D-6 did not list: `openapi-components.json`,
  `rp_react/` (B11 on `develop`) and the four records and documentation files.
- **DD-8 (stage 2, task 2.2, the lead).** Task 2.2's Accept says a `Books.tsx` edit "that sends a
  field the model lacks" fails at `typecheck`. It does not: TypeScript applies no excess-property
  check to the `body` of `api.POST(...)` through openapi-fetch's generic init type (external
  behaviour, not our client), so `body: { label, isbn: "x" }` passes. A wrong-typed field fails
  (`body: { label, authors: "x" }` → `TS2322: Type 'string' is not assignable to type 'string[]'`),
  as does a missing required one; that is the check accepted. The `web` step therefore catches a
  field whose type changes or that becomes required, not a field the model drops from a body the
  example still sends: the tutorial (2.3) claims no more. `howto/typescript-client.adoc` claims
  only "a body of the wrong type", which holds.
- **DD-9 (stage 2, task 2.3, the lead).** Three departures from page-list.md's G2 outline,
  accepted: (1) `VITE_RP_LIBRARY` takes the library's bare id (`LIBRARY_ID=${LIBRARY##*/}`), since
  `$LIBRARY` is `/libraries/<id>` and `Books.tsx` puts the value into the path parameter `{t}`;
  (2) the reader runs `npm install`, not `npm ci`, having no lock file (the example's check keeps
  `npm ci`); (3) `vite.config.ts` is included whole (`tags=**`), since `[tag=proxy]` alone leaves
  out the React plugin lines the reader needs.
- **DD-10 (stage 2, the lead, P-0024).** The coordinator's merge queue puts this stage sixth, and
  P-0050 holds the full gates until the rebase. The L2+L3 review runs on the built stage before the
  rebase, reading the builders' task-gate results and `evidence/cold-read.md` as the gate report;
  `make check-all` runs once after the rebase, its report goes into the PR body, and the checker
  reads it.
- **DD-11 (stage 2, task 2.6, the lead).** After the rebase onto `develop` (React layer stage 3
  #1003, B8 #993, FGA #994, the MCP read tools), each page claim was re-checked against the code.
  G2 held (46 claims); G8 had nine stale claims, fixed in this stage: the typed client and the React
  layer are shipped, the layer's forms read the shapes, context and workflows through the service's
  routes, roles and workflows are generated from the schema's `rp_policy` and `rp_workflows`
  annotations (still not in a W3C form), and four reader cells named the wrong function. G2's
  "Where next" links the React layer's how-to; the page's rewrite stays with B11 (DEC-5). The
  post-rebase L2+L3 pass found `develop/testing.adoc` and `develop/index.adoc` silent on the `web`
  step (two Warnings, fixed). The typed-client fix (W9-1) makes no claim of either page false.
  After the second rebase onto `a35b9ce68` (#1026, the merged W9-1; #1005), a read-only re-check of
  the tutorial, the example's `web/src` and G8's client rows against #1026 (the `pages` and
  `fields` overloads, `offsetPages`, `ApiError.body`, `MemberPage`, optional fields as `T`) found
  no false claim in 14 items; `make check-all`'s web type check confirms the example. That
  `check-all` stopped at `check-map`: #1005 added an S4 test marker without its map row, so this
  stage adds the row (`make scenario-map`).
- **Stage 2 review after the rebase (L2+L3, one pass): `critical=0 warning=3 suggestion=1`**: the
  T1 map gap (DD-3's amendment) and the two develop pages, fixed; the Suggestion is W1 below.
- **Stage 2 review (L2+L3, one pass, before the rebase per DD-10): no Critical; one Warning and
  six Suggestions under the floor**, not fixed in this stage:
  - W1: two T2 tests (the missing npm, the copy without `node_modules`) are `scenario` rows of "the
    client changes under the tutorial" but prove requirement clauses; they would be `requirement`
    rows.
  - S6: the `ci` and `gen` failure cases repeat the stderr path and do not assert that later npm
    commands are skipped.
  - S7: the case "no web, release mode" repeats "no web, path mode" (the skip is in `run_steps`).
  - S8: `check_example.py`'s module docstring does not say the `web` step also shows stdout; and
    `StepError.stderr` now carries stdout too (an L4 naming point).
  - S9: the tutorial says `toolkit-typescript` "also writes the toolkit's own types", which with one
    entry holds without the key (DD-5's amendment, G8's row).
  - S10: the tutorial's final tree leaves out `package-lock.json` and `node_modules/`.
  - S11: `web/tsconfig.json` `include` leaves `vite.config.ts` untypechecked.
- **Stage 1 review (L2+L3, one pass): no Critical, no Warning; five Suggestions under the floor**,
  not fixed in this stage:
  - S1: the requirement says each failure names the page and the change; rules 0 and 3 name only
    the page (D-2 sets those messages; the scenarios hold). Settled by DD-4.
  - S2: a register that does not parse ends `make check-docs` in a traceback, not a `FAIL` line.
  - S3: T1's "gap dash" case repeats a class every default row already holds.
  - S4: T1 picks the planted page's name from the register text; a `page_name` column would say it.
  - S5: rule 3 repeats `check_nav`'s xref regex instead of sharing one constant; and
    `check_pages_owed` could extract the change state.
