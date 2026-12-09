<!-- Derives from: EPIC robustness-at-run-time (proposal.md), backlog B14. Decisions DEC-1 to DEC-10
     are declared in proposal.md; this file cites them and adds D-1 to D-7. -->

# Design: Run-time robustness

## Context

Facts on develop `9e2de5aa6` ([inputs/recheck.md](inputs/recheck.md) has every finding's line):

- **HTTP base.** `HttpAdapter.__init__` (`core/adapters/_http.py:37-55`) builds
  `httpx.AsyncClient(..., transport=transport, timeout=...)`; with `transport=None` httpx makes its
  own `AsyncHTTPTransport()` with `retries=0`. `request` (`:57-62`) maps any `httpx.HTTPError` to the
  subclass's `unavailable` (`StoreUnavailable` for `SparqlProtocolStore`,
  `persistence/adapters/sparql_protocol.py:39`). Subclasses: `SparqlProtocolStore` (Fuseki),
  `JwksTokenVerifier` (`access/adapters/jwks.py:62`), `ZitadelIdentity` (`access/adapters/zitadel.py:97`).
  `HttpSettings.max_attempts` (default 3, minimum 1; `model/technical/core/rp_core_services.yaml:41-48`)
  is read only by `S3FileStore` (`files/adapters/s3.py:96`).
- **NDJSON.** `ndjson_lines` (`api/entrypoints/catalogue_routes.py:137-160`) writes
  `json.dumps(item, ensure_ascii=False) + "\n"`; U+2028 and U+2029 inside a string go out raw.
- **Dump.** `tenant_dump.dump` (`tenancy/services/tenant_dump.py:69-131`) reads the quads and the
  blob list with `await`, then writes the tar with `tarfile.open(fileobj=out, mode="w|gz")` and
  `_add` (`:150-153`) on the event loop; each blob is awaited from the file store between writes.
- **Restore.** `tenant_dump.restore` (`:202-264`) opens the gzip and the tar (`_opened`, `:267-278`),
  reads the manifest and the N-Quads and parses them (`_parsed`, `:333-341`) on the loop; only
  `migrate_dataset` runs in a thread (`:244`). `_blobs` (`:404-431`) is a synchronous generator that
  `Tenancy.restore` (`tenancy/services/tenancy.py:562-625`) consumes with `for key, payload in blobs`
  (`:614`) on the loop, after `rewrite` (`:597`), `check_graphs` (`:600`) and
  `data.serialize(format=N_QUADS)` (`:613`), all on the loop. Direct callers of `Tenancy.restore`:
  `tenant_dump.restore` and three tests (`tests/unit/tenancy/test_tenant_dump.py:205`, `:218`,
  `:1075`).
- **Generic write.** `Aggregates.replace` (`api/services/aggregates.py:230-280`) calls
  `_replace_class` (`:80-102`; a session and a read when the class has a descendant), `_transformed`
  (`:108-149`; a session when a transformer applies, a read only when no `stored` was passed), then
  opens a third session that reads again (`:276`), writes and reads to answer (`:278-279`).
  `Aggregates.create` (`:200-228`) opens a session in `_transformed` and another to write.
  `Session.get_graph` (`persistence/services/session.py:803-817`) is one query and records nothing
  the commit relies on; the guard of `replace_graph` (`:1225`) is the version.
- **Batch.** `TransactionApi._written_class` (`api/entrypoints/router.py:758-769`) calls
  `stored_file_class(kit.view)` (`schema/services/schema_structure.py:304-314`, a scan of every class)
  per operation; `TransactionApi` is built once per route install (`router.py:650`).
- **Locks.** `SPARQL_PARSER_LOCK` (`core/domain/sparql_parsing.py:25`) and `_PYLD`
  (`persistence/services/jsonld.py:66`, an ordinary `Lock`, taken at `:78-96` and `:143`) guard first-call races in pyparsing and pyld; SHACL runs
  in a worker thread per write (`api/services/documents.py:738`) without the lock once warmed
  (`api/services/shacl.py:98-118`). `tests/perf/` holds wall-clock budget tests, run by
  `make test-perf` only (`Makefile:306-309`), not by `make check-all`.

**Goals:** the changes of the proposal's outline, each proven by a test that fails first; the two
figures DEC-4 asks for; the test-control distribution with one release of shims (DEC-9).

**Non-Goals:** the proposal's no-gos; memory of dump and restore; anything in B4, B5 or B6's files
before they are delivered.

## Decisions

### D-1

**The retrying transport** (DEC-2, task 1.2). In `HttpAdapter.__init__`, when `transport is None`,
the client is built with `transport=None` (as today) and
`mounts={"all://": httpx.AsyncHTTPTransport(retries=http.max_attempts - 1)}`. Not as `transport=`:
httpx 0.28.1 reads proxies from the environment only when no transport is given
(`_client.py:1399`, `allow_env_proxies = trust_env and transport is None`), so passing one would drop
`HTTP_PROXY` and `HTTPS_PROXY`. httpx sorts mounts from the most specific pattern, so an environment
proxy's `http://` or `https://` mount, and a `NO_PROXY` host's mount, still win over `all://`: a
request through a proxy, or to a `NO_PROXY` host while proxies are set, goes as today, without the
retry (RISK-11). One clash: `ALL_PROXY` makes httpx mount its proxy at the same key `all://`, which
`mounts=` would replace; so the mount is left out when `ALL_PROXY` or `all_proxy` is set in the
environment (no retry, as today). A given transport is used as given (tests and consumers keep control), with no
mount. Only `retries` is passed: the transport's other defaults (`verify=True`, the default
`limits`, `trust_env=True`) are those httpx gives the transport it builds itself, so TLS, pool size
and environment certificates behave as today. httpcore retries `ConnectError` and `ConnectTimeout`
only, with its own back-off (0 s, then 0.5 s, then doubling): with the default 3, a refused
connection costs at most 0.5 s more before `unavailable`, and a store that does not answer the
connect at all (dropped packets) costs three connect timeouts plus the back-off, 3 × 5 s + 0.5 s =
15.5 s before 503, where today it is 5 s (RISK-1). The module docstring's "A request is never
retried here" becomes "A connection that cannot be opened is tried again, `max_attempts` times in
all; a request that reached the server is never sent again". The slot description of `max_attempts`
becomes "The most times an HTTP client tries: the object store client any retryable request, the
other clients a connection." (generator input: `make generate` guard, tasks.md).

