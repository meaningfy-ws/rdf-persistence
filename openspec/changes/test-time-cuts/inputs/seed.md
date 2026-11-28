# Seed: test-time-cuts

Secondary input, never groomed. The primary, shaped truth is `../proposal.md`.

## The ask (developer, 2026-11-28)

"take another look at the test running in this repo, how much time does it take, ask other
session, or see other worktrees. and check langfuse as well. do you see any ways to reduce the
time? perhaps are they called too often? or too many?"

Then: "yes address all 5 points, shape this into an epic first and then plan it."

## What was read (2026-11-28, about 22:00, six worktrees active, load 22 to 28 on 20 cores)

- `Makefile` (lanes, `run_queue`, `test-changed`, `test-seed`), `pytest.ini`,
  `tests/changed.py`, `rdf_persistence/testkit/{run_queue,selection_data,changed_tests}.py`,
  `rdf_persistence_generation/{manifest.py,testkit/freshness.py}`.
- `docs/modules/ROOT/pages/develop/index.adoc#how-long-the-checks-take`,
  `develop/testing.adoc`, `docs/rules/P-0022`.
- The release run's log `temp/check-all-release.log` and every `rp-wt/*/temp/*.log`.
- `~/.cache/meaningfy/pytest.lock` and `ps` (who holds the queue).
- Langfuse, `Tool: Bash` observations over 2026-11-21 to 2026-11-28 (the store keeps about a
  week), filtered on latency above 60 s.
- The peer sessions were idle; their logs and traces answered, so none was messaged.

## Measurements

| What | Time | Source |
|---|---|---|
| `make test-unit` (9,267) / `test-feature` (120) / `test-generator` (2,235) | 4:46 / 0:53 / 1:50 | `temp/check-all-release.log` |
| `make test-fast` (about 11,500, 17 workers) | 5:00 to 5:31 | gate logs of three worktrees |
| `make test-seed` | 7:27 to 7:53 | `test-seed.log` of two worktrees |
| Queue wait before a heavy lane | up to 1,543 s | `collection-members-route/temp/attack-gate.log` |
| One test file, `uv run pytest` | 5.5 s with the freshness plugin, 2.5 s without (one sample, load 28) | measured |
| The freshness check alone, in process | import 0.36 s, check 0.68 s (load 23) | measured |

## Findings (the five points)

1. **The manifest makes `test-changed` fall back.** `make generate` rewrites
   `rp-manifest.json` under every `generated/` folder; `classify` treats the one under `core/`
   as a core change and runs `make test-fast` (about 11,500 tests). Gate logs:
   `rdf_persistence/core/domain/generated/rp-manifest.json: core is imported by every theme; run
   make test-fast`. No library code reads the manifest; only the freshness check and
   `tests/generator/*` do.
2. **Gates are killed by the 600 s Bash timeout.** Many Langfuse calls of `make test-changed
   check-quality` end at 600.4 to 601.2 s; logs show `make[1]: *** [test-fast] Error 143`.
   The wait and the work are lost and re-run.
3. **Narrow checks run whole folders on one process.** `uv run pytest tests/generator -n0`
   (about 2,300 tests) and five `tests/unit/api` files with `-n0` took 546 to 601 s.
4. **Every worktree seeds, some on a red tree.** Five seeds today, about 8 min each under the
   queue lock; `uml-workflow-assignee-tags` seeded with 31 failures, `collection-members-route`
   with 3 and an `rp-generate failed` error.
5. **Wait loops.** `timeout 115 tail --pid=...` and `timeout 280 bash -c 'while pgrep ...; sleep
   5'` in builder sessions, against the builder guards.

Smaller: the freshness plugin's session start; the slowest unit tests not marked `slow`.
