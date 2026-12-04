# Clarity gate of split-the-api-kit

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`, appetite LARGE. Acceptance at 8.8 or above (R-0005). At most
two runs; run 2 reads only the gaps run 1 listed.

Run 1 was a fresh read-only reviewer (P-0006: an attack on the PLAN against the code at
`532a41fe7`, then the gate). Run 2 was the planner, on run 1's gaps only, each checked in the code
before the fold-in.

run 1, 2026-12-04, 7.6/10, fail
run 2, 2026-12-04, 8.9/10, pass (planner)
fresh reviewer (lead's), 2026-12-04, 8.75/10, fail; its 3 blockers, 5 gaps and 1 false claim
folded in once (below), each checked in the code first
run 3, 2026-12-04, 9.25/10, pass (fresh reviewer, lead's re-score); its six non-blocking gaps
folded in (below)

## Scores

| Criterion | Weight | Run 1 | Run 2 |
|---|---|---|---|
| Actionability | 0.25 | 7.5 | 9 |
| Specificity | 0.20 | 8 | 9 |
| Consistency | 0.15 | 6.5 | 8.5 |
| Structure | 0.15 | 9 | 9 |
| Disambiguation | 0.15 | 7 | 9 |
| Reference clarity | 0.10 | 7.5 | 8.5 |
| **Weighted** | | **7.6** | **8.9** |

Minimums for LARGE met in run 1: 9 anti-pattern rows, 22 error-matrix rows (27 in run 2), 3 worked
examples. Run 1 failed checklist items 1, 3, 4, 5 and 12; all 13 pass in run 2. Consistency stays at
8.5: the module sizes of D-1 to D-3 are estimates and B5 moves line numbers first; the named
fallbacks and each stage's re-read decide what happens when one is wrong. Reference clarity stays
at 8.5: several close tasks link the D-n they apply only through the stage preamble.

## Gaps of run 1 (the attack), folded in once

| # | Severity | Gap (checked in the code) | Fold-in |
|---|---|---|---|
| G1 | blocker | the upload cannot set `file_key` through `Aggregates.create` (`documents.py:306` refuses internal slots); write transformers do not apply to a service-written class (`kit.py:345`) | D-9 steps 2 and 4: parse, add the computed triples, validate, form, write in a checked session; no transformer; `Aggregates` unchanged |
| G2 | blocker | DEC-2 said `DocumentApi` and `build_router` stay; D-3 moves them | DEC-2 lists what stays and what moves |
| G3 | major | `replies_to` naming no comment is `NotFound` (`discussion.py:207`) | 404 in D-7's matrix, TC-4.2e, the spec |
| G4 | major | `dump_tenant`, `restore_tenant` are `async`; they cannot run in a thread | D-10: awaited with a spooled buffer; RISK-11 and a todo for the disk spill |
| G5 | major | `wire()` needed `self._publish` (`kit.py:317`) | D-2: `KitEvents` built first, `on_commit=self._events.publish`; `_publish` goes |
| G6 | major | `PlainBodies` and `Renderer` needed each other (`expand_iri`, `_named_class`, `_tagged`, `_bound`) | D-1: the four to `document_classes`; D-4: `document-parts` a strict chain |
| G7 | major | `service.py` at its ceiling, 315 | D-11, task 4.1: its shadowed-route check moves to `route_assembly.py` |
| G8 | major | comment routes mounted without `rp_discussion`; `UnknownRole`, `InvalidIri` rows missing | D-7 mount conditions; four error rows; TC-4.2h, TC-4.2i |
| G9 | major | `comment` returns an IRI, `assign` a version | D-7: the read after each call named |
| G10 | major | no tenant-create rule today (`router.py:654-662`) | B1's `tenant_creator_roles` named; B1 added to stage 1's dependencies |
| G11 | major | the evidence file was missing | this file; R-0005 (8.8) is the developer's rule in force |
| G12 | major | router parts' import direction unstated; `_version_reader`, `_operation_marker` shared | D-3: both in `router.py`; D-4: `route-parts`, `openapi-parts`; D-5 checks the ignored edges |
| G13 | minor | `test_member_query.py:5` missing in D-6 | row added |
| G14 | minor | hedges on B5's SHACL move and on the toy file class | stated as facts (D-1, D-6, task 5.2) |
| G15 | minor | no-gos contradicted tasks 3.5 and 4.2 | DEC-3's named exception (3.5); 4.2's rewrite dropped (F9 below) |
| G16 | minor | `install_openapi` range; `_CASCADE_NOTE`, `_OPERATION_PARTS` unlisted; `test_changed.py` row unneeded; `dataset_of` kept as a re-export | fixed; `dataset_of` imported from `jsonld` (D-6) |
| G17 | minor | close tasks without D-n anchors | tasks 1.5, 4.4 anchored; the rest follow the stage preamble (accepted, see Reference clarity) |

No gap accepted as a `DEC-`. The coordinator's note (B10's allowed-import list, `documents.py`'s
ceiling now 979) is folded in as RISK-10, task 1.5 and D-6.

## Fresh reviewer (lead's), 2026-12-04: 8.75/10, fail

| # | Kind | Finding (verified) | Fold-in |
|---|---|---|---|
| F1 | blocker | `remove_with_files` checks no class (`kit.py:715-718`); the file routes did not call `_require_stored` (`router.py:501`) or pass `readable=` | D-7: all three member routes check the class, `DELETE` as the generic `remove` (`router.py:599-632`); spec scenario; TC-5.2l, TC-5.2o |
| F2 | blocker | downloads lacked `nosniff`, RFC 6266 encoding, a control-character check | D-7, D-9 step 1; spec; TC-5.2m, TC-5.2n |
| F3 | blocker | "422 not a wired store" had no source: `StoreNotWired` is `INTERNAL_ERROR` (`problems.py:145`) and its message lists the stores (`kit.py:687-689`) | D-10: `require_wired_store` against `kit.tenancy.stores()`, `InvalidBody`, before anything; DEC-14; TC-5.1b, TC-5.3e |
| F4 | gap | `limited_body` would hold the restore body in memory, up to 1 GiB | D-10: counted copy of `request.stream()` into a spooled buffer; RISK-11 extended; TC-5.3d |
| F5 | gap | DEC-8's `python-multipart` premise weak | the standard library's `email` parser, verified by the planner (binary part byte-exact, UTF-8 name); no dependency; DEC-8, D-9, RISK-6 rewritten; qa.md note |
| F6 | gap | B1's `require_tenant_creator` unplaced; the restore gate unnamed | D-2: `kit_access.py` holds it and `require_tenant_restorer`; D-7: `Gate.tenant_restore()` |
| F7 | gap | D-3 said one rename, D-2 had three more | D-3: both groups named |
| F8 | gap | task 5.2 hedged on the toy schema | the toy's `Scan` exists (`tests/fixtures/library/scans.yaml:23-29`): no schema edit, no `make generate` |
| F9 | false claim | `test_comment_routes_adversarial.py:58-62` checks only `rp-comments` paths | DEC-3's second exception and the rewrite dropped; the test stays unchanged |
| D | developer | Q-B6-9: restore needs its own role | DEC-15, D-7, D-8, error matrix, RISK-12, two spec scenarios, TC-5.1e, TC-5.3c |

## Run 3 (fresh re-score), 2026-12-04: 9.25/10, pass

| # | Gap | Fold-in |
|---|---|---|
| R1 | the face test's list lacked `ServiceKit.require_tenant_restorer` | D-5 (task 5.1) |
| R2 | parser defects not refused | D-9 step 1: any `defects` is 422 (`CloseBoundaryNotFoundDefect` verified by the planner); TC-5.2k |
| R3 | TC-5.2a did not stress line endings | random bytes with lone `\r`, lone `\n`, ending in `\r\n`; SHA-256 equal (round trip verified by the planner) |
| R4 | RISK-5 understated upload memory | about three times `max_file_bytes` per upload, stated |
| R5 | two sources for the file name rule | D-9 step 1 is the one source; step 3 cites it; `checked_blob_key` checks the minted key only |
| R6 | a restorer who is not a creator | one accepted line under DEC-15 |

The developer signs off the scenarios of `specs/` before stage 4 (task 0.2), with the answers to
Q-B6-1 to Q-B6-9 and Q-25.
