<!-- Parents: openspec/specs/rp-developer-checks (The tests of the changed files run on their own;
     The lead seeds the test selection of a worktree; Heavy test runs queue on the machine);
     openspec/specs/rp-testkit (A project queues and selects its tests with the testkit);
     docs/rules/P-0022; the archived changes agent-test-control and test-control-testkit.
     Serves: every epic session here and in MWB2, which share the machine and the queue.
     Seeds: inputs/seed.md. Q&A: inputs/qa.md. -->

# EPIC: Agents spend less time waiting for tests

## Appetite

**MEDIUM.** One new capability (a shared cache of green seeds) and one new guard in the testkit,
one selection rule fixed, and the rules and the brief changed; the queue and the lanes stay as
they are.

## Why

On 2026-11-28, with six worktrees active, a builder's task gate (`make test-changed
check-quality`) waited up to 25 minutes in the queue, and many gates were killed at the 600 s
Bash timeout and run again (`inputs/seed.md`). The queue is not too slow: it is fed work nobody
needs. `test-changed` falls back to the whole fast lane on every model change because of a
manifest no test imports, every worktree seeds for about 8 minutes, narrow checks run whole
folders on one process, and agents block their turns waiting for runs.

## Solution outline

A generator or template change selects the tests its Python changes reach, not the whole fast
lane; a schema edit still runs the fast lane, rightly, since every theme reads the schemas. A worktree
whose commit and packages match a green seed already made gets that seed in seconds. A builder
cannot start a wide single-process run by accident, and its brief tells it to run gates in the
background and to check only the file it edited. Success: on a task that changes the generator or its
templates but no schema, the gate runs the selected tests instead of about 11,500; a second worktree on the same develop commit seeds
in seconds instead of about 8 minutes; no gate in the next epic session is killed by a timeout.

## Key decisions

- **DEC-1 (finding 1):** A changed `rp-manifest.json`, wherever it sits, selects no tests and
  hints that `check-freshness` covers it; the task gate already runs `check-freshness` through
  `check-quality`, and the generated Python beside the manifest is selected by testmon as
  usual. Rejected: selecting `tests/generator/` (about 2 minutes for a file no test imports);
  ignoring every non-Python file under `generated/` (the shapes and context are read at run
  time, so their fallback stays). Scope, corrected at the PLAN attack (logged in
  `inputs/qa.md`): a schema edit (`rdf_persistence/model/*.yaml`) keeps its fallback, so DEC-1
  pays off on generator and template changes, where `make generate` rewrites every manifest.
- **DEC-2 (Q-2):** Green seeds are cached per machine under the queue's directory
  (`~/.cache/meaningfy/seeds/`), keyed by the seed's commit and a digest of testmon's package
  string. `make test-seed` copies a matching entry instead of running pytest; on a miss it seeds
  as today and then stores the result. The match is on the commit `HEAD` is on, with a clean
  tracked tree, as the seed already records it. Rejected: a manual `FROM=<worktree>` copy (leads
  forget it); seeding only the main checkout (breaks when develop moves); matching an ancestor
  commit (correct but less selective, and harder to explain).
- **DEC-3 (Q-3):** A seed that ends with failing tests (pytest exit 1) is still swapped into its
  worktree, as today, and prints a warning; it is never stored in the cache. Rejected: refusing
  red seeds (the worktree would fall back to the fast lane until green).
- **DEC-4 (Q-5):** A copied seed passes `selection_data check` before it is swapped in; a
  failing check deletes the copy and seeds normally. The lead's `make check-all` before the PR
  stays the backstop for a selection that missed a test; that risk is accepted.
- **DEC-5 (Q-4, Q-6):** A testkit pytest plugin stops a run that is outside make (no
  `MAKELEVEL`), outside CI, on one process, and collects more than 300 tests, with a message
  saying to narrow to one test file or run `make test-changed`, and naming `RP_WIDE_RUN=1`. The limit is an ini option.
  It lives in the testkit so MWB2 can enable it. Rejected: a warning only (agents do not read
  it); a `make test-narrow` target (one more command to learn, and the bare run stays open).
- **DEC-6 (findings 2, 3, 5):** The rules and the brief say: a gate runs in the background and
  is waited for through its completion notice; a narrow check is the edited test file;
  no `tail --pid`, `pgrep` loop or `timeout` wrapper around a wait. P-0022 also says the seed
  comes from the cache when one matches. Changed through the rulebook, by pull request.
- **DEC-7 (Q-8):** The freshness plugin skips its check when no file it would compare has
  changed since its last clean check in that worktree, judged by size and modification time.
  The first task measures it; if the saving is under 0.3 s per run at idle, the lead closes the
  task with the measurement and no code.
- **DEC-8 (developer, 2026-11-28, added in delivery):** A file the generator reads, listed under
  `inputs` of an `rp-manifest.json` (the generator package, `rdf_persistence/schema/services/
  schema.py` and `schema_structure.py`), stops every pytest session once edited, until `make
  generate` runs: the freshness plugin sees a stale input. The plugin already names the input
  and the command, so no code changes. The brief carries it: when a task edits such a file, the
  lead says so in the brief and gives the builder its own worktree, where the builder runs `make
  generate` after each edit and the regenerated code goes into the task's commit. Rejected: the
  lead regenerating on request mid-task (the builder is blocked between edits); a builder
  running `make generate` in a shared worktree (it rewrites files other builders' tests read).

## Rabbit-holes

- Reworking the queue (fairness between worktrees, worker caps per lane). Out of this appetite.
- Sharing seeds across machines or in CI. The cache is per machine.
- Making testmon itself see non-Python files. DEC-1 handles the one file that matters.
- Hashing every input to key the freshness cache: that is the check it would save.

## No-gos

- No change to the lanes, the coverage floors, the queue lock or the worker count.
- No marking of slow tests and no test deleted or moved.
- No change to `make check-all` or what CI runs.
- No cache eviction policy beyond keeping the newest entries (a fixed count).
- No hook that blocks commands; enforcement is the plugin, the rules and the lead's report check.

---

## What Changes

- `tests/changed.py`: a changed `rp-manifest.json` selects nothing and hints `check-freshness`.
- `rdf_persistence/testkit/selection_data.py`: `seed` looks up and stores green seeds in a
  per-machine cache; a red seed warns.
- A new testkit plugin, enabled in `tests/conftest.py`, stops wide single-process runs outside
  make.
- `rdf_persistence_generation/testkit/freshness.py`: a size-and-mtime shortcut (DEC-7, measured
  first).
- Rules: P-0022 updated; new P-0045 (gates in the background), P-0046 (the narrow check),
  P-0047 (generator inputs in a brief, DEC-8), P-0048 (the minimal necessary and sufficient
  set of tests) and P-0049 (re-run a test only when its result is uncertain), the last two
  added by the developer during delivery (D-2). `AGENTS.md`, `develop/agents.adoc` (brief),
  `develop/testing.adoc`, `develop/index.adoc` (durations), `user-manual/test.adoc` (the cache
  and the guard for consumers).

### As delivered (stage 1, one PR)

| Promised | Delivered | Differs |
|---|---|---|
| Manifest rule (DEC-1) | `tests/changed.py`; the name check lives in the generator's tests | the equality test moved pyramids (the library's tests import no generator code) |
| Seed cache (DEC-2 to DEC-4) | `selection_data` `store` / `restore`, `make test-seed` restores first | the cache path is rebuilt in `selection_data`, which may import nothing from the testkit; follow-up #506 |
| Wide-run guard (DEC-5) | `rdf_persistence/testkit/wide_run.py`, ini `rp_wide_run_limit = 300` | under `-n 1` it counts at the xdist controller |
| Rules and brief (DEC-6, DEC-8) | P-0022, P-0045 to P-0049 | two more rules than shaped (D-2) |
| Freshness shortcut (DEC-7) | snapshot in `.pytest_cache/rp-freshness.json` | none; measured 1.31 s median under load (D-3) |
| Acceptance demo | skipped by the developer (D-7) | the observations rest on TC-1 to TC-6 |

Not delivered: nothing shaped. Found on the way: #505 (a pre-existing set-up error in the
freshness tests under workers) and #506 (follow-ups under the review floor).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-developer-checks`: the changed-file selection (manifest rule), the seed (cache, red seed).
- `rp-testkit`: the wide-run guard as a testkit plugin a project enables.
- `rp-generation`: the freshness plugin's shortcut when nothing changed (DEC-7).

## Impact

`rdf_persistence.testkit` (public: a new plugin module, `selection_data` behaviour),
`rdf_persistence_generation.testkit.freshness`, `tests/changed.py`, `tests/conftest.py`, the docs
and rules named above. MWB2 gains the guard and the cache when it upgrades and enables them.
