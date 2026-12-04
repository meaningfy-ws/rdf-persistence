# Clarity gate of typed-ts-client

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`, appetite MEDIUM. Acceptance at 8.8 or above (R-0005). At most
two runs; run 2 reads only the gaps run 1 listed.

Run 1 was a fresh read-only reviewer (P-0006: an attack on the PLAN against the code at
`e9d227672` and the B6 and B10 plans, then the gate). Run 2 was the planner, on run 1's gaps only,
each checked in the code (or in openapi-fetch 0.17.0's source and a scratch spike) before the
fold-in.

run 1, 2026-12-04, 8.2/10, fail (fresh reviewer)
run 2, 2026-12-04, 8.9/10, pass (planner; R-0005)
fresh reviewer (lead's), 2026-12-04, 8.8/10, pass under R-0005, no blocker; its 5 items, 4 minor
items and 1 false claim folded in once (below), each checked in the code first; no re-gate

## Scores

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 8.5 | 9 |
| Specificity | 0.20 | 8.5 | 9 |
| Consistency | 0.15 | 7.5 | 8.5 |
| Structure | 0.15 | 9 | 9 |
| Disambiguation | 0.15 | 7 | 9 |
| Reference clarity | 0.10 | 8 | 8.5 |
| **Weighted** | | **8.2** | **8.9** |

Minimums for MEDIUM met in run 1: 9 anti-pattern rows (10 in run 2), 22 error-matrix rows, 3 worked
examples. Run 1 failed checklist items 2, 3, 5 and 12; all 13 pass in run 2. Consistency stays at
8.5: stage 2 rests on B6's upload and dump documents and B3's lane names, which exist as plans only;
task 2.0 re-reads them and RISK-4 and RISK-8 say what happens if they differ. Reference clarity stays
at 8.5: D-6's files cite B6's design for the routes rather than the merged document, which does not
exist yet. Five decisions rested on Q-B7-1 to Q-B7-5, scored as assumed at option (a);
the developer answered (a) to each on 2026-12-04 (inputs/qa.md), so the score stands unchanged.

## Gaps of run 1 (the attack), folded in once

| # | Severity | Gap (checked) | Fold-in |
|---|---|---|---|
| G1 | blocker | two existing tests break when the toy sets the key: `test_generated_artefacts.py:158-161` (bare `tsc` over every fresh `*.ts`) and `test_typescript_toolkit_owner.py:189-195` (`render()` against every committed `*.ts`) | both in "Tests moved or rewritten", each leaving out `rp_client.ts` with its reason; the no-test-loses-an-assertion claim narrowed |
| G2 | blocker | the run lane emitted to `temp/` (no `"type": "module"`, no `node_modules` above) and `paths` does not rewrite emitted imports | D-7: one `tsconfig.json`, `Bundler` resolution, `rootDir` `..`, `outDir` `tests/client/out/`; value imports limited to `openapi-fetch`; `.js` suffixes in tests; proved by spike 2 (inputs/recheck.md); a fallback named |
| G3 | major | `tests/integration/client/` had no marker row (`tests/conftest.py:90-108`), so stage 1's conformance test ran in no lane | D-7: a row with a `client` marker; `test-containers` deselects it; `test-client` and the CI job `client` move to stage 1 (1.4, 1.5); `testing.adoc` updated |
| G4 | major | `upload` and `bytesBody` typed `body: never` with no runtime value; openapi-fetch serializes only a defined body and defaults `Content-Type` to JSON (`index.mjs:50`, `:59-68`) | D-3: the body values and the `Content-Type` header stated, with the source lines |
| G5 | major | a `--typescript-client` flag would be a value option (`cli.py:31-33`); the precedent has none | D-2: no `cli_flag` |
| G6 | major | the type lane's module layout was unproved on a file under `tests/fixtures/` | spike 2; TC-1.4-1 is the first red check and names the fallback |
| G7 | minor | the error matrix named `GenerationConfigError`; the code is `ConfigError` | corrected |
| G8 | minor | RISK-6 relied on a header version D-3 rules out | RISK-6 rewritten: the CI line and the upgrade note |
| G9 | minor | two thresholds cited | task 0.1 names R-0005 as the developer's standing rule |
| G10 | minor | `ToyService.bearer` returns the header, not the token (`tests/toy_service.py:294-296`) | D-7: the fixture strips `Bearer ` |
| G11 | minor | `npm ci` on every `check-quality` | D-7: `client-deps` a file target on the lock; TC-1.4-9 |
| G12 | minor | 1.5 wired a target before 1.4 defined it | waves and roadmap: 1.4 then 1.5 |
| G13 | unverified | fakes bound to another event loop than uvicorn's | D-7: the service is built inside the server's thread; RISK-7 |

## The lead's fresh reviewer (8.8), folded in once

| # | Item (checked) | Fold-in |
|---|---|---|
| F1 | `test-client` escaped the quarantine rule (`test_lanes.py:1`, rule 14; `LANES` `:19-33`) and the queue rule (PD-2; `QUEUED_LANES` `:252`) | D-7: recipe `TEST_QUEUE_LABEL=$@ $(PYTEST) … -m "client $(NOT_QUARANTINE)"`; `test-client` in `LANES` and `QUEUED_LANES`; TC-1.4-10 |
| F2 | D-5's import and name set were loose | D-5: `import type * as G` from the toy's `index.js`; names only from the files `index.ts` re-exports (it re-exports no `values/` file); lines sorted; TC-1.4-3 |
| F3 | `pages` cannot page `ThreadPage` (`comments`) or `AssignmentPage` (`assignments`), offset-paged (split-the-api-kit D-8) | D-3: `pages` limited to cursor-paged `items` listings, the others read with `limit`/`offset`; an error-matrix row (compile error); the spec requirement says so |
| F4 | the content replace (`PUT {member}/content`, split-the-api-kit D-7) had no helper or test | D-3: `upload`'s `document` optional; task 2.0 reads the replace's body; D-6 `files.test.ts`; TC-2.3-6 (replace with `If-Match`, then stale 409); an error-matrix row |
| F5 | no assignees scenario in "Files, threads, assignees and dumps…" | spec: "assignees set through the client" |
| m1 | `architecture/generation.adoc:448-462` lists today's four refusals | D-8: it gains D-2's three |
| m2 | TC-1.2-1 said "the ten names" | it names them |
| m3 | `test_ext_typescript.py:36-37` not covered by "Tests moved" | a row: it still passes, since it runs the step on the toy target and the committed tree will hold `rp_client.ts` (`golden.py:142-151`) |
| m4 | `tasks.md:1` did not link its inputs | links to `inputs/qa.md` and `evidence/clarity-gate.md` |
| X1 | false claim: § Context said the golden passes openapi-typescript in CI; `make typecheck-openapi-ts` dumps the document live (`Makefile:230`) | § Context corrected: `typecheck-client` is the first check on the golden |

## Accepted below 9

R-0005 (the developer's standing rule) accepts 8.8: run 2 at 8.9 and the lead's fresh reviewer at
8.8 both meet it; no gap was accepted unfixed.

## Scenario sign-off

Pending: the developer signs off the scenarios of `specs/rp-typescript-client/spec.md` and
`specs/rp-generation/spec.md` (tasks.md 0.2); the answers to Q-B7-1 to Q-B7-5 are in.
