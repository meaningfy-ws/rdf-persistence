# Stage A verification (V1)

Verifier V1, task 2.6, under design.md D-12 and DEC-11. Every check was made against the pinned
commit `1431881bb` in the worktree. Before reading anything I ran
`git diff --stat 1431881bb HEAD -- rdf_persistence rdf_persistence_generation tests .test_durations ruff.toml Makefile docs`.
The only difference it shows is in three `docs/rules/` notes, and no sampled finding cites them.

**Success** means every sampled finding gets a verdict, and each verdict comes from evidence I
re-read or re-derived myself. A count copied from a member's report does not count. **Failure**
means a verdict that rests only on the member's own output, or a sample that I picked by hand.

## p0-baseline.md (M3)

### Sample

The document has 17 findings: no `critical`, 2 `high`, 8 `medium`, 3 `low` and 4 `info`. I took
both `high` findings, F-P0-001 and F-P0-002. To reach ten, I drew eight of the eleven `medium` and
`low` findings at random with
`python3 -c "import random; random.seed(20261203); print(sorted(random.sample(pool, 8)))"`.
The pool was F-P0-003, 004, 005, 006, 009, 010, 011, 012, 013, 014 and 017. The draw returned
003, 005, 009, 010, 011, 013, 014 and 017.

For the complexity metrics, I aggregated M3's saved radon output (`temp/M3/complexity.txt`) per
module. I then recounted the three cited modules myself with radon's library
(`radon.complexity.cc_visit` on functions and methods). I did not use the `radon` CLI, because
the repository's `pyproject.toml` makes it crash. My recount gives the same figures as M3's.

### Table

| Id | Severity | Verdict | What I re-read | Correct reading (if wrong) |
|---|---|---|---|---|
| F-P0-001 | high | confirmed | `wc -l` gives `session.py` 2,235 lines; the next module, `router.py`, has 1,172 (ratio 1.91). radon recount: 119 functions and methods, summed CC 334, 16 rank-B blocks; the highest summed CC of any module in `temp/M3/complexity.txt` (the next is `schema_structure.py` at 270). `git log --follow --no-merges 1431881bb`: 104 commits; 41 by path. 104 is the top row of `temp/M3/churn_follow.txt` | |
| F-P0-002 | high | confirmed | My own `ast` import walk and line count (manifest outputs and `generated/` excluded): `api` has 7,227 hand-written lines, the largest theme; it imports 12 themes, all but `testkit` (`testkit` imports 11). `wc -l`: router 1,172, kit 1,002, openapi 980, documents 949. `--follow` commits: 70, 89, 54, 49. radon: `documents.py` summed CC 265 | |
| F-P0-003 | medium | confirmed | `ruff.toml:20` selects `C90`, and `:37-38` sets `max-complexity = 10`. `Makefile:428-429` runs xenon with `--max-absolute B`, excluding `generated/`. `temp/M3/cc.txt`: the CC histogram tops out at 10, with 46 blocks at 10 (24 + 22) and 107 at 9 or 10 (60 + 47); no block is C or worse | |
| F-P0-005 | medium | confirmed | `wc -l`: `tenancy.py` 1,047 lines, `iris.py` 785. `git log --follow` against path-only commits: tenancy 61 against 13, iris 42 against 6. radon recount: `iris.py` summed CC 205 | |
| F-P0-009 | medium | confirmed | `json.load('.test_durations')`: 7,601 ids, all under `tests/unit/`, 2,828.7 s in total. `tests/unit/api` takes 1,571.7 s (55.6 %). `test_router.py` 380.7 s plus `test_allowed_actions_adversarial.py` 293.5 s make 23.8 %. 729 ids take 1 s or more, 2,101.9 s in all (74.3 %) | |
| F-P0-010 | medium | confirmed | `develop/testing.adoc:101-102`: "The PR gate (`ci.yaml`) runs ... `make test-feature`, a few minutes in all". `gh run view 47197226926` (head `f944e3c24`, 2026-12-03, success): the Feature tests (BDD) job took 16.8 min | |
| F-P0-011 | medium | confirmed | `gh run view 46870852396`: Generator tests 27.3 min (M3 has 27.2, a rounding difference), the longest job in the run. `46978161565`: Generator tests failed at 28.7 min. `gh run list --workflow nightly.yaml --limit 3`: two failures (`47017650365` on `main`, `46978161565`) and one success | |
| F-P0-013 | medium | **wrong** | `wc -l`: 425 + 409 + 402 = 1,236 lines, which is correct. The claim fails on "this repository's own" tooling. The three module docstrings and `docs/modules/ROOT/pages/user-manual/test.adoc:376` ("Test control for your project", lines 382-435) present the tooling as a documented consumer feature. A project supplies its own classifier to `changed_tests`, and consumers are told to run their tests through `run_queue` (`questions.adoc:225`). M3 inferred the tooling's purpose from the file names, and that evidence cannot carry the claim | The `testkit` ships 1,236 lines of test-control tooling (`run_queue`, `changed_tests`, `selection_data`) as a documented consumer feature (`user-manual/test.adoc` "Test control for your project"). Whether it belongs in the library is a scope question, not a leak of internal tooling. Severity is closer to `low`, or `info` |
| F-P0-014 | low | confirmed | My own `ast` walk of `/adapters/` files for absolute imports of `.services` modules: 20 statements in 7 modules (jwks 5, zitadel 4, `_http` 1, redis_events 5, s3 2, fuseki 1, sparql_protocol 2). Five of the 20 fall in `jwks.py:23-29` (generated services and settings, `tokens`, `core.services` HTTP settings, `iris.services`). The `.importlinter` contract `themes-layered` reads "entrypoints \| adapters > services > domain", so it allows these imports | |
| F-P0-017 | low | confirmed | `gh run view 46978161565`: unit shards 7.2 to 12.4 min, ratio 1.72 (M3 has 12.3, a rounding difference). `46870852396`: 6.7 to 11.0 min, ratio 1.64. `git log -1 1431881bb -- .test_durations`: `6ae9c6432`, 2026-11-22 | |