### D-2

**Escaped line separators** (task 1.3). `ndjson_lines` writes
`_ndjson_line(item)`, a module function returning
`json.dumps(item, ensure_ascii=False).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029") + "\n"`,
encoded UTF-8. The two characters can only occur inside JSON strings, so the escape gives the same
value to any JSON parser.

### D-3

**Archive work in worker threads** (task 1.4 dump, 1.5 restore). The thread runner is
`anyio.to_thread.run_sync` (anyio is a dependency; `documents.py` uses it), whose default
`abandon_on_cancel=False` makes a cancelled caller wait for the running thread: the archive is
never closed under a thread still using it. One step at a time; the tar is never used by two
threads at once.

Dump (`tenant_dump.dump`): the reads before the archive stay as they are. Then
`await run_sync(_open_writer, holder, out)` sets `holder.tar = tarfile.open(fileobj=out,
mode="w|gz")` (which already writes the gzip header); every `_add(tar, …)` is `await run_sync(_add, tar, …)`; each blob is still
awaited from the file store on the loop, between two thread steps. The close is
`await run_sync(tar.__exit__, *sys.exc_info())` in a `finally`-shaped `try`/`except BaseException`
pair, exactly what today's `with` block does: on success `close()` writes the end blocks and the
gzip trailer; on an exception `TarFile.__exit__` closes only the compressed stream, without the end
blocks, so a cut archive never ends like a whole one (the restore then refuses it: no `end`
member).

Restore (`tenant_dump.restore`): one thread step `_head(head, src, …)`, filling the `_Head` given, does `_opened`, the
manifest, `_check_manifest`, `_parsed`, `_check_stamp_agrees` and the removal of the relay
plumbing; `migrate_dataset` keeps its own thread step (now through `run_sync` too). `_Head` is a
dataclass the caller makes empty and the step fills (`tar`, `stream`, `members`, `manifest`,
`parsed`, each `None` until set; see "open into a holder" below); a holder of open objects, not
data (P-0007 does not apply; the model guard's `HAND_WRITTEN` list in
`tests/unit/testkit/test_model_guard.py` gains it). The blobs reach `Tenancy.restore` as
`_blobs_async(head, budget)`, an async generator that awaits `run_sync(next, sync_blobs, _DONE)`
and stops at `_DONE`. The tar is closed in a `finally`, in a thread.

`Tenancy.restore(parsed, source_tenant_id, blobs: AsyncIterable[tuple[str, bytes]], creator, *, store)`:
`data = await run_sync(_moved, parsed, base, source_id, new_id, tenant, iris)` (`rewrite` then
`check_graphs`); `quads = await run_sync(_nquads, data)` (`data.serialize(format=N_QUADS).encode()`);
`async for key, payload in blobs`.

Two rules the attack on this PLAN added. **Open into a holder:** a thread step that opens the tar
(`_open_writer`, `_head`) stores it in a small holder the caller made before the step
(`holder.tar = …`), never only in its return value: a cancelled caller waits for the step and then
loses the return value, but the holder still names the tar, so the `finally` closes it. **Close
shielded:** the closing step runs inside `anyio.CancelScope(shield=True)`, because under anyio's
level cancellation a new thread call in a cancelled scope would raise at once and skip the close.
`_blobs_async` is consumed inside `contextlib.aclosing`, so a `Tenancy.restore` that raises
mid-blobs closes the generator before the tar is closed. The other checks (`_refuse_other_stamps`,
`_refuse_application_objects`, `_vet_restored_root`) stay on the loop: they read one graph each.

### D-4

**One session per generic write** (DEC-3, task 2.1). After B5 the session keyword is `guard`; the
task uses what is delivered.

```python
async def replace(self, tenant, principal, cls, iri, data, media_type, if_version, represented_as=JSON, *, guard):
    async with self._tenancy.tenant_session(tenant, principal, guard=guard) as session:
        found = await session.stored_graph(iri)              # the one read before the write (system reach); NotFound as today
        kind = self._replace_class(cls, iri, found)          # no I/O now: family of 1 -> cls; else _require_class, stored_class
        data, media_type = await self._transformed(session, tenant, principal, kind, iri, data,
                                                   media_type, creating=False, stored=found)
        triples, named = await self._replace_triples(session, tenant, data, media_type, kind, iri,
                                                     guard, stored=found)   # completion reads nothing more
        self._documents.require_form(triples, represented_as)
        if iri == tenant:
            await self._tenancy.vet_root(tenant, triples, principal)   # its own session, as today
        replacement = self._replacement(found, cls, named, iri, triples)
        await session.replace_graph(iri, replacement, if_version)
        return await session.get_graph(iri)                  # the answer (the caller's view), as today
```

`create` opens the session first and passes it to `_transformed(session, …, creating=True)`.
`_transformed` takes the session instead of opening one; with no transformer it returns at once as
today. `_stored_model` (the read when no `stored` is given) stays for the callers that pass none.
`_completed` takes the session instead of opening one and passes `stored=found` on to
`Session.completed`, which gains the keyword `stored: Stored | None = None`: given, it is used in
place of its own `stored_graph` read; the order of its checks (`require_read` first, then
`require_commit`, then the guard's completion) is unchanged (DD-12). Today, when the class has no
descendant, the class is not checked before the write; that stays (`_replacement` checks it on
`found`). Sessions per generic replace: 1 (today up to 4: class, transformers, completion, write);
reads of the aggregate before the write: 1 (today up to 3); a weak or multi-tag `If-Match` still
reads the version in `_version_reader`'s own session (unchanged, B6 owns the route's face).

### D-5

**The stored-file class once** (task 2.2). `TransactionApi.__init__` sets
`self._stored_file = stored_file_class(kit.view)`; `_written_class` passes it. In B6's layout this is
`transaction_routes.py`; the view never changes after the kit is built.

### D-6

**The measurement** (DEC-4, task 1.1). `tests/perf/test_write_costs.py`, marker `perf`, on a
`ToyService()` (fake store):

