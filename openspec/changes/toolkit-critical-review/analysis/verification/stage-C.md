# Verification, stage C

Task 4.7, verifier V3 (D-12, DEC-11). V3 wrote none of the documents checked here. Pin
`1431881bb`; reads were made in the worktree at `f8b1e3fa2`, whose code and tests equal the pin.
CI runs were opened with `gh run view`. Scratch is in `temp/V3/` (`v3_s1.py`, read-only).

How the check succeeds or fails (R-0003): each sampled finding gets a verdict from its own
evidence, re-read at the pin. A verdict says whether the evidence supports the claim, not only
whether it exists. A document is accepted with at most one `wrong` and no `unverifiable`
(README "Verification").

## 1. `p7-maintainability-tests.md` (M6)

### Sample method

- 21 findings (F-P7-001 to 021). None is `critical`. Three are `high` (001, 015, 016), all
  taken. The other seven come from the 16 `medium` and `low` findings (003 to 014, 017 to 020),
  drawn in `python3` with `random.seed(47); random.sample(pool, 7)`: 004, 008, 009, 010, 011,
  012, 014. The `info` findings (002, 021) are not in the pool.
- In addition, as the brief asks, the headline estimate of S1 ("30 to 53 % off unit serial time"),
  re-derived from `.test_durations` and `temp/M6/analyse2.py`.

### Findings