### Counts

9 confirmed, 1 wrong (F-P0-013) and 0 unverifiable. The severity of F-P0-013 is too high; it is
mis-graded under D-3.

### Verdict

**accepted**: 1 wrong (the limit is one) and no unverifiable.

## p1-code-api-generator.md (M2)

### Sample

The document has 27 findings: no `critical`, 3 `high`, 11 `medium`, 6 `low` and 7 `info`. I took
all three `high` findings: F-P1B-001, 002 and 013. The lead asked for the two security-flavoured
findings to be checked as a priority, so I added F-P1B-005 (`medium`) and F-P1B-011 (`low`)
next. I drew the last five at random from the other thirteen `medium` and `low` findings, with
`random.seed(20261203); sorted(random.sample(pool, 5))`. The pool was F-P1B-003, 004, 006, 008,
009, 010, 014, 015, 017, 018, 020, 021, 022, 024 and 026. The draw returned 003, 006, 009, 024
and 026.

None of the ten sampled findings depends on a test name. Two findings outside the sample cite
tests, and I checked that both tests exist:
- F-P1B-015: `tests/generator/unit/test_ext_asciidoc.py:487`
  `test_t9_an_invalid_workflow_file_fails_the_step_naming_it_and_stages_nothing`;
- F-P1B-023: `tests/unit/api/test_events_route.py:122`
  `test_a_grant_removed_while_following_ends_the_stream_at_the_next_event`.

### Table

