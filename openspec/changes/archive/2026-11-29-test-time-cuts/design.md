<!-- PLAN (design half). Derives from EPIC test-time-cuts (proposal.md). DEC-n are the EPIC's;
     PD-n are planning decisions made here. -->

# Design: test-time-cuts

## Context

Test control already exists (archived changes `agent-test-control`, `test-control-testkit`): one
machine-wide queue (`rdf_persistence.testkit.run_queue`, lock at `~/.cache/meaningfy/pytest.lock`),
per-worktree selection data (`selection_data`, testmon, `.testmondata` plus
`.testmondata.commit`), and `make test-changed`, which selects by recorded execution for Python
files and by folder (`tests/changed.py` `classify`) for every other file, falling back to `make
test-fast` for `core`, shared test infrastructure and unmapped files.

What the measurements of 2026-11-28 (`inputs/seed.md`) show is wasted work, not a slow queue:

| Finding | Cost seen | Fixed by |
|---|---|---|
| 1. `rp-manifest.json` under `core/` falls back to `test-fast` | about 5 min plus queue per model-changing task | DEC-1, PD-1 |
| 2. Gates killed at the 600 s Bash timeout | the whole wait and run, repeated | DEC-6, PD-6 |
| 3. Narrow checks over whole folders on one process | 546 to 601 s per check | DEC-5, DEC-6, PD-4 |
| 4. Every worktree seeds, some red | about 8 min of exclusive queue per worktree | DEC-2 to DEC-4, PD-2, PD-3 |
| 5. Wait loops (`tail --pid`, `pgrep` + `sleep`) | a blocked turn | DEC-6, PD-6 |
| Freshness plugin at session start | about 0.7 s check per run (0.36 s import) | DEC-7, PD-5 |

Constraints: `rdf_persistence.testkit` is public and generic (no consumer terms); the library
never imports the generator; the guard and the cache must work for a consumer project (MWB2)
that enables them; nothing changes in CI.

## Goals / Non-Goals

**Goals:** a manifest-only change selects no tests; a worktree whose commit and packages match a
green seed gets it without running pytest; a wide single-process run outside make stops with a
hint; the rules and the brief carry the three habits; the freshness check costs nothing when
nothing changed, if the measurement says it is worth it.

**Non-Goals:** the EPIC's no-gos: lanes, floors, queue, workers, slow marks, CI, `check-all`.

## Decisions

- **PD-1 (DEC-1): where the manifest rule sits.** In `tests/changed.py` `classify`, directly
  after the `NO_TEST_ROOTS` rule (line 118), before the docs, shared-infrastructure and core
  rules: a path whose name is `rp-manifest.json` returns a selection with
  no paths, no fallback reason and the hint `<path>: make check-freshness covers it`. `tests/changed.py`
  holds its own constant for the name rather than importing the generator for one string; a
  tooling test asserts it equals `rdf_persistence_generation.manifest.MANIFEST_NAME`. Applies to every manifest, the toy fixtures' included (they are under
  `tests/fixtures/`, today a shared-infrastructure fallback), and
  `rdf_persistence_generation/generated/rp-manifest.json`, which stops selecting
  `tests/generator/` (the generator's Python files still select it). Both paths that reach
  `classify` with selection data (unchanged since the seed, and `_reverted_reasons`) go through
  the rule. Not covered, by design: schema files (`rdf_persistence/model/*.yaml`, shared
  infrastructure) and the core `shapes.ttl` and `context.jsonld`, which keep their fallback.
- **PD-2 (DEC-2): the cache's shape.** Directory `seeds/` beside the queue lock (`lock_path`'s
  parent, so `XDG_CACHE_HOME` moves both). An entry is one file,
  `<commit>-<digest>.testmondata`, where `<digest>` is the first 16 hex characters of the
  sha256 of `current_packages()`. The cache directory is a parameter of `store` and `restore`
  (default from `lock_path(os.environ).parent / "seeds"`), so tests point it at a temporary
  directory and never touch a real cache. Store: inside `swap`'s exclusive section, after
  `_fold_into_one_file` and before the rename, copy the folded `.testmondata.seed` with
  `shutil.copyfile` (new mtime, so eviction by age works) to `<entry>.<pid>.tmp`, then
  `os.replace` to the entry name (atomic on one filesystem), then delete all but the newest 8
  entries by modification time. Copying the folded seed under the lock means no reader has
  opened it yet, so no write-ahead log can hold data the copy misses (testmon opens its data in
  WAL mode). Restore: `selection_data restore` first runs `_delete_seed_files` (a killed seed's
  leftover `-wal` must not be folded in), reads the commit (`_seed_commit`: `HEAD` with a clean
  tracked tree; none means a miss), finds the entry, copies it to `.testmondata.seed`, checks the
  copy with the function `check` uses (factored to take a path), and only then calls
  `swap(root, 0, commit=commit, store=False)`, which takes the worktree lock and writes the
  commit file; `store=False` keeps a restore from copying the entry back into the cache. Exit
  0 on a hit; 75 on a miss, with one line saying why (no commit, no entry, entry damaged or of
  other packages). A damaged copy deletes the copy and the entry. Any `OSError` during restore
  (an entry evicted between lookup and copy, a read error) deletes the seed files and exits 75.
