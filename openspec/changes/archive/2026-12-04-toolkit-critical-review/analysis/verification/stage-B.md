# Verification, stage B

Task 3.5, verifier V2 (D-12, DEC-11). V2 wrote none of the documents checked here. Pin
`1431881bb`; reads were made in the worktree at `f944e3c24`, whose code, docs and specs equal the
pin (`git diff --stat 1431881bb HEAD -- rdf_persistence docs openspec/specs` shows only
`docs/rules/`).

How the check succeeds or fails (R-0003): each sampled finding gets a verdict from its own
evidence, re-read at the pin; a document is accepted with at most one `wrong` and no
`unverifiable` (README "Verification").

## 1. `docs-inventory.md` (M4)

### Sample method

- Findings: 15 (F-DOC-001 to 015). None is `critical`. Three are `high` (F-DOC-003, 004, 005), all
  taken. F-DOC-001 (`info`, `refuted`) is taken as the brief requires. The other six come from the
  nine `medium` and `low` findings (002, 006, 007, 008, 009, 010, 011, 012, 015), drawn with
  `random.Random(20261203).sample(list, 6)` in `python3`: 002, 006, 007, 009, 010, 015.
- Rows: 5 of the 89 inventory rows, drawn with the same generator right after the findings:
  `architecture/generation.adoc`, `architecture/index.adoc`, `background/soa/angles/ddd.adoc`,
  `background/soa/variants.adoc`, `reference/http-api.adoc`.

### Findings

