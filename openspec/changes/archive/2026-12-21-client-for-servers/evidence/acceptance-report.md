# Acceptance report: client-for-servers

Change: `openspec/changes/client-for-servers`. Run against `develop` at `949370998` (after PRs #1139
and #1143), 2026-12-21, in a fresh worktree.

## 1. In short

The TypeScript client that the toolkit generates was built for a browser. A server (a Next.js
route handler) could not host it, stream an upload through it, or test against it without
hand-written fakes and a hand-written test server. It now can: the entry names the folder the
client is written to; a raw body may be streamed; the client has server options (an injectable
`fetch`, network failures as a 503 `ApiError`, a refusal of a call without a token, and a
non-throwing `maybeVersionOf`); a generated fake typed by the service's own `paths` replaces
hand-written fakes; and the testkit serves any installed service on a loopback port
(`serve_on_loopback`). Nothing changes by default: every new setting keeps today's behaviour.

## 2. What was done

- **Stage 1, a server can host the client** (#982, #983, #984): PR #1139. Tasks 1.1 to 1.6.
- **Stage 2, a consumer tests against the API's own types** (#985, #986): PR #1143. Tasks 2.1 to 2.4.

(#982 to #986 are the consumer's issues.) The how-to `howto/typescript-client.adoc` was written
inside both stages.

## 3. How it was done

Test first, in the tiers of `tasks.md`. The generator's key `typescript-client` takes `true` or a
relative folder; the template `rp_client.ts.jinja` gained the stream overload and server options;
`rp_client_fake.ts` is generated beside the client; the launcher moved from the tests into
`rdf_persistence/testkit/loopback.py`, with `uvicorn` in the `testkit` extra.

## 4. Decisions to vet

Delivery decisions D-1 to D-18 are in `evidence/decisions-log.md`. Those a developer might not
accept unread:

- **D-5**: the folder check is written by hand, not through `pattern_typescript`. Consequence: two
  checks could drift. Recommendation: accept, the cases are tested.
- **D-12**: the `dev` group keeps its `uvicorn` line, since it was not shown that `dev` installs
  the `testkit` extra. Consequence: one pin in two places. Recommendation: accept now; settle it at
  the archive (checked in the close, step 2).
- **D-16, D-17**: `Loopback` is a plain read-only class, not a dataclass; the thread join waits
  at least 10 s. Recommendation: accept.
- **D-14**: the review Warnings below were left unfixed under the floor. Recommendation: accept.

## 5. Demo and assessment

Appetite MEDIUM, so the demo is offered and may be skipped; it was run instead, through the test
suite against the real toy service, because the criteria are scenarios of the three delta specs and
each has a test marked with it (`tests/audit/scenario-map.csv`).

What was run on the merged `develop`:

- `make check-map CHANGE=client-for-servers`: passes (every ADDED scenario is marked by a test).
- The 29 scenarios' tests, listed below: 190 passed in the first run. 11 tests of
  `tests/integration/client` failed there because the fresh worktree had no `node_modules`
  (`Cannot find package '@vitejs/plugin-react'`), a set-up fault, not a code fault. After
  `make client-deps web-deps`, `tests/integration/client` ran again: 15 passed, 0 failed.
- The client runs against the toy over loopback (`test_the_client_runs_against_the_toy`), the
  closest thing to a user's demo: a dump restored from a 3-chunk stream, a multipart upload as a
  stream, a 503 refusal on a dead port, a call refused without a token (0 requests sent), the fake's
  answers, and `maybeVersionOf`.

Machine load, from `uptime`: load average 19.9 to 24.8 over the runs (heavily loaded); no timing
was measured, so nothing here depends on it.

### Per-criterion result

All 29 criteria: **pass**.

| Capability | Requirement: scenario | Test | Result |
|---|---|---|---|
| rp-generation | runtime: the toy asks for the runtime | `test_typescript_client_module.py` (5 tests: exact surface, same bytes twice, fake beside client, header, consumer name refused) | pass |
| rp-generation | runtime: the key on the wrong entry | `test_generate_config.py::test_a_client_folder_off_the_owner_gets_the_owner_refusal`, `::test_the_client_key_is_checked_across_entries` | pass |
| rp-generation | runtime: no key, no change | `test_generate_config.py::test_a_project_without_the_key_reads_as_before`, `test_typescript_client_module.py::test_the_key_adds_the_runtime_and_changes_no_other_file` | pass |
| rp-generation | runtime: in a folder of its own | `test_generate_config.py::test_the_client_key_reads_a_folder_path` and 3 more | pass |
| rp-generation | runtime: moved from the TypeScript folder | `test_generated_artefacts.py::test_a_key_changed_to_a_folder_moves_the_client` | pass |
| rp-generation | runtime: not a relative path | `test_generate_config.py::test_a_client_folder_that_is_not_a_relative_path_is_refused` | pass |
| rp-generation | React layer: the toy asks for the layer | `test_react_layer_config_adversarial.py`, `test_react_layer_module.py::test_two_runs_write_the_same_layer` | pass |
| rp-generation | React layer: without the client | `test_react_layer_module.py::test_the_react_key_needs_the_client_key` | pass |
| rp-generation | React layer: follows the client's folder | `test_react_layer_module.py::test_the_layer_follows_the_clients_folder` | pass |
| rp-testkit | an installed service over HTTP | `tests/integration/network/test_loopback_launcher.py::test_an_installed_service_is_served_then_stopped` | pass |
| rp-testkit | an application that fails to build | `::test_a_build_that_raises_is_named` | pass |
| rp-testkit | a server that does not start in time | `::test_a_server_that_starts_late_names_the_port` | pass |
| rp-testkit | the testkit loads without the server | `tests/unit/testkit/test_testkit_lazy_import.py` | pass |
| rp-typescript-client | a server-only folder | `test_generated_artefacts.py::test_the_typescript_folder_holds_no_client_and_compiles_bare` | pass |
| rp-typescript-client | the client in its folder compiles | `tests/integration/client/test_client_folder.py::test_the_client_in_its_folder_compiles_strictly` | pass |
| rp-typescript-client | a dump restored from a stream | `test_typescript_client.py::test_the_client_runs_against_the_toy` | pass |
| rp-typescript-client | a multipart upload passed on as a stream | same | pass |
| rp-typescript-client | a stream without its length does not compile | `::test_the_toy_client_compiles` | pass |
| rp-typescript-client | a network failure becomes a refusal | `::test_the_client_runs_against_the_toy` | pass |
| rp-typescript-client | a network failure stays an error by default | same | pass |
| rp-typescript-client | an aborted call stays an abort | same | pass |
| rp-typescript-client | no token, no call | same | pass |
| rp-typescript-client | a token given, the call sent | same | pass |
| rp-typescript-client | fake: a documented answer through the client | same | pass |
| rp-typescript-client | fake: a create answers its member id | same | pass |
| rp-typescript-client | fake: a problem answer | same | pass |
| rp-typescript-client | fake: an answer the document does not allow does not compile | `::test_the_toy_client_compiles` | pass |
| rp-typescript-client | fake: a call without an answer | `::test_the_client_runs_against_the_toy` | pass |
| rp-typescript-client | version rules: a stale write | same | pass |
| rp-typescript-client | version rules: an answer without a version | same | pass |

(29 scenarios: 9 + 4 + 16 over the three capabilities; `make check-map` confirms each is marked.)

Gates the lead ran at each stage (`make check-all`, `make test-containers`) are recorded in the
PR bodies of #1139 and #1143; they were not re-run here.

## 6. Measurements

No measure defined by the PLAN.

## 7. Left open

- Review Warnings left under the floor (D-14 and the stage 1 hand-over): `_service_path` uses
  `os.path.relpath` (a Windows run would write `\`); `_refuse_client_folder` lets control characters
  through; no test for a client folder inside or around the TypeScript folder, and `rp_react/` is
  compared as text; `networkErrorsAs` turns a `TypeError` abort reason into `ApiError` 503; the
  fake's tests miss several edge cases; `decodeURIComponent` can throw before a call is recorded;
  `Loopback.app` is `Any`; the listening socket is not closed explicitly on success.
- Owner to-dos outside the repository, not done: tell the consumer in #983 that the multipart half
  is the how-to's pass-through; update the ninth-wave rows W9-1 and W9-4 of
  `openspec/changes/README.md`.
- At the archive: rewrite the Purpose of `specs/rp-typescript-client`, and check the `dev` group's
  `uvicorn` line (D-12).

## 8. Your answer

Reply `accept client-for-servers` or `reject client-for-servers: <what is wrong>`. (Standing
acceptance of 2026-12-20 applies.)