- **PD-3 (DEC-2, DEC-3): the Makefile.** `test-seed` runs `selection_data restore` first, outside
  the queue (a hit needs no lock and no workers); on 75 it runs the queued seed as today; any
  other non-zero exit fails the target. The restore line has no `swap` word and leaves the
  `--testmon` line's queue prefix as it is (`tests/unit/tooling/test_lanes.py` checks both).
  `swap` stores the data (PD-2) only when pytest exited 0 and a commit was given; on exit 1 it prints `seed has failing tests: kept in this
  worktree, not shared`. A store that fails (disk full, permission) prints a warning and does
  not change the seed's exit code.
- **PD-4 (DEC-5): the guard.** New module `rdf_persistence/testkit/wide_run.py`, a pytest plugin
  enabled from the root conftest's `pytest_plugins`. In `pytest_collection_finish(session)` it
  stops the session with `pytest.exit(message, returncode=ExitCode.USAGE_ERROR)` when all hold:
  `MAKELEVEL` unset, `CI` unset, `RP_WIDE_RUN` not `1`, not an xdist worker, fewer than 2
  workers (`config.getoption("numprocesses", default=None)`, which also covers `-p no:xdist`;
  `None`, 0 and 1 count as one process), not `--collect-only`, and `len(session.items)` (after
  deselection) is above the ini option `rp_wide_run_limit` (default 300). Message:
  `<n> tests on one process outside make. Narrow to one test file, or run make test-changed;
  RP_WIDE_RUN=1 runs it anyway.` Before task 1.3 sets the default, the lead collects each test
  file of the repository (`--collect-only -q`, one file at a time) and confirms none exceeds 300;
  a file that does raises the default above it, recorded in the task's commit body.
- **PD-5 (DEC-7): the freshness shortcut.** The plugin keeps
  `<rootdir>/.pytest_cache/rp-freshness.json` (written with plain `json`, so it works with
  `-p no:cacheprovider`). The snapshot is built without hashing or loading a schema
  (`current_inputs` does both, so it is not reused): the installed `linkml_version()`; the
  `(path, size, mtime_ns)` of each `pyproject.toml` the plugin reads, of every target's
  manifest, and of every input and output path the manifests record; and the `mtime_ns` of every
  directory that holds a recorded input (the schema folders, `templates/`, the generator
  package), which changes when a file is added or removed there. The plugin stats before it
  checks, compares with the stored snapshot, and on equality skips the check; otherwise it runs
  the full check and, when it is clean, writes the snapshot taken before the check through a
  temporary file and `os.replace`. Any missing or unreadable file, or an unreadable snapshot,
  runs the full check. Task 1.4 measures first: below 0.3 s saved per run at idle, no code (DEC-7).
