# Design: test-tooling-hygiene

> Derives from: EPIC `test-tooling-hygiene` (proposal.md, DEC-1). Issues #505, #506.

## Context

- `pytester` (pytest's own fixture) snapshots `sys.modules` when it is set up and restores it when
  it is torn down, so a module first imported during a test is gone from `sys.modules` afterwards,
  while objects that hold it (a package attribute, a class's globals) keep the old copy.
- `rdf_persistence_generation.cli` imports `steps` lazily, and `steps` imports linkml's linter and
  generators; the lint step patches `linkml.linter.linter.SchemaView` by its dotted name.
- `selection_data.store` copies the seed to `<entry>.<pid>.tmp`, renames it, then sorts the
  entries by `p.stat()` and deletes all but the newest eight, all inside one `try` of
  `_store_or_warn`.

## Decisions

- **PD-1 The fixture (DEC-1, #505).** A session-scoped fixture `generated` runs `make_project` in
  `tmp_path_factory`; pytest sets up a session fixture before a function fixture, so the first
  generation of the process happens before any `pytester` snapshot. `session` copies the project
  into `pytester.path` (`shutil.copytree`): the manifest records the project's paths relative to
  its folder, so the copy is fresh.
- **PD-2 Eviction (#506).** `store` calls `_evict(cache)` in its own `try`; an `OSError` there
  prints `cannot evict old seeds from the cache: <error>` and the store stands. `_evict` stats each
  entry through `_mtime`, which answers `None` for a vanished file, sorts the rest, deletes all but
  the newest `KEPT_ENTRIES`, then deletes every `*.testmondata.*.tmp` older than
  `TEMPORARY_MAX_AGE = 600` seconds (a store copies one seed, seconds at most).
- **PD-3 Names (#506).** `swap(..., store=)` becomes `share=`; `check_file` and
  `default_cache_dir` join `__all__`.
- **PD-4 The inverse path (#506).** `manifest.resolve_recorded(recorded, base)` beside
  `recorded_path`, both reading one table `PACKAGE_FOLDERS`; `freshness` uses it, and
  `_stat_entries` replaces the two repeated stat lines of `_snapshot`. `manifest.py` is a generator
  input, so `make generate` runs with it (P-0047).

## Test plan (R-0003: how each fix succeeds, how it fails, how it is checked)

| TC | Scenario | Succeeds when | Fails when | Tier |
|---|---|---|---|---|
| TC-1 | the freshness plugin file, `-n0` and `-n 4 --dist loadgroup` | every test passes | before PD-1: 18 of 20 tests error in set-up | generator unit (the file itself) |
| TC-2 | an entry vanished between glob and stat; an entry eviction cannot delete | the new entry is stored and no "cannot store" warning | before PD-2: the `FileNotFoundError` / `IsADirectoryError` reaches `_store_or_warn` | unit (`tests/unit/testkit/test_selection_data.py`) |
| TC-3 | a temporary file an hour old; one just written | the old one is deleted, the new one kept | before PD-2: nothing deletes `.tmp` files | unit |
| TC-4 | `check_file`, `default_cache_dir` | both in `__all__`, pinned by the PD-14 table of `tests/unit/testkit/test_changed_tests.py` | before PD-3 | unit |
| TC-5 | `default_cache_dir()` against `run_queue.lock_path(env).parent / "seeds"`, with and without `XDG_CACHE_HOME` | equal | one of the two copies moves | unit |
| TC-6 | a library, a generator and a project file through `recorded_path` then `resolve_recorded` | the same file back | before PD-4: no `resolve_recorded` | generator unit (`tests/generator/unit/test_freshness.py`) |

Checked by `uv run pytest <file>` (red before each fix, green after), `make lint`, and the task
gate `make test-changed check-quality`.

## Delivery decisions

- **D-1 The root cause of #505 is pytester's module snapshot, not a cache.** Reproduced with the
  issue's command; a debug script that generated two projects in one plain process passed, and a
  test using only the `pytester` fixture failed on its second run. After the first test,
  `rdf_persistence_generation.steps` and `linkml.linter.linter` were gone from `sys.modules` while
  `cli`'s `from rdf_persistence_generation import steps` still found the old `steps`; the patch by
  name then landed on a new `linkml.linter.linter`.
- **D-2 A toolkit fix was tried and withdrawn.** Patching the linter's `SchemaView` on the module
  object `Linter` came from (with its own red-then-green test) fixed the import error, but the same
  tests then failed in the pydantic generator's templates (`TypeError: object of type
  '_MissingType' has no len()`, a sentinel from a second copy of a module). Mixing module copies
  is the defect, and only the test sets it up; the change and its test were removed and
  `make generate` restored the manifests.
- **D-3 TC-1 is the issue's own test.** The issue asks for a unit test that makes two projects in
  one process: the plugin file is that test (every `session` test, and four that add a second
  project); it was red with `-n0` before PD-1 and is green with `-n0` and `-n 4`. No further test
  is added (P-0048).
- **D-4 No spec delta.** The requirement "A worktree reuses a green seed of its commit"
  (`rp-developer-checks`) still holds word for word: the cache keeps the newest eight seeds and a
  failure to store warns. The temporary files and the eviction warning are housekeeping under it;
  no spec gains a requirement.
- **D-5 Red seen for each behaviour.** TC-2 (both rows: "a stored entry reported failed"), TC-3
  (the hour-old file stayed), TC-4 (both names; see D-6), TC-6 (`ImportError: resolve_recorded`) failed
  before their fixes. TC-5 guards two copies that agree today: it passed at once, as the issue
  expects (a tie, not a fix). PD-3's rename and PD-4's `_stat_entries` change no behaviour; the
  existing restore and snapshot tests cover them.
- **D-6 TC-4 lives in the existing table.** A separate test of the two exports was written red
  first; the first task gate then failed the PD-14 table of `test_changed_tests.py`, which already
  pins each testkit module's `__all__` exactly. The two names went into that table and the separate
  test was removed (P-0048).
- **D-7 `resolve_recorded` keeps the old answer for a project file** (`base / recorded`,
  unresolved), so the snapshot keys the plugin stores do not change.
- **D-8 Task gate green, without selection data.** No seed in this worktree, so `make
  test-changed` fell back to the fast lane: 12338 passed, 2 xfailed, 353 s (669 s with 313 s in the
  test queue). The first run failed only D-6's table; a later `check-quality` failed on the format
  of one line, fixed, then every quality check passed (40 s). The generator files ran narrowly:
  `test_freshness_plugin.py` 20 passed with `-n0` and with `-n 4`, `test_freshness.py` green.
  `make check-all` is the owner's, in 1.4.
- **D-9 Archived before the PR**, as `test-and-cache-hygiene` was (`openspec archive
  --skip-specs`, no delta, D-4); task 1.4 stays open in the archive until the PR merges.
