# Design: docs-first-hour

> Derives from: EPIC `docs-first-hour` ([proposal.md](proposal.md)), backlog B15. DEC-1 to DEC-12
> are the owner's or follow from them (answers of 2026-12-04, [inputs/qa.md](inputs/qa.md)); cited,
> not restated. Facts: [inputs/recheck.md](inputs/recheck.md). Page tables:
> [page-map.md](page-map.md). Planning decisions are D-n headings.

## Context

89 pages (55 product, 34 background) in one nav; the one LinkML-first tutorial pins `v0.7.0` and
ends in memory. The tested-example pattern (`examples/toy-library`, `check_example.py`, CI job
`example`) and the include check exist and are reused. `check-docs` rules are requirements of
`rp-developer-checks`: [spec delta](specs/rp-developer-checks/spec.md).

## Goals / Non-Goals

**Goals:** the proposal's Solution outline. **Non-Goals:** its No-gos; prose rewrites beyond a split.

## Decisions

### D-1

**The first-api example** (DEC-3, DEC-8): `examples/first-api/`, symlinked as
`docs/modules/ROOT/examples/first-api`. No `uv.lock` (a reader's first project has none).

| File | Content | On the page |
|---|---|---|
| `pyproject.toml` | `[project]` (`rdf-persistence`, `uvicorn`), dev group `rdf-persistence[generate]`, `[tool.uv.sources] rdf-persistence = { git = "https://github.com/meaningfy-ws/rdf-persistence", tag = "v<VERSION>" }  # x-release-please-version`, `[tool.rp-generate]`, `[tool.check-example]` (D-2) | tag `project` (to the sources line), tag `generate` |
| `models/library.yaml` | today's getting-started model, unchanged | tags `header`, `book`, `slot`, `tenant` |
| `app.py` | `install_service` over `FakeStore`, `FakeFileStore`, `FakeIdentity`; `TokenSigner(roles_claim="roles", key=file_key("first-api-key.pem"))`; `__main__` runs uvicorn on 8000 | tags `setup`, `service`, `main` |
| `sign_token.py`, `try_it.py`, `try_it.expected` | a token for `argv[1]`; over `ASGITransport`: create a library, a book in it, read it back, one line per call | whole |

Part 2 shows the live run: `uv run python app.py`, `curl` with the signed token, `/docs`.

### D-2

**The runner** `docs/tools/check_example.py`, `main(argv)` taking `<example> [--against=tree|release]`:

| Example's source | `tree` (default) | `release` |
|---|---|---|
| a path (`toy-library`) | in place, `--locked`, as today | refused: "release mode needs a git-tag source" |
| a git tag (`first-api`) | copied to a temporary folder, the sources line rewritten to `{ path = "<repo>", editable = true }`, no `--locked` | copied unchanged, no `--locked` |

`[tool.check-example]` (`tomllib`) gives `key_file` and `token_check = { path, body, status }` (a `POST`);
without it, today's `toy-key.pem` and `POST /libraries` → 201. `make check-example` runs both
examples in tree mode; `make check-example-release` runs first-api in release mode.

### D-3

**The pin rule** in `check_docs.py`: a regex reads `tag = "v…"` of the `rdf-persistence` source in
`examples/first-api/pyproject.toml`; it must equal `v` + `VERSION`; the error names file, found,
expected. `release-please-config.json` gains a `generic` extra-file for that file (the marker
comment). The page says in one sentence that the comment marks the line the release updates.

### D-4

**Nightly job** `example-release` in `nightly.yaml`: checkout, setup-python 3.12, setup-uv,
`make check-example-release`, `timeout-minutes: 10`, its own job. Network to GitHub, as a reader;
no test under `tests/` uses it.

### D-5

**getting-started retires into first-api** (alias, [page-map.md#moves](page-map.md#moves) row 16).
`test_getting_started_example.py`: `test_the_example_stores_a_book_and_reads_it_back` is removed (the
PR job `example` now proves it over HTTP); `test_every_element_…_identically_in_the_toy` moves to
`test_first_api_example.py`, path updated, still run by nightly `test-generator`.

### D-6

**Navigation:** [page-map.md#navigation](page-map.md#navigation) (DEC-1, DEC-2).

### D-7

**Start page** (`index.adoc`): the opening paragraph kept; three doors as table rows: *Build an app
from a model* (first-api, howto/index, architecture/index), *Work on an application team*
(howto/index, reference/index, reference/http-api, reference/upgrade-notes), *Change the toolkit*
(develop/index, adr/index); one sentence names the four kinds; the archive linked once at the foot.

### D-8

**Moves:** [page-map.md#moves](page-map.md#moves). Every xref, `README.md` link and docstring
naming an old path is updated (recheck.md lists them). The manual's step numbers leave the titles.

### D-9

**Splits:** [page-map.md#splits](page-map.md#splits) (DEC-6). An anchor moves with its text; every
xref to it is re-pointed. Each new page adds its question to `questions.adoc`.

### D-10

**`reference/upgrade-notes.adoc`** (DEC-7): one `==` per version needing more than a regeneration,
newest first: *What breaks*, *What to do*, *How to check*. Seeded from splits 3, 7, 9.
`CHANGELOG.md`'s intro links it. `test_old_paths_gone.py` `MIGRATION_NOTE` follows the note:
`howto/change-model.adoc` in stage 2, `reference/upgrade-notes.adoc` in stage 3.

### D-11

**Tags** (DEC-4): `:page-quadrant:` and `:page-checked:` on the lines after `:description:`;
archive pages `archive`, no date; `:page-revised:` removed. `check_docs.py` reads the header (to the
first blank line). Until 4.6 a constant `ENFORCE_PAGE_TAGS = False` limits the rule to archive pages.

### D-12

**Page check** (stage 4) per product page: each backticked toolkit name exists (F-DOC-013's
method, script in `temp/`); each command, default, route and status matches the code; each xref
says what it claims. A wrong fact is fixed in the task; a needed rewrite becomes a todo. One row per
page in `evidence/page-check.md`. `develop/agents.adoc#revised` (title "Pages checked against the
code") and `AGENTS.md:122` say: every page carries both attributes; whoever changes a page's claims
checks the whole page and moves the date.

### D-13

**ADRs** (G11): one per decision D-1 to D-13 of `open-decisions.adoc` still in force, from
ADR-006 in the log's order, in ADR-001's template, dated 2026-11-05, "recorded from the decision
log"; a later narrowing is named (D-1 → ADR-005). `generation.adoc` `[#revision]` becomes one ADR.
The log gains a column "Now" (ADR or "superseded by …") and moves to Archive. A decision an in-flight
change alters is recorded as taken; that change supersedes it.

### D-14

**`howto/linkml-from-diagrams.adoc`** (G6): edit the LinkML model, `rp-generate`, open the
generated diagrams, revise; where they are written; how `--check` guards them. Uses first-api.

### D-15

**Small fixes:** `develop/testing.adoc:101-103` links the durations table instead of "a few
minutes" (F-P0-010); `id_source` on `howto/iri-policy.adoc`, the catalogue's time targets on
`howto/summaries-lookup-and-streams.adoc`, the escaping rule as one sentence on
`reference/http-api.adoc` (F-P3-011).

## Algorithm / approach

Order: first hour (new files), structure (moves touch each xref once), splits (each page split once
at its final path), tags (each page checked once, after its last edit).

**Example 1, `user-manual/serve.adoc`:** stage 2 moves it to `howto/serve.adoc` with its alias and
updates its xrefs; stage 3 cuts `== The routes` into `reference/http-api.adoc` and re-points xrefs to
its anchors; stage 4 checks it against `install_service` and sets `how-to` and the date.

**Example 2, a release:** release-please opens "release 0.28.0", moving `VERSION` and the pin line
to `v0.28.0` together; `check-docs` passes on that PR; after the tag is pushed, the next nightly
`example-release` installs `v0.28.0` and runs the example. Had the marker failed, the release PR's
`check-docs` names `examples/first-api/pyproject.toml`, `v0.27.0`, `v0.28.0`.

### Anti-patterns

| Do not | Instead | Why |
|---|---|---|
| copy code into the tutorial | `include::` the example by tag | copies drift; includes are checked |
| move a page without its alias, or delete a broken xref | add `:page-aliases:`, re-point the xref | old URLs and archived links must resolve |
| set `:page-checked:` without D-12's check | check, then date | the date is F-DOC-008 again |
| edit prose while splitting | move text verbatim | a split must be reviewable as a move |
| write a new explanation page for the structure | let the start page and nav carry it | not asked; adds pages to check |

## Error matrix

| Failure | Detected by | Response | Fallback |
|---|---|---|---|
| pin lags `VERSION` | `check-docs` pin rule | release-please moves it | edit the line the error names |
| a toolkit PR breaks the first hour | PR job `example` | fix toolkit or example and page together | revert the PR |
| page teaches what the release lacks | nightly `example-release` | hold the page change until released | release |
| pinned tag not yet pushed | nightly fails at `uv sync` | re-run after the tag | step in `develop/index.adoc#release` |
| moved page lost its alias | link check; built-site 404 (M3) | add the alias | none needed |
| anchor moved by a split | link check (anchors) | re-point the xref | none |
| old link with a `#fragment` to a split section | M3 on the built site; lands at the how-to's top | the split point's sentence links the target (D-27) | none |
| include names a moved file or tag | include check; build fails on warning | fix the include | none |
| missing or bad tag or date | tag rule | fix the header | none |
| archive page out of the nav | `check_nav` | add under Archive | none |
| alias collides with a page | `make build-docs` | rename the alias | none |
| cold reader stuck | `evidence/cold-read.md` | fix the page, read again | none |

## Risks / Trade-offs

(R-0002: what outside changes, who is hurt, what we do, what we accept.)

| Id | Risk | Likely, impact | Response |
|---|---|---|---|
| RISK-1 | findings drift | likely, low | re-checked 2026-12-04; each stage re-reads its rows |
| RISK-2 | in-flight changes edit the same pages (`module-size-and-layers`, `class-hierarchy-parts`; `fine-grained-access`, `graphql-read-api` cite the log; `ldes-view` edits `questions.adoc`) | likely, medium, the later PR's author | rebase per stage; those splits last in stage 3 (3.5); aliases keep xrefs |
| RISK-3 | B1 or B3 modifies the same CI requirement | possible, low | the second to archive merges the text |
| RISK-4 | release-please marker does not move the tag | possible, low | release PR fails `check-docs` naming the fix; checked at the first release |
| RISK-5 | page check costs more (55 pages × ~40 min) | possible, medium | cut line DEC-11 |
| RISK-6 | `python3` older than 3.11 lacks `tomllib` | unlikely | CI pins 3.12; accepted |
| RISK-7 | nightly network failure | possible, low | own job, read before acting |

Trade-off: reference text moved by hand now (DEC-6) is replaced by B16.

## Size

| Stage | Work | Days |
|---|---|---|
| 1 | runner, pin rule, example, nightly, tutorial, cold read | 7 |
| 2 | nav, start page, 14 moves, merge, xrefs | 5 |
| 3 | 16 splits, upgrade page, small fixes | 8 |
| 4 | tag rule, every page tagged, product pages checked, up to 14 ADRs, G6 | 8 |
| | **Total** | **28** |

## Tests

Tier `unit`, `tests/unit/tooling/`, unless named.

| Id | Test | Proves |
|---|---|---|
| T1 | `test_check_docs.py`: pin behind, in step | spec "names the current release" |
| T2 | `test_check_docs.py`: no quadrant, bad quadrant, no date, future, malformed, archive without date, `:page-revised:`, valid | spec "states its quadrant" |
| T3 | `test_check_example.py`: rewritten l.88-99 (in-place `cwd` and key deletion hold for path examples); tree mode copies and rewrites a git source; release mode copies unchanged; release mode on a path refused; `[tool.check-example]` key and request; a failing step in release mode names it | D-2; spec "teaches what the release lacks" |
| T4 | `test_lanes.py`: nightly job `example-release` runs `make check-example-release` | MODIFIED CI scenario |
| T5 | `tests/generator/integration/test_first_api_example.py` (moved, D-5) | model is a cut of the toy |
| M1-M4 | [features/docs_first_hour_manual.feature](features/docs_first_hour_manual.feature) `@manual` | cold reads, old URLs, first pinned run |

`test_old_paths_gone.py` keeps running in the unit lane (D-10). Every new test gets its row in
`tests/audit/scenario-map.csv`.

## Open Questions

None (owner, 2026-12-04).

## Delivery decisions

- **D-16 (lead, 2026-12-04): the review set per stage.** The owner's session prompt sets two
  grouped runs per stage (L1+L2; L3+L4+L5); P-0005 and this PLAN's tasks.md set one L2+L3 pass per
  stage and one full review at the end. The newer instruction wins: each stage gets the two grouped
  runs, the checker and a cold reader for each new tutorial or how-to page; since every stage then
  sees all five lenses, the end-of-epic full review of 4.7 is dropped. The owner may overrule.
- **D-17 (lead, 2026-12-04): impact at stage 1 start.** The shared GitNexus index was being rebuilt
  by another session; stage 1 touches only `docs/tools/`, the Makefile, CI and docs, whose symbols
  are called by their unit tests and the Makefile alone (`git grep`). Impact runs once before the
  stage commit, when the index is back.
- **D-18 (lead, 2026-12-04): the kit snippet of `store-and-read.adoc`.** Its include named the
  retired getting-started `build_kit` (a `ServiceKit` call). It now includes the `service` tag of
  `example$first-api/app.py` (`install_service`), and its sentence says to pass the same keywords
  to `ServiceKit` without `app`, with `rules=AccessRules(load_role_definitions(path))`. Rejected: a
  copied `ServiceKit` block (untested, it drifts) and a `ServiceKit` file in the example (code no
  check runs). Stage 3 splits that page.
- **D-19 (lead, 2026-12-04): the first-api model imports `rp_provenance`.** The cold read (1.6)
  met an error logged on every write: the event relay cannot decode the write's `Add` activity
  when the schema lacks the activity classes (`relay.py` `_drain`, `LookupError`), on `v0.28.0`
  and on `develop`; `rp-generate` reports no problem. The toy library has the classes through
  `rp_workflow`. The example now imports `rp_provenance` (one line of the `header` tag; D-1's
  "model unchanged" is amended by this line); the page says why. The toolkit gap (the generator
  accepts a writing model without the activity classes, and `generation.adoc` calls the module
  optional) is an open issue for the owner, not worked around here. Cold-reader fixes applied by
  the lead as light chores: the whole model shown once, the `app.py` docstring inside the `setup`
  tag, `+__init__.py+` escaped, "Python 3.12 or later".

- **D-23 (lead, 2026-12-04): stage 2 Prepare.** (a) The plans of `enforcement-in-the-core`,
  `generator-boundary`, `module-size-and-layers` and `safe-defaults-and-green-nightly` name
  `user-manual/` paths; they are those changes' own text and are left as they are: the aliases
  keep their links working, and each re-points its paths when it next edits those pages (hand-over
  note). 2.1's accept line reads "finds only aliases, archived changes, spec examples, the PLANs of
  other changes and `CHANGELOG.md` history". (b) `INSTALL.md:5` joins 2.1 (the stage re-read).
  (c) The session's Serena serves the main checkout and cannot be switched; the stage edits only
  pages, three docstrings and a test constant, so builders read and edit with Read, Grep and Edit
  on absolute worktree paths, no Serena. (d) No impact run per task: no symbol's behaviour changes
  (docstrings and one string constant); the before-commit `detect_changes` stays. (e) Tester: no,
  the stage changes no code. Risk not recorded: RISK-2 (in-flight pages) is handled by the rebase
  before the PR.
- **D-24 (lead, 2026-12-04): the stage 2 cold reads.** Neither reader was stuck on any task
  (`evidence/cold-read.md`). Three hesitations are fixed as light chores in the fix pass: the HTTP
  API link first in the team door, the four-kinds sentence of `index.adoc` naming the Explanation
  and Contribute sections, and step 14's timing said once on `howto/index.adoc`. The other
  hesitations are under the floor, each with its reason in `evidence/cold-read.md`. No second read:
  the fixes reorder links and trim one clause, on pages where nothing was stuck.
- **2.1 red in `make check-all` (lead-fixed, 2026-12-04).** `test_adopt_step6.py` and
  `test_adopt_validators.py` read their guide pages by path, not only in the docstring the brief
  named; the lead re-pointed both (`9ad814cb4`, amended as `78658bafe`). The full gates then passed
  in two parts: the first run reached the background time limit while queued behind other
  sessions' runs after lint, the examples and the unit lane passed; `make test-feature
  test-generator` finished it on the same commit.

### Stage 2 review (PR #790; L1+L2 8 findings, L3+L4+L5 9 findings)

Accepted, re-labelled Critical (one fixer, one pass):

- **F-3** `nav.adoc:10-21` (L2 W5, L3 W1): the 12 manual pages listed again under "How-to: build an
  application", where page-map.md puts `howto/index` alone. Reason: 2.3's accept line ("the nav
  matches page-map.md#navigation") is unmet, and Antora marks two entries current. The lead's 2.3
  brief asked for the children; the page map wins. Fix: the section keeps its one entry.
- **F-4** `howto/settings.adoc:11-12`, `howto/install.adoc:9,61`, `test_adopt_validators.py:1` (L2
  W1): the "user manual" name survives (split over a line, or as "the manual"). Reason: 2.2's accept
  line and the `docs-owed.md` row state it is gone. Fix: "Build an application, step N", "this
  guide".
- **F-5** `docs/tools/check_docs.py:78` (L2 W3): the consumer-term scan reads only `architecture/`
  pages, so `reference/models.adoc` left the guard of `rp-package-boundaries` ("The toolkit depends
  on no consumer") when it moved. Reason: a guard the spec requires silently stopped covering a
  page. Fix: scan every page except `background/` (the exemption the spec names; 54 pages, none
  uses a term today), one test.
- **F-6** `howto/index.adoc:63,75` (L2 W4, L4 S4): "Collaboration and events" and "Operations" stay
  level 2 beside "=== Data", so the page's outline breaks. Reason: the page this stage rewrote
  renders the wrong structure. Fix: level 3. (The 2.2 report said all three were level 3: T1, noted.)
- With them, D-24's three cold-read chores.

Under the floor (not fixed in this stage):

- "step N" cited as text on about 50 lines (L5 W3): D-8 keeps the numbers; the list on
  `howto/index.adoc` is their one home. Stage 4's page check may cite by title instead.
- Old `user-manual/*.html#fragment` links land at the page top (L4 W4): Antora's static redirect
  drops the fragment. Stage 3 adds an error-matrix row and decides on stub anchors at its split
  points (hand-over).
- Other changes' PLANs name `user-manual/` paths (L4 W2): D-23; the hand-over lists old and new
  paths per change.
- The guides' groups on `howto/index.adoc` differ from the nav's (L5 S1, L2 S7): the index tables
  are the old guides' text; stage 4's page check aligns them.
- "Developer manual" label and the section list in `questions.adoc:4-6` (L2 S6): stage 4 page check.
- `check_docs.py:211-213` lets an alias overwrite a page silently (L4 S2): candidate for stage 4's
  tooling (4.1); Antora fails the build on it today.
- The pages root built by hand in three tests (L5 S3); `test_old_paths_gone.py:3-4` docstring
  wording (L4 S5).
- The gate ran on `78658bafe`, not the rebased head (L2 S8): the second run, after the fix pass,
  names the head.

The second full gates (T3) on `6c91f2ea7`: quality, map, unit (11249 passed, the two F-5 cases
included), feature (373) and generator (2746) green; `check-example` red on first-api only.

- **D-25 (owner, 2026-12-04): an external break, fixed outside this change.** `opentelemetry-api`
  1.46.0 (released 2026-12-04 17:20 UTC) made `opentelemetry._logs.get_logger` keyword-only after
  `name`; FastAPI 0.162 to 0.165.1 calls it positionally, so every request of an unlocked install
  raises `TypeError` (the first-api example, CI's Example job on every PR). Already reported
  upstream (fastapi discussion 16870; issue 16871 closed as its duplicate), so no issue is filed.
  The owner chose a separate PR capping `opentelemetry-api<1.46` in the toolkit's dependencies;
  this stage rebases on it. Rejected: waiting for FastAPI (the tutorial stays broken), the cap
  inside this docs stage (mixes concerns). As it happened: the lead's PR #792 went green, but
  another session had merged the same cap first (`77a8f6fe8`, #789,
  `safe-defaults-and-green-nightly` D-14), so #792 was closed as redundant and this stage rebased
  on develop. The rebase also brought two new xrefs to `user-manual/tenants.adoc`
  (`howto/access.adoc:125`, `howto/dump-restore.adoc:88`), re-pointed by the lead.
- **D-26 (owner, 2026-12-04): the checker's one unmet item.** The checker (verdict fail, one item)
  found D-24 (c) unmet: the step 14 item still gave a timing ("decide it before step 9"), beside
  the note's. The owner chose to fix it now with one full-gates run: the item now points to the
  note for the timing (lead-fixed, one line).
- **D-27 (lead, 2026-12-04): stage 3 Prepare.** (a) Old links with a `#fragment`: no stub anchor
  is left at a split point. An anchor moves with its text, and each split point keeps one sentence
  linking the target. Reason: the static redirect from `user-manual/` drops the fragment anyway,
  so a stub serves only links to the `howto/` paths stage 2 created days ago. A stub would also
  hide an xref not re-pointed from the anchor check. The error matrix gains the row. (b) Builders
  re-point xrefs only in the pages they own and list the rest; one writer applies the lists after
  each wave, so no two members edit a file at once. (c) A docs-only task's gate is
  `make check-docs`; `make lint check-quality` runs only for 3.1, which edits a test. (d) The
  upgrade notes keep their texts' own headings under one `==` per version; D-10's *What breaks*,
  *What to do*, *How to check* is not imposed, since the split moves text verbatim. (e) The one
  allowed heading-text edit is renumbering a how-to's numbered sections after a section leaves.
  (f) No Serena, as D-23 (c); no tester, as D-23 (e); risk not recorded: RISK-2 is handled by the
  rebase before 3.5.
- **D-28 (lead, 2026-12-04): what the splits left.** (a) Row 6: `reference/http-api.adoc` already
  lists every route of `howto/serve.adoc`'s `== The routes` table, with more columns, so the table
  is deleted, not moved (a second copy would drift). The section's sentences, its example and its
  two subsections stay on the how-to as task text. (b) The upgrade sections the page map did not
  list (3.1 accept line, "no Changed in or upgrade section left in a how-to") move to
  `reference/upgrade-notes.adoc`: `iri-policy.adoc`'s 0.3.0 and 0.15.0 (in 3.3), `files.adoc`'s
  0.2.0 and `observability.adoc`'s "Migrate your log queries" (0.5.0). Two one-line "Changed in
  0.3.0" bullets inside lists (`application-data.adoc`, `workflow.adoc`) stay: they are list items,
  not sections, and moving them would break their lists. (c) Inside moved text, a step number or
  "the table above" that names content left behind becomes an xref, like a `<<anchor>>`.
- **D-29 (lead, 2026-12-04): rows 13, 15 and 16.** (a) Row 13's "public API theme map" is
  `[#exports]` "What a consumer imports" (by theme); `[#themes]` "Where a module lives" is the
  layout and stays, as `module-size-and-layers` edits it. (b) Row 15 moves nothing: the one
  candidate, the `[#toolchain]` intro of `generation.adoc`, repeats what `howto/generate.adoc`
  already teaches (configure, run, check); a second copy would drift. `[#revision]` stays for
  stage 4. (c) Row 16: every row of the durations table is dated, so "current" means the newest
  row per target; older rows for the same target move to the archived change they came from
  (`evidence/durations.md`), and "Before:" notes inside a kept row stay.

- **D-30 (lead, 2026-12-04): the DEC-11 cut decision.** Stages 1 to 3 were sized at 20 days
  ([Size](#size)) and were delivered on 2026-12-04 (PRs #779, #790 and this stage's), so the six weeks leave far more than stage 4's 8 days. No cut: G11 (ADRs) and G6 (the
  LinkML-first how-to) stay in stage 4. The risk it guarded, RISK-5 (the page check at about 40
  minutes a page), is still stage 4's; if that stage runs past its 8 days, the lead raises the cut
  again then, with the pages checked so far.

### Stage 3 review (L1+L2 7 findings, L3+L4+L5 17 findings; four cold reads)

Accepted, re-labelled Critical (one fixer, one pass): the split left a page saying something false
or rendering a value wrong.

- **F-7** `architecture/api.adoc:119` (L2 W1): "The routes are listed in" serve's `#routes`, whose
  table D-28 (a) deleted. Fix: point at `reference/http-api.adoc#routes`.
- **F-8** `howto/iri-policy.adoc:71` (L2 W2): "as the table says", the table now on
  `reference/settings.adoc`. Fix: an xref (D-28 (c)).
- **F-9** (L2 W3, L5 W12): descriptions and questions promising moved text: `howto/index.adoc`
  step 7, `change-model.adoc` and `observability.adoc` headers, `reference/index.adoc`'s
  description. Fix: say what each page holds, linking the moved text.
- **F-10** `howto/generate.adoc` "Where the other files are found" (cold read): its antecedent
  moved to `reference/rp-generate.adoc#fragment`. Fix: link it.
- **F-11** `reference/schema-rules.adoc`, `reference/rules-and-checks.adoc` (L3 W2): the title
  repeated as the only section, and the question twice. Fix: drop the inner heading, keep `#rules`.
- **F-12** `howto/{settings,migrate,generate}.adoc`, `reference/migration-files.adoc` (cold reads):
  `__` and `[[...]]` inside code read as italics or an anchor, so `RP_HTTP__READ_TIMEOUT_SECONDS`,
  `1__2.yaml` and `[[tool.rp-generate]]` render wrong. Older than this stage, but on pages it
  published or reshaped. Fix: literal passthrough.
- **F-13** `reference/rp-uml2linkml.adoc` (L5 S16): no anchor for the exit-code table a how-to
  links. Fix: `[#options]`, `[#exit-codes]`.
- **F-14** `nav.adoc` (L5 W13): "Settings" beside the page's "The settings". Fix: the label.
- **F-15** (L2 S6): D-27 (e) also covers dropping a number and shifting a heading's level when
  a section lands on its new page (telemetry, upgrade notes); recorded here, no edit.
- **F-16** (L2 W4): the `.Changed in 0.5.0` callout of `observability.adoc` stays: a signpost
  box linking the upgrade notes, not a section (D-28 (b) extended).

Under the floor (not fixed in this stage):

- `reference/index.adoc` holds "What a consumer imports" beside the Python API, and includes the
  `rp-generate` usage also included by `reference/rp-generate.adoc` (L3 W1): a generated partial
  cannot drift; the page's shape is stage 4's page check.
- `howto/iri-policy.adoc` "The fields" keeps the template-variable prose (L3 W3) and
  `howto/generate.adoc` keeps the `[tool.rp-generate]` keys table (L3 W4): the page map moved the
  table and the options only; B16 generates the reference.
- Nav sub-order of Reference, the look-up table's order, pointer-sentence wording, question length,
  a 30-word sentence, an anchor-keeping comment (L3 S5-S7, L4 S11, L5 S14-S17): stage 4 page check.
- The perf guard's 1045 ms stream median beside the spec's 1 s (L2 S5): the page states the
  spec's target; the guard's tolerance is the spec's own clause.
- `reference/access-rules.adoc`'s "After an upgrade, set `tenant_creator_roles`" (L2 S7) is an
  upgrade instruction outside the upgrade notes: moved verbatim; stage 4's page check.
- **D-31 (owner, 2026-12-04): the checker's one unmet item.** The checker (verdict fail, one
  item) found row 16's "linked" unmet: `develop/index.adoc` named the archive folder, not the file
  the row moved to (L2 S7 had listed it under the floor). The owner chose to fix it now: the
  sentence names the file (lead-fixed, one line), before the post-fix full gates.
- `CHANGELOG.md` history lines name old paths (L4 W8): history, left.
- In-flight changes cite moved lines (L4 W9): `module-size-and-layers` (`architecture/index.adoc`
  "around line 523", `howto/settings.adoc:246`), `class-hierarchy-parts` (`howto/migrate.adoc`
  wording now in `reference/migration-files.adoc`): hand-over note.
- Cold-read gaps older than this stage: no option to run one `rp-generate` target; the tenant on a
  write span is only `db.namespace`; old log messages not mapped; a start-up stop naming a tenant
  (`StoreNotWired`) not on `migrate.adoc`; "Six recipes" lists seven, the roles recipe's file name
  and quoting; "step N" links to pages without numbered steps: stage 4's page check.
- **D-32 (lead, 2026-12-05): stage 4 Prepare.** (a) 4.1 runs beside Wave B, not before it: D-11
  fixes the tags' form, and the rule stays off for product pages until 4.6, so no page check
  waits on it. (b) The page check is cut into seven groups of disjoint pages; 4.4 checks
  `generation.adoc` and the ADR pages it edits, 4.5 its own page. `nav.adoc` is 4.4's,
  `questions.adoc` and `howto/index.adoc` the P1 group's; every other builder lists its edits to
  them and the lead applies them (D-27 (b)). F-DOC-013's script is `temp/stage4/codecheck.py`.
  (c) Quadrants: `index.adoc` explanation, `questions.adoc` reference, ADRs and `adr/index.adoc`
  explanation, the `develop/` pages by their main genre (the reason in `evidence/page-check.md`).
  (d) An alias that overwrites a page (hand-over, for 4.1) stays with `make build-docs`, its
  error-matrix row; the tag rule's requirement does not ask for it. (e) In-flight changes' cited
  paths: the lead re-points the page paths in their open tasks (`tasks.md` of
  `enforcement-in-the-core`, `generator-boundary`, `module-size-and-layers`) after the page check,
  text only; their proposals, designs and inputs are left as D-23 decided (aliases keep the links,
  line numbers are of their day). (f) No impact run per task: 4.1 adds one rule to
  `check_docs.py`, whose functions only its tests and the Makefile call; `detect_changes` before
  the last commit stays. No tester: one pure rule with its scenario table.

### Stage 4 review (L1+L2 10 findings, L3+L4+L5 14 findings; one cold read, M2)

No Critical finding. Re-labelled Critical and given to one fixer (each cheap, each a wrong fact,
a gap in the rule's tests or a defect a reader meets):

- **F-17** `adr/adr-009-access-engine.adoc` (L1 W2): Fluree's licence is named as forbidding
  embedding; the sources (`background/soa/variants.adoc`, `risks.adoc` R1) say it needs a legal
  reading. Say that; the in-database enforcement stays the reason.
- **F-18** `docs/tools/check_docs.py` (L1 W1): "today" is the machine's local day, so a page dated
  just after midnight ahead of UTC fails a UTC CI job. A date is refused only when it is later than
  the day of the run anywhere on Earth (UTC+14), with a test at that edge.
- **F-19** `tests/unit/tooling/test_check_docs.py` (L1 S3): an impossible date (`2026-13-45`) and
  a date with trailing text (`2026-12-04 by the developer`) join the bad-tag table.
- **F-20** `reference/upgrade-notes.adoc` (L1 S6): 0.24.0 asks consumer actions (a route at
  `…/{id}/collections` is shadowed; pyld through the new module) and has no note: add one from
  the changelog.
- **F-21** `evidence/page-check.md` (L2 W8): one row per page, the Page column as the path under
  `pages/`; ADR-006 to ADR-018 a row each; a row for `howto/linkml-from-diagrams.adoc`. M2's
  cold read says the page was read as source with its includes expanded by hand (L1 S5).
- **F-22** `architecture/open-decisions.adoc` row D-6 (L3 W2): the question cell's link and the
  "Now" cell name two ADRs; the question cell links ADR-011, as its "Now" cell does.
- **F-23** `adr/index.adoc` (L3 W3, L5 S): one table for ADR-001 to ADR-018, and the intro says
  ADR-006 to ADR-018 keep the date of the decision, not of the record.
- **F-24** `reference/upgrade-notes.adoc` 0.25.0 and 0.17.0 (L5 W2): the long sentences become
  lists.
- **F-25** ADR-006, ADR-009, ADR-010 and the log's D-4 cell (L4 W2): "(not started)" goes; the
  in-flight change is named as the one that will supersede or extend the record, without its state.
- **F-26** `howto/linkml-from-diagrams.adoc` (L5 W1): no time claim.

Under the floor (no change, with the reason):

- ADR-018 holds the four parts of one revision (L3 W1): D-13 asks for one record of
  `[#revision]`, and its parts point to ADR-011 to ADR-014.
- Counts and module lists on `architecture/index.adoc` (L4 W1): true today, checked; making
  `check-docs` count them is B16's kind of work.
- The decision text in the ADR, the index table, the archived log and `questions.adoc` (L4 W3):
  the log is the archive as it was; the questions follow ADR-001 to ADR-005's form.
- Upgrade notes repeat the changelog (L4 S): D-10 accepted it.
- `core.services.telemetry` until `module-size-and-layers` stage 3 (L4 W2, part): true today;
  that change edits the same sentences.
- `develop/agents.adoc` "L1, L2 and L3 are never combined" (L2 W9): the repository's rule
  (P-0005); this epic's grouped runs are the owner's instruction for it (D-16), not a change of
  the rule.
- `datetime.now(tz=UTC)` over `date.today()` (L3 S): ruff's DTZ rule; F-18 replaces the line.
- The `#revised` anchor name on the "checked" rule (L3 S), `develop/agents.adoc` as reference (L3
  S, D-32 (c)), ADR-006's short title in the nav (L5 S), the scenario-map trace (L5 S), the
  map rows' order (L2 S10, the map check passes in `make check-all`).
- D-11 without an ADR (L1 S4): carried out by `toolkit-v1-foundation`; the "Now" cell says so,
  which is what D-13's accept asks ("or what superseded it" read as "or where it went").
- The `generation.adoc#revision` anchor is gone (L1 S7): no live link in the repository; links
  from outside land at the page's top.
- **D-33 (owner, 2026-12-05): the checker's one unmet item.** The checker (verdict fail, one
  item) found F-21 partly met: `architecture/generation.adoc` kept two rows in
  `evidence/page-check.md` (its check and the second pass). The owner chose to fix it with a
  full-gates run after it: the two rows are one (lead-fixed). The post-fix `make check-all` had
  failed `make check-map` on two scenario-map rows F-19 added under scenario names the spec does
  not have; both cases are malformed dates, which the row "a date in the future or malformed"
  already maps, so the two rows went (lead-fixed). GitNexus `detect_changes` against develop:
  "high" by file count (126 files, nearly all pages); the only code is `check_docs.py`, whose
  affected flows all start at its own `main`.

### Stage 1 review (PR #779; L1+L2 8 findings, L3+L4+L5 9 findings)

Accepted, re-labelled Critical:

- **F-1** `docs/tools/check_example.py:146` (L4 Warning, re-labelled): in tree mode, a sources
  line the regex misses (say, reformatted over several lines) is left as the pinned tag, so the PR
  gate passes while testing the release, not the checkout. Reason for the re-label: a false green
  of the check this stage adds. Fix: replace with `subn` and fail the step unless exactly one line
  was replaced; one test.
- **F-2** `user-manual/store-and-read.adoc:145` (L2 Warning, re-labelled): `kit = build_kit()`
  calls the helper this stage removed. Reason: a broken instruction on a product page. Fix
  (lead-fixed): `ServiceKit(...)` with the keywords the paragraph names, imported.

Checker (verdict fail, two items), decided by the owner on 2026-12-04:

- **D-20** Task 1.5's "every code block is an include" means every block that shows a file; the
  shell commands the reader types stay literal (carried out by two cold reads; `try_it.py` makes
  the same calls on every PR). Task 1.5's accept line amended.
- **D-21** F-2 writes the full `ServiceKit(...)` call on `store-and-read.adoc`, not a placeholder.
- **D-22** The lead files the two toolkit issues (the activity classes of D-19; the `rules`
  default of task 1.3) and links them from the open issues: #781 and #782.

Under the floor (Warnings and Suggestions, not fixed in this stage; the reason for each kept is
that no example or reader meets it today and the floor fixes Critical only):

- `check_example.py:138` an unknown `token_check` key raises a bare `TypeError`; the config is
  the repository's own.
- `check_example.py:88-90` a TOML body with a boolean or null renders invalid Python (both runs);
  no example sends one. Candidate for the stage 4 or B16 tooling pass.
- `check_example.py:154` the `uv sync` reason names a lock even for a git-source example.
- `release-please-config.json:31` the tag move has no unit test: RISK-4, checked at the first
  release by the release PR's `check-docs` (Example 2 of the design); M4 records it.
- D-19 (L3, "workaround" read): the L1+L2 run reads the import as correct modelling; the gap is
  the toolkit's, an open issue for the owner (tasks.md), not worked around in code.
- Suggestions: toy defaults in the generic runner; the key file name in three files; two regexes
  over the sources line; `REPO_ROOT` not TOML-escaped; the temp copy also copies `generated/` and
  `migrations/`; `ci.yaml:90` job name still names the toy only; the PR job resolves first-api
  without a lock (network, upstream drift); T4 does not assert "Python and uv only";
  `check_example_pin` on a missing file raises instead of a FAIL line.