1. SHACL share: a spy wraps `rdf_persistence.api.services.documents.validate_warm` and sums its
   time; the test times `POST /books` of a book with 1, 10, 100 and 1,000 chapters, 5 runs each after
   one warm-up, and records the median of `validate_warm` time over request time per size. A size the
   toy service refuses under its default limits (`max_body_bytes`, the node limit) is recorded as
   "refused" with its status, and the rule is read at 100 chapters (assumed to fit the defaults; task 1.1 checks it first
   and, if refused, reads the rule at the largest size accepted and says so).
2. Lock wait: a test-only wrapper replaces `sparql_parsing.SPARQL_PARSER_LOCK` (`:26`, an
   `RLock`) and `jsonld._PYLD` (`jsonld.py:66`, a `Lock`) with timing locks, then sends 8 concurrent
   `POST /books` of 100 chapters. The wrapper for the `RLock` is reentrant: it keeps a depth per
   thread and times only the outermost `acquire` (time from called to acquired), so a nested
   acquire by the holder counts nothing. Who takes them: `_PYLD` in worker threads (`Documents`
   frames and summarises in `anyio.to_thread`, `documents.py:331`, `:776`, `:850`, which call
   `jsonld.from_rdf` and `frame` at `:820-821`, `:874-875`) and wherever `term_map` (`:143`) or
   `loading.py` call it; the parser lock on the event loop's thread when the services build and
   check SPARQL (`core/domain/sparql.py:20`) and when the fake store parses each request
   (`testkit/fakes.py:35`), and in worker threads for a migration or a locked SHACL run. The
   wrapper records each wait with its thread kind (loop or worker). The loop thread never waits on
   itself, but it does wait for a worker holding the parser lock, and while it waits nothing else
   runs: a loop wait is the costly kind. Measures per lock: share = summed wait ÷ (wall × 8
   writers), and the largest single wait on the loop thread. Rules: share ≤ 0.1 and largest loop
   wait ≤ 50 ms. The fake store's own parses take the lock too, so the figure is an upper bound of
   what a real store gives; the evidence says so.

Each figure is printed as a row (`size`, `median_validate_s`, `median_request_s`, `share`) and
(`lock`, `wait_s`, `wall_s`, `share`, `max_loop_wait_s`). The lead runs `make test-perf` three
times and writes the median rows to `evidence/measurements.md`. Assertions: the budgets of DEC-4
(share ≤ 0.5 at 100 chapters; per lock, share ≤ 0.1 and largest loop wait ≤ 50 ms). A figure past its rule makes the test red; the lead then records the
figure, marks the test `xfail(strict=True, reason=<follow-up id>)` and opens the follow-up (task 1.1,
Open issues), so `make test-perf` stays meaningful.

### D-7

**The second distribution** (DEC-9, stage 3).