| Id | Severity | Verdict | What I re-read | Correct reading (if wrong) |
|---|---|---|---|---|
| F-P1B-001 | high | confirmed | `ast` count of `ServiceKit` (`kit.py:159-1002`): 30 method definitions, 23 public methods and one property, `lookups`. The public methods cover the auth helpers (`require*`, `authorise`), `sweep_tenant`, `dump_tenant` and `restore_tenant`, `bucket_of` and `remove_with_files`, `lookup`, `receive`, `release_assignees*`, `set_grants` and `application_*`. `__init__` wires the services, which makes `ServiceKit` the composition root. "About thirty operations" overstates the public operations by about six, because the count of 30 includes private methods and `__init__`. The substance of the claim holds | |
| F-P1B-002 | high | confirmed | `wc -l` gives 949 lines. `ast` count of `Documents`: 55 method definitions and 2 properties. The public methods `parse`, `framed_body`, `expand` and `frame`, the private `_part_iri` and `_owned_parts`, `validate` (SHACL), `render`, and `summaries` with `summary_predicates`. `core/domain/media.py:15` lists seven representations | |
| F-P1B-013 | high | confirmed | `qea/database.py:95-114` opens the file with `immutable=1` or `mode=ro` and sets `pragma query_only=ON`. A grep for `insert into\|update t_\|linkml2uml\|to_qea\|write_qea` in both packages finds nothing. The only check on the EA path is `uml/entrypoints/cli.py` `--check`, which checks conventions, not drift between LinkML and a fresh conversion | |
| F-P1B-005 | medium | confirmed | `router.py:878-879` and `:913`: `POST /{segment}` depends only on `gate.caller`. `auth.py:31-40` `Gate.caller` only verifies the bearer token. `TenantApi.create` (`router.py:653-661`) calls `kit.tenancy.create` without an action check. In `tenancy.py:443-504`, the only refusal point before the database and bucket are made is `_run_validators(self._root_validators, ...)` at `:487` | Severity: under D-3, "risks ... a security breach" fits. Any token holder can create databases and buckets, which is a resource-exhaustion path. `high` at least; the lead or the owner should weigh `critical` |
| F-P1B-011 | low | confirmed | Transactions route: `router.py:930-936` gates on tenant `read`. `_plan` checks tenant `modify` for a create (`:734`) and `delete` or `modify` on the IRI (`:746`) for each other operation. Move route: `router.py:954-969` gates on aggregate `read`. The lead asked me to check the inner check myself: `Collaboration.transition` (`collaboration.py:228-245`) delegates to `Transitions.transition` (`transitions.py:72-122`). That method requires `read`, refuses when `modify` is prohibited, refuses a non-blank comment when `annotate` is prohibited, and in `_edge` (`:146-164`) raises `Forbidden` unless one of the edge's `transition_roles` is the caller's. An edge with no roles is therefore closed. The inner checks are there, so the gates are only weaker on the surface, and `low` is right | |
| F-P1B-003 | medium | confirmed | `ast`: `install_service` (`service.py:52-243`) has 1 positional and 23 keyword-only parameters; its docstring is 121 lines. `ServiceKit.__init__` (`kit.py:170`) has 21 parameters, all of them shared with `install_service`. The claim says "20 of them" and "about 150 lines"; both figures are slightly off, and the substance holds | |
| F-P1B-006 | medium | confirmed | `build_router` (`router.py:1134-1172`) mounts the context, tenant, prefix, events, lookup and per-aggregate routes. In `add_aggregate_routes`, service-written classes, including the stored-file class, get read routes only (`:1103-1104`). A grep of `rdf_persistence/api` for `.comment(`, `.assign(`, dump, restore, sweep or application routes finds no route: those operations exist only as `ServiceKit` methods | |
| F-P1B-009 | low | confirmed | `prefix_routes.py:30-44` imports nine private names from `openapi` (`_AUTHENTICATED`, `_BODY`, `_IN_A_TENANT`, `_WRITES`, `_body`, `_media`, `_problem`, `_ref`, `_success`), not ten. `:131-132` holds the function-local `from ...router import read_model`, with a comment naming the import cycle. The count is off by one; the substance holds | |
| F-P1B-024 | medium | confirmed | `aggregates.py:454-470` `_triples` calls `Documents.validate` for create (`:223`), replace (`:271`) and batch (`:391`). `documents.py:705-718` runs `_check` in `anyio.to_thread.run_sync`, which calls `validate_warm`. `shacl.py:1-19` and `:98-118` say the thread safety rests on a warm-up per shapes digest. The finding marks the cost as unverified itself | |
| F-P1B-026 | low | confirmed | `service.py:136-140` docstring: the generic `POST` creates on `default`, and another store needs `kit.tenancy.create(..., store=name)`. `TenantApi.create` (`router.py:657-659`) passes no store. The generated `TenantCreate` (`rp_api_entrypoints.py:181`) has `root` and `label` only | |

### Counts

10 confirmed, 0 wrong and 0 unverifiable. Three findings have small count errors that do not
change their claims: F-P1B-001 (30 counts every method, not 30 operations), F-P1B-003 (21
parameters and 121 docstring lines) and F-P1B-009 (nine private names). One severity is
mis-graded: F-P1B-005 should be `high` or above.

### Verdict

**accepted**.

## p4-landscape.md (M4)

### Sample

The document has 22 findings: no `critical`, 5 `high`, 10 `medium`, 4 `low` and 3 `info`. I took
all five `high` findings: F-P4-001, 002, 004, 006 and 013. I drew five more at random from the
fourteen `medium` and `low` findings, with
`random.seed(20261203); sorted(random.sample(pool, 5))`. The draw returned 003, 007, 009, 018
and 022.