- **PD-6 (DEC-6): the rule changes.** Through the rulebook (`rules.py`), by pull request: update
  P-0022 (a matching cached seed is copied, so the lead runs `make test-seed` even when another
  worktree seeded the same commit; it costs seconds); add a rule "run a gate in the background
  and wait for its completion notice; never in the foreground with a timeout", and a rule "a
  narrow check is the edited test file; a folder goes through make test-changed". The wait-loop
  ban is already a builder guard in `AGENTS.md`; the brief checklist in `develop/agents.adoc`
  adds the two new rules word for word.
- **PD-7 (DEC-8): generator inputs in a brief.** A new rule through the rulebook: "when a task
  edits a file listed under a manifest's `inputs` (the generator package,
  `rdf_persistence/schema/services/schema.py`, `schema_structure.py`), the brief says so and the
  builder works in its own worktree, running `make generate` there after each edit; the
  regenerated code goes into the task's commit". The brief checklist in `develop/agents.adoc`
  gains it word for word, and the builder guard in `AGENTS.md` names the exception (its own
  worktree). No code: the freshness plugin already prints `stale input: <path>` and the regenerate
  command.

## Algorithm / approach

Worked example, the next epic session after this change, three worktrees on develop `abc123`:

1. Lead A starts stage 1: `make test-seed` → `restore`: no entry `abc123-<d>` → 75 → queued seed,
   about 8 min, exit 0 → swap → store `seeds/abc123-<d>.testmondata`.
2. Lead B, same commit, same `uv.lock`: `make test-seed` → `restore` → hit, check sound → copy,
   swap → exit 0 in seconds. No queue.
3. Lead C on `abc123` with a changed `uv.lock` (another digest): miss → seeds normally.
4. A builder in B changes a generator template and the lead regenerates: changed files are the
   template, the generated `.py` files and ten `rp-manifest.json`. The manifests select nothing
   (hint); the template and the generator's `.py` select `tests/generator/` and by recorded
   execution; the generated `.py` files select by recorded execution; `test-changed` runs that
   selection, not `test-fast`. Had the builder edited `rdf_persistence/model/rp.yaml`, the
   schema would still fall back to `test-fast`, as today.
5. The builder types `uv run pytest tests/unit/api -n0` (about 700 tests): the guard stops it
   at collection, before any test, with the hint.

### Anti-patterns

- Hashing the inputs to key the freshness shortcut (that is the check).
- Holding the queue lock during `restore` (a hit must not wait behind a 5 min lane).
- Copying a seed into `.testmondata` directly (bypasses the swap's lock and commit file).
- Storing a seed from a dirty tree (no commit: `_seed_commit` returns none, so nothing is stored).
- A guard that counts collected tests before deselection (`-m`, `-k`): it would stop `-k` runs.

## Error matrix

| Failure | Detected by | Handling |
|---|---|---|
| Cache entry damaged (half-written, disk error) | `check` on the restored copy (`PRAGMA quick_check`) | delete the copy and the entry, miss (75), seed normally |
| Entry of other packages | digest in the name; `check` on the restored copy as second line | delete the copy, miss; seeds and stores its own |
| Two seeds store the same key at once | `os.replace` of a per-process `.tmp` | last writer wins, both files are whole |
| `restore` while a builder reads `.testmondata` | `swap` takes the exclusive worktree lock | waits for readers, as a seed's swap does |
| Store fails (disk full, read-only cache) | `OSError` | warning, seed exit unchanged |
| A builder opens the new data in WAL mode while it is stored | cannot happen: the copy is taken from the folded seed inside `swap`'s exclusive section, before the rename | none needed |
| Entry evicted by another store between lookup and copy | `OSError` (`FileNotFoundError`) | delete the seed files, miss (75), seed normally |
| A killed seed left `.testmondata.seed-wal` | restore runs `_delete_seed_files` first | stale log never folded in |
| linkml upgraded by `uv sync`, no file changed | `linkml_version()` in the freshness snapshot | full check runs |
| A file added to or removed from a template or schema folder | the folder's `mtime_ns` in the snapshot | full check runs |
| Two sessions write the freshness snapshot at once | temporary file and `os.replace` | last writer wins, file whole |
| Unit tests prune a real seed cache | the cache directory is a parameter; tests pass `tmp_path` and set `XDG_CACHE_HOME` | no test touches `~/.cache` |
| Dirty tree at restore | `_seed_commit` returns none | miss, says "tracked files differ from HEAD" |
| Guard in a pytester session inside our tests | inherits the outer environment (`MAKELEVEL` under make) | inner sessions are small; TC-6 covers the outer run |
| A make target runs pytest single-process on more than 300 tests | `MAKELEVEL` is set | not stopped, by design |
| Freshness snapshot stale after a `git checkout` with the same size and an older mtime | mtime_ns differs in practice; a checkout writes new mtimes | the full check runs; RISK-3 |
| `rp-manifest.json` changed alone and stale | `check-freshness` in `check-quality` (task gate) | gate fails there, as before |

## Risks / Trade-offs

- **RISK-1 (DEC-4, accepted):** a copied seed selects too few tests for a change, so a task gate
  passes and the break shows in the lead's `make check-all`. Likelihood low (same commit and
  packages, green seed, data checked). Impact: a stage's fix pass is found later.