| Question | Answer |
|---|---|
| Name | distribution `rdf-persistence-test-control`; import package `rdf_persistence_test_control` (a top-level sibling, as `rdf_persistence_generation` is) |
| Modules moved (with `git mv`, history kept) | `rdf_persistence/testkit/{run_queue,selection_data,changed_tests,wide_run}.py` → `test-control/rdf_persistence_test_control/{run_queue,selection_data,changed_tests,wide_run}.py`; `changed_tests` imports `selection_data` from its new place. Stay: `reaper`, `memory`, `memory_plugin` (DEC-9) |
| Where | `test-control/pyproject.toml`: `name`, `version` (the main version, marked for release-please), `requires-python = ">=3.12"`, `dependencies = ["rdf-persistence==X.Y.Z", "pytest==9.0.3", "pytest-testmon==2.4.0", "pytest-xdist==3.8.0"]` (the main repo's pins), build backend `uv_build` with `module-name = "rdf_persistence_test_control"`, `module-root = ""`; `[tool.uv.sources] rdf-persistence = { workspace = true }` |
| Workspace | root `pyproject.toml`: `[tool.uv.workspace] members = ["test-control"]`; `[tool.uv.sources] rdf-persistence-test-control = { workspace = true }`; the `test` dependency group gains `rdf-persistence-test-control`. One `uv.lock` for both. The main wheel's `module-name` is unchanged, so `uv build` of the root still builds only `rdf_persistence` and `rdf_persistence_generation` |
| The toolkit's own use | `Makefile:56-66`, `:326-330` and every other `rdf_persistence.testkit.{run_queue,selection_data,changed_tests}` name → `rdf_persistence_test_control.…`; `tests/conftest.py:59` plugin `rdf_persistence.testkit.wide_run` → `rdf_persistence_test_control.wide_run`; `tests/changed.py` imports `rdf_persistence_test_control.changed_tests`. CI needs no change of its own: it runs `make` targets after `uv sync`, which installs the workspace member |
| Import rules | `.importlinter`: a new contract "the library never imports the test control" (`rdf_persistence` and `rdf_persistence_generation` forbidden to import `rdf_persistence_test_control`), with `ignore_imports` for the four shims only, removed with them; `testkit/public_imports.py`: `TOOL_MODULES["rdf_persistence"]` lists three today (`run_queue`, `selection_data`, `changed_tests`; `wide_run` is a plugin, loaded by name with `-p`, not listed); a new key `rdf_persistence_test_control` lists the same three, and the old key's three go with the shims |
| How a consumer installs it | Neither package is on PyPI, so the `rdf-persistence==X.Y.Z` the member requires must come from the consumer's own source for `rdf-persistence`, at the same tag. Two ways: (1) with uv, `uv add --dev "rdf-persistence-test-control @ git+https://github.com/meaningfy-ws/rdf-persistence@vX.Y.Z#subdirectory=test-control"` beside the consumer's existing `rdf-persistence @ git+…@vX.Y.Z` (both pinned to the same tag; a different tag fails resolution on the `==` pin, which is the point); (2) with any installer, both wheel assets of the GitHub Release, `rdf_persistence-X.Y.Z-py3-none-any.whl` and `rdf_persistence_test_control-X.Y.Z-py3-none-any.whl`, installed in one command. The how-to gives both. Then `python -m rdf_persistence_test_control.run_queue …` and `-p rdf_persistence_test_control.wide_run` |
| Deprecation (one release) | in the release that ships stage 3, `rdf_persistence/testkit/{run_queue,selection_data,changed_tests,wide_run}.py` are shims: each warns `FutureWarning("rdf_persistence.testkit.<m> moved to rdf_persistence_test_control.<m> (distribution rdf-persistence-test-control); this path goes in the next minor release")`, then imports the new module and re-exports its public names, its `pytest_*` hooks (for `wide_run`) and `main`, and runs `main()` under `__main__`. Without the new distribution installed it raises `ModuleNotFoundError` naming the install line. `FutureWarning`, not `DeprecationWarning`: Python shows it by default, and a consumer meets these paths in a Makefile, not in its own code. The next minor release deletes the shims (pre-1.0, a minor may break; todo) |
| Release and version | lockstep: one version for both. `release-please-config.json` `extra-files` gains `test-control/pyproject.toml` (`$.project.version`, toml) and a `generic` entry for the `rdf-persistence==` pin (marker `# x-release-please-version`), and the `uv.lock` entry of `rdf-persistence-test-control` (`$.package[?(@.name.value=='rdf-persistence-test-control')].version`). The lock must stay current after the bump: task 3.3 bumps both versions and the pin by hand on a scratch branch, as release-please would, and runs `uv lock --check`; if uv records the `==` specifier in the lock so that the check fails, the pin is dropped from `pyproject.toml` (`rdf-persistence` with no specifier) and lockstep is enforced at import instead: `rdf_persistence_test_control/__init__.py` raises `ImportError` naming both versions when `importlib.metadata.version("rdf-persistence")` differs from its own. Under the fallback, a local install not re-synced after a release bump may fail the Makefile's queue line on that import until `make install` runs. The release check in `.github/workflows/release.yaml` replaces today's `uv run --isolated --with` step (it resolves other requirements from PyPI) with, after `uv build --all-packages`: `test -f "dist/rdf_persistence-${VERSION}-py3-none-any.whl"`; `test -f "dist/rdf_persistence_test_control-${VERSION}-py3-none-any.whl"`; `uv venv "$RUNNER_TEMP/check"`; `uv pip install --python "$RUNNER_TEMP/check/bin/python" "dist/rdf_persistence-${VERSION}-py3-none-any.whl" "dist/rdf_persistence_test_control-${VERSION}-py3-none-any.whl"` (the two local wheels satisfy each other; `pytest`, `pytest-testmon`, `pytest-xdist` and the runtime dependencies come from PyPI, where they are published); `"$RUNNER_TEMP/check/bin/python" -c "import rdf_persistence, rdf_persistence_test_control.run_queue; print(rdf_persistence.__version__)" \| grep -x "${VERSION}"`; `"$RUNNER_TEMP/check/bin/python" -m rdf_persistence_test_control.run_queue --workers`. Then `gh release upload "$TAG" dist/* --clobber` attaches both |
| Tests | the existing unit tests of the four modules (`tests/unit/testkit/test_{run_queue,selection_data,changed_tests,wide_run}.py`, `test_test_control_installed.py`, `test_test_control_imports.py`, `test_public_imports.py`, `tests/unit/tooling/test_changed.py`, `test_lanes.py`) change their imports and module names only, and stay in the unit lane, proving what they prove today; new `tests/unit/testkit/test_test_control_shims.py` and `tests/unit/package/test_test_control_distribution.py` (task 3.2, 3.3) |

## Algorithm / approach

Stage 1 (no dependency): 1.1 measurement ∥ 1.2 retry ∥ 1.3 NDJSON; then 1.4 dump, 1.5 restore
(both edit `tenant_dump.py`, one after the other); 1.6 docs. Stage 2 (after B5 stage 2 and B6
stage 3): 2.1 one session, 2.2 stored-file class, 2.3 docs. Stage 3 (no dependency, may run
before stage 2): 3.0 the workspace (lead), 3.1 the move, 3.2 the shims, 3.3 release and lockstep
check, 3.4 docs.

Example, a refused connection (D-1): one connect to Fuseki is refused (its listener is briefly
full or restarting); httpcore tries again at once and connects; the caller gets its answer, not
503. The retry window is 0.5 s at the default 3: an outage longer than that still answers 503,
after three attempts. A store that drops packets answers 503 after 15.5 s (RISK-1).

Example, a stream line (D-2): a book whose label is `"A\u2028B"` streams as the bytes
`{"label": "A\u2028B", …}\n` with the six characters `\u2028` escaped; `JSON.parse` of the line
gives the label back with the character.

Example, a restore of 400 MiB (D-3): while the archive is read and the quads parsed and rewritten
in a thread, `GET /books` on another tenant answers within its usual time.

### Anti-patterns

| Do not | Do instead | Why |
|---|---|---|
| Retry in `HttpAdapter.request` with a loop | The transport's `retries` | A loop would resend a request that reached the server (DEC-2) |
| Wrap a given `transport` in a retrying one | Use a given transport as given | Tests count the attempts they script |
| `asyncio.to_thread` for the archive steps | `anyio.to_thread.run_sync` | A cancelled `asyncio.to_thread` leaves the thread running while the `finally` closes the tar (D-3) |
| Return the opened tar from a thread step and close what came back | Store it in a holder made before the step | A cancelled caller loses the return value |
| Close in a plain `finally` | Close inside `CancelScope(shield=True)` | A cancelled scope refuses the closing thread call |
| Run the whole restore in one thread | One thread step per archive phase; blobs awaited on the loop | The file store and the store are async ports |
| Call `tar.close()` after a failure | `tar.__exit__` with the exception, as the `with` block does | A cut archive must not end like a whole one (`end` member rule) |
| Reuse `found` across sessions | One session for read, write and answer | Two sessions are the cost being removed |
| Answer a replace from `replacement` | Read after the write | The store holds the service's own slots and the new version |
| Change a budget to make the perf test green | Record the figure, `xfail` with the follow-up id | The test is the decision rule (DEC-4) |

## Error matrix

| Case | Where | Expected | Test |
|---|---|---|---|
| `HTTPS_PROXY` set, no transport given | `HttpAdapter` | the proxy used, as today; no retry through it | TC-1.2e |
| `ALL_PROXY` set, no transport given | `HttpAdapter` | no retrying mount; the proxy used, as today | TC-1.2f |
| Connection refused once, then accepted | `HttpAdapter` | answered, no error (httpcore's retry, switched on) | TC-1.2a; TC-1.2b (no answered request changes) |
| Connection refused `max_attempts` times | `HttpAdapter` | `unavailable` (503 at the route), as today | TC-1.2c |
| Read timeout after the request was sent | `HttpAdapter` | `unavailable` at once, no second send | TC-1.2d |
| `max_attempts=1` | `HttpAdapter` | `retries=0`: today's behaviour | TC-1.2a |
| A summary holds U+2028 or U+2029 | `ndjson_lines` | escaped; the parsed line equals the summary | TC-1.3a |
| `out.write` raises mid-dump | `dump` | the error propagates; the archive has no end blocks; nothing logged as dumped | TC-1.4c |
| The request is cancelled during a thread step | `dump`, `restore` | the step finishes, then the archive is closed; a restore cleans up as today | TC-1.4d, TC-1.5d |
| Cancelled while the step that opens the tar runs | `dump`, `restore` | the tar named by the holder is closed; nothing leaks | TC-1.4d, TC-1.5d |
| Cancelled, then the close runs | `dump`, `restore` | the close runs shielded and completes | TC-1.4d, TC-1.5d |
| `Tenancy.restore` raises mid-blobs | `restore` | the blob generator closed (`aclosing`), then the tar; cleanup as today | TC-1.5f |
| A damaged archive | `restore` `_head` | `InvalidBody` as today, raised from the thread | existing `test_tenant_dump.py` cases, unchanged |
| A blob member fails the key rule | `_blobs_async` | `InvalidBody`; `Tenancy.restore` drops the database and bucket as today | existing cases, unchanged |
| `rewrite` or `check_graphs` refuses | `Tenancy.restore` | `InvalidBody`, nothing created, as today | existing cases |
| Replace of an aggregate of another class | `replace` | `NotFound` after one read, no update sent | TC-2.1e |
| Stale `If-Match` | `replace` | `Conflict` from the guarded write, as today | TC-2.1d |
| Aggregate removed between the read and the write | `replace` | `NotFound` (the transaction's check of the stored graph), as today (DD-16) | TC-2.1d |
| An old test-control path imported or run with `-m`, new distribution installed | shim | `FutureWarning` naming the new path; the same behaviour and exit code | TC-3.2a, TC-3.2b |
| An old path, new distribution absent | shim | `ModuleNotFoundError` naming the install line | TC-3.2c |
| `test-control/pyproject.toml` version or pin differs from `VERSION` | lockstep test | red | TC-3.3a |
| The library imports `rdf_persistence_test_control` outside a shim | `.importlinter` | `make check-architecture` red | TC-3.1c |
| A perf figure past its rule | `test_write_costs.py` | red; recorded; `xfail` with the follow-up id | task 1.1 |

## Risks / Trade-offs

- **RISK-1** `max_attempts` now also applies to the store and identity clients, and httpcore
  retries a connect timeout as well as a refused connection. Likelihood certain for an unreachable
  store; impact the time before a 503: a refused connection 0.5 s more at the default 3 (3.5 s at
  5; httpcore waits 0 s, 0.5 s, 1 s, 2 s between attempts); a black-holed store `max_attempts` ×
  `connect_timeout_seconds` plus the back-off, 15.5 s at the defaults where today it is 5 s.
  Mitigation: the description, `reference/settings.adoc:28` and the upgrade note state both
  figures; a deployment lowers `max_attempts` or `connect_timeout_seconds`. Accepted.
  Accepted.
- **RISK-2** A connect retry hides a flapping store from the logs. Likelihood medium; impact an
  operator sees fewer 503s and later. Mitigation: none in the toolkit (httpcore logs at debug);
  accepted: the store's own monitoring sees restarts.
- **RISK-3** Worker threads and the default thread limiter: anyio allows 40 threads per process;
  a dump holds one at a time, a restore one at a time, but SHACL and framing share the same pool.
  Likelihood low; impact other requests wait for a thread during many concurrent restores.
  Accepted: restores are rare and closed by default (B6 DEC-15).
- **RISK-4** B5 or B6 land a different shape of `aggregates.py` or `_written_class` than D-4 and D-5
  assume. Likelihood medium; impact the task's lines move. Mitigation: task 2.0 re-reads both
  against the delivered code and folds the drift into D-4 and D-5 before stage 2.
- **RISK-5** The measurement is noisy on the shared machine. Likelihood high; impact a rule decided
  on noise. Mitigation: medians of three `make test-perf` runs; a figure within 20 % of its rule is
  recorded as "at the rule" and goes to the developer instead of a follow-up.
- **RISK-6** Tests that drove the old session pattern (a spy counting sessions, a fake raising on
  the second read) change meaning. Likelihood low; impact a test passes for the wrong reason.
  Mitigation: task 2.1 lists the suites that must stay green unchanged; any edit to one of their
  assertions is a finding for the lead.
- **RISK-8** A consumer upgrades without adding the second distribution. Likelihood medium; impact
  its `make test` fails with `ModuleNotFoundError` in the deprecation release (the shim names the
  install line), and with a plain import error after it. Mitigation: the shims' message, the
  upgrade note, `howto/test.adoc`. Accepted.
- **RISK-9** The two versions drift (a release bumps one file and not the other). Likelihood low;
  impact a test-control wheel pinned to the wrong toolkit. Mitigation: `test_test_control_distribution.py`
  fails when the version or the pin differs from `VERSION`; the release check builds both.
- **RISK-11** With an environment proxy set, a request through the proxy, or to a `NO_PROXY`
  host, is not retried (D-1). Likelihood medium where proxies are set; impact today's behaviour for
  those requests. Accepted: the proxy keeps working, which is the larger loss.
- **RISK-10** Stage 3 and B3 both edit the `Makefile` and `tests/unit/tooling/test_lanes.py`
  (B3 tasks 1.2 and 1.3). Likelihood certain if both are open;
  impact a merge conflict on the queue lines. Mitigation: the later PR rebases; the module rename
  is mechanical. Accepted.
- **RISK-7** A consumer calls `Tenancy.restore` directly with a list of blobs. Likelihood low (the
  documented call is `restore_tenant`); impact a `TypeError` at upgrade. Mitigation: the upgrade
  note; BREAKING in the PR.

## Open Questions

None. The developer answered every question on 2026-12-05 ([inputs/qa.md](inputs/qa.md)): Q-18
(b) gives D-7 and stage 3; Q-19 (d), Q-B14-1 (a), Q-B14-2 (a) and Q-B14-3 (a) confirm DEC-7, DEC-5,
DEC-6 and DEC-2 as written.

## Delivery decisions

- **DD-1** (developer, 2026-12-05). Stage 1 starts from develop `8a72ebe5a`, before
  `module-size-and-layers` stage 3 merges. That stage renames task 1.2's schema
  `model/technical/core/rp_core_services.yaml` to `rp_core_adapters.yaml` (its `name:` and
  `python_package` follow; the generated module moves from `core/services/generated/` to
  `core/adapters/generated/`) and changes only import lines in `_http.py`, `tenant_dump.py`,
  `tenancy.py`, `catalogue_routes.py`, `test_http.py` and `test_tenant_dump.py`. Task 1.2 edits
  the file under today's name; when stage 3 merges, this branch rebases, the `max_attempts`
  description moves to `rp_core_adapters.yaml`, and the lead runs `make generate` and
  `make check-architecture`. `tasks.md` stays as gated.
- **DD-2** (lead, task 1.2). D-1's "`ALL_PROXY` or `all_proxy` set in the environment" is read
  through `urllib.request.getproxies()` (its `"all"` key), not `os.environ`: the lint bans
  `os.environ` (TID251), and `getproxies` is the source httpx itself reads the proxies from, so the
  two cannot disagree. TC-1.2f covers both spellings.
- **DD-3** (lead, task 1.4). D-3's "a cancelled caller waits for the running thread step, then
  closes shielded" holds for anyio scope cancellation, which is how the ASGI stack cancels a
  request. A bare `asyncio` `Task.cancel()` is not stopped by anyio's shield, so the close step
  can start while a write step still runs. TC-1.4d and TC-1.5d therefore cancel through an
  `anyio.CancelScope`. Accepted: no toolkit code cancels a dump or restore task natively, and an
  archive cut that way is refused at restore (no `end` member). The dump's holder is `_Writer`,
  listed in the model guard's `HAND_WRITTEN` beside `_Head`.
- **DD-4** (lead, task 1.1). TC-1.1a's "5 runs each" holds for 1, 10 and 100 chapters; 1,000
  chapters runs once (one `POST` of 1,000 chapters takes 110 to 131 s on the toy service, so five
  would add about 10 minutes to every `make test-perf`), under `pytest.mark.timeout(600)`. The
  rule is read at 100 chapters (D-6), where five runs stay, so RISK-5's medians are unchanged.
- **DD-5** (lead, task 1.5). D-3 lists the removal of the relay plumbing inside `_head`, which
  would run it before `migrate_dataset`; the code before this change ran it after. The order is
  kept: one thread step, `_migrated`, migrates and then drops the plumbing, so a migration that
  rewrites a plumbing predicate cannot leave one behind. `_head` stops at `_check_stamp_agrees`.
- **DD-6** (lead, stage 1 review). The stage is reviewed in one pass of L2 and L3 (rule P-0005),
  with the dump and restore thread steps named as the recorded risk; the full review (L1, L2, L3
  apart; L4 and L5 together) runs once, at the end of the EPIC.

- **DD-7** (developer, option A, stage 1 gates). Stage 1 grew two modules past the size guard's
  ceilings (`tests/unit/tooling/test_module_size.py`; "a listed module may not grow",
  module-size-and-layers DEC-2 to DEC-4): `tenant_dump.py` to 582 lines against 467, and
  `tenancy.py` to 1,070 against 1,047. `tenant_dump.py` is split: the archive format and its
  worker-thread steps move to a new `tenancy/services/tenant_archive.py`, and `tenant_dump.py`'s
  ceiling drops to its new size. `tenancy.py`'s ceiling rises by 23 lines, to 1,070, for the
  threaded move and the shielded cleanup; splitting it is a refactor beyond this stage, left as a
  todo.

- **DD-8** (lead, stage 3 prepare). The repository's own guards follow the moved code, so nothing
  stops being checked: lint, mypy, the quality report, coverage, Sonar, the module-size guard (its
  `PACKAGES` and the three ceilings under their new paths) and the model guard (its hand-written
  list under the new paths) all name `rdf_persistence_test_control` where they name the library's
  packages today. D-7 lists none of them; without this the move would silently drop 1,318 lines
  out of every check.
- **DD-9** (lead, stage 3 prepare). The `.importlinter` contract lands in task 3.1 without
  `ignore_imports`; task 3.2 adds them with the shims. An `ignore_imports` line that matches no
  import fails `lint-imports`, so it cannot precede the shims it names.
- **DD-10** (lead, task 3.0). `uv lock` under uv 0.13.5 rewrote the lock at revision 5 (it was 3),
  which also drops redundant `python_full_version < '3.13'` markers. CI's `setup-uv@v6` installs the
  latest uv, which reads it; no resolved version changed.
- **DD-11** (lead, TC-3.3d). On a scratch worktree of the stage at its 3.1 commit, `VERSION`, both
  `pyproject.toml` versions, the `rdf-persistence==` pin and both `uv.lock` entries were bumped by
  hand to 0.32.0, as release-please would; `uv lock --check` exited 0 (uv records the workspace
  dependency as `editable = "."` with no specifier). D-7's fallback is not applied: the `==` pin
  stays, and TC-3.3e does not apply.

- **DD-12** (lead, task 2.0, 2026-12-09). The re-read of `aggregates.py` and
  `transaction_routes.py` at develop `0de546780` (RISK-4) found three drifts from D-4, folded into
  its sketch: the read before the write is `Session.stored_graph` (the toolkit's own read, hidden
  slots left in), not `get_graph`; a replace body goes through `_replace_triples`, whose
  `_completed` opens a fourth session and, under a guard with slot rules, reads the aggregate a
  third time in `Session.completed`; `_replace_class` returns `(kind, found)` and opens its own
  session. DEC-3's "the stored graph read once" covers the completion's read too, so
  `Session.completed` gains an optional `stored` (its one caller is `_completed`), and
  `rdf_persistence/persistence/services/session.py` joins task 2.1's files. D-5 matches the code
  as delivered (`transaction_routes.py:145`). The #932 fix (in flight) wraps the same writes in
  `session.transaction()` and makes `_triples` and `_replace_triples` return the body's
  references too: whichever merges second re-anchors, the session shape of D-4 holds either way.
- **DD-13** (lead, task 2.0, 2026-12-09). `write_all`'s planning pass (`_plan`) calls the same
  helpers (`_replace_class`, `_transformed`, `_replace_triples`), so their new `session` parameter
  reaches it: `write_all` opens its tenant session once, before the planning pass, and both passes
  (plan, then `session.transaction`) use it. Sessions per batch: 1 (today up to 3 per replaced
  write in the plan, plus 1); the planning pass reads each replaced aggregate once, the commit
  pass's `stored_graph` in `_apply` stays (it reads inside the transaction, so a write in the same
  batch is seen). Every `at(i)` call and every refusal stays as today. GitNexus impact at
  `0de546780`: `_written_class` LOW, `_transformed` LOW (callers `create`, `replace`, `_plan`),
  `Session.completed` one caller; `replace` and `create` unresolved by the index (receiver typing),
  their public signatures unchanged.
- **DD-14** (lead, task 2.2, 2026-12-09). The builder found that `TenantApi.transactions`
  (`tenant_routes.py`) builds a `TransactionApi` per request, so D-5's `__init__` alone would
  compute the stored-file class once per batch, not once at install. `TenantApi.__init__` builds
  the `TransactionApi` once and delegates to it; `tenant_routes.py` joins task 2.2's files and
  TC-2.2a counts 0 calls across two batches.
- **DD-15** (lead, task 2.1, 2026-12-09). With the read first, a replace of an aggregate that does
  not exist answers `NotFound` even when its body is invalid too; before, a class with no
  descendant parsed and validated first and answered `InvalidBody`. A class with a descendant
  already answered `NotFound` first, so the order is now the same for every class. Accepted (a
  missing target is the more basic error; nothing is written either way); pinned by TC-2.1i and
  stated in the upgrade note. Three existing assertions counted the old reads of a family replace
  (3) and now count 2, the effect TC-2.1a asks for (RISK-6, reviewed by the lead):
  `test_subclass_under_parent_path.py` (one row) and `test_write_transformers_route.py` (two
  rows). A replace of the tenant's root now calls `vet_root` (its own session, as before) while
  the write's session is open; `make test-containers` checks it on a real store.
- **DD-16** (lead, task 2.1, 2026-12-09). The error matrix said an aggregate removed between the
  read and the write answers `Conflict`; the code answers `NotFound`, before and after this stage:
  `Transaction.replace_graph` checks the stored graph and finds none. The matrix row and TC-2.1d
  are corrected to what the code does; nothing is written either way.

### Stage 1 review findings (L2+L3, 10 findings)

The lead raised three Warnings to Critical, because each leaves a spec scenario or the docs false:

- **R-3** (Critical) A restore cancelled while it reads a blob leaves its database and bucket:
  `Tenancy.restore` cleans up on `Exception` only, and the blob reads are now thread steps after
  both exist. Fix: clean up on any `BaseException`, shielded; a test that cancels during a blob
  step.
- **R-4** (Critical, lead-fixed) The upgrade note and the rp-catalogue scenario wrote the raw
  U+2028 and U+2029 where the escape was meant, saying the opposite of the code.
- **R-5** (Critical) httpx mounts each `NO_PROXY` host at the base transport even when no proxy is
  set, so those hosts got no retry. Fix: with no `http`, `https` or `all` proxy in `getproxies()`,
  the retrying transport is the client's `transport=` (there is no environment proxy to lose);
  with one, the `all://` mount as D-1 says. A test with `NO_PROXY` set and no proxy. Done:
  `_retrying_arguments` in `_http.py` picks `transport=` or the mount by `getproxies()`, and
  TC-1.2g holds a `NO_PROXY` host on the retrying transport.

Under the floor (not fixed in this stage; a todo each in Open issues):

- **R-1** TC-1.4d's `after_release >= 1` does not prove the shielded close ran (count
  `TarFile.__exit__` calls instead).
- **R-2** TC-1.4c's `match=END` matches "unexpected end of data" too; assert the missing end blocks.
- **R-6** TC-1.2c connects to `127.0.0.1:1` in the unit tier; loopback tests belong in
  `tests/integration/network/`.
- **R-7** `test_write_costs.py` patches the two locks and `validate_warm` without the `# X2` marker.
- **R-8** TC-1.5f does not check that the blob generator closes before the tar.
- **R-9** TC-1.4b repeats the member order TC-1.4a and an older test already prove.
- **R-10** One `Then` of the stream feature asserts three things.

### Stage 3 review findings (L2+L3, checker, cold reader)

The L2+L3 pass found no Critical or Warning; the checker passed (2 notes); the cold reader of
`howto/test.adoc` § test-control raised 15 problems. The lead raised one to Critical, because it
leaves the page false:

- **R-11** (Critical, lead-fixed) `howto/test.adoc` said the old paths "still work" in the release
  that ships the distribution, then that they raise `ModuleNotFoundError` without it. Rewritten to
  say first that the new distribution is installed in the same step as the upgrade (the same defect
  the lead fixed in `upgrade-notes.adoc` during 3.4).

Under the floor (not fixed in this stage; one todo in Open issues):

- **R-12** (reviewer) `run_queue.py:3` docstring lost the space in `-- <command...>`.
- **R-13** (reviewer) No test pins the release workflow's check steps to D-7's Release row; a text
  test in `tests/unit/tooling/test_ci_workflows.py` would keep both wheels uploaded.
- **R-14** (checker) The delta scenario "run by its new name" has no scenario-map row of its own;
  `test_run_queue_prints_a_worker_count_by_module_name` covers it under "run from outside the
  repository".
- **R-15** (checker) TC-3.2b's subprocess cases could not be shown red in the lead's scratch run (the
  installed tree had the shims); without the shims they exit 1 against 0. No defect.
- **R-16** (cold reader) Warnings in this stage's text: the types still come from
  `rdf_persistence.testkit.generated` with no sentence saying why (problem 3); the GitHub Release
  is not linked (4); the release that ships the distribution is not named, since release-please
  sets it (2).
- **R-17** (cold reader) Problems 5 to 15 are in text this stage did not write (environment
  variables, exit codes, jargon, the ini example); they predate it.

### Stage 2 review findings (L1+L2, L3+L4+L5)

Two grouped runs (MEDIUM): L1+L2 found 1 Critical, 4 Warnings, 3 Suggestions; L3+L4+L5 found 0
Critical, 3 Warnings, 6 Suggestions. Fixed in the one fix pass:

- **R-18** (L1, Critical) For a class with no descendant and a write transformer, the stored
  aggregate's class was no longer checked before the rules ran (`_replace_class` skips it for a
  family of one, and `_transformed` decoded the read as `old`), so a rule could run on an aggregate
  of another class and its error, or a 500, won over `NotFound`. `_transformed` checks the class
  before it decodes `stored`.

