> Derives from: EPIC `client-for-servers` (proposal.md); issues #982, #983, #984, #985, #986. Decisions: DEC-1 to DEC-5 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-10 ([design.md#decisions](design.md#decisions)). Clarity gate: `evidence/clarity-gate.md` (the lead's).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). A TypeScript test's narrow check is
`make typecheck-client` (types) or the one Python test that runs it (`uv run pytest
tests/integration/client/test_typescript_client.py`, run tests). Builders never commit. Guards for
builders, as `AGENTS.md` words them: never run by hand `make test-fast` (it runs only as
`make test-changed`'s fallback), `make test`, `make test-changed`, `make check-all`,
`make test-seed` or `pytest --testmon`; wait for a long command through its completion notice,
never `tail --pid`, `tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs
`make generate` or `uv sync` in a shared worktree; stop a process by its PID only, never `pkill -f`
or any kill by pattern (it reaches other sessions' runs). **Manifest guard:** a task marked *(manifest input)* edits a file listed under
`inputs` of an `rp-manifest.json` (the generator package `rdf_persistence_generation/`, its model
and templates included): it stops every pytest session until `make generate` runs, so its builder
works in its own worktree and runs `make generate` there after each edit, the regenerated code (the
toy's `web/src/domain/generated/`, the served goldens) in the task's commit. Each new test carries
a `spec` marker naming the scenario of `specs/` it proves (a TypeScript test is marked through the
Python test that runs it); the builder runs `make scenario-map` in the same task. Commit body
`Refs: client-for-servers <task> <D-n>`. Review set for MEDIUM per `epic-delivery`; the checker per
stage.

**Tests moved or rewritten.** None (D-10). `tests/loopback.py` keeps its names; the client lane
(`make test-client`) and the `ui` lane (`make test-ui`) run their tests unchanged and prove what
they proved.

**Each stage starts** (lead): branch `feat/client-for-servers-<n>` from `develop`; re-read D-9 (did
another change edit the template or `_write_typescript`?) and re-anchor; `make reindex-graph`;
GitNexus `impact` on the stage's edited symbols (stage 1: `_write_typescript`, `client_file`,
`react_files`, `_refuse_client_owner`; stage 2: `start_on_loopback`, `serve_on_loopback` of
`tests/loopback.py`). A HIGH or CRITICAL goes to the owner. **Each stage ends** (lead): CHANGELOG
*Unreleased*; `make docs-reference`; `make reindex-graph` and `detect_changes`; `make check-all`
(and `make test-containers` in stage 2, which runs `tests/integration/network/`);
`make check-map CHANGE=client-for-servers` before the last stage's PR; review set; checker; PR into
`develop`.

## 1. Stage 1: a server can host the client (#982, #983, #984)

- [x] 1.1 The key takes `true` or a folder ([D-2](design.md#d-2); Q-1 answered) *(manifest
  input)*. Tier generator unit. Files: `rdf_persistence_generation/model/rp_generation.yaml`
  (`typescript_client`: `any_of` boolean or string, description names the folder form);
  `rdf_persistence_generation/config.py` (`_refuse_client_folder`, checking every string, `""`
  included, and run before `_refuse_client_owner` and `_refuse_react_owner`). Tests:
  `tests/generator/unit/test_generate_config.py`. Test first: TC-1.1a red (a path is refused by
  the `boolean` range today). If the generated field is not
  `bool | str`, stop and report (RISK-1).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.1a | `typescript-client = "web/src/adapters/api/generated"` on the owner entry | read as that string; no error |
  | TC-1.1b | `typescript-client = true`; absent | `True`; `False`, as today |
  | TC-1.1c | `"/abs/folder"`, `"../outside"`, `""`, `"a\\b"` | `ConfigError` naming the entry and `typescript-client`, nothing written |
  | TC-1.1d | a path on a non-owner entry among two writers | the error of today naming `toolkit-typescript` |
  | TC-1.1e | `react-layer = true` with a path | no error |
  | TC-1.1f | `typescript-client = ""` with `react-layer = true` | the `ConfigError` of `_refuse_client_folder` naming `typescript-client`, not `_refuse_react_owner`'s (the empty string is not read as an absent key) |

  Spec: `rp-generation` "A TypeScript target may hold the client runtime", scenario "a folder that
  is not a relative path".
- [x] 1.2 The client and the layer in the folder ([D-3](design.md#d-3)), after 1.1 *(manifest
  input)*. Tier generator unit. Files: `rdf_persistence_generation/steps.py` (`_client_folder`,
  `_write_typescript`); `rdf_persistence_generation/extensions/typescript.py` (`client_file(service)`,
  `react_files(service)`); `templates/typescript/rp_client.ts.jinja` line 3 (`{{ service }}`).
  Tests: `tests/generator/unit/test_typescript_client_module.py` (its `from "./rp_service"` assert
  at `:97` stays for `true`), `tests/generator/unit/test_react_layer_module.py`;
  `tests/generator/integration/test_generated_artefacts.py` (a case generating a tmp project with
  Example 1's entry, bare `tsc --strict` on its TypeScript folder);
  `tests/integration/client/test_client_folder.py` (new: the same project, `tsc --strict` on the
  client folder through `npx --prefix tests/client`, a tsconfig in `tmp_path` mapping
  `openapi-fetch` to `tests/client/node_modules`). Test first: TC-1.2a and TC-1.2f red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.2a | Example 1's entry | `rp_client.ts` staged in the client folder, line 3 importing `"../../../domain/generated/rp_service"`; the TypeScript folder has no `rp_client.ts` |
  | TC-1.2b | Example 1 with `react-layer = true` | `rp_react/` under the client folder; each `"../rp_service"` replaced by `"../../../../domain/generated/rp_service"`, each `"../rp_client"` kept |
  | TC-1.2c | `typescript-client = true`, with and without `react-layer` | every byte as before (today's tests stay green) |
  | TC-1.2d | `typescript-client` set to the TypeScript folder's own path | the same bytes as `true` |
  | TC-1.2e | a project run with `true`, then with a path (two `run` calls on one tmp project) | the second run writes the new folder and deletes the first run's `rp_client.ts` |
  | TC-1.2f | Example 1, bare `tsc --strict` on the TypeScript folder (no `node_modules`) | passes (red today: `rp_client.ts` is there and imports `openapi-fetch`) |
  | TC-1.2g | Example 1, `tsc --strict` on the client folder with `openapi-fetch` | passes |

  Spec: `rp-generation` "A TypeScript target may hold the client runtime", scenarios "the runtime
  in a folder of its own" (its `rp_client_fake.ts` half in 2.1), "the runtime moved from the
  TypeScript folder"; "A TypeScript target may hold the React layer", scenario "the layer follows
  the client's folder"; `rp-typescript-client` "The client is written to the folder its entry
  names" (both scenarios; the fake joins TC-1.2g in 2.1).
- [x] 1.3 A streamed raw body ([D-4](design.md#d-4); Q-2 answered) *(manifest input: the
  template)*. Tier client lane. Files: the template (`bytesBody` overloads). Tests:
  `tests/client/types/misuse.ts`, `tests/client/run/tenant-dump.test.ts`,
  `tests/client/run/files.test.ts`; markers on the Python test that runs them. Test first: TC-1.3c
  red at `make typecheck-client`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.3a | a dump's bytes as a stream of 3 chunks, `bytesBody(stream, "application/gzip", length)` to the restore route | restored; the tenant lists the dumped books |
  | TC-1.3b | a multipart body (256-byte `file` part) as a stream with its boundary media type and length, to `POST /libraries/{t}/scans` | 201; content read back equals the 256 bytes |
  | TC-1.3c | `bytesBody(stream)`; `bytesBody(stream, "x")` (in `misuse.ts`) | `@ts-expect-error` holds on each |
  | TC-1.3d | `bytesBody(blob)` | today's tests stay green |
  | TC-1.3e | a stream of 3 chunks with length 300, sent through the client to a `node:http` loopback server the run test starts, which records the request headers | `content-length: 300` received and no `transfer-encoding: chunked`; if not, the task stops (design error matrix) |

  Spec: `rp-typescript-client` "A raw body may be streamed" (all three scenarios).
- [x] 1.4 Server options and `maybeVersionOf` ([D-5](design.md#d-5); Q-4 to Q-6 answered), after
  1.3 (same template) *(manifest input: the template)*. Tier client lane and generator unit. Files:
  the template (`RpClientOptions`, `createRpClient`, `ApiError` constructor, `maybeVersionOf`);
  `tests/generator/unit/test_typescript_client_module.py` (`EXPORTS` gains `maybeVersionOf`).
  Tests: `tests/client/run/server.test.ts` (new), `tests/client/run/aggregates.test.ts` (TC-1.4f).
  Test first: TC-1.4a red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.4a | `networkErrorsAs: "api-error"`, `baseUrl` a loopback port nothing listens on (bound then closed by the test) | `ApiError` 503, `cause` a `TypeError` |
  | TC-1.4b | the same without the option | the `TypeError` |
  | TC-1.4c | the option, a call with an already-aborted signal | the abort error, not an `ApiError` |
  | TC-1.4d | `requireToken: true`, `token` gives `undefined`, an injected `fetch` that counts | `ApiError` 401; count 0 |
  | TC-1.4e | the same, `token` gives the owner's token, against the toy | the read answers 200 as without the option |
  | TC-1.4f | a listing's response: `maybeVersionOf`, then `versionOf` | `undefined`; an `ApiError` |
  | TC-1.4g | `RpClientOptions` without the new keys (today's run tests) | unchanged |

  Spec: `rp-typescript-client` "A server may ask the client for a refusal instead of a network
  error or a call without a token" (all scenarios); "The client keeps the service's version rules",
  scenario "an answer without a version".
- [x] 1.5 Docs, after 1.1 to 1.4 ([D-8](design.md#d-8)). Files:
  `docs/modules/ROOT/pages/howto/typescript-client.adoc` (§ "Call the client from a server": the
  two options, a `fetch` with `cache: "no-store"`, `maybeVersionOf`, the stream and the multipart
  pass-through, `duplex: "half"` on Node 18 or later or a current browser, no polyfill; § "Put the
  client in its own folder"); `docs/modules/ROOT/pages/reference/typescript.adoc` where it names
  where `rp_client.ts` is written; `questions.adoc` if a new question is answered; `:page-checked:`
  moved on each. The keys partial comes from `make docs-reference` (lead). Accept: `make check-docs`
  green.
- [x] 1.6 Close stage 1 (lead): as "Each stage ends"; PR `feat: let a server host the typed client`.

## 2. Stage 2: a consumer tests against the API's own types (#985, #986)

- [x] 2.1 The generated fake ([D-6](design.md#d-6); Q-7 answered) *(manifest input)*. Tier client
  lane and generator unit. Files: `templates/typescript/rp_client_fake.ts.jinja` (new);
  `extensions/typescript.py` (`FAKE_MODULE`, reserved at `:377`, `fake_file()`); `steps.py`
  (`_write_typescript` stages it with the client); `Makefile:240` (`TOY_TS` also leaves out
  `rp_client_fake.ts`); `tests/generator/integration/test_generated_artefacts.py:176-185` (the bare
  check leaves it out as it does `rp_client.ts`); `tests/generator/unit/test_typescript_client_module.py`;
  `tests/integration/client/test_client_folder.py` (the fake joins TC-1.2g). Tests:
  `tests/client/types/fake-misuse.ts` (new), `tests/client/run/fake.test.ts` (new; runs without
  the toy). Test first: TC-2.1a red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.1a | `answer("/libraries/{t}/books/{aggregate_id}", "get", 200, book, {version: "v1"})`, read `b1` of `t1` | the book; `versionOf` `"\"v1\""`; one call, template and params `t1`, `b1` |
  | TC-2.1b | `answer(".../books", "post", 201, book, {location: "b9"})`, a create | `memberIdOf` `b9` |
  | TC-2.1c | a replace answered 409 with a problem | `ApiError` 409 carrying it |
  | TC-2.1d | answers on `/libraries/{t}/books/{aggregate_id}` and `/libraries/{t}/books/{aggregate_id}/referrers`; a read of `.../referrers` | the second answers (segment count) |
  | TC-2.1e | a `DELETE` with no answer | `Error` naming `DELETE` and the path; the call recorded |
  | TC-2.1f | in `fake-misuse.ts`: an unserved path, an undocumented status, a body of another type | `@ts-expect-error` holds on each |
  | TC-2.1g | generator: `true`; Example 1 | `rp_client_fake.ts` beside `rp_client.ts` (in the client folder for Example 1), not in `index.ts`, same bytes twice; a consumer module named `rp_client_fake` refused |
  | TC-2.1h | bare `tsc` on the toy's generated folder (`test_generated_artefacts.py:176`, ES5 default, no `--target`); `make typecheck-client` (ES2022, compiles the toy's generated folder) | the bare check passes with `rp_client_fake.ts` left out; `make typecheck-client` compiles it |

  Spec: `rp-typescript-client` "A consumer fakes the service with a fake typed by its paths" (all
  scenarios); `rp-generation` "A TypeScript target may hold the client runtime", scenario "the toy
  asks for the runtime".
- [x] 2.2 The loopback launcher ([D-7](design.md#d-7); Q-3 answered). Tier integration (network
  folder) and unit. Files: `rdf_persistence/testkit/loopback.py` (new); `testkit/exceptions.py`
  (`LoopbackError`); `testkit/__init__.py` (lazy names, `__all__`); `pyproject.toml` `testkit`
  extra gains `uvicorn==0.55.0` (lead: `uv lock`, `uv sync`); the public-surface record if its
  check asks; `tests/loopback.py` delegates (D-7). Tests:
  `tests/integration/network/test_loopback_launcher.py` (new),
  `tests/unit/testkit/test_testkit_lazy_import.py`. Test first: TC-2.2a red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.2a | `build` returns `install_service` over the testkit's fakes; GET `/openapi.json` | 200, the document; after exit, connecting to the port is refused and the thread is gone |
  | TC-2.2b | `build` raises `ValueError("bad")` | `LoopbackError` naming `ValueError: bad` |
  | TC-2.2c | `build` returns after 0.3 s, `ceiling=0.2` | `LoopbackError` naming `127.0.0.1:<port>` |
  | TC-2.2d | a fresh interpreter imports `rdf_persistence.testkit` | `uvicorn` not in `sys.modules` |
  | TC-2.2e | the client lane and the `ui` lane over the delegating `tests/loopback.py` | green, run by the lead's `make check-all` |

  Spec: `rp-testkit` "The testkit serves an application on a loopback port" (all scenarios).
- [x] 2.3 Docs, after 2.1, 2.2 ([D-8](design.md#d-8)). Files: `howto/typescript-client.adoc`
  (§ "Test against the API's own types": the fake, then the launcher for a front end's integration
  tests); `develop/testing.adoc:32` (the testkit's launcher); `reference/upgrade-notes.adoc` only
  if the `testkit` extra's new dependency needs a line; `:page-checked:` moved. Accept:
  `make check-docs` green.
- [x] 2.4 Close stage 2 (lead): as "Each stage ends", with `make test-containers`; PR
  `feat: a generated fake and a loopback launcher for consumer tests`.

## Open issues

- [x] **Q-1 to Q-7** ([design.md#open-questions](design.md#open-questions)): answered by the
  owner 2026-12-08, (a) for each, the recommendation planned; no task changes.
- [x] ~~**#983's multipart half.**~~ Not done here: telling the consumer is the owner's to-do, outside the repository. Q-2 is (a), so the how-to's pass-through is the answer to "the
  `file` part of the multipart shape"; tell the consumer in #983 when stage 1 merges, so it drops
  its patch. Why: the issue asked for both shapes.
- [x] ~~**`openspec/changes/README.md` ninth wave.**~~ Not done here: rows W9-1 and W9-4 are the coordinator's to update. W9-1 reads "not started" though PR #1026 merged
  it, and W9-4 reads "shaped". The coordinator updates both rows with this PLAN's gate result. Why:
  the backlog is the coordinator's file, not this change's; the PLAN session does not edit it.
- [x] **The capability's Purpose.** Done at the archive. `openspec/specs/rp-typescript-client/spec.md`'s Purpose says
  the runtime is "written beside a target's types"; a delta cannot change a Purpose. At archive,
  `spec-stewardship` rewrites it to "in the folder its entry names" and adds the fake. Why: the
  truth must not contradict D-3.
- [x] **uvicorn in the `dev` group.** Once the `testkit` extra carries it, the `dev` group's line
  (`pyproject.toml:95`) may go if `dev` installs the extra; the lead checks at task 2.2. Why: one pin
  in one place. Done at the close: the line is dropped, [D-19](evidence/decisions-log.md).

## Roadmap

stage 1: 1.1 · 1.2 · 1.3 · 1.4 · 1.5 · 1.6;
stage 2: (2.1 ∥ 2.2) · 2.3 · 2.4.

1.1 to 1.4 share the generator package (the model, `steps.py`, the template) and run in order.
2.1 and 2.2 edit disjoint files.