For the matrix, I parsed the three tables and listed every cell that carries its own footnote,
leaving out the shared `[^llm]` note. That gave 96 cells. I drew five of them with the same seed.

All sources were read on 2026-12-03 with WebFetch. Each verdict rests on the page itself, not on
a search snippet. The one exception is marked in the table.

### Table

| Id | Severity | Verdict | What I re-read | Correct reading (if wrong) |
|---|---|---|---|---|
| F-P4-001 | high | confirmed | S2 (Supabase MCP): "The MCP server operates under the context of your developer permissions." D6 (Directus MCP security): "uses your existing permissions and access policy settings", and an OAuth token "still acts as the approving Directus user" | |
| F-P4-002 | high | confirmed | W17 (MCP 2026-07-28, authorization) says authorization is OPTIONAL; when it is used, a protected server "acts as an OAuth 2.1 resource server". Servers MUST implement RFC 9728 metadata and MUST validate the token audience (RFC 8707), and "MUST NOT accept or transit any other tokens". W18 (tools), "Stateful Tools": "MCP has no protocol-level session"; state lives in explicit handles, and "the server should validate the caller's authorization against the handle on every call"; `outputSchema` is optional | |
| F-P4-004 | high | confirmed | H3 (Hasura): `ModelPermissions` with a `filter`, keyed on session variables (`x-hasura-user-id`). R3 (PostgREST): the server switches to the user's role, and row-level security restricts rows. D3 (Directus): item permissions are filter rules, `$CURRENT_USER.id`, and policies are additive ("New in Directus 11"). None of the three pages mentions pagination. "Applied before pagination" rests on the survey, `angles/service.adoc:241`: "Policy as pre-pagination query filter | ... PostgREST; Hasura; sparql-parser | ... post-filtering breaks counts and pages". The survey is a cited source, so the claim is supported, but only through the survey | |
| F-P4-006 | high | confirmed | S6: `npx supabase gen types typescript ...` and `createClient<Database>(`. D2 (Directus `llms.txt`): "Advanced Types with the Directus SDK". W15 (LinkML generators): a "Typescript" generator is listed, but the page shows no version; the "1.12" comes from W14, which this finding does not cite | |
| F-P4-013 | high | confirmed | W4 is a Working Draft of 2026-11-20. Section 4.1 lets implementations "use HTTP authentication mechanisms or other implementation-defined mechanisms", and the word "authorization" does not appear; Appendix D (Security Considerations) reads "TODO". The survey page `semantic-works.adoc:40` and `:51` describes sparql-parser as an authorizing proxy in front of the store | |
| F-P4-003 | medium | confirmed | S2: `read_only=true`, `project_ref` scoping, `features` ("Enable only specific tool groups"), manual approval, and prompt injection called "the primary attack vector unique to LLMs". D6 advises "Keep 'Allow Deletes' disabled" but does not state the default, and describes hidden instructions in content (prompt injection) without calling it the main risk. The default comes from the Directus installation page, which the finding does not cite (`directus.com/docs/raw/guides/ai/mcp/installation.md`): "Allow Deletes ... Default: Disabled". The claim holds; "both name prompt injection as the main risk" is true of Supabase only | |
| F-P4-007 | medium | confirmed | S5: row-level security on objects, signed URLs, "Resize, compress, and transform", TUS resumable uploads. D2: "Upload Files", "Access Files", "Transform Files". W3 (LDP, Recommendation 2015-02-26): a Non-RDF Source with an RDF description linked by `describedby` (5.2.3.12) | |
| F-P4-009 | medium | confirmed | T2: "every commit appends a new delta layer", "time-travel to any previous state", diff at document or triple level, branch and merge. D4: the activity feed records Create, Update, Delete, Comment and Login, but not changes made directly in the database. W10 (PROV-O, Recommendation 2013-04-30): `prov:wasRevisionOf`, a sub-property of `wasDerivedFrom` | |
| F-P4-018 | medium | confirmed | B1 (Django 6.1): Tutorials, Topic guides, Reference and How-to are separate sections; tutorial part 1 (`intro/tutorial01`, linked from B1) ends with `runserver` and "Hello, world" in the browser. B3: Learn and Reference are separate sections; First Steps (`tutorial/first-steps`, linked from B3) runs `fastapi dev` and shows `{"message": "Hello World"}`. B7: `ddn run docker-start` runs the supergraph locally, but the quickstart's last step deploys to Hasura DDN. The claim holds, but the running result appears one page below the cited Django and FastAPI pages | |
| F-P4-022 | low | confirmed | S5: vector buckets "Store embeddings and run similarity search for semantic matching, AI, and RAG", using "HNSW indexing, distance metrics, and metadata filtering" | |