Under the floor (todo in tasks.md Open issues):

- **R-19** (L5, Warning, downgraded) An existence oracle through DD-15's 404-before-422: not
  reachable, since the PUT route's `may_modify` and the batch's `guard.decide` check the target
  before `Aggregates.replace` runs; only a direct caller of the public `Aggregates.replace` could
  tell. DD-15 stands.
- **R-20** (L3, Warning) `_transformed` (nine parameters) and `_replace_triples` take `tenant`,
  `principal` and `guard` beside a `session` that holds them.
- **R-21** (L2, Warning) `test_subclass_under_parent_path.py`: after the 3 → 2 edit, the test's
  name, row id and docstring still describe a family reading more than a lone class.
- **R-22** (L2, Warning) `_planning_read`'s slot-rules branch in a batch, and its no-read branch
  for a lone class, have no test of their own.
- **R-23** (L1, Warning) In a batch, `_planning_read` fires on `transforms(cls)`, not on the
  rules selected for the body's class, so a missing aggregate is refused at planning (its index)
  where the commit pass refused it before; the 404-first order of DD-15, in a batch.
- **R-24** (L2, Warning) TC-2.1f checks the 200 and one `vet_root` call, not the answer body.
- **R-25** (L3, Suggestion) `aggregates.py` at 538 lines: split `write_all`, `_plan`,
  `_planning_read`, `_apply` into their own module, in a change of its own.
