> Derives from: EPIC `scenario-map-from-markers` (proposal.md), parent `record-rules-and-decisions`
> DEC-7. Decisions DEC-1 to DEC-6 ([proposal.md#key-decisions](proposal.md#key-decisions)); answers
> [inputs/qa.md](inputs/qa.md); facts [inputs/seed.md](inputs/seed.md); attack and gate
> [evidence/clarity-gate.md](evidence/clarity-gate.md).

## Context

`tests/audit/scenario-map.csv` (7,230 rows, 580 files, not in test-id order) is kept by hand and
checked by `tests/audit/refresh_map.py`: `make refresh-map` drops the rows of vanished tests,
re-keys renamed files and lists unmapped ids; `make check-map` (`--check`) fails on stale,
unmapped, unknown-name and inconsistent rows. Today the tool reads `pytest --collect-only` output
from `--collect FILE`, stdin (`-`) or its own pytest run. Tier markers are stamped by path in
`tests/conftest.py`; `pytest.ini` runs `--strict-markers` and asks for no per-file `pytestmark`; two
files under `tests/generator/e2e/` hold `pytestmark = pytest.mark.slow`, and
`tests/unit/tooling/test_timeouts.py` reads module `pytestmark` with `ast`. pytest-bdd 8.1 generates
tests in 50 modules (48 call `scenarios()`, 6 hold 23 `@scenario` uses) and sets
`item.obj.__scenario__.name`; all 343 collected functions with no `def` in their module are such
tests. pytest 9.0.3: a function's `own_markers` are its decorators plus its `pytest.param` marks,
a class's include its bases', and `add_marker` appends to the item's `own_markers`.
`test-suite-care` and its `overlap.py` read the seven columns.

## Goals / Non-Goals

**Goals:** the mapping lives on the test (DEC-1); the committed CSV is an output of
`make scenario-map` (DEC-4); the migration copies the 7,230 rows to markers with no loss, proven by
comparison (M-1); an open branch's hand rows keep their meaning through stage 1 (DEC-5).

**Non-Goals:** re-mapping or re-grading rows; requirement ids; a git merge driver; anything in the
wheel (DEC-6); changing `test-suite-care` (an issue is offered, RISK-3).

## Decisions

### D-1. Markers are read by a collection plugin

`tests/audit/spec_markers.py` is a pytest plugin, loaded only by the map tool with
`-p tests.audit.spec_markers`. Its option `--spec-markers-out PATH` makes `pytest_collection_finish`
write a JSON document: one record per collected item, `{"nodeid", "function", "markers": [{"args",
"kwargs"}], "source", "title"}`, where `function` is the node id with its `[case]` suffix dropped,
`markers` are the applying `spec` markers (D-2), `source` is `own` (function or class) or `module`
(or `none` when there are none), and `title` is `item.obj.__scenario__.name` or null; plus a list
of problems found at collection (D-2 cases that disagree, D-5 unknown or duplicate titles). The tool
runs `uv run pytest tests --collect-only -q -p no:randomly -p tests.audit.spec_markers
--spec-markers-out temp/spec-markers.json` and keeps today's collection-status rule (exit 2 on a
pytest status other than 0 or 5, or no record). The tool's `--collect FILE` option becomes
`--records FILE` (that JSON, for tests and for re-use); stdin input is dropped. Rejected: parsing
markers from source with `ast` (misses classes, parametrisation and pytest-bdd's tests).

### D-2. The closest node with a `spec` marker wins

For an item, walk `reversed(item.listchain())` (function, class, module) and take the `spec`
markers of the first node whose `own_markers` hold any; ignore those further out (DEC-3). A
parametrised function's case marks are part of its `own_markers`: if two cases of one function give
different `spec` sets, the plugin reports "cases disagree". Identical markers on one test give one
row. TC-2 to TC-4 pin the rule against real pytest with `pytester` (RISK-4).

### D-3. A marker becomes a row

| Marker | level | capability | requirement | scenario | confidence | evidence |
|---|---|---|---|---|---|---|
| `spec("c")` | capability | c | | | high | marker |
| `spec("c", "R")` | requirement | c | R | | high | marker |
| `spec("c", "R", "s")` | scenario | c | R | s | high | marker |
| `spec("c", "R", confidence="medium", part=True)` | requirement | c | R | | medium | marker; part |
| `spec(none="tooling")` | none | | | | none | tooling; marker |

Every generated row's evidence holds the token `marker`, matched as `(^|; )marker(;|$)` (five hand
rows hold the word inside a sentence, which does not match); a row without it is a hand row (D-6). The
none form keeps the reason first, so `NONE_REASON` (`refresh_map.py:67`) accepts it unchanged.
Malformed: no capability and no `none`; `none` with any other argument; more than three positional
arguments; an unknown keyword; a `confidence` outside `high`, `medium`, `low` (`low` kept for the 28
old rows, as `refresh_map` D-11 accepts it today). A malformed marker gives no row and a line under
*Malformed markers*. The existing `_inconsistency` and `_unknown_names` checks run on the generated
rows unchanged.

### D-4. The file's form is fixed

Header as today; rows sorted by (`test`, `level`, `capability`, `requirement`, `scenario`,
`confidence`, `evidence`), exact duplicates dropped; written by `csv.writer` with LF endings, through
`_write_whole`. Two runs on the same tree give the same bytes (idempotent).

### D-5. A feature module's scenario table

A module whose tests pytest-bdd generates may define
`SPEC_SCENARIOS: dict[str, MarkDecorator | list[MarkDecorator]]`, keyed by Gherkin scenario title.
`tests/conftest.py`'s `pytest_collection_modifyitems` adds the table's markers to each item whose
`item.obj.__scenario__.name` is a key, with `item.add_marker`, so they sit on the function node and
D-2 applies as for any test; it reports nothing (it runs in every session). The plugin (D-1) compares
each module's keys with the titles it collected there and reports a key matching no title
("unknown scenario title") and a title held by two tests of the module ("duplicate title"; none
today). The module's `pytestmark` stays the default for titles not in the table.

### D-6. Stage 1's hybrid map

Until stage 2, each collected test function's rows come from the first that applies:

1. its own markers (`source` = `own`): the marker rows;
2. committed hand rows (rows of that test, re-keyed for renamed files as `refresh()` does today,
   whose evidence lacks the token `marker`): kept as they are;
3. its module's markers (`source` = `module`): the marker rows;
4. none: the test is unmapped.

Rule 2 before rule 3 keeps an open branch's hand row, for a new test or a changed one, from being
replaced by the module default the marking added (attack C1). A hand row for a test with its own
marker is dropped, and the run lists it under *Hand rows replaced*. The run prints
`rows from markers: N, rows kept from the map: M`. The delta spec states the stage 2 state; rule 2 is
stage 1's only departure from it. Stage 2 deletes rule 2, the re-keying, `--moved`, `--base`,
`renames`, `git_renames` and the `refresh-map` target.

### D-7. The marking script

`tests/audit/mark_from_map.py` (stage 1, deleted in stage 2) reads the committed map and the
plugin's JSON, and edits files with the standard library (`ast` for positions, text insertion):

1. Per file: drop exact duplicate rows (7 columns; 22 today), then group rows by function. The
   default is the most common whole row (level, capability, requirement, scenario, confidence,
   part) among functions with one row, ties broken by sorted order. A file with no one-row function
   (6 today) gets no default. `part` is true when the evidence holds `part` as a token:
   `(^|; )part(:|;|$| \()`; the script lists every row it flags and every row holding the word
   `part` it did not flag, for the lead to read in 1.6.
2. Write `pytestmark = pytest.mark.spec(...)` after the module's last top-level import; where a
   `pytestmark` exists (the two `slow` files) make it a list holding both. Add `import pytest`, when
   absent (66 files), after the docstring and any `from __future__` import.
3. Each function whose rows differ from `[default]` gets one `@pytest.mark.spec(...)` line per row,
   in row order, above its first decorator (or its `def`) at its indentation. The function is found
   by its qualified path (`Class::test`; 22 rows are in classes), never by bare name.
4. A function with no `def` in its module but a `title` in the JSON goes to the module's
   `SPEC_SCENARIOS` table (D-5). Anything else is listed as unplaced and keeps its hand row (D-6).
5. Strings are written with `repr()` (one evidence cell holds a `"`; reasons and names are escaped
   alike); keywords only for `confidence`, `part` and `none`. A function that already carries a
   `spec` marker is skipped, so a second run changes nothing.

Rejected: `libcst` (installed only transitively; a one-shot script does not earn a dependency).

### D-8. Merges after stage 1

The committed map is never merged by hand (DEC-4). Stage 1's marking rewrites every evidence cell
and re-sorts the file, so an open branch that touched the map conflicts once (RISK-1). On a
conflict in it: take develop's file, add `spec` markers to the branch's new or changed tests, run
`make scenario-map`. A branch whose map does not conflict merges as it is (D-6 keeps its hand
rows). `develop/agents.adoc` and the stage 1 PR body state it.

### D-9. The removal guard

As today, `scenario-map` refuses to write (exit 3) when the test ids that would lose every row
exceed 20 % of the ids the committed map holds; changed rows do not count. A planned large removal
is done in steps under the limit.

## Algorithm / approach

**Example 1, a unit test file.** `tests/unit/x/test_store.py` with rows:

```
...::test_a,requirement,rp-store,Aggregates are stored,,high,name
...::test_b,requirement,rp-store,Aggregates are stored,,high,code
...::test_c,scenario,rp-store,Aggregates are stored,a removed aggregate,medium,name; part
...::test_d,none,,,,none,tooling
```

The script writes `pytestmark = pytest.mark.spec("rp-store", "Aggregates are stored")`, leaves
`test_a` and `test_b` bare, and decorates `test_c` with
`@pytest.mark.spec("rp-store", "Aggregates are stored", "a removed aggregate", confidence="medium",
part=True)` and `test_d` with `@pytest.mark.spec(none="tooling")`. Generation gives the same four
rows with evidence `marker`, `marker`, `marker; part`, `tooling; marker`.

**Example 2, a feature module and a branch's hand row.** `tests/feature/test_lookup.py` calls
`scenarios("lookup.feature")`, whose titles are "A known id is found" and "An unknown id is
refused"; the hand map maps them to requirement R and to scenario "an unknown id" of R. The script
writes `pytestmark = pytest.mark.spec("rp-x", "R")` and
`SPEC_SCENARIOS = {"An unknown id is refused": pytest.mark.spec("rp-x", "R", "an unknown id")}`.
Later an open branch, not rebased, adds `test_an_expired_id` with a hand row at scenario
"an expired id". After it merges develop without a map conflict, `make scenario-map` prints
`rows from markers: N, rows kept from the map: 1` (N, the marked rows): rule 2 kept the branch's row. In stage 2, 2.1
turns it into a marker and the count is 0.

**M-1, the equivalence check** (1.6, after marking): from the hand map before marking (kept as
`evidence/scenario-map-before.csv`), drop exact duplicates and project each row to (test, level,
capability, requirement, scenario, confidence, part), part being the token rule of D-7; project the
generated map to the same, part being "evidence holds `; part`". The two multisets are equal, and
*rows kept from the map* equals the script's unplaced count. The result goes to
`evidence/equivalence.md`, with the duplicates dropped and the `part` lists of D-7 step 1. Any
difference stops the stage.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Edit `scenario-map.csv` by hand or merge its conflict hunks | `make scenario-map` | DEC-4; `check-map` fails a hand edit |
| Re-map a row while marking | copy it as it is | No-go; M-1 would fail |
| Find a test by bare name | its qualified path | two classes may hold the same name |
| Add the `spec` marker in `tests/conftest.py` by path | on the module or test | the path stamp is for tiers only |
| Read pytest's merged `iter_markers` | `own_markers`, closest node (D-2) | the merge would add the module default to an override |
| Let a module default win over a hand row in stage 1 | D-6 order | it silently re-maps an open branch's test |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| Collection fails | pytest status ∉ {0, 5} or no record | exit 2, map kept (as today) |
| Committed map malformed | `read_map` | exit 4 before collecting (as today) |
| Malformed marker, cases disagree, unknown or duplicate table title | D-2, D-3, D-5 | `check-map`: listed under *Malformed markers*, exit 5. `scenario-map`: listed, map not written, exit 5 |
| Committed map differs from generated | `check-map` text comparison | listed under *Not generated* (rows only in the file, rows only generated), exit 5, names `make scenario-map` |
| Unmarked test, no hand row | generation | `scenario-map`: written, listed, exit 1 (as today); `check-map`: exit 5 |
| Hand row for a test with its own marker (stage 1) | D-6 | row dropped, listed under *Hand rows replaced*; no failure |
| Too many test ids would lose their rows | D-9 | exit 3, map kept (as today) |
| Script misplaces, drops or mis-flags `part` | M-1 | stage stops; fix the script, re-run on a clean tree |
| Script run twice | a function already carrying `spec` is skipped | nothing changes (TC-10) |
| Interrupted write | `_write_whole` | map replaced whole or not at all |
| Branch merges a hand row after stage 2 | that test has only the module default or none | stage 2 has no rule 2: the row is not generated, `check-map` fails under *Not generated*; the builder adds a marker |

## Risks / Trade-offs

- **RISK-1** The marking edits about 580 files while open branches edit tests, and every branch that
  touched the map conflicts in it once (likely, medium). The script inserts lines only above `def`s
  and after imports; it runs in a slot the coordinator clears, on a freshly merged develop, and the
  stage PR merges as soon as it is green; D-8 gives the conflict rule (mark the branch's own new
  tests); D-6 keeps a non-conflicting branch's hand rows.
- **RISK-2** A requirement rename now edits markers across files, not rows in one (medium, low).
  `check-map` names every one; a rename is one `ast-grep` or search-and-replace. Accepted.
- **RISK-3** `test-suite-care` describes a hand-built map (certain, low). The seven columns are kept,
  so its scripts work; the lead offers the owner a skillery issue at close.
- **RISK-4** The closest-node rule disagrees with pytest on class or param marks (low, high). TC-2 to
  TC-4 pin it with `pytester` before the script is written.
- **RISK-5** The committed map still conflicts on parallel merges (certain, low): the owner's choice
  (DEC-4); resolution is one command (D-8) and `check-map` catches a hand merge.
- **RISK-6** `ast` positions go wrong around decorators, docstrings or multi-line imports (low,
  medium): TC-10 covers each shape; `make format` and `make lint` run after the script, then M-1.
- **RISK-7** The `part` token rule misreads an evidence text (low, low): the script lists flagged and
  unflagged `part` rows for the lead to read before M-1.

## Test plan

Unit tier, `tests/unit/tooling/`; CI runs them in the unit lane (the PR unit job and the nightly
unit shards).

| TC | Proves (spec scenario or decision) | Where |
|---|---|---|
| TC-1 | D-3 table, every row and every malformed case | `test_spec_markers.py`, pure function |
| TC-2 | a test's own marker replaces its module's default | `test_spec_markers.py`, `pytester` |
| TC-3 | a class marker replaces the module's; a method's replaces the class's | `pytester` |
| TC-4 | two markers give two rows; identical markers give one; cases that disagree are reported | `pytester` |
| TC-5 | a generated feature test takes its table's marker; an unknown title is reported | `pytester` with a two-scenario `.feature` |
| TC-6 | a renamed test keeps its mapping | `test_refresh_map.py`, records |
| TC-7 | a committed map that was not regenerated fails, listing both rows | `test_refresh_map.py` |
| TC-8 | regenerating a map in step changes no byte, exit 0 | `test_refresh_map.py` |
| TC-9a | stage 1, D-6: own marker beats a hand row (listed); a hand row beats the module default, also when its evidence holds "marker" inside a sentence; an unmarked test with no row is unmapped | `test_refresh_map.py` |
| TC-9b | stage 2 (replaces 9a): a hand row is not generated; `check-map` fails under *Not generated* | `test_refresh_map.py` |
| TC-10 | the script on Example 1, Example 2's feature module, a class method, a file with no import of pytest and a docstring, a `slow` `pytestmark` file, a file with no one-row function; a second run changes nothing | `test_mark_from_map.py`, `tmp_path` copies; deleted with the script |
| TC-11 | two branches add tests: either side plus regeneration holds both | `test_refresh_map.py`, two record sets |
| TC-12 | D-9 counts vanished test ids, not changed rows | `test_refresh_map.py` |

`test_refresh_map.py`: the tests that feed collect output (`function_ids`, `refresh`, `--collect`)
are re-fed with records through `--records`; the tests of unknown names, inconsistency, exit codes
and usage errors keep what they prove; the rename tests (`renames`, `--moved`, `--base`) are deleted
in stage 2 with the code they test. `test_timeouts.py` stays green with the list-form `pytestmark`.
Acceptance demo (`tests/manual/scenario_map_from_markers.feature`, `@manual`): rename a marked test,
run `make scenario-map`, see one row moved; change a marker, see `make check-map` fail.

## Open Questions

None. Stage 2 starts on the coordinator's go after stage 1 merges (tasks.md 2.1).

## Delivery decisions

- **DD-1 (owner, 2026-12-05): marking does not wait for every stage branch to close.** The
  coordinator gives the marking go once B5 stage 1 and B10 stage 1 (the branches that touch the
  most tests) have merged; B4 stage 3 and B14 stage 3, open for hours, rebase onto stage 1's merge
  and resolve their one map conflict by D-8. Rejected: waiting until no stage branch is open
  (hours of delay for a conflict D-8 already resolves).
- **DD-2 (lead): `refresh_map.py` is split by responsibility** (P-0059): `map_generation.py`
  (records in, rows out in D-6's order, re-keying, the D-9 guard), `map_form.py` (the D-4 form) and
  `refresh_map.py` (command line, collection, checks, write), which composes them. `refresh`,
  `Refresh` and `function_ids` are gone; the rename tests run through `generate` and `main`.
- **DD-3 (lead, from task 1.3): what `--check` prints.** It does not print the
  `rows from markers: N, rows kept from the map: M` line, so a sound map still prints one line as
  the delta spec says; generation prints it. A test whose own marker is malformed is listed under
  *Malformed markers* and also under *Unmapped ids* (it gives no row). The *Stale rows* heading can
  no longer fill in `--check` (a vanished test's row shows under *Not generated*); stage 2 drops it
  (task 2.2).
- **DD-4 (lead): two builder deviations accepted.** Task 1.2's tests were written after the code,
  so no red run was seen; accepted because their assertions are exact (the marker, its source and
  the problem list) and cannot pass without the code. Task 1.3 ran its task gate three times
  (formatting, then three ruff findings); no full lane was run.
- **DD-5 (lead, 1.6): the marking's generation starts from a header-only map.** On the first run
  every test left bare (its rows equal the module default) still has its hand row, and D-6 puts
  rule 2 before rule 3: `make scenario-map` kept 3,077 hand rows, against M-1's "kept equals
  unplaced". The lead emptied the committed map to its header for that one run, so every row came
  from markers (`rows kept from the map: 0`); M-1 then compared the result with
  `evidence/scenario-map-before.csv`. D-6 itself is unchanged: an open branch's hand rows still
  survive a merge. Rejected: changing D-6 for the marking run (a code change for one run).
- **DD-6 (lead, 1.6): M-1 judged as sets of projections.** One test had two hand rows with the same
  projection (different evidence notes); D-2 makes identical markers one row, so the multisets
  differ by that one row and nothing else (`evidence/equivalence.md`). No mapping is lost; the stage
  goes on. The repeated decorator was removed by hand.
- **DD-7 (owner, 2026-12-05): S5 and the stage 1 warnings.** 2.1 adds `part=True` to the eight
  markers whose hand rows wrote `(part: …)` (`evidence/equivalence.md`), since the hand map stated
  the flag. 2.2 takes L2-1, L3-1 and L3-2, since it rewrites the same tests and modules.
- **DD-8 (lead, 2.2): what 2.2 delivered and where `refresh-map` may still appear.** The map model,
  `marker_to_row` and the records JSON's writer and one reader (`to_document`, `read_document`) moved
  to `tests/audit/map_model.py` (L3-1, L3-2); the plugin keeps only collection. The `check-map` row
  tests are fed from marked records (L2-1); the twelve rows no marker can produce (columns that
  disagree) are a separate table through `check` on map text, since `--check` now judges only
  generated rows. `refresh-map` is accepted where it is history or replaced at archive: released
  CHANGELOG sections, `openspec/changes/README.md` (the archived change `refresh-map-collect`), an
  old audit report (`tests/audit/report-2026-11-17-after.md`) and the living spec
  `rp-developer-checks`, which the delta replaces in 2.3. Builder deviations accepted, as in DD-4:
  the code was edited before the tests, so TC-9b was not seen red alone (its assertions name the
  *Not generated* heading and the row, which only stage 2's code gives); the task gate ran twice
  (import order, a non-test check, P-0049).

### Under the floor (stage 1, for the review)

- **S1** Two tests of `test_refresh_map.py` that stub `subprocess.run` make `_collect` unlink and
  re-create `temp/spec-markers.json` under the working directory, not under `tmp_path`.
- **S2** A level-none row whose evidence holds the `part` token cannot be written as a marker
  (`spec(none=...)` takes no `part`); M-1 would show it as a difference.
- **S3** `mark_from_map.py` re-run on a tree already marked adds no entry to an existing
  `SPEC_SCENARIOS`, and leaves undecorated a new test whose rows equal the file default it
  recomputes, even where the module's `pytestmark` differs. It does not matter for 1.6 (one run on
  an unmarked tree); D-8 (markers by hand, then `make scenario-map`) stays the rule for open
  branches.
- **S4** `mark_from_map.py` adds `import pytest` only with a module default: a file with no default
  and no import (`tests/unit/api/test_components_folder.py`, the one case) got decorators and no
  import. `make lint` caught it (F821); the lead added the import by hand.
- **Stage 1 review** (one L2+L3 pass, P-0005; `critical=0 warning=5 suggestion=9`): no Critical
  finding, so no fix pass. Warnings: L2-1 (the `check-map` row tests are fed only by hand rows),
  L2-2 (S3 matters for 2.1: 2.1 now marks late tests by hand), L2-3 (TC-10 lacks a multi-line import
  and a docstring-only file), L3-1 (the map model lives in the pytest plugin), L3-2 (the records
  JSON has three readers). Suggestions: L2-4 to L2-7, L3-3 to L3-6 (the conftest wiring untested,
  TC-6's last step, three tests that repeat a class, a stale Makefile comment, `refresh_map.py`'s
  size, `_collect`'s hard-wired output path, duplicate constants, dead `check`). S1 and S2 judged
  acceptable. The open ones are in tasks.md *Open issues*.
- **S5** (taken in 2.1, DD-7) Eight hand rows wrote the `part` flag as `(part: …)` inside a phrase; the token rule of D-7
  does not match it, so their markers carry no `part` (listed in `evidence/equivalence.md`).

### Under the floor (stage 2, the full review)

The end-of-epic review (P-0005: L1, L2, L3 apart, L4 with L5) on HEAD `5eb887b4c`, the epic's
tooling from `4fb644bf8`: no Critical finding, so no fix pass. Results: L1 `findings=2`,
L2 `findings=4`, L3 `findings=7`, L4+L5 `findings=9`; `accepted=0`. Every finding is below the
floor and stays open for a follow-up change (tasks.md *Open issues*):

- **Robustness of the tool** (L1-1 = L4-3, L1-2, L4-1, L4-2, L4-4, L4-5): marker arguments are
  not type-checked (a list argument ends in a pytest INTERNALERROR, `part="no"` counts as true);
  a missing `--records` or `--map` file gives a traceback; the fixed `temp/spec-markers.json` and
  `scenario-map.csv.tmp` collide when two runs share a worktree; a failed collection hides pytest's
  output; no timeout on the collection.
- **Tests** (L2-9, L2-11, L2-10): the `--check` fallback for a map whose rows match but whose
  order or form differs has no test; one test asserts only that six constants differ;
  `.test_durations` holds a deleted id (the nightly rewrites it).
- **Structure** (L3-7 to L3-13): `apply_scenario_table` runs in every session from the
  plugin module whose docstring says it loads only with `-p`; the check rules still live in
  `refresh_map.py` (stage 1's L3-5); `check` wraps `checked` for tests only (L3-6); `LEVELS`,
  `CONFIDENCES` and the plugin's option name are repeated (L3-5); `_collect` hard-wires its output
  path (S1); `Record.table` does not survive the JSON round trip; one mangled docstring line.
- **Docs** (L5-1 to L5-5): `testing.adoc#mapping` lacks a code example, the four `none` reasons,
  and how to mark one parametrised case; the `check-map` and `scenario-map` help lines are stale or
  thin; `questions.adoc` has no "how does a test get its row" entry.
- **L2-8, the acceptance demo:** the Test plan's `tests/manual/scenario_map_from_markers.feature`
  was not written in stage 1. Recorded as DD-9.

- **DD-9 (lead): the acceptance demo is offered live, not as a file.** The steps of the Test plan
  (rename a marked test, `make scenario-map`, one row moves; change a marker, `make check-map`
  fails) are offered to the owner at the stage 2 PR; the `@manual` feature file is not written.
  The behaviour it walks through is proven by TC-6 and TC-7.
