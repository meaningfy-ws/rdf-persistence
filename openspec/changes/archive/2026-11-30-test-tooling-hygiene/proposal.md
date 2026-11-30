<!-- Parents: issues #505 (test_freshness_plugin errors on a second make_project in one process)
     and #506 (test-time-cuts follow-ups: seed cache housekeeping and freshness helper reuse). -->

# EPIC: the freshness plugin's tests pass in any order, and the seed cache keeps its house

## Appetite

**TINY.** One test fixture (#505) and the review findings under the floor of `test-time-cuts`
(D-8, #506): two testkit modules and one generator module, each with its test.

## Why

- **#505.** `tests/generator/unit/test_freshness_plugin.py` errors in fixture set-up whenever a
  second test of the file runs in the same process (`rp_annotations.yaml` not found under the
  test's folder), so the narrow check of the file is red on a clean tree and the generator lane
  depends on how tests are spread over workers.
- **#506.** The seed cache (`rdf_persistence/testkit/selection_data.py`) lets the temporary files
  of interrupted stores pile up, reports a stored entry as failed when a concurrent store evicts an
  entry under it, shadows its own `store` function with a parameter and leaves two public names out
  of `__all__`; its folder repeats the queue lock's folder with no test tying them. The freshness
  plugin (`rdf_persistence_generation/testkit/freshness.py`) repeats the inverse of
  `manifest.recorded_path` and two stat lines.

## Solution outline

- **#505.** The cause is not a schema cache. `pytester` takes out of `sys.modules`, at the end of
  each test, every module first imported during that test. The generator imports linkml's
  generators lazily, so the first test's generation imports them inside that window; afterwards
  the generator's lazily imported `steps` module (still reachable as a package attribute) holds the
  old copies while a fresh lookup by name imports new ones. The lint step patches
  `linkml.linter.linter.SchemaView` by name: the patch lands on the new copy, the old `Linter`
  builds a plain `SchemaView` without the metamodel import map, and the import resolves against the
  project folder. With the lint patched by object, the next mixed copy fails instead (pydantic
  generator templates, `_MissingType`). So the fix is in the test: the file's project is generated
  once per process in a session fixture, set up before any `pytester`, and copied into each test's
  folder.
- **#506.** Every item as the issue lists it.

## Key decisions

- **DEC-1 (#505): fix the fixture, not the toolkit.** Reason: the defect is pytester's module
  snapshot meeting lazy imports; any toolkit patch fixes one symptom (proved: a by-object patch of
  the linter moved the failure to the pydantic templates). Generating once per process also makes
  the file faster. Rejected: patching the linter by object (insufficient); importing every linkml
  module the generator may need at the top of the test file (a list to keep in step).

## No-gos

- Any change to `SchemaLoadCache` or to linkml's import resolution: neither is involved.

---

## What Changes

- `tests/generator/unit/test_freshness_plugin.py`: the session fixture `generated`; `session`
  copies it into the `pytester` folder.
- `rdf_persistence/testkit/selection_data.py`: `_evict` (skips vanished entries, deletes temporary
  files older than `TEMPORARY_MAX_AGE`), called inside its own `try` in `store`; `swap`'s
  `store` parameter renamed `share`; `check_file` and `default_cache_dir` in `__all__`.
- `rdf_persistence_generation/manifest.py`: `resolve_recorded` beside `recorded_path`, both over
  one table `PACKAGE_FOLDERS`; the regenerated manifests follow.
- `rdf_persistence_generation/testkit/freshness.py`: uses `resolve_recorded`; `_stat_entries`
  replaces the repeated stat lines of `_snapshot`.
- Tests: `tests/unit/testkit/test_selection_data.py`, `tests/unit/testkit/test_changed_tests.py`
  (the PD-14 list of public names), `tests/generator/unit/test_freshness.py`.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

(none: see design.md D-4)

## Impact

- Code: two testkit modules and one generator module, no public behaviour of the library. The
  keyword `store` of `selection_data.swap` is now `share`; its only caller is `restore`.
