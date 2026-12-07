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
run 3, 2026-12-06, 8.83/10, pass under R-0005 (fresh reviewer, after the re-check's DD-1 to DD-3;
§ Re-check and re-score)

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

Signed off by the developer, 2026-12-06 (tasks.md 0.2): the 15 scenarios of
`specs/rp-typescript-client/spec.md` (12) and `specs/rp-generation/spec.md` (3), presented in four
groups (typed calls and type agreement; the document and the generator; versions, refusals and
paging, with DD-2's rule that an offset-paged listing does not compile in `pages`; the B6 families,
with DD-3's test-only configuration), each accepted as written. The scenario "an offset-paged
listing does not compile in `pages`" was added after the sign-off as the scenario of that rule,
which the developer read and accepted in the third group (re-score gap G7).

## Re-check and re-score, 2026-12-06

The PLAN was re-read against `develop` at `0c742fcb0` (B3, B4, B5, B10, split-the-themes stage 1,
0.35.0 merged; B6 stage 1 and search stage 1 on branches) by a read-only reviewer; its
decision-level findings were checked in the code by the lead and folded in as
[DD-1 to DD-4](../design.md#delivery-decisions). DD-1 (stage 1 no longer waits for B6 stage 3) is
the owner's answer of 2026-12-06. Three revisions changed a decision (DD-1, DD-2, DD-3), so a fresh
read-only reviewer re-scored the PLAN, given the PLAN files, `specs/` and `inputs/qa.md` only.

run 3, 2026-12-06, 8.83/10, pass under R-0005 (fresh reviewer); no blocker; its gaps folded in once,
each checked in the code first; no re-run

| Criterion | Weight | Run 3 |
|---|---|---|
| Actionability | 0.25 | 9.0 |
| Specificity | 0.20 | 9.0 |
| Consistency | 0.15 | 8.5 |
| Structure | 0.15 | 9.5 |
| Disambiguation | 0.15 | 8.5 |
| Reference clarity | 0.10 | 8.0 |

Checklist: fail on 2 (current), 10 (test cases placed), 12 (deep links), each minor; pass on the
other ten. Minimums for MEDIUM met: 10 anti-patterns, 24 error rows, 3 worked examples.

| # | Severity | Gap (checked) | Fold-in |
|---|---|---|---|
| G1 | major | DD-2's `next_offset?: never` holds (golden `Page` has no `next_offset`; `SearchPage`'s is an optional integer), but no positive TC proves `pages` infers `T` over the golden's `allOf` listing pages, and no TC backs the no-`items` refusal | TC-1.4-12 (books listing compiles, yields `BookSummary[]`), TC-1.4-13 (`CollectionPage` refused); D-3 names every refused page and `LookupPage` |
| G2 | major | DD-3's assignable workflow had no stated way to bind to a toy class | checked: the toy imports `rp_workflow` (`library.yaml:43`); `tests/unit/collaboration/assignees_world.py:146-164` builds the review workflow with `assignable: true` and loads it through `workflows=`; D-7 and TC-2.3-2 cite it; the comment role renamed `commenter` (not `tests/toy.py:71`'s `ASSIGNED_REVIEWER`) |
| G3 | minor | `Makefile:230`, `test_lanes.py:43-53`/`:609` stale | `Makefile:241-246`; `QUEUED_LANES` `:558`, its test `:593` |
| G4 | minor | DEC-9 silent on search; RISK-10 out of order | DEC-9 names offset-paged listings and search; RISK-10 after RISK-9 |
| G5 | minor | `handover.md` dangling; tasks 0.3, 1.6, 2.0, 2.5 without design anchors | `handover.md` written; anchors added |
| G6 | minor | `:page-checked:`/`:page-quadrant:` and `openspec validate` not in tasks | 1.4, 2.4, 1.6, 2.5 |
| G7 | minor | the "Listings" refusal had no scenario; TC-2.3-5/-6 order | scenario added; rows reordered |

Not run by the reviewer: `tsc` on the `pages` type (G1 rests on reading; TC-1.4-11 to -13 run it in
stage 1). The reviewer also flagged task 1.4's size: an open issue in tasks.md, for the stage-1
lead to split.