- **R-26** (Suggestions) `_replace_triples`' docstring ("a guard always has it") should say "a
  guard with slot rules"; `Session.completed`'s `stored or …` reads clearer as `is None`;
  `replace` and `_plan` repeat one chain; the `rp.session` span now covers parse, SHACL and the
  transformers (longer spans); `write_all` opens its session before planning, so `TenantBehind`
  would precede a planning `InvalidBody` (unreachable past the route's tenant check).

The checker met five of six items; the sixth, `make check-map CHANGE=robustness-at-run-time`, was
red on stage 3's scenario "run by its new name" (R-14): its test now carries that scenario's marker
too. Two more notes under the floor:

- **R-27** (checker) Two tests of `test_write_round_trips.py` (the stale version, the invalid body)
  are mapped to the scenario "an aggregate of another class", which they do not describe.
- **R-28** (checker) `api.adoc` step 12 says a lone class is checked in step 7a "unless a write
  transformer applies"; the code checks it only when a rule is selected for the body's class (R-23).

### The epic's full review (L1, L2, L3 single, L4 with L5)

Run on 2026-12-09 after stage 2 merged (P-0005), over the three stages' merges (#831, #841,
#1048), each lens told not to re-raise R-1 to R-28. No lens found a Critical: L1 2 Warnings; L2 1
Warning, 2 Suggestions; L3 3 Suggestions; L4+L5 3 Warnings, 3 Suggestions. The lead checked each
raised one against the code. Fixed in one fix pass:

- **R-29** (L2, Warning) `Tenancy.restore` ran `_refuse_application_objects` on the event loop: a
  scan of every typed subject of the restored tenant, so a large legal restore stalled other
  requests, against stage 1's requirement. D-3 said the checks "read one graph each", true of the
  other two only. The scan runs in a worker thread, and the thread-recording test of the restore
  covers it.
- **R-30** (L1, Warning) NDJSON lines escaped U+2028 and U+2029 but not U+0085 (NEL), on which
  Python's `str.splitlines()` also splits: D-2's own reason. `_ndjson_line` escapes all three.
- **R-31** (L1, Warning; the owner chose the fix, 2026-12-09) With D-1's retries, a refresh of a
  stale key set holds the JWKS client's lock for up to about 31 s (about 10 s before) when the
  identity provider does not answer, and every authenticated request waited on it. The owner
  chose (2026-12-09), of two forms, that the JWKS verifier makes one connection attempt by
  default (`max_attempts=1` when no `HttpSettings` is passed), so the wait is what it was before
  D-1; a deployment that passes its own settings keeps its retries. Not chosen: answering with the
  held keys while a refresh is in flight, which would accept keys past their TTL during an outage.

Under the floor (todo in tasks.md Open issues):

- **R-32** (L4, L3, Warning) `tenant_dump` imports 13 underscore-named helpers of
  `tenant_archive` (D-3's split): the module's interface is named private.
- **R-33** (L4, Warning) `tenant_dump.restore`'s docstring and `kit_tenants.restore_tenant`'s:
  check each sentence on threads against stage 1 (the builder of R-29 reworded what was stale).
- **R-34** (L5, Warning) `_Budget.charge` and `_Counted.read` build the same refusal text; one
  helper.
- **R-35** (L3, Suggestion) A replace of the tenant root with a root validator opens a second
  session and reads the root again in `vet_root`: D-4's "one session, one read" holds without
  root validators. No wrong answer (`replace_graph` still checks the version).
- **R-36** (L3, Suggestion) No import contract stops `rdf_persistence_test_control` from importing
  more of `rdf_persistence` than `testkit.generated`.
- **R-37** (L2, Suggestion) The restore route copies the upload into its spooled buffer on the
  event loop (B6's RISK-11, its restore half), and no test restores a large tenant while timing
  the loop (would have caught R-29).
- **R-38** (L4, L5, Suggestions) `Session.completed`'s `stored or …` (R-26 again); `_http.py`
  re-implements httpx's proxy detection, so pin that behaviour in a test; `_moved.INSTALL_LINE`
  names a tag that a development checkout may not have.