| Id | Severity | Verdict | What I re-read | Correct reading |
|---|---|---|---|---|
| F-P7-001 | high | **wrong** | `tests/unit/api/conftest.py:21-36` (function-scoped `service`, `client`, `scene`): right. Re-ran the grep (93 files, same as `temp/M6/service_files.txt`) and recomputed with my own script: 66 files, 2,119 of 7,601 ids, 1,920.0 of 2,828.7 s (67.9 %), 0.906 s against 0.166 s per id. All reproduce. `develop/index.adoc:134`: one build 1.15 s with its own key, 0.53 s with the per-worker key; `tests/toy_service.py:74-76` shows the per-worker key is in use, so 0.53 s is today's cost. Of the 51 `tests/unit/api` files added wholesale, 21 do not match the grep, and 20 of them (107 s) take no `client`, `service` or `scene` fixture; `test_documents.py` (38 s) builds a module-scoped `Documents` and no service (`:87-97`). 8 files in the set have module- or class-scoped fixtures | The 66 files hold 68 % of recorded unit time, but the 68 % is the time of every test in those files, not of the service build. Several of the files build no service per test. At the cited build cost (0.53 s), the builds account for at most about 1,120 s (40 %) even if every one of the 2,119 ids built once. The direction holds: tests that build a service dominate unit time |
| F-P7-004 | low | confirmed | Re-derived from `tests/audit/scenario-map.csv`: 106 scenarios at integration or e2e, 89 of them also at unit, 102 container tests in those 89; `temp/M6/overlap_container_unit.csv` has 89 rows. `develop/index.adoc:151-152`: 389 tests, 3 min 34 s. Conformance suites: F-P1A-026 (`testkit/store_conformance.py` and the other suites) | - |
| F-P7-008 | low | **wrong** | `temp/M6/analyse.py:22-29` and `analysis.out:1-7`; my own recount: 5,180 mapped unit functions, 1,435 without a duration entry (M6: 1,438, with the class segment kept). `git log` of `.test_durations`: `6ae9c6432`, 2026-11-22. `Makefile:279-280` (manual `make test-durations`). Of the 126 mapped unit files with no entry at all, 116 were added after 2026-11-22 (`git log --diff-filter=A`) | The 1,438 functions are spread over 211 files (`analysis.out:3`); 126 is the number of mapped files with no entry at all. The staleness claim stands, and the add dates support it. Not every gap is staleness: the record holds `unit and not slow` only (`Makefile:280`), so a slow unit test never gets an entry |
| F-P7-009 | low | confirmed | `.test_durations` recomputed: 423 ids of 2 s or more, 1,674.8 s, 59.2 %. `Makefile:280` (`-m "unit and not slow …"`); `develop/testing.adoc:98-99` ("run alone") | - |
| F-P7-010 | medium | confirmed | `temp/M6/fail_46978161565.log:518,558,561,564,587-588` and `fail_47017650365.log:520,579-580`: the `FAILED … Timeout (>120.0s)` lines, `1 failed, 2707 passed, 1 xfailed in 1682.44s` / `1666.55s`, the stack `test_lock_step.py:495` → `typescript.py:136` (`_scalar`, `is_lang_range`) → `schema_structure.py:192` → `SchemaView.__hash__`. `gh run view`: heads `5b76e1ffc` (`develop`) and `87d9f2f41` (`main`), both failures; `46870852396` success at `dbf64088e`, the last green nightly (`gh run list`). `tests/generator/unit/test_lock_step.py:477-496`: `run` once and `passes` three times, so four CLI runs. `git merge-base --is-ancestor 242b2ff1a dbf64088e`: true; `git diff dbf64088e 5b76e1ffc -- test_lock_step.py`: no change | - |
| F-P7-011 | medium | **wrong** | `develop/index.adoc:145-146` (2026-11-25: lanes 3 min 48 s, 45 s, 1 min 46 s on 17 workers; feature 99 tests, generator 1,780). `gh run view 46870852396`: generator job 11:24:17 to 11:51:32 (27.2 min), `2680 passed, 1 xfailed in 1599.26s`. `gh run view 47197226926`: feature job 16.8 min, `361 passed in 973.32s`. `fail_46978161565.log:474-475`: two `bringing up nodes...` lines. `Makefile:81`: CI runs `-n auto`, and no log line states the worker count | Test counts differ between the two sides: the feature tier ran 361 tests on CI against 99 locally, and the generator tier 2,680 against 1,780. So "not by the test count" does not hold. Per test, CI is still about 6× slower for the feature tier (2.7 s against 0.45 s) and about 10× for the generator tier, which fits fewer workers. Both factors count, and sharding (S2) is still the lever. The two log lines do not show a worker count |
| F-P7-012 | medium | confirmed | `rdf_persistence/__init__.py:251` `_LAZY_MODULES = {`, `:346` `__all__ = [`; `tests/unit/package/test_public_api.py:11` `INDEXED_NAMES = [`, `:100-107` (the two parametrised tests); `.test_durations`: 151 and 77 cases; `git log --follow` on `__init__.py`: 84 commits | - |
| F-P7-014 | low (merged) | confirmed | `develop/testing.adoc:104-108` ("It leaves the slow tests out too", about the nightly); `:34-35` (the generator lane runs `slow` tests); `Makefile:287-289` (`-m "(unit or feature or integration) …"`, no `not slow`); `tests/generator/unit/test_lock_step.py:477` `@pytest.mark.slow` | - |
| F-P7-015 | high | confirmed | `wc -l` `session.py` 2,235; `git log --follow` 104 commits; F-P0-001 (CC 334, 119 functions), F-P1A-001 (six concerns, `Session` and `Transaction`), F-P1A-023 (three write paths) rows in P0 and P1; `.test_durations`: `tests/unit/persistence` 830 ids, 136.7 s | - |
| F-P7-016 | high | confirmed | `wc -l`: `kit.py` 1,002, `documents.py` 949, `router.py` 1,172, `openapi.py` 980; F-P0-002, F-P1B-001, F-P1B-002, F-P1B-008, F-P1B-009 rows; `.test_durations`: `tests/unit/api` 1,379 ids, 1,571.7 s (55.6 %); `conftest.py:21-36` | Precision only: not every API test builds a kit (`test_documents.py` and about 20 small files do not; see F-P7-001). The bulk do, and the 56 % stands |

### S1 headline estimate ("30 to 53 % off unit serial time", §1, §3.7 R-1, §5 S1)

Verdict: **wrong** (the arithmetic reproduces, but the range is not supported).

- Re-derived: `temp/M6/analysis2.out:3-5` reproduces. With 0.2, 0.3 or 0.5 s per id left in the
  66 files, the saving is 1,496, 1,284 or 860 s of 2,828.7 s (52.9, 45.4, 30.4 %).
- The range rests on an assumed floor of 0.2 to 0.5 s per id after the change. The document does
  not state that floor or ground it in a measurement. At 0.2 s per id, a test that builds a
  service would cost about as much as one that does not (0.166 s). That treats every second above
  the floor as removable, including per-test scene and grant set-up. S1 itself keeps that set-up
  ("each test in its own tenant").