| Id | Severity | Verdict | What I re-read | Correct reading |
|---|---|---|---|---|
| F-DOC-001 | info (refuted) | confirmed | The six `xref:…#how-long-the-checks-take` links (`questions.adoc:530`, `develop/agents.adoc:41,166,229`, `develop/testing.adoc:181,314`); `develop/index.adoc:106` `== How long the checks take`; `docs/antora-playbook.yml:29-30` `idprefix: ''`, `idseparator: '-'`; no `:idprefix:` override on the page; `git log -S` shows the heading added in `f0a219577` (2026-11-06). The refutation holds: the id is `how-long-the-checks-take` | - |
| F-DOC-002 | low | confirmed | The six cited lines in the four archived files. Each holds a link whose target does not resolve: `agents.adoc#_the_gates` (×3; the section is `[#gates]` at `develop/agents.adoc:131`), `access.adoc#_grant_and_prohibit` (the heading at `user-manual/access.adoc:45` gets `grant-and-prohibit`), `howto/adopt.adoc` (missing; "Sweep a live tenant" is at `user-manual/files.adoc:238`), `develop/rdf-persistence.adoc` (missing) | Precision only: "four links" means four distinct targets in six occurrences. The last one is in a consumer's input file and points at a consumer page, so it is not strictly a link "into the docs" |
| F-DOC-003 | high | confirmed | `examples/getting-started/pyproject.toml:12` `tag = "v0.7.0"`; `VERSION` `0.27.0`; `git log -1 v0.7.0` 2026-11-19; `git tag` latest `v0.27.0`; `tests/generator/integration/test_getting_started_example.py:22-50`: the fixture runs the installed `rp-generate` `main` on a copy of the example, so the test uses the current code and never the pinned tag | - |
| F-DOC-004 | high | confirmed | `index.adoc:16` ("see it work" → getting started, ten minutes); `tutorials/getting-started.adoc:4-7,152-187` (in memory, prints the book, no serving); `user-manual/index.adoc:36` (serve is step 12); `tutorials/toy-service.adoc:17` (needs EA); `p4-landscape.md:340-342,378` and sources B1, B3, B7 at lines 460-466 | - |
| F-DOC-005 | high | confirmed | `index.adoc:6` promises TypeScript types. A search for `React` in the product pages finds only the verb (event-driven titles, `discussion.adoc:240`). The 17 product pages that name TypeScript describe its generation (`generate.adoc`, `generation.adoc`, `install.adoc:53`) or one sentence on the JSON it describes (`serve.adoc:358`); none shows client code | - |
| F-DOC-006 | medium | **wrong** | The inventory table, recounted with `python3` over its rows: 17 of the 55 product pages are `mixed`, right. `user-manual/store-and-read.adoc:788` "Changed in 0.3.0", `user-manual/change-model.adoc:47-53` "Upgrade notes", `howto/settings.adoc:219` "4. Moving from the old keywords": all right | 7 of the 13 user-manual pages are `mixed` (access, change-model, generate, iri-policy, model, serve, store-and-read), not 8. The rest of the claim stands |
| F-DOC-007 | medium | confirmed | `docs/tools/reference.py:1-6,38,59-64,80`; includes at `reference/index.adoc:28,35`, `reference/http-api.adoc:331`, `user-manual/generate.adoc:422`; `tests/dump_openapi.py` exists; `pyproject.toml:53` `rp-uml2linkml`; `user-manual/generate.adoc:208-247` (fragment format); `architecture/models.adoc` holds diagrams only | - (see Unexpected on the diagram count) |
| F-DOC-009 | low | confirmed | `find …/background/soa -type f`: 34; `questions.adoc` has no `background/` link; all 34 pages carry "not a commitment" (`grep -L` lists none without it); `nav.adoc:60-66`: a "Background: state of the art" section in the same navigation | Line precision only: the section header is `nav.adoc:60`, the entries start at 61 |
| F-DOC-010 | medium | confirmed | No `llms.txt` or `MCP` in any page outside `background/`; `develop/agents.adoc`, `develop/testing.adoc` are the agent pages; `p4-landscape.md:380` F-P4-020 names Directus, TerminusDB, Supabase | - (F-P4-020's own sources are partly marked `unverified` in P4; that is P4's evidence, not this finding's) |
| F-DOC-015 | medium (merged) | confirmed | `tutorials/toy-service.adoc:4,17` (EA to draw the model); `tutorials/getting-started.adoc:4-7` (LinkML, in memory) and 168-187 (ends without serving). No tutorial serves a LinkML-first model | - ("a commercial Windows tool" is outside knowledge, not evidence cited; it does not carry the claim) |

### Rows

| Row | Quadrant fits | `:page-revised:` | Code at the pin | Verdict |
|---|---|---|---|---|
| `architecture/generation.adoc` | yes: explanation with a decision section (`== The decision (O-1)`, `== Revision of 2026-11-05`), a history and a short how-to (`== How an application adopts it`) | none: right (0 markers) | `rdf_persistence_generation/extensions/` holds every file the page's table lists (`pydantic_split`, `pydantic_validators`, `typescript`, `shacl`, `shacl_constraints`, `jsonld_context`, `mermaid`, `asciidoc`), `components.py`; `rp-generate` at `pyproject.toml:51`; `testkit/guards.py` | confirmed |
| `architecture/index.adoc` | yes: explanation plus `== Public API and theme map` (reference) | none: right | `MessageBus` at `messaging/services/messagebus.py:110`, `bootstrap` at `:299` | confirmed |
| `background/soa/angles/ddd.adoc` | yes: explanation (landscape, options, verdict) | none: right | n/a; banner "Background, not a commitment" present | confirmed |
| `background/soa/variants.adoc` | yes: explanation (variants, approaches, choosing) | none: right | n/a; banner present | confirmed |
| `reference/http-api.adoc` | yes: reference (token, routes, headers, bodies, problems, event stream) | none: right | `api/entrypoints/router.py`, `problems.py`; SSE route `add_events_route` from `api/entrypoints/sse.py`, wired at `router.py:1155` | confirmed |

### Counts

Findings: 10 sampled; 9 confirmed, 1 wrong, 0 unverifiable. Rows: 5 sampled, 5 confirmed.

### Verdict

**accepted** (one `wrong`, no `unverifiable`).

### Unexpected

- The summary's audience table (adopter 44; contributor 8 plus 34; agent 2; all 1) does not match
  the inventory rows, which give adopter 42, contributor 43 (9 plus 34), agent 2, all 2
  (`index.adoc` and `questions.adoc`). Recounted with `python3` over the rows.
- The summary calls the user manual "13-step"; its table numbers the steps 1 to 14
  (`user-manual/index.adoc:27-38`), over 13 pages.
- The generated-reference table says the class diagrams cover "9 modules". There are 9 partials,
  but `architecture/models.adoc` includes 8 of them; `rp_prefixes.mmd` is included nowhere on that
  page.
- `grep -rl ':page-revised:'` returns 15 files: the 14 pages plus `develop/agents.adoc`, which
  states the rule. F-DOC-008's 14 is right; the command needs that caveat.

### Open questions (R-0012)

- F-DOC-006: should M4 correct "8" to "7" before the catalogue uses it? Recommended: yes, a
  one-word fix, since a figure that is wrong against its own table weakens the finding.
- The audience counts in the summary: correct them from the rows (recommended), since the
  docs-rewrite EPIC will size its work on them.

## 2. `p2-history.md` (M3)

### Sample method

19 findings (F-P2-001 to 019). None is `critical`; one is `high` (F-P2-001), taken. F-P2-014 is
`info` and outside the draw. The other nine come from the 17 `medium` and `low` findings (002 to
013 without 001, 014; and 015 to 019), drawn with `random.Random(20261205).sample(list, 9)` in
`python3`: 002, 004, 008, 009, 011, 012, 016, 018, 019. For the drift findings (004, 011, 012,
016, 018) I read both sides: the change's text and the code or page at the pin. The two nightly
runs were re-read with `gh run view` (read only).

### Findings

| Id | Severity | Verdict | What I re-read | Correct reading |
|---|---|---|---|---|
| F-P2-001 | high | confirmed | `gh run view 46978161565` and `47017650365 --log-failed`: both Nightly on `develop` (2026-12-02 21:47, 2026-12-03 02:11), `FAILED tests/generator/unit/test_lock_step.py::test_a_reset_is_accepted_… - Timeout (>120.0s)`, `1 failed, 2707 passed, 1 xfailed`; `gh run list`: the three runs before are green; `pytest.ini:19-21` (`timeout = 120`); the test came in `242b2ff1a` (2026-12-02, `--reset-lock`, generation-across-targets); `.github/workflows/ci.yaml:5-9,44-87` (no generator job); `A/2026-11-18-generator-package/proposal.md:115-119` (DEC-9: on every PR) | - |
| F-P2-002 | medium | confirmed | `develop/testing.adoc:104-108` ("It leaves the slow tests out too"); `Makefile:287-289` (`-m "(unit or feature or integration) $(NOT_QUARANTINE)"`, no `not slow`; only `test-unit-ci` at `:269-271` drops slow); `test_lock_step.py:477` `@pytest.mark.slow` | - (the timeout would trip wherever the test runs; the lane is where it runs unattended, which is what the claim says) |
| F-P2-004 | medium | confirmed | Change side: `A/2026-11-05-soa-python-rdf-orm/proposal.md:120-121` (DEC-21 `strict`, `warn`/`allow`); `background/soa/decisions.adoc:49-51` still states it. Code side: `session.py:1363` `transaction(`, `:1400` `class Transaction`; no `commit_policy` or `CommitPolicy` in `rdf_persistence`; no `DEC-21`, `ADR-12` or "commit policy" anywhere in `A/2026-11-13-atomic-commit/` | - (stronger than stated: `A/2026-11-17-manual-revision-notes/inputs/analysis.md:418` lists "DEC-21: strict commit" as in force four days after atomic-commit) |
| F-P2-008 | medium | confirmed | `A/2026-11-28-kit-api-gaps/design.md:188-194` (D-9, generator lane skipped); `A/2026-11-28-listing-curie-filter/design.md:181-186` (D-8, lanes stopped, admin merge without CI); `A/2026-11-28-typescript-toolkit-reconcile/tasks.md:10` (`--admin`); `A/2026-11-28-workflow-assignees/design.md:344-346` (D-14); `A/2026-11-28-consumer-write-rules/design.md:539-542` (D-25) | - (all five fall on 2026-11-27 and 28: "routine" means a pattern of those days, not of the month) |
| F-P2-009 | low | confirmed | Each of the eleven cited `tasks.md` ranges: ten hold unticked boxes (`[ ]`) for lead, gate, PR or stage items of archived changes; `A/2026-11-30-family-filters-follow-ups/tasks.md:20-22` is `[x] 2.4b` with "Not done here, moved to #594" | - |
| F-P2-011 | medium | confirmed | `AGENTS.md` principle 1 (`entrypoints → services → adapters → domain`); `.importlinter:25-26` themes-layered "entrypoints \| adapters > services > domain"; `.importlinter:168-177` uml-layers "entrypoints > services > adapters > models"; `A/2026-12-01-uml-layers-direction/proposal.md:17,29-31` (DEC-2: the library waits for #630) | - |
| F-P2-012 | medium | confirmed | Change side: `A/2026-12-01-toy-service-without-workarounds/proposal.md:1-3,20-30` (the two workarounds: hand-written transition route #552, signer key #553; re-scope moves the tutorial rewrite to #597). Page side: `tutorials/toy-service.adoc:279` `TokenSigner(roles_claim=…)`, `:343` `@app.post(".../moves")` still there | - (the tutorial was left by the owner's recorded re-scope of 2026-11-30, not by oversight; the finding's "left them" is true, its tone suggests an omission) |
| F-P2-016 | low | confirmed | `A/2026-12-02-review-floor-sweep/proposal.md:95` (DEC-9 one rule), `:211` (`_most_specific`, "older, stricter second rule", #694); `collaboration/services/aggregate_validators.py:270-272` `_most_specific`; `schema/services/specificity.py:24` `most_specific` | - |
| F-P2-018 | low | **wrong** | Prefix side: `A/2026-12-02-tenant-prefix-registry/proposal.md:66` (400) and `:165-166` (422, "for the owner to validate"): right. Catalogue side: `A/2026-12-03-catalogue-port/proposal.md:190`: DEC-5 refined so the identifier is matched exactly, labels and marked slots still by contains; Why "Q-13", which `design.md:6,179` names as the developer's round-4 answer (D-14 "DEC-5 as refined by Q-13"); state "built (#731)", no owner validation pending | One delivered behaviour waits for the owner (the 422). The lookup change came from the owner's own answer Q-13 and touches the identifier only; labels and marked slots still match by contains |
| F-P2-019 | medium | confirmed | `A/2026-11-28-ci-minimal-gate/proposal.md:19-21` (generator lane 14:32, run of 2026-11-27); the two nightly logs: `1682.44s (0:28:02)` and `1666.55s (0:27:46)`; causes: `A/2026-11-25-consumer-friction/design.md` D-9 (`typescript._with_served` three times per toy, +47 % per generation; D-7 is the earlier, corrected reading) and `A/2026-11-28-consumer-write-rules/design.md:443-461` (D-15, the toy importing `rp_api_entrypoints`) | - (test count also grew, 1,838 to 2,707, which the finding does not mention) |

### Counts

10 sampled; 9 confirmed, 1 wrong, 0 unverifiable.

### Verdict

**accepted** (one `wrong`, no `unverifiable`).

### Unexpected

- `A/2026-11-17-manual-revision-notes/inputs/analysis.md:420` reads DEC-37 as "no hand-written
  domain classes", in force. DEC-37 has two halves (`soa-python-rdf-orm/proposal.md:175-179`): the
  typed companion `Person_` over `Field`, and generator-only domain packages. F-P2-005 (not
  sampled) and drift D2 name only the first; the second appears to hold. M3 may want to say which
  half was dropped.
- Section 5 D20 carries the same error as F-P2-018 ("for the owner to validate" on both).
- The three green Nightly runs listed before the red ones are all on 2026-12-02 morning, so
  "red since 2026-12-02" is right to the evening run.

### Open questions (R-0012)

- F-P2-018 and D20: correct to one behaviour awaiting the owner. Recommended: yes; the catalogue
  row would otherwise ask the owner to confirm what the owner already decided.
- F-P2-012: soften "left them" to "deferred them to #597 by the owner's re-scope"? Recommended:
  yes, so the finding does not read as a delivery failure.

## 3. `p3-declared.md` (M5)

### Sample method

15 findings (F-P3-001 to 015). None is `critical` or `high`. Four are taken as the lead required:
the three `contradicts` cases, F-P3-002 (the hook), F-P3-006 (layer direction, #630) and F-P3-007
(nightly and slow tests), and F-P3-003, which carries the refuted P1 claim NFR-flexibility-02. The
other six come from the remaining nine `medium` and `low` findings (004, 005, 008 to 012, 014,
015), drawn with `random.Random(20261207).sample(list, 6)`: 005, 008, 011, 012, 014, 015. The two
`info` findings (001, 013) are outside the draw.

### Findings

| Id | Severity | Verdict | What I re-read | Correct reading |
|---|---|---|---|---|
| F-P3-002 | low | confirmed | `openspec/specs/rp-developer-checks/spec.md:101-109` ("The repository's Claude Code settings SHALL run a `PreToolUse` hook …"); `.claude/settings.json` keys: `$schema`, `attribution`, `includeCoAuthoredBy`, no `hooks`; `git ls-files .claude` holds no hook script; `AGENTS.md:71-72` "this repository ships none of its own" | - |
| F-P3-003 | medium | confirmed | `session.py:99` imports `SparqlCatalogue`; `:666-669` the `catalogue` property, typed `SparqlCatalogue`, builds `SparqlCatalogue(self._store, self._database, self._registry)` on every access; nothing in `__init__` (`:655-664`) takes a catalogue; `rp-catalogue/spec.md:13-19` "… through the Catalogue port, whose only adapter is SPARQL". The refutation of NFR-flexibility-02's "can replace" half holds, and the spec promises no replacement | - |
| F-P3-005 | medium | confirmed | `router.py:873-879`: `create` depends on `gate.caller` only, while the routes beside it depend on `gate.tenant(Action.…)`; `TenantApi.create` (`router.py:654-662`) checks no action; `rp-access/spec.md:8-13` ("Before every handler … anything not permitted SHALL be denied"); `rp-service-api/spec.md:170-176` (root validators run on create); a search of the specs for tenant creation finds no rule on who may create | - |
| F-P3-006 | low | confirmed | `AGENTS.md:49-53`; `rp-package-boundaries/spec.md:25-31` (`entrypoints \| adapters > services > domain`); `.importlinter:26`; `architecture/index.adoc:523`; `develop/index.adoc:41` | - (`AGENTS.md:51-53` names the gap and #630 itself, so it is a known divergence, not a hidden one) |
| F-P3-007 | low | confirmed | Same evidence as F-P2-002 in section 2: `develop/testing.adoc:104-108`; `Makefile:287-289` | - |
| F-P3-008 | low | confirmed | `rp-aggregate-store/spec.md:317` "The tenant root is recognised whatever the IRI's type"; `rp-service-api/spec.md:1236` "A collaboration and a session name their tenant", `:8` "One generic router serves every aggregate type"; `grep -c '^### Requirement:'` gives 59 for `rp-service-api` | - |
| F-P3-011 | low | **wrong** | The 12 rows with `built, declared, undocumented` in `requirements-catalogue.md` (recounted with `python3`: they are the twelve listed). Text searches of the product pages for each behaviour | At least two of the twelve have a docs page. FR-files-02: `user-manual/store-and-read.adoc:113` (`named_file_keys(keys)`: "the keys, of those given, that some graph of the tenant still names in `file_key`"). FR-transaction-04: `architecture/data-flows.adoc:570-579` (`GuardContext`, `rely_on`, and "built by hand, outside a transaction, checks no absence guard: its `rely_on_absent` raises"). NFR-compatibility-04 is stated in one sentence at `architecture/generation.adoc:655-656` ("each has a `py.typed`"). P3's limit, that `D` is judged from section headings, misses body text. At most ten are undocumented, and the two rows above should read `built, declared, documented` |
| F-P3-012 | low | confirmed | `rp-events/spec.md:57-65` (filtering only, no interval); no `access_ttl` or revocation timing in any spec; `api/entrypoints/sse.py:89-108`: `refresh` re-runs `gate.check`, `access_ttl=timedelta(seconds=sse.access_ttl_seconds)` | - |
| F-P3-014 | low | confirmed | `ls openspec/specs`: 27 entries, `README.md` among them, 25 `rp-*` and `soa-review`; `grep -c '^### Requirement:'` per folder: 338 in `rp-*`, 3 in `soa-review`, 341 in all | - |
| F-P3-015 | medium | **wrong** | `python3` over `tests/audit/scenario-map.csv` against every `### Requirement:` title: 16 requirements have no row, the same 16 the finding names. The code of three of them. The tests that name them | The count is right; "nothing proves them" is not. `tests/generator/unit/test_ext_shacl.py:55` `test_the_identifier_slot_gives_no_property_shape` tests "The identifier slot is never a property" (`rp-generation/spec.md:605-609`: "no generated shape SHALL hold a property shape for it"), and `tests/generator/unit/test_lock_adversarial.py:113` tests two slots sharing an IRI in the lock. The map files both under other requirements (`scenario-map.csv:5168`, `:1556`). What is missing is the map row, not always the test. The finding's recommendation ("map or add a test") already allows for this |

### Counts

10 sampled; 8 confirmed, 2 wrong, 0 unverifiable.

### Verdict

**not accepted** (two `wrong`; the rule allows one).

What a re-check needs: F-P3-011 recounted with page bodies searched, not headings only, and the
catalogue statuses of FR-files-02 and FR-transaction-04 (and NFR-compatibility-04 if a sentence
counts) corrected. F-P3-015 restated as "16 requirements have no scenario-map row; at least two are
tested under another requirement". Both are local corrections; the three contradictions and the
NFR-flexibility-02 refutation stand.

### Unexpected

- `SparqlCatalogue` lives in `persistence/services/`, not in an adapters layer, although
  `rp-catalogue` calls it the port's adapter. P1 and P3 do not mention this.
- The catalogue parse has to treat `\|` inside a cell as text. NFR-maintainability-14's evidence
  holds `entrypoints \| adapters`, and a naive split on `|` moves its status into the wrong column.

### Open questions (R-0012)

- Should P3 search page bodies for every `built, declared, undocumented` row before the catalogue
  is final? Recommended: yes. The two misses found here came from 12 rows, so the 222
  `documented` rows are less at risk than the 12.

## 4. `requirements-catalogue.md`: ten rows (M5 statuses)

### Sample method

277 rows (222 C+S+D, 12 C+S, 3 C+D, 8 C only, 3 declared-unbuilt, 26 historical-only, 3
contradicts: recounted with `python3`, `\|` treated as text). Stratified draw with
`random.Random(20261209)`: one `choice` each from `built only`, `declared, unbuilt`,
`historical only` and `contradicts`, then `sample(6)` from `built, declared, documented`. For each
row I checked: C (the symbol exists at the pin), S (the requirement title exists in the spec), D
(the page or section covers it), H (the archived change intended it), and whether the Status follows
D-4.

### Rows

| Id | Status | Verdict | What I re-read | Correct reading |
|---|---|---|---|---|
| NFR-performance-efficiency-03 | built only | confirmed | C: `rdf_persistence/__init__.py:251` `_LAZY_MODULES`, `:337` `__getattr__`. No spec requirement on the library's lazy imports (`rp-testkit/spec.md:102` covers the testkit only). No product page mentions lazy loading. C alone gives `built only` | - |
| FR-persistence-91 | declared, unbuilt | confirmed | H: `A/2026-11-05-soa-python-rdf-orm/proposal.md:120-121`; D: `background/soa/decisions.adoc:49-51`; no `commit_policy` in `rdf_persistence`. D without C gives `declared, unbuilt` | - (the D page carries the banner "Background, not a commitment". Whether such a page "declares" is for the owner; by D-4 as written the status follows) |
| FR-tenancy-92 | historical only | **wrong** | H: `A/2026-11-14-app-level-data/proposal.md:92-99` is the change's **No-gos** list (no grants, no generic routes, no sweep or dump of the application database), and `:156-158` repeats "Not built, as the No-gos say". `:59-67` DEC-2 and DEC-3 reject grants and an `/app` router ("a later change if asked"). No `/app` route in `router.py` | The archived change excluded these capabilities; it did not intend them. D-4's `historical only` is "a capability an archived change intended". The H evidence supports "deferred by a no-go", not intent. Either drop the row or mark its H source as a no-go so P5 does not read it as lost scope |
| NFR-maintainability-08 | contradicts | confirmed | S: `rp-developer-checks/spec.md:101-109`; C: `.claude/settings.json` has no `hooks`; D: `AGENTS.md:71-72`. S against C and D gives `contradicts` | - |
| FR-tenancy-09 | built, declared, documented | confirmed | C: `api/entrypoints/kit.py:967` `require_application`, `:985` `application_session`, `:996` `application_iri`; `tenancy/services/tenancy.py:274` `Tenancy.application_session`. S: `rp-tenancy/spec.md:259`, `rp-access/spec.md:75`. D: `howto/application-data.adoc` "== 3. The three calls of the service kit" | - |
| NFR-flexibility-02 | built, declared, documented | confirmed | C: as F-P3-003 (`session.py:99,666-669`); S: `rp-catalogue/spec.md:13`; D: `howto/summaries-lookup-and-streams.adoc`. Sources and Status are right for the port half | - (the Statement still carries P1's "an index-backed catalogue can replace the SPARQL one", which the evidence column refutes. Cut the Statement to what is built, or the row reads as built and declared when half of it is neither) |
| FR-listing-08 | built, declared, documented | confirmed | C: `persistence/services/listing.py:75` `MAX_HOPS = 3`; S: `rp-service-api/spec.md:478`, `rp-aggregate-store/spec.md:452`; D: `reference/http-api.adoc:286` "=== Filters through references" | - |
| FR-transactions-02 | built, declared, documented | confirmed | C: `router.py:698-700` (`max_roots`, `CommitTooLarge`), `:744-745` ("an aggregate is written once per transaction"); `mapper.py:174` `max_roots`. S: `rp-aggregate-store/spec.md:286`. D: `architecture/commits.adoc:136` and `:160` "Batch mode is many commits, not one" | - |
| FR-transactions-01 | built, declared, documented | confirmed | C: `router.py:678` `transactions`, `:720` `_plan`; `api/services/aggregates.py:311` `write_all` (the row's bare `aggregates.py` resolves only there). S: `rp-service-api/spec.md:1132`, `:1377`. D: `user-manual/serve.adoc:363` "=== Write several aggregates at once" | - |
| FR-testkit-11 | built, declared, documented | confirmed | C: `testkit/fakes.py:81` `on`, `:257` `hold`, `:305` `after_read`, `:207` `FakeStore`. S: `rp-testkit/spec.md:273`, `:283`, `:406`. D: `user-manual/test.adoc:235`, `:265`, `:296` | - |

### Counts

10 rows; 9 confirmed, 1 wrong, 0 unverifiable.

### Verdict

**accepted** (one `wrong`, no `unverifiable`).

### Unexpected

- Section 3's F-P3-011 check shows two rows with a status this sample did not draw that are wrong:
  FR-files-02 and FR-transaction-04 are documented, so they should read `built, declared,
  documented`.
- FR-tenancy-92's pattern (a no-go read as intent) may repeat in other P2-origin rows. I did not
  check the other 25 `historical only` rows.

### Open questions (R-0012)

- FR-tenancy-92 and any other P2 row taken from a No-gos list: (a) drop them; (b) keep them as
  `historical only` with the H evidence marked "no-go"; (c) add a D-4 status for deferred no-gos.
  Recommended: (b). It keeps the record for P5 at no cost to D-4, and the owner can still drop
  them later.
- The NFR-flexibility-02 Statement: restate it to the built half (recommended), or mark the row
  `contradicts`. The code and the spec agree, so `contradicts` does not fit.
