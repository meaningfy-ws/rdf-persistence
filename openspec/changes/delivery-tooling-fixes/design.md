# Design: delivery-tooling-fixes

> Derives from: EPIC `delivery-tooling-fixes` (`proposal.md`; issues #560, #558, #557). Open
> decisions are DEC-n (below, each with options and a recommendation, R-0014); planning decisions
> are D-n. Status of every DEC: **proposed — owner to confirm**; the PLAN follows the recommended
> option, so a different answer re-opens the PLAN, not the EPIC.

## Context

Code facts on `develop` at `6d5187e5`; the investigation is in `inputs/qa.md`.

- `tests/audit/refresh_map.py`: `refresh()` (l.128-164) keeps a row whose id is collected, re-keys
  it when `git_renames` (l.89-98) or `--moved` gives its *file* a new path, and drops it
  otherwise. `main()` (l.189-239) exits 2 on a failed collection, 3 above 20 % removed, 4 on a
  malformed map, else 1 when any collected id has no row. `COLLECT_COMMAND` (l.48-57).
- **Root cause of #560:** the 17 rows name tests renamed inside their file (4) or removed (13) by
  earlier changes that left the map as it was; nothing compares the map with the suite, so the
  drift reaches whoever next runs `refresh-map`. The script is right to drop them.
- `docs/tools/check_docs.py` (run as `python3 -I`, standard library only): `main()` (l.238) sums
  the error lists of `check_forbidden_terms`, `check_nav`, `check_links`, ….
- `openspec/specs/**/*.md` holds no relative Markdown link (`inputs/qa.md`).
- `Mapper._check_value` (`persistence/services/mapper.py` l.223-230) raises
  `"{cls} has an identifier: write it with to_graph"` / `"… read it with from_graph"`;
  `value_from_graph` raises `"the graph has no statements about {root}"` (l.296);
  `GeneratedModels.named` raises `LookupError("no generated class for …")` (l.96-101).
- `tests/toy.py`: `value_mapper()` (l.99), `toy_mapper()`; `Book.authors` is a multivalued
  `string` (`tests/fixtures/library/books.yaml` l.151-156). `testkit.assert_isomorphic` exists.

## Goals / Non-Goals

**Goals:** the three ADDED requirements of `specs/rp-developer-checks/spec.md`; #560's "done when"
(`make refresh-map` on a clean `develop` changes no row); every #557 finding closed; one stage.

**Non-Goals:** the EPIC's No-gos; mapping the unmapped backlog; any production behaviour change.

## Decisions

### DEC-1

**Where the map check runs.** Collecting the whole suite takes about 40 s and needs every extra.
*Options:* a. `make check-all` (the lead, once per stage and after the fix pass); b. `make
check-quality` (every builder task gate, 40 s each, on a shared machine); c. a CI job (CI installs
only some extras, so collection is interrupted). **Recommended: a**, because the stage that
renames a test is the one whose gate must fail, and the lead already runs `check-all` with the
full extras; b taxes every task for a once-per-stage fact.

### DEC-2

**The 17 stale rows.** *Options:* a. re-key the 4 renamed (`inputs/qa.md` lists them) and drop the
13 removed; where a dropped row leaves its (capability, requirement, scenario) with no row, map the
test that now proves it; b. drop all 17; c. restore them by hand, as #547 did. **Recommended: a**:
b loses 4 true mappings, c keeps rows of tests that do not exist.

### DEC-3

**The ~990 unmapped tests.** *Options:* a. a known backlog: `refresh-map` lists and fails on only
the unmapped tests of the test files changed against `BASE` (and untracked ones), printing the
others as one count; b. unchanged (exit 1 on any unmapped test, so always on `develop`); c. map
them all here. **Recommended: a**: the exit status then speaks about the change at hand; c is a
grooming effort beyond SMALL (Rabbit-holes).

### DEC-4

**#558: fixer or check.** *Options:* a. a check in `check-docs` that fails on a relative Markdown
link in `openspec/specs/**/*.md` that does not resolve, and a skillery issue asking that
`spec-stewardship` run `fix-spec-links` only where the specs hold relative links; b. a
`fix-spec-links` target; c. both; d. the skillery issue only. **Recommended: a** (the owner's
lean): the specs hold no relative link, so a fixer fixes nothing, while the check costs
milliseconds and catches the one failure the archive step guards against.

### DEC-5

**W3's "two equal literals in a list come back as one".** The value fixture has no multivalued
literal slot. *Options:* a. prove it in `test_mapper_values.py` on the shared `_write`/`_read`
literal branch with `toy_mapper()` and a `Book` whose `authors` are `["Ann", "Ann"]`; b. add a
literal list slot to `loan_checks.yaml` (a `make generate` input: own worktree, regenerated
fixture); c. accept it untested. **Recommended: a**: same code path, no fixture change.

### DEC-6

**S6, the two `# noqa: PLR0913`** (`Mapper._read` l.299, `Mapper._value` l.352). *Options:* a. keep
them, record the reason as D-3 below and cite `delivery-tooling-fixes D-3` in both comments
(`value-class-mapping`'s D-3 is archived); b. pass the read state as one object (touches the
aggregate path); c. close the finding. **Recommended: a**: the archive is history, the refactor
risks the aggregate path for a lint count.

### DEC-7

**S5, the snippet** (`user-manual/files.adoc` l.167) passes `loaded_graphs=[loaded]`, which
empties the book's other loaded graphs. *Options:* a. pass
`[*await session.loaded_graphs(book_iri), loaded]`; b. keep it, with a warning beside it.
**Recommended: a**: a copied snippet should be safe as it stands.

### D-1

**`check-map`.** `refresh_map.py` gains `--check`: collect as today; on a failed collection exit 2
with the message, plus "install the extras (make install)"; compute `stale` = map rows whose id is
not collected (no re-keying: a renamed file's rows are stale until `refresh-map` runs); print
`Stale rows (n):` and each id, and exit 5 (`EXIT_STALE_ROWS`) when there is one, else 0. It never
writes the map. Makefile: `check-map: ## …` runs `uv run python -m tests.audit.refresh_map
--check`; `check-all: check-quality check-map test`.

### D-2

**`refresh-map` scope** (DEC-3). `git_changed_tests(base)`: `git diff --name-only <base> -- tests`
plus `git ls-files --others --exclude-standard tests`; `GitUnavailableError` as for renames (then
every unmapped id is listed, with the warning). `New ids with no row` lists ids whose file is in
that set; a line `Other unmapped ids: n (the backlog; --all lists them)` follows; `--all` lists
every one. Exit 1 only when a listed id is unmapped. Tests replace `git_changed_tests` with
`monkeypatch`, as they replace `git_renames` today; an autouse fixture of
`test_refresh_map.py` answers "every file changed", so the existing tests keep their exit codes
whatever the checkout's git state.

### D-3

**`Mapper._read` and `_value` take six parameters** (DEC-6): `values` selects the value path
inside the shared walk, so both paths keep one reader. The comments read `# noqa: PLR0913 -
``values`` is the keyword of the value path (delivery-tooling-fixes D-3)`.

### D-4

**Spec links** (DEC-4). `check_spec_links()` in `check_docs.py`: for each `openspec/specs/**/*.md`,
outside fenced blocks and inline code, each `](target)` whose target has no scheme and does not
start with `#`: strip the `#anchor`, resolve against the file's folder; a missing file gives
`<path>: links to a file that does not exist: <target>`. Added to `main()`'s sum.

## Algorithm / approach

Worked example (D-1). A stage renames `test_x` to `test_y` in `tests/unit/a/test_a.py` and leaves
the row. The lead's `make check-all` reaches `check-map`: collected ids lack
`tests/unit/a/test_a.py::test_x`; it prints `Stale rows (1)` and that id, exits 5, the gate is red.
The lead re-keys the row by hand; `check-map` exits 0. `refresh-map` would have dropped the row:
the rename is a person's call.

Worked example (D-2). On a branch that adds `tests/unit/b/test_b.py` (two tests, no row),
`refresh-map` prints `New ids with no row (2)`, the two ids, `Other unmapped ids: 887 (the backlog;
--all lists them)`, exits 1. After the rows are added: exit 0, and on a clean `develop`, exit 0
with no row changed (#560 done).

Both commands are safe to re-run: `--check` writes nothing; `refresh-map` rewrites whole or not at
all (`_write_whole`).

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Restore stale rows by hand in an unrelated change | Re-key or drop them in the change that renamed the test | The map stays true of the suite |
| Check the map statically (`def` names) | Collect | pytest-bdd ids have no `def` |
| `pytest.raises(match=str(ROOT))` | `match=re.escape(str(ROOT))` | An IRI holds `.` and `?` |
| Assert the written graph triple by triple (W1) | `assert_isomorphic(graph, expected)` | It checks every node, blank ones too |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A row names a test not collected | `check-map` | exit 5, each stale id listed; map untouched |
| Collection interrupted (missing extra, import error) | pytest status not 0/5, or no ids | exit 2, "install the extras"; map untouched (both commands) |
| Map malformed | `MalformedMapError` | exit 4, as today |
| A file renamed, rows not yet re-keyed | `check-map` | stale (exit 5); `refresh-map` re-keys them |
| git unavailable or `BASE` unknown | `GitUnavailableError` | warning; `refresh-map` lists every unmapped id |
| A spec links to a missing file | `check_spec_links` | `check-docs` fails naming file and target |
| A link inside a code block, a URL, an anchor | skipped by D-4 | no error |
| A test of `main()` reads the real checkout's git state | the autouse fixture of D-2 | the changed set is injected; the result does not depend on the branch |
| The IRI in a refusal message contains regex characters | test | `re.escape` |

## Risks / Trade-offs

- **RISK-1. A stage merges with a stale row** because its lead skipped `check-all` (CI does not
  run `check-map`, DEC-1). Likely low (the gates table makes `check-all` mandatory); impact: the
  next stage's `check-map` fails on a row it did not touch. *Accept;* the trigger in No-gos.
- **RISK-2. `check-map` fails in a worktree without the extras** and reads as a stale map.
  Medium likelihood (this planner's worktree had none). *Mitigate:* exit 2 is distinct and says
  "install the extras"; T2.
- **RISK-3. The DEC-3 scope hides an unmapped test** of a file changed on another branch already
  merged into `BASE`. Low; *accept*: `--all` lists every one.
- **RISK-4. The successor of a removed boundary test is not obvious** (DEC-2). *Mitigate:* the
  builder lists, per dropped row, whether its pair keeps another row; a pair left bare goes to the
  lead, not guessed.

## Tests

How the work succeeds and fails, test-first (R-0003). Unit tier; no test moves or is rewritten
except T8 (T6 split; it stays in the unit lane, proving the same two rules).

| Id | File | Proves |
|---|---|---|
| T1 | `tests/unit/tooling/test_refresh_map.py` | `--check` with a stale row exits 5 and lists it; a complete map exits 0; the map's bytes are unchanged in both |
| T2 | same | `--check` on an interrupted collection exits 2, names `make install`, writes nothing |
| T3 | same | the scope of D-2: an unmapped id in a changed or untracked file is listed (exit 1); one in an unchanged file is counted only (exit 0); `--all` lists both |
| T4 | `tests/unit/tooling/test_check_docs.py` | a broken relative spec link fails; a resolving one, a URL, an anchor and a link in a code block pass |
| T5 | `tests/unit/persistence/test_mapper_values.py` | W2: the refusals match `re.escape(str(OTHER))` and `write it with to_graph` / `read it with from_graph` |
| T6 | same | W3: a mapper whose `GeneratedModels` lack `LoanFinding` raises `LookupError` reading a check; a root naming a node of another class raises `ValidationError`; `Book.authors` `["Ann","Ann"]` reads back `["Ann"]` (DEC-5) |
| T7 | same | W1: T1's graph is isomorphic to an expected graph with typed finding nodes and their codes |
| T8 | same | S4: the class-refusal test becomes one table per rule, each a parametrized test |
| T9 | `make check-map`, `make refresh-map` on the branch | no stale row; no row changed (#560 done) |