- **RISK-2:** the guard stops a run someone needs (a lead profiling a folder by hand). Likelihood
  medium. Mitigation: the message names `RP_WIDE_RUN=1`; the limit is an ini option.
- **RISK-3:** the freshness shortcut misses a change that keeps size and mtime (a tool that
  restores mtimes). Likelihood very low. Mitigation: `check-freshness` in `check-quality` runs
  the full check on every task gate; the shortcut is only for narrow runs.
- **RISK-4:** agents keep the old habits despite the rules. Mitigation: the guard covers
  finding 3 mechanically; the lead's report check (trigger T1) covers 2 and 5.
- **RISK-6:** DEC-1 pays off less than finding 1 suggested: a schema edit still runs the fast
  lane (accepted; every theme reads the schemas). The gain is on generator and template changes.
- **RISK-5:** cache growth. Each entry is about 11 MB; 8 entries cap it at about 90 MB.
- Trade-off: matching only the exact commit (DEC-2) misses a worktree whose lead committed
  before seeding; it then seeds normally and stores its own entry.

### Test cases

| TC | Tier, file | Proves |
|---|---|---|
| TC-1 | unit, `tests/unit/tooling/test_changed.py` | `classify` of `rdf_persistence/core/domain/generated/rp-manifest.json`, of a `tests/fixtures/library/.../rp-manifest.json` and of `rdf_persistence_generation/generated/rp-manifest.json` gives no paths, no fallback, the hint; `rdf_persistence/core/domain/sparql.py`, `rdf_persistence/core/domain/generated/shapes.ttl` and `rdf_persistence/model/rp.yaml` still fall back; the constant equals `MANIFEST_NAME`; a planner case with selection data where the manifest differs from the seed's commit but not from the base (`_reverted_reasons`) gives no fallback |
| TC-2 | unit, `tests/unit/testkit/test_selection_data.py`, cache in `tmp_path` | a seed with exit 0 and a commit stores `<commit>-<digest>.testmondata`; with exit 1 it stores nothing and prints the warning; with no commit it stores nothing; the ninth store leaves the newest 8; the stored file is a copy of the folded seed taken before the rename |
| TC-3 | unit, same file | `restore`: hit swaps the data and writes the commit file (exit 0); no entry, other digest, dirty tree each exit 75 with their line; a damaged entry is deleted and exits 75; a stale `.testmondata.seed-wal` is deleted before the copy; an entry deleted between lookup and copy exits 75 with no seed files left |
| TC-4 | unit, same file | a store that raises `OSError` warns and keeps the seed's exit code |
| TC-5 | unit, `tests/unit/tooling/test_lanes.py` | the `test-seed` recipe runs `restore` before the queued seed and seeds only on 75 |
| TC-6 | unit, `tests/unit/testkit/test_wide_run.py` (pytester, environment set with monkeypatch) | 301 tests, no `MAKELEVEL`, no `-n`: exit 4 with the message, no test run; the same with `-n 1` and with `-p no:xdist`; 300 tests run; each of `MAKELEVEL`, `CI`, `RP_WIDE_RUN=1`, `-n 2`, `--collect-only`, `-k` narrowing to under the limit lets it run; the ini limit is read |
| TC-7 | unit, `tests/generator/unit/test_freshness_plugin.py` (pytester, own rootdir) | unchanged files skip the check; a touched input, a file added to a template folder, a deleted output, another `linkml_version()` each run it; a stale tree still stops the session; no snapshot after a failed check; a corrupt snapshot runs the check |
| TC-8 | `@manual`, lead, task 4.1 | the measured saving per run (idle and loaded), recorded in `develop/index.adoc` |