### Matrix spot check (five cells)

| Row | Area | Cell | Verdict | What I re-read |
|---|---|---|---|---|
| Hasura DDN v3 | 9 events | partial[^ha9] | confirmed | H4, read directly rather than through a snippet: Subscription ✅, Event Trigger "WIP", Cron Trigger ❌ ("cron triggers are not supported"). H1, the docs index, does not mention any of them; the cell rests on H4 |
| semantic.works | 13 API surfaces | partial[^sw13] | confirmed | L1 `semantic-works.adoc:2`, `:20`, `:39` and `:51`: JSON:API from mu-cl-resources, and SPARQL through the sparql-parser authorizing proxy. No GraphQL or MCP is named |
| PostgREST (stable) | 3 transactions | yes[^pr3] | **wrong** | The footnote admits the Transactions page "was not read in detail", so it cannot support `yes`. I read the page (`docs.postgrest.org/en/stable/references/transactions.html`). Each request runs in one transaction, READ COMMITTED by default, and the server-side setting `db-tx-end` (or a Prefer preference) can end it in rollback. The page has no transaction across requests and no ETag or If-Match. Correct reading: `partial` (single-request transactions, with no optimistic concurrency) |
| Directus 12.7.0 | 4 validation | yes[^di4] | confirmed | D3: "Use filter rules to validate field values when an item is created or updated"; field presets |
| Supabase | 12 search | partial[^sb12] | confirmed | S5: vector buckets with HNSW. The footnote itself says Postgres full-text search was not checked, so `partial` is the cautious grade |

### Counts

Findings: 10 confirmed, 0 wrong and 0 unverifiable. Matrix cells: 4 confirmed and 1 wrong
(PostgREST, area 3). No severity is plainly mis-graded.

Several findings are supported only partly by the source they cite, and fully only with a second
page:
- F-P4-003: the Directus deletes default is on the installation page;
- F-P4-004: "before pagination" comes from the survey;
- F-P4-018: the running results are on the tutorial pages.

### Verdict

**accepted**. D-12 counts findings, not matrix cells. The PostgREST cell should be corrected to
`partial`, and its footnote shows a pattern: an `[^…]` note that admits it was not read should
carry `u`.

## p1-code-library.md (M1)

### Sample

The document has 30 findings: no `critical`, 3 `high`, 15 `medium`, 7 `low` and 5 `info`. I took
all three `high` findings: F-P1A-001, 002 and 003. The lead asked me to check F-P1A-004 as well,
so I added it. I drew six more at random from the other 21 `medium` and `low` findings (F-P1A-005
to 016, 018 to 025 and 029), with `random.seed(20261203); sorted(random.sample(pool, 6))`. The
draw returned 006, 009, 010, 013, 014 and 023.

**Blindness check.** The lead asked whether any finding rests on a test fragment seen in a Serena
reference result. Of the sampled findings, only F-P1A-003 cites a test:
`tests/unit/access/test_session_find.py:199`,
`test_find_returns_an_aggregate_the_principal_may_not_read`. The test exists, but the claim does
not rest on it. The code says the same thing on its own: `collaboration.py:3-4` and `:108-113`,
`session.py`, which has no `access` import and whose docstrings say "No access is checked", and
`mapper.py`. No sampled finding is `not blind`.

### Table

