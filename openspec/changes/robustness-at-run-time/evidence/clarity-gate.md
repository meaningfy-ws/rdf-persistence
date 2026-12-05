# Clarity gate of robustness-at-run-time

The PLAN pair (`design.md` + `tasks.md`), scored with the full 13-item checklist and the
6-criterion rubric of `clarity-gate`. Acceptance at 8.8 or above (R-0005). At most two runs.

run 1, 2026-12-05, 8.85/10, pass under R-0005 (planner's own score)
run 2, 2026-12-05, 8.90/10, pass under R-0005 (planner's own score, after the developer's answers;
reads only run 1's gaps and the new stage 3): the five assumed answers are now the developer's
(consistency 9); stage 3 (D-7, tasks 3.0 to 3.5, `specs/rp-testkit`) checked for files, tests
first, TC tables and accept lines (actionability 9, specificity 9, structure 9, disambiguation
8.5: the reaper kept in the wheel is a leader's choice the lead confirms; reference clarity 8.5:
release-please's marker for the pin is named, its exact line is the builder's). Weighted 8.90.
Open: the B5 and B6 drift (task 2.0); the reaper choice (DEC-9).
run 3, 2026-12-05, 8.75/10, fail under R-0005 (fresh reviewer, independent of the planner); every
item verified in the code and folded in below; not re-gated (at most two runs per gate; the lead
decides).

## Run 3 (fresh reviewer): 8.75. Items and fixes

| # | Item (kind) | Verified | Fix |
|---|---|---|---|
| B1 | Passing `transport=` drops environment proxies (blocker) | yes: httpx 0.28.1 `_client.py:1399` `allow_env_proxies = trust_env and transport is None` | D-1: the retrying transport mounted at `all://`, client built with `transport=None`; no mount when `ALL_PROXY` is set (same key); proxied and `NO_PROXY` requests not retried (RISK-11); TC-1.2a amended, TC-1.2e (`HTTPS_PROXY`), TC-1.2f (`ALL_PROXY`); error rows; DEC-2; `rp-aggregate-store` requirement and scenario "an environment proxy is kept" |
| B2 | The release check must install both wheels together, not `uv run --isolated --with` (blocker) | yes: `release.yaml` uses `uv run --no-project --isolated --with`, which resolves other requirements from an index | D-7 Release row: the exact commands (`uv build --all-packages`, two `test -f`, `uv venv`, one `uv pip install` of both local wheels, an import of both packages with the version check, `-m rdf_persistence_test_control.run_queue --workers`); task 3.3 points at them |
| G1 | `ConnectTimeout` is retried too: a black-holed store takes 15.5 s | yes: httpcore `connection.py:159` retries `(ConnectError, ConnectTimeout)`; `connect_timeout_seconds` default 5.0 | RISK-1 restated with both figures; D-1; task 1.6 upgrade note; DEC-2 |
| G2 | The retry window is 0.5 s; the example overstated it | yes: back-off 0 s, 0.5 s at 3 attempts | Algorithm example narrowed to one refused connect |
| G3 | D-6: `SPARQL_PARSER_LOCK` is an `RLock`; which threads take each lock; the measure undefined | yes: `sparql_parsing.py:26` `RLock`; `_PYLD` a `Lock`, `jsonld.py:66`; framing in worker threads (`documents.py:331`, `:776`, `:850`); SPARQL built on the loop (`core/domain/sparql.py:20`) and parsed by the fake (`testkit/fakes.py:35`) | D-6: reentrant wrapper timing the outermost acquire; waits recorded by thread kind; share = wait ÷ (wall × 8) and largest loop wait ≤ 50 ms; the fake's parses make it an upper bound; TC-1.1b; DEC-4 |
| G4 | The git-subdirectory install needs `rdf-persistence` from the same source | yes: neither package is on PyPI (`release.yaml:3`) | D-7 install row: pin both to one tag, or install both wheel assets in one command |
| G5 | `uv.lock` current after release-please bumps the member's pin | not verifiable without a lock run (no `uv lock` in planning) | D-7: a by-hand bump and `uv lock --check` in task 3.3 (TC-3.3d); fallback: drop the `==` pin, check the version at import; TC-3.3a; `rp-testkit` scenario reworded to hold under either |
| G6 | RISK-10: B3 also edits `test_lanes.py` | yes: B3 `tasks.md:40`, `:62`, `:92` | RISK-10 |
| G7 | B6's RISK-11 has a restore half still on the loop | yes: B6 `design.md:307`, `:480-485` | Open issues and the proposal say "the dump half" |
| G8 | `TOOL_MODULES` lists three, `wide_run` not among them | yes: `public_imports.py:21` | D-7 Import rules row, task 3.1 |
| G9 | `jsonld.py` lines | yes: lock `:66`, uses `:78-96`, `:143` | design Context, `inputs/recheck.md` |

fresh re-score 9.2, 2026-12-05, 9.2/10, pass (the same fresh reviewer, after the fold-in). Two
small gaps folded in, not re-gated: TC-3.3e (the import-time version check raises `ImportError`,
run only if D-7's fallback is applied); D-7 says that under the fallback a local install not
re-synced after a release bump may fail the Makefile's queue line until `make install` runs.

Recorded: the reaper and the memory modules (`memory`, `memory_plugin`) stay in the main wheel
(DEC-9: the library's container fixtures import the reaper, `release_memory` is a public testkit
name); the reviewer confirmed the reason; the lead tells the developer.

## Run 1 (planner)

| Criterion | Weight | Score | Reading |
|---|---|---|---|
| Actionability | 0.25 | 9 | every task names files, layer, the test that fails first, a TC table and its accept line; stage gates per `AGENTS.md` |
| Specificity | 0.20 | 9 | lines on `9e2de5aa6`; figures for the retry back-off, the session and read counts, the decision rules |
| Consistency | 0.15 | 8.5 | five answers assumed (Q-18, Q-19, Q-B14-1 to -3); stage 2 rests on B5 and B6 shapes not yet delivered (RISK-4, task 2.0) |
| Structure | 0.15 | 9 | proposal, design (D-1 to D-6, approach, anti-patterns, error matrix, risks), tasks in two stages with waves, open issues |
| Disambiguation | 0.15 | 8.5 | the measurement's outcome is unknown by design; what follows each outcome is fixed (budget, `xfail`, follow-up, 20 % band to the developer) |
| Reference clarity | 0.10 | 9 | each finding to a task or a DEC (`inputs/recheck.md`); overlaps named with change, stage and task |
| **Weighted** | | **8.85** | |

Checklist notes: actionable yes; current, not aspirational, yes (re-checked); specific references
yes; planned versus present marked (today's lines versus B4, B5, B6's names); single source (DECs
in the proposal, cited elsewhere); MECE over the fifteen findings (each in scope, measured, or
closed by a DEC); error matrix rows each have a test; risks with likelihood, impact, mitigation or
acceptance.

Before run 1 the planner attacked the PLAN and folded in:

- A cancelled caller loses the return value of a thread step that opened the tar: open into a
  holder made before the step (D-3, anti-pattern, error rows, TC-1.4d, TC-1.5d).
- Under anyio's level cancellation a closing thread call in a cancelled scope raises at once: the
  close runs shielded (D-3, anti-pattern, error row).
- `Tenancy.restore` raising mid-blobs left the blob generator open: `aclosing` (D-3, TC-1.5f).
- A failed dump closed with `tar.close()` would end like a whole archive: close through
  `TarFile.__exit__` with the exception (D-3, TC-1.4c).
- A custom transport could drop TLS, pool or environment defaults: only `retries` is passed (D-1).
- A 1,000-chapter body may exceed the toy's limits: recorded as refused, the rule read at the size
  that fits (D-6).
- A behavioural retry test against a socket that starts listening late would race httpcore's
  zero first delay: the retry is httpcore's (P-0008), TC-1.2a proves it is on, TC-1.2b that no
  answered request changes.
- B5 edits `aggregates.py` in its stage 2, not stage 1: dependency corrected.

Gaps left open (none blocking): the five assumed answers (task 0.2); the drift of B5 and B6
(task 2.0).
