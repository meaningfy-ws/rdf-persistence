> Derives from: EPIC `robustness-at-run-time` (proposal.md), backlog B14 of the toolkit critical review. Decisions: DEC-1 to DEC-10 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-7 ([design.md#decisions](design.md#decisions)). Q-18 (b), Q-19 (d), Q-B14-1 to Q-B14-3 (a) answered by the developer, 2026-12-05 (inputs/qa.md). Clarity gate: evidence/clarity-gate.md.

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (the edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Commit body
`Refs: robustness-at-run-time <task> <D-n>`. Builders never commit, never run by hand
`make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or `pytest
--testmon`; wait for a long command through its completion notice, never `tail --pid`, `tail -f …
| grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or `uv sync` in a
shared worktree. Three stages, one PR each (MEDIUM); review set for MEDIUM per `epic-delivery`.

**`rp-manifest.json` inputs.** Task 1.2 edits `rdf_persistence/model/technical/core/rp_core_services.yaml`
(the description of `max_attempts`), an input of `rdf_persistence/core/services/generated/rp-manifest.json`:
its builder works in its own worktree and runs `make generate` there after the edit; the
regenerated code goes into its commit. No other task edits an input.

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): every new test gets
its row; each ADDED or MODIFIED scenario of `specs/` is named by at least one row. Builders list
their new test ids; the lead adds the rows at each stage's close.

**Tests moved or rewritten.** `tests/unit/tenancy/test_tenant_dump.py:205`, `:218`, `:1075` pass the
blobs of `Tenancy.restore` as an async iterable (`iter(())` becomes an empty async generator); their
assertions are unchanged and they still run in the unit lane, proving what they prove today. In
stage 3 the tests of the four moved modules (D-7's Tests row, and `test_testkit_lazy_import.py`)
change imports and module names only; they stay in `tests/unit/` and the unit lane, proving what
they prove today, now against `rdf_persistence_test_control`. No test is removed or moved. The perf test runs in `make test-perf` only (not in CI's `check-all`).

## 0. Before the stages

- [x] 0.1 Seeds, re-check and the PLAN written; the clarity gate run and logged in
  [evidence/clarity-gate.md](evidence/clarity-gate.md) (planner, 2026-12-05). Accept: gate at or
  above 8.8 (R-0005).
- [x] 0.2 The developer's answers to Q-18, Q-19, Q-B14-1 to Q-B14-3 recorded in `inputs/qa.md`
  and folded in: Q-18 (b) as DEC-9, D-7 and stage 3 (planner, 2026-12-05).
- [x] 0.3 Branch `feat/robustness-at-run-time-1` from `develop`; `make reindex`; GitNexus impact on
  `HttpAdapter`, `ndjson_lines`, `tenant_dump.dump`, `tenant_dump.restore`, `Tenancy.restore`
  (lead). Accept: a HIGH or CRITICAL impact goes to the developer.

## 1. Stage 1: measured, and the loop keeps serving

Wave A: 1.1 ∥ 1.2 ∥ 1.3 ∥ 1.4. Wave B: 1.5 (after 1.4: same file). Wave C: 1.6.

- [x] 1.1 The measurement ([D-6](design.md#d-6), DEC-4). Layer: tests only. Files:
  `tests/perf/test_write_costs.py` (new); `evidence/measurements.md` (new, by the lead). The spy
  patches `validate_warm` where `Documents` imports it (`api/services/documents.py:30` today; after
  B5, the module B5 moved `shacl.py` to). Test first: the file with its two tests and no budget
  assertion runs and prints its rows (`uv run pytest tests/perf/test_write_costs.py -s`); then the
  budgets are added. Accept: the lead runs `make test-perf` three times, writes the median rows and
  the verdict per rule to `evidence/measurements.md`; a figure past its rule is `xfail(strict=True)`
  with the follow-up's id and an Open issues line; a figure within 20 % of its rule goes to the
  developer (RISK-5).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.1a | `POST /books` with 1, 10, 100, 1,000 chapters, 5 runs each after a warm-up | four rows `size, median_validate_s, median_request_s, share`; at 100 chapters `share ≤ 0.5` |
  | TC-1.1b | 8 concurrent `POST /books` of 100 chapters, timing locks in place of `SPARQL_PARSER_LOCK` and `_PYLD` | two rows `lock, wait_s, wall_s, share, max_loop_wait_s`; per lock `share = wait ÷ (wall × 8) ≤ 0.1` and `max_loop_wait_s ≤ 0.05`; a nested acquire of the `RLock` by its holder adds no wait |
  | TC-1.1c | the timing locks after the test | the module attributes restored (a fixture's teardown) |

- [x] 1.2 Connections tried again ([D-1](design.md#d-1), DEC-2). Layer: adapters (core) and the
  generated core services model. Files: `rdf_persistence/core/adapters/_http.py` (`__init__`, the
  module docstring); `rdf_persistence/model/technical/core/rp_core_services.yaml` (`max_attempts`
  description; own worktree, `make generate`). Tests: `tests/unit/core/test_http.py` (unit). Test
  first: TC-1.2a red (the client is built without a transport). Accept: the table green; every
  existing test of `test_http.py`, `tests/unit/files/test_s3_file_store.py` and the adapters'
  unit tests green unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.2a | `HttpAdapter` subclass built with no transport and `HttpSettings(max_attempts=n)`, `httpx.AsyncHTTPTransport` patched in `_http` with a recording factory, n in 1, 3, 5 | the factory called once with `retries=n-1`; the client's mount for `all://` is that transport |
  | TC-1.2e | no transport, `HTTPS_PROXY=http://proxy.invalid:3128` set (`monkeypatch.setenv`), base URL `https://store.example` | the client's transport for that URL is a proxy transport (`client._transport_for_url(...)` is not the `all://` mount): the environment proxy is kept |
  | TC-1.2f | no transport, `ALL_PROXY=http://proxy.invalid:3128` set | the factory not called; the `all://` mount is httpx's proxy (no retry, as today) |
  | TC-1.2b | the Fuseki adapter built with no transport, in the containers lane (the existing `tests/integration/` store tests, unchanged) | green under `make test-containers`: the retrying transport changes no answered request. The retry itself is httpcore's, tested there (P-0008); TC-1.2a proves it is switched on |
  | TC-1.2c | no transport, `max_attempts=2`, base URL a closed local port | the subclass's `unavailable` raised |
  | TC-1.2d | a given transport that raises `httpx.ReadTimeout` | `unavailable` raised; the transport called once (a given transport is used as given) |

- [x] 1.3 Line separators escaped ([D-2](design.md#d-2)). Layer: entrypoints. Files:
  `rdf_persistence/api/entrypoints/catalogue_routes.py` (`ndjson_lines`, new `_ndjson_line`).
  Tests: `tests/unit/api/test_catalogue_routes.py` (unit); the scenario of
  `specs/rp-catalogue/spec.md` in `tests/feature/catalogue_stream.feature` and its steps. Test
  first: TC-1.3a red (the bytes hold `E2 80 A8`). Accept: the table green; the existing stream
  tests green unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.3a | a batch of one summary whose label is `"A B C"` | the line's bytes hold neither `E2 80 A8` nor `E2 80 A9`; `json.loads(line)` equals the summary |
  | TC-1.3b | a summary with `"é"` and `"\n"` in a label | `é` written as UTF-8, not escaped; `\n` escaped as JSON does today; one line |
  | TC-1.3c | the feature: a book labelled with a line separator, streamed as NDJSON | the stream has one line per book; the label reads back equal |

- [x] 1.4 The dump off the event loop ([D-3](design.md#d-3)). Layer: services (tenancy). Files:
  `rdf_persistence/tenancy/services/tenant_dump.py` (`dump`, `_open_writer`; the module
  docstring's shortcut sentence keeps only the memory part). Tests:
  `tests/unit/tenancy/test_tenant_dump.py` (unit). Test first: TC-1.4a red (writes happen on the
  loop's thread). Accept: the table green; every existing dump test green unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.4a | a dump to a sink whose `write` records `threading.get_ident()` | no write on the event loop's thread; the archive restores as today |
  | TC-1.4b | a dump of a tenant with two blobs | the members in today's order: `manifest.json`, `graphs.nq`, the blobs, `end` |
  | TC-1.4c | a sink that raises `OSError` on its third write | `OSError` propagates; the bytes written end without the tar end blocks; `restore` of them is `InvalidBody` (no `end` member); no `dump` log line |
  | TC-1.4d | the dumping task cancelled while a thread step runs (a sink whose `write` waits on a `threading.Event` the test sets after cancelling) | `CancelledError` after the step returns; the sink's `close` is not called while a `write` is in progress; the tar is closed (shielded) after it |

- [x] 1.5 The restore off the event loop ([D-3](design.md#d-3)), after 1.4. Layer: services
  (tenancy). Files: `tenant_dump.py` (`restore`, `_head`, `_Head`, `_blobs_async`); `tenancy.py`
  (`Tenancy.restore`: `AsyncIterable` blobs, `_moved`, `_nquads`); `tests/unit/testkit/test_model_guard.py`
  (`HAND_WRITTEN` gains `tenancy/services/tenant_dump.py:_Head`). Tests: `test_tenant_dump.py`
  (unit; the three direct calls of `Tenancy.restore` pass an async iterable, assertions unchanged).
  Test first: TC-1.5a red. Accept: the table green; every existing restore test, `tests/feature/test_events.py`,
  `test_tenant_stores.py`, `test_tenant_creation.py` (their restore steps) and
  `tests/integration/tenancy/test_tenant_dump.py` (containers lane, at the stage close) green
  unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.5a | a restore from a source whose `read` records the thread | no read on the loop's thread; the new tenant reads back as today |
  | TC-1.5b | spies on `tenancy.rewrite` and `tenancy._nquads` | each called once, off the loop's thread |
  | TC-1.5c | an archive with three blobs; a file store spy | three `put`s on the loop, in archive order, one blob held at a time |
  | TC-1.5d | the restoring task cancelled during `_head` | `CancelledError` after the step returns; no database or bucket left; the tar closed after the step |
  | TC-1.5e | `Tenancy.restore` given a list of blobs | `TypeError` (BREAKING, the upgrade note) |
  | TC-1.5f | a file store whose second `put` raises | the error propagates; the blob generator and the tar closed (a spy on `TarFile.close`); no database or bucket left |

- [x] 1.6 Docs, after 1.2 to 1.5. Files: `docs/modules/ROOT/pages/howto/dump-restore.adoc`
  (§ limits: "the archive is read and written in a worker thread, so the service keeps answering;
  the graphs are still held in memory"); `reference/settings.adoc:28` (`max_attempts`: "The S3
  client's retry attempts; for the Fuseki, JWKS and Zitadel clients, the connection attempts");
  `reference/upgrade-notes.adoc` (`max_attempts` now covers every HTTP client; a refused connect
  is retried within 0.5 s, and a store that drops packets answers 503 after `max_attempts` ×
  `connect_timeout_seconds` plus the back-off, 15.5 s at the defaults where it was 5 s; requests
  through an environment proxy are not retried; `Tenancy.restore` takes an async iterable; the
  NDJSON escape). Accept: `make check-docs` green (checker).
- [x] 1.7 Stage close (lead): `make check-all`; `make test-containers` (the HTTP base changed);
  `make test-perf`; review set for MEDIUM; checker; scenario-map rows; PR
  `fix: keep the service answering during dump and restore` with the stage's trace.

## 2. Stage 2: fewer round trips per write (after B5 stage 2 and B6 stage 3)

- [x] 2.0 Re-read `aggregates.py` and `transaction_routes.py` as B5 and B6 delivered them; fold any
  drift into D-4 and D-5 (RISK-4); `make reindex`; GitNexus impact on `Aggregates.replace`,
  `Aggregates.create`, `TransactionApi` (lead). Accept: D-4's sketch matches the code's names.
- [x] 2.1 One session per generic write ([D-4](design.md#d-4), DEC-3). Layer: services (API).
  Files: `rdf_persistence/api/services/aggregates.py` (`replace`, `create`, `_replace_class`,
  `_transformed`, `_replace_triples`, `_completed`, `write_all`, `_plan`, DD-13);
  `rdf_persistence/persistence/services/session.py`
  (`completed` gains `stored`, DD-12). Tests: `tests/unit/api/test_write_round_trips.py` (new, unit; a spy on
  `Tenancy.tenant_session` counting entries, the fake store's `sent("query")` filtered on the
  aggregate's graph). Test first: TC-2.1a red (3 sessions). Accept: the table green;
  `test_write_transformers_route.py`, `test_write_transformers_attacks.py`,
  `test_replace_internal_values.py`, `test_kit_aggregates_with.py`, `test_router.py` and the
  feature files of writes green with assertions unchanged (RISK-6), but for the three read counts
  DD-15 names (3 → 2, the effect TC-2.1a asks for).

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.1a | replace of an aggregate whose class has a descendant and a write transformer | 1 session (today 3); 1 read of its graph before the update (today 2); 1 after |
  | TC-2.1b | replace of a class with no descendant and no transformer | 1 session; 1 read before; 1 after (unchanged) |
  | TC-2.1c | create of a class with a write transformer | 1 session (today 2) |
  | TC-2.1d | replace with a stale `If-Match`; replace after another writer removed the aggregate between the read and the write | `Conflict`; `NotFound` (the transaction's own check, DD-16); nothing changed (as today) |
  | TC-2.1e | replace naming an aggregate of another class (the class has a descendant) | `NotFound` after one read; no update sent |
  | TC-2.1f | replace of the tenant root | `vet_root` runs; the answer as today |
  | TC-2.1g | a batch (`write_all`) of one create and two replaces, the class with a descendant and a write transformer (DD-13) | 1 session (today 7); each replaced aggregate read once in the planning pass |
  | TC-2.1h | replace under a guard with slot rules (DD-12) | 1 session; 1 read before the update (today 3); the hidden slots kept as today |
  | TC-2.1i | replace with an invalid body, of an aggregate that does not exist; of one that does (a class with no descendant, DD-15) | `NotFound`; `InvalidBody` |

- [x] 2.2 The stored-file class once ([D-5](design.md#d-5)). Layer: entrypoints. Files:
  `transaction_routes.py` (`TransactionApi.__init__`, `_written_class`); `tenant_routes.py`
  (`TenantApi` builds its `TransactionApi` once, DD-14). Tests:
  `tests/unit/api/test_transactions_route.py` (unit). Test first: TC-2.2a red. Accept: the table
  green; the file's existing tests green unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.2a | `stored_file_class` patched with a counting spy; a batch of 3 operations | 1 call, at route install; 0 per operation |
  | TC-2.2b | a batch naming the stored-file class's path | refused as today ("not written through the generic routes") |

- [x] 2.3 Docs: `reference/upgrade-notes.adoc` (fewer store round trips per generic write; no
  answer changes). Accept: `make check-docs` green.
- [x] 2.4 Stage close (lead): `make check-all`; review set for MEDIUM; checker; scenario-map rows;
  PR `perf: read an aggregate once per generic write`. Done 2026-12-09: rebased on develop, two
  unit expectations recorded on develop before the stage (the `completed` face, the replace's
  reads) brought to it, `make check-all` and `make test-containers` green.

## 3. Stage 3: the test-control distribution (no dependency; may run before stage 2)

Wave A: 3.0 (lead). Wave B: 3.1. Wave C: 3.2 ∥ 3.3. Wave D: 3.4. Every builder of this stage works
after the lead's `uv sync` of 3.0; a builder never runs `uv sync` or `uv lock`.

- [x] 3.0 The workspace ([D-7](design.md#d-7)), lead. Files: `test-control/pyproject.toml` (new),
  `test-control/rdf_persistence_test_control/__init__.py` (new, empty docstring module), root
  `pyproject.toml` (`[tool.uv.workspace]`, `[tool.uv.sources]`, the `test` group), `uv.lock`; then
  `uv lock` and `uv sync`. Accept: `uv run python -c "import rdf_persistence_test_control"` exits 0;
  `uv build` of the root builds the same two packages as before (the wheel's file list unchanged).
- [x] 3.1 The move ([D-7](design.md#d-7), DEC-9), after 3.0. Layer: tooling (outside the layers).
  Files: `git mv` of the four modules into `test-control/rdf_persistence_test_control/`; their
  imports; `Makefile` (every old module name); `tests/conftest.py:59`; `tests/changed.py`;
  `rdf_persistence/testkit/public_imports.py` (`TOOL_MODULES` gains the key
  `rdf_persistence_test_control` with the same three tool modules it lists today; `wide_run` is a
  plugin and is not listed);
  `.importlinter` (the new contract, `ignore_imports` for the shims of 3.2). Tests: the files listed
  in D-7's Tests row, imports and module names only. Test first: TC-3.1a red (the module is not
  found under its new name). Accept: the table green; every listed test green with assertions
  unchanged; `make check-architecture` green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.1a | `python -I -m rdf_persistence_test_control.run_queue --workers` from a folder outside the repo | a positive count, exit 0 (`test_test_control_installed.py`) |
  | TC-3.1b | `python -I -m rdf_persistence_test_control.selection_data check` in an empty folder | exit 5 |
  | TC-3.1c | a planted `import rdf_persistence_test_control` in a library module (the contract's test) | `make check-architecture` red, naming the contract |
  | TC-3.1d | `import rdf_persistence.testkit` | none of the four new modules loaded (`test_testkit_lazy_import.py`, its names updated) |

- [x] 3.2 The shims ([D-7](design.md#d-7) Deprecation row), after 3.1. Files:
  `rdf_persistence/testkit/{run_queue,selection_data,changed_tests,wide_run}.py` (new shims). Tests:
  `tests/unit/testkit/test_test_control_shims.py` (new, unit). Test first: TC-3.2a red (no module at
  the old path after 3.1). Accept: the table green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.2a | `import rdf_persistence.testkit.run_queue` (each of the four, parametrised) | one `FutureWarning` naming `rdf_persistence_test_control.<m>`; the public names are the new module's objects |
  | TC-3.2b | `python -I -m rdf_persistence.testkit.run_queue --workers`; `pytest -p rdf_persistence.testkit.wide_run` on 301 tests on one process outside make | the same output and exit code as the new path, the warning on stderr; the wide run stopped with exit 4 |
  | TC-3.2c | the old path imported with `rdf_persistence_test_control` hidden (`sys.modules` entry set to `None`) | `ModuleNotFoundError` naming `rdf-persistence-test-control` and the install line |

- [x] 3.3 Release and lockstep ([D-7](design.md#d-7) Release row), after 3.1. Files:
  `release-please-config.json`, `test-control/pyproject.toml` (release-please markers),
  `.github/workflows/release.yaml` (the build and the release check exactly as D-7's Release row
  writes them, replacing the `uv run --isolated --with` step; the upload of both). Tests: `tests/unit/package/test_test_control_distribution.py` (new, unit).
  Test first: TC-3.3a red (no test-control entry in the release-please config). Accept: the table
  green; the release workflow's build step run once by hand on the branch (`uv build
  --all-packages`, lead) leaves both wheels in `dist/`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.3a | `test-control/pyproject.toml`, `VERSION`, `release-please-config.json`, `uv.lock` | its `version` and its `rdf-persistence==` pin (or, under D-7's fallback, its import-time check) equal `VERSION`; the config's `extra-files` name the file, the pin and the member's `uv.lock` entry; the member's version in `uv.lock` equals `VERSION` |
  | TC-3.3e | only if D-7's fallback is applied: `rdf_persistence_test_control` imported with `importlib.metadata.version` patched so `rdf-persistence` reports another version than the member | `ImportError` naming both versions |
  | TC-3.3d | a scratch branch where both versions and the pin are bumped by hand as release-please would (lead, once) | `uv lock --check` exits 0; if it does not, D-7's fallback is applied and the check re-run |
  | TC-3.3b | the same pyproject | `module-name` is `rdf_persistence_test_control`; its dependencies are exactly `rdf-persistence`, `pytest`, `pytest-testmon`, `pytest-xdist` |
  | TC-3.3c | the root pyproject's build-backend `module-name` | still `["rdf_persistence", "rdf_persistence_generation"]` |

- [x] 3.4 Docs, after 3.2 and 3.3. Files: `howto/test.adoc` § test-control (install line, new
  module names, the `-p` plugin name, the deprecation); `develop/testing.adoc` (module names);
  `reference/upgrade-notes.adoc` (the move, the shims, their removal in the next minor release);
  `questions.adoc` if a question names the old paths. Accept: `make check-docs` green; `git grep
  'rdf_persistence.testkit.\(run_queue\|selection_data\|changed_tests\|wide_run\)'` finds only the
  shims, their tests, the upgrade note and archived changes.
- [x] 3.5 Stage close (lead): `make check-all`; review set for MEDIUM; checker; scenario-map rows;
  PR `feat!: ship the test-control tools as their own distribution` (body: `BREAKING CHANGE:` the
  old paths warn now and go in the next minor release).

## Open issues

- [x] Moved to #1051 (owner, 2026-12-09): Streaming the quads of a dump and a restore: the `Store` port's `export_quads` and
  `import_quads` take whole bytes, and a restore migrates the dataset in memory. Why: memory per
  dump or restore is the tenant's size (`howto/dump-restore.adoc`); the port change belongs with
  `second-store`'s `dataset_quads` capability.
- [x] Moved to #1056 (owner, 2026-12-09): Live events over several processes of one deployment (Q-B14-1 (b), if the developer wants
  it): a relay lease and a hub fed from the bus. Why: today one process per deployment
  (`howto/event-driven.adoc` § Limits of the relay).
- [x] Moved to #1052 (owner, 2026-12-09): Find why one `POST /books` of 1,000 chapters takes 110 to 131 s on the toy service, against
  about 1.3 s at 100 chapters, with SHACL under 1 % of it (task 1.1, DD-4). Why: the cost grows
  far faster than the size, and DEC-4's rules, read at 100 chapters, do not see it; the fake
  store's own parsing may be the cause, so measure against Fuseki before opening a change.
- [x] Moved to #1057 (owner, 2026-12-09): The stage-1 review findings under the floor, R-1, R-2 and R-6 to R-10 (design.md, Stage 1
  review findings): sharpen TC-1.4c, TC-1.4d and TC-1.5f, move TC-1.2c to
  `tests/integration/network/`, mark the perf test's patches `# X2`, fold TC-1.4b, split the
  stream `Then`. Why: each test passes today but proves less than its row says, or breaks a
  testing-checklist rule; the full review at the end of the EPIC re-reads them.
- [x] Moved to #1054 (owner, 2026-12-09): Split `rdf_persistence/tenancy/services/tenancy.py` (1,070 lines) and bring its ceiling in
  `tests/unit/tooling/test_module_size.py` back down (DD-7). Why: stage 1 raised it by 23 lines,
  against module-size-and-layers' rule that a listed module may not grow. Not split here, on
  the developer's word: split-the-session (B4)'s later stages reorganise that area, so the split
  waits for them.
- [x] Moved to #1052 (owner, 2026-12-09): A follow-up change for each figure of task 1.1 past its rule (DEC-4). Why: the rule says so;
  the figure is in `evidence/measurements.md`.
- [x] Moved to #1053 (owner, 2026-12-09): Tell B6's lead that the dump half of its RISK-11 is closed on the library side by task 1.4
  once stage 1 merges: the dump writes into B6's spooled buffer from a worker thread. The restore
  half stays B6's: its route still copies the request body into the buffer on the event loop,
  spilling to disk past 16 MiB (B6 D-10). Why: B6's todo names both.
- [x] Moved to #1055 (owner, 2026-12-09): In the minor release after the one that ships stage 3: delete the four shims, their
  `ignore_imports` in `.importlinter`, the `rdf_persistence` entry of `TOOL_MODULES` and
  `test_test_control_shims.py`; note it in the upgrade notes. Why: DEC-9 gives one release of
  warnings.
- [x] Moved to #1057 (owner, 2026-12-09): The stage-3 review findings under the floor, R-12, R-13 and R-16, R-17 (design.md, Stage 3
  review findings): the docstring space, a text test for the release check steps, and a docs pass
  on `howto/test.adoc` § test-control (why the types stay in the testkit, a link to the releases,
  the variables, exit codes and jargon the cold reader flagged). Why: the page is true but hard to
  follow without guessing; the full review at the end of the EPIC re-reads them.
- [x] Moved to #1057 (owner, 2026-12-09): The stage-2 review findings under the floor, R-19 to R-28 (design.md, Stage 2 review
  findings; R-27 and R-28 from the checker: two scenario markers, `api.adoc` step 12's wording): derive `tenant`, `principal` and `guard` from the session in the write helpers; rename
  the edited read-count test of `test_subclass_under_parent_path.py`; test `_planning_read`'s
  slot-rules and no-read branches; narrow its transformer condition to the selected rules or
  record the batch's 404-first order; check TC-2.1f's answer body; split the batch path out of
  `aggregates.py`; the docstring and `is None` nits. Why: each works today but reads or proves less
  than it should; the full review at the end of the EPIC re-reads them.
- [x] Moved to #1057 (owner, 2026-12-09): The full review's findings under the floor, R-32 to R-38 (design.md, The epic's full
  review): name `tenant_archive`'s shared helpers public; one refusal helper for the archive
  budget; carry the root validator's read into the write's session or record it outside D-4; an
  import contract for `rdf_persistence_test_control`; the restore upload off the loop and a
  loop-timing restore test; pin httpx's proxy detection in a test; the `INSTALL_LINE` tag. Why:
  each works today but reads or proves less than it should.
- [x] Passed to the coordinator for the consumer's coordinator (P-0065), 2026-12-09: Tell the consumer (MWBv2) to add `rdf-persistence-test-control` when it upgrades to the
  release with stage 3, if it runs the test-control tools. Why: RISK-8.