- Anchored on the cost the document cites (one build 0.53 s with the per-worker key now in use,
  `develop/index.adoc:134`; 1.15 s without it), `temp/V3/v3_s1.py` gives:
  - removing one build per id, uncapped: about 1,120 s (40 %) at 0.53 s;
  - capped by each file's time above 0.166 s per id: 515 to 823 s (18 to 29 %) across 0.53 to
    1.15 s.
- Correct reading: a shared service saves roughly 20 to 40 % of unit serial time on the cited build
  cost. The lower end, 30 %, is plausible; 53 % would need more than the build to be removed. S1
  remains the largest lever and the recommendation to do it first stands. Only the size is
  overstated. The same applies to "71 → about 35 to 50 shard-min" in S1.

### Counts

Findings: 10 sampled; 7 confirmed, 3 wrong (F-P7-001, 008, 011), 0 unverifiable. S1 estimate:
wrong (overstated range), outside the ten.

### Verdict

**not accepted** (three `wrong` among the ten findings; the limit is one).

Fix pass by M6; lead re-checked F-P7-001, 008, 011, S1 and OQ 7: accepted.

### Unexpected

- The S1 range and F-P7-001 rest on the same file set: all of `tests/unit/api` plus the grep
  matches. That set includes files that build no service per test. The 68 % figure in the summary
  ("hold 28 % of the ids and 68 % of the time") is worded correctly there. The finding's claim
  turns it into "the build accounts for 68 %".
- F-P7-011 and the summary call the feature lane's growth "from 1 min 51 s in a week" (F-P2-003),
  and the CI run holds 361 feature tests against 99 in the durations table. The test count did
  change, which undercuts "not by the test count" from within the document itself.
- Open question 7 says 23 generator-side files changed between `dbf64088e` and `5b76e1ffc`.
  `git diff --name-only` over `rdf_persistence_generation`, `rdf_persistence/schema` and
  `tests/generator` lists 18. The path set is not stated, so I did not grade it (it is not a
  finding).

### Open questions (R-0012)

1. Should the S1 estimate count towards acceptance? It is not one of the ten sampled findings, but
   it is the document's headline and the brief named it. Options: (a) count it, giving four
   `wrong`; (b) report it beside the ten, as here. Recommended: (b), since the verdict is
   `not accepted` either way. M6 should fix it in the same pass, stating the assumed floor and
   anchoring the range on the measured build cost.
2. For the re-work: M6 restates F-P7-001 as "the tests in files that build a service hold 68 %",
   with the build's share bounded by the measured cost. M6 also corrects the file count in
   F-P7-008 and drops "not by the test count" from F-P7-011. After that, a re-check of those three
   and S1 is enough.

## 2. `p5-target.md` (lead)

### Sample method

- 12 findings (F-P5-001 to 012). All three `critical` (001, 002, 005) and all four `high` (003,
  004, 006, 009) are taken. The other three come from the five `medium` findings (007, 008, 010,
  011, 012), drawn in `python3` with `random.seed(5); random.sample(pool, 3)`: 010, 011, 012.
  None is `low` or `info`.
- Where a finding builds on P1 or P4 findings (checked by V1), I judged whether the P5 claim
  follows from them. Where P5 adds its own claim, I re-read the code.
- The model read-back (D-9) is checked mechanically, below, and is not part of the sample.

### Findings