## Open Questions

None. The developer can drop DEC-7 at the scenario sign-off.

## Delivery decisions

Taken by the lead under R-0007 unless marked "developer"; all shown for validation at the end.

- **D-1 (developer, 2026-11-28): DEC-8, PD-7 and task 1.7 added in delivery.** A builder that
  edits a generator input stalls every pytest session until `make generate`; the brief carries
  it (rule P-0047).
- **D-2 (developer, 2026-11-28): two further rules in task 1.5.** P-0048 (hard): a task writes
  the minimal necessary and sufficient set of tests. P-0049: a test run is re-run only when its
  result is uncertain; `make check-all` near the end is the backstop. P-0049 overrides
  `epic-delivery`'s T1 and T2 test re-runs here. Upstream: meaningfy-ws/skillery#389, #390.
- **D-3: TC-8 measured, task 1.4 goes ahead with code.** The freshness check in process cost
  0.78 to 2.26 s per run (median 1.31 s, loaded: a seed was running) plus 0.60 s import, over the
  0.3 s bar. Numbers in `evidence/freshness.md`. PD-4's pre-check: the largest test file collects
  279 tests, so the limit stays 300.
- **D-4: one test run for the stage.** The four builders share one worktree and task 1.3 edits
  `tests/conftest.py` and `pytest.ini`, so every builder's `make test-changed` fell back to the
  whole fast lane on the same combined code. Builders run their narrow checks and `make
  check-quality` only; the lead's `make check-all` runs every test once. No `make
  test-containers` (no adapter changed). No second seed (no builders follow).
- **D-5: review set.** One stage, MEDIUM, test tooling only, no security surface: one L2 run and
  one L3+L4+L5 run, no L1 and no separate stage pass (P-0005 reads "an epic of one stage gets
  both on the same PR"; the evidence in meaningfy-ws/skillery#391 shows L2 and L3+L4+L5 cover
  the stage pass). Reviewers report Criticals in full and at most five Warnings per lens
  (skillery#392). The checker runs once after the fix pass.
- **D-6: no adversarial tester.** The PLAN has no `## Invariants` section, so the condition is
  not met.
- **D-8: review outcome.** L2: 5 findings, L3+L4+L5: 7 findings, none rated Critical by a
  reviewer. Re-labelled Critical (they break the hard rule P-0048), fixed by the lead as light
  chores (`lead-fixed: L2-1, L2-3`): the `green-with-a-commit` row duplicated the standalone
  store test; the `change_nothing` case duplicated the `warm` fixture's own assertion. Under the
  floor, not fixed:
  - L2-2: no test of two stores of one key; `os.replace` is atomic, the matrix row stands on it.
  - L2-4: `no-xdist` shares a branch with `over-limit`; kept, PD-4 names `-p no:xdist` as a case.
  - L2-5: P-0049 is not in the brief checklist; it binds the lead, not builders, by intent.
  - L4: an interrupted store leaves `<entry>.<pid>.tmp` (not evicted); eviction's `stat()` can
    race a concurrent eviction and report a failed store; `swap`'s `store` parameter shadows the
    function `store`; `check_file` and `default_cache_dir` are missing from `__all__`.
  - L5: no test ties `default_cache_dir` to `run_queue.lock_path`; `freshness._recorded_file`
    re-implements the inverse of `manifest.recorded_path` (moving it means editing a generator
    input, P-0047); two repeated stat lines in `_snapshot`.
  Follow-up: one issue for the L4 and L5 items.
- **D-7 (developer, 2026-11-28): the acceptance demo is skipped.** Recorded in
  `evidence/acceptance.md`; the four observations are not run.