| Id | Severity | Verdict | What I re-read | Correct reading (if wrong) |
|---|---|---|---|---|
| F-P1A-001 | high | confirmed | `ast` outline of `session.py`: `Session` runs from 615 to 1397 (45 methods) and `Transaction` from 1400 to 2130 (46 methods, not 45). `Session` holds the reads (`get_graph`, `page`, `heads` and others), the outbox (`pending_activities` at 1001, `relayed_since`, `mark_relayed`, `mark_failed`, `activity_iri`, `is_recorded`, up to 1121), the loaded graphs (`load_graph`, `loaded_graph`, `loaded_graphs`), the file keys (`named_file_keys`) and the key-duplicate report (`key_duplicates`). `Transaction` holds the writes and guards. The file is 2,235 lines | |
| F-P1A-002 | high | confirmed | `session.py:2175-2215`: `keys=()`, `guards=None`, `removals=None`, `dependence=()`, and the docstring says "With none, no key is enforced", "none: nothing is checked". In the library, `open_session` is called from `tenancy.py:216`, `testkit/fakes.py:565` (which passes on what its caller gives) and `event_stream.py:102`, a local name. `Tenancy` computes `keys` itself (`aggregate_keys`, `:189`); it receives `guards`, `removals` and `dependence` (`:145`, `:152-153`), and `ServiceKit` supplies them (`kit.py:302`, `:310`, `:314`) | |
| F-P1A-003 | high | confirmed | `collaboration.py:3-4`: "The session knows no schema and checks no access". `:108-113`: "a caller of `session` holds the session's full reach". `messagebus.py:3-5`: a handler gets a `Work` holding the session. Neither `session.py` nor `mapper.py` imports `rdf_persistence.access` (grep, rc=1). `UnitOfWork` (`mapper.py:443`) wraps a session | |
| F-P1A-004 | medium | confirmed | `access.py:364-374`: `readable_slots` returns `None`, and the docstring says "Nothing protects a property yet ... `fine-grained-access` fills this method (RISK-10)". Its callers are `api/services/lookup.py:95` and `:230`, and `catalogue_routes.py:87`. The seam is a deliberate placeholder for a planned change, so `low` would fit as well | |
| F-P1A-006 | medium | **wrong** | `wc -l`: 1,603 lines across the seven modules, which is correct. The claim fails on "this repository's test-run tooling". `wide_run.py` says "A consumer project enables it in its root conftest". `memory_plugin.py` says "Opt in from the root conftest". `docs/modules/ROOT/pages/user-manual/test.adoc:376` ("Test control for your project") and `:465` document `run_queue`, `changed_tests` and `wide_run` for consumer projects. The finding's own MWBv2 cost column says the consumer may use them | The `testkit` ships about 1,600 lines of documented consumer test-control tooling (user manual, "Test control for your project"). The tooling is unrelated to persistence, and whether it belongs in the library's wheel or in its own package is a scope question. It is not this repository's private tooling leaking into the wheel. This is the same misreading as F-P0-013 |
| F-P1A-009 | medium | confirmed | `aggregate_validators.py` is 694 lines. `AggregateValidators` (118-175) and `DeleteValidators` (212-263) both have `has_rules`, `select`, `reader` and `model_class`; `WriteTransformers` (499-567) has `select`, `reader` and `model_class`, but no `has_rules`, and its `select` has a different signature. Their bodies already delegate to the shared `_select` and `_model_class`, so what repeats is a thin shell. Severity is closer to `low` | |
| F-P1A-010 | low | confirmed | `specificity.py:49-56`: `served_root(view, name)` picks the most specific served root whose family holds `name`, or returns `None`. `listing.py:368-378`: `Listings.served_root(name)` looks up the exact name and raises `ValueError` | |
| F-P1A-013 | medium | confirmed | `messagebus.py:5-6`: "Delivery is in process and at most once". `:192-196`: `publish` is the session's `on_commit`, and an observer's error is logged. Nothing persists the pending observer work | |
| F-P1A-014 | medium | confirmed | `tenant_dump.py:10-12`, a declared `shortcut:`: read and written synchronously on the caller's thread, each blob held whole in memory, and the N-Quads held as one `bytes` | |
| F-P1A-023 | low | confirmed | `session.py:1203-1363`: `Session.add_graph`, `replace_graph` and `remove`. `:1591-1790`: the same names on `Transaction`. `mapper.py:489-546`: `UnitOfWork.add`, `remove`, `discard`, `version` and `commit`. The three paths exist, but they are layered rather than parallel: `Session.add_graph` (`:1222-1223`) is a two-line wrapper that opens a transaction, and `UnitOfWork.commit` writes through one transaction. The recommendation ("keep the others thin") is already met | |

### Counts

9 confirmed, 1 wrong (F-P1A-006) and 0 unverifiable. Three severities are a step high:
F-P1A-004, 006 and 009 would fit `low`.

### Verdict

**accepted**: 1 wrong (the limit is one) and no unverifiable.

## Across the four documents

- F-P0-013 (M3) and F-P1A-006 (M1) make the same misreading of the testkit test-control tooling.
  Both are `wrong`, so the lead should mark them, or merge them, in the catalogue.
- F-P1B-005 (open tenant creation) is graded `medium`, but D-3 places it at `high` or above. The
  lead should take it to the owner.
- One P4 matrix cell is wrong (PostgREST, area 3, `yes` should be `partial`).
