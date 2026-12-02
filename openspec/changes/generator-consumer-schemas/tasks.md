> Derives from: EPIC `generator-consumer-schemas` (proposal.md), #709, #710, #695. Decisions: DEC-1 to DEC-6 (proposal.md), [D-1 to D-4](design.md).

One stage, one PR, BREAKING (DEC-5). Every task: the failing test first, in the tier named, seen red
for the reason the test names; narrow checks `uv run pytest <file>` and `make lint`; task gate
`make lint check-quality` once per task, in the background, after its test files are green; no
`make test-changed`, no `make test-seed` (P-0049). Commit body `Refs: generator-consumer-schemas
<task> <D-n>`.

**Manifest inputs.** Tasks 1.1 to 1.4 edit the generator package and `schema_structure.py`:
`rp-manifest.json` inputs. The work runs in the worktree `../rdf-persistence-wt-gcs`, which no
other session uses; `make generate` runs there after each such edit, before any pytest.

**Scenario map.** Every new test gets its row in `tests/audit/scenario-map.csv` (`make check-map`);
each spec scenario is named by at least one row.

## 0. Before the stage

- [x] 0.1 Lead: `uv sync` and `make reindex` in the worktree; GitNexus impact on
  `after_generate_slot`, `UnitOfWork._write`, `_keep`, `_identifier`, `_field_key`,
  `_lint_problems`, `lint_problems`, `_python_package`, `_dotted_package`. A HIGH or CRITICAL goes
  to the owner. If `module-size-and-layers` has merged, its ceilings apply: raise
  `pydantic_split.py`'s by the lines this change adds.

## 1. Stage 1

- [x] 1.1 [D-3](design.md#d-3), unit: `is_dotted_name` in `schema_structure.py` (not
  `technical_checks.py`: import contract); both callers use it. Tests (T5): `is_dotted_name` itself
  (`app.class`, `1app`, `app..x` false; `app.models`, `app.match` true) in
  `tests/unit/schema/test_schema_structure.py`; `_python_package` refuses `app.class` in
  `tests/generator/unit/test_uml_cli.py`; `target_module` of a schema annotated
  `python_package: app.class` raises `SchemaGenerationError` in `test_ext_pydantic_split.py`.
  Accept: T5 green; `make generate` gives no diff.
- [x] 1.2 [D-1](design.md#d-1) generator, unit: the toy's `Note` gains `class`
  ([D-4](design.md#d-4)); the one-line alias fix of D-1. `make generate`. Tests (T1) in
  `test_ext_pydantic_split.py`: the toy `Note` has field `class_` with alias `class`; validate by
  either name; dump key `class`; a dict with both `class` and `class_` is refused.
  Accept: T1 green; the generated diff touches only the new slot.
- [x] 1.3 [D-1](design.md#d-1) library, unit: `field_name(name)` in `schema_structure.py`; the
  mapper's five sites and `_field_key`. `make generate`. Tests: T2 in
  `tests/unit/persistence/test_mapper.py` (a book whose note sets `class_`: graph has `lib:class`,
  read back equal) and in `tests/generator/unit/test_roundtrip.py` (`round_trip` of that book
  passes); T3 in the model-shape test (the toy reports neither "slot without a field" nor "field
  without a slot" for `class`); `field_name` equals `make_valid_python_identifier` for every name in
  `keyword.kwlist` in lower case, and for `title`.
  Accept: T2, T3 green.
- [x] 1.4 [D-2](design.md#d-2), unit: the slot in `rp_generation.yaml`, `make generate`; the
  filter in `steps.py`; the key in `user-manual/generate.adoc`. Tests (T4) in a new
  `tests/generator/unit/test_lint_exclude.py`, through real linkml: the error-matrix rows marked T4.
  Then `make refresh-served-golden`; the lead reads the golden and lock diff (RISK-3).
  Accept: T4 green; `make check-docs` green.
- [ ] 1.5 Lead: scenario-map rows; `make check-all` (and `make test-containers`: the mapper
  changed); review (one pass, SMALL); fix pass; draft the follow-up issue of RISK-4 (the mapper and
  a slot with a Python alias other than its name) for the owner; PR `feat!: …` with
  `BREAKING CHANGE:` naming the `class_` → `class` dump key.

## Follow-ups (open, R-0012)

- [ ] F-1 RISK-4: an issue for the mapper reading a slot with a Python alias other than its name
  (`alias: klass` → field `klass`, mapper `getattr(obj, "class_")` fails); draft in the PR body,
  filed on the owner's yes.
- [ ] F-2 Review findings under the floor R-W1, R-W2, R-W3, R-S5 (design.md, Delivery decisions):
  test-only and comment chores; fold into the next change that touches
  `test_lint_exclude.py` or `schema_structure.py`, so the stage's gates are not re-run for them.