| Id | Severity | Verdict | What I re-read | Correct reading |
|---|---|---|---|---|
| F-P5-001 | critical | confirmed | `router.py:1134-1172` `build_router`: context, tenant, prefix, events and lookup routes, then the aggregate routes; nothing else. P1B endpoint map and "Library capabilities no route reaches" (`p1-code-api-generator.md:309-342`). `collaboration.py:197,222,255,272,279` (`comment`, `thread`, `assign`, `assignments`, `roles_held`). No call to them, and no upload, download, `UploadFile`, `dump_tenant` or `restore_tenant` route, anywhere in `rdf_persistence/api` (grep). MWBv2 at `3adb83ce` has its own `mwb2/entrypoints/files.py` (282 lines) and `review.py` (123), and also `discussion.py` and `assignees.py` | Precision only: "half" is loose. A move may carry a comment that lands in the thread (`router.py:593-595`, P1B §7), so one comment path exists. MWBv2's own `discussion.py` and `assignees.py` support the claim more than the cost line says |
| F-P5-002 | critical | confirmed | `build_router` as above; no module under `rdf_persistence/api` names MCP, GraphQL or a SPARQL endpoint (grep); P1B §13 (`:274`) and §14 (`:278`). F-P4-001 and F-P4-013 inform the target and are not needed for the absence claim | - |
| F-P5-003 | high | confirmed | `templates/typescript/module.ts.jinja` (27 lines; no `fetch`, `async` or hook); F-P1B-020; F-P4-006 (high). MWBv2 recount: `frontend/src/services` 38 files, 5,652 lines; its `services/generated/api.ts` is "Generated by rp-generate from the schema module `api`" and holds interfaces only (no exported function) | - |
| F-P5-004 | high | confirmed | P1B §15 (`:280-289`): types and OpenAPI components, no UI artefact. MWBv2 recount: `frontend/src/app` 270 files, 26,510 lines. F-P4-014 (SHACL 1.2 Core a Working Draft; UI a separate spec) | - |
| F-P5-005 | critical | confirmed | F-P1A-002 and F-P1A-003 rows; `collaboration.py:1-6` ("the session … checks no access … the generic API and the unit of work, which bypass this class, are unaffected") and `:108-113`; `auth.py:26-40` `Gate` (bearer token, then the route's action) | Precision: the policy itself (`AccessRules`) and `Collaboration`'s checks are library services. A new surface must re-wire the check per operation, plus the safe defaults (F-P1A-002); it does not re-implement the policy. The claim and its severity hold |
| F-P5-006 | high | confirmed | P1A §5 (`p1-code-library.md:193-221`; JWT verification at `:216`). No `on_behalf`, `act_as`, `delegat`, `impersonat` or service-account term in `rdf_persistence` (grep). F-P4-001 and F-P4-003 rows | - |
| F-P5-009 | high | confirmed | F-P1B-005 row (high, "the owner kept it high, 2026-12-03"; `handover.md:123`); F-P3-005 row (`router.py:873-879`, no requirement names who may create a tenant). Both confirmed by V1 and V2 | - |
| F-P5-010 | medium | confirmed | `model/target.uml-report.txt:4-13` (10 `not-generated` lines); `target_concepts.yaml`: 15 of 51 associations start at one of the 10 reused classes (listed in `temp/V3`); `reference/uml-conventions.adoc:610-631`: a class drawn with a toolkit IRI is not generated and a slot that points at it is `range: uri`. No documented way to add a slot to a toolkit class from a consumer model | - |
| F-P5-011 | medium | confirmed | P1A §6 (`:223-233`) and §8 (`:261-271`). `transitions.py:163-164`: a move needs one of the edge's roles, from `rules.roles(caller, access, iri)`. Nothing in `access.py` or the transition check reads the workflow assignees (`WORKFLOW_ASSIGNEES` and `assignees_of` are used only by `transitions.py` to clear and by `assignments.py`); the `assignee` in `access.py:62,152,248` is the grant's holder | - |
| F-P5-012 | medium | confirmed | P1B §10 (`p1-code-api-generator.md:245-250`, "No route reads provenance beyond the move history and the event stream"); endpoint map (`:315-338`): only `GET …/transitions` and `rp-events` | - |

### Model read-back (D-9, mechanical)

`uv run --no-sync rp-uml2linkml …/model/target.qea --package Target --prefixes
…/model/target_prefixes.yaml --check`, run once. `git status` of `model/` was the same before and
after, so the check wrote nothing (output in `temp/V3/p5_check.txt`).

- **Three lines: confirmed.** `drawn-toolkit-parent` for `ChangeEvent` (`rp_mixins=Activity`),
  `ServiceAgent` and `User` (`rp_mixins=Principal`); the same three head
  `model/target.uml-report.txt`.
- **"All accepted": needs a wording fix.** The check exits 1, and `howto/uml-to-linkml.adoc:369-372`
  lists `drawn-toolkit-parent` among the kinds that fail `--check`. The lines are accepted by the
  lead's choice (keep the drawn generalisation), not by the tool. The page should say "the check
  fails on three `drawn-toolkit-parent` lines, kept on purpose".
- **42 + 10 = 52: confirmed.** `target_access` 7, `collaboration` 2, `modelling` 6,
  `observability` 4, `resources` 11, `surfaces` 12 classes = 42, no duplicate; `target.yaml` holds
  none. `target_concepts.yaml`: 52 distinct concepts over six packages. The 10 not generated are
  `prov:Agent`, `prov:Activity`, `oa:Annotation`, `odrl:Set`, `Rule`, `Permission`, `Prohibition`,
  `rp:Workflow`, `rp:Transition`, `rp:Assignment`, matching the report's 10 `not-generated` lines.
- **36 slots = 51 − 15: confirmed.** 36 slots across the modules; 51 associations in
  `target_concepts.yaml`, 15 of them starting at a reused class.
- Not checked: the four `class_iri` conflicts of the first write (no record of that run is cited).

### Counts

Findings: 10 sampled; 10 confirmed, 0 wrong, 0 unverifiable. Read-back: the counts and lines are
confirmed, and one wording fix is needed (not counted).

### Verdict

**accepted** (no `wrong`, no `unverifiable`).

### Unexpected

- The summary's "ten of its 52 concepts are classes the toolkit already defines" lists seven names
  for ten classes (the four ODRL classes are named as one, `odrl:Set`). The model has all ten.
- `temp/lead-p6-notes.md:13,27` calls `services/generated/api.ts` "an API client". It holds types
  only, which is what F-P5-003 says.

### Open questions (R-0012)

1. The read-back wording ("all accepted") should state that `--check` fails on the three lines and
   that they are kept on purpose. Recommended: a one-line edit by the lead, with no re-check needed.

## 3. `p6-generate-or-configure.md` (lead)

### Sample method

All four findings (F-P6-001 to 004). In addition, ten claims from the evidence tables: five
"Today's split" rows and five MWBv2 counts. MWBv2 was recounted from
`git -C …/mapping-workbench-v2 archive 3adb83ce frontend mwb2 models`, extracted to
`temp/V3/mwb2/`, by `temp/V3/mwb2_count.py` (output `temp/V3/mwb2_count.out`). "Generated" means a
file under a `generated/` folder, as in the lead's notes. MWBv2's checkouts were not touched.

### Findings

| Id | Severity | Verdict | What I re-read | Correct reading |
|---|---|---|---|---|
| F-P6-001 | high | confirmed | `router.py:1-6` (routes "built when the service is installed, from the schema"), `service.py:239` (`include_router(build_router(…))`); `workflows.py:215` `Workflows.from_files`; P1A §6 (roles from a YAML file); P0 generated counts (`p0-baseline.md:19`). No stated rule: a search of `architecture/` and `develop/` for a generate-or-configure rule finds none | - (the "no stated rule" part rests on a negative search) |
| F-P6-002 | high | confirmed | MWBv2 recount: `frontend/` hand-written TS/TSX 47,338 lines (43,888 in `frontend/src`, 3,450 outside it, mostly `cypress/e2e`); `mwb2/` hand-written Python 9,140. The toolkit generates types only for the front end (`api.ts` interfaces; F-P1B-020) | Precision: the ~47k includes 3,450 lines of Cypress tests and config. The front-end app code is ~44k; the ratio and the conclusion hold |
| F-P6-003 | medium | confirmed | `uml/services/convert.py:225-233` (`role_entries`, `workflow_entries`, `workflow_files`, the roles file written); F-P1B-015 row | - |
| F-P6-004 | info | confirmed | §"MWBv2" says it in so many words ("not read page by page"); nothing in P6 measures it | - |

### Evidence-table claims

| Claim | Verdict | What I re-read | Correct reading |
|---|---|---|---|
| Split: Python classes generated, 56 files, 5,024 lines | confirmed | `p0-baseline.md:19` | - (P0's own table says 55 manifest files at `:110`; see Unexpected) |
| Split: REST routes configured at start-up | confirmed | `router.py:1-6`, `service.py:239`, `build_router` `:1134`; F-P1B-025 | - |
| Split: workflows from YAML at start-up, validated against the schema | confirmed | `workflows.py:215` `from_files(paths, view, rules)` | - |
| Split: SHACL validation on write, shapes read at run time | confirmed | `documents.py:705-713` (`validate`, pyshacl in a worker thread); F-P1B-024 | - |
| Split: the generator's own model, 79 classes and enums | confirmed | `rp_generation.yaml` 3,001 lines; `grep -cE '^  [A-Z][A-Za-z]+:$'` → 79 | - |
| MWBv2 `models/` 5,036 hand lines | confirmed | 24 YAML files, 5,036 lines; 13 `mwb2*`/`workbench` modules, `technical/`, `values/`, one workflow file, plus `mwb2.roles.yaml` | - |
| MWBv2 back end: 3,292 generated (+ 9,608 JSON), 9,140 hand-written; `bootstrap.py` 404 | confirmed | recount: 26 generated `.py` files with 3,292 lines, 6 JSON files with 9,608; 73 hand-written files with 9,140 lines; `wc -l mwb2/bootstrap.py` 404 | - |
| MWBv2 front end (`frontend/src`): 4,450 generated, 47,338 hand-written | **wrong** | recount: `frontend/src` generated 33 files, 4,450 lines; hand-written 19,739 `.ts` + 24,149 `.tsx` = 43,888. `frontend/` outside `src`: 3,450 (`cypress/e2e/*.ts` and config) | 47,338 is all of `frontend/`; in `frontend/src` the hand-written total is 43,888. The per-folder figures in the same row are right |
| MWBv2 per-folder: `app` 270 / 26,510; `services` 5,652; `components` 3,071; `adapters` 2,759; `layouts` 2,325 | confirmed | recount by top folder of `frontend/src`, hand-written only: exact | - |
| MWBv2 27 pages and their folder sizes | confirmed | 28 `page.tsx` files: 27 under `app/(shell)` plus `signed-out`. Folder totals: collections 9,501, source 4,091, `projects/[id]/resources` 3,261, fragments 1,810, packages 1,655, conceptual-mappings 1,568, members 493, workflow 168; `(shell)/users` 263, `(shell)/resources` 107: all exact | - |

### The two assessments (DEC-14) and the recommendation

- **Assessed twice:** yes. Options A, B and C each have a "For MWBv2" and a "For the toolkit"
  paragraph, and the summary table has both columns.
- **Does the recommendation follow?** Yes, with one stated limit:
  - C is excluded by AGENTS principle 2 and PD-24 to PD-28, which the paper cites.
  - A is weighed against a generator already at 15,017 lines (`p0-baseline.md:17`) and coupled to
    the library (F-P1B-017), and against undoing the start-up routes that work today (F-P1B-025).
  - B follows from the measured split: the front end is ~44k hand-written lines against ~9k in the
    back end, and the toolkit gives the front end types only.
  - The limit is F-P6-004. How much B's generic layer would replace in MWBv2's bespoke pages is
    unmeasured, and the paper says so ("unverified share", "never forced"). The client part of B
    rests on a measured 5,652 lines; the UI part rests on a Working Draft (F-P4-014), also stated.

### Counts

Findings: 4 sampled; 4 confirmed, 0 wrong, 0 unverifiable. Evidence claims: 10 checked; 9
confirmed, 1 wrong, 0 unverifiable. Together: 1 wrong, 0 unverifiable.

### Verdict

**accepted** (one `wrong`, no `unverifiable`).

### Unexpected

- The 47,338 / 9,140 split appears three times: the summary ("~47k of ~56k"), the MWBv2 table and
  F-P6-002. Only the table's `frontend/src` label is wrong. The summary and F-P6-002 say "front
  end", which the Cypress tests belong to.
- `p0-baseline.md` counts the generated Python files as 56 in its summary (`:19`) and 55 in its
  table (`:110`). This is P0's own inconsistency, not P6's.
- The lead's notes say "api client" for `services/generated/api.ts`, which holds types only. P6's
  table describes it correctly as types.

### Open questions (R-0012)

1. The MWBv2 front-end row: relabel it `frontend/` (47,338), or give `frontend/src` 43,888.
   Recommended: give 43,888 for `frontend/src`, since the per-folder figures beside it are
   `src`-only. The summary's "~47k of ~56k" would then read "~44k of ~53k", with the same
   conclusion.
